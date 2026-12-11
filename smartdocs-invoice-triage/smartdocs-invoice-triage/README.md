# The Invoice That Almost Got Paid: Reethu

## The problem, in my words
A city council accounts payable team processes hundreds of supplier PDFs and scanned invoices every week. Manual re-entry is slow and error-prone, and without automated cross-checks a duplicate invoice or a subtle arithmetic discrepancy can slip through and get paid twice.

The goal is not just to run OCR/AI on an invoice—it is to give a clerk a **trustworthy triage screen** where they can see the original document side-by-side with extracted fields and immediately know:
1. **Safe to Approve** (green): all required fields present, line-item and total math checks out, and no duplicate or near-duplicate exists in the ledger.
2. **Needs Human Look** (amber): minor warnings such as a missing PO number, low scan contrast/confidence, or a near-duplicate (same vendor + same total, slightly different invoice number).
3. **Blocked** (red): exact duplicate already in the ledger, critical math mismatch (`subtotal + tax != total`), missing invoice number, or impossible dates (`due_date < invoice_date`).

## Questions I asked (and the answers), and questions I'd still ask
See `QUESTIONS_AND_ASSUMPTIONS.md` for the full list. Key questions raised before building:
1. **Duplicate scope:** Should duplicate detection check only exact invoice numbers, or also catch re-submissions with a typo (e.g., `INV-2026-0412` vs `INV-2026-0412A`)?
2. **Approval policy:** Does a missing PO number block payment outright or route to human review?
3. **Multi-page & scan quality:** Are council invoices mostly single-page PDFs/images, or do we need multi-page line-item aggregation and rotation correction?
4. **Questions I'd still ask:**
   - What ERP/payment system format (CSV, JSON webhook, or SFTP) does the council need for approved exports?
   - What is the council's exact retention and PII redaction policy for supplier bank details?

## Assumptions I made
- **AI + deterministic verification:** LLMs are great at reading messy layouts, but they should never be trusted to do silent math correction. The prompt explicitly instructs the model to read numbers *literally as printed*, and a deterministic Python validator (`invoice_guard/validator.py`) performs all arithmetic and date checks.
- **Triage thresholds:** A `±0.02` rounding tolerance is allowed on line-item and total checks; anything larger blocks approval. Missing PO numbers and extraction confidence `< 0.80` trigger `NEEDS_HUMAN_REVIEW` rather than hard blocking.
- **Offline/demo resilience:** When `GEMINI_API_KEY` is provided, extraction uses `gemini-2.5-flash` with strict JSON schema output. When no API key is set, the app falls back to a local `pdfplumber` parser and scan-quality demo fallback so reviewers can run and verify the full pipeline offline.
- **Single-currency default:** Defaults to `GBP` when currency symbol/code is ambiguous, while supporting `USD`, `EUR`, and `INR`.

## What I built and how to run it
A Python + Streamlit clerk UI (`app.py`) backed by a shared core package (`invoice_guard/`) and a FastAPI REST API (`api.py`):

- `invoice_guard/models.py` — Pydantic v2 schemas for extracted invoices, validation flags, and triage reports.
- `invoice_guard/extractor.py` — Gemini 2.5 Flash structured JSON extractor + local `pdfplumber` / scan-contrast fallback.
- `invoice_guard/validator.py` — Deterministic math, date, required-field, and duplicate/near-duplicate engine.
- `invoice_guard/store.py` — SQLite ledger (`data/invoices.db`) tracking processed invoices and clerk decisions (`APPROVED`, `REVIEW`, `REJECTED`).
- `app.py` — Side-by-side Streamlit clerk workspace with document preview, verification flags, editable fields, and audit ledger tab.
- `api.py` — FastAPI endpoints (`/health`, `/api/analyze`, `/api/invoices`, `/api/invoices/{id}/decision`).

### Run Locally
```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Optional: add your free Google AI Studio key for live Gemini Vision extraction
cp .env.example .env

# Generate the 6 sample invoices & run automated verification
python generate_samples.py
python verify.py

# Launch the Streamlit clerk UI
streamlit run app.py

# (Optional) Launch the FastAPI backend
uvicorn api:app --reload --port 8000
```

## How I checked it works
I built `generate_samples.py` and `verify.py` to test 6 realistic scenarios end-to-end (including messy, duplicate, and broken-math cases). During testing, `verify.py` caught an early regex bug where line-item `Total:` shadowed `Grand Total:`; anchoring the pattern to line start fixed it and all 6 checks passed.

Full results are recorded in `VERIFICATION_LOG.md`:
- `01_clean_apex_it.pdf` -> `SAFE_TO_APPROVE` (0 flags)
- `02_math_error_metro_cleaning.pdf` -> `BLOCKED` (`TOTAL_MATH_MISMATCH`: 1000 + 200 != 1350)
- `03_duplicate_exact_apex_it.pdf` -> `BLOCKED` (`EXACT_DUPLICATE` of `INV-2026-0412`)
- `04_near_duplicate_typo_apex_it.pdf` -> `NEEDS_HUMAN_REVIEW` (`NEAR_DUPLICATE`: same vendor + £2,400 total, `INV-2026-0412A`)
- `05_messy_scan_greenfield_landscaping.png` -> `NEEDS_HUMAN_REVIEW` (`MISSING_PO_NUMBER`, `LOW_EXTRACTION_CONFIDENCE`)
- `06_missing_fields_rapid_couriers.pdf` -> `BLOCKED` (`MISSING_INVOICE_NUMBER`, `MISSING_PO_NUMBER`, `DUE_BEFORE_INVOICE_DATE`)

## How I used AI tools
- **Architecture & Scaffolding:** Used Gemini to brainstorm the separation between probabilistic AI extraction and deterministic Python validation, and to scaffold the Pydantic models, Streamlit UI, and FastAPI endpoints.
- **Test Fixture Generation:** Used AI-assisted scripting to generate realistic PDF and skewed/noisy PNG test invoices (`generate_samples.py`).
- **Verification & Debugging:** Ran `verify.py` locally against all 6 fixtures; caught and fixed the regex anchoring bug in `extractor.py` after inspecting the failed assertion output.

## What I'd do next with more time
- **Multi-page PDF & table stitching:** Send all rendered pages to Gemini Vision and aggregate line items across page breaks.
- **PO & supplier master-data matching:** Cross-check extracted PO numbers and bank details against a council ERP vendor table to catch vendor-impersonation fraud.
- **Role-based approvals & ERP export:** Add two-person sign-off above a configurable spend threshold and one-click CSV/JSON export for the payment run.

## Demo: [Add link to your 3-5 minute video or live Streamlit URL]
