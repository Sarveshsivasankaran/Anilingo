"""Run with Playwright installed and Anilingo served at localhost:5173."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
url = "http://127.0.0.1:5173/"
with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=os.getenv("CHROMIUM_PATH") or None,
        args=["--no-sandbox"],
    )
    context = browser.new_context(
        viewport={"width": 390, "height": 780}, is_mobile=True, has_touch=True
    )
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    expect(page.get_by_role("heading", name="Learn Japanese with anime.")).to_be_visible()
    page.get_by_role("button", name="Continue as guest").tap()
    expect(page.locator("#counter")).to_have_text("01 / 06")
    original = page.locator(".reel").nth(0)
    expect(original.get_by_text("Original audio", exact=True)).to_be_visible()
    v = original.locator("video")
    page.wait_for_function("document.querySelector('video').currentTime > 0.2")
    v.evaluate("(v) => { v.pause(); v.currentTime = 2.8; }")
    expect(original.locator(".cue-visible .translation")).to_have_text("Oh, boss. Good morning.")
    original.get_by_role("button", name="課長 — tap for meaning").tap()
    expect(page.locator("#meaning")).to_have_text("Section manager")
    page.get_by_role("button", name="Save word", exact=True).tap()
    page.get_by_role("button", name="Close word details").tap()
    page.get_by_role("button", name="Next").tap()
    expect(page.locator("#counter")).to_have_text("02 / 06")
    page.get_by_role("button", name="Saved").tap()
    page.get_by_role("button", name="Open reel").tap()
    expect(page.locator("#counter")).to_have_text("01 / 06")
    expect(original.locator(".cue-visible .translation")).to_have_text("Oh, boss. Good morning.")
    v.evaluate("(v) => { v.pause(); v.currentTime = 7.6; }")
    expect(original.locator(".cue-visible .translation")).to_have_text("Sorry to spring this on you, but…")
    page.get_by_role("button", name="Saved").tap()
    page.get_by_role("button", name="Remove 課長").tap()
    page.get_by_role("button", name="Close saved words").tap()
    page.get_by_role("button", name="Next").tap()
    expect(page.locator("#counter")).to_have_text("02 / 06")
    first = page.locator(".reel").nth(1)
    first.get_by_role("button", name="Enable Japanese audio").tap()
    assert not first.locator("video").evaluate("(v) => v.muted")
    first.get_by_role("button", name="おはよう — tap for meaning").tap()
    expect(page.locator("#word")).to_be_visible()
    expect(page.get_by_text("Good morning", exact=True)).to_be_visible()
    assert first.locator("video").evaluate("(v) => v.paused")
    page.get_by_role("button", name="Save word", exact=True).tap()
    expect(page.get_by_role("button", name="Remove from saved")).to_have_attribute("aria-pressed","true")
    page.get_by_role("button", name="Close word details").tap()
    expect(page.locator("#word")).not_to_be_visible()
    expect(page.locator("#saved-count")).to_have_text("1")
    first.get_by_role("button", name="Slow playback").tap()
    assert first.locator("video").evaluate("(v) => v.playbackRate") == 0.75
    first.get_by_role("button", name="Replay clip").tap()
    assert first.locator("video").evaluate("(v) => v.currentTime") < 1
    page.get_by_role("button", name="Saved").tap()
    expect(page.locator("#saved").get_by_text("Good morning", exact=True)).to_be_visible()
    page.get_by_role("button", name="Close saved words").tap()
    # A touch scroll through Chromium's real input path.
    client = context.new_cdp_session(page)
    client.send("Input.dispatchTouchEvent", {"type":"touchStart","touchPoints":[{"x":190,"y":660}]})
    for y in range(620, 180, -35):
        client.send("Input.dispatchTouchEvent", {"type":"touchMove","touchPoints":[{"x":190,"y":y}]})
    client.send("Input.dispatchTouchEvent", {"type":"touchEnd","touchPoints":[]})
    expect(page.locator("#counter")).to_have_text("03 / 06")
    assert first.locator("video").evaluate("(v) => v.paused")
    page.get_by_role("button", name="Next").tap()
    expect(page.locator("#counter")).to_have_text("04 / 06")
    expect(page.get_by_role("button", name="Next")).to_be_enabled()
    page.wait_for_function("document.querySelectorAll('video')[3].currentTime > 0.2")
    page.get_by_role("button", name="Saved").tap()
    page.get_by_role("button", name="Open reel").tap()
    expect(page.locator("#counter")).to_have_text("02 / 06")
    page.get_by_role("button", name="Switch profile").tap()
    page.get_by_role("button", name="Continue as guest").tap()
    expect(page.locator("#saved-count")).to_have_text("1")
    page.get_by_role("button", name="Saved").tap()
    page.get_by_role("button", name="Remove おはよう").tap()
    expect(page.locator("#saved-empty")).to_be_visible()
    page.get_by_role("button", name="Close saved words").tap()

    page.get_by_role("button", name="Switch profile").tap()
    page.get_by_label("Nickname").fill("Sarvesh")
    page.get_by_role("button", name="Continue", exact=True).tap()
    page.get_by_role("button", name="Next").tap()
    expect(page.locator("#counter")).to_have_text("02 / 06")
    page.get_by_role("button", name="Next").tap()
    expect(page.locator("#counter")).to_have_text("03 / 06")
    page.reload()
    expect(page.locator("#counter")).to_have_text("03 / 06")
    expect(page.get_by_role("region", name="Anilingo reels for Sarvesh")).to_be_visible()
    page.wait_for_function("!!navigator.serviceWorker.controller")
    assert page.evaluate("""async () => {
       const r = await fetch('assets/kosys-greeting.mp4', {headers:{Range:'bytes=0-63'}});
       return r.status===206 && (await r.arrayBuffer()).byteLength===64;
    }""")
    context.set_offline(True)
    page.reload()
    expect(page.locator("#counter")).to_have_text("03 / 06")
    page.wait_for_function("document.querySelectorAll('video')[2].currentTime > 0.2")
    for expected in ["04 / 06", "05 / 06", "06 / 06"]:
        page.get_by_role("button", name="Next").tap()
        expect(page.locator("#counter")).to_have_text(expected)
    expect(page.get_by_role("button", name="Next")).to_be_disabled()
    page.wait_for_function("document.querySelectorAll('video')[5].currentTime > 0.2")
    for expected in ["05 / 06", "04 / 06", "03 / 06", "02 / 06", "01 / 06"]:
        page.get_by_role("button", name="Previous").tap()
        expect(page.locator("#counter")).to_have_text(expected)
    page.wait_for_function("document.querySelector('video').currentTime > 0.2")
    page.locator(".reel").first.locator("video").evaluate("(v) => { v.pause(); v.currentTime = 2.6; }")
    expect(page.locator(".reel").first.locator(".cue-visible .translation")).to_have_text("Oh, boss. Good morning.")
    context.set_offline(False)
    assert not errors, errors
    if os.getenv("ANILINGO_SHOTS"):
        page.screenshot(path="/tmp/ani3/reel.png")
        page.get_by_role("button", name="Switch profile").tap()
        page.locator("#nickname").blur()
        page.screenshot(path="/tmp/ani3/login.png")
    # Windows ZIP workflow: no HTTP server required for the first run.
    direct = context.new_page()
    direct.goto((root / "index.html").as_uri())
    direct.get_by_role("button", name="Continue as guest").tap()
    direct.wait_for_function("document.querySelector('video').currentTime > 0.2")
    browser.close()
print("PASS: original-audio reel, timed captions, bookmarked cue, mobile login, guest, touch swipe, player, sound toggle, word save/jump/remove, resume, speed, replay, session, offline byte ranges/playback, direct file")
