from __future__ import annotations
from typing import List, Dict, Any, Tuple
from datetime import date, timedelta

from .schema import Invoice


class InvoiceValidationResult:
    def __init__(self, invoice_id: str, is_valid: bool, errors: List[str]):
        self.invoice_id = invoice_id
        self.is_valid = is_valid
        self.errors = errors

    def to_dict(self) -> Dict[str, Any]:
        return {
            "invoice_id": self.invoice_id,
            "is_valid": self.is_valid,
            "errors": self.errors,
        }


def _within_date_range(d: date) -> bool:
    min_date = date(2000, 1, 1)
    max_date = date.today() + timedelta(days=365)
    return min_date <= d <= max_date


def validate_invoices(raw_invoices: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    raw_invoices: list of dicts (e.g. from JSON)
    Returns: (per_invoice_results_list, summary_dict)
    """
    results: List[InvoiceValidationResult] = []
    error_counts: Dict[str, int] = {}

    # parse into Invoice models
    invoices: List[Invoice] = []
    for raw in raw_invoices:
        try:
            inv = Invoice(**raw)
            invoices.append(inv)
        except Exception as e:
            # Hard failure of schema -> record as invalid invoice with parse error
            invoice_id = raw.get("invoice_number", "<unknown>")
            err_code = "schema_parse_error"
            results.append(InvoiceValidationResult(invoice_id, False, [err_code]))
            error_counts[err_code] = error_counts.get(err_code, 0) + 1

    # duplicate detection map
    seen_keys = {}

    for inv in invoices:
        errors: List[str] = []
        invoice_id = inv.invoice_number

        # ----- Completeness / format rules -----
        if not inv.invoice_number:
            errors.append("missing_field: invoice_number")
        if not inv.invoice_date:
            errors.append("missing_field: invoice_date")

        if not inv.seller_name:
            errors.append("missing_field: seller_name")
        if not inv.buyer_name:
            errors.append("missing_field: buyer_name")

        allowed_currencies = {"EUR", "USD", "INR", "GBP"}
        if inv.currency not in allowed_currencies:
            errors.append("format_error: currency_invalid")

        if not _within_date_range(inv.invoice_date):
            errors.append("format_error: invoice_date_out_of_range")

        if inv.due_date and not _within_date_range(inv.due_date):
            errors.append("format_error: due_date_out_of_range")

        # ----- Business rules -----
        tol = max(0.5, 0.01 * abs(inv.gross_total or 0.0))

        # B1: net_total + tax_amount ≈ gross_total
        if abs((inv.net_total + inv.tax_amount) - inv.gross_total) > tol:
            errors.append("business_rule_failed: totals_mismatch_net_tax_gross")

        # B2: sum(line_total) ≈ net_total
        if inv.line_items:
            sum_lines = sum(li.line_total for li in inv.line_items)
            if abs(sum_lines - inv.net_total) > tol:
                errors.append("business_rule_failed: totals_mismatch_lineitems_net")

        # B3: due_date >= invoice_date
        if inv.due_date and inv.due_date < inv.invoice_date:
            errors.append("business_rule_failed: due_before_invoice_date")

        # ----- Anomaly rules -----
        if inv.net_total < 0:
            errors.append("anomaly: negative_net_total")
        if inv.tax_amount < 0:
            errors.append("anomaly: negative_tax_amount")
        if inv.gross_total < 0:
            errors.append("anomaly: negative_gross_total")
        for li in inv.line_items:
            if li.line_total < 0:
                errors.append("anomaly: negative_line_total")

        # ----- Duplicate detection within batch -----
        key = (inv.invoice_number, inv.seller_name, inv.invoice_date.isoformat())
        if key in seen_keys:
            errors.append("duplicate_invoice: invoice_number_seller_date")
        else:
            seen_keys[key] = True

        is_valid = len(errors) == 0
        result = InvoiceValidationResult(invoice_id, is_valid, errors)
        results.append(result)

        for e in errors:
            error_counts[e] = error_counts.get(e, 0) + 1

    summary = {
        "total_invoices": len(results),
        "valid_invoices": sum(1 for r in results if r.is_valid),
        "invalid_invoices": sum(1 for r in results if not r.is_valid),
        "error_counts": error_counts,
    }

    return [r.to_dict() for r in results], summary
