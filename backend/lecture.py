"""Lecture bornée et provenance des passages. Les fichiers reçus restent des données."""

import io
import os
import unicodedata
import zipfile
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

import fitz
from docx import Document
from openpyxl import load_workbook
from PIL import Image, ImageOps

MB = 1024**2
EXT = {".pdf", ".docx", ".xlsx", ".png", ".jpg", ".jpeg"}


def norm(s):
    return " ".join(
        "".join(
            c
            for c in unicodedata.normalize("NFKD", str(s).casefold())
            if not unicodedata.combining(c)
        )
        .replace("’", "'")
        .split()
    )


@lru_cache(maxsize=1)
def reader():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)


def ocr(image):
    import numpy as np

    image.thumbnail((2100, 2100))
    lines, _ = reader()(np.array(image.convert("RGB"))[:, :, ::-1].copy())
    return "\n".join(t for _, t, s in lines or [] if float(s) >= 0.70)


def office(raw, expected):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if (
            len(z.filelist) > 1500
            or sum(i.file_size for i in z.filelist) > 45 * MB
            or expected not in z.namelist()
        ):
            raise ValueError("Document Office invalide ou trop volumineux.")
        for name in z.namelist():
            if (
                name.lower().endswith((".bin", ".exe", ".vbs"))
                or "/embeddings/" in name
            ):
                raise ValueError("Contenu actif ou incorporé refusé.")
            if (
                name.endswith((".xml", ".rels"))
                and b"<!DOCTYPE" in z.read(name).upper()
            ):
                raise ValueError("XML non pris en charge.")


def extract(name, raw, version, role, *, use_ocr=True, budget=None):
    ext = Path(name).suffix.lower()
    if ext not in EXT or not 0 < len(raw) <= 15 * MB:
        raise ValueError("Format ou taille incorrecte (15 Mo maximum).")
    if role == "reglement" and ext == ".xlsx":
        raise ValueError(
            "Le règlement doit être un PDF, une image ou un document Word."
        )
    chunks = []
    warnings = []
    budget = budget if budget is not None else [20, 5000]

    def add(kind, loc, txt, scan=False):
        for line in txt.splitlines():
            line = "".join(c for c in line.strip() if c.isprintable() or c == "\t")
            for k in range(0, len(line), 900):
                t = line[k : k + 900].strip()
                if not t:
                    continue
                budget[1] -= 1
                if budget[1] < 0:
                    raise ValueError("Limite de 5 000 passages par version.")
                chunks.append(
                    dict(
                        id=str(uuid4()),
                        document=name,
                        role=role,
                        version=version,
                        location_type=kind,
                        location=str(loc),
                        excerpt=t,
                        ocr=scan,
                    )
                )

    def scan_page(image, n):
        if use_ocr and budget[0] > 0 and os.getenv("TG_OCR", "1") != "0":
            budget[0] -= 1
            try:
                txt = ocr(image)
            except Exception:
                txt = ""
            if txt:
                add("page", n, txt, True)
                warnings.append(
                    f"{name} · page {n} lue par OCR. Vérifier visuellement les valeurs."
                )
                return
        warnings.append(
            f"{name} · page {n} illisible ou OCR indisponible. Contrôle manuel nécessaire."
        )

    if ext == ".pdf":
        if not raw.startswith(b"%PDF-"):
            raise ValueError("En-tête PDF incorrect.")
        with fitz.open(stream=raw, filetype="pdf") as doc:
            if doc.needs_pass or not 0 < len(doc) <= 100 or doc.embfile_count():
                raise ValueError("PDF protégé, joint ou hors limite de 100 pages.")
            for n, p in enumerate(doc, 1):
                txt = p.get_text(sort=True).strip()
                if txt:
                    add("page", n, txt)
                if len(txt) < 20 and p.get_images() and budget[0] > 0 and use_ocr:
                    z = min(2.2, 2000 / max(1, p.rect.width, p.rect.height))
                    pix = p.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False)
                    scan_page(
                        Image.frombytes("RGB", (pix.width, pix.height), pix.samples), n
                    )
                elif not txt:
                    warnings.append(f"{name} · page {n} illisible.")
    elif ext in (".jpg", ".jpeg", ".png"):
        with Image.open(io.BytesIO(raw)) as im:
            if (
                im.format != ("PNG" if ext == ".png" else "JPEG")
                or im.width * im.height > 16_000_000
            ):
                raise ValueError("Format image incorrect ou plus de 16 mégapixels.")
            scan_page(ImageOps.exif_transpose(im), 1)
    elif ext == ".docx":
        office(raw, "word/document.xml")
        doc = Document(io.BytesIO(raw))
        for i, p in enumerate(doc.paragraphs, 1):
            add("paragraphe", i, p.text)
        for i, table in enumerate(doc.tables, 1):
            for j, row in enumerate(table.rows, 1):
                add("tableau", f"{i} L{j}", " | ".join(c.text for c in row.cells))
    else:
        office(raw, "xl/workbook.xml")
        wb = load_workbook(
            io.BytesIO(raw), read_only=True, data_only=False, keep_links=False
        )
        try:
            if len(wb.worksheets) > 12:
                raise ValueError("Maximum 12 feuilles.")
            for ws in wb.worksheets:
                if (ws.max_row or 0) > 2500 or (ws.max_column or 0) > 60:
                    raise ValueError("Limite Excel de 2 500 lignes et 60 colonnes.")
                for j, row in enumerate(
                    ws.iter_rows(max_col=60, max_row=2500, values_only=True), 1
                ):
                    vals = ["" if c is None else str(c) for c in row]
                    if any(vals):
                        add(
                            "feuille", f"{ws.title} L{j}", " | ".join(vals).rstrip(" |")
                        )
        finally:
            wb.close()
    if not chunks:
        warnings.append(f"{name} · aucun texte exploitable.")
    return chunks, warnings
