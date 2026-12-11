from __future__ import annotations

from datetime import datetime
from difflib import SequenceMatcher
from typing import Optional

from .models import (
    ExtractedInvoice,
    FlagSeverity,
    TriageStatus,
    ValidationFlag,
    VerificationReport,
)
from .store import InvoiceStore


TOLERANCE = 0.02


def _parse_date(date_str: Optional[str]) -> Optional[datetime]:
    if not date_str:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(date_str.strip(), fmt)
        except ValueError:
            continue
    return None


def validate_invoice(
    invoice_id: str,
    file_name: str,
    file_hash: str,
    extracted: ExtractedInvoice,
    store: InvoiceStore,
) -> VerificationReport:
    flags: list[ValidationFlag] = []
    duplicate_of_id: Optional[str] = None

    # 1. Required fields check
    if not extracted.vendor_name or not extracted.vendor_name.strip():
        flags.append(
            ValidationFlag(
                code="MISSING_VENDOR",
                severity=FlagSeverity.ERROR,
                message="Supplier/vendor name could not be extracted.",
                field="vendor_name",
            )
        )

    if not extracted.invoice_number or not extracted.invoice_number.strip():
        flags.append(
            ValidationFlag(
                code="MISSING_INVOICE_NUMBER",
                severity=FlagSeverity.ERROR,
                message="Invoice number is missing — cannot verify uniqueness.",
                field="invoice_number",
            )
        )

    if extracted.total_amount is None or extracted.total_amount <= 0:
        flags.append(
            ValidationFlag(
                code="INVALID_TOTAL",
                severity=FlagSeverity.ERROR,
                message="Total amount is missing or non-positive.",
                field="total_amount",
            )
        )

    if not extracted.invoice_date:
        flags.append(
            ValidationFlag(
                code="MISSING_INVOICE_DATE",
                severity=FlagSeverity.WARNING,
                message="Invoice date is missing; verify against document.",
                field="invoice_date",
            )
        )

    if not extracted.po_number:
        flags.append(
            ValidationFlag(
                code="MISSING_PO_NUMBER",
                severity=FlagSeverity.WARNING,
                message="Purchase Order (PO) number not found; council policy may require PO matching.",
                field="po_number",
            )
        )

    # 2. Date sanity check
    inv_dt = _parse_date(extracted.invoice_date)
    due_dt = _parse_date(extracted.due_date)
    if inv_dt and due_dt and due_dt < inv_dt:
        flags.append(
            ValidationFlag(
                code="DUE_BEFORE_INVOICE_DATE",
                severity=FlagSeverity.ERROR,
                message=f"Due date ({extracted.due_date}) is earlier than invoice date ({extracted.invoice_date}).",
                field="due_date",
            )
        )

    # 3. Line-item & total math checks
    if extracted.line_items:
        computed_subtotal = 0.0
        for idx, item in enumerate(extracted.line_items, start=1):
            expected_line = round(item.quantity * item.unit_price, 2)
            if abs(expected_line - item.line_total) > TOLERANCE:
                flags.append(
                    ValidationFlag(
                        code="LINE_MATH_MISMATCH",
                        severity=FlagSeverity.ERROR,
                        message=(
                            f"Line {idx} ('{item.description}'): {item.quantity} × {item.unit_price:.2f} "
                            f"= {expected_line:.2f}, but invoice states {item.line_total:.2f}."
                        ),
                        field="line_items",
                    )
                )
            computed_subtotal += item.line_total

        if extracted.subtotal is not None and abs(computed_subtotal - extracted.subtotal) > TOLERANCE:
            flags.append(
                ValidationFlag(
                    code="SUBTOTAL_MISMATCH",
                    severity=FlagSeverity.ERROR,
                    message=(
                        f"Sum of line items ({computed_subtotal:.2f}) does not match "
                        f"stated subtotal ({extracted.subtotal:.2f})."
                    ),
                    field="subtotal",
                )
            )
    else:
        flags.append(
            ValidationFlag(
                code="NO_LINE_ITEMS",
                severity=FlagSeverity.WARNING,
                message="No line items were extracted; manual line-by-line check recommended.",
                field="line_items",
            )
        )

    if extracted.subtotal is not None and extracted.total_amount is not None:
        tax = extracted.tax_amount or 0.0
        expected_total = round(extracted.subtotal + tax, 2)
        if abs(expected_total - extracted.total_amount) > TOLERANCE:
            flags.append(
                ValidationFlag(
                    code="TOTAL_MATH_MISMATCH",
                    severity=FlagSeverity.ERROR,
                    message=(
                        f"Subtotal ({extracted.subtotal:.2f}) + Tax ({tax:.2f}) = {expected_total:.2f}, "
                        f"but stated total is {extracted.total_amount:.2f}."
                    ),
                    field="total_amount",
                )
            )

    # 4. Extraction confidence check
    if extracted.extraction_confidence < 0.80:
        flags.append(
            ValidationFlag(
                code="LOW_EXTRACTION_CONFIDENCE",
                severity=FlagSeverity.WARNING,
                message=(
                    f"Document scan quality or layout reduced extraction confidence "
                    f"({extracted.extraction_confidence:.0%}). Please visually verify all fields."
                ),
            )
        )

    # 5. Duplicate & near-duplicate check
    dups = store.find_potential_duplicates(
        file_hash=file_hash,
        vendor_name=extracted.vendor_name,
        invoice_number=extracted.invoice_number,
        total_amount=extracted.total_amount,
        exclude_id=invoice_id,
    )
    for dup in dups:
        match_type = dup["match_type"]
        if match_type in ("EXACT_FILE_HASH", "EXACT_VENDOR_INVOICE_NO"):
            duplicate_of_id = dup["invoice_id"]
            flags.append(
                ValidationFlag(
                    code="EXACT_DUPLICATE",
                    severity=FlagSeverity.ERROR,
                    message=(
                        f"Duplicate detected ({match_type}): matches existing record {dup['invoice_id']} "
                        f"({dup['vendor_name']} / {dup['invoice_number']}, decision: {dup['clerk_decision']})."
                    ),
                    field="invoice_number",
                )
            )
            break
        elif match_type == "NEAR_DUPLICATE_VENDOR_AMOUNT":
            duplicate_of_id = dup["invoice_id"]
            sim = SequenceMatcher(
                None,
                (extracted.invoice_number or "").lower(),
                (dup.get("invoice_number") or "").lower(),
            ).ratio()
            flags.append(
                ValidationFlag(
                    code="NEAR_DUPLICATE",
                    severity=FlagSeverity.WARNING,
                    message=(
                        f"Possible near-duplicate: same vendor '{dup['vendor_name']}' and total "
                        f"{dup['total_amount']:.2f} as {dup['invoice_id']} (invoice #{dup['invoice_number']}, "
                        f"number similarity {sim:.0%}). Verify before paying."
                    ),
                    field="invoice_number",
                )
            )

    # 6. Triage decision
    has_error = any(f.severity == FlagSeverity.ERROR for f in flags)
    has_warning = any(f.severity == FlagSeverity.WARNING for f in flags)

    if has_error:
        status = TriageStatus.BLOCKED
        summary = "Blocked: critical validation or duplicate error detected. Do not approve without resolution."
    elif has_warning:
        status = TriageStatus.NEEDS_HUMAN_REVIEW
        summary = "Needs human look: potential discrepancy, missing optional field, or scan-quality warning."
    else:
        status = TriageStatus.SAFE_TO_APPROVE
        summary = "Safe to approve: all required fields, math checks, and duplicate checks passed."

    return VerificationReport(
        invoice_id=invoice_id,
        file_name=file_name,
        file_hash=file_hash,
        status=status,
        extracted=extracted,
        flags=flags,
        duplicate_of_id=duplicate_of_id,
        summary=summary,
    )
