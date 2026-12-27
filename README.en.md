# TenderGuard AI · Système RAG d’audit et de pré-contrôle des appels d’offres

[Français](README.md)

TenderGuard helps a bid team check a French-language tender submission before a reviewer signs off. It links requirements to their source passages, checks the supporting documents and keeps a history of corrections. Originals remain intact.

**Python · FastAPI · LangGraph · LangChain · Qdrant · Streamlit · SQLite**

[Guide en français](GUIDE.fr.md) · [Control rules](backend/engine.py) · [Source retrieval](backend/recherche.py) · [Review workflow](backend/workflow.py)

## Follow a 700 MAD discrepancy

A price schedule lists ten units at 100 MAD each. The declared total is 1,700 MAD. The control recalculates 1,000 MAD and returns an anomaly with the supporting excerpts. A preparer can submit a corrected version for review. If the total is missing, the check remains inconclusive.

Reproduce the example with Python 3.11 in a fresh virtual environment. The [five tests](test_review.py) build Word files in memory and use the same extraction and checking functions as the application. They require no accounts, model or private documents.

```bash
python -m pip install PyMuPDF python-docx openpyxl pillow
python -m unittest -v test_review
```

## How a review works

| Step | Implementation |
| --- | --- |
| Ingest | [Extract](backend/lecture.py) text and locations from PDF, DOCX, XLSX and images. Optional OCR handles scanned pages. |
| Identify requirements | [Build a checklist](backend/engine.py) from the consultation rules. Keep qualified requirements for manual review. |
| Find a clause | [Search](backend/recherche.py) the current version with a LangChain pipeline and in-memory Qdrant index. Return up to three excerpts after relevance filtering. |
| Check evidence | Explicit rules classify documents and verify supported dates, identifiers and amounts. Every uncertain finding needs review. |
| Review and export | The preparer uploads a revision. A separate reviewer examines the evidence and approves the report or requests changes. [Export](backend/rapport.py) a PDF or spreadsheet. |

The retrieval component uses lexical vectors by default. Install [semantic dependencies](requirements-rag.txt) and set `TG_MODE=semantic` to enable multilingual MiniLM embeddings. The initial model download needs internet access. This edition returns source quotations directly. It uses no generative model to decide compliance.

## Launch on Windows

1. Install Python 3.11 x64 with the Python launcher. Clone or extract this repository.
2. Run `DEMARRER_WINDOWS.cmd` for the full installation or `DEMARRER_MODE_LEGER.cmd` for text documents without OCR. Keep the console open.
3. Create distinct passwords for `preparateur` and `validateur`. Open [Streamlit](http://127.0.0.1:8501) and check [API health](http://127.0.0.1:8765/health).
4. Create a case with synthetic files. Upload the rules and supporting documents separately. Inspect **Contrôles** and **Sources**, request a correction in **Rapport**, then compare revisions before approval.

Academic team project, version 4.1. Keep the service local and exclude case data, exports and backups from Git. The application does not submit bids. A human must review the original files, especially scans, conditional requirements and unsupported calculations. See [operating limits](docs/EXPLOITATION.md).
