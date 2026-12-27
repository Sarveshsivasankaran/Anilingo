---
id: python
paths:
  - "**/*.py"
---
- Never hardcode API keys, credentials, or log auth tokens or OTP codes outside loopback sandbox development.
- Enforce strict path-traversal protection (`target.is_relative_to(...)`, reject `..`, backslashes, null bytes, and dotfiles) and extension allowlists in `serve_static`.
- Keep CSRF `Origin` checks on state-changing `/api/*` endpoints, `HttpOnly`/`SameSite=Lax`/`Secure` (on HTTPS) session cookies, strict CSP headers, and `Cache-Control: no-store` on `/api/*`.
- Perform OTP cooldown, rate-limit, and verification-attempt updates atomically (`BEGIN IMMEDIATE` in SQLite); delete challenges on lockout and validate ASCII digits only.
- Validate SMS provider inputs (Twilio SID regex, HTTPS-only `SMS_WEBHOOK_URL` except loopback dev) and always set HTTP timeouts with `allow_redirects=False`.
- Set restrictive file permissions (`0o600`) when generating `.app_secret` and clean up temporary test directories cleanly.
