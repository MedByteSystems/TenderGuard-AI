"""API locale. Toutes les opérations sur un dossier passent par une autorisation SQL."""

import os
import re
import threading
import time
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Literal

from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import delete, select, update

from . import db as d
from . import engine, rapport, workflow
from . import metier as m
from .lecture import MB


@asynccontextmanager
async def lifespan(app):
    d.init()
    yield


app = FastAPI(title="TenderGuard AI", version="4.1", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
@app.exception_handler(ValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "Paramètres invalides ou manquants."}, 422)


@app.middleware("http")
async def headers(request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit() or int(size) > (
            65 * MB if request.url.path == "/dossiers" else 65536
        ):
            return JSONResponse({"detail": "Taille de requête incorrecte."}, 413)
    r = await call_next(request)
    r.headers["Cache-Control"] = "no-store"
    r.headers["X-Content-Type-Options"] = "nosniff"
    return r


def actor(auth: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]):
    return d.who(auth.credentials)


User = Annotated[object, Depends(actor)]


class Login(BaseModel):
    name: str = Field(max_length=45)
    password: str = Field(max_length=128)


class Ask(m.Strict):
    question: str = Field(min_length=2, max_length=450)


class RPC(m.Strict):
    jsonrpc: Literal["2.0"]
    id: int
    method: Literal["tools/list", "tools/call"]
    params: dict = Field(default_factory=dict)


attempts = {}
lock = threading.Lock()


def throttle(key):
    with lock:
        now = time.monotonic()
        attempts[key] = [t for t in attempts.get(key, []) if t > now - 60]
        if len(attempts[key]) >= 8:
            raise HTTPException(429, "Trop de tentatives. Réessayer dans une minute.")
        attempts[key].append(now)


@app.get("/health")
def health():
    return {
        "service": "TenderGuard",
        "version": "4.1",
        "mode": os.getenv("TG_MODE", "local"),
        "ollama": bool(os.getenv("TG_OLLAMA_MODEL")),
        "ocr": os.getenv("TG_OCR", "1") != "0",
    }


@app.post("/login")
def login(a: Login, request: Request):
    key = (request.client.host, a.name)
    throttle(key)
    result = d.login(a.name, a.password)
    attempts.pop(key, None)
    return result


@app.post("/logout")
def logout(u: User):
    with d.db.begin() as c:
        c.execute(delete(d.sessions).where(d.sessions.c.token == u.token))
    return {"ok": True}


@app.get("/reviewers")
def reviewers(u: User):
    d.role(u, "preparateur")
    with d.db.connect() as c:
        return list(
            c.scalars(
                select(d.users.c.name)
                .where(d.users.c.role == "validateur")
                .order_by(d.users.c.name)
            )
        )


@app.get("/dossiers")
def list_cases(u: User):
    ca, vs = d.cases, d.versions
    with d.db.connect() as c:
        rows = c.execute(
            select(
                ca,
                vs.c.id.label("vid"),
                vs.c.approval,
                vs.c.returned,
                vs.c.created.label("updated"),
            )
            .join(vs, (vs.c.case_id == ca.c.id) & (vs.c.number == ca.c.latest))
            .where(d.visible(u))
            .order_by(vs.c.created.desc())
        )
        return [dict(r._mapping) for r in rows]


@app.post("/dossiers", status_code=201)
def create(
    u: User,
    asof: date = Form(),
    reglement: UploadFile | None = File(None),
    pieces: list[UploadFile] = File(default=[]),
    title: str = Form("", max_length=120),
    reviewer: str = Form("", max_length=45),
    parent: str = Form("", max_length=40),
    keep: str = Form("", max_length=150),
):
    d.role(u, "preparateur")
    files = []
    cid = d.uid()
    number = 1
    title = title.strip()
    with d.db.connect() as c:
        if parent:
            prev = d.getversion(c, u, parent)
            case = d.getcase(c, u, prev.case_id)
            if prev.number != case.latest:
                raise HTTPException(409, "Partir de la dernière version.")
            cid = case.id
            number = prev.number + 1
            title = case.title
            reviewer = case.reviewer
            ids = set(keep.split(","))
            docs = prev.record["documents"]
            for i, doc in enumerate(docs):
                if (i == 0 and not reglement) or (i and str(i) in ids):
                    raw = c.scalar(
                        select(d.sources.c.content).where(
                            d.sources.c.version == parent, d.sources.c.pos == i
                        )
                    )
                    files.append((doc["name"], raw))
        elif (
            not title
            or not reglement
            or not c.scalar(
                select(d.users.c.name).where(
                    d.users.c.role == "validateur", d.users.c.name == reviewer
                )
            )
        ):
            raise HTTPException(400, "Choisir un titre, un règlement et le validateur.")

    def incoming(f):
        name = f.filename or ""
        if (
            len(name) > 140
            or not name
            or re.search(r'[\\/:*?"<>|\x00-\x1f\u202a-\u202e]', name)
            or name.startswith(".")
        ):
            raise HTTPException(400, "Nom de fichier incorrect.")
        return name, f.file.read(15 * MB + 1)

    if reglement:
        files.insert(0, incoming(reglement))
    if len(files) + len(pieces) > 26:
        raise HTTPException(400, "Maximum 25 pièces.")
    files.extend(incoming(f) for f in pieces)
    if sum(len(raw) for name, raw in files) > 60 * MB:
        raise HTTPException(413, "Maximum 60 Mo pour la version.")
    if len({name.casefold() for name, raw in files}) != len(files):
        raise HTTPException(
            400, "Deux noms identiques. Décocher l’ancienne pièce à remplacer."
        )
    try:
        record = workflow.analyse(files, number, asof.isoformat(), authorized=True)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    vid = d.uid()
    created = d.now()
    record.update(
        title=title,
        reviewer=reviewer,
        owner=u.name,
        case_id=cid,
        id=vid,
        created=created,
    )
    with d.db.begin() as c:
        if not parent:
            c.execute(
                d.cases.insert().values(
                    id=cid,
                    title=title,
                    owner=u.name,
                    reviewer=reviewer,
                    created=created,
                    latest=number,
                )
            )
        elif (
            c.execute(
                update(d.cases)
                .where(
                    d.cases.c.id == cid,
                    d.cases.c.latest == number - 1,
                    d.cases.c.owner == u.name,
                )
                .values(latest=number)
            ).rowcount
            != 1
        ):
            raise HTTPException(409, "Version remplacée entre-temps.")
        c.execute(
            d.versions.insert().values(
                id=vid,
                case_id=cid,
                number=number,
                created=created,
                record=record,
                digest=m.fingerprint(record),
            )
        )
        c.execute(
            d.sources.insert(),
            [dict(version=vid, pos=i, content=raw) for i, (_, raw) in enumerate(files)],
        )
        d.log(c, cid, u.name, f"Analyse V{number} · {len(files)} fichiers")
    return {"id": vid, "case_id": cid, "version": number}


@app.get("/versions/{vid}")
def detail(vid: str, u: User):
    with d.db.connect() as c:
        v = d.getversion(c, u, vid)
        return dict(
            **v.record,
            approval=v.approval,
            returned=v.returned,
            digest=v.digest,
            phase_label="Rapport approuvé"
            if v.approval
            else "Corrections demandées"
            if v.returned
            else v.record["phase"],
        )


@app.get("/versions/{vid}/source/{pos}")
def original(vid: str, pos: int, u: User):
    with d.db.begin() as c:
        v = d.getversion(c, u, vid)
        raw = c.scalar(
            select(d.sources.c.content).where(
                d.sources.c.version == vid, d.sources.c.pos == pos
            )
        )
        if not raw:
            raise HTTPException(404, "Source introuvable.")
        d.log(c, v.case_id, u.name, f"Consultation V{v.number} · document {pos + 1}")
        return Response(
            raw,
            media_type="application/octet-stream",
            headers={"Content-Disposition": "attachment"},
        )


@app.get("/versions/{vid}/compare/{old}")
def compare(vid: str, old: str, u: User):
    with d.db.connect() as c:
        v = d.getversion(c, u, vid)
        before = d.getversion(c, u, old)
        if v.case_id != before.case_id or before.number >= v.number:
            raise HTTPException(400, "Choisir une version antérieure du même dossier.")
        return engine.compare(before.record["checks"], v.record["checks"])


@app.post("/versions/{vid}/search")
def search(vid: str, q: Ask, u: User):
    from .recherche import search as find

    with d.db.connect() as c:
        v = d.getversion(c, u, vid)
    with workflow.LOCK:
        try:
            return find(v.record["checklist"], q.question)
        except Exception as e:
            raise HTTPException(
                503,
                "Recherche indisponible. Vérifier le modèle ou utiliser le mode local.",
            ) from e


@app.post("/versions/{vid}/suggest")
def suggest(vid: str, u: User):
    with d.db.connect() as c:
        v = d.getversion(c, u, vid)
    try:
        return workflow.suggest(v.record["checks"])
    except Exception as ex:
        raise HTTPException(503, "Vérifier Ollama et le modèle local.") from ex


@app.get("/versions/{vid}/export/{kind}")
def export(vid: str, kind: Literal["pdf", "xlsx"], u: User):
    with d.db.begin() as c:
        v = d.getversion(c, u, vid)
        d.log(c, v.case_id, u.name, f"Export {kind} V{v.number}")
    if kind == "pdf":
        return Response(rapport.pdf(v), media_type="application/pdf")
    return Response(
        rapport.excel(v),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.get("/dossiers/{cid}/journal")
def journal(cid: str, u: User):
    with d.db.connect() as c:
        d.getcase(c, u, cid)
        return [
            dict(r._mapping)
            for r in c.execute(
                select(d.events.c.created, d.events.c.actor, d.events.c.action)
                .where(d.events.c.case_id == cid)
                .order_by(d.events.c.id.desc())
            )
        ]


@app.post("/versions/{vid}/accord")
def approval(vid: str, a: m.Approval, u: User):
    throttle(("accord", u.name))
    return m.authorize(u, vid, a)


@app.post("/mcp")
def rpc(a: RPC, u: User):
    if a.method == "tools/list":
        result = {
            "tools": [
                dict(name=k, inputSchema=v.model_json_schema())
                for k, v in m.TOOLS.items()
            ]
        }
    else:
        if (
            set(a.params) != {"name", "arguments"}
            or not isinstance(a.params["name"], str)
            or not isinstance(a.params["arguments"], dict)
        ):
            raise HTTPException(422, "Paramètres incorrects.")
        result = m.call(u, a.params["name"], a.params["arguments"])
    return {"jsonrpc": "2.0", "id": a.id, "result": result}


class ReturnRequest(m.Strict):
    reason: str = Field(min_length=8, max_length=1200)
    digest: str = Field(pattern="^[a-f0-9]{64}$")


@app.post("/versions/{vid}/return")
def return_draft(vid: str, r: ReturnRequest, u: User):
    d.role(u, "validateur")
    with d.db.begin() as c:
        v = d.getversion(c, u, vid)
        case = d.getcase(c, u, v.case_id)
        if (
            c.execute(
                update(d.cases)
                .where(d.cases.c.id == case.id, d.cases.c.latest == v.number)
                .values(latest=v.number)
            ).rowcount
            != 1
        ):
            raise HTTPException(409, "Version remplacée.")
        v = d.getversion(c, u, vid)
        m.verify(v, case, r.digest)
        c.execute(
            update(d.versions)
            .where(d.versions.c.id == vid)
            .values(returned=dict(user=u.name, at=d.now(), comment=r.reason))
        )
        c.execute(delete(d.tickets).where(d.tickets.c.version == vid))
        d.log(c, case.id, u.name, f"Corrections demandées pour V{v.number}")
    return {"ok": True}


@app.get("/versions/{vid}/preview/{pos}/{page}")
def preview(vid: str, pos: int, page: int, u: User):
    import io

    import fitz
    from PIL import Image, ImageOps

    with d.db.begin() as c:
        v = d.getversion(c, u, vid)
        if not 0 <= pos < len(v.record["documents"]) or page < 1:
            raise HTTPException(404, "Source introuvable.")
        raw = c.scalar(
            select(d.sources.c.content).where(
                d.sources.c.version == vid, d.sources.c.pos == pos
            )
        )
        name = v.record["documents"][pos]["name"].lower()
        d.log(
            c,
            v.case_id,
            u.name,
            f"Aperçu V{v.number} · document {pos + 1} · page {page}",
        )
    with workflow.LOCK:
        if name.endswith(".pdf"):
            with fitz.open(stream=raw, filetype="pdf") as doc:
                if page > len(doc):
                    raise HTTPException(404, "Page introuvable.")
                p = doc[page - 1]
                scale = min(2, 1700 / max(1, p.rect.width, p.rect.height))
                image = p.get_pixmap(matrix=fitz.Matrix(scale, scale)).tobytes("png")
        elif name.endswith((".png", ".jpg", ".jpeg")) and page == 1:
            with Image.open(io.BytesIO(raw)) as im:
                img = ImageOps.exif_transpose(im).convert("RGB")
                img.thumbnail((1600, 1600))
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                image = buf.getvalue()
        else:
            raise HTTPException(400, "Aperçu réservé aux PDF et aux images.")
    return Response(image, media_type="image/png")
