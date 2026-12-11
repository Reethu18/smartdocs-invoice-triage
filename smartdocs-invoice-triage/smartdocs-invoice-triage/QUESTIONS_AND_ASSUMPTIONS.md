# Questions & Assumptions

## Questions for the City Council Accounts Team
1. **Duplicate Detection Scope:** Should we block only exact `(vendor, invoice_number)` matches, or also flag near-duplicates where the vendor and total match closely but the invoice number has a typo (e.g., `INV-104` vs `INV-104A`)?
2. **Approval Policy:** If an invoice is missing a Purchase Order (PO) number, should it be hard-blocked or routed to `NEEDS_HUMAN_REVIEW`?
3. **Math Tolerance:** Is a `±0.02` rounding tolerance acceptable for VAT/line-item calculations?
4. **Scan Quality & Multi-Page Invoices:** How common are multi-page PDFs or rotated/hand-annotated scans, and is there a minimum confidence threshold below which clerks must always re-verify?
5. **ERP Integration:** What output format (CSV, JSON webhook, or direct API) does the council's payment system expect once a clerk clicks Approve?

## Assumptions Made
- **Never auto-correct invoice math:** The AI extractor is instructed to read numbers literally as printed; all arithmetic verification happens deterministically in Python (`invoice_guard/validator.py`).
- **Three-tier triage:**
  - `SAFE_TO_APPROVE` (Green): zero errors and zero warnings.
  - `NEEDS_HUMAN_REVIEW` (Amber): warnings only (missing PO, low confidence `< 0.80`, near-duplicate).
  - `BLOCKED` (Red): hard errors (exact duplicate, math mismatch `> 0.02`, missing invoice number/vendor/total, or `due_date < invoice_date`).
- **Human-in-the-loop editing:** Clerks can edit extracted fields before clicking Approve, Review, or Reject, and every decision is persisted in SQLite (`data/invoices.db`) for auditability and future duplicate checks.
