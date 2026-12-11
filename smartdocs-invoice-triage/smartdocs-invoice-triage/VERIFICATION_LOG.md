# Verification Log

Automated run across 6 test invoices (clean, math error, exact duplicate, near-duplicate typo, messy scan, missing fields/inverted dates).

| Test File | Vendor | Inv # | Total | Expected Status | Actual Status | Flags Caught |
| :--- | :--- | :--- | ---: | :--- | :--- | :--- |
| `01_clean_apex_it.pdf` | Apex IT Services Ltd | INV-2026-0412 | 2400.00 | `SAFE_TO_APPROVE` | `SAFE_TO_APPROVE` | None |
| `02_math_error_metro_cleaning.pdf` | Metro Facilities & Cleaning Co | MFC-8841 | 1350.00 | `BLOCKED` | `BLOCKED` | TOTAL_MATH_MISMATCH |
| `03_duplicate_exact_apex_it.pdf` | Apex IT Services Ltd | INV-2026-0412 | 2400.00 | `BLOCKED` | `BLOCKED` | EXACT_DUPLICATE |
| `04_near_duplicate_typo_apex_it.pdf` | Apex IT Services Ltd | INV-2026-0412A | 2400.00 | `NEEDS_HUMAN_REVIEW` | `NEEDS_HUMAN_REVIEW` | NEAR_DUPLICATE, NEAR_DUPLICATE |
| `05_messy_scan_greenfield_landscaping.png` | Greenfield Grounds & Landscaping Ltd | GF-2026-883 | 1500.00 | `NEEDS_HUMAN_REVIEW` | `NEEDS_HUMAN_REVIEW` | MISSING_PO_NUMBER, LOW_EXTRACTION_CONFIDENCE |
| `06_missing_fields_rapid_couriers.pdf` | Rapid Civic Couriers | N/A | 162.00 | `BLOCKED` | `BLOCKED` | MISSING_INVOICE_NUMBER, MISSING_PO_NUMBER, DUE_BEFORE_INVOICE_DATE |

**Result:** ALL 6 CHECKS PASSED
