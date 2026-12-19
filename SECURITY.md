# Security

## Reporting
Please report vulnerabilities **privately** via GitHub's "Report a vulnerability" (Security tab), not in public issues. We aim to acknowledge within 7 days.

## Threat model & defaults
- Binds to `127.0.0.1` by default. `fundiq serve --host <non-local>` **refuses to start** without `FUNDIQ_ACCESS_TOKEN`.
- Put TLS (Caddy, nginx, Tailscale, etc.) in front before exposing it. The token is a shared secret, not a user-account system.
- API keys and LLM tokens are stored in the local SQLite file with owner-only permissions (`0600`), are never returned by the API (only a masked tail), and environment variables override stored values. This is **not encryption at rest** — use full-disk encryption and don't share the database file.
- All server/web-derived text is rendered with `textContent`; the UI has no `innerHTML` on data.
- Thoth is read-only and treats funder text as untrusted data (prompt-injection hardening), but a connected LLM can still produce wrong or manipulated text — verify before acting.
- Outbound requests go only to sources you sync and the LLM address you configure. Treat the LLM address as trusted: a malicious value could make the server call internal URLs (SSRF), so don't expose the settings API to untrusted users.

## Documents you upload

Files are limited to PDF, DOCX, TXT and MD (10 MB each, 60 per profile) and checked for the right file signature. Text is extracted
locally (pure-Python `pypdf` for PDFs; DOCX is read as a zip with a size guard and no XML parser). Downloads are served as
attachments with `X-Content-Type-Options: nosniff` and a sandbox CSP, so an uploaded file can't run in the app's origin. Links must be
`http(s)`. Stored documents are in your database file: protect it like your other research files and see "Back up" in the README.

## Supported versions
Latest `main` and latest tagged release.

## School crawler
Only the domain derived from a profile email (plus URLs you paste, if on that domain) is fetched; redirects off-domain, non-HTTP(S) URLs and private/loopback addresses are refused; `robots.txt` is honoured; requests are rate-limited and capped. The email address itself is never transmitted.
