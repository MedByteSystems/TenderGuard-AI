# TenderGuard AI 4.1 • Pré-contrôle des candidatures

Application locale de revue pour appels d’offres en français. Les utilisateurs fournissent chaque règlement et chaque justificatif. Chaque correction crée une nouvelle version. L’application ne modifie aucun original.

## Premier lancement sous Windows

Extraire toute l’archive dans un nouveau répertoire. Installer Python 3.11 ou 3.12 x64. Double-cliquer sur DEMARRER_WINDOWS.cmd et garder le terminal ouvert. La première installation utilise Internet. Le mode léger désactive la reconnaissance des scans. Pour une installation manuelle depuis CMD dans le dossier contenant start.py, utiliser les commandes suivantes.

```bat
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-ocr.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe start.py
```

Au premier lancement, créer les mots de passe distincts des comptes preparateur et validateur (12 à 128 caractères, saisie masquée). Pour privilégier des comptes individuels, créer un compte de chaque rôle avec les commandes ci-dessous avant le premier lancement de start.py. Chaque titulaire saisit son propre secret.

```bat
.venv\Scripts\python.exe comptes.py salma preparateur
.venv\Scripts\python.exe comptes.py yassine validateur
```

Ouvrir http://127.0.0.1:8501 et se connecter. La santé de l’API est disponible sur http://127.0.0.1:8765/health. Arrêter avec Ctrl+C. Pour réinitialiser un compte depuis un poste d’administration, répéter sa commande de création suivie de --reset. Les sessions du compte seront fermées.

## Cycle de travail

1. Préparateur • Créer un dossier, saisir sa référence, affecter le responsable et sélectionner la date de contrôle. Joindre le règlement et les justificatifs dans les deux champs distincts. Prévoir un fichier par pièce, un titre identifiable et des noms différents. Limites de 25 pièces, 15 Mo par fichier et 60 Mo au total.
2. Ouvrir Contrôles, lire chaque alerte et vérifier les originaux sous Sources. Les extractions incomplètes et les exigences non reconnues nécessitent une relecture intégrale. Exporter le brouillon PDF et le tableau de suivi Excel depuis Rapport.
3. Validateur • Examiner les preuves et demander les corrections dans Rapport. Le préparateur doit rouvrir le dossier pour voir la demande.
4. Préparateur • Dans Corriger, décocher les pièces à retirer et joindre les remplacements. Conserver le champ du règlement vide si celui-ci reste inchangé. Analyser puis comparer les versions.
5. Validateur • Relire la dernière version, documenter les réserves et confirmer l’accord avec son mot de passe. Télécharger à nouveau le PDF approuvé. L’accord concerne le rapport de pré-contrôle. Aucune soumission externe.

## Conservation et migration

La base SQLite par défaut est data/tenderguard.db. Pour une instance différente, définir TG_DATA avant de lancer le programme. Ne pas inclure cette base, les secrets, les copies ou les exportations dans Git. La commande suivante crée une copie horodatée et vérifie son intégrité SQLite. Choisir un emplacement privé et chiffré hors du projet.

```bat
.venv\Scripts\python.exe sauvegarde.py "D:\Sauvegardes\TenderGuard"
```

Pour tester la restauration, placer une copie sous le nom tenderguard.db dans un nouveau répertoire vide. Définir TG_DATA vers ce répertoire dans une nouvelle console avant le démarrage. Vérifier les comptes, versions et justificatifs. Conserver les anciennes installations et sauvegardes séparées. Aucune migration automatique ou suppression des dossiers précédents.

Lire [le référentiel de contrôle](docs/ARCHITECTURE.md) et [les précautions d’exploitation](docs/EXPLOITATION.md). Pilote sur poste maîtrisé. Ne pas exposer les ports au réseau. L’application ne remplace ni une vérification juridique ni une authentification de signature.
