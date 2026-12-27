# TenderGuard AI · Système RAG d’audit et de pré-contrôle des appels d’offres

[English](README.en.md) · [Guide de prise en main](GUIDE.fr.md) · [Règles de contrôle](backend/engine.py) · [Recherche documentaire](backend/recherche.py)

TenderGuard aide une équipe à vérifier un dossier avant de répondre à un appel d’offres. Pour chaque exigence repérée dans le règlement de consultation, le préparateur peut retrouver la clause d’origine, examiner les justificatifs et soumettre une correction. Le validateur compare les versions avant d’approuver le rapport. L’application conserve les documents originaux.

**Python · FastAPI · LangGraph · LangChain · Qdrant · Streamlit · SQLite**

## Comment le système repère un écart de 700 MAD

Un bordereau indique dix unités à 100 MAD et un total déclaré de 1 700 MAD. Le moteur recalcule **1 000 MAD**, signale les **700 MAD d’écart** et affiche les extraits à vérifier. Si le montant total manque, le contrôle reste indéterminé.

Les [cinq tests](test_review.py) créent des fichiers Word fictifs en mémoire et utilisent les fonctions d’extraction et de contrôle de l’application. Pour les reproduire, exécuter ces commandes à la racine du projet dans un environnement virtuel Python 3.11. Aucun compte ni modèle à télécharger n’est nécessaire.

```bash
python -m pip install PyMuPDF python-docx openpyxl pillow
python -m unittest -v test_review
```

## Du règlement au rapport de contrôle

| Étape | Fonctionnement |
| --- | --- |
| Lecture | Le [module d’extraction](backend/lecture.py) conserve le texte et son emplacement dans les PDF, DOCX, XLSX et images. L’OCR permet de lire les pages numérisées. |
| Exigences | Le [moteur de règles](backend/engine.py) construit la liste des pièces demandées. Il réserve les clauses conditionnelles à une relecture. |
| Recherche | [LangChain et Qdrant](backend/recherche.py) retrouvent jusqu’à trois extraits pertinents dans la version consultée. |
| Vérification | Des règles explicites contrôlent les dates, les identifiants et les montants reconnus. L’équipe examine les cas incertains. |
| Validation | Le [circuit de validation](backend/workflow.py) sépare préparation et approbation. Le validateur peut demander une correction ou approuver le [rapport PDF ou Excel](backend/rapport.py). |

La recherche utilise par défaut des vecteurs lexicaux et un index Qdrant en mémoire. Pour activer les représentations sémantiques multilingues de MiniLM, installer les [dépendances complémentaires](requirements-rag.txt) et définir `TG_MODE=semantic`. Le premier téléchargement nécessite une connexion Internet. Cette version restitue directement les citations. La décision de conformité revient au validateur.

## Installation sous Windows

1. Installer Python 3.11 x64 avec son lanceur, puis cloner ou extraire le dépôt.
2. Exécuter `DEMARRER_WINDOWS.cmd` pour l’installation complète ou `DEMARRER_MODE_LEGER.cmd` pour les documents texte sans OCR. Garder la console ouverte.
3. Créer deux mots de passe distincts pour `preparateur` et `validateur`. Ouvrir [Streamlit](http://127.0.0.1:8501) et vérifier [l’état de l’API](http://127.0.0.1:8765/health).
4. Créer un dossier fictif et déposer séparément le règlement et les justificatifs. Examiner **Contrôles** et **Sources**, demander une correction dans **Rapport**, puis comparer les versions avant validation.

## Périmètre

Projet académique en équipe, version 4.1. Le service fonctionne en local et ne dépose aucune offre. Conserver les dossiers, exports et sauvegardes hors de Git. Relire les originaux, en particulier les scans, les clauses conditionnelles et les calculs complexes. Consulter les [précautions d’exploitation](docs/EXPLOITATION.md).
