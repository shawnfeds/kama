# kāma Scraper & OCR Pipeline

Python pipeline for detecting, downloading, OCR-processing, extracting, validating, and publishing daily job vacancies from O Heraldo ePaper (Goa).

## Setup

```bash
cd scraper
uv venv
# Linux/macOS: source .venv/bin/activate
# Windows: .venv\Scripts\activate
uv pip install -r requirements.txt
```

Requires **Tesseract OCR** (`tesseract` on `PATH`, or `TESSERACT_CMD` env var).

## Usage

```bash
# Check availability and enforce 30-minute delay gate
python src/main.py --data-dir ../data

# Availability check only
python src/main.py --data-dir ../data --check-only

# Force process a specific edition date
python src/main.py --data-dir ../data --date 2026-12-26 --force

# Process local page images
python src/main.py --data-dir ../data --local-images-dir ./sample_pages --date 2026-12-26
```

## Tests

```bash
pytest
```
