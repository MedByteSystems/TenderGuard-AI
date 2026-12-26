"""Sauvegarde cohérente d'une installation SQLite, dans un dossier protégé par l'opérateur."""

import argparse
import os
import sqlite3
from datetime import datetime
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination", type=Path, help="Dossier de sauvegarde hors du projet"
    )
    target = parser.parse_args().destination.resolve()
    project = Path(__file__).resolve().parent
    if os.getenv("TG_DATABASE_URL"):
        parser.error("Utiliser les outils du serveur SQL configuré.")
    source = Path(os.getenv("TG_DATA", project / "data")).resolve() / "tenderguard.db"
    if not source.is_file() or target.is_relative_to(project):
        parser.error("Base introuvable ou destination dans le projet.")
    target.mkdir(parents=True, exist_ok=True)
    copy = target / datetime.now().strftime("tenderguard_%Y%m%d_%H%M%S_%f.db")
    with copy.open("xb"):
        pass
    try:
        with (
            sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as src,
            sqlite3.connect(copy) as dst,
        ):
            src.backup(dst)
            if dst.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("Copie non validée.")
    finally:
        if "src" in locals():
            src.close()
        if "dst" in locals():
            dst.close()
    print("Sauvegarde vérifiée", copy)


if __name__ == "__main__":
    main()
