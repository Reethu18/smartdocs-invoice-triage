from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import pandas as pd
import pypdfium2 as pdfium
import streamlit as st
from PIL import Image

from invoice_guard.models import FlagSeverity, TriageStatus
from invoice_guard.pipeline import process_invoice_file
from invoice_guard.store import InvoiceStore


st.set_page_config(
    page_title="Council Invoice Triage",
    page_icon="🧾",
    layout="wide",
)

SAMPLE_DIR = Path("sample_invoices")
store = InvoiceStore()


def render_preview(file_path: Path) -> None:
    if file_path.suffix.lower() == ".pdf":
        pdf = pdfium.PdfDocument(str(file_path))
        page = pdf[0]
        bitmap = page.render(scale=2.0)
        pil_image = bitmap.to_pil()
        st.image(pil_image, caption=f"{file_path.name} (Page 1 of {len(pdf)})", use_container_width=True)
    else:
        img = Image.open(file_path)
        st.image(img, caption=file_path.name, use_container_width=True)


def status_banner(status: TriageStatus, summary: str) -> None:
    if status == TriageStatus.SAFE_TO_APPROVE:
        st.success(f"**SAFE TO APPROVE** — {summary}")
    elif status == TriageStatus.NEEDS_HUMAN_REVIEW:
        st.warning(f"**NEEDS HUMAN LOOK** — {summary}")
    else:
        st.error(f"**BLOCKED** — {summary}")


st.title("Council Accounts Payable — Invoice Triage")
st.caption(
    "Upload a supplier invoice (PDF or scan) to extract structured fields, run deterministic math & "
    "duplicate checks, and decide what is safe to approve."
)

with st.sidebar:
    st.header("Settings")
    api_key_input = st.text_input(
        "Gemini API Key (optional)",
        value=os.getenv("GEMINI_API_KEY", ""),
        type="password",
        help="Uses Gemini 2.5 Flash when provided; otherwise runs in offline parser/demo mode.",
    )
    st.divider()
    st.subheader("Quick Demo Invoices")
    sample_files = sorted(SAMPLE_DIR.glob("*")) if SAMPLE_DIR.exists() else []
    selected_sample = st.selectbox(
        "Or pick a bundled test invoice:",
        options=[None] + sample_files,
        format_func=lambda p: "— Select a sample —" if p is None else p.name,
    )

tab_triage, tab_ledger = st.tabs(["Invoice Triage", "Processed Ledger & Audit Log"])

with tab_triage:
    uploaded = st.file_uploader(
        "Upload supplier invoice (PDF, PNG, JPG)",
        type=["pdf", "png", "jpg", "jpeg"],
    )

    active_path: Path | None = None
    tmp_dir_obj = None

    if uploaded is not None:
        tmp_dir_obj = tempfile.TemporaryDirectory()
        active_path = Path(tmp_dir_obj.name) / uploaded.name
        active_path.write_bytes(uploaded.getvalue())
    elif selected_sample is not None:
        active_path = selected_sample

    if active_path is None:
        st.info("Upload an invoice above or select one of the 6 bundled test invoices in the sidebar.")
    else:
        cache_key = f"{active_path.name}:{active_path.stat().st_mtime}"
        if st.session_state.get("last_key") != cache_key:
            with st.spinner("Extracting fields and running verification checks..."):
                report = process_invoice_file(
                    active_path,
                    store=store,
                    api_key=api_key_input or None,
                    save_to_store=True,
                )
            st.session_state["last_key"] = cache_key
            st.session_state["last_report"] = report
        else:
            report = st.session_state["last_report"]

        status_banner(report.status, report.summary)

        col_left, col_right = st.columns([1, 1.2], gap="large")

        with col_left:
            st.subheader("Document Preview")
            render_preview(active_path)

        with col_right:
            st.subheader("Verification Checks")
            if not report.flags:
                st.write("All deterministic math, date, required-field, and duplicate checks passed.")
            else:
                for flag in report.flags:
                    if flag.severity == FlagSeverity.ERROR:
                        st.error(f"**[{flag.code}]** {flag.message}")
                    elif flag.severity == FlagSeverity.WARNING:
                        st.warning(f"**[{flag.code}]** {flag.message}")
                    else:
                        st.info(f"**[{flag.code}]** {flag.message}")

            st.subheader("Extracted Fields (Editable before Approval)")
            ext = report.extracted
            c1, c2 = st.columns(2)
            vendor = c1.text_input("Vendor Name", value=ext.vendor_name or "")
            inv_no = c2.text_input("Invoice Number", value=ext.invoice_number or "")
            po_no = c1.text_input("PO Number", value=ext.po_number or "")
            inv_date = c2.text_input("Invoice Date", value=ext.invoice_date or "")
            due_date = c1.text_input("Due Date", value=ext.due_date or "")
            total_val = c2.number_input(
                f"Total ({ext.currency})",
                value=float(ext.total_amount or 0.0),
                step=0.01,
            )

            st.caption(
                f"Source: `{ext.extraction_source}` · Confidence: `{ext.extraction_confidence:.0%}` · "
                f"Subtotal: `{ext.subtotal}` · Tax: `{ext.tax_amount}`"
            )

            if ext.line_items:
                st.write("**Line Items**")
                df_lines = pd.DataFrame([item.model_dump() for item in ext.line_items])
                st.dataframe(df_lines, use_container_width=True, hide_index=True)

            b1, b2, b3 = st.columns(3)
            edited_payload = ext.model_dump()
            edited_payload.update(
                {
                    "vendor_name": vendor or None,
                    "invoice_number": inv_no or None,
                    "po_number": po_no or None,
                    "invoice_date": inv_date or None,
                    "due_date": due_date or None,
                    "total_amount": total_val,
                }
            )
            if b1.button("Approve for Payment", type="primary", use_container_width=True):
                store.update_decision(report.invoice_id, "APPROVED", edited_payload)
                st.success(f"Invoice {report.invoice_id} marked APPROVED.")
            if b2.button("Flag for Review", use_container_width=True):
                store.update_decision(report.invoice_id, "REVIEW", edited_payload)
                st.warning(f"Invoice {report.invoice_id} marked REVIEW.")
            if b3.button("Reject / Duplicate", use_container_width=True):
                store.update_decision(report.invoice_id, "REJECTED", edited_payload)
                st.error(f"Invoice {report.invoice_id} marked REJECTED.")

with tab_ledger:
    st.subheader("Processed Invoices")
    rows = store.list_invoices()
    if not rows:
        st.write("No invoices processed yet.")
    else:
        display_rows = [
            {
                "ID": r["invoice_id"],
                "File": r["file_name"],
                "Vendor": r["vendor_name"],
                "Invoice #": r["invoice_number"],
                "Date": r["invoice_date"],
                "Total": r["total_amount"],
                "Triage": r["triage_status"],
                "Clerk Decision": r["clerk_decision"],
                "Flags": len(json.loads(r["flags_json"])),
            }
            for r in rows
        ]
        st.dataframe(pd.DataFrame(display_rows), use_container_width=True, hide_index=True)
