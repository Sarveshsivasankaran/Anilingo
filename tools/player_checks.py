"""Test the real video element, gestures and account-free study with an isolated network."""

from playwright.sync_api import expect


def check_windows(browser, url):
    from smoke_test import capture, swipe

    ctx = browser.new_context(viewport={"width": 390, "height": 820}, has_touch=True,
                              is_mobile=True, service_workers="block")
    page = ctx.new_page()
    page.set_default_timeout(8000)
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: requests.append(r.url))
    page.route("https://**/*", lambda r: r.abort())
    page.goto(url)
    # A learner whose last reel was retired must still open on real playback.
    page.evaluate("""localStorage.setItem('anilingo.v2.guest', JSON.stringify({
        clip: 'naruto-last-protect', words: ['naruto-last-protect:世界']
    }))""")
    page.locator("#guest").tap()
    expect(page.locator("#reading-mode")).to_be_hidden()
    expect(page.locator("#saved-count")).to_have_text("1")
    assert page.evaluate("!!active.playlist")
    expect(page.locator("iframe, video[controls]")).to_have_count(0)
    # A missing remote stream should remain a retryable error, with no silent
    # substitute recording or changed transcript. Force the last retry to fail.
    page.evaluate("player.fail('The scene is unavailable.')")
    expect(page.locator("#retry")).to_be_visible()
    expect(page.locator("#tokens")).to_have_text("お前、本気か？")
    with page.expect_request("**/playlist.m3u8") as retried:
        page.locator("#retry").tap()
    assert retried.value.url == page.evaluate("active.playlist")
    assert page.evaluate("active.id==='naruto-serious'")
    page.locator("#series").select_option("open")
    page.wait_for_function("() => player.state==='playing'")
    page.evaluate("""() => {
      window.oldVideo=player.media.video;
      window.seeks=0;
      oldVideo.addEventListener('seeked',()=>window.seeks++);
    }""")
    page.locator("#sound").tap()
    page.locator("#speed").tap()
    page.wait_for_function("() => player.state==='ended'")
    expect(page.locator("#playback-state")).to_have_text("Finished")
    expect(page.locator("#play")).to_have_accessible_name("Play again")
    end = page.evaluate("oldVideo.currentTime")
    page.wait_for_timeout(650)
    # Simulate the document visibility changes sent when the phone switches
    # apps. A finished reel has nothing to resume on return.
    page.evaluate("""() => {
        Object.defineProperty(document, 'hidden', { configurable:true, value:true });
        document.dispatchEvent(new Event('visibilitychange'));
        delete document.hidden;
        document.dispatchEvent(new Event('visibilitychange'));
    }""")
    page.locator("#tokens button").first.tap()
    page.keyboard.press("Escape")
    assert page.evaluate("""end => player.state==='ended' && !player.wanted &&
        oldVideo.paused && !oldVideo.loop && oldVideo.currentTime===end && !window.seeks &&
        Math.abs(end-active.end)<.095 && document.getElementById('progress').style.transform==='scaleX(1)'""", end)
    page.locator("#play").tap()
    page.wait_for_function("() => player.state==='playing' && window.seeks===1")
    assert page.evaluate("""() => {
      const v = document.querySelector('#media video');
      return v===oldVideo && v.muted && !v.controls && v.playsInline &&
        v.playbackRate===.75 && !v.paused && v.currentTime>=active.start-.05 &&
        v.currentTime<active.start+.45 && !document.querySelector('iframe');
    }""")
    page.wait_for_function("() => player.state==='ended'")
    page.set_viewport_size({"width": 320, "height": 568})
    expect(page.locator("#playback-state")).to_be_in_viewport()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.set_viewport_size({"width": 390, "height": 820})
    page.keyboard.press("r")
    page.wait_for_function("() => player.state==='playing' && window.seeks===2")
    swipe(page, 310, 146)
    page.wait_for_function("() => active.id==='kosys-boss' && player.state==='playing'")
    # Touching a control immediately after swiping must work on the first tap.
    page.locator("#saved-open").tap()
    expect(page.locator("#saved")).to_be_visible(timeout=1600)
    expect(page.locator("#saved-list li")).to_have_count(1)
    page.keyboard.press("Escape")
    page.wait_for_function("() => player.state==='playing'")
    assert page.evaluate("""() => {
        oldVideo.dispatchEvent(new Event('error'));
        oldVideo.dispatchEvent(new Event('ended'));
        oldVideo.dispatchEvent(new Event('playing'));
        return oldVideo.paused && !oldVideo.hasAttribute('src') && player.media.video!==oldVideo &&
          player.media.video.muted && player.media.video.playbackRate===.75 &&
          player.state==='playing' && document.querySelectorAll('video').length===1;
    }""")
    page.locator("video").tap()
    expect(page.locator("#play")).to_have_accessible_name("Play line")
    page.locator("#replay").tap()
    page.wait_for_function("() => !player.media.video.paused && player.state==='playing'")
    page.locator("#sound").tap()
    page.locator("#speed").tap()
    page.evaluate("""() => {
        const original = HTMLMediaElement.prototype.play;
        HTMLMediaElement.prototype.play = function () {
          HTMLMediaElement.prototype.play=original;
          return Promise.reject(new DOMException('Requires a gesture','NotAllowedError'));
        };
    }""")
    page.locator("#next").tap()
    expect(page.locator("#playback-state")).to_have_text("Press play")
    page.locator("#play").tap()
    page.wait_for_function("() => player.state==='playing'")
    page.evaluate("""() => {
        for(let i=0;i<9;i++) step(1);
        player.pause();
    }""")
    page.wait_for_function("() => player.media.inRange")
    assert page.evaluate("!player.wanted && player.media.video.paused")
    # This profile has never used any other service. All six titles should
    # be ordinary choices, including after resuming a saved reading.
    expect(page.locator("#shows option")).to_have_count(6)
    page.locator("#series").select_option("read:Solo Leveling")
    expect(page.locator("#reading-mode")).to_be_visible()
    expect(page.locator("video, iframe")).to_have_count(0)
    page.keyboard.press("r")
    expect(page.locator("video, iframe")).to_have_count(0)
    expect(page.locator("#tokens")).to_have_text("起きろ！")
    page.locator("#tokens button").first.tap()
    expect(page.locator("#reading")).to_contain_text("okiro")
    page.locator("#word-save").tap()
    page.keyboard.press("Escape")
    capture(page, "reading")
    page.reload()
    page.locator("#guest").tap()
    expect(page.locator("#reading-mode")).to_be_visible()
    expect(page.locator("#tokens")).to_have_text("起きろ！")
    expect(page.locator("#tokens .known")).to_have_count(1)
    # Network is isolated. Check that selection initiates the chosen MP4
    # immediately and does not silently substitute a local or dubbed track.
    for series in ["Solo Leveling", "Demon Slayer", "Death Note"]:
        with page.expect_request(lambda r: r.resource_type == "media" and ".mp4" in r.url) as req:
            if series == "Solo Leveling":
                page.locator("#find-scene").tap()
            else:
                page.locator("#series").select_option(series)
        assert req.value.url.split("#")[0] == page.evaluate("active.videoUrl")
        expect(page.locator("#series")).to_have_value(series)
        expect(page.locator("#collection")).to_have_text(series)
        expect(page.locator("#audio-label")).to_have_text("Original Japanese")
        expect(page.locator("#reading-mode")).to_be_hidden()
        expect(page.locator("dialog[open], #reader-key, iframe, video[controls]")).to_have_count(0)
    page.locator("#tokens button").first.tap()
    page.locator("#word-save").tap()
    page.keyboard.press("Escape")
    line_id = page.evaluate("active.id")
    page.reload()
    page.locator("#guest").tap()
    assert page.evaluate("active.id") == line_id
    page.locator("#saved-open").tap()
    expect(page.locator("#saved-list li")).to_have_count(3)
    page.locator("#saved-list .open-line").filter(has_text="Read line").first.tap()
    expect(page.locator("#tokens")).to_have_text("起きろ！")
    page.locator("#saved-open").tap()
    page.locator("#saved-list .open-line").filter(has_text="Play line").first.tap()
    assert page.evaluate("active.id") == line_id
    assert page.evaluate("cleanKeys(['nd-solo-1234567890cd:2','nd-bad-ref','nd-solo-1234567890cd:2'])") == [
        "nd-solo-1234567890cd:2"]
    page.locator("#profile").tap()
    page.locator("#account-switch").tap()
    assert page.evaluate("!player.media")
    assert not [r for r in requests if any(host in r for host in ("youtube", "ytimg", "nadeshiko"))]
    assert not errors, errors
    ctx.close()
    print("PASS stop at end, manual replay, gestures, late events, autoplay recovery, direct series selection, guest saves and text review")


if __name__ == "__main__":
    import shutil

    from playwright.sync_api import sync_playwright
    from smoke_test import find_browser, start_test_server
    address, server, db_dir = start_test_server()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=find_browser())
            check_windows(b, address)
            b.close()
    finally:
        if server:
            server.should_exit = True
        if db_dir:
            shutil.rmtree(db_dir, ignore_errors=True)
