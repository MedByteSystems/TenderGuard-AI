@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto install
py -3.11 -m venv .venv || py -3.12 -m venv .venv || python -m venv .venv || goto fail
:install
"%PY%" -c "import sys; assert (3,11) <= sys.version_info[:2] <= (3,12)" || goto version
if exist .venv\v4.ready (
  "%PY%" -c "import uvicorn,streamlit,langgraph,argon2,fastapi,docx,fitz,openpyxl,qdrant_client,sqlalchemy,reportlab" >nul 2>&1 && goto ocr
)
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt || goto fail
echo OK>.venv\v4.ready
:ocr
if "%TG_OCR%"=="0" goto run
if exist .venv\ocr.ready goto run
"%PY%" -m pip install --disable-pip-version-check -r requirements-ocr.txt
if errorlevel 1 (
 echo OCR indisponible. Les documents texte restent utilisables.
 set TG_OCR=0
) else (
 echo OK>.venv\ocr.ready
)
:run
"%PY%" start.py
if errorlevel 1 goto fail
exit /b 0
:version
echo Utiliser Python 3.11 ou 3.12 64 bits. Renommer le dossier .venv si necessaire.
:fail
echo Echec. Consulter le guide README.md et la premiere erreur ci-dessus.
pause
exit /b 1
