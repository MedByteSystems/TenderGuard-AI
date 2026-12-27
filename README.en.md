# TenderGuard AI · Reviewing a tender submission before the deadline

[Français](README.md) · [User guide in French](GUIDE.fr.md)

## What can a reviewer sign off on?

A supplier sends a revised price schedule just before the submission deadline. The total has changed. The tax certificate is in the folder, but its expiry date is hard to read. The reviewer needs to find the requirement in the tender rules, check the new figures and confirm which version the team is about to submit.

A folder listing cannot answer those questions. A present document may have expired, an unreadable scan may look like a missing file and correct line items may add up to the wrong declared total.

## From a folder of files to an approval decision

TenderGuard supports French-language tenders. A preparer assembles the submission. A separate reviewer decides whether to approve a particular version of the report.

1. **Separate requirements from evidence.** The preparer selects the review date and uploads the rules separately from the supporting documents. A sentence in a certificate cannot create a new obligation.
2. **Review the checklist.** In **Contrôles**, the preparer checks which requirements apply. Conditional clauses need interpretation.
3. **Trace a finding.** In **Sources**, the reviewer checks the file and page, paragraph or spreadsheet row behind an alert.
4. **Correct a document.** The reviewer requests a change in **Rapport**. The preparer replaces the document in **Corriger**. The original remains available for comparison.
5. **Approve or return the report.** The team can export a PDF and an Excel tracking sheet. Submission of the bid remains a separate step.

## A worked example in Moroccan dirhams

Ten units at 100 MAD imply a total of **1,000 MAD**. The [Word example](test_review.py) declares **1,700 MAD**. The engine reports the **700 MAD difference** and returns the supporting excerpts. After correction to 1,000 MAD the arithmetic check passes. Removing the total makes the result inconclusive.

| Outcome | Example | Next step |
| --- | --- | --- |
| Pass | Recognized line items agree with the total. | Continue the other checks. |
| Anomaly | A required document is absent and all files were classified. | Supply the missing evidence. |
| Inconclusive | An unidentified file could contain the certificate. | Inspect it before reporting an omission. |
| Human review | A scan supplied the date or a signature is required. | Check the original and record the decision. |

## Why separate search from verification?

Finding the clause that requires a tax certificate is a retrieval task. Checking a sum is an arithmetic task. Keeping them separate lets a reviewer inspect both the source and the calculation.

- [Extraction](backend/lecture.py) preserves locations in PDF, Word, Excel and image files. Optional optical character recognition (OCR) reads scans.
- [LangChain and Qdrant](backend/recherche.py) search only the authorized version and return up to three relevant clauses. This implementation uses the retrieval stage of RAG and quotes the source directly. A human makes the final compliance decision.
- [Explicit controls](backend/engine.py) recognize eight document families and check supported identifiers, dates and amounts.
- [LangGraph](backend/workflow.py) coordinates analysis. [FastAPI](backend/main.py) enforces access checks. SQLite stores revisions by default. [Streamlit](frontend/app.py) displays evidence and the [report module](backend/rapport.py) prepares exports.

Search uses lexical vectors by default. Install the [semantic dependencies](requirements-rag.txt) and set `TG_MODE=semantic` for multilingual MiniLM embeddings. Initial model download requires internet access.

## Reproduce the checks

In a fresh Python 3.11 environment, run the following commands from the repository root. The five tests build Word files in memory. They check duplicate clauses and document roles, optional requirements, incorrect and corrected totals, and missing totals. They do not measure real-world OCR quality or legal coverage.

```bash
python -m pip install PyMuPDF python-docx openpyxl pillow
python -m unittest -v test_review
```

## Launch on Windows

1. Install Python 3.11 x64 with the Python launcher. Clone or extract this repository.
2. Run `DEMARRER_WINDOWS.cmd` for the full installation or `DEMARRER_MODE_LEGER.cmd` for text documents without OCR. Keep the console open.
3. Create distinct passwords for `preparateur` and `validateur`. Open [Streamlit](http://127.0.0.1:8501) and check [API health](http://127.0.0.1:8765/health).
4. Create a case with synthetic files. Upload the rules and supporting documents separately. Inspect **Contrôles** and **Sources**, request a correction in **Rapport**, then compare revisions before approval.

Academic team project, version 4.1. Keep the service local and exclude case data, exports and backups from Git. The application does not submit bids. A human must review the original files, especially scans, conditional requirements and unsupported calculations. See [operating limits](docs/EXPLOITATION.md).

[Architecture and control catalogue in French](docs/ARCHITECTURE.md)
