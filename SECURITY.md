# Security Policy

![Solo-P-Leveller](assets/solo-p-leveller-logo.svg)

Maintained by **Solo-P-Leveller**.

## Supported Versions

| Version | Supported |
| --- | --- |
| `1.0.x` | Yes |

## Reporting a Vulnerability

Please do **not** open a public GitHub issue for security vulnerabilities.

Instead, report vulnerabilities privately using GitHub Security Advisories
(**Security -> Report a vulnerability** on this repository) or by contacting
the maintainer directly via GitHub. Include:

- A description of the issue and potential impact
- Steps to reproduce or a minimal proof of concept
- Affected file(s) or endpoint(s)

You can expect an initial acknowledgment within 72 hours and a fix or mitigation
plan once the report is reproduced.

## Production Deployment Checklist

If you self-host the Anilingo FastAPI server (`server.py`):

1. Set a strong random `APP_SECRET` in `.env` (do not use the placeholder in `.env.example`).
2. Configure a real SMS provider (`twilio`, `aws_sns`, `textbelt`, or an HTTPS `webhook`) and set `OTP_SANDBOX_EXPOSE=0`.
3. Serve behind HTTPS (for example, a reverse proxy terminating TLS) and set `ANILINGO_COOKIE_SECURE=1`.
4. Never expose `data/`, `.env`, `.app_secret`, or debug keystores publicly.
5. For Android release builds, supply your own signing keystore via `ANILINGO_KEYSTORE`, `ANILINGO_KEYSTORE_PASS`, `ANILINGO_KEY_PASS`, and `ANILINGO_KEY_ALIAS` rather than using the debug fallback.
