import json
import os
import sqlite3

import pytest

os.environ["TICKETS_DB"] = os.path.join(os.path.dirname(__file__), "_test.db")

from starlette.testclient import TestClient  # noqa: E402

from server import db, tools  # noqa: E402
from server.auth import Principal, TokenRegistry, hash_token  # noqa: E402
from server.server import build_http_app  # noqa: E402

FULL = Principal("test-full", frozenset({"docs:read", "tickets:read", "tickets:pii"}))
BASIC = Principal("test-basic", frozenset({"docs:read", "tickets:read"}))
DOCS_ONLY = Principal("test-docs", frozenset({"docs:read"}))


@pytest.fixture(scope="module", autouse=True)
def database():
    db.seed(db.DB_PATH)
    yield
    import gc

    gc.collect()
    try:
        os.remove(db.DB_PATH)
    except PermissionError:
        pass  # Windows : fichier encore verrouillé, sans conséquence pour les tests


def test_search_docs():
    r = tools.search_docs(FULL, "erreur 691 vpn")
    assert r and r[0]["doc"] == "vpn.md"


def test_get_ticket_masks_pii_without_scope():
    assert tools.get_ticket(FULL, "T-1001")["requester_email"] == "amine.b@novatech.example"
    masked = tools.get_ticket(BASIC, "T-1001")
    assert masked["requester_email"].startswith("a***@") and masked["requester_name"].endswith("***")


def test_scope_enforced():
    with pytest.raises(tools.AccessDenied):
        tools.get_ticket(DOCS_ONLY, "T-1001")
    with pytest.raises(tools.AccessDenied):
        tools.search_docs(Principal("x", frozenset()), "vpn")


def test_input_validation_blocks_injection():
    with pytest.raises(ValueError):
        tools.get_ticket(FULL, "T-1001' OR '1'='1")
    with pytest.raises(ValueError):
        tools.list_tickets(FULL, status="closed; DROP TABLE tickets")
    assert len(tools.list_tickets(FULL, limit=9999)) <= 50


def test_list_filters():
    r = tools.list_tickets(FULL, status="open", priority="P1")
    assert [t["id"] for t in r] == ["T-1003"]


def test_database_is_read_only():
    con = db.connect_ro()
    with pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM tickets")


# --- Transport HTTP : authentification réelle de bout en bout ---
FULL_TOKEN, BASIC_TOKEN = "token-full-xyz", "token-basic-xyz"
REGISTRY = TokenRegistry(
    {
        hash_token(FULL_TOKEN): {"name": "full", "scopes": ["docs:read", "tickets:read", "tickets:pii"]},
        hash_token(BASIC_TOKEN): {"name": "basic", "scopes": ["docs:read", "tickets:read"]},
    }
)
HEAD = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def rpc(client, token, method, params=None, id_=1):
    h = dict(HEAD)
    if token:
        h["Authorization"] = f"Bearer {token}"
    return client.post("/mcp", headers=h, json={"jsonrpc": "2.0", "id": id_, "method": method, "params": params or {}})


@pytest.fixture(scope="module")
def client():
    with TestClient(build_http_app(REGISTRY), base_url="http://127.0.0.1:8765") as c:
        yield c


def test_http_rejects_missing_and_wrong_token(client):
    assert rpc(client, None, "tools/list").status_code == 401
    assert rpc(client, "mauvais-jeton", "tools/list").status_code == 401


def test_http_lists_three_readonly_tools(client):
    r = rpc(client, BASIC_TOKEN, "tools/list")
    assert r.status_code == 200
    tools_ = r.json()["result"]["tools"]
    assert {t["name"] for t in tools_} == {"search_docs", "get_ticket", "list_tickets"}
    assert all(t["annotations"]["readOnlyHint"] for t in tools_)


def call(client, token, name, args):
    r = rpc(client, token, "tools/call", {"name": name, "arguments": args})
    assert r.status_code == 200
    return r.json()["result"]


def test_http_pii_depends_on_each_request_token(client):
    full = call(client, FULL_TOKEN, "get_ticket", {"ticket_id": "T-1001"})
    basic = call(client, BASIC_TOKEN, "get_ticket", {"ticket_id": "T-1001"})
    assert "amine.b@novatech.example" in json.dumps(full)
    assert "amine.b@novatech.example" not in json.dumps(basic)
    again = call(client, FULL_TOKEN, "get_ticket", {"ticket_id": "T-1001"})  # pas de fuite d'identité entre requêtes
    assert "amine.b@novatech.example" in json.dumps(again)
