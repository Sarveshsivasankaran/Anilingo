---
id: lessons-catalogue
paths:
  - "lessons.js"
---
- Every playable line must have a unique ID, an explicit non-overlapping `[start, end]` window (`0.65s–8s`), four-part word annotations, romaji, and English translation.
- Stream commercial anime excerpts exclusively from credited HTTPS posts; never bundle commercial video or audio files in `assets/`.
- Keep legacy saved-word migration aligned with `tools/legacy_words.json` when splitting or retiring a line, and bump `CACHE` in `sw.js` when releasing catalogue updates.
