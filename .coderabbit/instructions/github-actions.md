---
id: github-actions
paths:
  - ".github/workflows/**"
---
- Grant minimal `permissions:` per job and avoid printing secrets or passing untrusted PR/issue fields directly into shell scripts.
- Use Node 24–ready official action major versions (`@v7` where applicable) and avoid unverified third-party actions.
- Include `concurrency:` guards to prevent duplicate overlapping runs on scheduled or PR workflows.
