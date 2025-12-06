from __future__ import annotations
from typing import List, Dict, Any, Optional

from fastapi import FastAPI
from pydantic import BaseModel

from .validate import validate_invoices


app = FastAPI(
    title="Invoice QC Service",
    version="0.1.0",
    description="Invoice Extraction & Quality Control HTTP API",
)


class InvoiceInput(BaseModel):
    # Keep it simple: accept strings for dates, validator will parse into schema.Invoice later if needed
    invoice_number: str
    external_reference: Optional[str] = None

    invoice_date: str
    due_date: Optional[str] = None

    seller_name: str
    seller_tax_id: Optional[str] = None
    seller_address: Optional[str] = None

    buyer_name: str
    buyer_tax_id: Optional[str] = None
    buyer_address: Optional[str] = None

    currency: str

    net_total: float
    tax_amount: float
    gross_total: float

    payment_terms: Optional[str] = None
    source_pdf: Optional[str] = None

    # very loose here: we let the validator rebuild proper LineItem models
    line_items: List[Dict[str, Any]] = []


class ValidationResponse(BaseModel):
    summary: Dict[str, Any]
    invoices: List[Dict[str, Any]]


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/validate-json", response_model=ValidationResponse)
async def validate_json(invoices: List[InvoiceInput]):
    raw_list = [inv.dict() for inv in invoices]
    per_invoice, summary = validate_invoices(raw_list)
    return ValidationResponse(summary=summary, invoices=per_invoice)
