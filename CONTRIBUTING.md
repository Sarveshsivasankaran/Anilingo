# Contributing to Anilingo

Thank you for helping improve Anilingo.

## Getting Started

1. Fork the repository and create a branch from `main`.
2. Install Python dependencies (Python 3.11+ recommended) and check that Node.js is available:
   ```powershell
   python -m pip install -r requirements.txt
   python -m pip install playwright httpx ruff bandit
   ```
3. Run the local server:
   ```powershell
   python server.py
   ```
   Open `http://127.0.0.1:5173`.

## Pull Requests and CodeRabbit

This repository uses [CodeRabbit](https://coderabbit.ai) for automated pull
request reviews (configured in [`.coderabbit.yaml`](.coderabbit.yaml)) and
GitHub Actions CI (see [`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

Before opening a pull request:

- Keep changes focused and avoid bundling generated artifacts (`dist/`, `data/`, `android/build/`).
- Never commit secrets, `.env` files, or commercial anime media files.
- Use `textContent` / DOM APIs rather than `innerHTML` in frontend code.
- If you add or rename cached static files, update `sw.js` (and bump `CACHE`), `server.py` (`PUBLIC_FILES`), `android/src/com/anilingo/app/MainActivity.java` (`PUBLIC_FILES`), and `tools/build_apk.py` (`WEB_FILES`) together.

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
4. Run `node tools/test_lessons.js` and `python tools/live_playback.py` (network check) to verify.
