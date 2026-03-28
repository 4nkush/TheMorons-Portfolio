"""
Invoice PDF Batch Processor
============================

Automated pipeline for extracting structured data from invoice PDFs.
Uses mock data for demonstration — swap in pdfplumber/pytesseract for production.

Author: CASHMO Portfolio Sample
"""

import csv
import logging
import re
import os
from dataclasses import dataclass, field, asdict
from datetime import date
from pathlib import Path
from typing import Optional

# ─── Logging Setup ───────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("invoice_processor")

# ─── Configuration ───────────────────────────────────────────────
INPUT_DIR = Path("./mock_invoices")
OUTPUT_CSV = Path("./extracted_invoices.csv")


# ─── Data Models ─────────────────────────────────────────────────
@dataclass
class LineItem:
    description: str
    quantity: int
    unit_price: float
    total: float


@dataclass
class InvoiceRecord:
    filename: str
    invoice_number: Optional[str] = None
    date: Optional[str] = None
    vendor: Optional[str] = None
    line_items: list = field(default_factory=list)
    subtotal: Optional[float] = None
    tax: Optional[float] = None
    total: Optional[float] = None
    status: str = "pending"
    errors: list = field(default_factory=list)

    def validate(self) -> None:
        """Check that critical fields were extracted. Flag what's missing."""
        required = ["invoice_number", "date", "vendor", "total"]
        missing = [f for f in required if getattr(self, f) is None]

        if not missing:
            self.status = "complete"
        elif len(missing) <= 2:
            self.status = f"partial:missing_{','.join(missing)}"
            self.errors.extend(missing)
        else:
            self.status = f"parse_error:missing_{','.join(missing)}"
            self.errors.extend(missing)


# ─── Mock PDF Text Extraction ────────────────────────────────────
# In production, replace this with pdfplumber or PyPDF2 + pytesseract

MOCK_INVOICE_TEXTS = {
    "invoice_001.pdf": """
        INVOICE
        Acme Corp
        123 Business St, London EC1A 1BB

        Invoice Number: INV-2024-0847
        Date: 15/03/2024

        Description              Qty    Unit Price    Total
        Web Development           40      25.00     1,000.00
        Server Hosting              1     250.00       250.00

        Subtotal: £1,250.00
        VAT (20%): £250.00
        Total: £1,500.00
    """,
    "invoice_002.pdf": """
        GlobalTech Ltd
        INVOICE #INV-2024-0848
        Issued: 16 March 2024

        Items:
        - API Integration Service (80 hrs @ £30/hr): £2,400.00
        - Cloud Infrastructure Setup: £800.00

        Subtotal: £3,200.00
        Tax: £640.00
        TOTAL DUE: £3,840.00
    """,
    "invoice_003.pdf": """
        [SCANNED DOCUMENT — POOR QUALITY]
        Smit... & As...ciates
        ...voi... Num...
        D..e: 17/0.../2024
        Tot...: £...50.00
    """,
    "invoice_004.pdf": """
        Smith & Co Professional Services
        Tax Invoice

        Ref: INV-2024-0850
        Invoice Date: 18/03/2024

        Consulting Services (15.5 hrs @ £50/hr)    £775.00
        Materials & Expenses                         £115.50

        Net Amount: £890.50
        VAT @ 20%: £178.10
        Amount Due: £1,068.60
    """,
    "invoice_005.pdf": """
        DataFlow Systems
        Invoice: INV-2024-0851
        Date: 2024-03-19

        Data Pipeline Development    1    £2,100.00    £2,100.00
        Documentation                1      £400.00      £400.00

        Subtotal: £2,500.00
        VAT: £500.00
        Total: £3,000.00
    """,
}


def extract_text_from_pdf(filepath: Path) -> str:
    """
    Extract raw text from a PDF file.

    In production: use pdfplumber for native text, fall back to
    pytesseract OCR for scanned documents.

    This mock version returns pre-defined text for demonstration.
    """
    filename = filepath.name
    if filename in MOCK_INVOICE_TEXTS:
        return MOCK_INVOICE_TEXTS[filename]

    log.warning(f"No mock text available for {filename}")
    return ""


# ─── Parsing Engine ──────────────────────────────────────────────

# Pattern library — covers common invoice formats
PATTERNS = {
    "invoice_number": [
        r"Invoice\s*(?:Number|No|#|Ref)?[:\s]*\s*(INV-\d{4}-\d{3,6})",
        r"Ref:\s*(INV-\d{4}-\d{3,6})",
        r"#(INV-\d{4}-\d{3,6})",
    ],
    "date": [
        r"Date[:\s]*(\d{1,2}/\d{2}/\d{4})",
        r"Date[:\s]*(\d{4}-\d{2}-\d{2})",
        r"Issued[:\s]*(\d{1,2}\s+\w+\s+\d{4})",
        r"Invoice Date[:\s]*(\d{1,2}/\d{2}/\d{4})",
    ],
    "vendor": [
        # First non-empty line that looks like a company name
        r"^([A-Z][A-Za-z&\s]+(?:Ltd|Corp|Inc|Co|Associates|Systems|Services)?)\s*$",
    ],
    "total": [
        r"(?:Total Due|TOTAL DUE|Amount Due|Grand Total)[:\s]*£?([\d,]+\.\d{2})",
        r"(?:Total|TOTAL)[:\s]*£?([\d,]+\.\d{2})",
    ],
    "subtotal": [
        r"(?:Subtotal|Net Amount|Sub-total)[:\s]*£?([\d,]+\.\d{2})",
    ],
    "tax": [
        r"(?:VAT|Tax|GST)[^:]*[:\s]*£?([\d,]+\.\d{2})",
    ],
}


def parse_field(text: str, field_name: str) -> Optional[str]:
    """Try each pattern for a field until one matches."""
    for pattern in PATTERNS.get(field_name, []):
        match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return None


def parse_amount(value: Optional[str]) -> Optional[float]:
    """Convert extracted amount string to float, handling commas."""
    if value is None:
        return None
    try:
        return float(value.replace(",", ""))
    except ValueError:
        return None


def parse_vendor(text: str) -> Optional[str]:
    """Extract vendor name — typically one of the first non-empty lines."""
    lines = [line.strip() for line in text.strip().split("\n") if line.strip()]
    for line in lines[:5]:  # check first 5 lines
        # Skip generic labels
        if line.upper() in ("INVOICE", "TAX INVOICE", "RECEIPT"):
            continue
        if re.match(r"^[A-Z][A-Za-z&\s]{3,}(?:Ltd|Corp|Inc|Co|Associates|Systems|Services)?\.?\s*$", line):
            return line.strip().rstrip(".")
    return None


def parse_invoice(filepath: Path) -> InvoiceRecord:
    """Full extraction pipeline for a single invoice."""
    record = InvoiceRecord(filename=filepath.name)

    # Step 1: Extract raw text
    raw_text = extract_text_from_pdf(filepath)
    if not raw_text.strip():
        record.status = "error:empty_document"
        log.error(f"{filepath.name}: empty or unreadable document")
        return record

    # Step 2: Extract fields
    record.invoice_number = parse_field(raw_text, "invoice_number")
    record.date = parse_field(raw_text, "date")
    record.vendor = parse_vendor(raw_text)
    record.subtotal = parse_amount(parse_field(raw_text, "subtotal"))
    record.tax = parse_amount(parse_field(raw_text, "tax"))
    record.total = parse_amount(parse_field(raw_text, "total"))

    # Step 3: Cross-validate amounts
    if record.subtotal and record.tax and record.total:
        expected = round(record.subtotal + record.tax, 2)
        if abs(expected - record.total) > 0.01:
            log.warning(
                f"{filepath.name}: amount mismatch — "
                f"subtotal ({record.subtotal}) + tax ({record.tax}) = {expected}, "
                f"but total is {record.total}"
            )
            record.errors.append("amount_mismatch")

    # Step 4: Validate completeness
    record.validate()

    return record


# ─── Batch Processing ────────────────────────────────────────────

def scan_directory(input_dir: Path) -> list[Path]:
    """Find all PDF files in the input directory."""
    if not input_dir.exists():
        log.info(f"Creating input directory: {input_dir}")
        input_dir.mkdir(parents=True, exist_ok=True)
    
    pdfs = sorted(input_dir.glob("*.pdf"))
    log.info(f"Found {len(pdfs)} PDF files in {input_dir}")
    return pdfs


def create_mock_files(input_dir: Path) -> None:
    """Create empty mock PDF files for demonstration."""
    input_dir.mkdir(parents=True, exist_ok=True)
    for filename in MOCK_INVOICE_TEXTS:
        (input_dir / filename).touch()
    log.info(f"Created {len(MOCK_INVOICE_TEXTS)} mock invoice files")


def export_to_csv(records: list[InvoiceRecord], output_path: Path) -> None:
    """Write extracted records to CSV."""
    fieldnames = [
        "filename", "invoice_number", "date", "vendor",
        "subtotal", "tax", "total", "status",
    ]

    with open(output_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            row = {k: getattr(record, k, "") for k in fieldnames}
            # Convert None to empty string for clean CSV output
            row = {k: (v if v is not None else "") for k, v in row.items()}
            writer.writerow(row)

    log.info(f"Exported {len(records)} records to {output_path}")


def process_batch(input_dir: Path = INPUT_DIR, output_csv: Path = OUTPUT_CSV) -> None:
    """Main batch processing pipeline."""
    print("=" * 60)
    print("Invoice PDF Batch Processor")
    print("=" * 60)

    # Create mock files if needed
    if not input_dir.exists() or not list(input_dir.glob("*.pdf")):
        log.info("No invoices found — generating mock data for demo")
        create_mock_files(input_dir)

    # Scan
    pdf_files = scan_directory(input_dir)
    if not pdf_files:
        log.warning("No PDF files to process. Exiting.")
        return

    # Process each file
    records = []
    stats = {"complete": 0, "partial": 0, "error": 0}

    for filepath in pdf_files:
        log.info(f"Processing: {filepath.name}")
        record = parse_invoice(filepath)
        records.append(record)

        # Track stats
        if record.status == "complete":
            stats["complete"] += 1
        elif record.status.startswith("partial"):
            stats["partial"] += 1
        else:
            stats["error"] += 1

        log.info(f"  → {record.status} | {record.vendor or '???'} | {record.total or '???'}")

    # Export
    export_to_csv(records, output_csv)

    # Summary
    print(f"\n{'─' * 40}")
    print(f"Batch complete: {len(records)} invoices processed")
    print(f"  ✓ Complete:  {stats['complete']}")
    print(f"  ⚠ Partial:   {stats['partial']}")
    print(f"  ✗ Errors:    {stats['error']}")
    print(f"  → Output:    {output_csv}")


if __name__ == "__main__":
    process_batch()
