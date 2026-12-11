from __future__ import annotations

import hashlib
import uuid
from pathlib import Path
from typing import Optional

from .extractor import extract_invoice
from .models import VerificationReport
from .store import InvoiceStore
from .validator import validate_invoice


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def process_invoice_file(
    file_path: Path,
    store: InvoiceStore,
    api_key: Optional[str] = None,
    save_to_store: bool = True,
) -> VerificationReport:
    file_hash = compute_sha256(file_path)
    invoice_id = f"CHK-{uuid.uuid4().hex[:8].upper()}"
    extracted = extract_invoice(file_path, api_key=api_key)
    report = validate_invoice(
        invoice_id=invoice_id,
        file_name=file_path.name,
        file_hash=file_hash,
        extracted=extracted,
        store=store,
    )
    if save_to_store:
        store.save_report(report.model_dump())
    return report
