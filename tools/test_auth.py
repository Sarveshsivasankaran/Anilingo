"""Unit tests for Anilingo FastAPI SMS OTP auth, sync, and security controls."""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def run_tests() -> None:
    db_dir = Path(tempfile.mkdtemp(prefix="anilingo_unit_"))
    try:
        os.environ["ANILINGO_DB_PATH"] = str(db_dir / "unit.db")
        os.environ["SMS_PROVIDER"] = "sandbox"
        os.environ["OTP_SANDBOX_EXPOSE"] = "1"

        import server

        server._rate_buckets.clear()
        client = TestClient(server.app)

        # 1. Invalid phone rejected
        bad = client.post("/api/auth/request-otp", json={"phone": "123", "region": "IN"})
        assert bad.status_code == 400, bad.text

        # 2. Request OTP (E.164 normalization + sandbox code)
        req = client.post("/api/auth/request-otp", json={"phone": "9876543210", "region": "IN"})
        assert req.status_code == 200, req.text
        assert req.headers.get("cache-control") == "no-store"
        payload = req.json()
        assert payload["phone"] == "+919876543210"
        assert payload["maskedPhone"] == "+91 ******3210"
        code = payload["sandboxCode"]
        assert len(code) == 6 and code.isascii() and code.isdigit()

        # 3. Resend cooldown enforced
        cooldown = client.post("/api/auth/request-otp", json={"phone": "+919876543210"})
        assert cooldown.status_code == 429, cooldown.text

        # 4. Non-ASCII digits rejected & wrong OTP increments attempts
        unicode_digits = client.post("/api/auth/verify-otp", json={"phone": "+919876543210", "code": "²²²²²²"})
        assert unicode_digits.status_code == 400, unicode_digits.text
        wrong_code = "000000" if code != "000000" else "000001"
        wrong = client.post("/api/auth/verify-otp", json={"phone": "+919876543210", "code": wrong_code})
        assert wrong.status_code == 401, wrong.text

        # 5. Valid OTP logs user in with session cookie
        ok = client.post(
            "/api/auth/verify-otp",
            json={"phone": "+919876543210", "code": code, "displayName": "TestUser"},
        )
        assert ok.status_code == 200, ok.text
        assert ok.json()["user"]["displayName"] == "TestUser"

        # 6. Sync study state, reject oversized word key & verify /api/auth/me
        oversized = client.put("/api/profile/state", json={"words": ["x" * 121], "clip": "wait"})
        assert oversized.status_code == 422, oversized.text
        sync = client.put("/api/profile/state", json={"words": ["naruto-last-protect:0:0"], "clip": "naruto-last-protect"})
        assert sync.status_code == 200, sync.text
        me = client.get("/api/auth/me")
        assert me.status_code == 200 and me.json()["authenticated"] is True
        assert me.json()["user"]["clip"] == "naruto-last-protect"

        # The cookie can change in another tab after a save is queued.
        stale = {"expectedPhone": "+919876543219", "words": [], "clip": "wait", "displayName": "Other"}
        assert client.put("/api/profile/state", json=stale).status_code == 409
        assert client.post("/api/auth/logout", json=stale).status_code == 409
        assert client.get("/api/auth/me").json() == me.json()
        current = {**stale, "expectedPhone": payload["phone"], "displayName": "TestUser"}
        assert client.put("/api/profile/state", json=current).status_code == 200

        # 7. Cross-origin CSRF blocked on state-changing API requests
        csrf = client.post(
            "/api/auth/logout",
            headers={"Origin": "https://evil.example"},
        )
        assert csrf.status_code == 403, csrf.text

        # 8. Private server files and traversal attempts blocked from static serving
        for blocked in (
            "/server.py",
            "/.env.example",
            "/.coderabbit.yaml",
            "/.coderabbit/instructions/python.md",
            "/assets/..%2Fserver.py",
            "/assets/..%2F.env",
            "/assets/../data/.app_secret",
            "/assets/README.md",
            "/assets%5C..%5Cserver.py",
        ):
            assert client.get(blocked).status_code in (403, 404), blocked

        index_resp = client.get("/index.html")
        assert index_resp.status_code == 200
        assert index_resp.headers.get("x-content-type-options") == "nosniff"
        assert index_resp.headers.get("x-frame-options") == "DENY"
        assert "script-src 'self'" in index_resp.headers.get("content-security-policy", "")
        assert client.get("/player.js").content == (ROOT / "player.js").read_bytes()
        assert client.get("/credits.js").content == (ROOT / "credits.js").read_bytes()
        assert client.get("/assets/listening.webp").status_code == 200

        # 9. OTP brute-force lockout deletes challenge on 5th failed attempt
        lock_req = client.post("/api/auth/request-otp", json={"phone": "9876543219", "region": "IN"})
        assert lock_req.status_code == 200, lock_req.text
        lock_code = lock_req.json()["sandboxCode"]
        bad_code = "999999" if lock_code != "999999" else "888888"
        for attempt in range(4):
            r = client.post("/api/auth/verify-otp", json={"phone": "+919876543219", "code": bad_code})
            assert r.status_code == 401, (attempt, r.text)
        fifth = client.post("/api/auth/verify-otp", json={"phone": "+919876543219", "code": bad_code})
        assert fifth.status_code == 429, fifth.text
        after_lock = client.post("/api/auth/verify-otp", json={"phone": "+919876543219", "code": lock_code})
        assert after_lock.status_code == 400, after_lock.text

        # 10. Logout clears session
        out = client.post("/api/auth/logout")
        assert out.status_code == 200
        assert client.get("/api/auth/me").json()["authenticated"] is False

        print("PASS: all FastAPI SMS OTP & security unit tests")
    finally:
        shutil.rmtree(db_dir, ignore_errors=True)


if __name__ == "__main__":
    run_tests()
