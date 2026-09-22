# Release Checklist

1. Confirm that `manifest.json` contains the release version, for example `1.0.0`.
2. Run syntax checks:

   ```bash
   /Users/renoir/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node --check main.js
   python3 -m py_compile converter_bridge.py
   ```

3. Generate the release files:

   ```bash
   ./scripts/prepare-release.sh
   ```

4. Create a GitHub tag/release; the tag must match the version in `manifest.json` exactly.
5. Upload these files from `dist/markitdown-importer-<version>/`:

   - `main.js`
   - `manifest.json`
   - `styles.css`
   - `locales/` (all JSON language files)

6. Submit the GitHub repository URL to `community.obsidian.md`.
