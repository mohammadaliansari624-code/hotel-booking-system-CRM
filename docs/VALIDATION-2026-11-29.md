# Validation report — 2026-11-29

## Checks completed in this artifact environment

| Check | Result | Notes |
|---|---|---|
| Backend Python AST parsing | PASS | 59 Python files parsed |
| Backend compileall | PASS | `python -m compileall -q backend` |
| SQLAlchemy model metadata | PASS | New tables and added columns imported and present |
| Alembic migration graph | PASS | `0015_hospitality_commerce` is the single head |
| FastAPI app import / OpenAPI generation | PASS WITH TEST STUBS | 63 paths generated; temporary stubs were used only because `pwdlib` and `python-jose` are not installed in this isolated validation environment |
| Pricing unit tests | PASS | 4 tests in `backend/tests/test_pricing.py` |
| Frontend JS/JSX syntax | PASS | 22 files parsed with the installed TypeScript parser |

## Not verified here

- Full backend suite with the real `pwdlib[argon2]` and `python-jose` packages. Package installation was blocked because this environment had no package-index network access.
- PostgreSQL migration execution. The migration chain was inspected, but no PostgreSQL server was available in this artifact environment.
- Vite production build. `node_modules` is intentionally excluded from the archive and npm could not install packages without network access. Run `npm ci` then `npm run build` on the Windows development machine.
- Live WhatsApp Cloud API, Meta webhook signature, approved templates, Razorpay, SMTP, n8n, Ollama model inference, and media persistence. These require real credentials and deployment configuration.
- Browser end-to-end booking, coupon, dining, cancellation and image upload journeys.

The ZIP is an implementation update, not a production certification. Apply migration `0015` to a database backup/staging copy first, then perform the live integration and browser tests before accepting guest bookings.
