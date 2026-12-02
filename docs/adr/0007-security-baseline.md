# 0007: Security baseline for a single-instance deployment

**Status:** accepted

**Decision.**
- Passwords: bcrypt (cost 12). Tokens: HS256 JWT with an 8-hour expiry. Roles: patient, staff and admin, checked
  on each route.
- Browser sessions use an **httpOnly, SameSite=Strict cookie** (Secure outside development, path `/api`), so page
  scripts and any XSS bug cannot read the token. Cookie-authenticated writes must also send an
  `X-Requested-With: navigator` header (CSRF defence in depth). API clients may send `Authorization: Bearer`
  instead, which takes precedence and needs no CSRF header.
- Outside `APP_ENV=development` the app refuses public or short JWT secrets and public seed passwords.
- Failed logins are throttled per account+IP and per IP. The counters are kept in memory, which is correct only for
  a single worker.
- Uploads: the PDF magic bytes are checked and files are capped at 20 MB. Frontend files are served only from the
  build directory.
- Every response carries security headers (nosniff, frame denial, referrer policy, and a Content Security Policy
  for the app) and an `X-Request-ID` that also appears in the logs.
- Every API call is written to an audit log (user, path, status, duration, IP).
- No real patient data is used. The demo data is fictional.

**Known limits (future work).**
- Logging out clears the cookie, but a JWT copied earlier stays valid until it expires. Immediate revocation needs
  a server-side session or token deny-list.
- Running several workers needs a shared store for throttling, such as Redis.
- HTTPS must be terminated by the hosting platform or a reverse proxy.
