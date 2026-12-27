---
id: web-js
paths:
  - "**/*.js"
  - "!lessons.js"
  - "!assets/hls.light.min.js"
---
- Never allow hardcoded secrets, API tokens, or server credentials in browser code.
- Use `textContent` and DOM APIs rather than `innerHTML` or inline `onclick` handlers; never introduce unsafe HTML injection.
- Guard nullable DOM elements, `active` references, external API responses (check `response.ok`), and numeric fields with `Number.isFinite` before formatting, splitting, or indexing.
- Preserve cross-tab account isolation (`expectedPhone` checks, `storage` listener) and never discard unsynced offline drafts on transient errors.
- Keep one native `<video>` element per reel; stop playback at the line end boundary without auto-looping, and ignore stale events from previous selections.
- Prevent leaked timers, duplicate listeners, and oversized `ArrayBuffer` reads on malformed `Range` headers in `sw.js`.
- Keep static file lists aligned across `sw.js` (`FILES` + bump `CACHE`), `server.py` (`PUBLIC_FILES`), `android/src/com/anilingo/app/MainActivity.java` (`PUBLIC_FILES`), and `tools/build_apk.py` (`WEB_FILES`).
