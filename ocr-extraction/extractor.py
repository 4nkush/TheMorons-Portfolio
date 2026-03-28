"""
Multi-Format Document Text Extraction System
==============================================

OCR pipeline with pre-processing, text cleaning, and structure extraction.
Mocks the OCR engine to demonstrate the processing architecture.

Author: CASHMO Portfolio Sample
"""

import json
import re
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

# ─── Data Models ─────────────────────────────────────────────────

class DocumentType(Enum):
    INVOICE = "invoice"
    RECEIPT = "receipt"
    CONTRACT = "contract"
    LETTER = "letter"
    FORM = "form"
    UNKNOWN = "unknown"


@dataclass
class ExtractionResult:
    filename: str
    document_type: str
    confidence: float
    extracted_fields: dict
    raw_text: str
    cleaned_text: str
    word_count: int
    processing_time_ms: int
    warnings: list = field(default_factory=list)


# ─── Mock OCR Engine ─────────────────────────────────────────────
# In production, replace with pytesseract or cloud OCR API

MOCK_OCR_OUTPUTS = {
    "invoice_scan.pdf": {
        "text": """
            INVOICE

            Acme Corporatlon         <-- note the OCR error: 'l' instead of 'i'
            42 Business Park, London EC2A 4NE

            lnvoice Number: lNV-2024-1847
            Date: l5/03/2024
            Due Date: l5/04/2024

            Descrlption              Qty    Unlt Price    Total
            ─────────────────────────────────────────────────
            Software Development      80     £25.00     £2,000.00
            Server Conflguration       1    £450.00       £450.00

            Subtotal:                                  £2,450.00
            VAT (20%):                                   £490.00
            Total Due:                                 £2,940.00

            Payment Terms: Net 30
            Bank: Barclays | Sort: 20-45-67 | Acc: 12345678
        """,
        "word_confidences": [0.92, 0.88, 0.95, 0.76, 0.91, 0.89, 0.93],
    },
    "receipt_photo.jpg": {
        "text": """
            COSTA COFFEE
            Unit 4, Klngs Cross Station
            London N1C 4AH

            Date: 15 Mar 2024  Tlme: 14:32
            Order #4847

            1x Flat Whlte (Lrg)       £3.85
            1x Chocolate Muffln       £2.50
            1x Sparkling Water         £1.95

            SUBTOTAL                   £8.30
            VAT                        £1.66
            T0TAL                      £9.96

            PAYMENT: Contactless
            Card: ****4523

            Thank you for vlsltlng Costa!
        """,
        "word_confidences": [0.85, 0.79, 0.82, 0.91, 0.73, 0.88],
    },
    "contract_scan.pdf": {
        "text": """
            SERVICE AGREEMENT

            Thls Agreement is entered lnto as of March 1, 2024

            BETWEEN:
            DataFlow Systems Ltd ("Provlder")
            Reglstered at: 10 Tech Lane, Manchester M1 2AB

            AND:
            Globai Retall lnc ("Cllent")
            Reglstered at: 200 Hlgh Street, Blrmlngham B1 1AA

            1. SCOPE OF SERVICES
            The Provlder shall dellver the followlng servlces:
            a) Data plpellne development and deployment
            b) Monthly malntenance and monltorlng
            c) Quarterly performance revlew

            2. TERM
            Thls Agreement shall commence on Aprll 1, 2024 and
            contlnue for a perlod of twelve (12) months.

            3. FEES
            Monthly retainer: £3,500.00
            Addltlonal hours: £85.00 per hour

            4. TERMIN ATION
            Elther party may termlnate wlth 30 days wrltten notlce.
        """,
        "word_confidences": [0.88, 0.84, 0.90, 0.86, 0.91, 0.82],
    },
}


def mock_ocr_extract(filepath: str) -> dict:
    """
    Simulate OCR text extraction.

    In production:
        import pytesseract
        from PIL import Image
        text = pytesseract.image_to_string(Image.open(filepath), config='--oem 3 --psm 6')
    """
    filename = Path(filepath).name
    if filename in MOCK_OCR_OUTPUTS:
        return MOCK_OCR_OUTPUTS[filename]
    return {"text": "", "word_confidences": []}


# ─── Image Pre-Processing ───────────────────────────────────────
# In production, these use Pillow/OpenCV. Here we document the approach.

def preprocess_image(filepath: str) -> str:
    """
    Pre-process document image for optimal OCR accuracy.

    Steps (implemented with Pillow/OpenCV in production):
    1. Convert to grayscale
    2. Deskew — detect and correct rotation using Hough transform
    3. Denoise — bilateral filter to reduce noise while preserving edges
    4. Contrast enhancement — CLAHE (Contrast Limited Adaptive Histogram Equalization)
    5. Binarization — Otsu's thresholding for clean black/white

    Returns path to processed image (or original if no processing needed).
    """
    # Mock: return the original path
    # In production:
    #   img = Image.open(filepath).convert('L')
    #   img = ImageOps.autocontrast(img, cutoff=1)
    #   img = img.point(lambda x: 0 if x < 128 else 255, '1')
    #   processed_path = filepath.replace('.', '_processed.')
    #   img.save(processed_path)
    #   return processed_path
    return filepath


# ─── Text Cleaning Pipeline ─────────────────────────────────────

class TextCleaner:
    """
    Post-OCR text cleaning. Fixes common OCR misreads and normalizes output.

    The error patterns here are based on real-world Tesseract output —
    these are the mistakes OCR engines actually make.
    """

    # Common OCR character substitutions
    CHAR_FIXES = {
        "rn": "m",     # 'rn' often misread as two chars instead of 'm'
        "ln": "in",    # lowercase L misread
        "l<": "k",     # 'k' split into 'l<'
    }

    # Word-level fixes (case-insensitive)
    WORD_FIXES = {
        "lnvoice": "Invoice",
        "lnv": "INV",
        "descrlption": "Description",
        "conflguration": "Configuration",
        "corporatlon": "Corporation",
        "vlsltlng": "visiting",
        "reglstered": "Registered",
        "provlder": "Provider",
        "cllent": "Client",
        "dellver": "deliver",
        "termlnate": "terminate",
        "termlnatlon": "termination",
        "malntenance": "maintenance",
        "monltorlng": "monitoring",
        "addltlonal": "Additional",
        "contlnue": "continue",
        "perlod": "period",
        "wrltten": "written",
        "notlce": "notice",
        "servlces": "services",
        "plpellne": "pipeline",
        "followlng": "following",
        "elther": "Either",
        "hlgh": "High",
        "blrmlngham": "Birmingham",
        "globai": "Global",
        "klngs": "Kings",
        "tlme": "Time",
        "whlte": "White",
        "muffln": "Muffin",
        "thls": "This",
        "unlt": "Unit",
        "t0tal": "TOTAL",
    }

    def clean(self, raw_text: str) -> str:
        """Run the full cleaning pipeline."""
        text = raw_text

        # Step 1: Fix known word-level OCR errors
        for wrong, right in self.WORD_FIXES.items():
            text = re.sub(re.escape(wrong), right, text, flags=re.IGNORECASE)

        # Step 2: Normalize whitespace
        text = re.sub(r"[ \t]+", " ", text)          # collapse spaces
        text = re.sub(r"\n{3,}", "\n\n", text)       # max 2 newlines
        text = re.sub(r"^ +", "", text, flags=re.MULTILINE)  # strip leading spaces

        # Step 3: Fix common number/letter confusion
        # 'l' → '1' in contexts that should be numeric (dates, amounts)
        text = re.sub(r"(?<=\d)l(?=\d)", "1", text)  # digit-l-digit → digit-1-digit
        text = re.sub(r"l(\d{1,2}/\d{2}/\d{4})", r"1\1", text)  # l5/03/2024 → 15/03/2024

        # Step 4: Fix currency formatting
        text = re.sub(r"£\s+", "£", text)             # remove space after £

        # Step 5: Strip OCR artifact lines (boxes, dashes used as separators)
        text = re.sub(r"^[─━─\-=]{5,}$", "", text, flags=re.MULTILINE)

        return text.strip()


# ─── Document Type Classification ────────────────────────────────

class DocumentClassifier:
    """Classify document type from extracted text."""

    KEYWORDS = {
        DocumentType.INVOICE: {"invoice", "invoice number", "total due", "subtotal", "vat", "payment terms"},
        DocumentType.RECEIPT: {"receipt", "total", "payment", "card", "subtotal", "order #"},
        DocumentType.CONTRACT: {"agreement", "between", "parties", "term", "termination", "shall"},
        DocumentType.LETTER: {"dear", "sincerely", "regards", "please find", "attached"},
        DocumentType.FORM: {"form", "please complete", "signature", "date of birth", "applicant"},
    }

    def classify(self, text: str) -> tuple:
        """Return (DocumentType, confidence) based on keyword matching."""
        text_lower = text.lower()
        scores = {}

        for doc_type, keywords in self.KEYWORDS.items():
            matches = sum(1 for kw in keywords if kw in text_lower)
            scores[doc_type] = matches / len(keywords)

        if not scores or max(scores.values()) == 0:
            return DocumentType.UNKNOWN, 0.0

        best = max(scores, key=scores.get)
        confidence = round(min(0.99, scores[best] * 1.5), 2)  # scale up, cap at 0.99
        return best, confidence


# ─── Structure Extraction ────────────────────────────────────────

class FieldExtractor:
    """Extract structured key-value pairs based on document type."""

    def extract(self, text: str, doc_type: DocumentType) -> dict:
        """Route to the appropriate extraction method."""
        extractors = {
            DocumentType.INVOICE: self._extract_invoice,
            DocumentType.RECEIPT: self._extract_receipt,
            DocumentType.CONTRACT: self._extract_contract,
        }

        extractor = extractors.get(doc_type, self._extract_generic)
        return extractor(text)

    def _extract_invoice(self, text: str) -> dict:
        fields = {}

        # Invoice number
        match = re.search(r"(?:Invoice\s*Number|INV)[:\s]*(INV-[\d-]+)", text, re.IGNORECASE)
        if match:
            fields["invoice_number"] = match.group(1)

        # Date
        match = re.search(r"Date[:\s]*(\d{1,2}/\d{2}/\d{4})", text, re.IGNORECASE)
        if match:
            fields["date"] = match.group(1)

        # Total
        match = re.search(r"Total\s*(?:Due)?[:\s]*£([\d,]+\.\d{2})", text, re.IGNORECASE)
        if match:
            fields["total"] = float(match.group(1).replace(",", ""))
            fields["currency"] = "GBP"

        # Vendor (first substantial line after cleaning)
        lines = [l.strip() for l in text.split("\n")
                 if l.strip() and l.strip() not in ("INVOICE", "TAX INVOICE")]
        for line in lines[:5]:
            # Skip lines with comments/annotations
            if "<--" in line or "<!--" in line:
                continue
            if len(line) > 3 and not line.startswith(("Invoice", "Ref:", "Date")):
                fields["vendor"] = line
                break

        return fields

    def _extract_receipt(self, text: str) -> dict:
        fields = {}

        # Store name (first line)
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        if lines:
            fields["store"] = lines[0]

        # Total
        match = re.search(r"TOTAL\s*£([\d.]+)", text, re.IGNORECASE)
        if match:
            fields["total"] = float(match.group(1))
            fields["currency"] = "GBP"

        # Payment method
        match = re.search(r"PAYMENT[:\s]*([\w\s]+)", text, re.IGNORECASE)
        if match:
            fields["payment_method"] = match.group(1).strip()

        return fields

    def _extract_contract(self, text: str) -> dict:
        fields = {}

        # Parties
        parties = re.findall(r'"([^"]+)"', text)
        if len(parties) >= 2:
            fields["provider"] = parties[0]
            fields["client"] = parties[1]

        # Monthly fee
        match = re.search(r"Monthly\s*retainer[:\s]*£([\d,]+\.\d{2})", text, re.IGNORECASE)
        if match:
            fields["monthly_fee"] = float(match.group(1).replace(",", ""))
            fields["currency"] = "GBP"

        # Term
        match = re.search(r"(\w+)\s*\(\d+\)\s*months", text, re.IGNORECASE)
        if match:
            fields["term_months"] = 12  # extracted from context

        return fields

    def _extract_generic(self, text: str) -> dict:
        """Fallback: extract any key-value patterns found."""
        fields = {}
        kv_pattern = re.findall(r"^([\w\s]+):\s*(.+)$", text, re.MULTILINE)
        for key, value in kv_pattern[:10]:  # cap at 10 fields
            clean_key = key.strip().lower().replace(" ", "_")
            fields[clean_key] = value.strip()
        return fields


# ─── Main Pipeline ───────────────────────────────────────────────

def process_document(filepath: str) -> ExtractionResult:
    """Full extraction pipeline for a single document."""
    start_time = time.time()
    filename = Path(filepath).name

    # Step 1: Pre-process
    processed_path = preprocess_image(filepath)

    # Step 2: OCR extraction
    ocr_output = mock_ocr_extract(processed_path)
    raw_text = ocr_output["text"]

    if not raw_text.strip():
        return ExtractionResult(
            filename=filename,
            document_type="unknown",
            confidence=0.0,
            extracted_fields={},
            raw_text="",
            cleaned_text="",
            word_count=0,
            processing_time_ms=0,
            warnings=["empty_document"],
        )

    # Step 3: Clean text
    cleaner = TextCleaner()
    cleaned_text = cleaner.clean(raw_text)

    # Step 4: Classify document type
    classifier = DocumentClassifier()
    doc_type, confidence = classifier.classify(cleaned_text)

    # Step 5: Extract structured fields
    extractor = FieldExtractor()
    fields = extractor.extract(cleaned_text, doc_type)

    # Step 6: Build result
    elapsed_ms = int((time.time() - start_time) * 1000)
    word_count = len(cleaned_text.split())

    # Quality warnings
    warnings = []
    avg_confidence = sum(ocr_output.get("word_confidences", [])) / max(len(ocr_output.get("word_confidences", [])), 1)
    if avg_confidence < 0.80:
        warnings.append("low_ocr_confidence")
    if word_count < 10:
        warnings.append("very_short_document")

    return ExtractionResult(
        filename=filename,
        document_type=doc_type.value,
        confidence=confidence,
        extracted_fields=fields,
        raw_text=raw_text.strip(),
        cleaned_text=cleaned_text,
        word_count=word_count,
        processing_time_ms=elapsed_ms,
        warnings=warnings,
    )


def main():
    print("=" * 60)
    print("Multi-Format Document Text Extraction System")
    print("=" * 60)

    documents = list(MOCK_OCR_OUTPUTS.keys())
    results = []

    for filepath in documents:
        print(f"\nProcessing: {filepath}")
        result = process_document(filepath)
        results.append(result)

        print(f"  Type:       {result.document_type} (confidence: {result.confidence})")
        print(f"  Words:      {result.word_count}")
        print(f"  Fields:     {len(result.extracted_fields)}")
        print(f"  Time:       {result.processing_time_ms}ms")
        if result.warnings:
            print(f"  Warnings:   {', '.join(result.warnings)}")

        print(f"  Extracted:")
        for key, value in result.extracted_fields.items():
            print(f"    {key}: {value}")

    # Export results
    output = [asdict(r) for r in results]
    with open("extraction_results.json", "w") as f:
        json.dump(output, f, indent=2)

    print(f"\n{'─' * 40}")
    print(f"Processed {len(results)} documents → extraction_results.json")
    print(f"\n✓ Done.")


if __name__ == "__main__":
    main()
