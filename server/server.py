"""Serveur MCP de support informatique : 3 outils en LECTURE SEULE, protégés par jeton.

  stdio (Claude Desktop) : MCP_ACCESS_TOKEN=<jeton> python -m server.server
  HTTP                   : python -m server.server --transport http --port 8765
                           (en-tête Authorization: Bearer <jeton>)
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ToolAnnotations

from . import tools
from .auth import BearerAuthMiddleware, Principal, TokenRegistry

# En stdio, stdout est réservé au protocole : tous les journaux vont sur stderr.
logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(message)s")
audit_log = logging.getLogger("audit")

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)

mcp = FastMCP(
    "support-readonly",
    instructions="Outils de lecture seule pour le support informatique : documentation et tickets.",
    json_response=True,
    stateless_http=True,
)

_STDIO_PRINCIPAL: Principal | None = None


def _principal(ctx: Context) -> Principal:
    """Qui appelle ? Jamais de valeur par défaut : sans identité vérifiée, on refuse (fail closed)."""
    request = ctx.request_context.request
    if request is not None:  # transport HTTP : identité posée par le middleware, requête par requête
        p = request.scope.get("state", {}).get("principal")
    else:  # transport stdio : identité vérifiée au démarrage
        p = _STDIO_PRINCIPAL
    if p is None:
        raise tools.AccessDenied("Non authentifié.")
    return p


def _run(ctx: Context, tool: str, args: dict, fn):
    p = _principal(ctx)
    t0 = time.perf_counter()
    outcome = "ok"
    try:
        return fn(p)
    except tools.AccessDenied:
        outcome = "denied"
        raise
    except Exception:
        outcome = "error"
        raise
    finally:
        audit_log.info(
            json.dumps(
                {
                    "event": "tool_call",
                    "tool": tool,
                    "who": p.name,
                    "args": args,
                    "outcome": outcome,
                    "ms": int((time.perf_counter() - t0) * 1000),
                },
                ensure_ascii=False,
            )
        )


@mcp.tool(annotations=READ_ONLY)
def search_docs(query: str, limit: int = 3, ctx: Context = None) -> list[dict]:
    """Cherche dans la documentation d'aide informatique (VPN, mot de passe, imprimantes, messagerie...)."""
    return _run(ctx, "search_docs", {"query": query, "limit": limit}, lambda p: tools.search_docs(p, query, limit))


@mcp.tool(annotations=READ_ONLY)
def get_ticket(ticket_id: str, ctx: Context = None) -> dict:
    """Renvoie un ticket de support à partir de son numéro (format T-1234)."""
    return _run(ctx, "get_ticket", {"ticket_id": ticket_id}, lambda p: tools.get_ticket(p, ticket_id))


@mcp.tool(annotations=READ_ONLY)
def list_tickets(status: str | None = None, priority: str | None = None, limit: int = 10, ctx: Context = None) -> list[dict]:
    """Liste les tickets, filtrables par statut (open, in_progress, closed) et priorité (P1, P2, P3)."""
    return _run(
        ctx,
        "list_tickets",
        {"status": status, "priority": priority, "limit": limit},
        lambda p: tools.list_tickets(p, status, priority, limit),
    )


def build_http_app(registry: TokenRegistry | None = None):
    app = mcp.streamable_http_app()
    app.add_middleware(BearerAuthMiddleware, registry=registry or TokenRegistry.from_file())
    return app


def main() -> None:
    global _STDIO_PRINCIPAL
    ap = argparse.ArgumentParser()
    ap.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()

    if a.transport == "stdio":
        p = TokenRegistry.from_file().verify(os.getenv("MCP_ACCESS_TOKEN"))
        if p is None:
            sys.exit("Jeton invalide ou absent (variable MCP_ACCESS_TOKEN). Voir le README.")
        _STDIO_PRINCIPAL = p
        audit_log.info(json.dumps({"event": "start", "transport": "stdio", "who": p.name, "scopes": sorted(p.scopes)}))
        mcp.run(transport="stdio")
    else:
        import uvicorn

        uvicorn.run(build_http_app(), host=a.host, port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
