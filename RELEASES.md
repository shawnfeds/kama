# Releases & Update Strategy

## Versioning

kāma uses Semantic Versioning (`vMAJOR.MINOR.PATCH`, e.g., `v1.0.0`, `v1.0.1`, `v1.1.0`).
Update `versionCode` and `versionName` in `android/app/build.gradle.kts` before tagging a release.

## Creating a Release

1. Ensure signing secrets (`KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD`) are configured in GitHub Secrets.
2. Tag and push:
   ```bash
   git tag v1.0.0
   git push origin v1.0.0
   ```
3. `.github/workflows/android-release.yml` verifies signing secrets, builds the signed release APK, renames it to `kama-v1.0.0.apk`, generates `kama-v1.0.0.apk.sha256`, and publishes the GitHub Release.

## In-App Update Checking

The Android app's **About → Check for Updates** queries:
`https://api.github.com/repos/shawnfeds/kama/releases/latest`

If a newer semantic version is found:
1. Displays the version tag and release notes.
2. Lets the user tap **Download & Install** (never installs silently).
3. Downloads the `.apk` over HTTPS and opens the standard Android package installer.
4. Because the signing key is persistent across releases, users can upgrade in place without uninstalling.
