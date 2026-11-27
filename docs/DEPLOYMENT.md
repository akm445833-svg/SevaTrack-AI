# Deployment

SevaTrack AI deploys as a **single Vercel project** (React/Vite frontend + FastAPI backend
as two Vercel Services) backed by Neon PostgreSQL. The Render blueprint is retained for
rollback only. This release is locally verified and **not claimed live**. Normal code
push/application deployment was authorised, but production migrations and production data
changes were explicitly excluded. The Vercel build runs no migration, so a push cannot apply
a production migration by itself. Migrations are a separate, explicitly authorised step.
See [VERCEL_DEPLOYMENT.md](VERCEL_DEPLOYMENT.md) for the current runbook.

### Current read-only production check (25 November 2026)

Render `GET /health` returned HTTP 200 with database connected and models loaded. The current
`GET /api/v1/healthcare/meta` and `/api/v1/transport/meta` routes returned HTTP 404. This confirms
the API host is reachable but does **not** verify the release described here; do not claim these
modules are live until the correct revision is deployed and both metadata routes pass. No
production writes, migrations or deployment were performed.

The existing deployment configuration (`render.yaml`,
`.github/workflows/ci.yml`) is preserved; frontend routing and headers now live
in the root `vercel.json`. This document adds the Phase-A requirements for
the data-source, healthcare, transport and photo modules.

---

## 1. Architecture

| Component | Platform | Configuration |
| --- | --- | --- |
| Frontend | Vercel service `frontend` | `frontend/`, Vite build, output `dist`, SPA rewrite to `index.html`. |
| API | Vercel service `sevatrack-ai-api` | `backend/`, FastAPI entrypoint `app.main:app`, `requirements.txt`. Migrations are a separate authorised job. |
| Database | Neon PostgreSQL | `DATABASE_URL` with TLS (`?sslmode=require`). |
| Media | S3-compatible bucket (recommended) or local `/tmp` | `STORAGE_BACKEND`, `STORAGE_S3_*`. |
| Source control | GitHub | Push only after review; CI runs tests/build. |
| Rollback only | Render web service | `render.yaml`, plain Uvicorn; not the current target. |

The API health check is `/health`. Interactive docs are disabled in production by
`ENABLE_API_DOCS=false`.

---

## 2. Required environment variables

### Core

| Variable | Production guidance |
| --- | --- |
| `ENVIRONMENT` | `production`. |
| `SECRET_KEY` | Long random value (Render can generate it). Never reuse the development default. |
| `DATABASE_URL` | Neon connection string with `sslmode=require`. |
| `CORS_ORIGINS` | Exact deployed frontend origin(s), comma-separated. No wildcards with credentials. |
| `APP_PUBLIC_URL` | Deployed frontend origin used in notification, verification and password-reset links. Must be an absolute **HTTPS** URL in production. |
| `REQUIRE_EMAIL_VERIFICATION` | Must be `true` in production. Existing accounts are grandfathered by migration `0014`. |
| `EMAIL_VERIFICATION_EXPIRE_HOURS` | Verification-link lifetime (default 24 hours). |
| `EMAIL_VERIFICATION_MAX_REQUESTS_PER_HOUR` | Per-account verification-link issuance limit (default 5, including signup). |
| `EMAIL_VERIFICATION_COOLDOWN_SECONDS` | Per-address cooldown after a provider-accepted send (default 300; 5–10 minutes recommended). Failed sends may retry immediately. |
| `EMAIL_VERIFICATION_RATE_LIMIT_PER_MINUTE` | Per-IP request/confirmation limit (default 6 per endpoint). |
| `PASSWORD_RESET_COOLDOWN_SECONDS` | Per-address cooldown after a provider-accepted reset email (default 300). |
| `PASSWORD_RESET_MAX_REQUESTS_PER_HOUR` | Per-account reset-link issuance limit (default 5). |
| `PASSWORD_RESET_RATE_LIMIT_PER_MINUTE` | Endpoint-specific per-IP reset limit (default 5). |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` | Bootstrap administrator; use a strong unique password and run `backend/scripts/bootstrap_admin.py` once. |
| `ENABLE_API_DOCS` | `false` in production. |
| `TRUST_PROXY_HEADERS` | `true` only behind Render/Vercel or another proxy you control. |
| `MAX_REQUEST_BYTES` | Hard cap on every request body (default 64 MB). Enforced on the bytes actually received, so a missing or false `Content-Length` cannot bypass it. |
| `SEED_ON_STARTUP` | Must be `false` in production; startup validation refuses to boot with demo seeding enabled. Demo facilities are loaded deliberately with `backend/scripts/seed_database.py`, never on boot. |

### Storage (photos and complaint attachments)

| Variable | Purpose |
| --- | --- |
| `STORAGE_BACKEND` | `local` or `s3`. Render's disk is ephemeral; use `s3` for durable uploads. |
| `STORAGE_S3_BUCKET`, `STORAGE_S3_REGION` | Bucket and region. |
| `STORAGE_S3_PREFIX` | Key prefix (default `sevatrack`). |
| `STORAGE_S3_ENDPOINT_URL` | For non-AWS S3-compatible providers. |
| `STORAGE_S3_ACCESS_KEY_ID`, `STORAGE_S3_SECRET_ACCESS_KEY` | Credentials; mark as secrets. |
| `STORAGE_S3_USE_SSL` | `true` for HTTPS endpoints. |
| `FACILITY_IMAGE_MAX_BYTES`, `FACILITY_IMAGE_MAX_COUNT` | Upload limits (defaults 5 MB, 8). |

### Data imports

| Variable | Purpose |
| --- | --- |
| `OSM_OVERPASS_URL` | Overpass endpoint (default `https://overpass-api.de/api/interpreter`). |
| `OSM_USER_AGENT` | Descriptive User-Agent with a contactable project URL/address. |
| `OSM_TIMEOUT_SECONDS`, `OSM_MAX_PREVIEW_ROWS` | Overpass timeout and preview cap. |

### Gmail signup verification

| Variable | Production value |
| --- | --- |
| `EMAIL_PROVIDER` | `smtp`. |
| `SMTP_HOST`, `SMTP_PORT` | `smtp.gmail.com`, `587`. |
| `SMTP_USERNAME` | Gmail address allowed to send the verification email. |
| `SMTP_PASSWORD` | Google App Password, stored as a Render secret. Never use the normal account password. |
| `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME` | Sender address/name; the sender must be permitted for the configured Gmail account. |
| `SMTP_USE_TLS`, `SMTP_USE_SSL` | `true`, `false` (STARTTLS). |
| `SMTP_TIMEOUT_SECONDS` | Connection/send timeout (default 10 seconds). |

Enable 2-Step Verification on the Google account, create an App Password, and store it only
in Render's secret environment-variable field. Do not put it in `.env.example`, source control,
the admin UI, a browser variable or a report. Verification tokens are never logged or returned
by production endpoints.

#### Degraded mode: verification required, SMTP not yet configured

Production startup does **not** depend on outbound email. With
`REQUIRE_EMAIL_VERIFICATION=true` and an incomplete SMTP configuration
(`EMAIL_PROVIDER=none`, or `smtp` with missing host/sender/Gmail credentials), the API boots
and reports the truth instead of failing or faking delivery:

- `/health` returns `"email": {"delivery": "unavailable", ...}` and logs a configuration
  warning at startup.
- `POST /auth/register` creates the account **unverified** and returns no session tokens,
  `verification_email_sent=false` and `email_delivery="unavailable"`.
- `POST /auth/login` still refuses unverified accounts (`403 Verify your email address`).
- Verification/reset tokens are not exposed, logged or marked delivered. Nothing is ever
  auto-verified and no message is reported as sent.
- Existing verified accounts keep working, including JWT, refresh rotation, RBAC, rate
  limits, lockout and audit logging.

Configure the SMTP secrets to restore signup. A `smtp` provider with host and sender set is
treated as unavailable while it would send unencrypted, use implicit TLS (port 465) or lack
Gmail credentials, so a half-finished configuration can never leak credentials or links.

Full delivery requires `EMAIL_PROVIDER=smtp`, `SMTP_HOST=smtp.gmail.com`,
`SMTP_PORT=587`, `SMTP_USE_TLS=true`, `SMTP_USE_SSL=false`, and non-empty
`SMTP_USERNAME`/`SMTP_PASSWORD`. Registration, resend and password-reset responses report
`email_sent`/`verification_email_sent`, `email_delivery` (`sent`, `failed`, `unavailable` or
`not_requested`) and `email_message`. A message is only reported as sent after the SMTP
provider accepts it; a failed send is reported as failed and may be retried immediately.
Successful sends start the per-address cooldown and return `email_retry_after_seconds`.
When `EMAIL_PROVIDER=none`, the API reports delivery as unavailable and never claims an email
was sent. These paths are covered by local tests with a mocked SMTP transport; real Gmail
delivery has not been exercised from this workspace.

### Google Street View (frontend)

Set `VITE_GOOGLE_MAPS_API_KEY` in Vercel's frontend build environment. Enable the Google Maps
JavaScript API and billing in the Google Cloud project. Restrict this browser key by HTTP
referrer to the production Vercel hostname(s) and by API to Maps JavaScript API. The key must
be considered public because Vite embeds it in the browser bundle; it is not a server-side
secret. Google's Street View service checks panorama availability before opening the
interactive viewer and Google Maps displays its required attribution. Coverage is not
guaranteed for all Indian cities or facilities.

Mapillary's official API documentation was reviewed as an alternative. Its current image/entity
API requires an access token (or OAuth flow) and has separate terms and attribution
requirements. No automatic fallback is enabled: assess token handling and licensing before
adding it, and do not imply Mapillary/Google coverage where a provider has no imagery.

### Live transport feeds (optional, credential-gated)

| Variable | Purpose |
| --- | --- |
| `GTFS_REALTIME_URL`, `GTFS_REALTIME_API_KEY` | Bus/metro realtime adapter. Both required to enable. |
| `RAILWAY_LIVE_API_URL`, `RAILWAY_LIVE_API_KEY` | Railway realtime adapter. Both required. |
| `TRANSPORT_LIVE_MAX_AGE_MINUTES` | Staleness threshold (default 30). |

Without both URL and key, the API keeps reporting live tracking as unavailable. Do not
configure these unless the provider has granted permission. No credential is stored in
the data-source registry or returned by the API.

### Existing auth/email/geocoding settings

Keep the existing `ACCESS_TOKEN_*`, `REFRESH_TOKEN_*`, `PASSWORD_MIN_LENGTH`,
`LOGIN_*`, `RATE_LIMIT_*`, `GEOCODING_*`, `EMAIL_*` and SMTP settings as documented in
`.env.example` and `README.md`.

---

## 3. Database migrations

The release adds eight schema migrations (one of which is the existing-account verification backfill):

| Revision | Purpose |
| --- | --- |
| `0009_data_sources` | Data-source registry, import runs and facility source linkage. |
| `0010_photo_provenance` | Photo licence, attribution, SHA-256, rights confirmation and review state. |
| `0011_healthcare` | Hospitals, specialisations, departments, doctors, affiliations and OPD schedules. |
| `0012_transport` | Operators, routes, stops, trips, calendars, stop times, trains, stations, train stops, delays and realtime observations. |
| `0013_transport_provenance` | Source/external-ID provenance for transport records and safe uniqueness/index additions. |
| `0014_legacy_email_verification` | Marks accounts existing at rollout verified using their existing `created_at`; new signups remain unverified. |
| `0015_facility_locality` | Adds optional `locality` and `postal_code` (6-digit Indian PIN) columns; values are only populated from explicit source data. |
| `0016_auth_token_delivery` | Adds `auth_tokens.delivered_at` so delivery cooldowns are based on provider acceptance, not token issuance. |

They do not reset or truncate application rows, but they have **not** been applied to
production. `0010` uses SQLite-safe batch alters. `0014` intentionally backfills the email
verification state of existing users so they are not locked out when new signup verification
is enforced. Review the affected user count as part of the production PostgreSQL rehearsal.
A fresh disposable SQLite rehearsal reached `0016_auth_token_delivery` with 41
application tables plus `alembic_version`.

> **Production gate:** a prior read-only audit observed an empty `data_sources` table while
> `alembic_version` was still `0008_notification_delivery`. `0009` must be reviewed against
> that exact state before approval. Do not connect, migrate, stamp, seed or deploy from this
> workspace. Required approval inputs are a verified backup, an isolated PostgreSQL rehearsal,
> the schema/row-count comparison and an explicit go-ahead for `0009`–`0016`.

Validation performed against a fresh SQLite database:

```powershell
cd backend
$env:PYTHONPATH = "."
$env:DATABASE_URL = "sqlite:///<absolute-temp-path>/migration_check.db"
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m alembic current   # 0016_auth_token_delivery (head)
```

### Controlled production upgrade — approval required

Do not run these commands until the owner approves production migrations and the backup and
PostgreSQL rehearsal are verified:

```bash
cd backend
export DATABASE_URL='postgresql://...?...sslmode=require'
alembic current                 # must independently confirm the recorded baseline
alembic upgrade head            # applies remaining revisions only after approval
alembic current                 # must report 0016_auth_token_delivery
```

Render's start command does **not** run migrations. `render.yaml` sets `autoDeploy: false`
and starts plain Uvicorn. Run the approved migration job explicitly, verify
schema/counts/health, then deploy the new application revision and re-enable normal
deployment only after verification.

### Unknown or partial baseline

**Never use `alembic stamp` to bypass migrations.** If the recorded revision and actual schema
disagree, stop. Inspect all tables, columns, indexes and foreign keys; preserve a verified
backup; and prepare a reviewed reconciliation migration or restore-and-rehearse plan. The
previously observed empty `data_sources` table at revision `0008` is exactly this kind of
drift and must be resolved deliberately. Never delete or relabel existing users or facility
data to make a migration pass. Do not run `alembic downgrade base` on a database with data.

### Rollback

Migrations `0009`–`0013` add tables/columns; `0014` intentionally backfills existing users'
email verification state; `0015` adds optional locality/PIN columns and `0016` adds a
delivery timestamp. Preferred rollback is to redeploy the previous application version
and leave the schema forward-compatible. If a schema rollback is genuinely required:

```bash
alembic downgrade 0008_notification_delivery
```

This drops the Phase-A tables, photo-provenance columns, locality/PIN columns and the
delivery-timestamp column. Export any imported
healthcare/transport/source data first. Never run it against a database whose new data
must be retained.

---

## 4. Render (API)

1. Create the service from `render.yaml` (or point the existing service at the repo).
2. Set `DATABASE_URL`, `CORS_ORIGINS`, `APP_PUBLIC_URL`, `ADMIN_EMAIL`,
   `ADMIN_PASSWORD` and `SECRET_KEY` in the dashboard. `render.yaml` deliberately leaves
   these as `sync: false`.
3. Keep `ENABLE_API_DOCS=false`, `TRUST_PROXY_HEADERS=true` and
   `REQUIRE_EMAIL_VERIFICATION=true`. Configure `EMAIL_PROVIDER=smtp`, `SMTP_HOST`,
   `SMTP_USERNAME`, `SMTP_PASSWORD` (a Gmail App Password) and `SMTP_FROM_EMAIL` before
   deploying; the blueprint deliberately requires these values.
4. After the approved `alembic upgrade head` succeeds, create the first administrator explicitly:
   ```bash
   python backend/scripts/bootstrap_admin.py
   ```
   It creates only a missing account and never resets an existing one. Seeding is a
   separate, deliberate action: `python backend/scripts/seed_database.py`.
5. Set `STORAGE_BACKEND=s3` plus credentials for durable photos, or accept that local
   uploads disappear on redeploy.
6. Add OSM/live-feed variables only if the project operates those integrations.
7. Deploy and verify:
   - `GET /health` returns `healthy` (or `degraded` with an explicit reason);
   - `GET /api/v1/healthcare/meta` returns counts and disclaimers;
   - `GET /api/v1/transport/meta` reports live availability honestly;
   - admin login works and `/api/v1/admin/data-sources` is reachable with the token.
   - an unapproved facility image returns 404 from its `/content` URL.

The free Render disk is ephemeral. Do not rely on `STORAGE_BACKEND=local` for production
photos.

---

## 5. Neon (PostgreSQL)

1. Create the project/database and copy the pooled or direct connection string.
2. Ensure `sslmode=require` (and `channel_binding=require` if required by the provider).
3. Run `alembic upgrade head` as an explicit, approved job before the first API boot.
   Render's start command intentionally does not apply migrations.
4. Verify:
   ```sql
   SELECT version_num FROM alembic_version;
   SELECT count(*) FROM facilities;
   SELECT count(*) FROM data_sources;
   ```
5. Back up before future migrations (`pg_dump` or the Neon branch/restore feature).

Never run the demo seed against a database that already contains real imported data
unless you intentionally want the 520 synthetic demo facilities alongside it; they remain
labelled `synthetic_demo`/`unverified`. `seed_database.py --reset` refuses to run when
`ENVIRONMENT=production`, because it deletes facility, complaint and operational rows.

---

## 6. Vercel (single project: frontend + API)

1. Import the repository and leave the **root directory empty**; `vercel.json` declares the
   `frontend` and `sevatrack-ai-api` services. Do not set the root to `frontend/` or `backend/`.
2. The frontend service builds with Vite and outputs `dist`. The backend service uses
   `app.main:app` and `backend/requirements.txt`; `backend/index.py` remains a compatible
   fallback but is not referenced by the service configuration.
3. Leave `VITE_API_BASE_URL` unset for the single Vercel project: the production bundle calls
   the same origin, and the top-level rewrites send `/api`, `/api/*`, `/health`, `/docs`,
   `/redoc`, and `/openapi.json` to the backend. For the split deployment (Vercel frontend +
   Render backend) set `VITE_API_BASE_URL=https://<render-service>.onrender.com` (no trailing
   slash) in the Vercel build environment; it takes precedence and is embedded in `dist/`.
   A loopback value is ignored in production builds.
4. Set `CORS_ORIGINS` and `APP_PUBLIC_URL` to the deployment origin.
5. Set `VITE_GOOGLE_MAPS_API_KEY` to the restricted browser key. It is embedded in the
   bundle; never put SMTP/database/JWT secrets in `VITE_*` variables.
6. Verify:
   - SPA deep links (`/healthcare`, `/transport`, `/search`, `/admin/sources`) load
     directly (rewrite to `index.html`);
   - security headers from `vercel.json` are present;
   - search and admin calls reach `/api/v1/...` on the same origin without CORS errors;
   - Street View shows imagery only after Google reports it available and reports unavailable
     locations without rendering a panorama.

---

## 7. GitHub / CI

The existing workflow (`.github/workflows/ci.yml`) runs backend tests, a fresh SQLite
Alembic upgrade, frontend tests and the production build, plus a PostgreSQL 16 migration
rehearsal that applies every revision to a fresh database and asserts a single Alembic head.
The Playwright job remains optional. None of these GitHub-hosted jobs has been executed from
this workspace; the PostgreSQL job is prepared but not claimed as run here.

Before the first push:

```bash
git status
git diff --stat
# review that no .env, database, model bundle or uploaded media changes are included
```

Local verification commands used for this delivery:

```powershell
# backend
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m pytest backend/tests -q

# frontend
cd frontend
npm test
npm run build
```

Do not commit `backend/.env`, `*.db`, uploads, generated storage objects, credentials or
provider tokens.

---

## 8. Post-deploy smoke checklist

1. `/health` responds and reports database/model state honestly.
2. Register/login, refresh, logout revocation work.
3. Admin can create a data source and see it in `/admin/sources`.
4. OSM preview returns rows without writing; commit writes only after confirmation.
5. A pending licensed photo is absent from the public gallery; approve it with the
   exact-match checkbox and confirm it appears, with attribution.
6. Doctor CSV preview rejects an unknown specialisation; commit creates unverified
   doctors.
7. GTFS/railway imports without `is_authorized` are refused; an authorised import creates
   schedules.
8. `/transport` shows published times and the live-unavailable banner when no feed is
   configured.
9. `/healthcare` shows the OPD disclaimer and no fabricated bed counts.
10. `/search` returns grouped facilities, doctors, routes and trains with provenance.
11. The synthetic facilities remain labelled synthetic/unverified.
12. Predictions for facilities without operational history return an explicit `422`, not
    a number.
13. Backups are configured for Neon and the object bucket.
14. No secrets appear in logs, API responses or the repository.
15. `/coverage` loads read-only coverage totals; repeated GETs do not create or modify rows.
16. Production signup returns no active JWT/refresh token until verification; the response
    reports email delivery truthfully, the verification email link completes once, expires as
    configured, and the user can then log in.
17. Refresh, logout and RBAC still work after a verified user signs in; existing users remain
    able to sign in after migration `0014`.
18. The same-origin `/health` and public API metadata respond on the Vercel deployment without
    CORS errors.

### Safe repeatable production OSM import

The reported 5,362 OSM facilities and 2,340 transport projections came from a disposable local
SQLite rehearsal; they are not in production by virtue of that import. Do not run
`backend/scripts/import_osm_cities.py` against production: it deliberately accepts only a local
disposable SQLite file. Use the existing authenticated admin source registry and preview/commit
routes:

1. Confirm production DB identity and current migration head, verify a recent restorable backup,
   and get explicit approval for production data writes. Keep demo seeding disabled.
2. Reuse or create one OpenStreetMap source in `/admin/sources`, retaining the OSM homepage,
   ODbL 1.0 licence URL, `© OpenStreetMap contributors` attribution and provider/source type.
3. Process each of **Lucknow, Delhi, Mumbai, Pune, Bengaluru, Hyderabad, Chennai and Kolkata**
   as a separate bounded job. In the admin UI, request the preview first. Review bounds, city,
   accepted/duplicate/rejected counts and the facility categories; stop on unexpected coverage,
   API errors, missing attribution or a mismatched city.
4. Commit only the reviewed preview. Never convert imported OSM records to verified status;
   they remain `open_data` / `unverified` until an administrator independently reviews them.
   Do not add estimated facility facts, photos, doctors, schedules or live availability.
5. After each city, check `/admin/sources` city coverage and verified/unverified counts,
   `/api/v1/admin/import-runs`, and healthcare/transport projections. Confirm OSM external IDs
   and source URLs remain attached.
6. Repeat the same city/bounds/source preview and verify it produces duplicates rather than new
   rows. The unique source/external-ID constraint is the final duplicate guard; preserve import
   run reports and API error details for audit.
7. Check `/search` and the assistant using a few exact imported facility names and city-based
   queries. Ensure each answer still displays source and verification labels. Any error,
   incomplete/partial run, unexpected count change or attempt to auto-verify is a stop condition.

Run imports off-peak and respect Overpass usage policy and `OSM_USER_AGENT`. The central-city
extracts are not exhaustive inventories. City coverage and dataset counts must be reported from
the current database after import, not copied from the disposable report.

#### Resumable tiled imports

A single large Overpass request can time out and lose progress. For bounded city jobs use the
tiled importer instead, which never attempts a nationwide extract:

- `backend/scripts/import_osm_cities.py --tile-jobs` (or the authenticated admin tile-job
  endpoints) splits a reviewed bounding box into a fixed grid and processes a limited number of
  tiles per request.
- Each completed tile is recorded in a JSON checkpoint written atomically. Re-running the same
  job resumes from the checkpoint and skips tiles already imported, so a timeout, restart or
  redeploy does not duplicate rows or restart the city.
- Dense tiles are subdivided when they exceed the feature cap. Provenance (OSM source, external
  ID, licence, attribution, unverified status) and idempotency are preserved per feature.
- Tiles that fail are recorded by index. Use `--retry-failed` (or the admin retry action) to
  retry only those indices; do not clear the checkpoint to force a full rerun.
- Keep the per-request time budget and tile cap at their configured defaults unless a measured
  need justifies changing them, and never queue more than one city job at a time.

Checkpoints and reports are local artefacts: keep them out of git and out of production object
storage unless the release owner explicitly approves retaining them.

---

## 9. Operational limits

- OSM/Overpass is a third-party service with usage policies; heavy imports should be
  scheduled/off-peak and the User-Agent must be descriptive.
- GTFS archives can be large; imports are capped at 25 MB and 50,000 rows per file.
- Photo review is a human gate. Staff the queue before announcing photo coverage.
- Live transport feeds require provider permission and credentials; the platform never
  substitutes simulated positions.
- Migration `0014` intentionally updates email verification state for existing accounts. Always
  rehearse it against a restorable PostgreSQL clone and review its affected-row count; never
  apply it to production without explicit approval.
