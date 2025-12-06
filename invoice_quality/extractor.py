from __future__ import annotations
import os
import re
from typing import List, Dict, Any, Optional
from datetime import datetime
import pdfplumber

from .schema import Invoice, LineItem


DATE_PATTERNS = [
    r"\b(\d{4}-\d{2}-\d{2})\b",          # YYYY-DD-MM
    r"\b(\d{2}[./-]\d{2}[./-]\d{4})\b",  # MM/DD/YYYY
]

AMOUNT_PATTERN = r"[-+]?\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{2})?"

CURRENCY_TOKENS = ["EUR", "USD", "INR", "GBP"]
CURRENCY_SYMBOL_MAP = {
    "€": "EUR",
    "$": "USD",
    "₹": "INR",
}


def _parse_date(text: str) -> Optional[datetime]:
    text = text.strip()
    for pattern in DATE_PATTERNS:
        m = re.search(pattern, text)
        if m:
            val = m.group(1)
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
                try:
                    return datetime.strptime(val, fmt)
                except ValueError:
                    continue
    return None


def _parse_amount(text: str) -> Optional[float]:
    m = re.search(AMOUNT_PATTERN, text)
    if not m:
        return None
    raw = m.group(0)
    # normalize "1.234,56" or "1,234.56"
    if raw.count(",") > 0 and raw.count(".") > 0:
        # guess: comma thousand, dot decimal
        raw = raw.replace(",", "")
    else:
        # if only comma, treat as decimal separator
        if "," in raw and "." not in raw:
            raw = raw.replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def _extract_text_from_pdf(path: str) -> str:
    chunks: List[str] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            chunks.append(page.extract_text() or "")
    return "\n".join(chunks)


def _find_currency(full_text: str) -> Optional[str]:
    for symbol, code in CURRENCY_SYMBOL_MAP.items():
        if symbol in full_text:
            return code
    for token in CURRENCY_TOKENS:
        if re.search(rf"\b{token}\b", full_text, re.IGNORECASE):
            return token.upper()
    return None


def _find_label_value(full_text: str, labels: List[str]) -> Optional[str]:
    """
    Look for lines like "Invoice No: INV-001" or "Invoice Number INV-001"
    """
    lines = full_text.splitlines()
    pattern = re.compile(
        r"(?:" + "|".join(re.escape(l) for l in labels) + r")\s*[:#-]?\s*(.+)$",
        re.IGNORECASE,
    )
    for line in lines:
        m = pattern.search(line)
        if m:
            return m.group(1).strip()
    return None


def _extract_invoice_number(full_text: str) -> Optional[str]:
    labels = ["Invoice No", "Invoice Number", "Invoice #", "Tax Invoice No"]
    return _find_label_value(full_text, labels)


def _extract_invoice_date(full_text: str) -> Optional[datetime]:
    labels = ["Invoice Date", "Date"]
    val = _find_label_value(full_text, labels)
    if val:
        dt = _parse_date(val)
        if dt:
            return dt

    # fallback: first date in document
    for pattern in DATE_PATTERNS:
        m = re.search(pattern, full_text)
        if m:
            for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
                try:
                    return datetime.strptime(m.group(1), fmt)
                except ValueError:
                    continue
    return None


def _extract_due_date(full_text: str) -> Optional[datetime]:
    labels = ["Due Date", "Payment Due"]
    val = _find_label_value(full_text, labels)
    if val:
        return _parse_date(val)
    return None


def _extract_party_block(full_text: str, header_labels: List[str]) -> Optional[str]:
    """
    Very simple heuristic:
    Find line containing label ("Bill To", "Buyer", etc.) and return the next 2–4 lines.
    """
    lines = full_text.splitlines()
    for i, line in enumerate(lines):
        for lab in header_labels:
            if lab.lower() in line.lower():
                # gather a few following lines
                block = [lines[i].strip()]
                for j in range(1, 4):
                    if i + j < len(lines):
                        block.append(lines[i + j].strip())
                return "\n".join(block)
    return None


def _extract_seller_name(full_text: str) -> Optional[str]:
    # heuristic: top few lines often have seller
    lines = [l.strip() for l in full_text.splitlines() if l.strip()]
    if lines:
        return lines[0]  # very rough, but okay for assignment
    return None


def _extract_buyer_name_and_address(full_text: str) -> (Optional[str], Optional[str]):
    block = _extract_party_block(full_text, ["Bill To", "Buyer", "Customer"])
    if not block:
        return None, None
    lines = [l for l in block.splitlines() if l]
    if not lines:
        return None, None
    return lines[0], "\n".join(lines[1:]) if len(lines) > 1 else None


def _extract_totals(full_text: str) -> Dict[str, Optional[float]]:
    lines = full_text.splitlines()
    net_labels = ["Net Total", "Subtotal", "Total (excl. VAT)", "Total Before Tax"]
    tax_labels = ["VAT", "Tax", "GST"]
    gross_labels = ["Total", "Grand Total", "Total Amount", "Invoice Total"]

    def find_amount_by_labels(labels: List[str]) -> Optional[float]:
        pattern = re.compile(
            r"(?:" + "|".join(re.escape(l) for l in labels) + r").*?(" + AMOUNT_PATTERN + ")",
            re.IGNORECASE,
        )
        for line in lines[::-1]:  # search from bottom
            m = pattern.search(line)
            if m:
                return _parse_amount(m.group(1))
        return None

    return {
        "net_total": find_amount_by_labels(net_labels),
        "tax_amount": find_amount_by_labels(tax_labels),
        "gross_total": find_amount_by_labels(gross_labels),
    }


def _extract_line_items(full_text: str) -> List[LineItem]:
    """
    Extremely simplified line item extraction:
    - Look for lines that look like "<description>  qty  unit  total"
    - The sample invoices may vary; this is intentionally heuristic.
    """
    items: List[LineItem] = []
    lines = [l for l in full_text.splitlines() if l.strip()]

    # naive approach: any line with 3+ numbers we treat as item row
    for line in lines:
        nums = re.findall(AMOUNT_PATTERN, line)
        if len(nums) >= 3:
            # assume: description then quantity, unit_price, line_total
            try:
                parts = line.split()
                # description = everything before last 3 tokens
                if len(parts) < 4:
                    continue
                desc = " ".join(parts[:-3])
                quantity = _parse_amount(parts[-3]) or 0.0
                unit_price = _parse_amount(parts[-2]) or 0.0
                line_total = _parse_amount(parts[-1]) or 0.0
                if desc and line_total > 0:
                    items.append(
                        LineItem(
                            description=desc,
                            quantity=quantity,
                            unit_price=unit_price,
                            line_total=line_total,
                        )
                    )
            except Exception:
                continue
    return items


def extract_invoice_from_pdf(path: str) -> Invoice:
    text = _extract_text_from_pdf(path)

    invoice_number = _extract_invoice_number(text) or os.path.basename(path)
    invoice_date_dt = _extract_invoice_date(text) or datetime.today()
    due_date_dt = _extract_due_date(text)

    seller_name = _extract_seller_name(text) or "UNKNOWN_SELLER"
    buyer_name, buyer_address = _extract_buyer_name_and_address(text)

    currency = _find_currency(text) or "EUR"

    totals = _extract_totals(text)
    net_total = totals["net_total"] or 0.0
    tax_amount = totals["tax_amount"] or 0.0
    gross_total = totals["gross_total"] or (net_total + tax_amount)

    line_items = _extract_line_items(text)

    invoice = Invoice(
        invoice_number=invoice_number,
        external_reference=None,
        invoice_date=invoice_date_dt.date(),
        due_date=due_date_dt.date() if due_date_dt else None,
        seller_name=seller_name,
        seller_tax_id=None,
        seller_address=None,
        buyer_name=buyer_name or "UNKNOWN_BUYER",
        buyer_tax_id=None,
        buyer_address=buyer_address,
        currency=currency,
        net_total=net_total,
        tax_amount=tax_amount,
        gross_total=gross_total,
        payment_terms=None,
        source_pdf=os.path.basename(path),
        line_items=line_items,
    )
    return invoice


def extract_invoices_from_dir(pdf_dir: str) -> List[Invoice]:
    invoices: List[Invoice] = []
    for fname in os.listdir(pdf_dir):
        if fname.lower().endswith(".pdf"):
            path = os.path.join(pdf_dir, fname)
            try:
                invoice = extract_invoice_from_pdf(path)
                invoices.append(invoice)
            except Exception as e:
                # For production, you'd log this properly
                print(f"Failed to extract {fname}: {e}")
    return invoices
