"""Sous-ensemble MCP simulé, authentification héritée de l'API et vérifiée à chaque appel."""

import json
import secrets
import time
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, update

from . import db as d


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    digest: str = Field(pattern="^[a-f0-9]{64}$")
    comment: str = Field(min_length=8, max_length=1200)
    password: str = Field(min_length=12, max_length=128)
    confirm: Literal[True]


class VersionQuery(Strict):
    dossier_id: str = Field(max_length=40)


class ReqQuery(Strict):
    tender_id: str = Field(max_length=40)


class Save(VersionQuery):
    report: str = Field(pattern="^[a-f0-9]{64}$")
    approval_token: str = Field(min_length=32, max_length=128)


TOOLS = {
    "get_document_requirements": ReqQuery,
    "get_dossier_versions": VersionQuery,
    "save_audit_report": Save,
}


def fingerprint(record):
    return d.digest(
        json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    )


def verify(v, case, h):
    if (
        v.approval
        or v.returned
        or v.number != case.latest
        or v.digest != h
        or fingerprint(v.record) != h
    ):
        raise HTTPException(
            409, "Version ancienne, modifiée, renvoyée ou déjà approuvée."
        )


def authorize(u, vid, a):
    d.role(u, "validateur")
    if len(a.comment.strip()) < 8:
        raise HTTPException(422, "Préciser les observations.")
    with d.db.begin() as c:
        v = d.getversion(c, u, vid)
        case = d.getcase(c, u, v.case_id)
        verify(v, case, a.digest)
        if not d.password_ok(
            c.scalar(select(d.users.c.password).where(d.users.c.name == u.name)),
            a.password,
        ):
            raise HTTPException(403, "Confirmation du mot de passe incorrecte.")
        token = secrets.token_urlsafe(40)
        c.execute(
            delete(d.tickets).where(
                (d.tickets.c.expires < time.time()) | (d.tickets.c.version == vid)
            )
        )
        c.execute(
            d.tickets.insert().values(
                token=d.digest(token),
                version=vid,
                name=u.name,
                session=u.token,
                digest=a.digest,
                expires=time.time() + 120,
                comment=a.comment,
            )
        )
        d.log(c, case.id, u.name, f"Accord explicite V{v.number}")
        return {"approval_token": token}


def call(u, name, args):
    if name not in TOOLS:
        raise HTTPException(403, "Outil non autorisé.")
    a = TOOLS[name].model_validate(args)
    with d.db.begin() as c:
        cid = a.tender_id if name == "get_document_requirements" else a.dossier_id
        case = d.getcase(c, u, cid)
        vs = d.versions
        if name == "get_dossier_versions":
            return [
                dict(
                    id=v.id,
                    version=v.number,
                    created=v.created,
                    approved=bool(v.approval),
                )
                for v in c.execute(
                    select(vs.c.id, vs.c.number, vs.c.created, vs.c.approval)
                    .where(vs.c.case_id == cid)
                    .order_by(vs.c.number.desc())
                )
            ]
        if name == "get_document_requirements":
            return c.scalar(
                select(vs.c.record).where(
                    vs.c.case_id == cid, vs.c.number == case.latest
                )
            )["checklist"]
        d.role(u, "validateur")
        if case.reviewer != u.name or case.owner == u.name:
            raise HTTPException(403, "Validateur affecté uniquement.")
        # Verrou transactionnel partagé avec la création d’une nouvelle version.
        if (
            c.execute(
                update(d.cases)
                .where(d.cases.c.id == cid, d.cases.c.latest == case.latest)
                .values(latest=case.latest)
            ).rowcount
            != 1
        ):
            raise HTTPException(409, "Actualiser le dossier.")
        v = c.execute(
            select(vs).where(vs.c.case_id == cid, vs.c.number == case.latest)
        ).one()
        verify(v, case, a.report)
        t = d.tickets
        permit = c.execute(
            select(t).where(
                t.c.token == d.digest(a.approval_token),
                t.c.session == u.token,
                t.c.name == u.name,
                t.c.version == v.id,
                t.c.digest == v.digest,
                t.c.expires > time.time(),
            )
        ).first()
        if not permit:
            raise HTTPException(403, "Accord absent, différent ou expiré.")
        approval = dict(
            user=u.name, comment=permit.comment, at=d.now(), digest=v.digest
        )
        c.execute(update(vs).where(vs.c.id == v.id).values(approval=approval))
        c.execute(delete(t).where(t.c.version == v.id))
        d.log(c, cid, u.name, f"Rapport V{v.number} approuvé · {v.digest[:12]}")
        return approval
