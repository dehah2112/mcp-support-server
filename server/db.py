"""Base SQLite des tickets. Le serveur l'ouvre TOUJOURS en lecture seule (mode=ro)."""
import os
import sqlite3
from pathlib import Path

from .auth import ROOT

DB_PATH = Path(os.getenv("TICKETS_DB", ROOT / "data" / "tickets.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL, priority TEXT NOT NULL,
  category TEXT NOT NULL, requester_name TEXT NOT NULL, requester_email TEXT NOT NULL,
  created_at TEXT NOT NULL, description TEXT NOT NULL, resolution TEXT
);
"""

SEED = [
    ("T-1001", "Erreur 691 sur le VPN", "closed", "P2", "Réseau", "Amine B.", "amine.b@novatech.example", "2026-12-01", "Impossible de se connecter au VPN, erreur 691.", "Mot de passe expiré : réinitialisé via le portail self-service."),
    ("T-1002", "Imprimante IMP-ETAGE2 en panne", "in_progress", "P3", "Matériel", "Sonia K.", "sonia.k@novatech.example", "2026-12-03", "Bourrage papier récurrent.", None),
    ("T-1003", "Messagerie hors service pour tout le service finance", "open", "P1", "Messagerie", "Karim T.", "karim.t@novatech.example", "2026-12-04", "Outlook ne se synchronise plus depuis 8 h.", None),
    ("T-1004", "Demande d'un second écran", "open", "P3", "Matériel", "Leila M.", "leila.m@novatech.example", "2026-12-05", "Besoin d'un écran 27 pouces.", None),
    ("T-1005", "Compte verrouillé", "closed", "P2", "Compte", "Yassine R.", "yassine.r@novatech.example", "2026-12-06", "5 tentatives échouées.", "Déverrouillé après 15 minutes."),
    ("T-1006", "E-mail suspect reçu", "closed", "P2", "Sécurité", "Nadia H.", "nadia.h@novatech.example", "2026-12-07", "Message de phishing reçu.", "Signalé et supprimé ; rappel des consignes envoyé."),
    ("T-1007", "Wi-Fi lent au 3e étage", "in_progress", "P3", "Réseau", "Omar S.", "omar.s@novatech.example", "2026-12-08", "Débit très faible près de la salle de réunion.", None),
    ("T-1008", "Portable volé", "in_progress", "P1", "Matériel", "Ines D.", "ines.d@novatech.example", "2026-12-09", "Ordinateur volé dans un taxi.", None),
    ("T-1009", "Quota d'impression dépassé", "open", "P3", "Impression", "Hatem Z.", "hatem.z@novatech.example", "2026-12-10", "Demande d'augmentation du quota.", None),
    ("T-1010", "Installation d'un logiciel de dessin", "open", "P3", "Logiciel", "Mariem A.", "mariem.a@novatech.example", "2026-12-11", "Besoin d'un outil de dessin pour le marketing.", None),
    ("T-1011", "VPN coupé toutes les heures", "open", "P2", "Réseau", "Walid C.", "walid.c@novatech.example", "2026-12-12", "Déconnexions fréquentes en télétravail.", None),
    ("T-1012", "Accès au dossier partagé RH refusé", "closed", "P2", "Compte", "Sarra L.", "sarra.l@novatech.example", "2026-12-13", "Erreur d'accès refusé.", "Droits ajoutés après validation du responsable."),
]


def seed(path: Path = DB_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    con.executemany("INSERT OR REPLACE INTO tickets VALUES (?,?,?,?,?,?,?,?,?,?)", SEED)
    con.commit()
    con.close()


def connect_ro(path: Path | None = None) -> sqlite3.Connection:
    p = Path(path or DB_PATH)
    if not p.exists():
        seed(p)
    con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)  # lecture seule imposée par SQLite
    con.row_factory = sqlite3.Row
    return con


if __name__ == "__main__":
    seed()
    print(f"Base créée : {DB_PATH}")
