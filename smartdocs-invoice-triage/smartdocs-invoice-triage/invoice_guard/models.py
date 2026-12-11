from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class TriageStatus(str, Enum):
    SAFE_TO_APPROVE = "SAFE_TO_APPROVE"
    NEEDS_HUMAN_REVIEW = "NEEDS_HUMAN_REVIEW"
    BLOCKED = "BLOCKED"


class FlagSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class LineItem(BaseModel):
    description: str
    quantity: float = 1.0
    unit_price: float = 0.0
    line_total: float = 0.0


class ExtractedInvoice(BaseModel):
    vendor_name: Optional[str] = None
    invoice_number: Optional[str] = None
    po_number: Optional[str] = None
    invoice_date: Optional[str] = None  # YYYY-MM-DD
    due_date: Optional[str] = None      # YYYY-MM-DD
    currency: str = "GBP"
    subtotal: Optional[float] = None
    tax_amount: Optional[float] = 0.0
    total_amount: Optional[float] = None
    line_items: list[LineItem] = Field(default_factory=list)
    extraction_confidence: float = Field(default=0.95, ge=0.0, le=1.0)
    extraction_source: str = "gemini"
    raw_notes: Optional[str] = None


class ValidationFlag(BaseModel):
    code: str
    severity: FlagSeverity
    message: str
    field: Optional[str] = None


class VerificationReport(BaseModel):
    invoice_id: str
    file_name: str
    file_hash: str
    status: TriageStatus
    extracted: ExtractedInvoice
    flags: list[ValidationFlag] = Field(default_factory=list)
    duplicate_of_id: Optional[str] = None
    summary: str
