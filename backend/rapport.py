"""Export lisible et matrice Excel sans formules actives."""

from io import BytesIO
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer


def cite(c):
    if not c:
        return "—"
    return (
        f"{c['document']} · {c['location_type']} {c['location']}"
        + (" · OCR" if c["ocr"] else "")
        + " — "
        + c["excerpt"]
    )


def pdf(v):
    rec = v.record
    a = v.approval
    b = BytesIO()
    doc = SimpleDocTemplate(
        b,
        pagesize=A4,
        leftMargin=42,
        rightMargin=42,
        topMargin=65,
        bottomMargin=55,
        title="TenderGuard | Pré-contrôle",
    )

    def p(s, size=9, color="#183749"):
        return Paragraph(
            escape(str(s)).replace("\n", "<br/>"),
            ParagraphStyle(
                "body",
                fontName="Helvetica-Bold" if size >= 11 else "Helvetica",
                fontSize=size,
                textColor=color,
                leading=size * 1.36,
                spaceAfter=5,
                splitLongWords=True,
            ),
        )

    def page(c, d):
        c.setFillColorRGB(0.04, 0.18, 0.24)
        c.rect(0, 799, 600, 45, fill=1, stroke=0)
        c.setFillColorRGB(1, 1, 1)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(42, 816, "TENDERGUARD    /    RAPPORT DE PRÉ-CONTRÔLE")
        c.setFont("Helvetica", 9)
        c.drawRightString(
            552, 816, ("APPROUVÉ" if a else "BROUILLON") + f"    /    V{v.number}"
        )
        c.setFillColorRGB(0.18, 0.31, 0.36)
        c.setFont("Helvetica", 8)
        c.drawString(
            42,
            28,
            "Usage interne    /    Aide à la revue, sans certification ni dépôt automatique.",
        )
        c.drawRightString(552, 28, f"Page {d.page}")

    story = [
        p(rec["title"], 18),
        p(
            f"Préparé par {rec['owner']}   |   Attribué à {rec['reviewer']}   |   Date de référence {rec['asof']}"
        ),
        p(rec["summary"], 11, "#00776c"),
        p("Empreinte SHA-256 du dossier analysé   " + v.digest, 8),
    ]
    if a:
        story += [
            p(f"Rapport approuvé par {a['user']} le {a['at']}", 11),
            p(a["comment"]),
        ]
    if v.returned:
        story += [
            p("Corrections demandées par " + v.returned["user"], 11),
            p(v.returned["comment"]),
        ]
    for d in rec["documents"]:
        for w in d["warnings"]:
            story.append(p(w, 9, "#924512"))
    story.append(Spacer(1, 12))
    for i, r in enumerate(rec["checks"], 1):
        story.append(
            KeepTogether(
                [
                    p(
                        f"{i:02}   {r['label']}   /   {r['status']}",
                        11,
                        "#a03c22" if r["status"] == "Anomalie" else "#125564",
                    ),
                    p(r["note"]),
                    p("Exigence   " + cite(r["source"]), 9, "#476177"),
                ]
            )
        )
        for proof in r["proof"]:
            story.append(p("Preuve   " + cite(proof)))
        story.append(Spacer(1, 7))
    story.append(p("Documents contrôlés", 13))
    for d in rec["documents"]:
        story.append(p(d["name"] + "  |  SHA-256 " + d["sha256"], 8))
    doc.build(story, onFirstPage=page, onLaterPages=page)
    return b.getvalue()


def excel(v):
    w = Workbook()
    s = w.active
    s.title = "Contrôles"
    s.freeze_panes = "C2"
    s.append(
        [
            "Code",
            "Contrôle",
            "Statut",
            "Commentaire",
            "Exigence",
            "Preuves",
            "Version",
            "Date cible",
            "Responsable",
            "Suivi",
        ]
    )
    for r in v.record["checks"]:
        s.append(
            [
                r["code"],
                r["label"],
                r["status"],
                r["note"],
                cite(r["source"]),
                "\n".join(map(cite, r["proof"])),
                v.number,
                v.record["asof"],
                "",
                "",
            ]
        )
    for col, width in zip("ABCDEFGHIJ", [22, 32, 24, 48, 54, 62, 12, 18, 21, 25]):
        s.column_dimensions[col].width = width
    for i, row in enumerate(s.rows, 1):
        s.row_dimensions[i].height = (
            28 if i == 1 else min(400, 55 + 17 * row[5].value.count("\n"))
        )
        for c in row:
            if isinstance(c.value, str):
                c.data_type = "s"
            c.alignment = Alignment(wrap_text=True, vertical="center")
            if i == 1:
                c.fill = PatternFill("solid", fgColor="10384B")
                c.font = Font(bold=True, color="FFFFFF")
            elif i % 2 == 0:
                c.fill = PatternFill("solid", fgColor="E7F4F3")
    s.auto_filter.ref = s.dimensions
    b = BytesIO()
    w.save(b)
    return b.getvalue()
