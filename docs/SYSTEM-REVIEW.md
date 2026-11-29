# PlateWise: system review

Scope: architecture, database, security, networking, backups, error monitoring.
Method: dependency vulnerability scans (`pip-audit`, `npm audit`), a read-through of every backend route and the deployment config, then fixes with tests (30 backend tests) and live checks against the running server.

## 1. Architecture

```
 Browser (React SPA, Render static site, CDN)
    |  HTTPS, JSON, Bearer token            CSP + security headers (render.yaml)
    v
 FastAPI (Render web service, 1 instance)
    |-- middleware: request id, access log, rate limit, body limit, security headers, safe-500
    |-- auth (bcrypt + JWT), validation (Pydantic), scoring engine (pure functions)
    |-- Alembic migrations on start-up
    |        |                      \
    |        v                       \--> Anthropic API   (coach, photo)   per-user daily cap in DB
    |   Neon Postgres (TLS)          \--> USDA FoodData Central, Open Food Facts   (timeouts, fail-soft)
    v
 Logs (JSON) -> Render log viewer;  errors -> Sentry (optional);  client crashes -> /api/client-error
```

| Decision | Why it's fine now | When to revisit |
|---|---|---|
| Single stateless API process | Simple, cheap, easy to reason about | Rate limiter is per-process; move it to Redis/DB before running 2+ instances |
| Scoring in pure Python functions (`scoring.py`) | Easy to test, no DB coupling | Fine at any scale |
| Local copy of imported foods per user | Fast, works if USDA/OFF are down, tiny data | Share one copy of public foods if users grow into the thousands |
| Sync SQLAlchemy in a threadpool | Fine for this load | Only the two network-bound endpoints are `async` |
| JWT (14 days) in `localStorage` | Simple SPA auth | See "Open risks" |

## 2. Findings and status

Severity: **H** = could lose data or let someone in; **M** = real weakness; **L** = hygiene.

### Security
| # | Sev | Finding | Status |
|---|---|---|---|
| S1 | H | Backend pinned an old Starlette with 8+ published advisories; PyJWT had one | **Fixed** (upgraded and pinned; `pip-audit` clean) |
| S2 | H | In production, a missing `JWT_SECRET` silently fell back to a known default (anyone could forge logins) | **Fixed**: app refuses to start; secret must be >= 32 chars |
| S3 | H | No rate limiting on login/sign-up (password guessing) | **Fixed**: 8 attempts / 5 min per account, 30 per IP, 5 sign-ups / hour per IP; live-tested (429 on attempt 9) |
| S4 | M | Login was faster for unknown emails (reveals who has an account) | **Fixed**: constant-time dummy hash check; identical responses (tested) |
| S5 | M | No security headers, no body-size limit, wide-open CORS methods/headers, API docs public | **Fixed**: nosniff, frame-deny, CSP, HSTS (prod), no-store, 8 MB limit, explicit CORS, `/docs` off in prod |
| S6 | M | Photo endpoint trusted the claimed file type, so garbage could burn paid AI calls | **Fixed**: real base64 decode, 5 MB cap, magic-byte check, all before the AI call |
| S7 | M | Imported USDA/OFF values were stored unchecked | **Fixed**: clamped to sane ranges, names truncated |
| S8 | M | AI daily cap was in memory (reset on every restart/deploy) | **Fixed**: stored in the database, atomic |
| S9 | L | Static site had no security headers | **Fixed** in `render.yaml` (CSP, frame-deny, HSTS, no camera for other origins) |
| S10 | M | No way for a user to export or delete their data | **Fixed**: `GET /api/export`, `POST /api/account/delete` (needs password) |
| S11 | H | `render.yaml` set Node 20.18, but the upgraded Vite needs >= 20.19, so the deploy would have failed | **Fixed** (Node 22.12) |
| S12 | L | Frontend dev tooling (Vite/esbuild) had a flagged vulnerability | **Fixed** (upgraded; `npm audit` = 0, including dev) |

Checked and found OK: SQL injection (ORM only, parameterised), mass assignment (explicit column lists + Pydantic limits),
SSRF (outbound calls only to fixed hosts; IDs validated as alphanumeric/digits), per-user data isolation (tested),
bcrypt with 72-byte handling, no secrets in the repo, no user data in logs, React escapes output (no `dangerouslySetInnerHTML`).

### Database
| # | Sev | Finding | Status |
|---|---|---|---|
| D1 | H | Production would silently use a SQLite file when `DATABASE_URL` is missing; Render's disk is wiped on deploy, so **all data lost** | **Fixed**: refuses to start in production without a real DB; SQLite is rejected |
| D2 | H | No migrations (`create_all` can't change existing tables) | **Fixed**: Alembic, initial migration, auto-applied at start-up under a Postgres advisory lock; a test fails if models and migrations drift |
| D3 | M | Concurrent imports of the same product could create duplicates | **Fixed**: unique constraint `(owner_id, ref)` + race handling |
| D4 | M | Pool/timeouts untuned for Neon (auto-suspend, PgBouncer) | **Fixed**: pre-ping, recycle 300 s, 10 s connect timeout, bounded pool, prepared statements off for `-pooler` hosts, `sslmode=require` enforced |
| D5 | L | Missing index on `entries.food_id` (slow cascades) | **Fixed** |

### Networking
HTTPS is terminated by Render (HSTS added). The browser only talks to the API origin (CSP `connect-src`). CORS allows exactly the
configured https origin (tested, and a hostile origin gets no CORS headers). Outbound calls (Anthropic, USDA, OFF) have timeouts and fail soft.
Database traffic is forced to TLS. 429/500 responses still carry CORS headers so the browser shows the real message.

### Backups
Three layers (details and restore steps in `backend/scripts/backup_restore.md`): Neon point-in-time restore, a daily encrypted
`pg_dump` GitHub workflow (30-day retention), and per-user JSON export. **None of these has been run yet**: do one restore drill.

### Error monitoring
Structured JSON logs with a request id on every line and in every 500 response ("ref abc123" shown to the user), latency per request,
optional Sentry (`SENTRY_DSN`, no PII, no bodies), browser crashes and unhandled promise rejections reported to `/api/client-error`,
React error boundary instead of a blank page, `/health` (liveness) and `/health/ready` (database).

## 3. Open risks (not fixed, decide consciously)
1. **JWT in `localStorage`**: any XSS would steal sessions. CSP and React's escaping reduce the risk. Stronger: httpOnly cookie + refresh rotation. Tokens can't be revoked before expiry (14 days).
2. **No password reset or email verification**: a forgotten password means a lost account, and anyone can sign up with someone else's email. Needs an email provider.
3. **Single instance = single point of failure**; Render free sleeps (30-60 s cold start) and Neon free auto-suspends. Rate limits and IP detection (`X-Forwarded-For` can be spoofed) are per-process.
4. **Sentry and uptime alerts are not switched on** until you add a DSN and an uptime monitor on `/health/ready`. Nobody is paged by default.
5. **Privacy:** food logs (and photos, which are not stored by us) are sent to Anthropic when AI is on; client IPs are in logs. Publish a privacy policy and set log retention.
6. **Migrations run on start-up**: a bad migration is live immediately. Branch the Neon DB first (see runbook). No staging environment yet.
7. **Python transitive dependencies aren't locked** (only top-level pins). Consider `pip-compile`/`uv lock`.
8. **Postgres path untested locally** (no Postgres here). The CI workflow runs the whole suite against Postgres 17: make that green before the first deploy.
9. **Medical positioning:** targets and messages are general guidance, not medical advice. Keep the disclaimers; get review before marketing condition modes.

## 4. Before first production deploy
- [ ] Push to a **private** GitHub repo; confirm the CI workflow is green (Postgres tests).
- [ ] Neon: note your plan's restore window; copy the pooled string for the API and the **direct** string for backups.
- [ ] Render: set `DATABASE_URL`, `CORS_ORIGINS` (https), `VITE_API_URL`; optional `ANTHROPIC_API_KEY`, `USDA_API_KEY`, `SENTRY_DSN`.
- [ ] GitHub secrets: `NEON_DIRECT_URL`, `BACKUP_PASSPHRASE`; run the backup workflow once manually, then do a restore drill.
- [ ] Add an uptime monitor on `/health/ready` and a Sentry alert rule.
- [ ] Register, log in, log a food, download your data, and delete the test account on the live site.
