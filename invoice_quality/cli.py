from __future__ import annotations
import argparse
import json
import sys
from typing import Any, Dict, List

from .extractor import extract_invoices_from_dir
from .validate import validate_invoices


def cmd_extract(args: argparse.Namespace) -> int:
    invoices = extract_invoices_from_dir(args.pdf_dir)
    data = [inv.dict() for inv in invoices]

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)

    print(f"Extracted {len(invoices)} invoices from {args.pdf_dir}")
    print(f"Saved JSON to {args.output}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    with open(args.input, "r", encoding="utf-8") as f:
        raw_invoices: List[Dict[str, Any]] = json.load(f)

    per_invoice, summary = validate_invoices(raw_invoices)

    report = {
        "summary": summary,
        "invoices": per_invoice,
    }

    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print("Validation summary:")
    print(json.dumps(summary, indent=2))

    # optional: non-zero exit code if invalid invoices
    if summary["invalid_invoices"] > 0:
        return 1
    return 0


def cmd_full_run(args: argparse.Namespace) -> int:
    # extract
    invoices = extract_invoices_from_dir(args.pdf_dir)
    raw = [inv.dict() for inv in invoices]

    # validate
    per_invoice, summary = validate_invoices(raw)

    report = {
        "summary": summary,
        "invoices": per_invoice,
        "extracted_invoices": raw,
    }

    with open(args.report, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, default=str)

    print(f"Processed {len(invoices)} invoices from {args.pdf_dir}")
    print("Validation summary:")
    print(json.dumps(summary, indent=2))

    return 1 if summary["invalid_invoices"] > 0 else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="invoice-qc",
        description="Invoice Extraction & Quality Control CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # extract
    p_extract = subparsers.add_parser("extract", help="Extract invoices from PDFs")
    p_extract.add_argument("--pdf-dir", required=True, help="Directory containing PDF files")
    p_extract.add_argument(
        "--output",
        required=True,
        help="Path to output JSON file to write extracted invoices",
    )
    p_extract.set_defaults(func=cmd_extract)

    # validate
    p_validate = subparsers.add_parser("validate", help="Validate invoices from JSON")
    p_validate.add_argument(
        "--input",
        required=True,
        help="Path to input JSON file with invoices",
    )
    p_validate.add_argument(
        "--report",
        required=True,
        help="Path to output validation report JSON",
    )
    p_validate.set_defaults(func=cmd_validate)

    # full-run
    p_full = subparsers.add_parser(
        "full-run",
        help="Extract from PDFs and validate in one step",
    )
    p_full.add_argument("--pdf-dir", required=True, help="Directory containing PDF files")
    p_full.add_argument(
        "--report",
        required=True,
        help="Path to output validation report JSON",
    )
    p_full.set_defaults(func=cmd_full_run)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    rc = args.func(args)
    sys.exit(rc)


if __name__ == "__main__":
    main()
