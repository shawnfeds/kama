# Deployment Guide

## 1. GitHub Repository Settings

1. Push this repository to GitHub (`https://github.com/shawnfeds/kama`).
2. **Settings → Actions → General**: Enable **Read and write permissions** for `GITHUB_TOKEN` so `daily-update.yml` can commit `data/` updates.
3. **Settings → Pages → Build and deployment**: Set **Source** to **GitHub Actions** (used by `.github/workflows/pages-deploy.yml`).

## 2. Required Repository Secrets (for Signed APK Releases)

Add these under **Settings → Secrets and variables → Actions**:
- `KEYSTORE_BASE64`: Base64-encoded `.keystore` file (`base64 -w 0 kama-release.keystore`)
- `KEYSTORE_PASSWORD`: Keystore password
- `KEY_ALIAS`: Key alias (e.g. `kama`)
- `KEY_PASSWORD`: Key password

## 3. Scheduled Workflow Timing

`daily-update.yml` uses UTC cron expressions aligned to Goa / India Standard Time (UTC+5:30):
- `30 1 * * *` → 07:00 IST (initial availability detection)
- `5 2 * * *` → 07:35 IST (processing after 30-min delay)
- `40 2 * * *` → 08:10 IST (retry/late edition check)
- `30 3 * * *` → 09:00 IST (final morning window check)

Manual runs are supported via **Actions → Daily Newspaper Update → Run workflow** (`force: true` bypasses the 30-minute wait).

## 4. Live Website Data Updates (No Routine Redeployment Needed)

`daily-update.yml` commits updated `data/` files using `GITHUB_TOKEN` and `[skip ci]`, which intentionally does not trigger `pages-deploy.yml`. To ensure visitors always see the latest jobs, the GitHub Pages website fetches `latest.json`, `index.json`, historical `editions/YYYY-MM-DD.json`, and crop references directly from `https://raw.githubusercontent.com/shawnfeds/kama/main/data` (configured in `website/js/logic.js`), falling back to `./data` or a validated `localStorage` cache if offline. A GitHub Pages deployment is only needed when `website/` code itself changes.
