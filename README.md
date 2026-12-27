# TenderGuard AI · Pré-contrôle des dossiers d’appels d’offres

[English](README.en.md) · [Guide de prise en main](GUIDE.fr.md)

## Comment savoir si un dossier est prêt à être déposé ?

À quelques heures d’une échéance, une équipe reçoit une nouvelle version du bordereau des prix. Le montant total a changé. Une attestation fiscale figure aussi dans le dossier, mais la date de validité est peu lisible sur le scan. La personne qui donne son accord doit retrouver la clause applicable, vérifier le calcul et s’assurer qu’elle relit bien la dernière version.

Le risque se situe dans les allers-retours entre le règlement, les justificatifs et les corrections. **Un fichier présent peut être périmé, une pièce illisible peut sembler absente et un total peut être faux alors que chaque ligne est correcte.** Comment signaler ces situations sans les confondre ?

## Ce que voit l’équipe

TenderGuard prépare un rapport de contrôle pour les appels d’offres en français. Le **préparateur** réunit les pièces et traite les alertes. Le **validateur** consulte les passages d’origine, demande une correction ou donne son accord sur une version précise du rapport.

| Étape | Action dans l’application | Ce que l’équipe peut vérifier |
| --- | --- | --- |
| 1. Constituer le dossier | Le préparateur renseigne la référence et la date du contrôle, puis dépose séparément le règlement et les pièces. | Les exigences proviennent du règlement. Une mention dans un justificatif ne crée pas une nouvelle obligation. |
| 2. Relire les exigences | Dans **Contrôles**, il examine les obligations repérées et les clauses conditionnelles. | L’attestation est-elle exigée pour ce dossier ou seulement dans certains cas ? |
| 3. Examiner les preuves | Dans **Sources**, il ouvre le passage associé à une alerte. | Le nom du document et le repère de page, de paragraphe ou de ligne permettent de vérifier la lecture. |
| 4. Corriger | Le validateur formule sa demande dans **Rapport**. Le préparateur remplace la pièce dans **Corriger**. | Le dossier conserve l’original et la nouvelle version. Le validateur peut comparer les résultats. |
| 5. Décider | Le validateur relit les réserves, puis approuve le rapport ou demande une nouvelle correction. | L’équipe peut exporter le PDF et le tableau Excel de suivi. Le dépôt de l’offre reste une action distincte. |

## Une erreur de 700 MAD, de la détection à la correction

Dans l’[exemple reproductible](test_review.py), un document Word contient dix unités à 100 MAD. Les lignes donnent **1 000 MAD**, alors que le total déclaré est de **1 700 MAD**. L’écart de **700 MAD** justifie une alerte. Une fois le total corrigé à 1 000 MAD, ce contrôle précis passe. Si le total manque, le moteur indique qu’il ne peut pas conclure.

Le même principe s’applique aux pièces administratives. Voici comment lire les quatre statuts du rapport.

| Statut | Exemple | Décision attendue |
| --- | --- | --- |
| **Conforme au contrôle** | Le total déclaré concorde avec les lignes reconnues. | Poursuivre les autres vérifications. |
| **Anomalie** | Une pièce exigée manque et tous les fichiers ont pu être identifiés. | Ajouter la pièce ou expliquer l’écart. |
| **Non vérifiable** | Un fichier non classé pourrait contenir le justificatif recherché. | Examiner le fichier avant de déclarer une absence. |
| **Validation humaine** | Une date provient d’un scan ou la clause impose une signature. | Contrôler l’original et documenter la décision. |

## Pourquoi associer recherche documentaire et règles de contrôle ?

Une question comme « Où le règlement exige-t-il une attestation fiscale ? » demande de retrouver une clause. La vérification d’un total exige un calcul reproductible. TenderGuard sépare ces deux tâches pour que le validateur puisse comprendre l’origine de chaque résultat.

- **Lecture des documents.** Le [module d’extraction](backend/lecture.py) traite PDF, Word, Excel et images. La reconnaissance optique de caractères (OCR) facilite la lecture des scans. Les extraits conservent leur emplacement et leur version.
- **Recherche documentaire.** La [chaîne de recherche](backend/recherche.py) utilise LangChain et Qdrant pour classer les clauses de la version autorisée et renvoyer jusqu’à trois extraits. Cette partie reprend la recherche d’un système RAG. Elle restitue les citations directement, sans générer de verdict juridique.
- **Contrôles.** Le [moteur de règles](backend/engine.py) reconnaît huit familles de pièces. Il vérifie notamment les exigences de présence, certains identifiants, des dates de validité et les calculs pris en charge.
- **Suivi des décisions.** [LangGraph](backend/workflow.py) orchestre l’analyse. [FastAPI](backend/main.py) contrôle les accès, SQLite conserve les versions par défaut et [Streamlit](frontend/app.py) présente les résultats. Le [module de rapport](backend/rapport.py) produit les exports.

La recherche repose par défaut sur les mots du règlement. Le mode sémantique utilise MiniLM multilingue après installation des [dépendances complémentaires](requirements-rag.txt) et activation de `TG_MODE=semantic`. Le premier téléchargement nécessite une connexion Internet.

## Vérifier les contrôles sans dossier confidentiel

Les [cinq tests](test_review.py) construisent des fichiers Word en mémoire. Ils couvrent les doublons et le rôle des documents, les clauses facultatives, l’écart de prix, le montant corrigé et l’absence de total. Dans un environnement virtuel Python 3.11, exécuter les commandes suivantes à la racine du dépôt.

```bash
python -m pip install PyMuPDF python-docx openpyxl pillow
python -m unittest -v test_review
```

Ces tests vérifient la lecture et les règles sur des cas ciblés. Ils ne mesurent ni la couverture de tous les règlements ni la fiabilité de l’OCR sur des scans réels.

## Installation sous Windows

1. Installer Python 3.11 x64 avec son lanceur, puis cloner ou extraire le dépôt.
2. Exécuter `DEMARRER_WINDOWS.cmd` pour l’installation complète ou `DEMARRER_MODE_LEGER.cmd` pour les documents texte sans OCR. Garder la console ouverte.
3. Créer deux mots de passe distincts pour `preparateur` et `validateur`. Ouvrir [Streamlit](http://127.0.0.1:8501) et vérifier [l’état de l’API](http://127.0.0.1:8765/health).
4. Créer un dossier fictif et déposer séparément le règlement et les justificatifs. Examiner **Contrôles** et **Sources**, demander une correction dans **Rapport**, puis comparer les versions avant validation.

## Périmètre

Projet académique en équipe, version 4.1. Le service fonctionne en local et ne dépose aucune offre. Conserver les dossiers, exports et sauvegardes hors de Git. Relire les originaux, en particulier les scans, les clauses conditionnelles et les calculs complexes. Consulter les [précautions d’exploitation](docs/EXPLOITATION.md).

[Architecture et référentiel des contrôles](docs/ARCHITECTURE.md) · [Précautions d’exploitation](docs/EXPLOITATION.md)
