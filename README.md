# Anilingo

A mobile-first Japanese-learning prototype: open the demo with a nickname or
as a guest, swipe between six anime reels, turn on audio, replay a line or listen at 0.75×, and tap Japanese
words for their reading, meaning, and usage. Each reel includes a Japanese
practice line, romaji, and natural English translation. Save words to revisit later. Nicknames separate local study lists and resume positions; they are not authenticated accounts. Nothing is synced.

## Run it

Clone the repository, then open `Anilingo/index.html` in Chrome or Edge
for a quick preview. To run locally with offline caching on Windows
(requires Git and Python):

```powershell
git clone https://github.com/Sarveshsivasankaran/Anilingo.git Anilingo
cd Anilingo
py -m http.server 5173 --bind 127.0.0.1
```

Open http://localhost:5173. This enables the service worker and is the best
way to test offline mode. On a phone, serve the directory over HTTPS, then use
Chrome’s Install app or Safari’s Add to Home Screen. The project is a
progressive web app, not an APK/IPA or a deployed app.

## Media and sourcing

The first reel uses original Japanese dialogue from *KOSYS!* Episode 2, revised v1.1-8-gdee1231, © 2016 OPAP-JP contributors, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). [Full credits](https://opap.jp/contributors/kosys_ep02). Anilingo added timed captions and tap-to-define vocabulary. The other five are clearly labeled practice dubs.

The first three practice clips are re-encoded excerpts of the silent Wikimedia Commons
edit of *Onē-san ni Natta Mimi-chan (How Mimi Grew Up)* (2019), Hiwa Kouta
(比和コウタ), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
[File and license record](https://commons.wikimedia.org/wiki/File:Hiwa_Kouta_-_O_N%C4%93san_ni_Matta_Mimi-chan_(2019)_(without_audio_variant).webm).
The other two practice clips use the silent edition of *Tanuki Musume Ponko (The Tanuki Kid)* (2022), zokune (ゾクネ), also CC BY 3.0. [File and license record](https://commons.wikimedia.org/wiki/File:Zokune_-_Tanuki_Musume_Ponko_(2022)_(without_audio_variant).webm).

The Commons versions of the two practice films removed or excluded original audio; this demo adds original,
synthetic Japanese practice lines, not transcriptions of the original films.
HTS Voice “Mei,” MMDAgent Project Team, © Nagoya Institute of Technology
(2009–2013), CC BY 3.0. See in-app Film & license credits.

The bundled fetch script downloads two allowlisted Commons files,
verifies their hashes and cuts the approved windows. It does not search or mirror
episode streaming sites. No downloads occur when using the app.

For new reels, prefer creator-supplied files with explicit rights to cut,
subtitle, and redistribute the **video and audio**, or verify the applicable
license for each asset (not just a catalog listing). Keep a record of the
source, timestamps, author, rights, edits and caption review. For
original dialogue, use creator-supplied captions or transcribe the licensed
audio and review it with a fluent speaker; author English translations and
word glosses against those reviewed cues.

- [Netflix Open Content](https://opencontent.netflix.com/) offers CC BY 4.0
  materials for the anime short *Sol Levante*. It is a candidate for visual
  material, not a source of verified Japanese lesson dialogue.
- [YouTube embeds](https://support.google.com/youtube/answer/171780) use the
  official player, not downloaded clips. Check [the Developer Policies](https://developers.google.com/youtube/terms/developer-policies/)
  before adding embeds; keep standard controls and do not gate playback behind
  sign-in. Embedding does not give permission to download or re-edit a video.
- Consider partnerships with indie anime creators for genuine dialogue clips
  with both reuse rights and Japanese scripts. This prototype does not
  scrape or rehost commercial episodes.

## Regenerate the demo media (optional)

The demo MP4s, posters and icons are included. To regenerate the five practice reels
from the source, install FFmpeg and use a Python environment with
`pyopenjtalk-plus==0.4.1.post10`, then run
`python tools/build_media.py`. Run `python tools/build_kosys.py` to regenerate the sixth clip with FFmpeg; it does not require speech synthesis. For interactive lesson edits see `lessons.js`.

## Tests

With Playwright for Python installed and Chromium available, serve the app
on port 5173 and run `python tools/smoke_test.py`. Optionally set
`CHROMIUM_PATH` to an existing Chrome or Chromium binary.
