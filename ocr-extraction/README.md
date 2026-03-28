# Multi-Format Document Text Extraction System

## The Problem

Organizations deal with documents in every format imaginable: scanned PDFs, photographed receipts, faxed contracts, handwritten notes. Getting text out of these and into a usable, structured format is a pain. OCR engines return raw text — full of noise, broken formatting, and zero structure. Someone still has to clean it up.

This system handles the full pipeline: take any document image or PDF, extract the text, clean it, and deliver structured output ready for database storage or downstream processing.

## Approach

1. **Input handler** accepts multiple formats: PDF, PNG, JPG, TIFF, BMP
2. **Pre-processing** — deskew, denoise, contrast enhancement, binarization (for scanned docs)
3. **OCR engine** — Tesseract (mocked in this sample) with language detection
4. **Text cleaning pipeline** — fix common OCR errors, normalize whitespace, handle special characters
5. **Structure extraction** — detect document type and extract key-value pairs, tables, and sections
6. **Output** — clean JSON with extracted fields, confidence scores, and raw text fallback

## Tech Stack

- **Python 3.10+**
- `pytesseract` — OCR engine wrapper (mocked in sample)
- `Pillow` — image pre-processing
- `re` — pattern matching for structure extraction
- `dataclasses` — clean data models
- `pathlib` — cross-platform file handling

## Pipeline Architecture

```
[Input Document]
       │
       ▼
[Format Detection] → PDF? Image? Multi-page?
       │
       ▼
[Pre-Processing]
  • Deskew rotation
  • Noise reduction
  • Contrast enhancement
  • Binarization (Otsu's method)
       │
       ▼
[OCR Engine]
  • Tesseract with --oem 3 --psm 6
  • Language auto-detection
  • Confidence per word
       │
       ▼
[Text Cleaning]
  • Common OCR error correction (rn→m, 0→O, l→1)
  • Whitespace normalization
  • Line merging for wrapped text
  • Special character handling
       │
       ▼
[Structure Extraction]
  • Document type classification
  • Key-value pair detection
  • Table extraction
  • Section boundary detection
       │
       ▼
[Structured JSON Output]
```

## Sample Output

```json
{
  "document_type": "invoice",
  "confidence": 0.87,
  "extracted_fields": {
    "invoice_number": "INV-2024-1847",
    "date": "2024-03-15",
    "vendor": "Acme Corporation",
    "total": 2450.00,
    "currency": "GBP"
  },
  "raw_text": "INVOICE\nAcme Corporation\n...",
  "word_count": 142,
  "processing_time_ms": 340
}
```

## What This Demonstrates

- Full OCR pipeline architecture from input to structured output
- Image pre-processing techniques for better OCR accuracy
- Post-OCR text cleaning that handles real-world noise
- Document type classification and field extraction
- Professional error handling and confidence scoring

## Running It

```bash
python extractor.py
```

Runs the full pipeline on mock document data. No Tesseract installation needed for the demo.

---

*This is a demonstration sample. Production deployments use Tesseract or cloud OCR (Google Vision, AWS Textract), include model-based layout analysis, and handle multi-language documents.*
