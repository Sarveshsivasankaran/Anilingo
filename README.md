# Anilingo

[![CI](https://github.com/Sarveshsivasankaran/Anilingo/actions/workflows/ci.yml/badge.svg)](https://github.com/Sarveshsivasankaran/Anilingo/actions/workflows/ci.yml)
[![CodeRabbit Pull Request Reviews](https://img.shields.io/coderabbit/prs/github/Sarveshsivasankaran/Anilingo?label=CodeRabbit+Reviews&color=FF570A)](https://coderabbit.ai)
[![License: MIT](https://img.shields.io/badge/License-MIT-daf878.svg)](LICENSE)
[![Release](https://img.shields.io/badge/release-v1.0.0-blue.svg)](https://github.com/Sarveshsivasankaran/Anilingo/releases/tag/v1.0.0)

Anilingo is an open-source Japanese listening app for the web (PWA) and Android. Each reel plays **one spoken Japanese line once**, then holds the picture and transcript with tappable words below. Start immediately with **Continue as guest** or sign in by SMS OTP to sync saved words and your current place across sessions.

No API key, YouTube embed, or commercial media bundle is required to run Anilingo.

## Features

- **Single-line listening reels** — one native `<video>` element per reel; seeks directly to the line, stops at the end boundary, and waits for manual replay or the next swipe.
- **Tap-to-study vocabulary** — tap any Japanese word to pause playback, inspect its reading, meaning, and usage note, and bookmark it to **Saved**.
- **Separate study aids** — toggle romaji and English translations independently (persisted on-device).
- **Offline-ready PWA & Android APK** — Service Worker caches the app shell plus nine bundled CC-licensed local clips (25 playable lines) with byte-range `206` support.
- **Guest & SMS OTP sync** — FastAPI + SQLite backend with E.164 phone normalization, HMAC-hashed OTP challenges, atomic SQLite rate limiting and lockout, cross-tab account isolation, and sandbox mode for local development.
- **Hardened by default** — strict static-file allowlisting (path-traversal protection), CSRF `Origin` checks, CSP and security headers, secure cookie attributes on HTTPS, and locked-down Android WebView/loopback server.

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
- Node.js 20+ (for catalogue and player tests)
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
├── index.html               # App shell and accessible dialogs
├── styles.css               # Responsive dark UI (mobile-first + desktop library)
├── app.js                   # State, auth/sync queue, navigation, and study sheets
├── player.js                # Single-element LinePlayer with strict end guards
├── lessons.js               # 54 anime lines, 25 local lines, 72 reading entries, word notes
├── credits.html / credits.js# Media attributions and license notices
├── sw.js                    # Service Worker (offline shell + byte-range caching)
├── manifest.webmanifest     # PWA manifest
├── server.py                # FastAPI OTP auth, SQLite sync, security headers, static allowlist
├── android/                 # Minimal Java WebView wrapper & loopback HTTP server
├── assets/                  # Icons, hls.js, and CC-licensed local clips/posters
├── tools/                   # Tests, media rebuild scripts, and APK builder
├── .coderabbit.yaml         # CodeRabbit automated PR review configuration
└── .github/workflows/ci.yml # Automated checks on push and pull request
```

## Verification & tests

Install test and lint tools:

```powershell
python -m pip install playwright httpx ruff bandit
```

Run the checks:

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

## CodeRabbit & CI

Anilingo integrates [CodeRabbit](https://coderabbit.ai) for automated pull request reviews:

- Repository configuration lives in [`.coderabbit.yaml`](.coderabbit.yaml) (assertive profile, secret/static analyzers `gitleaks`, `trufflehog`, `semgrep`, `ruff`, and `actionlint`, plus tailored path instructions for `server.py`, `android/**`, `lessons.js`, and frontend JS/HTML).
- GitHub Actions CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs catalogue, player, auth/security tests, `ruff`, and `bandit` on every push and pull request to `main`.

## Contributing

Contributions are welcome! Please read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.

### Adding lines

Edit `lessons.js` with a unique `id`, a verified non-overlapping `[start, end]` window (`0.65s–8s`), Japanese tokens with readings and usage notes, romaji, and English. Keep commercial anime video hosted externally on credited HTTPS posts (never commit commercial video files to this repo). Keep `tools/legacy_words.json` aligned when splitting or retiring a line, bump `CACHE` in `sw.js`, and rebuild the APK.

## Media & credits

- External anime excerpts stream directly from public posts listed on the [credits page](credits.html); verify rights-holder permissions before redistributing links or forks. No commercial anime video files are packaged in this repository.
- Online HLS playback uses [hls.js](https://github.com/video-dev/hls.js) 1.7.5 (Apache License 2.0; [notices](assets/hls.LICENSE.txt)).
- The four *KOSYS!* excerpts are from Wikimedia Commons under **CC BY 4.0**. The practice clips pair **CC BY 3.0** animation with synthesized Open JTalk speech. See [credits.html](credits.html) for full contributor lists and source links.
- Availability of online streams depends on the third-party host, region, and device. Use **Retry** or **Offline lines** if a stream fails; study text remains visible.

## License

Anilingo's source code is released under the [MIT License](LICENSE). Third-party software (`hls.js`) and Creative Commons media retain their respective licenses documented in [assets/hls.LICENSE.txt](assets/hls.LICENSE.txt) and [credits.html](credits.html).
