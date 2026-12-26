# kāma Newspaper Processing Pipeline

## 1. Availability Detection & 30-Minute Delay

O Heraldo ePaper (`https://epaper.heraldgoa.in`) publishes daily morning editions under `/epaper/oheraldo/DD-MM-YYYY`.

Because GitHub Actions runners should not sleep for 30 minutes:
1. `daily-update.yml` runs on a staggered morning cron schedule (`07:00`, `07:35`, `08:10`, `09:00` IST).
2. On the first run that detects a new edition date, `AvailabilityTracker` records `firstDetectedAt` in `data/state/availability.json` and exits cleanly without processing.
3. On a subsequent scheduled run once `now - firstDetectedAt >= 30 minutes`, the pipeline downloads and processes the edition, then marks `processed: true`.

## 2. Page Retrieval & Job Section Detection

- Page numbers are **never hardcoded**.
- Every page is OCR'd with Tesseract (`--psm 3`) to detect primary job section headings (`Jobs`, `Job Vacancies`, `Vacancies`, `Career Opportunities`, `Recruitment`, `Wanted`, `Staff Required`, `Employment`, `Appointments`, `Classified Jobs`, `Hiring`, `Walk-in Interview`) as well as secondary job signals (`apply within`, `send resume`, `walk-in interview`, etc.) on other pages.

## 3. Image Preprocessing & Ad Segmentation

1. **Upscaling**: Ensures minimum width of 1800px for crisp small-font OCR.
2. **Grayscale + CLAHE**: Normalizes uneven newspaper scan lighting.
3. **Bilateral Filtering + Deskew**: Removes noise while preserving character edges and correcting slight scan tilt.
4. **Adaptive Thresholding**: Converts to high-contrast binary image.
5. **Contour Detection**: Identifies bordered classified advertisement blocks and crops each block independently.

## 4. Extraction, Validation & Deduplication

- Missing fields are left `null` or `[]`—never fabricated.
- Multi-role numbered/bulleted ads split into linked `JobVacancy` records sharing the same `adId`.
- `validate_feed()` blocks publishing if any required field, email, phone, date, or confidence score is invalid, preserving prior valid `latest.json` data.
- `AdHistoryStore` tracks `firstSeenDate`, `lastSeenDate`, `publicationDates`, and `occurrenceCount` across editions.
