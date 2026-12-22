"""Logique des outils (sans dépendance MCP) : validation des entrées + contrôle d'accès."""
from __future__ import annotations

import re

from . import docsearch
from .auth import Principal
from .db import connect_ro

STATUSES = {"open", "in_progress", "closed"}
PRIORITIES = {"P1", "P2", "P3"}
TICKET_ID = re.compile(r"^T-\d{4}$")


class AccessDenied(PermissionError):
    pass


def _require(p: Principal, scope: str) -> None:
    if not p.has(scope):
        raise AccessDenied(f"Portée manquante : {scope}")


def _mask_email(email: str) -> str:
    user, _, domain = email.partition("@")
    return f"{user[:1]}***@{domain}"


def _public(row, pii: bool) -> dict:
    d = dict(row)
    if not pii:
        d["requester_name"] = d["requester_name"].split()[0] + " ***"
        d["requester_email"] = _mask_email(d["requester_email"])
    return d


def search_docs(p: Principal, query: str, limit: int = 3) -> list[dict]:
    _require(p, "docs:read")
    query = (query or "").strip()
    if not 2 <= len(query) <= 200:
        raise ValueError("La requête doit contenir entre 2 et 200 caractères.")
    return docsearch.search(query, max(1, min(int(limit), 10)))


def get_ticket(p: Principal, ticket_id: str) -> dict:
    _require(p, "tickets:read")
    if not TICKET_ID.match(ticket_id or ""):
        raise ValueError("Format attendu : T-1234.")
    with connect_ro() as con:
        row = con.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if row is None:
        raise LookupError(f"Ticket {ticket_id} introuvable.")
    return _public(row, p.has("tickets:pii"))


def list_tickets(
    p: Principal, status: str | None = None, priority: str | None = None, limit: int = 10
) -> list[dict]:
    _require(p, "tickets:read")
    if status is not None and status not in STATUSES:
        raise ValueError(f"status doit valoir : {sorted(STATUSES)}")
    if priority is not None and priority not in PRIORITIES:
        raise ValueError(f"priority doit valoir : {sorted(PRIORITIES)}")
    sql, args = "SELECT id, title, status, priority, category, created_at FROM tickets WHERE 1=1", []
    if status:
        sql += " AND status = ?"
        args.append(status)
    if priority:
        sql += " AND priority = ?"
        args.append(priority)
    sql += " ORDER BY created_at DESC LIMIT ?"
    args.append(max(1, min(int(limit), 50)))
    with connect_ro() as con:
        return [dict(r) for r in con.execute(sql, args).fetchall()]
