from __future__ import annotations

import shutil
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel

from invoice_guard.pipeline import process_invoice_file
from invoice_guard.store import InvoiceStore

app = FastAPI(
    title="Council Invoice Triage API",
    description="AI extraction + deterministic verification for accounts payable clerks.",
    version="1.0.0",
)

store = InvoiceStore()


class DecisionRequest(BaseModel):
    decision: str  # APPROVED | REVIEW | REJECTED
    notes: Optional[str] = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/analyze")
async def analyze_invoice(file: UploadFile = File(...)) -> dict:
    suffix = Path(file.filename or "invoice.pdf").suffix.lower()
    if suffix not in {".pdf", ".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {suffix}")

    with tempfile.TemporaryDirectory() as tmpdir:
        dest = Path(tmpdir) / (file.filename or f"upload{suffix}")
        with open(dest, "wb") as out:
            shutil.copyfileobj(file.file, out)
        report = process_invoice_file(dest, store=store, save_to_store=True)
        return report.model_dump()


@app.get("/api/invoices")
def list_invoices() -> list[dict]:
    return store.list_invoices()


@app.post("/api/invoices/{invoice_id}/decision")
def set_decision(invoice_id: str, body: DecisionRequest) -> dict:
    if body.decision not in {"APPROVED", "REVIEW", "REJECTED"}:
        raise HTTPException(status_code=400, detail="decision must be APPROVED, REVIEW, or REJECTED")
    store.update_decision(invoice_id, body.decision)
    return {"invoice_id": invoice_id, "decision": body.decision}
