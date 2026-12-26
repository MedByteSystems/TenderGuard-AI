# Architecture de TenderGuard AI

## Parcours des données

1. **Interface** — `frontend/app.py` gère la session Streamlit, l’import, les filtres, la revue des preuves, les corrections et les téléchargements. Le navigateur dialogue avec Streamlit. Seul le client Python appelle FastAPI sur le port local 8765.
2. **API** — `backend/main.py` contrôle la session, le rôle et le dossier affecté. Les fichiers du règlement et du candidat arrivent dans deux champs différents. Chaque version reçoit un identifiant distinct. La comparaison est limitée aux versions du même dossier.
3. **Orchestration** — `backend/workflow.py` exécute un graphe LangGraph. Les nœuds vérifient l’autorisation transmise par l’API, lisent les documents, repèrent les clauses, rapprochent les pièces, calculent les contrôles et construisent la synthèse. Un verrou sérialise les analyses locales. Le graphe se termine sur un brouillon persistant. La reprise est une transaction serveur explicite, indépendante du processus Python et de la mémoire du graphe.
4. **Lecture** — `backend/lecture.py` extrait les pages PDF avec PyMuPDF, les paragraphes et tableaux Word avec python-docx et les lignes de classeurs avec openpyxl. RapidOCR lit les images et les pages PDF avec image et moins de 20 caractères. Les passages portent nom, rôle, version, page ou repère équivalent et indicateur OCR.
5. **Règles** — `backend/engine.py` contient le dictionnaire des huit catégories, la checklist dédoublonnée, les comparaisons et les règles numériques. Le texte original reste associé à chaque contrôle.
6. **Recherche** — `backend/recherche.py` construit à la demande un index Qdrant en mémoire, limité aux clauses de la version autorisée. LangChain enchaîne recherche cosinus et filtrage. Le mode local transforme les termes français normalisés en vecteurs lexicaux de 1 024 dimensions. Le mode sémantique optionnel calcule des embeddings MiniLM. Dans les deux cas, au moins la moitié des termes utiles doivent correspondre et le score doit atteindre 0,23. La réponse cite au plus trois extraits. Les vecteurs sont reconstruits à chaque question. Les clauses sont stockées en SQL.
7. **Outils métier** — `backend/metier.py` implémente une simulation MCP interne sur POST `/mcp`, avec les méthodes JSON-RPC `tools/list` et `tools/call`. Le client Streamlit interroge les versions et enregistre la décision. Les trois outils sont `get_document_requirements` (dernière version), `get_dossier_versions` et `save_audit_report`. Cette simulation ne couvre pas la négociation ni tous les transports du protocole MCP.
8. **Persistance** — `backend/db.py` utilise SQLAlchemy avec SQLite ou PostgreSQL. Tables des comptes, sessions, dossiers, versions, originaux binaires, jetons ponctuels et journal. Chaque version conserve les fichiers, les passages, les clauses, les statuts, la date de référence, l’identité des intervenants et les empreintes. `backend/rapport.py` génère le PDF et le classeur de suivi.
9. **Exécution** — `start.py` lance les services et attend leurs sondes de santé. `comptes.py` gère les identifiants.

## Les contrôles documentés

| N° | Contrôle | Décision |
|---|---|---|
| 1 | Formulaire, lettre de candidature ou acte d’engagement | Présence d’une pièce classée dans cette famille |
| 2 | Attestation fiscale | Présence si exigée |
| 3 | Attestation CNSS | Présence si exigée |
| 4 | Registre de commerce | Présence si exigée |
| 5 | Bordereau des prix | Présence si exigée |
| 6 | Fiche, mémoire ou offre technique | Présence de la catégorie |
| 7 | Déclaration sur l’honneur | Présence si exigée |
| 8 | Caution provisoire | Présence si exigée |
| 9 | Lisibilité et classification | Alerte si aucun texte, page illisible ou catégorie inconnue |
| 10 | ICE | Si le règlement mentionne l’obligation, comparer les ICE explicites de 15 chiffres, sur les pièces requises reconnues. Deux sources au minimum pour conclure à une concordance |
| 11 | Validité | Pour les pièces fiscales, CNSS et caution avec clause de validité, comparer une expiration explicite JJ/MM/AAAA ou JJ-MM-AAAA au jour de référence inclus. Une date de délivrance seule ne suffit pas |
| 12 | Détail des prix | Quantité positive, prix unitaire positif ou nul et montant de ligne cohérent à 0,01 près |
| 13 | Total | Somme des produits quantité × prix unitaire et comparaison au total déclaré à 0,01 près |
| 14 | Signature | Repérage de mentions textuelles et demande de vérification de l’original |
| 15 | Ambiguïtés | Clause optionnelle repérée, plusieurs candidats de même type, lecture OCR ou exigence hors référentiel à relire |

Le classement utilise les six premiers passages. Les formules simples Excel de type `=B4*C4` et `=SUM(D4:D5)` sont reconnues sur des lignes contiguës avec en-têtes identifiés. Le programme recalcule les nombres sans lancer Excel. Les taxes, conversions, remises, formules complexes, lots imbriqués et devises mixtes exigent un contrôle manuel.

Une absence est signalée quand la catégorie est explicitement demandée et qu’aucune pièce ne correspond. Si une pièce reste illisible ou non classée, une absence présumée devient « Non vérifiable ». Les contrôles qui dépendent d’un extrait OCR sont soumis à relecture. Les listes à puces, alternatives, phrases coupées entre pages et cas particuliers peuvent entraîner des erreurs. Un résultat vert de présence signifie uniquement que le contenu évoque la bonne catégorie. Il ne prouve ni authenticité, ni respect de toutes les clauses. Les règles et synonymes sont destinés au français, même quand le modèle de recherche est multilingue.

## Accord et suivi

L’empreinte SHA-256 porte sur le JSON canonique du dossier analysé incluant les empreintes des sources. Le validateur affecté confirme son mot de passe et sa relecture, puis le serveur émet un jeton lié à son compte, sa session, la version, l’empreinte et son observation. Sa durée de vie est de 120 secondes. L’enregistrement prend un verrou transactionnel, revérifie les paramètres et consomme l’accord. Une version antérieure, renvoyée ou déjà approuvée est refusée. Le PDF est rendu à partir de cet état. Il ne constitue pas une signature électronique qualifiée.

La comparaison porte sur les codes de contrôle. Un code devenu conforme apparaît comme corrigé. Un code disparu reste hors périmètre. Vérifier manuellement toute évolution du règlement, des catégories ou de l’ordre de pièces multiples. La comparaison n’est pas une comparaison juridique des clauses.
