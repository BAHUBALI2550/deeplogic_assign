
---

# 📄 Invoice Quality Control Service

A small Python project that can:

1. **Extract data from invoice PDF files**
2. **Validate the extracted invoices** using rules
3. **Run as a CLI tool (command line)**
4. **Expose a small HTTP API** built with FastAPI

This project was built as an assignment to learn about PDF extraction, data validation, and basic API development.

---

## 🚀 Project Features

### ✔ Extract invoice data from PDFs

Using `pdfplumber`, the project reads the text and pulls fields like:

* invoice number
* dates
* seller & buyer names
* totals (net, tax, gross)
* currency
* line items (simple detection)

---

### ✔ Validate invoice data

The validator checks things like:

* required fields
* valid dates
* matching totals (net + tax = gross)
* line item sum
* no duplicates in the same batch

It returns a summary that shows:

* how many invoices are valid
* how many are invalid
* what errors were found

---

### ✔ CLI Tool

You can run all functions from the terminal:

#### Extract only:

```
python -m invoice_qc.cli extract --pdf-dir pdfs --output extracted.json
```

#### Validate only:

```
python -m invoice_qc.cli validate --input extracted.json --report report.json
```

#### Full pipeline (extract + validate):

```
python -m invoice_qc.cli full-run --pdf-dir pdfs --report full_report.json
```

---

### ✔ FastAPI HTTP API

Start the server:

```
uvicorn invoice_qc.api:app --reload
```

API endpoints:

* `GET /health` → returns `{ "status": "ok" }`
* `POST /validate-json` → submit invoice JSON and get validation results

You can test everything visually at:

👉 **[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)**

---

## 📁 Folder Structure

```
invoice-qc-service/
│
├── invoice_qc/
│   ├── schema.py        # invoice data model
│   ├── extractor.py     # PDF → JSON extraction
│   ├── validator.py     # validation rules
│   ├── cli.py           # command line tool
│   ├── api.py           # FastAPI service
│
├── pdfs/                # place your invoice PDFs here
├── requirements.txt
└── README.md
```

---

## ⚙️ Installation

1. Create virtual environment

```
python -m venv .venv
```

2. Activate it
   **Windows:**

```
.venv\Scripts\activate
```

**Mac/Linux:**

```
source .venv/bin/activate
```

3. Install dependencies:

```
pip install -r requirements.txt
```

---

## 🧪 Usage Examples

### Extract:

```
python -m invoice_qc.cli extract --pdf-dir pdfs --output extracted.json
```

### Validate:

```
python -m invoice_qc.cli validate --input extracted.json --report report.json
```

### API:

Start server:

```
uvicorn invoice_qc.api:app --reload
```

Then open:
👉 `http://127.0.0.1:8000/docs`

---

## 📌 Assumptions & Limitations

* PDF extraction is basic and may miss complex invoice layouts
* Line item detection is simple
* Only a few currencies are supported (EUR, USD, INR, GBP)
* Duplicate detection works only within the same batch

---

## 🤖 AI Usage Notes

I used AI (ChatGPT) for:

* Generating regex suggestions
* Helping design the FastAPI structure
* Fixing small bugs in validation logic
* Writing helper functions
* Writing readme file

One example where AI was wrong:
It suggested using `str | None` which works only in Python 3.10+.
I fixed it by switching to `Optional[str]` for Python 3.9 compatibility.

---

