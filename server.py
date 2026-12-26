"""Anilingo FastAPI server: SMS one-time OTP login, user study-state sync, and PWA static serving."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import phonenumbers
import requests
from dotenv import load_dotenv
from fastapi import Cookie, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
ASSETS_DIR = (ROOT / "assets").resolve()
load_dotenv(ROOT / ".env")

OTP_TTL_SECONDS = 300
RESEND_COOLDOWN_SECONDS = 30
RATE_WINDOW_SECONDS = 900
MAX_REQUESTS_PER_WINDOW = 5
MAX_VERIFY_ATTEMPTS = 5
IP_OTP_REQUEST_LIMIT = 20
IP_OTP_VERIFY_LIMIT = 30
SESSION_TTL_SECONDS = 30 * 24 * 3600
SESSION_COOKIE = "anilingo_session"
TWILIO_SID_RE = re.compile(r"^AC[0-9a-fA-F]{32}$")
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost", "testclient"}

PUBLIC_FILES = {
    "index.html",
    "styles.css",
    "app.js",
    "lessons.js",
    "player.js",
    "sw.js",
    "manifest.webmanifest",
    "credits.html",
    "credits.js",
}
ALLOWED_ASSET_SUFFIXES = {".mp4", ".webp", ".png", ".svg", ".js", ".txt", ".jpg", ".jpeg", ".ico"}
STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' https: data: blob:; "
        "media-src 'self' https: blob:; "
        "connect-src 'self' https:; "
        "font-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'; "
        "form-action 'self'"
    ),
}

_init_lock = threading.Lock()
_initialized_db: Path | None = None
_rate_lock = threading.Lock()
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


def _db_path() -> Path:
    custom = os.getenv("ANILINGO_DB_PATH")
    path = Path(custom).resolve() if custom else (ROOT / "data" / "anilingo.db").resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _app_secret() -> bytes:
    env_secret = os.getenv("APP_SECRET", "").strip()
    if env_secret and env_secret != "change-this-to-a-long-random-secret":
        return env_secret.encode("utf-8")
    secret_file = _db_path().parent / ".app_secret"
    if secret_file.exists():
        return secret_file.read_text(encoding="utf-8").strip().encode("utf-8")
    generated = secrets.token_hex(32)
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
    try:
        fd = os.open(secret_file, flags, 0o600)
    except FileExistsError:
        return secret_file.read_text(encoding="utf-8").strip().encode("utf-8")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(generated)
    if os.name != "nt":
        os.chmod(secret_file, 0o600)
    return generated.encode("utf-8")


@contextmanager
def _get_db(*, immediate: bool = False):
    conn = sqlite3.connect(_db_path(), timeout=10, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 10000")
    try:
        conn.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def _ensure_db() -> None:
    db = _db_path()
    if _initialized_db == db and db.exists():
        return
    with _init_lock:
        if _initialized_db == db and db.exists():
            return
        init_db()


def init_db() -> None:
    """Create SQLite tables for users, OTP challenges, and login sessions."""
    global _initialized_db
    db = _db_path()
    conn = sqlite3.connect(db, timeout=10)
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA busy_timeout = 10000")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                phone TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                words_json TEXT NOT NULL DEFAULT '[]',
                clip TEXT NOT NULL DEFAULT '',
                created_at INTEGER NOT NULL,
                updated_at INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS otp_challenges (
                phone TEXT PRIMARY KEY,
                code_hash TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                resend_after INTEGER NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                window_start INTEGER NOT NULL,
                request_count INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                phone TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                created_at INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_expires_at ON sessions(expires_at);
            """
        )
        now = int(time.time())
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        conn.execute(
            "DELETE FROM otp_challenges WHERE expires_at <= ? AND window_start <= ?",
            (now, now - RATE_WINDOW_SECONDS),
        )
        conn.commit()
    finally:
        conn.close()
    _initialized_db = db


def _hash_value(value: str) -> str:
    return hmac.new(_app_secret(), value.encode("utf-8"), hashlib.sha256).hexdigest()


def _is_loopback_host(host: str | None) -> bool:
    if not host:
        return False
    if host in LOOPBACK_HOSTS:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _is_secure_request(request: Request) -> bool:
    forced = os.getenv("ANILINGO_COOKIE_SECURE", "").strip()
    if forced == "1":
        return True
    if forced == "0":
        return False
    return request.url.scheme == "https"


def _check_ip_rate_limit(bucket: str, client_host: str, limit: int) -> None:
    now = time.monotonic()
    cutoff = now - RATE_WINDOW_SECONDS
    key = f"{bucket}:{client_host}"
    with _rate_lock:
        if len(_rate_buckets) > 4096:
            stale_keys = [k for k, q in _rate_buckets.items() if not q or q[-1] <= cutoff]
            for stale in stale_keys:
                del _rate_buckets[stale]
        hits = _rate_buckets[key]
        while hits and hits[0] <= cutoff:
            hits.popleft()
        if len(hits) >= limit:
            raise HTTPException(
                status_code=429,
                detail="Too many authentication attempts. Try again in a few minutes.",
            )
        hits.append(now)


def _strip_control_chars(value: str) -> str:
    return "".join(ch for ch in value if ch.isprintable() or ch == " ").strip()


def normalize_phone(raw_phone: str, region: str | None = "IN") -> str:
    """Parse and validate a phone number into strict E.164 format."""
    cleaned = raw_phone.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Enter your mobile number.")
    parse_region = None if cleaned.startswith("+") else (region or "IN")
    try:
        parsed = phonenumbers.parse(cleaned, parse_region)
    except phonenumbers.NumberParseException as exc:
        raise HTTPException(
            status_code=400,
            detail="Enter a valid mobile number (include country code like +91, +1, or +81).",
        ) from exc
    if not phonenumbers.is_valid_number(parsed):
        raise HTTPException(
            status_code=400,
            detail="That mobile number does not appear valid. Check the digits and country code.",
        )
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def mask_phone(e164: str) -> str:
    """Mask middle digits of an E.164 phone number for UI display."""
    if len(e164) <= 6:
        return e164
    return f"{e164[:3]} {'*' * max(4, len(e164) - 7)}{e164[-4:]}"


def _sms_provider() -> str:
    return os.getenv("SMS_PROVIDER", "sandbox").strip().lower() or "sandbox"


def _validate_webhook_url(raw_url: str) -> str:
    parsed = urlparse(raw_url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme == "https" and host:
        return raw_url
    if parsed.scheme == "http" and _is_loopback_host(host):
        return raw_url
    raise HTTPException(
        status_code=500,
        detail="SMS_WEBHOOK_URL must use https:// (or http:// on loopback for local development).",
    )


def dispatch_sms(phone: str, code: str, *, allow_sandbox_expose: bool) -> tuple[str, str | None]:
    """Send an OTP SMS via the configured provider or local dev sandbox."""
    provider = _sms_provider()
    body = f"Your Anilingo login code is {code}. It expires in 5 minutes."

    if provider == "twilio":
        sid = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
        token = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
        sender = os.getenv("TWILIO_FROM_NUMBER", "").strip()
        messaging_sid = os.getenv("TWILIO_MESSAGING_SERVICE_SID", "").strip()
        if not sid or not token or not (sender or messaging_sid):
            raise HTTPException(status_code=500, detail="Twilio SMS credentials are incomplete in .env.")
        if not TWILIO_SID_RE.fullmatch(sid):
            raise HTTPException(status_code=500, detail="TWILIO_ACCOUNT_SID format is invalid.")
        payload: dict[str, str] = {"To": phone, "Body": body}
        if messaging_sid:
            payload["MessagingServiceSid"] = messaging_sid
        else:
            payload["From"] = sender
        try:
            resp = requests.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                data=payload,
                auth=(sid, token),
                timeout=10,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise HTTPException(status_code=502, detail="Could not reach Twilio SMS gateway.") from exc
        if resp.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"Twilio SMS delivery failed ({resp.status_code}).")
        return provider, None

    if provider == "aws_sns":
        try:
            import boto3

            client = boto3.client("sns", region_name=os.getenv("AWS_REGION", "us-east-1"))
            client.publish(
                PhoneNumber=phone,
                Message=body,
                MessageAttributes={
                    "AWS.SNS.SMS.SMSType": {"DataType": "String", "StringValue": "Transactional"}
                },
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail="AWS SNS SMS delivery failed.") from exc
        return provider, None

    if provider == "textbelt":
        key = os.getenv("TEXTBELT_API_KEY", "").strip()
        if not key:
            raise HTTPException(status_code=500, detail="TEXTBELT_API_KEY is missing in .env.")
        try:
            resp = requests.post(
                "https://textbelt.com/text",
                data={"phone": phone, "message": body, "key": key},
                timeout=10,
                allow_redirects=False,
            )
            data = resp.json() if resp.status_code < 400 else {}
        except (requests.RequestException, ValueError) as exc:
            raise HTTPException(status_code=502, detail="Textbelt SMS request failed.") from exc
        if resp.status_code >= 400 or not isinstance(data, dict) or not data.get("success"):
            raise HTTPException(status_code=502, detail="Textbelt rejected SMS delivery.")
        return provider, None

    if provider == "webhook":
        url = _validate_webhook_url(os.getenv("SMS_WEBHOOK_URL", "").strip())
        headers = {"Content-Type": "application/json"}
        token = os.getenv("SMS_WEBHOOK_TOKEN", "").strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            resp = requests.post(
                url,
                json={"phone": phone, "message": body, "code": code},
                headers=headers,
                timeout=10,
                allow_redirects=False,
            )
        except requests.RequestException as exc:
            raise HTTPException(status_code=502, detail="SMS webhook unreachable.") from exc
        if resp.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"SMS webhook failed ({resp.status_code}).")
        return provider, None

    if provider != "sandbox":
        raise HTTPException(status_code=500, detail=f"Unsupported SMS_PROVIDER: {provider}")

    expose = os.getenv("OTP_SANDBOX_EXPOSE", "1").strip() != "0" and allow_sandbox_expose
    if expose:
        print(f"[Anilingo SMS Sandbox] To {phone}: {body}", flush=True)
        return "sandbox", code
    print(f"[Anilingo SMS Sandbox] OTP generated for {mask_phone(phone)} (code hidden).", flush=True)
    return "sandbox", None


class RequestOtpPayload(BaseModel):
    phone: str = Field(..., max_length=32)
    region: str | None = Field(default="IN", max_length=4)


class VerifyOtpPayload(BaseModel):
    phone: str = Field(..., max_length=32)
    region: str | None = Field(default="IN", max_length=4)
    code: str = Field(..., min_length=4, max_length=10)
    displayName: str | None = Field(default=None, max_length=28)


class AccountExpectation(BaseModel):
    # Older clients omit this. A current tab includes the account it loaded
    # so a later change to the shared session cookie cannot redirect its write.
    expectedPhone: str | None = Field(default=None, max_length=20)

    def check_owner(self, user: sqlite3.Row) -> None:
        if self.expectedPhone is not None and self.expectedPhone != user["phone"]:
            raise HTTPException(status_code=409, detail="The signed-in account has changed.")


class ProfileStatePayload(AccountExpectation):
    words: list[str] = Field(default_factory=list, max_length=500)
    clip: str = Field(default="", max_length=80)
    displayName: str | None = Field(default=None, max_length=28)


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Anilingo API", version="1.0.0", lifespan=_lifespan)


@app.middleware("http")
async def _security_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.method in STATE_CHANGING_METHODS:
        origin = request.headers.get("origin")
        if origin:
            origin_netloc = urlparse(origin).netloc.lower()
            request_host = (request.headers.get("host") or "").lower()
            if not origin_netloc or origin_netloc != request_host:
                resp = Response(
                    content=json.dumps({"detail": "Cross-origin request blocked."}),
                    status_code=403,
                    media_type="application/json",
                )
                for header, val in _SECURITY_HEADERS.items():
                    resp.headers[header] = val
                resp.headers["Cache-Control"] = "no-store"
                return resp

    resp = await call_next(request)
    for header, val in _SECURITY_HEADERS.items():
        resp.headers.setdefault(header, val)
    if request.url.path.startswith("/api/"):
        resp.headers.setdefault("Cache-Control", "no-store")
    return resp


def _serialize_user(row: sqlite3.Row) -> dict[str, Any]:
    try:
        words = json.loads(row["words_json"])
        if not isinstance(words, list):
            words = []
    except (json.JSONDecodeError, TypeError):
        words = []
    return {
        "phone": row["phone"],
        "maskedPhone": mask_phone(row["phone"]),
        "displayName": row["display_name"],
        "words": [str(w) for w in words],
        "clip": row["clip"] or "",
        "authMode": "sms-otp",
    }


def _session_user(session_token: str | None) -> sqlite3.Row | None:
    if not session_token:
        return None
    now = int(time.time())
    token_hash = _hash_value(session_token)
    with _get_db() as conn:
        row = conn.execute(
            """
            SELECT u.*
            FROM sessions s
            JOIN users u ON u.phone = s.phone
            WHERE s.token_hash = ? AND s.expires_at > ?
            """,
            (token_hash, now),
        ).fetchone()
    return row


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "smsProvider": _sms_provider()}


@app.get("/api/auth/me")
def auth_me(anilingo_session: str | None = Cookie(default=None)) -> dict[str, Any]:
    _ensure_db()
    user = _session_user(anilingo_session)
    if not user:
        return {"authenticated": False, "smsProvider": _sms_provider()}
    return {"authenticated": True, "user": _serialize_user(user), "smsProvider": _sms_provider()}


@app.post("/api/auth/request-otp")
def request_otp(payload: RequestOtpPayload, request: Request) -> dict[str, Any]:
    _ensure_db()
    client_host = request.client.host if request.client else ""
    _check_ip_rate_limit("request_otp", client_host, IP_OTP_REQUEST_LIMIT)
    phone = normalize_phone(payload.phone, payload.region)
    now = int(time.time())

    # Reserve the cooldown and rate-limit slot atomically before sending SMS
    # so concurrent requests cannot bypass limits or trigger duplicate sends.
    with _get_db(immediate=True) as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        conn.execute(
            "DELETE FROM otp_challenges WHERE expires_at <= ? AND window_start <= ?",
            (now, now - RATE_WINDOW_SECONDS),
        )
        existing = conn.execute(
            "SELECT * FROM otp_challenges WHERE phone = ?", (phone,)
        ).fetchone()
        if existing:
            if now < existing["resend_after"]:
                wait = existing["resend_after"] - now
                raise HTTPException(
                    status_code=429,
                    detail=f"Please wait {wait}s before requesting another code.",
                )
            if now - existing["window_start"] < RATE_WINDOW_SECONDS:
                if existing["request_count"] >= MAX_REQUESTS_PER_WINDOW:
                    raise HTTPException(
                        status_code=429,
                        detail="Too many OTP requests for this number. Try again in a few minutes.",
                    )
                req_count = existing["request_count"] + 1
                win_start = existing["window_start"]
            else:
                req_count = 1
                win_start = now
            conn.execute(
                """
                UPDATE otp_challenges
                SET resend_after = ?, window_start = ?, request_count = ?
                WHERE phone = ?
                """,
                (now + RESEND_COOLDOWN_SECONDS, win_start, req_count, phone),
            )
        else:
            req_count = 1
            win_start = now
            conn.execute(
                """
                INSERT INTO otp_challenges (phone, code_hash, expires_at, resend_after, attempts, window_start, request_count)
                VALUES (?, '', 0, ?, 0, ?, ?)
                """,
                (phone, now + RESEND_COOLDOWN_SECONDS, win_start, req_count),
            )

    code = f"{secrets.randbelow(1_000_000):06d}"
    allow_expose = _is_loopback_host(client_host)
    try:
        provider, sandbox_code = dispatch_sms(phone, code, allow_sandbox_expose=allow_expose)
    except HTTPException:
        with _get_db(immediate=True) as conn:
            conn.execute(
                "UPDATE otp_challenges SET resend_after = ? WHERE phone = ?",
                (now, phone),
            )
        raise

    code_hash = _hash_value(f"{phone}:{code}")
    with _get_db(immediate=True) as conn:
        conn.execute(
            """
            UPDATE otp_challenges
            SET code_hash = ?, expires_at = ?, attempts = 0
            WHERE phone = ?
            """,
            (code_hash, now + OTP_TTL_SECONDS, phone),
        )

    res: dict[str, Any] = {
        "ok": True,
        "phone": phone,
        "maskedPhone": mask_phone(phone),
        "expiresIn": OTP_TTL_SECONDS,
        "retryAfter": RESEND_COOLDOWN_SECONDS,
        "provider": provider,
    }
    if sandbox_code is not None:
        res["sandboxCode"] = sandbox_code
    return res


@app.post("/api/auth/verify-otp")
def verify_otp(payload: VerifyOtpPayload, request: Request, response: Response) -> dict[str, Any]:
    _ensure_db()
    client_host = request.client.host if request.client else ""
    _check_ip_rate_limit("verify_otp", client_host, IP_OTP_VERIFY_LIMIT)
    phone = normalize_phone(payload.phone, payload.region)
    code = payload.code.strip()
    if len(code) != 6 or not code.isascii() or not code.isdigit():
        raise HTTPException(status_code=400, detail="Enter the 6-digit OTP code sent via SMS.")

    now = int(time.time())
    error: HTTPException | None = None
    user_row: sqlite3.Row | None = None
    raw_token = ""

    with _get_db(immediate=True) as conn:
        challenge = conn.execute(
            "SELECT * FROM otp_challenges WHERE phone = ?", (phone,)
        ).fetchone()
        if not challenge or not challenge["code_hash"]:
            error = HTTPException(status_code=400, detail="No active OTP found. Request a new code.")
        elif now > challenge["expires_at"]:
            conn.execute("DELETE FROM otp_challenges WHERE phone = ?", (phone,))
            error = HTTPException(status_code=400, detail="This OTP expired. Request a new code.")
        elif challenge["attempts"] >= MAX_VERIFY_ATTEMPTS:
            conn.execute("DELETE FROM otp_challenges WHERE phone = ?", (phone,))
            error = HTTPException(status_code=429, detail="Too many incorrect attempts. Request a new code.")
        else:
            expected = _hash_value(f"{phone}:{code}")
            if not hmac.compare_digest(challenge["code_hash"], expected):
                next_attempts = challenge["attempts"] + 1
                if next_attempts >= MAX_VERIFY_ATTEMPTS:
                    conn.execute("DELETE FROM otp_challenges WHERE phone = ?", (phone,))
                    error = HTTPException(
                        status_code=429,
                        detail="Too many incorrect attempts. Request a new code.",
                    )
                else:
                    conn.execute(
                        "UPDATE otp_challenges SET attempts = ? WHERE phone = ?",
                        (next_attempts, phone),
                    )
                    left = MAX_VERIFY_ATTEMPTS - next_attempts
                    error = HTTPException(
                        status_code=401,
                        detail=f"Incorrect OTP code. {left} attempts left.",
                    )
            else:
                conn.execute("DELETE FROM otp_challenges WHERE phone = ?", (phone,))
                clean_name = _strip_control_chars(payload.displayName or "")[:28]
                existing_user = conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
                if existing_user:
                    display_name = clean_name or existing_user["display_name"]
                    conn.execute(
                        "UPDATE users SET display_name = ?, updated_at = ? WHERE phone = ?",
                        (display_name, now, phone),
                    )
                else:
                    display_name = clean_name or f"Learner {phone[-4:]}"
                    conn.execute(
                        "INSERT INTO users (phone, display_name, words_json, clip, created_at, updated_at) VALUES (?, ?, '[]', '', ?, ?)",
                        (phone, display_name, now, now),
                    )

                raw_token = secrets.token_urlsafe(32)
                conn.execute(
                    "INSERT INTO sessions (token_hash, phone, expires_at, created_at) VALUES (?, ?, ?, ?)",
                    (_hash_value(raw_token), phone, now + SESSION_TTL_SECONDS, now),
                )
                user_row = conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()

    if error is not None:
        raise error

    response.set_cookie(
        key=SESSION_COOKIE,
        value=raw_token,
        max_age=SESSION_TTL_SECONDS,
        path="/",
        httponly=True,
        samesite="lax",
        secure=_is_secure_request(request),
    )
    return {"ok": True, "user": _serialize_user(user_row)}


@app.post("/api/auth/logout")
def logout(
    request: Request,
    response: Response,
    payload: AccountExpectation | None = None,
    anilingo_session: str | None = Cookie(default=None),
) -> dict[str, bool]:
    _ensure_db()
    if anilingo_session:
        if payload is not None:
            user = _session_user(anilingo_session)
            if user:
                payload.check_owner(user)
        with _get_db(immediate=True) as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash_value(anilingo_session),))
    response.delete_cookie(
        SESSION_COOKIE,
        path="/",
        httponly=True,
        samesite="lax",
        secure=_is_secure_request(request),
    )
    return {"ok": True}


@app.put("/api/profile/state")
def update_profile_state(
    payload: ProfileStatePayload,
    anilingo_session: str | None = Cookie(default=None),
) -> dict[str, Any]:
    _ensure_db()
    user = _session_user(anilingo_session)
    if not user:
        raise HTTPException(status_code=401, detail="Sign in with SMS OTP to sync progress.")
    payload.check_owner(user)

    for word in payload.words:
        if len(word) > 120:
            raise HTTPException(status_code=422, detail="Saved word key is too long.")
    deduped_words = list(dict.fromkeys(_strip_control_chars(w) for w in payload.words if w.strip()))
    clean_clip = _strip_control_chars(payload.clip)[:80]
    display_name = _strip_control_chars(payload.displayName or "")[:28] or user["display_name"]
    now = int(time.time())

    with _get_db(immediate=True) as conn:
        conn.execute(
            """
            UPDATE users
            SET display_name = ?, words_json = ?, clip = ?, updated_at = ?
            WHERE phone = ?
            """,
            (display_name, json.dumps(deduped_words), clean_clip, now, user["phone"]),
        )
        updated = conn.execute("SELECT * FROM users WHERE phone = ?", (user["phone"],)).fetchone()
    return {"ok": True, "user": _serialize_user(updated)}


@app.get("/{file_path:path}")
def serve_static(file_path: str):
    """Serve the static PWA files cleanly while blocking server source and config files."""
    if "\\" in file_path or "\x00" in file_path:
        raise HTTPException(status_code=404, detail="Not found")
    clean = file_path.lstrip("/") or "index.html"
    parts = [part for part in clean.split("/") if part]
    if any(part == ".." or part.startswith(".") for part in parts):
        raise HTTPException(status_code=404, detail="Not found")

    if clean in PUBLIC_FILES:
        target = (ROOT / clean).resolve()
        if not target.is_relative_to(ROOT):
            raise HTTPException(status_code=403, detail="Forbidden")
    elif clean.startswith("assets/"):
        target = (ROOT / clean).resolve()
        if not target.is_relative_to(ASSETS_DIR) or target.suffix.lower() not in ALLOWED_ASSET_SUFFIXES:
            raise HTTPException(status_code=404, detail="Not found")
    else:
        raise HTTPException(status_code=404, detail="Not found")

    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(target)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("server:app", host="127.0.0.1", port=5173, reload=False)
