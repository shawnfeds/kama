# kāma — Goa's daily job listings

**kāma** (meaning *"jobs"* in Konkani) extracts daily job advertisements from the **O Heraldo ePaper (Goa)** using an automated Python + Tesseract OCR pipeline, publishes structured JSON feeds in this repository, and presents them in a modern **Android application** (`com.kama.app`) and **companion website**.

---

## Features

- **Automated Daily Availability Detection:** Checks `epaper.heraldgoa.in` during Goa morning hours, records first detection timestamp, and waits ~30 minutes before processing to avoid incomplete uploads.
- **Image Preprocessing & OCR:** OpenCV upscaling, CLAHE contrast enhancement, denoising, deskewing, adaptive thresholding, contour ad-box segmentation, and Tesseract OCR with word-level confidence scoring.
- **Structured Extraction:** Extracts job title, employer, Goa location, category, experience, qualification, salary (only when explicitly stated), walk-in details, contact phone/email, and splits multi-role advertisements into linked vacancies.
- **Deduplication & History:** Tracks repeated advertisements across editions (`firstSeenDate`, `lastSeenDate`, `publicationDates`, `occurrenceCount`) without merging distinct roles.
- **Android App (Kotlin + Jetpack Compose + Material 3):** Offline Room caching, persistent bookmarks, date history browsing, search, multi-filter, sorting, and GitHub Releases in-app update checking.
- **Companion Website (HTML/CSS/JS):** Mobile-responsive, zero-framework web app hosted on GitHub Pages consuming the exact same JSON data.
- **Privacy-First & Zero Cost:** No user accounts, no ads, no analytics, no paid APIs or cloud databases.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Scraper & OCR | Python, Tesseract OCR, OpenCV, Pillow, Requests, BeautifulSoup, Pytest |
| Android App | Kotlin, Jetpack Compose, Material 3, MVVM, Room, Coroutines & Flow |
| Companion Website | HTML5, CSS3, Vanilla ES Modules JavaScript |
| Automation & Hosting | GitHub Actions, GitHub Repository (JSON), GitHub Releases (APK), GitHub Pages |

---

## Repository Structure

```text
kama/
├── scraper/                  # Python ePaper scraper, OCR, extraction, validation, tests
├── android/                  # Kotlin + Jetpack Compose Android app (com.kama.app)
├── website/                  # Companion website for GitHub Pages
├── data/                     # Central JSON feeds, edition index, availability state, history
├── .github/workflows/        # Daily update, Android build, release, tests, Pages deploy
├── ARCHITECTURE.md
├── PIPELINE.md
├── DATA_SCHEMA.md
├── ANDROID_SETUP.md
├── DEPLOYMENT.md
├── RELEASES.md
├── USER_GUIDE.md
├── TROUBLESHOOTING.md
├── CHANGELOG.md
├── CONTRIBUTING.md
└── LICENSE
```

---

## Quick Start

### Python Pipeline
```bash
cd scraper
uv venv .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe -m pytest
```

### Website (Local Preview & Live Data)
Serve the repository root with any static HTTP server (so `../data/` resolves locally):
```bash
python -m http.server 8080
# Open http://localhost:8080/website/
```

On GitHub Pages (`https://shawnfeds.github.io/kama/`), the website fetches `latest.json`, `index.json`, historical `editions/YYYY-MM-DD.json`, and relative crop images directly from `https://raw.githubusercontent.com/shawnfeds/kama/main/data` with `cache: "no-store"` and `localStorage` fallback. Because `daily-update.yml` commits `data/` updates with `[skip ci]` and `GITHUB_TOKEN`, routine daily job updates appear on the website automatically without redeploying GitHub Pages. To verify live data, open the website and confirm the `Edition: YYYY-MM-DD` pill and `Feed generated:` timestamp match `data/latest.json` on `main`.

### Android App
Open `android/` in Android Studio Ladybug+ (JDK 17) or build via Gradle:
```bash
cd android
gradle assembleDebug
```

---

## Links

- **Website:** `https://shawnfeds.github.io/kama/` (once GitHub Pages is enabled)
- **APK Downloads:** [GitHub Releases](https://github.com/shawnfeds/kama/releases) (`kama-v1.0.0.apk`)
- **Screenshots:** See [ANDROID_SETUP.md](ANDROID_SETUP.md#capturing-screenshots) for emulator/device capture instructions (none fabricated).
