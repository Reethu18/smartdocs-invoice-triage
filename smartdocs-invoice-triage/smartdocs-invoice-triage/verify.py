from __future__ import annotations

import tempfile
from pathlib import Path

from invoice_guard.models import TriageStatus
from invoice_guard.pipeline import process_invoice_file
from invoice_guard.store import InvoiceStore


SAMPLE_DIR = Path("sample_invoices")

EXPECTED = {
    "01_clean_apex_it.pdf": TriageStatus.SAFE_TO_APPROVE,
    "02_math_error_metro_cleaning.pdf": TriageStatus.BLOCKED,
    "03_duplicate_exact_apex_it.pdf": TriageStatus.BLOCKED,
    "04_near_duplicate_typo_apex_it.pdf": TriageStatus.NEEDS_HUMAN_REVIEW,
    "05_messy_scan_greenfield_landscaping.png": TriageStatus.NEEDS_HUMAN_REVIEW,
    "06_missing_fields_rapid_couriers.pdf": TriageStatus.BLOCKED,
}


def main() -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        db_path = Path(tmpdir) / "verify.db"
        store = InvoiceStore(db_path)

        rows_md = [
            "# Verification Log",
            "",
            "Automated run across 6 test invoices (clean, math error, exact duplicate, near-duplicate typo, messy scan, missing fields/inverted dates).",
            "",
            "| Test File | Vendor | Inv # | Total | Expected Status | Actual Status | Flags Caught |",
            "| :--- | :--- | :--- | ---: | :--- | :--- | :--- |",
        ]

        all_passed = True
        for file_path in sorted(SAMPLE_DIR.iterdir()):
            report = process_invoice_file(file_path, store=store, save_to_store=True)
            if file_path.name == "01_clean_apex_it.pdf":
                store.update_decision(report.invoice_id, "APPROVED")

            expected_status = EXPECTED.get(file_path.name)
            if expected_status and report.status != expected_status:
                all_passed = False

            flag_codes = ", ".join(f.code for f in report.flags) if report.flags else "None"
            total_str = f"{report.extracted.total_amount:.2f}" if report.extracted.total_amount else "N/A"
            rows_md.append(
                f"| `{file_path.name}` | {report.extracted.vendor_name or 'N/A'} | "
                f"{report.extracted.invoice_number or 'N/A'} | {total_str} | "
                f"`{expected_status.value if expected_status else 'N/A'}` | "
                f"`{report.status.value}` | {flag_codes} |"
            )

        rows_md.append("")
        rows_md.append(f"**Result:** {'ALL 6 CHECKS PASSED' if all_passed else 'SOME CHECKS FAILED'}")
        Path("VERIFICATION_LOG.md").write_text("\n".join(rows_md) + "\n", encoding="utf-8")
        print("\n".join(rows_md))

        if not all_passed:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
