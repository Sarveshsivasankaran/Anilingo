<div align="center">

<img src="assets/icon.svg" alt="Anilingo icon" width="72" height="72">

# Anilingo

**Japanese listening practice, one spoken line at a time.**

[![CI](https://github.com/Sarveshsivasankaran/Anilingo/actions/workflows/ci.yml/badge.svg)](https://github.com/Sarveshsivasankaran/Anilingo/actions/workflows/ci.yml)
[![Browser E2E](https://github.com/Sarveshsivasankaran/Anilingo/actions/workflows/browser-e2e.yml/badge.svg)](https://github.com/Sarveshsivasankaran/Anilingo/actions/workflows/browser-e2e.yml)
[![Security](https://github.com/Sarveshsivasankaran/Anilingo/actions/workflows/security.yml/badge.svg)](https://github.com/Sarveshsivasankaran/Anilingo/actions/workflows/security.yml)
[![CodeRabbit Pull Request Reviews](https://img.shields.io/coderabbit/prs/github/Sarveshsivasankaran/Anilingo?label=CodeRabbit+Reviews&color=FF570A)](https://coderabbit.ai)
[![License: MIT](https://img.shields.io/badge/License-MIT-daf878.svg)](LICENSE)
[![Release](https://img.shields.io/badge/release-v1.0.0-blue.svg)](https://github.com/Sarveshsivasankaran/Anilingo/releases/tag/v1.0.0)

<p align="center">
  <a href="credits.html#developer">
    <img src="assets/solo-p-leveller-logo.svg" alt="Solo-P-Leveller" width="240">
  </a>
</p>

Built and maintained by **Solo-P-Leveller**

</div>

---

Anilingo is an open-source Japanese listening app for the web (PWA) and Android. Each reel plays **one spoken Japanese line once**, then holds the picture and transcript with tappable words below. Start immediately with **Continue as guest** or sign in by SMS OTP to sync saved words and your current place across sessions.

No API key, YouTube embed, or commercial media bundle is required to run Anilingo.

## Launch video

[![Anilingo v1.0.0 launch preview — click for 1080p MP4 with sound](docs/media/anilingo-launch.gif)](docs/media/anilingo-launch.mp4)

**[▶ Watch / download with sound (`anilingo-launch.mp4`)](docs/media/anilingo-launch.mp4)** (`24s` · `1920×1080` · `30fps` · voiceover & D-minor soundtrack) · *Autoplaying silent GIF preview above.*

> Stop rewinding whole episodes to catch one Japanese line. Anilingo plays one line per reel, pauses when you tap any word, and works offline on the web and Android — with zero API keys.

## Screenshots

### Desktop

| Sign-in | Study view | Saved words |
| :---: | :---: | :---: |
| ![Desktop sign-in screen](docs/screenshots/login-desktop.png) | ![Desktop listening workspace](docs/screenshots/study-desktop.png) | ![Desktop saved words modal](docs/screenshots/saved-words-desktop.png) |

### Mobile

| Listening reel | Word details | Line library |
| :---: | :---: | :---: |
| ![Mobile listening reel](docs/screenshots/study-mobile.png) | ![Mobile word study sheet](docs/screenshots/word-modal-mobile.png) | ![Mobile line browser](docs/screenshots/library-mobile.png) |

> Screenshots show the bundled CC BY 4.0 *KOSYS!* excerpts running locally in Chromium.

## Features

- **Single-line listening reels** — one native `<video>` element per reel; seeks directly to the line, stops at the end boundary, and waits for manual replay or the next swipe.
- **Tap-to-study vocabulary** — tap any Japanese word to pause playback, inspect its reading, meaning, and usage note, and bookmark it to **Saved**.
- **Separate study aids** — toggle romaji and English translations independently (persisted on-device).
- **Offline-ready PWA & Android APK** — Service Worker caches the app shell plus nine bundled CC-licensed local clips (25 playable lines) with byte-range `206` support.
- **Guest & SMS OTP sync** — FastAPI + SQLite backend with E.164 phone normalization, HMAC-hashed OTP challenges, atomic SQLite rate limiting and lockout, cross-tab account isolation, and sandbox mode for local development.
- **Hardened by default** — strict static-file allowlisting (path-traversal protection), CSRF `Origin` checks, strict CSP (`script-src 'self'`) and security headers, secure cookie attributes on HTTPS, and locked-down Android WebView/loopback server.

## Listening library

| Series | Direct video reels | Text review |
| --- | ---: | ---: |
| Naruto | 9 | 11 |
| Jujutsu Kaisen | 7 | 10 |
| Dan Da Dan | 8 | 11 |
| Solo Leveling | 8 | 18 |
| Demon Slayer | 13 | 11 |
| Death Note | 9 | 11 |

- **54 direct Japanese lines** stream anonymously over HTTPS (HLS via `hls.js` or direct MP4 attachments) from credited public posts.
- **72 reading-only entries** remain available offline for text review.
- **25 offline playable lines** ship locally: **19 original Japanese lines** from *KOSYS!* (CC BY 4.0) and **6 practice dubs** (CC BY 3.0 animation with synthesized Open JTalk speech).

### Controls

- **Next / previous line:** swipe up/down on the picture, click the arrows, or press `↑` / `↓` (`PageUp` / `PageDown`).
- **Pause / resume / play again:** tap the picture, press the play button, or press `Space`.
- **Replay from start:** tap **Replay** or press `R`.
- **Slow speed:** toggle `1×` / `0.75×`.
- **Browse & Saved:** use **Browse** on mobile or the side library on desktop; **Saved** reopens the exact line for any bookmarked word.

## Quick start

### Requirements

- Python 3.11+
- Node.js 20+ (24 recommended for matching CI)
- A modern browser (Chrome, Edge, Firefox, or Safari)

### Run locally

```powershell
python -m pip install -r requirements.txt
python server.py
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173).

> Opening `index.html` directly supports guest study with the local clips. Online streaming and SMS sign-in require serving the app via `server.py`.

## Configuration

Copy `.env.example` to `.env` if you want to customize authentication or SMS delivery:

```powershell
Copy-Item -LiteralPath .env.example -Destination .env
```

| Variable | Default | Description |
| --- | --- | --- |
| `SMS_PROVIDER` | `sandbox` | `sandbox`, `twilio`, `aws_sns`, `textbelt`, or `webhook`. |
| `OTP_SANDBOX_EXPOSE` | `1` | Displays a simulated 6-digit code **only on loopback** when `SMS_PROVIDER=sandbox`. Set to `0` in any deployed environment. |
| `APP_SECRET` | generated in `data/.app_secret` | HMAC secret for hashing OTP codes and session tokens. Set a strong random secret in production. |
| `ANILINGO_COOKIE_SECURE` | auto (`https`) | Force `Secure` attribute on session cookies (`1` or `0`). |
| `ANILINGO_DB_PATH` | `data/anilingo.db` | Custom path for the SQLite database. |
| `TWILIO_*` / `AWS_*` / `TEXTBELT_API_KEY` / `SMS_WEBHOOK_*` | unset | Provider credentials; see `.env.example`. `SMS_WEBHOOK_URL` requires `https://` (or loopback `http://` for dev). |

See [SECURITY.md](SECURITY.md) for the full production deployment checklist and vulnerability reporting instructions.

## Android APK build

With an Android SDK (build-tools + platform), JDK 17+, and `python` installed:

```powershell
python tools/build_apk.py
```

This builds and verifies `dist/Anilingo.apk`. The app embeds the web UI and local CC-licensed media, serving them over a hardened loopback server on port `18473` (falling back to an ephemeral port if busy). Cleartext traffic is restricted to `127.0.0.1` and `localhost` via `network_security_config.xml`.

To test SMS OTP sync over USB with a running local `server.py`:

```powershell
adb reverse tcp:5173 tcp:5173
adb install -r dist/Anilingo.apk
```

For release builds, supply your own keystore via `ANILINGO_KEYSTORE`, `ANILINGO_KEYSTORE_PASS`, `ANILINGO_KEY_PASS`, and `ANILINGO_KEY_ALIAS`.

## Project structure

```text
.
├── index.html                    # App shell and accessible dialogs
├── styles.css                    # Responsive dark UI (mobile-first + desktop library)
├── app.js                        # State, auth/sync queue, navigation, and study sheets
├── player.js                     # Single-element LinePlayer with strict end guards
├── lessons.js                    # 54 anime lines, 25 local lines, 72 reading entries, word notes
├── credits.html / credits.js     # Media attributions, developer branding, and licenses
├── sw.js                         # Service Worker (offline shell + byte-range caching)
├── manifest.webmanifest          # PWA manifest
├── server.py                     # FastAPI OTP auth, SQLite sync, security headers, static allowlist
├── android/                      # Minimal Java WebView wrapper & loopback HTTP server
├── assets/                       # App icon, Solo-P-Leveller logo, hls.js, CC-licensed media
├── docs/
│   ├── media/                    # Launch preview (GIF), video (MP4), and poster image
│   └── screenshots/              # Desktop and mobile app screenshots
├── tools/                        # Tests, media rebuild scripts, and APK builder
├── .coderabbit/instructions/     # CodeRabbit V3 stack-specific review guidance
└── .github/
    ├── dependabot.yml            # Weekly pip & GitHub Actions dependency updates
    ├── pull_request_template.md  # PR checklist template
    └── workflows/
        ├── ci.yml                # Unit tests, auth/security tests, ruff, bandit
        ├── browser-e2e.yml       # Playwright end-to-end tests under strict CSP
        ├── security.yml          # Scheduled Bandit, pip-audit, and forbidden-file checks
        ├── coderabbit-audit.yml  # Daily 09:00 IST scheduled audit & tracking issue
        └── release.yml           # Tag-triggered verification & web bundle release asset
```

## Workflows, CI & CodeRabbit

Anilingo automates verification, security checks, releases, and code reviews:

| Workflow / Config | Trigger | What it does |
| --- | --- | --- |
| [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | Push / PR to `main` | Runs `test_lessons.js`, `test_player.js`, `test_auth.py`, `ruff`, and `bandit`. |
| [`.github/workflows/browser-e2e.yml`](.github/workflows/browser-e2e.yml) | App/server changes & PRs | Runs `tools/smoke_test.py` in Chromium under strict CSP; uploads screenshots on failure. |
| [`.github/workflows/security.yml`](.github/workflows/security.yml) | Push / PR / weekly Mon | Runs Bandit SAST, `pip-audit`, and blocks forbidden tracked files (`.env`, `.app_secret`, keys, `data/`, `dist/`). |
| [`.github/workflows/coderabbit-audit.yml`](.github/workflows/coderabbit-audit.yml) | Daily 09:00 `Asia/Kolkata` / manual | Runs all checks, V3 instruction validation, secret hygiene scan, and open-PR summary; opens or updates one `automated-audit` issue on failure. |
| [`.github/workflows/release.yml`](.github/workflows/release.yml) | Push of `v*` tag / manual | Re-runs tests, packages `anilingo-web-<tag>.zip` + `.sha256`, and attaches them to the GitHub Release. |
| [`.github/dependabot.yml`](.github/dependabot.yml) | Weekly | Opens dependency update PRs for `pip` and `github-actions`. |
| CodeRabbit Cloud V3 + [`.coderabbit/instructions/`](.coderabbit/instructions/) | Every PR | Assertive CodeRabbit V3 hosted policy (`gitleaks`, `trufflehog`, `semgrep`, `ruff`, `actionlint`) paired with stack-specific Markdown guidance. |

`main` is protected by the active **No force push** repository ruleset (`non_fast_forward`, no bypass actors) to keep release history intact. Local `/brag-slim` build outputs stay in gitignored `brag-output/`, while the published launch video lives in `docs/media/`.

## Verification & tests

Install test and lint tools:

```powershell
python -m pip install playwright httpx ruff bandit
```

Run the checks locally:

```powershell
node tools/test_lessons.js      # Catalogue integrity, windows, SW cache list, 240 legacy word keys
node tools/test_player.js       # Isolated LinePlayer state machine & boundary tests
python tools/test_auth.py       # FastAPI OTP auth, rate limit/lockout, CSRF, path traversal, CSP
python tools/smoke_test.py      # End-to-end Playwright suite (mobile, desktop, offline, cross-tab)
python -m ruff check server.py tools/
python -m bandit -r server.py tools/ -ll -ii
```

Set `CHROMIUM_PATH` if Playwright should use a specific Chrome/Edge executable, and `ANILINGO_SHOTS_DIR` to save layout screenshots.

For an optional network playback check against the external anime hosts:

```powershell
python tools/live_playback.py --all
python tools/live_playback.py --all --slow
```

## Contributing

Contributions are welcome! Follow these steps to submit a change:

### 1. Fork, clone, and create a branch

```powershell
git clone https://github.com/<your-username>/Anilingo.git
cd Anilingo
git checkout -b feat/short-description
```

### 2. Set up your local environment

```powershell
python -m pip install -r requirements.txt
python -m pip install playwright httpx ruff bandit
python -m playwright install chromium   # skip if Chrome/Edge is already installed
```

Start the dev server (`python server.py`) and visit [http://127.0.0.1:5173](http://127.0.0.1:5173).

### 3. Follow project conventions

- **Security first:** Use `textContent` / DOM APIs in JS (never `innerHTML`). Do not commit `.env`, `data/`, `dist/`, `android/build/`, keystores, or credentials.
- **No commercial media bundles:** External anime excerpts must stay hosted at credited HTTPS posts — never commit commercial video/audio files under `assets/`.
- **Keep static file lists in sync:** If you add, remove, or rename a root web file, update all four locations together:
  1. `sw.js` (`FILES` and bump `CACHE`)
  2. `server.py` (`PUBLIC_FILES`)
  3. `android/src/com/anilingo/app/MainActivity.java` (`PUBLIC_FILES`)
  4. `tools/build_apk.py` (`WEB_FILES`)
- **Adding or editing dialogue lines in `lessons.js`:**
  1. Use a unique `id`, a verified non-overlapping `[start, end]` window (`0.65s–8s`), four-part word annotations, romaji, and English translation.
  2. Update `tools/legacy_words.json` mappings when splitting or retiring a line so saved words stay valid.
  3. Bump `CACHE` in `sw.js` and verify with `node tools/test_lessons.js` and `python tools/live_playback.py`.

### 4. Verify your changes before committing

```powershell
node tools/test_lessons.js
node tools/test_player.js
python tools/test_auth.py
python tools/smoke_test.py
python -m ruff check server.py tools/
python -m bandit -r server.py tools/ -ll -ii
```

### 5. Open a pull request

1. Commit with a clear, concise message and push your branch to your fork.
2. Open a PR against `main` using the PR template checklist.
3. Wait for **CI**, **Browser E2E**, and **Security** checks to pass.
4. Review and address **CodeRabbit** feedback (or explain any intentionally skipped suggestions).

For bug reports, open a GitHub issue with steps to reproduce. For security vulnerabilities, **do not** open a public issue — follow [SECURITY.md](SECURITY.md). See [CONTRIBUTING.md](CONTRIBUTING.md) for additional notes.

## Media & credits

- External anime excerpts stream directly from public posts listed on the [credits page](credits.html); verify rights-holder permissions before redistributing links or forks. No commercial anime video files are packaged in this repository.
- Online HLS playback uses [hls.js](https://github.com/video-dev/hls.js) 1.7.5 (Apache License 2.0; [notices](assets/hls.LICENSE.txt)).
- The four *KOSYS!* excerpts are from Wikimedia Commons under **CC BY 4.0**. The practice clips pair **CC BY 3.0** animation with synthesized Open JTalk speech. See [credits.html](credits.html) for full contributor lists and source links.
- Availability of online streams depends on the third-party host, region, and device. Use **Retry** or **Offline lines** if a stream fails; study text remains visible.

## Developer & License

<a href="credits.html#developer">
  <img src="assets/solo-p-leveller-logo.svg" alt="Solo-P-Leveller" width="240">
</a>

Copyright © 2026 **Solo-P-Leveller**. Anilingo's source code is released under the [MIT License](LICENSE). Third-party software (`hls.js`) and Creative Commons media retain their respective licenses documented in [assets/hls.LICENSE.txt](assets/hls.LICENSE.txt) and [credits.html](credits.html).
