# 0007: Security baseline for a single-instance deployment

**Status:** accepted

**Decision.**
- Passwords: bcrypt (cost 12). Sessions: HS256 JWT with an 8-hour expiry. Roles: patient, staff and admin, checked
  on each route.
- Outside `APP_ENV=development` the app refuses public or short JWT secrets and public seed passwords.
- Failed logins are throttled per account+IP and per IP. The counters are kept in memory, which is correct only for
  a single worker.
- Uploads: the PDF magic bytes are checked and files are capped at 20 MB. Frontend files are served only from the
  build directory.
- Every API call is written to an audit log (user, path, status, duration, IP).
- No real patient data is used. The demo data is fictional.

**Known limits (future work).**
- Tokens are kept in `localStorage`, so an XSS bug could expose them. An httpOnly cookie with CSRF protection is the
  stronger design.
- Running several workers needs a shared store for throttling, such as Redis.
- HTTPS must be terminated by the hosting platform or a reverse proxy.
