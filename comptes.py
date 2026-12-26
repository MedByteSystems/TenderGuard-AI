"""Administration locale. Les mots de passe ne sont jamais des arguments de commande."""

import argparse
import getpass

from sqlalchemy import select

from backend import db


def create(name, role, reset=False):
    while True:
        print(
            f"Compte {name} ({role}). Saisie masquée, 12 caractères minimum.",
            flush=True,
        )
        password = getpass.getpass("Mot de passe : ")
        if 12 <= len(password) <= 128 and password == getpass.getpass("Confirmer : "):
            db.add_user(name, role, password, reset)
            break
        print("Trop court ou confirmation différente. Recommencer.")


def setup():
    db.init()
    for role in ["preparateur", "validateur"]:
        with db.db.connect() as c:
            exists = c.scalar(select(db.users.c.name).where(db.users.c.role == role))
        if not exists:
            create(role, role)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("name", nargs="?")
    a.add_argument("role", choices=["preparateur", "validateur"], nargs="?")
    a.add_argument("--reset", action="store_true")
    args = a.parse_args()
    db.init()
    if args.name and args.role:
        create(args.name, args.role, args.reset)
    else:
        setup()
