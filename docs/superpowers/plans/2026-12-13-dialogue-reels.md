# Dialogue reels implementation plan

**Goal** — Play one real spoken Japanese line once with its picture, tap-to-study transcription and playback controls.

**Architecture** — The existing app owns the active line, filters, sheets and profile. A single media controller owns the active player and its time window. Static line data and the same controller ship on the web and Android.

**Stack** — Vanilla JavaScript, CSS, HTML video, public MP4 and HLS streams, hls.js, Python, Playwright and the existing APK builder.

**Spec** — [Approved design](../specs/2026-12-13-dialogue-reels-design.md). Execute in this session with the executing-plans workflow.

## Global constraints

Preserve guest and SMS sessions, saved words and offline study. All six shows must play as a guest without a key, account connection or embedded video player. Stream the original Japanese picture and audio from the credited posts and keep commercial media files out of the bundle. Keep practice audio separate. Stop at the end of each utterance and wait for the learner to replay or move on.

## Review focus

- Rapid scrolling while a player loads must never start a stale line.
- Overshoot or an early seek must never continue into another speaker.
- Loading failures and a missing connection must leave usable controls.
- An old saved key must never silently refer to a different Japanese word.
- Short phones and long Japanese lines must retain access to the controls.

## Task 1. Establish line and word identity

- [x] In `tools/test_lessons.js`, assert six series with at least four separate bounded excerpts each, no overlapping ranges on a video, unique IDs, complete study text and no multi-cue records. Run `node tools/test_lessons.js` and verify that the old catalogue fails.
- [x] In `lessons.js`, define `LESSONS` with stable IDs, series, media source, start, end, speaker or context, words, romaji and English. Listen to the source and the in-app playback to check the words and timing. Map old word keys to matching terms or preserve a review entry without a play action. Re-run the catalogue test.

## Task 2. Constrain playback to the selected line

- [x] In `tools/smoke_test.py`, drive a deterministic player through start, end, out-of-range time, speed, pause, late readiness, retry and switching. Check every load has the selected start and end. Confirm the old player fails.
- [x] Add `player.js` with one player that implements `select(line)`, `play()`, `pause()`, `replay()`, `setMuted(value)`, `setRate(value)` and `stop()`. Use a per-selection generation, native media clock and explicit end guards. Update `server.py`, `index.html`, `sw.js` and `tools/build_apk.py` together. Verify stopping and manual replay with both online and offline video.

## Task 3. Build the study screen and deliver

- [x] Exercise series browsing, navigation, old saves, tapping and hiding text, loading and retry, profile persistence, offline support and short layouts in `tools/smoke_test.py`.
- [x] In `index.html`, `styles.css` and `app.js`, use one active line with media above its Japanese, optional translations, word sheets and saved-word navigation. Preserve touch, keyboard and account workflows. Update credits and README to describe actual content and limits.
- [x] Run `node tools/test_lessons.js`, `python tools/test_auth.py`, `python tools/smoke_test.py` and the live playback checks. Inspect screenshots for phone and desktop, build with `python tools/build_apk.py`, and verify the signature and bundled files. Keep pre-existing uncommitted application changes in the workspace.
