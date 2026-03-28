# Invoice PDF Batch Processor — Automated Data Extraction Pipeline

## The Problem

Finance teams drown in invoices. Hundreds of PDFs per month from different vendors, each with a slightly different layout. Someone has to open each one, find the invoice number, date, line items, and total, then key it all into a spreadsheet or ERP system. It's slow, error-prone, and nobody enjoys it.

This pipeline automates the extraction. Point it at a folder of invoice PDFs, walk away, come back to a clean CSV ready for import.

## Approach

1. **Directory scanner** watches an input folder for new PDFs (or processes a batch)
2. **Text extraction layer** pulls raw text from each PDF (supports both native text and scanned documents via OCR fallback)
3. **Parser engine** uses regex patterns + heuristic rules to extract structured fields: invoice number, date, vendor name, line items, subtotal, tax, total
4. **Validation step** flags records that couldn't be fully parsed — no silent failures
5. **CSV export** with one row per invoice, ready for spreadsheet or database import

## Tech Stack

- **Python 3.10+**
- `pathlib` — cross-platform file handling
- `re` — pattern matching for invoice fields
- `csv` — structured output
- `logging` — full audit trail of what was processed and what failed
- `dataclasses` — clean data models
- `typing` — full type annotations throughout

In production, you'd add `pdfplumber` or `PyPDF2` for real PDF text extraction and `pytesseract` for OCR. This sample mocks that layer to demonstrate the pipeline architecture without dependencies.

## Sample Output

```csv
filename,invoice_number,date,vendor,subtotal,tax,total,status
invoice_001.pdf,INV-2024-0847,2024-03-15,Acme Corp,1250.00,250.00,1500.00,complete
invoice_002.pdf,INV-2024-0848,2024-03-16,GlobalTech Ltd,3200.00,640.00,3840.00,complete
invoice_003.pdf,,,,,,,parse_error:no_invoice_number
invoice_004.pdf,INV-2024-0850,2024-03-18,Smith & Co,890.50,178.10,1068.60,complete
```

## What This Demonstrates

- Production-grade pipeline architecture: scan → extract → parse → validate → export
- Defensive coding: every stage handles failures gracefully with logging
- Clean separation of concerns — swapping the PDF reader is a one-line change
- Dataclass models with validation, not raw dicts
- Structured logging for auditability

## Running It

```bash
python processor.py
```

Generates mock invoices and processes them end-to-end. No external dependencies needed.

---

*This is a demonstration sample. Production deployments include PDF text extraction (pdfplumber), OCR fallback (Tesseract), vendor-specific template matching, and database integration.*
