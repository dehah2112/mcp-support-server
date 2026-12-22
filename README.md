# Serveur MCP de support informatique (lecture seule, protégé par jeton)

Serveur **Model Context Protocol** en Python qui donne à un assistant IA (Claude Desktop, par exemple) un accès **en lecture seule** à une documentation d'aide et à une base de tickets. L'accès est contrôlé par **jeton** et par **portées**.

**Pile :** Python, SDK MCP officiel (FastMCP), SQLite, Starlette/uvicorn, pytest.

## Les 3 outils

| Outil | Rôle | Portée requise |
|---|---|---|
| `search_docs(query, limit)` | Recherche dans la documentation | `docs:read` |
| `get_ticket(ticket_id)` | Détail d'un ticket (`T-1234`) | `tickets:read` (+ `tickets:pii` pour voir nom et e-mail du demandeur, sinon masqués) |
| `list_tickets(status, priority, limit)` | Liste filtrée des tickets | `tickets:read` |

Tous les outils sont déclarés `readOnlyHint` et n'ont aucun moyen d'écrire.

## Sécurité

- **Jetons hachés** : `tokens.json` ne contient que des empreintes SHA-256, jamais le jeton. Comparaison en temps constant.
- **Portées** (`docs:read`, `tickets:read`, `tickets:pii`) : droits minimaux par jeton ; les coordonnées des demandeurs sont masquées sans `tickets:pii`.
- **Base en lecture seule imposée par SQLite** (`mode=ro`) : même une faille d'injection ne pourrait pas modifier les données (un test le vérifie).
- **Validation des entrées** : format `T-1234`, listes de valeurs autorisées, limites bornées ; requêtes SQL paramétrées.
- **Refus par défaut** : sans identité vérifiée, l'outil refuse.
- **Identité par requête** en HTTP (mode sans état) : pas de fuite d'identité entre appels (un test le vérifie).
- **Journal d'audit** JSON sur stderr : outil, appelant, arguments, résultat, durée.
- Écoute sur `127.0.0.1` uniquement ; protection contre le DNS rebinding du SDK active.

## Démarrage (Windows, invite de commandes)

```bat
cd mcp-support-server
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m pytest
python -m server.make_token --name claude-desktop --scopes docs:read,tickets:read
```
La dernière commande affiche le jeton **une seule fois** : copie-le. Elle crée `tokens.json` (ignoré par Git).

### Brancher Claude Desktop (stdio)

Ouvre `%APPDATA%\Claude\claude_desktop_config.json`, ajoute le contenu de `claude_desktop_config.example.json` en adaptant les chemins et en collant ton jeton dans `MCP_ACCESS_TOKEN`. Redémarre Claude Desktop, puis demande par exemple : « Quels sont les tickets P1 ouverts ? » ou « Comment résoudre l'erreur 691 du VPN ? ».

### Tester sans Claude Desktop

```bat
npx @modelcontextprotocol/inspector .venv\Scripts\python.exe -m server.server
```
(définis d'abord `set MCP_ACCESS_TOKEN=<ton jeton>`), ou en HTTP :

```bat
python -m server.server --transport http --port 8765
curl -X POST http://127.0.0.1:8765/mcp -H "Authorization: Bearer <jeton>" -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -d "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}"
```
Sans l'en-tête `Authorization` : réponse `401`.

## Limites et pistes

- Jeton porteur simple : pour un usage en production sur Internet, utiliser OAuth 2.1 comme le prévoit la spécification MCP.
- Pas de limitation de débit ni de rotation automatique des jetons.
- Recherche de documentation par mots-clés (pas de vecteurs) : on pourrait la brancher sur l'assistant RAG.
- Données fictives (entreprise « NovaTech »).
