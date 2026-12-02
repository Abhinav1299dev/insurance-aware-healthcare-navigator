# Security policy

## Reporting a vulnerability

Please do **not** open a public issue for security problems. Report them privately through GitHub:
**Security → Report a vulnerability** on this repository. You will get a reply within 7 days.

## Scope

This is an academic project. It uses only fictional sample policies, hospitals and users, and must not be used with
real patient data without a proper security and privacy review.

The security baseline (password hashing, token handling, throttling, upload checks, audit log) and its known limits
are described in [ADR 0007](docs/adr/0007-security-baseline.md).

## Deployment checklist

- Set `APP_ENV=production`. The app then refuses to start with the public demo secrets.
- Set `JWT_SECRET` to a random value of at least 32 characters and give each seed account its own password
  (`SEED_*_PASSWORD`).
- Serve over HTTPS only, through the hosting platform or a reverse proxy.
- Run a single worker, or move login throttling to a shared store first.
