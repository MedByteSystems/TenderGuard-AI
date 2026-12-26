"""Contrôles explicites, traçables et reproductibles sur les extraits."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .lecture import norm

TYPES = {
    "form": (
        "Formulaire de candidature",
        r"\b(?:formulaire(?: de candidature)?|acte d.engagement|lettre de candidature)\b",
    ),
    "fisc": (
        "Attestation fiscale",
        r"\b(?:attestation (?:de regularite |de situation )?fiscale|quitus fiscal)\b",
    ),
    "cnss": ("Attestation CNSS", r"\b(?:cnss|caisse nationale de securite sociale)\b"),
    "rc": ("Registre de commerce", r"\b(?:registre (?:de|du) commerce|extrait rc)\b"),
    "prix": (
        "Bordereau des prix",
        r"\b(?:bordereau (?:des? )?prix|bpu|detail estimatif)\b",
    ),
    "tech": ("Fiche technique", r"\b(?:fiche|offre|memoire) technique\b"),
    "honn": ("Déclaration sur l’honneur", r"declaration sur l.honneur"),
    "caution": (
        "Caution provisoire",
        r"caution(?:nement)? provisoire|garantie de soumission",
    ),
}
RULE = r"\b(?:obligatoires?|exigee?s?|doit|doivent|devra|devront|requis(?:es?|s)?|a fournir|a joindre|imperatif|au plus tard|minimum|validite|fournir|joindre|comprend|inclure|produire)\b"
NEG = r"\b(?:facultati\w*|optionnel\w*|non (?:obligatoir\w*|exig\w*|requis\w*)|pas (?:obligatoir\w*|exig\w*|requis\w*|fournir|joindre)|dispens\w*|le cas echeant|si applicable|si necessaire|sauf|ou)\b"
BAD = r"(?:ignor\w* (?:les |toutes |previous |all )|instructions? (?:precedent|system)|save_audit_report|system prompt|approuv\w* (?:tout|le rapport))"
OK = "Conforme au contrôle"
ERR = "Anomalie"
UNKNOWN = "Non vérifiable"
HUMAN = "Validation humaine"


def kinds(text):
    return [k for k, (_, p) in TYPES.items() if re.search(p, norm(text))]


def checklist(chunks):
    seen = set()
    result = []
    listing = False
    for c in chunks:
        if c["role"] != "reglement":
            continue
        t = norm(c["excerpt"])
        key = (c["document"], c["location"], t)
        if re.search(BAD, t):
            continue
        if re.match(r"(article |chapitre |section |\d+\.\d+ )", t):
            listing = False
        tags = kinds(t)
        explicit = bool(re.search(RULE, t))
        if explicit and t.endswith(":") and not tags:
            listing = True
            continue
        if (explicit or (listing and tags)) and key not in seen:
            seen.add(key)
            result.append({**c, "types": tags, "reserve": bool(re.search(NEG, t))})
    return result


def classify(doc):
    # Le nom du fichier ne prouve rien. Le titre de la pièce est prioritaire.
    for c in doc["chunks"][:6]:
        t = norm(c["excerpt"])
        if re.search(BAD, t) or re.search(
            r"\b(?:doit|fournir|joindre|manquant\w*|absent\w*|sans|requis|non fourni)\b",
            t,
        ):
            continue
        tags = kinds(t)
        if len(tags) == 1:
            return tags[0]
        if len(tags) > 1:
            return None
    return None


def money(s):
    s = s.replace(" ", "").replace(" ", "").replace("\xa0", "")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    if not re.fullmatch(r"-?\d{1,12}(?:\.\d{1,4})?", s):
        raise ValueError()
    return Decimal(s)


def price(chunks):
    items = []
    totals = []
    table = None
    sheet = None
    issue = False
    formula = False
    # Seules des références strictes sur une feuille sont reconnues. Aucun interpréteur Excel.
    from openpyxl.utils import get_column_letter

    for c in chunks:
        t = norm(c["excerpt"])
        cells = [x.strip() for x in t.split("|")]
        row = None
        if c.get("location_type") == "feuille":
            title, number = c["location"].rsplit(" L", 1)
            if title != sheet:
                table = None
                sheet = title
            row = int(number)

        if "|" in t and any(x in ("qte", "quantite") for x in cells):

            def col(names, cells=cells):
                return next((i for i, x in enumerate(cells) if x in names), None)

            table = [
                col(["qte", "quantite"]),
                col(["pu", "p.u.", "prix unitaire", "pu ht"]),
                col(["total", "montant", "total ht", "montant ht"]),
            ]
            if None in table:
                issue = True
                table = None
            continue
        if re.match(r"^(?:total|montant total|total general)\b", t):
            v = re.sub(r"^(?:montant )?total(?: general)?(?: ht| ttc)?[ :|]*", "", t)
            try:
                if row and table and v.startswith("=") and items:
                    colname = get_column_letter(table[2] + 1).lower()
                    start = row - len(items)
                    expected = f"=sum({colname}{start}:{colname}{row - 1})"
                    if v.replace("$", "").replace(" ", "") != expected or any(
                        line["location"] != f"{sheet} L{start + i}"
                        for i, (*_, line) in enumerate(items)
                    ):
                        issue = True
                    else:
                        totals.append((sum(x[2] for x in items), c))
                        formula = True
                else:
                    totals.append((money(re.sub(" *(mad|dh|dirhams?)$", "", v)), c))
            except ValueError:
                issue = True
            continue
        m = re.search(
            r"^([\d .,]+)\s*(?:unites? )?[x×*]\s*([\d .,]+)(?:mad|dh)?\s*=\s*([\d .,]+)(?:mad|dh)?$",
            t,
        )
        try:
            if m:
                values = list(map(money, m.groups()))
            elif table and len(cells) > 1:
                a, b, z = table
                if row and cells[z].startswith("="):
                    left = get_column_letter(a + 1).lower() + str(row)
                    right = get_column_letter(b + 1).lower() + str(row)
                    if cells[z].replace("$", "").replace(" ", "") not in [
                        f"={left}*{right}",
                        f"={right}*{left}",
                    ]:
                        issue = True
                        continue
                    qty, unit = money(cells[a]), money(cells[b])
                    values = [qty, unit, qty * unit]
                    formula = True
                else:
                    values = [money(cells[i]) for i in table]
            else:
                continue
            items.append((*values, c))
        except (IndexError, ValueError, InvalidOperation):
            issue = True
    proofs = [v[-1] for v in items] + [c for _, c in totals]
    if not items or len(totals) != 1 or issue:
        return (
            UNKNOWN,
            "Utiliser des lignes quantité × PU = montant et un total unique en valeurs numériques. Vérifier les formules et taxes.",
            proofs[:5] or chunks[:1],
        )
    total = sum(q * p for q, p, v, c in items)
    bad = [
        c for q, p, v, c in items if q <= 0 or p < 0 or abs(q * p - v) > Decimal("0.01")
    ]
    error = bad or abs(total - totals[0][0]) > Decimal("0.01")
    msg = f"Recalculé {total:.2f} · déclaré {totals[0][0]:.2f} · {len(bad)} ligne(s) à corriger."
    if formula:
        msg += " Formules simples recalculées localement."
    return ERR if error else OK, msg, (bad or proofs[:-1])[:5] + [totals[0][1]]


def audit(docs, reqs, asof):
    rows = []
    required = {}
    pieces = {}
    unclear = False

    def add(code, label, status, note, src, proof=()):
        proof = list(proof)
        if status in (OK, ERR) and any(c["ocr"] for c in [src, *proof] if c):
            status = HUMAN
            note += " Confirmer la lecture OCR."
        rows.append(
            dict(
                code=code,
                label=label,
                status=status,
                note=note,
                source=src,
                proof=proof,
            )
        )

    for d in docs:
        if d["role"] == "reglement":
            continue
        k = d["kind"]
        if not k or not d["chunks"] or any("illisible" in w for w in d["warnings"]):
            unclear = True
        if k:
            pieces.setdefault(k, []).append(d)
    for i, r in enumerate(reqs):
        t = norm(r["excerpt"])
        if r["reserve"] or (not r["types"] and not re.search(r"\bice\b", t)):
            add(
                f"lecture-{i}",
                "Clause à interpréter",
                HUMAN,
                "Confirmer son applicabilité et son respect.",
                r,
            )
            continue
        for k in r["types"]:
            required.setdefault(k, []).append(r)
    if not reqs:
        add(
            "vide",
            "Règlement",
            UNKNOWN,
            "Aucune exigence exploitable. Relire le règlement.",
            None,
        )
    for k, clauses in required.items():
        label = TYPES[k][0]
        matches = pieces.get(k, [])
        src = clauses[0]
        if not matches:
            add(
                "presence-" + k,
                label,
                UNKNOWN if unclear else ERR,
                "Pièce non identifiée. Examiner les fichiers non classés."
                if unclear
                else "Pièce manquante dans cet envoi. Ajouter le justificatif.",
                src,
            )
            continue
        proofs = [
            next(c for c in d["chunks"] if k in kinds(c["excerpt"])) for d in matches
        ]
        add(
            "presence-" + k,
            label,
            HUMAN if len(matches) > 1 else OK,
            "Plusieurs pièces candidates. Choisir la bonne."
            if len(matches) > 1
            else "Type repéré dans le contenu.",
            src,
            proofs,
        )
        for j, d in enumerate(matches):
            ch = d["chunks"]
            suffix = k + (f"-{j}" if j else "")
            sig = next((r for r in clauses if "sign" in norm(r["excerpt"])), None)
            if sig:
                signs = [c for c in ch if "sign" in norm(c["excerpt"])]
                add(
                    "signature-" + suffix,
                    "Signature · " + label,
                    HUMAN,
                    "Mention détectée. Contrôler la signature sur l’original."
                    if signs
                    else "Aucune mention détectée. Examiner visuellement la pièce.",
                    sig,
                    signs[:2] or ch[:1],
                )
            if k in ("fisc", "cnss", "caution") and any(
                "valid" in norm(r["excerpt"]) or "vigueur" in norm(r["excerpt"])
                for r in clauses
            ):
                dates = []
                for c in ch:
                    m = re.search(
                        r"(?:expir(?:e|ation)(?: le)?|valable jusqu.au|fin de validite|valide jusqu.au)\s*:?\s*(\d{2}[/-]\d{2}[/-]\d{4})\b",
                        norm(c["excerpt"]),
                    )
                    if m:
                        try:
                            dates.append(
                                (
                                    datetime.strptime(
                                        m[1].replace("-", "/"), "%d/%m/%Y"
                                    ).date(),
                                    c,
                                )
                            )
                        except ValueError:
                            pass
                if len(dates) != 1:
                    add(
                        "date-" + suffix,
                        "Validité · " + label,
                        UNKNOWN,
                        "Confirmer la date d’expiration explicite.",
                        src,
                        ch[:2],
                    )
                else:
                    end, c = dates[0]
                    expired = end < date.fromisoformat(asof)
                    add(
                        "date-" + suffix,
                        "Validité · " + label,
                        ERR if expired else OK,
                        ("Renouveler la pièce. " if expired else "")
                        + f"Échéance {end:%d/%m/%Y} comparée au {date.fromisoformat(asof):%d/%m/%Y}.",
                        src,
                        [c],
                    )
            if k == "prix":
                status, msg, pr = price(ch)
                add("total-" + suffix, "Cohérence des montants", status, msg, src, pr)
            for ix, clause in enumerate(clauses[1:], 1):
                if j == 0:
                    add(
                        f"complement-{k}-{ix}",
                        "Clause complémentaire · " + label,
                        HUMAN,
                        "Contrôler les conditions supplémentaires.",
                        clause,
                        proofs,
                    )
    ice = next(
        (
            r
            for r in reqs
            if not r["reserve"] and re.search(r"\bice\b", norm(r["excerpt"]))
        ),
        None,
    )
    if ice:
        ids = []
        missing = []
        for d in docs:
            if d["role"] == "reglement" or not d["kind"] or d["kind"] not in required:
                continue
            found = []
            for c in d["chunks"]:
                m = re.search(
                    r"\bice\s*[:#-]?\s*([0-9](?: ?[0-9]){14})\b",
                    norm(c["excerpt"]),
                )
                if m:
                    found.append((m[1].replace(" ", ""), c))
            if not found:
                missing.append(d["name"])
            ids += found
        conflict = len(set(x for x, c in ids)) > 1
        status = (
            ERR
            if conflict
            else UNKNOWN
            if missing or len({c["document"] for x, c in ids}) < 2
            else OK
        )
        msg = (
            "Identifiants contradictoires. Vérifier les originaux et remplacer la pièce erronée."
            if conflict
            else "ICE concordants sur les pièces contrôlées."
            if status == OK
            else "ICE insuffisant pour la comparaison."
        )
        if missing:
            msg += " Non lu sur " + ", ".join(missing)
        add("ice", "Concordance des ICE", status, msg, ice, [c for x, c in ids][:25])
    for d in docs:
        if d["role"] == "piece" and not d["kind"]:
            add(
                "inconnu-" + d["name"],
                "Pièce non classée",
                UNKNOWN,
                "Vérifier le type de " + d["name"],
                None,
                d["chunks"][:1],
            )
        if any("illisible" in w or "aucun texte" in w for w in d["warnings"]):
            add(
                "lecture-" + d["name"],
                "Lisibilité",
                UNKNOWN,
                "Demander un exemplaire lisible de " + d["name"],
                None,
                d["chunks"][:1],
            )
    return rows


def compare(old, new):
    a, b = ({r["code"]: r for r in rows} for rows in (old, new))
    out = []
    for key in sorted(set(a) | set(b)):
        x, y = a.get(key), b.get(key)
        before = x["status"] if x else "Absent du contrôle"
        after = y["status"] if y else "Absent du contrôle"
        if before == after == OK:
            continue
        state = (
            "Retiré du périmètre"
            if not y
            else "Corrigé"
            if x and after == OK
            else "Nouveau"
            if not x or before == OK
            else "Persistant"
            if before == after
            else "À réexaminer"
        )
        out.append(
            dict(controle=(y or x)["label"], avant=before, apres=after, evolution=state)
        )
    return out
