---
id: mobile-permissions
paths:
  - "android/AndroidManifest.xml"
  - "android/res/xml/*.xml"
  - "android/src/**/*.java"
---
- Keep `android:allowBackup="false"` and restrict cleartext HTTP strictly to `127.0.0.1` and `localhost` via `network_security_config.xml`.
- Keep WebView hardened: disable file access, content access, and mixed content; restrict external `ACTION_VIEW` intents to `http`/`https` schemes only.
- In `LocalAppServer`, validate the `Host` header, bound thread pool / header count / body size, URL-decode and allowlist static paths, disable redirects on `/api/` proxying, and strip CRLF from proxied headers and status reasons.
- Keep `PUBLIC_FILES` and `ALLOWED_ASSET_EXTS` synchronized with `sw.js`, `server.py`, and `tools/build_apk.py`.
