# Contributing to kāma

1. Fork the repository and create a feature branch from `main`.
2. Keep the **kāma** naming conventions (`kāma` in UI/docs, `kama` in technical identifiers).
3. Run tests before opening a pull request:
   - Python: `cd scraper && pytest`
   - Website: `node --test website/tests/app.test.mjs`
   - Android: `cd android && gradle testDebugUnitTest`
4. Never commit keystores, passwords, or API tokens.
