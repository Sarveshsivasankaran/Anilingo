---
id: web-html
paths:
  - "**/*.html"
---
- Keep pages compatible with strict `Content-Security-Policy: script-src 'self'` (no inline `<script>` blocks or inline event handler attributes).
- Pin or locally bundle third-party scripts and ensure each library loads once in the right `defer` order.
- Set `rel="noopener noreferrer"` on external `target="_blank"` links.
