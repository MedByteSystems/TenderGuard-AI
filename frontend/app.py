"""Client Streamlit. Les pièces et les décisions passent toujours par l'API."""

from datetime import date
from html import escape

import httpx
import streamlit as st

API = "http://127.0.0.1:8765"
S = st.session_state
st.set_page_config(
    page_title="TenderGuard · Revue des offres",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.html("""<style>
#MainMenu,footer,[data-testid="stToolbarActions"]{display:none}
.stMainBlockContainer{padding-top:4.1rem;max-width:1400px;padding-bottom:4rem}
[data-testid="stSidebar"]{background:#eaf0f4}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"]{padding-top:1.8rem}
[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stForm"],[data-testid="stExpander"]{background:white;border-radius:14px}
h1,h2,h3{letter-spacing:-.035em!important}
h1{font-size:2rem!important}
.brand{font-weight:800;font-size:1.36rem;letter-spacing:-.045em;margin:0 0 20px}
.brand b{color:#02756b}.brand i{display:inline-block;background:#00766e;color:white;font-style:normal;font-size:1rem;letter-spacing:-.06em;border-radius:10px 10px 14px 14px;padding:6px 9px;margin-right:8px}
.over{font-size:.72rem;letter-spacing:.13em;text-transform:uppercase;font-weight:750;color:#087469;margin:6px 0 2px}
.hero{background:#0e3044;color:white;padding:30px 32px;border-radius:18px;margin:4px 0 10px;border-bottom:4px solid #01a997}
.hero h2{font-size:1.72rem;color:white;padding:0 0 8px}.hero p{color:#d5e6ec;max-width:660px;margin:0}.hero .over{color:#80e5d2;margin:0 0 10px}
.stat{background:white;border:1px solid #d7e2e8;border-top:3px solid var(--accent);padding:15px 19px;border-radius:12px;min-height:105px}
.stat strong{font-size:1.8rem;color:var(--accent);display:block;margin-top:3px}.stat span{color:#3e5867;font-size:.87rem;font-weight:600}
.proof{font-size:.94rem;line-height:1.5;background:#eef6f6;border-left:3px solid #0c8379;padding:12px;margin:4px 0 10px;border-radius:0 8px 8px 0;color:#143646;overflow-wrap:anywhere}
.proof small{display:block;font-weight:650;color:#18625b;margin-bottom:5px}
</style>""")
brand = '<div class="brand"><i>TG</i>TenderGuard <b>AI</b></div>'


def over(t):
    st.html(f'<div class="over">{escape(t)}</div>')


def hero(tag, title, text):
    st.html(
        f'<div class="hero"><div class="over">{escape(tag)}</div><h2>{escape(title)}</h2><p>{escape(text)}</p></div>'
    )


def goto(page, **kw):
    S.update(kw)
    S.page = page
    st.rerun()


def logout():
    S.clear()
    st.rerun()


def api(path, method="GET", binary=False, **kw):
    try:
        r = httpx.request(
            method,
            API + path,
            headers={"Authorization": "Bearer " + S.user["token"]}
            if "user" in S
            else {},
            timeout=300,
            trust_env=False,
            **kw,
        )
    except httpx.HTTPError:
        st.error("Serveur indisponible. Vérifier le terminal de démarrage.")
        st.stop()
    if r.status_code == 401 and "user" in S:
        logout()
    if not r.is_success:
        try:
            msg = r.json()["detail"]
        except Exception:
            msg = "Erreur du serveur. Vérifier les journaux."
        st.error(msg)
        st.stop()
    return r.content if binary else r.json()


def tool(name, **args):
    return api(
        "/mcp",
        "POST",
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": args},
        },
    )["result"]


def proof(c):
    if c:
        label = (
            f"{c['document']}  ·  {c['location_type']} {c['location']}  ·  V{c['version']}"
            + ("  ·  OCR" if c["ocr"] else "")
        )
        st.html(
            f'<div class="proof"><small>{escape(label)}</small>{escape(c["excerpt"])}</div>'
        )


def stats(values):
    for col, (label, n, color) in zip(st.columns(len(values)), values):
        col.html(
            f'<div class="stat" style="--accent:{color}"><span>{label}</span><strong>{n}</strong></div>'
        )


def download(path, label, filename, key):
    if st.button(label, key="get" + key, icon=":material/download:", width="stretch"):
        data = api(path, binary=True)
        st.download_button(
            "Enregistrer " + filename,
            data,
            file_name=filename,
            key="save" + key,
            on_click="ignore",
            type="primary",
            width="stretch",
        )


def submit(files, fields):
    with st.spinner("Lecture des pièces et rapprochement des preuves…"):
        r = api("/dossiers", "POST", files=files, data=fields)
    goto(
        "detail",
        cid=r["case_id"],
        vid=r["id"],
        section="Comparer" if r["version"] > 1 else "Contrôles",
    )


def upload(reviewers=None, v=None):
    with st.form("upload" + (v["id"] if v else "new")):
        fields = {}
        if not v:
            title = st.text_input(
                "Nom ou référence du marché",
                placeholder="Ex. AO-042 · Mobilier de bureau",
                max_chars=120,
            )
            fields.update(
                title=title, reviewer=st.selectbox("Validateur affecté", reviewers)
            )
        target = st.date_input(
            "Date de référence pour la validité des pièces",
            date.fromisoformat(v["asof"]) if v else date.today(),
            format="DD/MM/YYYY",
        )
        fields["asof"] = target.isoformat()
        if v:
            fields["parent"] = v["id"]
            st.write("**Pièces à conserver**")
            st.caption(
                "Décocher les anciennes pièces à retirer ou à remplacer. Le règlement est conservé si le champ suivant reste vide."
            )
            fields["keep"] = ",".join(
                str(i)
                for i, d in enumerate(v["documents"])
                if i and st.checkbox(d["name"], True, key="keep" + v["id"] + str(i))
            )
        reg = st.file_uploader(
            "Nouveau règlement (facultatif)" if v else "Règlement de consultation",
            type=["pdf", "docx", "jpg", "jpeg", "png"],
        )
        pieces = st.file_uploader(
            "Pièces à ajouter" if v else "Pièces du candidat",
            type=["pdf", "docx", "xlsx", "jpg", "jpeg", "png"],
            accept_multiple_files=True,
        )
        st.caption(
            "15 Mo par fichier · 60 Mo par version · 25 pièces maximum. Le classement repose sur le texte du document."
        )
        if st.form_submit_button(
            "Analyser la nouvelle version" if v else "Analyser le dossier",
            type="primary",
            icon=":material/fact_check:",
        ):
            if not v and (not title.strip() or not reg):
                st.warning("Indiquer un nom et joindre le règlement.")
            else:
                files = [("pieces", (p.name, p.getvalue())) for p in pieces]
                if reg:
                    files.append(("reglement", (reg.name, reg.getvalue())))
                submit(files, fields)


if "user" not in S:
    st.write("")
    st.write("")
    l, r = st.columns([1.15, 1], gap="large")
    with l:
        st.html(brand)
        hero(
            "Espace de revue · Appels d’offres",
            "Préparez votre dossier avant le dépôt.",
            "Repérez les justificatifs manquants, retrouvez les preuves et suivez les corrections jusqu’à la validation du rapport.",
        )
        st.caption(
            "Traitement local par défaut. Le responsable conserve la décision de dépôt."
        )
    with r:
        with st.form("connect", clear_on_submit=True):
            st.subheader("Connexion")
            name = st.text_input("Identifiant", placeholder="preparateur ou validateur")
            pw = st.text_input("Mot de passe", type="password")
            if st.form_submit_button("Se connecter", width="stretch", type="primary"):
                S.user = api(
                    "/login", "POST", json=dict(name=name.strip().lower(), password=pw)
                )
                goto("home")
        st.caption(
            "Première utilisation ? Créez vos accès dans le terminal au lancement."
        )
    st.stop()

u = S.user
prep = u["role"] == "preparateur"
health = api("/health")
with st.sidebar:
    st.html(brand)
    over("Espace de travail")
    if st.button("Mes dossiers", icon=":material/folder_open:", width="stretch"):
        goto("home")
    if prep and st.button(
        "Nouveau dossier", icon=":material/add:", type="primary", width="stretch"
    ):
        goto("new")
    st.divider()
    st.write("**" + u["name"] + "**")
    st.caption(
        ("Préparateur" if prep else "Validateur")
        + " · "
        + (
            "Recherche sémantique"
            if health["mode"] == "semantic"
            else "Recherche locale"
        )
    )
    if st.button("Se déconnecter", icon=":material/logout:", width="stretch"):
        api("/logout", "POST")
        logout()
    st.divider()
    st.caption("V4.1 · Pré-contrôle interne\n\nAucune soumission automatique.")
if S.page == "home":
    cases = api("/dossiers")
    over("Portefeuille · " + ("Préparation" if prep else "Validation"))
    st.title("Mes dossiers")
    if not cases:
        hero(
            "Premiers pas" if prep else "File de validation",
            "Créez votre premier dossier" if prep else "Aucun dossier affecté",
            "Joignez le règlement de consultation et les pièces du candidat. Choisissez ensuite la personne chargée de la revue."
            if prep
            else "Les dossiers confiés par un préparateur apparaîtront ici.",
        )
        if prep:
            if st.button("Importer mon dossier"):
                goto("new")
    else:
        approved = sum(bool(c["approval"]) for c in cases)
        stats(
            [
                ("Dossiers", len(cases), "#173952"),
                ("En attente", len(cases) - approved, "#a75712"),
                ("Rapports approuvés", approved, "#04776b"),
            ]
        )
        q = st.text_input("Rechercher un dossier", placeholder="Nom ou référence…")
        for c in cases:
            if q.lower() not in c["title"].lower():
                continue
            with st.container(border=True):
                a, b, z = st.columns([3, 1.3, 1], vertical_alignment="center")
                a.text(c["title"])
                a.caption(
                    f"V{c['latest']} · {c['updated'][:10]} · {c['owner']} → {c['reviewer']}"
                )
                b.badge(
                    "Approuvé"
                    if c["approval"]
                    else "À corriger"
                    if c["returned"]
                    else "À examiner",
                    color="green"
                    if c["approval"]
                    else "red"
                    if c["returned"]
                    else "orange",
                )
                if z.button("Ouvrir", key=c["id"], width="stretch"):
                    goto("detail", cid=c["id"], vid=c["vid"], section="Contrôles")
    st.stop()
if S.page == "new":
    over("Préparation")
    st.title("Nouveau dossier")
    reviewers = api("/reviewers")
    if not reviewers:
        st.warning("Créer un compte validateur avec comptes.py.")
        st.stop()
    upload(reviewers)
    st.stop()
cid = S.cid
versions = tool("get_dossier_versions", dossier_id=cid)
ids = [x["id"] for x in versions]
if S.vid not in ids:
    S.vid = ids[0]
with st.sidebar:
    over("Historique du dossier")
    for x in versions:
        if st.button(
            "Version " + str(x["version"]) + (" · approuvée" if x["approved"] else ""),
            key="v" + x["id"],
            type="primary" if S.vid == x["id"] else "secondary",
            width="stretch",
        ):
            goto("detail", vid=x["id"], section="Contrôles")
base = "/versions/" + S.vid
v = api(base)
latest = ids[0] == S.vid
over(
    f"Version {v['version']}  /  {v['phase_label']}"
    + ("  /  Archive" if not latest else "")
)
st.title(v["title"])
st.caption(
    f"Référence au {date.fromisoformat(v['asof']):%d/%m/%Y}   ·   {len(v['documents'])} fichiers   ·   Préparateur {v['owner']}   ·   Validateur {v['reviewer']}   ·   Analyse en {v['timings']['seconds']} s"
)
statuses = ["Anomalie", "Non vérifiable", "Validation humaine", "Conforme au contrôle"]
colors = ["#B23D29", "#945812", "#355684", "#007365"]
badges = ["red", "orange", "blue", "green"]
rows = v["checks"]
stats([(s, sum(r["status"] == s for r in rows), c) for s, c in zip(statuses, colors)])
if v["returned"]:
    st.warning(
        "Corrections demandées par "
        + v["returned"]["user"]
        + " · Créer une nouvelle version pour validation."
    )
    st.text(v["returned"]["comment"])
sections = ["Contrôles", "Sources", "Comparer", "Rapport", "Journal"]
if prep and latest:
    sections.append("Corriger")
section = (
    st.segmented_control(
        "Espace",
        sections,
        default=S.section if S.section in sections else "Contrôles",
        label_visibility="collapsed",
        key="tab" + S.vid,
    )
    or "Contrôles"
)
if section == "Contrôles":
    st.subheader("Matrice de contrôle")
    warnings = [w for doc in v["documents"] for w in doc["warnings"]]
    if warnings:
        st.warning("\n\n".join(warnings))
    filt = st.radio(
        "Filtre",
        ["Tous", "Anomalies", "À examiner", "Conformes"],
        horizontal=True,
        label_visibility="collapsed",
    )
    for i, r in enumerate(sorted(rows, key=lambda a: statuses.index(a["status"]))):
        j = statuses.index(r["status"])
        if (
            filt != "Tous"
            and filt != ["Anomalies", "À examiner", "À examiner", "Conformes"][j]
        ):
            continue
        with st.expander(
            f":{badges[j]}-badge[{r['status']}]  **{r['label']}**", expanded=i == 0
        ):
            st.text(r["note"])
            a, b = st.columns(2)
            with a:
                over("Exigence du règlement")
                proof(r["source"])
            with b:
                over("Éléments retrouvés")
                if not r["proof"]:
                    st.caption("Aucun extrait probant identifié.")
                for c in r["proof"]:
                    proof(c)
    if health["ollama"] and st.button("Proposer un plan d’action avec Ollama"):
        st.warning("Proposition générée à relire. Elle reste extérieure au rapport.")
        st.text(api(base + "/suggest", "POST"))
elif section == "Sources":
    st.subheader("Interroger le règlement")
    with st.form("search"):
        q = st.text_input(
            "Votre question", "Quelle est la durée de validité de l’offre ?"
        )
        if st.form_submit_button("Retrouver les extraits", type="primary"):
            cites = api(base + "/search", "POST", json={"question": q})
            if not cites:
                st.info(
                    "Exigence non trouvée dans les clauses repérées. Vérifier le règlement."
                )
            for c in cites:
                proof(c)
    with st.expander(f"{len(v['checklist'])} clauses repérées dans le règlement"):
        for c in v["checklist"]:
            proof(c)
    st.subheader("Documents originaux")
    for i, doc in enumerate(v["documents"]):
        with st.expander(f"{doc['name']} · {len(doc['chunks'])} passages"):
            download(
                base + f"/source/{i}",
                "Préparer le téléchargement",
                doc["name"],
                str(i) + S.vid,
            )
            if doc["name"].lower().endswith((".pdf", ".png", ".jpg", ".jpeg")):
                page = (
                    st.number_input(
                        "Page à consulter",
                        min_value=1,
                        max_value=100,
                        value=1,
                        key="num" + str(i) + S.vid,
                    )
                    if doc["name"].lower().endswith(".pdf")
                    else 1
                )
                if st.button(
                    "Voir l’original à l’écran", key="preview" + str(i) + S.vid
                ):
                    st.image(
                        api(base + f"/preview/{i}/{page}", binary=True), width="stretch"
                    )
            for c in doc["chunks"][:120]:
                proof(c)
            if len(doc["chunks"]) > 120:
                st.caption(
                    "Aperçu limité à 120 passages. Consulter le document complet."
                )
elif section == "Comparer":
    st.subheader("Évolution des contrôles")
    prior = [x for x in versions if x["version"] < v["version"]]
    if prior:
        before = st.selectbox(
            "Comparer à", prior, format_func=lambda x: f"Version {x['version']}"
        )
        diff = api(base + "/compare/" + before["id"])
        st.success(
            f"{sum(r['evolution'] == 'Corrigé' for r in diff)} point(s) corrigé(s) depuis la V{before['version']}."
        )
        if diff:
            st.dataframe(
                diff,
                hide_index=True,
                width="stretch",
                column_config={
                    "controle": "Contrôle",
                    "avant": "Avant",
                    "apres": "Après",
                    "evolution": "Évolution",
                },
            )
        st.caption(
            "Un contrôle retiré du périmètre ne compte pas comme une correction. Relire le règlement en cas de changement."
        )
    else:
        st.info("Créez une deuxième version dans Corriger pour visualiser les écarts.")
elif section == "Corriger":
    st.subheader("Créer une version corrigée")
    upload(v=v)
elif section == "Journal":
    st.subheader("Traçabilité du dossier")
    st.dataframe(
        api("/dossiers/" + cid + "/journal"),
        hide_index=True,
        width="stretch",
        column_config={"created": "Date UTC", "actor": "Compte", "action": "Opération"},
    )
else:
    st.subheader("Rapport de pré-contrôle")
    st.write(v["summary"])
    st.caption("Empreinte SHA-256 · " + v["digest"])
    cols = st.columns(2)
    for col, kind, label in zip(
        cols, ["pdf", "xlsx"], ["Préparer le rapport PDF", "Préparer le tableau Excel"]
    ):
        with col:
            download(
                base + "/export/" + kind,
                label,
                f"TenderGuard_V{v['version']}.{kind}",
                S.vid + kind,
            )
    if v["approval"]:
        a = v["approval"]
        st.success(f"Rapport approuvé par {a['user']} · {a['at']}")
        st.text(a["comment"])
    elif v["returned"]:
        st.info("En attente de la version corrigée du préparateur.")
    elif not latest:
        st.info("Seule la version la plus récente peut être approuvée.")
    elif prep:
        st.info(
            "Le rapport est disponible dans l’espace du validateur affecté. Seul ce compte peut l’approuver."
        )
    else:
        with st.expander("Renvoyer au préparateur pour correction"):
            st.caption(
                "Le préparateur verra vos observations. Il devra créer une nouvelle version."
            )
            reason = st.text_area("Corrections à apporter", max_chars=1200)
            if st.button("Demander les corrections"):
                if len(reason.strip()) < 8:
                    st.warning("Préciser la correction attendue.")
                else:
                    api(
                        base + "/return",
                        "POST",
                        json={"reason": reason, "digest": v["digest"]},
                    )
                    st.rerun()
        with st.form("approval", clear_on_submit=True):
            st.write("**Décision du validateur**")
            st.caption(
                "L’approbation porte sur le contenu du rapport. Elle ne certifie pas la conformité et ne dépose aucune offre."
            )
            comment = st.text_area(
                "Observations et réserves (8 caractères minimum)", max_chars=1200
            )
            password = st.text_input("Confirmer votre mot de passe", type="password")
            confirm = st.checkbox(
                "J’ai relu les sources, les alertes et les points non vérifiables. J’approuve ce rapport."
            )
            if st.form_submit_button("Approuver le rapport", type="primary"):
                if not confirm or len(comment.strip()) < 8:
                    st.warning("Ajouter un commentaire et confirmer la relecture.")
                else:
                    permit = api(
                        base + "/accord",
                        "POST",
                        json=dict(
                            digest=v["digest"],
                            comment=comment,
                            password=password,
                            confirm=True,
                        ),
                    )
                    tool(
                        "save_audit_report",
                        dossier_id=cid,
                        report=v["digest"],
                        **permit,
                    )
                    st.rerun()
