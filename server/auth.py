"""Authentification par jeton et contrôle d'accès par portées (scopes).

- Les jetons ne sont JAMAIS stockés en clair : tokens.json contient leur empreinte SHA-256.
- Comparaison en temps constant (hmac.compare_digest).
- Portées : docs:read, tickets:read, tickets:pii (voir les coordonnées des demandeurs).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from pathlib import Path

ALL_SCOPES = {"docs:read", "tickets:read", "tickets:pii"}
ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Principal:
    name: str
    scopes: frozenset[str]

    def has(self, scope: str) -> bool:
        return scope in self.scopes


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class TokenRegistry:
    def __init__(self, entries: dict[str, dict]):
        self._entries = entries

    @classmethod
    def from_file(cls, path: str | os.PathLike | None = None) -> "TokenRegistry":
        p = Path(path or os.getenv("MCP_TOKENS_FILE", ROOT / "tokens.json"))
        if not p.exists():
            return cls({})
        return cls(json.loads(p.read_text(encoding="utf-8")))

    def verify(self, token: str | None) -> Principal | None:
        if not token:
            return None
        digest = hash_token(token)
        found = None
        for known, info in self._entries.items():  # pas de sortie anticipée : temps constant
            if hmac.compare_digest(digest, known):
                found = info
        if found is None:
            return None
        scopes = frozenset(found.get("scopes", [])) & ALL_SCOPES
        return Principal(found.get("name", "inconnu"), scopes)


class BearerAuthMiddleware:
    """Middleware ASGI : refuse (401) toute requête HTTP sans jeton valide."""

    def __init__(self, app, registry: TokenRegistry):
        self.app = app
        self.registry = registry

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        auth = headers.get(b"authorization", b"").decode("latin-1")
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else None
        principal = self.registry.verify(token)
        if principal is None:
            body = b'{"error":"unauthorized"}'
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"www-authenticate", b'Bearer realm="mcp-support"'),
                        (b"content-length", str(len(body)).encode()),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return
        scope.setdefault("state", {})["principal"] = principal
        await self.app(scope, receive, send)
