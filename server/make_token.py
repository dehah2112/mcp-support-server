"""Génère un jeton et enregistre son empreinte dans tokens.json.

  python -m server.make_token --name claude-desktop --scopes docs:read,tickets:read
Le jeton n'est affiché qu'UNE fois : copie-le tout de suite.
"""
import argparse
import json
import secrets

from .auth import ALL_SCOPES, ROOT, hash_token


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--scopes", required=True, help="séparées par des virgules")
    ap.add_argument("--file", default=str(ROOT / "tokens.json"))
    a = ap.parse_args()
    scopes = [s.strip() for s in a.scopes.split(",") if s.strip()]
    unknown = set(scopes) - ALL_SCOPES
    if unknown:
        raise SystemExit(f"Portées inconnues : {sorted(unknown)} (valides : {sorted(ALL_SCOPES)})")
    token = "mcp_" + secrets.token_urlsafe(32)
    try:
        with open(a.file, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        data = {}
    data[hash_token(token)] = {"name": a.name, "scopes": scopes}
    with open(a.file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"Jeton (affiché une seule fois) : {token}")
    print(f"Empreinte enregistrée dans {a.file} pour '{a.name}' avec les portées {scopes}")


if __name__ == "__main__":
    main()
