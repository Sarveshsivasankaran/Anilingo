"""End-to-end Playwright verification for Anilingo (SMS OTP, Reels UI, inline scenes and local clips, offline SW)."""

from __future__ import annotations

import os
import shutil
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def find_browser() -> str | None:
    if os.getenv("CHROMIUM_PATH"):
        return os.getenv("CHROMIUM_PATH")
    for candidate in (
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ):
        if Path(candidate).exists():
            return candidate
    return None


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_test_server() -> tuple[str, uvicorn.Server | None, Path | None]:
    external = os.getenv("ANILINGO_URL")
    if external:
        return external.rstrip("/") + "/", None, None

    db_dir = Path(tempfile.mkdtemp(prefix="anilingo_test_"))
    os.environ["ANILINGO_DB_PATH"] = str(db_dir / "test.db")
    os.environ["SMS_PROVIDER"] = "sandbox"
    os.environ["OTP_SANDBOX_EXPOSE"] = "1"

    import server

    port = free_port()
    config = uvicorn.Config(server.app, host="127.0.0.1", port=port, log_level="warning")
    srv = uvicorn.Server(config)
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    for _ in range(50):
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                break
        except OSError:
            time.sleep(0.1)
    return f"http://127.0.0.1:{port}/", srv, db_dir


def capture(page, name):
    if os.getenv("ANILINGO_SHOTS_DIR"):
        directory = Path(os.environ["ANILINGO_SHOTS_DIR"])
        directory.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=directory / (name + ".png"), full_page=True)


def swipe(page, y1, y2):
    client = page.context.new_cdp_session(page)
    client.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": 140, "y": y1}]})
    for step in range(1, 10):
        client.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [
            {"x": 140, "y": round(y1 + (y2-y1)*step/9)}]})
    client.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    client.detach()


def mobile(browser, url):
    ctx = browser.new_context(viewport={"width": 390, "height": 780}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.route("https://**/*", lambda route: route.abort())
    page.set_default_timeout(7000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    expect(page.locator("#guest")).to_be_in_viewport()
    capture(page, "login")
    page.locator("#phone").fill("9876543210")
    page.locator("#display-name").fill("Sarvesh")
    page.locator("#otp-send").tap()
    expect(page.locator("#otp-masked-phone")).to_have_text("+91 ******3210")
    expect(page.locator("#sandbox-sms")).to_be_visible()
    capture(page, "login-otp")
    page.locator("#sandbox-fill").tap()
    page.locator("#otp-verify").tap()
    expect(page.get_by_role("region", name="Anilingo reels for Sarvesh")).to_be_visible()
    expect(page.locator("#series")).to_be_visible()
    expect(page.locator("#series")).to_have_value("anime")
    expect(page.locator("#tokens")).to_have_text("お前、本気か？")
    expect(page.locator("#tokens")).to_be_in_viewport()
    for target in ["romaji", "translation"]:
        expect(page.locator("#" + target)).to_be_visible()
        page.locator(f"[aria-controls='{target}']").tap()
        expect(page.locator("#" + target)).to_be_hidden()
    swipe(page, 310, 149)
    expect(page.locator("#collection")).to_have_text("Jujutsu Kaisen")
    swipe(page, 160, 310)
    expect(page.locator("#collection")).to_have_text("Naruto")
    page.locator("#series").select_option("open")
    expect(page.locator("iframe")).to_have_count(0)
    page.wait_for_function("() => document.querySelector('video')?.currentTime > 0.32")
    page.locator("#next").tap()
    page.wait_for_function("() => document.querySelector('video')?.currentTime > 2.15")
    expect(page.locator("#translation")).to_be_hidden()
    for target in ["romaji", "translation"]:
        page.locator(f"[aria-controls='{target}']").tap()
    expect(page.locator("#translation")).to_have_text("Oh, boss. Good morning.")
    capture(page, "reels-mobile")
    page.locator("video").tap()
    expect(page.locator("#play")).to_have_accessible_name("Play line")
    page.locator("video").tap()
    page.wait_for_function("() => player.state==='playing'")
    page.locator("#tokens").get_by_text("課長", exact=True).tap()
    expect(page.locator("#meaning")).to_have_text("Section manager")
    assert page.locator("video").evaluate("v=>v.paused")
    capture(page, "word-modal")
    page.locator("#word-save").tap()
    expect(page.locator("#word-save")).to_have_attribute("aria-pressed", "true")
    page.locator("#word .close").tap()
    page.wait_for_function("() => !document.querySelector('video').paused")
    expect(page.locator("#saved-count")).to_have_text("1")
    page.locator("#speed").tap()
    assert page.locator("video").evaluate("v=>v.playbackRate===.75 && !v.muted")
    page.locator("#speed").tap()
    page.wait_for_function("() => player.state==='ended'")
    assert page.evaluate("player.media.video.paused && !player.wanted && active.id==='kosys-boss'")
    page.locator("video").tap()
    page.wait_for_function("() => player.state==='playing' && player.media.video.currentTime<active.start+.55")
    page.locator("#browse").tap()
    expect(page.locator("#library-dialog")).to_be_visible()
    capture(page, "library-mobile")
    with page.expect_response(lambda r: r.url.endswith("/api/profile/state") and r.request.method == "PUT" and
                              "kosys-short-notice" in r.request.post_data):
        page.locator("#line-list button").nth(3).tap()
    expect(page.locator("#translation")).to_have_text("Sorry to spring this on you, but…")
    page.wait_for_function("() => !!navigator.serviceWorker.controller")
    page.reload()
    expect(page.get_by_role("region", name="Anilingo reels for Sarvesh")).to_be_visible()
    expect(page.locator("#series")).to_have_value("open")
    expect(page.locator("#translation")).to_have_text("Sorry to spring this on you, but…")
    expect(page.locator("#saved-count")).to_have_text("1")
    page.locator("#saved-open").tap()
    page.locator("#saved-list .open-line").tap()
    expect(page.locator("#translation")).to_have_text("Oh, boss. Good morning.")
    assert page.evaluate("""async () => {
       const r = await fetch('assets/kosys-digital-curse.mp4', {headers: {Range: 'bytes=0-63'}});
       return r.status === 206 && (await r.arrayBuffer()).byteLength === 64;
    }""")
    ctx.set_offline(True)
    page.reload()
    expect(page.get_by_role("region", name="Anilingo reels for Sarvesh")).to_be_visible()
    page.wait_for_function("() => document.querySelector('video')?.currentTime > 2.1")
    page.locator("#series").select_option("Naruto")
    expect(page.locator("#retry")).to_be_visible()
    expect(page.locator("#tokens")).to_contain_text("本気")
    capture(page, "offline")
    page.locator("#offline-lines").tap()
    page.wait_for_function("() => document.querySelector('video')?.currentTime > 0.32")
    # Every local segment must still start in the right file when disconnected.
    offline_ids = page.evaluate("LESSONS.filter(l=>l.asset).map(l=>l.id)")
    assert len(offline_ids) == 25
    for clip in offline_ids:
        page.evaluate("id=>select(LESSONS.find(l=>l.id===id))", clip)
        page.wait_for_function("() => player.state==='playing' && player.media.inRange")
        assert page.evaluate("""() => {
            const v=document.querySelector('video');
            return v.currentSrc.includes('/'+active.asset+'.mp4#t='+active.start+','+active.end)
                && v.currentTime>=active.start-.05 && v.currentTime<active.end;
        }"""), clip
        page.wait_for_function("() => player.state==='ended'")
        assert page.evaluate("""() => {
            const v=player.media.video;
            return !player.wanted && v.paused && !v.loop && Math.abs(v.currentTime-active.end)<.095;
        }"""), clip
    page.locator("#tokens button").first.tap()
    page.locator("#word-save").tap()
    page.locator("#word .close").tap()
    # Offline logout used to discard the only copy of unsynced vocabulary.
    page.locator("#profile").tap()
    page.locator("#account-switch").tap()
    expect(page.locator("#account-meta")).to_contain_text("Reconnect", timeout=1600)
    expect(page.locator("#account")).to_be_visible()
    assert page.evaluate("loadCachedSession().pending && loadCachedSession().words.length===2")
    page.reload()
    expect(page.locator("#saved-count")).to_have_text("2")
    expect(page.locator("#account")).to_be_hidden()
    assert page.evaluate("active.id") == offline_ids[-1]
    with page.expect_response(lambda r: r.url.endswith("/api/profile/state") and
                              r.request.method == "PUT") as update:
        ctx.set_offline(False)
    assert update.value.ok
    user = ctx.request.get(url + "api/auth/me").json()["user"]
    assert len(user["words"]) == 2 and user["clip"] == offline_ids[-1]
    page.locator("#profile").tap()
    page.route("**/api/auth/logout", lambda route: route.fulfill(status=503), times=1)
    page.locator("#account-switch").tap()
    expect(page.locator("#account-meta")).to_contain_text("still signed in", timeout=2500)
    expect(page.locator("#account-switch")).to_be_enabled()
    assert page.evaluate("loadCachedSession().words.length===2")
    page.locator("#account-switch").tap()
    expect(page.locator("#login")).to_be_visible()
    page.reload()
    expect(page.locator("#guest")).to_be_visible()
    assert not errors, errors
    ctx.close()
    print("PASS sandbox SMS, swipe, study toggles, word pause, saves, library, 25 single-play offline clips, sync, offline PWA, sign out")


def desktop(browser, url):
    ctx = browser.new_context(viewport={"width": 1366, "height": 900}, service_workers="block")
    page = ctx.new_page()
    page.set_default_timeout(7000)
    page.route("https://**/*", lambda route: route.abort())
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url)
    capture(page, "login-desktop")
    page.evaluate("""localStorage.setItem('anilingo.v2.guest', JSON.stringify({
        words: ['naruto-last-protect:0:1', 'solo-leveling-arise:0:2','kosys-greeting:1:2','bad-key'],
        clip: 'kosys-greeting'
    }))""")
    page.locator("#guest").click()
    page.wait_for_function("() => document.querySelector('video')?.currentTime > 0.32")
    expect(page.locator("#saved-count")).to_have_text("3")
    expect(page.locator("#line-list")).to_be_visible()
    capture(page, "desktop")
    page.locator("#saved-open").click()
    expect(page.locator("#saved-list li")).to_have_count(3)
    expect(page.locator("#saved-list .open-line")).to_have_count(2)
    expect(page.locator("#saved-list")).to_contain_text("軍団")
    capture(page, "saved")
    page.locator("#saved-list li").filter(has_text="世界").locator(".open-line").click()
    expect(page.locator("#tokens")).to_contain_text("世界")
    expect(page.locator("#reading-mode")).to_be_visible()
    expect(page.locator("video,iframe")).to_have_count(0)
    page.locator("#series").select_option("anime")
    for width, height in [(1280, 850), (1366, 768)]:
        page.set_viewport_size({"width": width, "height": height})
        page.evaluate("window.scrollTo(0,0)")
        box = page.locator(".study-options").bounding_box()
        assert box["y"] + box["height"] <= height, (width, height, box)
    page.keyboard.press("ArrowDown")
    expect(page.locator("#collection")).to_have_text("Jujutsu Kaisen")
    page.keyboard.press("ArrowUp")
    expect(page.locator("#collection")).to_have_text("Naruto")
    for series in ["Naruto", "Jujutsu Kaisen", "Dan Da Dan", "Solo Leveling", "Demon Slayer", "Death Note"]:
        page.locator("#series").select_option(series)
        expect(page.locator("#collection")).to_have_text(series)
        assert page.locator("#line-list button").count() >= 4
        expect(page.locator("dialog[open], iframe, #reader-key, video[controls]")).to_have_count(0)
        assert page.evaluate("active.original && active.category === 'anime' && !!(active.videoUrl || active.playlist)")
    page.locator("#series").select_option("practice")
    expect(page.locator("#audio-label")).to_contain_text("Practice dub")
    page.locator("#series").select_option("open")
    page.locator("#line-list button").nth(9).click()
    page.wait_for_function("() => document.querySelector('video')?.currentTime > 1.95")
    for w, h in [(1024, 650), (800, 760), (360, 640), (320, 568), (740, 360)]:
        page.set_viewport_size({"width": w, "height": h})
        capture(page, f"long-{w}")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), w
        for name in ["play", "sound", "speed", "replay", "prev", "next", "tokens", "translation"]:
            page.locator("#" + name).scroll_into_view_if_needed()
            expect(page.locator("#" + name)).to_be_in_viewport()
    assert not errors, errors
    ctx.close()
    print("PASS desktop, keyboard, all six series, legacy word migration, practice, short and landscape layouts")


def account_tabs(browser, url):
    """An old tab's queued save must not change a new learner's account."""
    ctx = browser.new_context(service_workers="block")
    ctx.route("https://**/*", lambda route: route.abort())
    ctx.set_default_timeout(7000)

    def sign_in(phone, name):
        data = {"phone": phone, "region": "IN"}
        otp = ctx.request.post(url + "api/auth/request-otp", data=data).json()
        login = ctx.request.post(url + "api/auth/verify-otp", data={
            **data, "code": otp["sandboxCode"], "displayName": name,
        })
        assert login.ok, login.status
        page = ctx.new_page()
        page.goto(url)
        page.wait_for_function("() => active && authUser && !writing && !pendingSave")
        return page

    # Hold a profile update in the browser until another tab changes the
    # session cookie. Only the real server can reject this late request.
    hold = """() => {
        const send = window.fetch.bind(window);
        window.order = [];
        let first = true;
        window.fetch = async (path, options) => {
            if (path === '/api/profile/state') {
                order.push(JSON.parse(options.body).clip);
                if (first) {
                    first = false;
                    await new Promise(resolve => { window.release = resolve; });
                }
            }
            if (path === '/api/auth/logout') order.push('logout');
            return send(path, options);
        };
    }"""
    a = sign_in("9876543211", "First")
    a.evaluate(hold)
    a.locator("#next").click()
    a.wait_for_function("() => !!window.release")
    a.locator("#saved-open").click()
    b = sign_in("9876543212", "Second")
    with a.expect_response(lambda r: r.url.endswith("/api/profile/state")) as response:
        a.evaluate("release()")
    assert response.value.status == 409, response.value.status
    expect(a.locator("#login")).to_be_visible()
    expect(a.locator("dialog[open]")).to_have_count(0)
    assert a.evaluate("!active && !authUser && !player.wanted")
    assert a.evaluate("loadCachedSession().displayName==='Second'")
    current = ctx.request.get(url + "api/auth/me").json()["user"]
    assert current["displayName"] == "Second" and current["clip"] == "naruto-serious"

    # Sign-out waits for both the current request and the most recent queued
    # position. A logout ahead of either request would lose its contents.
    b.evaluate(hold)
    b.locator("#next").click()
    b.locator("#next").click()
    b.locator("#profile").click()
    b.locator("#account-switch").click()
    assert b.evaluate("order.length===1 && !!authUser && !!loadCachedSession()")
    b.evaluate("release()")
    expect(b.locator("#login")).to_be_visible()
    assert b.evaluate("order") == ["jjk-why-me", "dandadan-serious", "logout"]
    assert b.evaluate("loadCachedSession()===null")
    # Expiry during a save must allow reauthentication without losing the
    # pending word or restoring an expired session on the next reload.
    c = sign_in("9876543213", "Third")
    ctx.clear_cookies()
    c.locator("#tokens button").nth(1).click()
    c.locator("#word-save").click()
    expect(c.locator("#login")).to_be_visible(timeout=2000)
    expect(c.locator("#login-status")).to_contain_text("Sign in again")
    c.reload()
    c.locator("#phone").fill("9876543213")
    c.locator("#otp-send").click()
    c.locator("#sandbox-fill").click()
    c.locator("#otp-verify").click()
    expect(c.locator("#saved-count")).to_have_text("1")
    c.wait_for_function("() => !writing && !pendingSave")
    user = ctx.request.get(url + "api/auth/me").json()["user"]
    assert user["words"] == ["naruto-serious:本気"]
    ctx.close()
    print("PASS cross-tab account isolation, stale profile rejection, queued saves and session recovery")


def local_files(browser):
    page = browser.new_page(viewport={"width": 390, "height": 800})
    page.set_default_timeout(6500)
    page.route("https://**/*", lambda route: route.abort())
    page.goto((ROOT / "index.html").as_uri())
    page.locator("#guest").click()
    expect(page.locator("#series")).to_have_value("offline")
    page.wait_for_function("() => player.state==='playing' && player.media.inRange")
    page.locator("#saved-open").click()
    assert page.evaluate("!player.wanted")
    page.keyboard.press("Escape")
    page.wait_for_function("() => player.state==='playing'")
    page.goto((ROOT / "credits.html").as_uri())
    assert page.evaluate("document.querySelectorAll('#sources a').length===Object.keys(PUBLISHERS).length")
    expect(page.locator("#sources li")).to_have_count(6)
    page.close()
    print("PASS file-based guest study and all scene credits")


def main():
    from player_checks import check_windows
    url, srv, db_dir = start_test_server()
    try:
        with sync_playwright() as play:
            browser = play.chromium.launch(executable_path=find_browser())
            try:
                check_windows(browser, url)
                mobile(browser, url)
                desktop(browser, url)
                local_files(browser)
                if srv:
                    account_tabs(browser, url)
            finally:
                browser.close()
    finally:
        if srv:
            srv.should_exit = True
        if db_dir:
            shutil.rmtree(db_dir, ignore_errors=True)


if __name__ == "__main__":
    main()
