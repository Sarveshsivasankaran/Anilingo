# Contributing to Anilingo

![Solo-P-Leveller](assets/solo-p-leveller-logo.svg)

Thank you for contributing to **Anilingo**, an open-source project by **Solo-P-Leveller**.

## Getting Started

1. Fork the repository and clone your fork:
   ```powershell
   git clone https://github.com/<your-username>/Anilingo.git
   cd Anilingo
   ```
2. Create a feature or fix branch from `main`:
   ```powershell
   git checkout -b feat/your-change
   ```
3. Install Python dependencies (Python 3.11+ recommended; Node.js 20+ for JS tests):
   ```powershell
   python -m pip install -r requirements.txt
   python -m pip install playwright httpx ruff bandit
   ```
4. Run the local server:
   ```powershell
   python server.py
   ```
   Open `http://127.0.0.1:5173`.

## Pull Requests and CodeRabbit

This repository uses [CodeRabbit](https://coderabbit.ai) Configuration V3 for
automated pull request reviews (hosted V3 policy + stack-specific rules in
[`.coderabbit/instructions/`](.coderabbit/instructions/)) and GitHub Actions
workflows:

- [`ci.yml`](.github/workflows/ci.yml) — JS catalogue/player tests, FastAPI auth/security tests, `ruff`, and `bandit`
- [`browser-e2e.yml`](.github/workflows/browser-e2e.yml) — Playwright end-to-end suite under strict CSP
- [`security.yml`](.github/workflows/security.yml) — Bandit SAST, `pip-audit`, and forbidden-file checks
- [`coderabbit-audit.yml`](.github/workflows/coderabbit-audit.yml) — Daily 09:00 `Asia/Kolkata` audit & tracking issue on failure
- [`release.yml`](.github/workflows/release.yml) — Tag-triggered verification and web bundle packaging

Before opening a pull request:

- Keep changes focused and avoid bundling generated artifacts (`dist/`, `data/`, `android/build/`).
- Never commit secrets, `.env` files, or commercial anime media files.
- Use `textContent` / DOM APIs rather than `innerHTML` in frontend code.
- If you add or rename cached static files, update `sw.js` (and bump `CACHE`), `server.py` (`PUBLIC_FILES`), `android/src/com/anilingo/app/MainActivity.java` (`PUBLIC_FILES`), and `tools/build_apk.py` (`WEB_FILES`) together.
- Address CodeRabbit review comments (or explain any skipped suggestions).

## Running Checks

```powershell
node tools/test_lessons.js
node tools/test_player.js
python tools/test_auth.py
python tools/smoke_test.py
python -m ruff check server.py tools/
python -m bandit -r server.py tools/ -ll -ii
```

## Adding Dialogue Lines

1. Edit `lessons.js` with a unique `id`, a short non-overlapping `[start, end]` window (`0.65s–8s`), romaji, English translation, and four-part word annotations.
2. Keep commercial anime videos hosted externally at credited HTTPS posts (never package them in `assets/`).
3. Update `tools/legacy_words.json` compatibility mappings if retiring or splitting an existing line.
4. Bump `CACHE` in `sw.js` when releasing updated catalogue/static files.
5. Run `node tools/test_lessons.js` and `python tools/live_playback.py` (network check) to verify.

## Code of Conduct & License

By contributing, you agree that your contributions will be licensed under the
[MIT License](LICENSE) (`© 2026 Solo-P-Leveller`). Be respectful and constructive
in issues and pull requests. For security issues, follow [SECURITY.md](SECURITY.md)
instead of opening a public issue.
