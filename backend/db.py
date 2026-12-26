"""Transactions SQL locales ou PostgreSQL. Un utilisateur voit ses dossiers ou ceux qui lui sont affectés."""

import hashlib
import os
import re
import secrets
import time
from pathlib import Path
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException
from sqlalchemy import (
    JSON,
    Float,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    create_engine,
    delete,
    select,
    update,
)
from sqlalchemy import Column as C

ROOT = Path(os.getenv("TG_DATA", Path(__file__).resolve().parents[1] / "data"))
ROOT.mkdir(parents=True, exist_ok=True)
URL = (
    os.getenv("TG_DATABASE_URL")
    or "sqlite:///" + (ROOT / "tenderguard.db").resolve().as_posix()
)
db = create_engine(
    URL,
    pool_pre_ping=True,
    **(
        {"connect_args": {"check_same_thread": False, "timeout": 30}}
        if URL.startswith("sqlite")
        else {}
    ),
)
meta = MetaData()
users = Table(
    "users",
    meta,
    C("name", String, primary_key=True),
    C("role", String, nullable=False),
    C("password", String, nullable=False),
)
sessions = Table(
    "sessions",
    meta,
    C("token", String, primary_key=True),
    C("name", String),
    C("expires", Float),
)
cases = Table(
    "cases",
    meta,
    C("id", String, primary_key=True),
    C("title", String),
    C("owner", String),
    C("reviewer", String),
    C("latest", Integer),
    C("created", String),
)
versions = Table(
    "versions",
    meta,
    C("id", String, primary_key=True),
    C("case_id", String, index=True),
    C("number", Integer),
    C("created", String),
    C("record", JSON),
    C("digest", String),
    C("approval", JSON),
    C("returned", JSON),
    UniqueConstraint("case_id", "number"),
)
sources = Table(
    "sources",
    meta,
    C("version", String, primary_key=True),
    C("pos", Integer, primary_key=True),
    C("content", LargeBinary),
)
tickets = Table(
    "tickets",
    meta,
    C("token", String, primary_key=True),
    C("version", String),
    C("name", String),
    C("session", String),
    C("digest", String),
    C("expires", Float),
    C("comment", String),
)
events = Table(
    "events",
    meta,
    C("id", Integer, primary_key=True),
    C("case_id", String, index=True),
    C("actor", String),
    C("action", String),
    C("created", String),
)
ph = PasswordHasher()


def init():
    meta.create_all(db)


def now():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def uid():
    return str(uuid4())


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_ok(encoded, password):
    try:
        return ph.verify(encoded, password)
    except VerificationError:
        return False


def add_user(name, role, password, reset=False):
    if (
        not re.fullmatch("[a-z0-9_.-]{3,45}", name)
        or role not in ("preparateur", "validateur")
        or not 12 <= len(password) <= 128
    ):
        raise ValueError(
            "Identifiant simple de 3 à 45 caractères, mot de passe de 12 à 128 caractères."
        )
    with db.begin() as c:
        old = c.execute(select(users).where(users.c.name == name)).first()
        if old:
            if not reset or role != old.role:
                raise ValueError(
                    "Compte déjà créé. Pour réinitialiser, conserver le même rôle."
                )
            c.execute(
                update(users)
                .where(users.c.name == name)
                .values(password=ph.hash(password))
            )
            c.execute(delete(sessions).where(sessions.c.name == name))
        else:
            c.execute(
                users.insert().values(name=name, role=role, password=ph.hash(password))
            )


def login(name, password):
    with db.begin() as c:
        u = c.execute(select(users).where(users.c.name == name)).first()
        if not u or not password_ok(u.password, password):
            raise HTTPException(401, "Identifiants incorrects.")
        token = secrets.token_urlsafe(36)
        c.execute(delete(sessions).where(sessions.c.expires < time.time()))
        c.execute(
            sessions.insert().values(
                token=digest(token), name=name, expires=time.time() + 8 * 3600
            )
        )
        return dict(name=name, role=u.role, token=token)


def who(token):
    with db.connect() as c:
        u = c.execute(
            select(users.c.name, users.c.role, sessions.c.token)
            .join(sessions, users.c.name == sessions.c.name)
            .where(sessions.c.token == digest(token), sessions.c.expires > time.time())
        ).first()
        if not u:
            raise HTTPException(401, "Connexion requise ou expirée.")
        return u


def role(u, wanted):
    if u.role != wanted:
        raise HTTPException(403, "Action réservée au " + wanted + ".")


def visible(u):
    return (cases.c.owner == u.name) | (cases.c.reviewer == u.name)


def getcase(c, u, cid):
    d = c.execute(select(cases).where(cases.c.id == cid, visible(u))).first()
    if not d:
        raise HTTPException(404, "Dossier introuvable.")
    return d


def getversion(c, u, vid):
    v = c.execute(
        select(versions)
        .join(cases, cases.c.id == versions.c.case_id)
        .where(versions.c.id == vid, visible(u))
    ).first()
    if not v:
        raise HTTPException(404, "Version introuvable.")
    return v


def log(c, cid, name, action):
    c.execute(
        events.insert().values(case_id=cid, actor=name, action=action, created=now())
    )
