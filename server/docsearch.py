"""Recherche par mots-clés dans la documentation (fichiers .md), en lecture seule."""
import os
import re
import unicodedata
from pathlib import Path

from .auth import ROOT

DOCS_DIR = Path(os.getenv("DOCS_DIR", ROOT / "data" / "docs"))
STOP = {"le", "la", "les", "un", "une", "des", "de", "du", "et", "en", "au", "aux", "je", "mon", "ma", "mes", "que", "qui", "est", "pour", "sur", "dans", "comment", "quel", "quelle", "a", "ce", "se", "ne", "pas"}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _terms(q: str) -> list[str]:
    return [t for t in re.findall(r"\w+", _norm(q)) if len(t) > 2 and t not in STOP]


def search(query: str, limit: int = 3, docs_dir: Path | None = None) -> list[dict]:
    terms = _terms(query)
    if not terms:
        return []
    results = []
    for path in sorted((docs_dir or DOCS_DIR).glob("*.md")):
        text = path.read_text(encoding="utf-8")
        low = _norm(text)
        score = sum(low.count(t) for t in terms)
        if score == 0:
            continue
        pos = min((low.find(t) for t in terms if t in low), default=0)
        start = max(0, pos - 80)
        results.append(
            {
                "doc": path.name,
                "score": score,
                "excerpt": re.sub(r"\s+", " ", text[start : start + 300]).strip(),
            }
        )
    return sorted(results, key=lambda r: -r["score"])[:limit]
