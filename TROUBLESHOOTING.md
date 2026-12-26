# Troubleshooting

## Scraper / OCR

- **`tesseract is not recognized` / `TesseractNotFoundError`**: Install Tesseract OCR (`apt install tesseract-ocr` on Linux, or UB Mannheim installer on Windows) and ensure `tesseract` is on `PATH` or set `TESSERACT_CMD`.
- **Edition not processed yet**: `daily-update.yml` intentionally waits 30 minutes after `firstDetectedAt` in `data/state/availability.json`. Use `--force` for immediate manual runs.
- **Empty or low-confidence results**: Check `data/latest.json` `metrics.lowConfidenceCount` and `metrics.errors`. Verify `epaper.heraldgoa.in` is reachable.

## Android

- **Release workflow fails with missing signing secrets**: Configure `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, and `KEY_PASSWORD` in GitHub Repository Secrets.
- **Update check fails**: Ensure the device has internet access and at least one published GitHub Release exists.

## Website

- **Opening `website/index.html` via `file://` shows no jobs**: Browsers block `fetch()` over `file://`. Serve the repo root with `python -m http.server 8080` and open `http://localhost:8080/website/`.
