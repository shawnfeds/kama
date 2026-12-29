# kāma — December 28, 2026 Diagnostic Validation Report (from `6fbc6ad`)

- **Output Directory:** `scraper/evaluation-results/2026-12-28-diag-6fbc6ad`
- **Production State:** Unchanged (`data/latest.json`, `data/index.json`, `data/editions/`, `data/state/availability.json` untouched; `git status -s data/ android/` clean)
- **Pages Processed:** 11 (`page_001.jpg` – `page_011.jpg`)

## 1. Before / After Comparison

| Metric | Previous Diagnostic (`2026-12-28-diag`) | Current Diagnostic (`2026-12-28-diag-6fbc6ad`) |
|---|---:|---:|
| Physical regions detected | 630 | 630 |
| Net split regions added | 6 | 6 |
| Total evaluated regions | 636 | 636 |
| Confirmed job ads (non-duplicate) | 34 | 34 |
| Review-required ads (non-duplicate) | 35 | 35 |
| Rejected non-jobs (non-duplicate) | 485 | 485 |
| Same-page duplicates suppressed | 82 | 82 |
| Ambiguous overlaps | 58 | 58 |
| Publishable vacancies | 28 | 28 |
| OCR errors | 0 | 0 |

**Key Title Improvements:**
- `page_008-r101`: `Pharmacy oales Staff` -> `Pharmacy sales Staff`
- `page_008-r109`: `1/2 Required AC Mechanics— ITI with` -> `AC Mechanics`
- `page_008-r135-s1`: `sales giris to work In Printing Press` -> `sales girls`
- `page_008-r138`: `Job Locations:1. Panaji- Garanzalem Road` -> `female staff`
- `page_008-r147`: `Z2UZ603/4/8 Required Female Office Assistant` -> `Office Assistant`
- `page_008-r166`: `Accounts Staff (Female) having Knowledge of Tally for a` -> `Accounts Staff (Female)`

## 2. Page-by-Page Coverage

| Page | Physical | Split | Retained Candidates | Confirmed | Review Required | Rejected | Duplicates | Ambiguous Overlaps | Publishable |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| p01 | 50 | 0 | 2 | 0 | 2 | 40 | 8 | 16 | 0 |
| p02 | 11 | 0 | 0 | 0 | 0 | 11 | 0 | 5 | 0 |
| p03 | 62 | 0 | 4 | 0 | 4 | 48 | 10 | 2 | 0 |
| p04 | 63 | 0 | 2 | 0 | 2 | 44 | 17 | 2 | 0 |
| p05 | 57 | 0 | 3 | 0 | 3 | 43 | 11 | 6 | 0 |
| p06 | 24 | 0 | 1 | 0 | 1 | 22 | 1 | 0 | 0 |
| p07 | 64 | 0 | 4 | 0 | 4 | 53 | 7 | 6 | 0 |
| p08 | 168 | 12 | 47 | 34 | 13 | 112 | 15 | 7 | 28 |
| p09 | 44 | 0 | 4 | 0 | 4 | 35 | 5 | 11 | 0 |
| p10 | 59 | 0 | 2 | 0 | 2 | 50 | 7 | 3 | 0 |
| p11 | 28 | 0 | 0 | 0 | 0 | 27 | 1 | 0 | 0 |
| **Total** | **630** | **6** *(net)* | **69** | **34** | **35** | **485** | **82** | **58** | **28** |

Pages 1–7 and 9–11 genuinely contain news, editorials, sports, and non-job display content; all `SITUATIONS VACANT` classifieds in the December 28 edition appear on Page 8.

## 3. Automated Tests
- `pytest scraper/tests -v`: **50 passed, 0 failed** (including strengthened `test_dec28_title_extraction_and_conservative_validation_cases` without `or True`).
- `node --test website\tests\app.test.mjs website\tests\saved_dom.test.mjs`: **12 passed, 0 failed**.
- `validator.py --data-dir data`: Passed.
- Android Gradle tests: Not executed locally (no JDK/Android SDK on this Windows machine).
