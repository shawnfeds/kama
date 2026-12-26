# kāma System Architecture

## 1. High-Level Overview

```text
[epaper.heraldgoa.in]
        │  (HTTPS, public ePaper pages)
        ▼
[GitHub Actions: daily-update.yml] ──► [scraper/ Python + OpenCV + Tesseract]
                                                │
                                                ▼
                                     [data/ JSON Repository]
                                      ├── latest.json
                                      ├── index.json
                                      └── editions/YYYY-MM-DD.json
                                        │                │
                         (GitHub Raw)   ▼                ▼  (GitHub Pages)
                            [Android App (com.kama.app)]  [Companion Website]
                            ├── Room Cache & Bookmarks    └── localStorage Saved
                            └── GitHub Releases Updater
```

## 2. Python Processing Pipeline (`scraper/`)

- **`availability/checker.py`**: Tracks `firstDetectedAt` in `data/state/availability.json` and enforces the 30-minute processing delay without keeping a GitHub Actions runner idle.
- **`newspaper/client.py`**: Fetches O Heraldo ePaper landing page, resolves `DD-MM-YYYY` edition links, enumerates pages, and downloads full-resolution page images with exponential backoff retries.
- **`ocr/preprocessor.py` & `ocr/engine.py`**: Upscales, enhances contrast (CLAHE), denoises, deskews, thresholds, detects bordered ad boxes via OpenCV contours, and runs Tesseract OCR with word confidence scoring.
- **`extraction/parser.py`**: Extracts structured job fields without inventing missing data, and splits multi-role advertisements into separate `JobVacancy` records linked to one `adId`.
- **`validation/validator.py`**: Validates emails, phones, dates, salaries, titles, and the full JSON schema before publishing.
- **`deduplication/history.py`**: Tracks repeated ads across editions via contact + text similarity + perceptual dHash while preserving distinct roles from the same employer.
- **`publishing/publisher.py`**: Atomically writes `data/editions/YYYY-MM-DD.json`, `data/latest.json`, and `data/index.json` only when valid and semantically changed.

## 3. Android Application (`android/`)

- **MVVM + Clean Data Layer**: `KamaViewModel` exposes `StateFlow<KamaUiState>` combining Room `Flow`s with search, multi-filter, date presets, and sorting.
- **Offline-First Room Database**: `cached_jobs`, `cached_editions`, and `bookmarks` tables. Bookmarks are stored independently so feed refreshes never remove saved jobs.
- **Update Mechanism**: `UpdateManager` queries `https://api.github.com/repos/shawnfeds/kama/releases/latest`, compares semantic versions, downloads the `.apk` over HTTPS to app cache, and launches the standard Android package installer via `FileProvider`.

## 4. Companion Website (`website/`)

- Static HTML/CSS/ES-Module JS consuming `./data/` (on GitHub Pages) or `../data/` (local development).
- Escapes all untrusted OCR/JSON strings via `escapeHtml()` before DOM insertion.
