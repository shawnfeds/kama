# Android Setup Guide

## Requirements

- **Android Studio** Ladybug (2024.2+) or newer
- **JDK 17**
- **Android SDK** API 35 (compileSdk 35, minSdk 24)
- **Gradle** 8.9 (configured in `android/gradle/wrapper/gradle-wrapper.properties`)

## Building Locally

1. Open `android/` in Android Studio and let Gradle sync dependencies.
2. Or from the command line:
   ```bash
   cd android
   gradle testDebugUnitTest
   gradle lintDebug
   gradle assembleDebug
   ```
   The debug APK is written to `android/app/build/outputs/apk/debug/app-debug.apk`.

## Release Signing

Release builds read signing credentials from environment variables (never committed):
- `KEYSTORE_FILE`
- `KEYSTORE_PASSWORD`
- `KEY_ALIAS`
- `KEY_PASSWORD`

Generate a persistent upload/release keystore:
```bash
keytool -genkey -v -keystore kama-release.keystore -alias kama -keyalg RSA -keysize 2048 -validity 10000
```

## Capturing Screenshots

If running on an emulator or physical device:
1. Install the debug or release APK (`adb install -r app-debug.apk`).
2. Capture screenshots of Home, Job Details, Saved Jobs, History, and About/Update dialogs using Android Studio Device Explorer or `adb exec-out screencap -p > screen.png`.
