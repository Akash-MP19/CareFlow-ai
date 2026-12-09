# CareFlow AI — release deployment guide

Research prototype only. Never submit real personal or medical information. Historical appointment starts are not confirmed physical arrivals; prescription delay is a proxy; digital twin staffing and service times are synthetic. No live hospital feed is connected.

## Local / Windows

Use Python 3.12 x64 and the existing tested v0.3.1 environment where possible. Start from the v0.4 folder with that interpreter. Alternatively run `setup_windows.cmd`, then `start_windows.cmd`. Check `/api/health`. No credentials are required for the default isolated demo. Use two different browser profiles to verify queue separation. Sessions expire after four hours; refresh and obtain a new token. Clearing the browser cookie abandons the old sandbox. Old tokens cannot be tracked in a new demo session. Expired visits are removed at startup or the next registration; cleanup is not an exact deletion timer. No personal data should be entered.

## Private local workspace (optional)

Generate two distinct secrets using `python -c "import secrets; print(secrets.token_urlsafe(32))"` twice. In Windows CMD set `CAREFLOW_MODE=private`, `CAREFLOW_STAFF_TOKEN` and `CAREFLOW_ADMIN_TOKEN` with `set NAME=value` before starting the server. Private mode is intended for a trusted localhost only; registration is anonymous and the staff/admin keys are shared role credentials, not individual accounts. Keys are not saved in browser storage. They are sent as X-Demo-Key and must never be committed. Existing legacy SQLite rows migrate to a private scope; back up your database before opening it with v0.4. New visit access codes are stored as SHA-256 digests; old private rows retain their legacy code representation.

## Local Docker

Run `docker compose up --build`; open http://127.0.0.1:8000. The app uses one process, a non-root user, read-only application filesystem and a named writable volume mounted at `/state`. `docker compose down` retains the volume; do not add `-v` unless you want to delete it. For Compose, copy `.env.example` to `.env` if overrides are needed. Direct Python execution reads process environment variables, not `.env` automatically.

## Public HTTPS demo — configuration checklist (not deployed)

1. Choose a Docker-capable host supporting Python CPU workloads, a persistent volume, HTTPS and a single instance. Build the included Dockerfile. Configure the service port as 8000; mount a writable volume owned by UID/GID 10001 at `/state`. Set a health check on `/api/health`. Allow sufficient startup time for model loading and the synthetic benchmark.
2. Set `CAREFLOW_MODE=demo`, `CAREFLOW_PUBLIC=1`, `CAREFLOW_ORIGIN=https://your-exact-hostname` (no path), `CAREFLOW_SESSION_SECRET` to a fresh random 32+ character secret generated locally, and `CAREFLOW_DB=/state/careflow.sqlite3`. Keep the signing secret in the platform secret manager. HTTPS must terminate at a trusted reverse proxy; never serve the public configuration over HTTP. The origin setting is not a domain purchase or an actual URL.
3. Keep one Uvicorn worker and one replica. In-process throttles and a single simulation slot are not distributed. Do not trust arbitrary X-Forwarded-For headers; the provided container disables proxy-header processing. A shared reverse proxy may cause all visitors to share a peer rate limit. Add ingress-level limits for request sizes, request rates, timeouts and concurrency, and restrict direct access to the origin. Monitor CPU/RAM and disk usage, apply dependency security updates after compatibility testing, and set a host spending cap if available.
4. Public API docs are disabled; local docs remain enabled. Verify TLS, secure cookies, no cross-session queue visibility, no sensitive data in logs, and a complete six-workspace browser flow before sharing the URL. Use fresh browser profiles for isolation checks. Public mode explicitly gives each anonymous visitor staff/admin powers only inside their own sandbox; this is not real staff authentication.

No real patient data, live feeds, or hospital credentials are permitted. No independent security audit, dependency vulnerability scan, load test, Windows v0.4 verification or Docker verification is implied by this guide. Do not expose a real hospital system without a separate clinical, privacy and security assessment.

## API security behavior

Initialize via `GET /api/session` and retain the returned HttpOnly SameSite=Strict cookie. In public HTTPS mode it is also Secure. Demo session scopes are signed with HMAC and time-limited. Staff, audit, tracking and transitions are scoped to the same browser; tracking also needs the private visit code. Request body limit 8 KiB; bounded per-peer/global rates and one concurrent simulation per process. Maximum 50 demo visits per scope and 5,000 retained demo visits overall. Rate limits can reject legitimate bursts; retry after the indicated delay. Old demo rows are purged at startup or on registration. Private records are not purged by this process. SQLite is for one instance, not multi-node clinical use.

## GitHub release

Use a private repository initially. Confirm permissions for distributed artifacts and provenance, check `git status`, ensure the original CSV, SQLite DB, `.env`, virtualenv, and access keys are excluded. Run `python -m pytest -q` and `node --check static/app.js`. The CI workflow is provided but has not run on GitHub. No repository has been created or published. The software's distribution license has not been selected; do not assert a particular license on the code without authorization.
