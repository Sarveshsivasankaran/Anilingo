"""Optional network check of actual scene playback. No media files are saved."""

import argparse
import shutil

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright
from smoke_test import find_browser, start_test_server


def run(browser, url, args):
    context = browser.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    errors = []
    requests = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(r.url))
    page.goto(url)
    page.evaluate("""() => {
        const progress = player.onProgress, show = player.onState;
        window.resetTrack = () => { window.track = { passes: [], count: 0, frames: 0 }; };
        resetTrack();
        player.onProgress = seconds => {
          progress(seconds);
          if (player.state !== 'playing' || !player.media?.inRange) return;
          const video = player.media.video;
          if (!track.current) {
            track.current = { first: seconds, last: seconds, rate: video.playbackRate };
            track.passes.push(track.current);
          }
          track.initial ||= video;
          track.current.error ||= video !== track.initial || video.controls || video.loop || !video.playsInline ||
            video.muted || seconds < track.current.last - .05 || seconds > active.end-active.start+.05 ||
            (active.playlist ? player.media.stream?.url !== active.playlist :
              video.currentSrc.split('#')[0] !== active.videoUrl);
          track.current.last = seconds;
          track.frames++;
        };
        player.onState = (state, message) => {
          show(state, message);
          if (state !== 'ended') return;
          if (track.current) track.current.boundary = player.media.video.currentTime - active.start;
          track.current = null;
          track.count++;
        };
        window.stopped = () => {
          const video = player.media?.video;
          return player.state === 'ended' && !player.wanted && video === track.initial &&
            video?.paused && !video.loop && !track.current &&
            Math.abs(video.currentTime-active.start-track.passes.at(-1)?.boundary) < .001 &&
            document.getElementById('progress').style.transform === 'scaleX(1)' &&
            document.getElementById('playback-state').textContent === 'Finished' &&
            document.getElementById('play').getAttribute('aria-label') === 'Play again';
        };
    }""")
    if args.slow:
        page.evaluate("setSpeed(.75)")
    page.locator("#guest").click()
    which = page.evaluate("LESSONS.filter(l=>l.category==='anime').map(l=>l.id)")
    if args.lines:
        assert all(line in which for line in args.lines)
        which = args.lines
    elif not args.all:
        which = page.evaluate("""() => [...new Set(LESSONS.filter(l=>l.category==='anime').map(l=>l.collection))]
          .map(name=>LESSONS.find(l=>l.collection===name).id)""")
    failed = []
    for n, lesson in enumerate(which):
        if n or page.evaluate("active.id") != lesson:
            requests.clear()
            page.evaluate("""id => {
                resetTrack();
                select(LESSONS.find(l => l.id === id));
            }""", lesson)
        try:
            for index in range(args.passes):
                if index:
                    page.locator("#replay").click()
                page.wait_for_function("""n => track.count>n ||
                    ['failed','blocked'].includes(player.state)""", arg=index, timeout=36000)
                # Hold the first scene longer than a full extra play. Catch
                # delayed restarts on every other line before requesting replay.
                pause = page.evaluate("(active.end-active.start)*1000/player.rate") if not n and not index else 0
                page.wait_for_timeout(250 + pause)
                if not page.evaluate("n => stopped() && track.count === n+1", index):
                    break
        except PlaywrightTimeout as error:
            print(lesson, str(error)[:140], flush=True)
            failed.append(lesson)
            continue
        result = page.evaluate("""() => ({
            duration:active.end-active.start, passes:track.passes, stopped:stopped(), id:active.id,
            completed:track.count, state:player.state, frames:track.frames,
            overlays:document.querySelectorAll('iframe, video[controls]').length,
            audio:track.initial?.webkitAudioDecodedByteCount > 0, nodes:document.querySelectorAll('video').length,
            original:active.original && !document.querySelector('dialog[open], #reader-key'),
            text:document.getElementById('tokens').textContent ===
              active.words.map(w=>typeof w==='string'?w:w[0]).join(''),
            seen:!!document.querySelector('#line-list [aria-current] .preview canvas'),
            source:active.playlist || active.videoUrl, playlist:!!active.playlist,
        })""")
        duration = result["duration"]
        # MP4 byte ranges can be separate requests. A new player or a
        # playlist reload on manual replay would instead be a regression.
        loads = sum(u.split('#')[0] == result['source'] for u in requests)
        if (not result["stopped"] or result["id"] != lesson or result["completed"] != args.passes or
                len(result["passes"]) != args.passes or result["overlays"] or result["nodes"] != 1 or
                not result["original"] or not result["text"] or not result["seen"] or
                not result["audio"] or (result["playlist"] and loads > 1) or
                any("youtube" in r or "ytimg" in r or "api.nadeshiko" in r for r in requests) or
                any(p["error"] or p["rate"] != (.75 if args.slow else 1) or p["first"] > .18 or
                    abs(p.get("boundary", -1) - duration) > .095 for p in result["passes"])):
            print("FAIL", lesson, result, "media requests", loads, flush=True)
            failed.append(lesson)
        else:
            print(lesson, round(duration,2), "s", result["completed"], "single plays", loads, "media requests", flush=True)
    if not failed:
        page.wait_for_function("() => !!navigator.serviceWorker?.controller")
        # Going offline should leave the finished line alone. A manual
        # restart should play from its buffer and stop at the same boundary.
        before = page.evaluate("track.count")
        context.set_offline(True)
        page.wait_for_function("() => !navigator.onLine")
        assert page.evaluate("stopped() && player.isLineBuffered()")
        page.locator("#play").click()
        page.wait_for_function("n=>track.count===n && stopped()", arg=before+1, timeout=15000)
        page.locator("#next").click()
        page.wait_for_function("() => player.state==='failed' && !player.media")
        page.locator("#offline-lines").click()
        page.wait_for_function("() => player.state==='playing' && !!active.asset")
        context.set_offline(False)
        print("PASS manual buffered replay without a connection and offline fallback for a new scene")
    context.close()
    assert not errors, errors
    assert not failed, failed
    print("PASS", len(which), "lines,", args.passes, "plays per line, stopped after each, correct media, displayed text, preview, sound and rate")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--all", action="store_true", help="Test every anime line, default is one per series.")
    parser.add_argument("--slow", action="store_true")
    parser.add_argument("--passes", type=int, default=2, help="Play once, then request each extra replay manually.")
    parser.add_argument("lines", nargs="*")
    args = parser.parse_args()
    if args.passes < 1:
        parser.error("--passes must be positive")
    url, server, db_dir = start_test_server()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=find_browser())
            try:
                run(browser, url, args)
            finally:
                browser.close()
    finally:
        if server:
            server.should_exit = True
        if db_dir:
            shutil.rmtree(db_dir, ignore_errors=True)
