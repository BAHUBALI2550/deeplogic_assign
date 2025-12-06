from __future__ import annotations
from typing import List, Optional
from datetime import date
from pydantic import BaseModel, Field, validator


class LineItem(BaseModel):
    description: str = Field(..., description="Item/service description")
    quantity: float = Field(..., ge=0, description="Quantity or hours")
    unit_price: float = Field(..., ge=0, description="Price per unit, excl. tax")
    line_total: float = Field(..., ge=0, description="Line total (quantity * unit_price)")


class Invoice(BaseModel):
    invoice_number: str
    external_reference: Optional[str] = None

    invoice_date: date
    due_date: Optional[date] = None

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
    source_pdf: Optional[str] = None  # filled by extractor

    line_items: List[LineItem] = Field(default_factory=list)

    @validator("currency")
    def normalize_currency(cls, v: str) -> str:
        if not v:
            return v
        return v.strip().upper()
