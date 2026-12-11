from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


DEFAULT_DB_PATH = Path("data/invoices.db")


class InvoiceStore:
    """SQLite persistence for processed invoices to prevent duplicate payments."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS invoices (
                    invoice_id TEXT PRIMARY KEY,
                    file_name TEXT NOT NULL,
                    file_hash TEXT NOT NULL,
                    vendor_name TEXT,
                    vendor_norm TEXT,
                    invoice_number TEXT,
                    invoice_number_norm TEXT,
                    invoice_date TEXT,
                    total_amount REAL,
                    currency TEXT,
                    triage_status TEXT NOT NULL,
                    clerk_decision TEXT NOT NULL DEFAULT 'PENDING',
                    extracted_json TEXT NOT NULL,
                    flags_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    @staticmethod
    def normalize_text(val: Optional[str]) -> str:
        if not val:
            return ""
        return "".join(ch.lower() for ch in val if ch.isalnum())

    def save_report(self, report_dict: dict, clerk_decision: str = "PENDING") -> None:
        ext = report_dict["extracted"]
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO invoices (
                    invoice_id, file_name, file_hash, vendor_name, vendor_norm,
                    invoice_number, invoice_number_norm, invoice_date, total_amount,
                    currency, triage_status, clerk_decision, extracted_json, flags_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    report_dict["invoice_id"],
                    report_dict["file_name"],
                    report_dict["file_hash"],
                    ext.get("vendor_name"),
                    self.normalize_text(ext.get("vendor_name")),
                    ext.get("invoice_number"),
                    self.normalize_text(ext.get("invoice_number")),
                    ext.get("invoice_date"),
                    ext.get("total_amount"),
                    ext.get("currency", "GBP"),
                    report_dict["status"],
                    clerk_decision,
                    json.dumps(ext),
                    json.dumps(report_dict["flags"]),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

    def update_decision(self, invoice_id: str, decision: str, updated_extracted: Optional[dict] = None) -> None:
        with self._connect() as conn:
            if updated_extracted is not None:
                conn.execute(
                    """
                    UPDATE invoices
                    SET clerk_decision = ?,
                        vendor_name = ?,
                        vendor_norm = ?,
                        invoice_number = ?,
                        invoice_number_norm = ?,
                        invoice_date = ?,
                        total_amount = ?,
                        extracted_json = ?
                    WHERE invoice_id = ?
                    """,
                    (
                        decision,
                        updated_extracted.get("vendor_name"),
                        self.normalize_text(updated_extracted.get("vendor_name")),
                        updated_extracted.get("invoice_number"),
                        self.normalize_text(updated_extracted.get("invoice_number")),
                        updated_extracted.get("invoice_date"),
                        updated_extracted.get("total_amount"),
                        json.dumps(updated_extracted),
                        invoice_id,
                    ),
                )
            else:
                conn.execute(
                    "UPDATE invoices SET clerk_decision = ? WHERE invoice_id = ?",
                    (decision, invoice_id),
                )

    def list_invoices(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM invoices ORDER BY created_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def find_potential_duplicates(
        self,
        file_hash: str,
        vendor_name: Optional[str],
        invoice_number: Optional[str],
        total_amount: Optional[float],
        exclude_id: Optional[str] = None,
    ) -> list[dict]:
        vendor_norm = self.normalize_text(vendor_name)
        inv_norm = self.normalize_text(invoice_number)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM invoices WHERE clerk_decision != 'REJECTED'"
            ).fetchall()

        matches = []
        for row in rows:
            r = dict(row)
            if exclude_id and r["invoice_id"] == exclude_id:
                continue
            if r["file_hash"] == file_hash:
                r["match_type"] = "EXACT_FILE_HASH"
                matches.append(r)
            elif vendor_norm and inv_norm and r["vendor_norm"] == vendor_norm and r["invoice_number_norm"] == inv_norm:
                r["match_type"] = "EXACT_VENDOR_INVOICE_NO"
                matches.append(r)
            elif (
                vendor_norm
                and total_amount is not None
                and r["vendor_norm"] == vendor_norm
                and r["total_amount"] is not None
                and abs(float(r["total_amount"]) - float(total_amount)) <= 0.02
            ):
                r["match_type"] = "NEAR_DUPLICATE_VENDOR_AMOUNT"
                matches.append(r)
        return matches
