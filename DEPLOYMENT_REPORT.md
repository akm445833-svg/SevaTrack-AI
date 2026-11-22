# SevaTrack AI — Deployment Report

**Report date:** 2026-11-23
**Served model version:** `sevatrack-20261122-164332`
**Local status:** complete and verified
**Production status:** **not deployed** — deployment requires the owner's accounts and explicit
authorization (GitHub push, Neon, Render, Vercel). No production URL is reported because none
exists yet, and no external resource was created from this workspace.

## Status at a glance

| # | Item | Status |
| --- | --- | --- |
| 1 | Project implementation | Complete locally across Phases 1–9; Phase 10 prepared |
| 2 | Frontend | Complete; 62 tests pass; production build succeeds |
| 3 | Backend | Complete; 150 tests pass; all routes exercised |
| 4 | Database | SQLite local; migrations `0001`–`0008` apply cleanly; Neon not provisioned |
| 5 | ML model | Trained and served (`sevatrack-20261122-164332`); metrics measured |
| 6 | Actual test results | 150 backend, 62 frontend, 7 Playwright E2E — all passed |
| 7 | GitHub repository | Local git repository exists; **not pushed** |
| 8 | Render deployment URL | **None** — not deployed |
| 9 | Vercel deployment URL | **None** — not deployed |
| 10 | Production database | **None** — not created |
| 11 | Remaining issues | External authorization, accounts and deployment verification only |
| 12 | Future updates | See section 9 and the README; run the CI workflow after the first push |

## 1. What was built

- Full-stack application: FastAPI + SQLAlchemy 2.0 + Pydantic v2 backend, React 18 + TypeScript
  + Vite frontend, SQLite locally and PostgreSQL (Neon) for production.
- 22 routes: landing, sign-in, registration, forgot/reset password, email verification, citizen
  dashboard, facility explorer and detail, full-screen map, analytics, administrator console,
  bulk import, verification queue, complaint desk, user management, citizen complaint list and
  detail, complaint submission, notification center and the 404 page.
- Synthetic India-wide dataset with explicit synthetic labels on every record and in the UI.
- ML pipeline comparing Logistic Regression, Random Forest and XGBoost, weighted reliability
  scoring, Isolation Forest anomalies, confidence separate from probability, and refusal to
  predict without sufficient history. Model registry with register → approve → activate flow.
- Citizen complaints with private attachments, facility photo uploads (local disk or S3),
  JWT authentication with refresh rotation, lockout, audit trail and administrator user
  management, Nominatim-backed place search and a clustered map, analytics, in-app
  notifications, facility watches and an optional SMTP email outbox.
- Repository artifacts: `.gitignore`, `.env.example`, `frontend/.env.example`,
  `database/schema.sql`, Alembic environment plus migrations `0001`–`0008`, `render.yaml`,
  `frontend/vercel.json`, `.github/workflows/ci.yml` and this report.

## 2. Verification evidence (actually executed)

| Check | Command (backend run from `backend/`) | Result |
| --- | --- | --- |
| Backend test suite | `pytest` | **150 passed**, exit code 0 |
| Frontend unit/integration | `cd frontend && npm test` | **62 passed** across 20 files |
| TypeScript + production build | `cd frontend && npm run build` | success (re-verified 2026-11-23) |
| Browser E2E | `npm run test:e2e` (Playwright, live backend + Vite) | **7 passed** (6 desktop, 1 mobile) |
| Alembic chain on a fresh DB | `alembic upgrade head` | `0001` → `0008` applied cleanly |
| Alembic drift check (SQLite) | `alembic check` | one intentional SQLite-only difference: the `facilities.verified_by` FK is created on PostgreSQL in `0002` but cannot be added by `ALTER TABLE` on SQLite; application code enforces it there |
| API health | `GET /health` | database and model status endpoint exercised in tests and browser runs |
| CI workflow | `.github/workflows/ci.yml` | YAML parses; runs the same commands as above. **Not executed on GitHub** — nothing was pushed |

What the suites cover (summary): Phase 1 provenance/import/verification; Phase 2 complaint
workflow and ownership; Phase 3 upload limits, traversal rejection and orphan cleanup; Phase 4
lockout, refresh rotation/replay, reset single-use, verification gating, RBAC and configuration
validation; Phase 5 distance/filters/provider failure/caching; Phase 6 metrics, anomaly checks,
registry transitions and stale-model flagging; Phase 7 notification scoping, preferences,
watch alerts, rate limits, email no-provider semantics, outbox queue/send/failure/backoff and
the admin operations summary; Phase 8 adds browser E2E for landing/sign-in, notification
center, watch round-trip, admin operations/email state, model lineage, map/explorer/complaints
routes, 404 and the mobile drawer with no horizontal overflow. Earlier browser smoke tests
(2026-11-22) also covered admin CRUD, on-demand predictions, map markers and the citizen
dashboard against live API data.

## 3. Dataset and model facts

- 520 facilities, 25 states, 77 districts, 10 categories.
- 92,448 operational records, 1,942 maintenance records, 6,081 complaints.
- Date range 2026-05-25 → 2026-11-20; synthetic ratio 100% (`is_synthetic = true`).
- 81,650 feature rows; chronological split 61,637 / 16,416 with a 7-day purge.
- Availability ROC-AUC 0.6944 (calibrated Logistic Regression, ECE 0.0321).
- Failure-risk ROC-AUC 0.8626 (calibrated Logistic Regression, ECE 0.0558).
- The availability result is modest and is reported as measured, not inflated.
- Served bundle `backend/app/ml/models/model_bundle.joblib` (~38 MB) is committed so the API
  starts without retraining; generated data and candidate bundles are git-ignored.

## 4. Configuration prepared

### Render (`render.yaml`)

- Python web service, root `backend`, free plan, health check `/health`, `autoDeploy: true`.
- Start command runs `python -m alembic upgrade head` before `uvicorn`, so schema migrations are
  applied on every deploy.
- `ENVIRONMENT=production`, generated `SECRET_KEY`, `TRUST_PROXY_HEADERS=true` (Render
  terminates TLS), `ENABLE_API_DOCS=false`, `SEED_ON_STARTUP=true`, `EMAIL_PROVIDER=none`.
- Secrets left unsynced for the owner to provide: `DATABASE_URL`, `CORS_ORIGINS`, `ADMIN_EMAIL`,
  `ADMIN_PASSWORD`, `APP_PUBLIC_URL`.
- Attachments default to local disk. **Render's filesystem is ephemeral**: configure
  `STORAGE_BACKEND=s3` and `STORAGE_S3_*` for durable storage, or accept that uploaded photos
  disappear on redeploy. A persistent Render disk requires a paid plan and was not created.

### Vercel (`frontend/vercel.json`)

- Vite framework, `npm run build`, output `dist`, SPA rewrite to `index.html`.
- Security headers: `X-Content-Type-Options`, `X-Frame-Options: DENY`,
  `Referrer-Policy: strict-origin-when-cross-origin`.
- Required project setting: `VITE_API_BASE_URL=https://<render-service>.onrender.com` (no
  trailing slash). This is baked in at build time; changing the API URL requires a rebuild.

### Environment variable checklist

| Variable | Where | Required | Notes |
| --- | --- | --- | --- |
| `ENVIRONMENT` | Render | yes | Set by blueprint to `production` |
| `DATABASE_URL` | Render | yes | Neon pooled URL with `?sslmode=require`; SQLite is rejected in production |
| `SECRET_KEY` | Render | yes | Generated by blueprint; unique ≥32 chars |
| `CORS_ORIGINS` | Render | yes | Exact Vercel origin, no wildcard, no trailing slash |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Render | yes | Password ≥12 chars and not a known default; production refuses weak values |
| `APP_PUBLIC_URL` | Render | recommended | Frontend origin used in notification email links |
| `TRUST_PROXY_HEADERS` | Render | yes behind Render | Set `true` so client IPs come from `X-Forwarded-For` |
| `ENABLE_API_DOCS` | Render | recommended | `false` to hide `/docs`, `/redoc`, `/openapi.json` |
| `RATE_LIMIT_ENABLED` | Render | leave on | Production refuses to boot with it off |
| `STORAGE_BACKEND` + `STORAGE_S3_*` | Render | for durable uploads | `s3` needs a bucket; credentials stay server-side |
| `EMAIL_PROVIDER` + `SMTP_*` | Render | optional | `smtp` requires host and from-address; `none` queues nothing |
| `GEOCODING_USER_AGENT` | Render | recommended | Replace the academic default with a contactable identifier |
| `SEED_ON_STARTUP` | Render | optional | `true` loads the synthetic dataset once into an empty database |
| `VITE_API_BASE_URL` | Vercel | yes | Deployed API origin |
| `VITE_MAP_TILE_URL` / attribution / label | Vercel | optional | Only when changing the default OpenStreetMap tiles |

No secret values are committed. `.env` files are git-ignored; `.env.example` contains
placeholders only.

## 5. Deployment procedure (requires explicit authorization)

1. **GitHub** — review the staged file list, commit locally and push a repository. Push has
   **not** been performed.
2. **Neon** — create a project/database, copy the pooled connection string and append
   `?sslmode=require`. Keep it only in Render's environment settings.
3. **Render** — create the web service from `render.yaml`; provide the unsynced variables.
   The start command applies migrations, then the app seeds on first boot when enabled and
   generates prediction snapshots.
4. **Vercel** — import the repository with root `frontend`, set `VITE_API_BASE_URL`, deploy.
5. **CORS** — set `CORS_ORIGINS` to the final Vercel origin and redeploy the API if the origin
   changes. Localhost regexes are development support only.

## 6. Post-deployment verification checklist

Run these against the real URLs and record results before calling the deployment successful:

1. `GET https://<render-service>.onrender.com/health` → `status: healthy`, database
   `connected`, models `loaded` with version `sevatrack-20261122-164332`.
2. `GET /` → application name, version and disclaimer.
3. `/docs`, `/redoc`, `/openapi.json` → `404` (docs disabled).
4. Sign in as the administrator; confirm the seeded admin password is the one set in Render.
5. Refresh-token rotation: sign in, wait for a refresh, confirm the old refresh token is
   rejected; log out and confirm protected calls fail.
6. Facility list, detail, map and analytics render live API data; synthetic badges visible.
7. CORS: browser preflight from the Vercel origin succeeds; a request from an unlisted origin
   is rejected.
8. Notifications: submit a complaint as a citizen and confirm the admin feed and operations
   summary update.
9. Uploads: if S3 is configured, upload and re-read a facility photo across a redeploy; if
   local storage is used, confirm the documented ephemerality is acceptable.
10. Email: with `EMAIL_PROVIDER=none`, the admin panel reports "No provider" and the queue
    buttons stay disabled. With SMTP configured, send one message and confirm delivery.

## 7. Operations, security and durability

- **Logging** — structured console logging via `app.core.logging`; unhandled errors are logged
  server-side and returned as a generic `500` body without internals. Render captures logs;
  forwarding to an external aggregator is not configured.
- **Health checks** — `/health` is the Render health check and also reports database and model
  state. It returns `degraded` rather than failing when the model bundle is missing.
- **Error handling** — domain errors return `{detail}` with correct status codes; validation
  errors add an `errors` array; rate limits return `429` with `Retry-After`.
- **Transport and headers** — TLS terminates at Render/Vercel. Vercel sets
  `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy`. File responses set
  `X-Content-Type-Options: nosniff`.
- **Authentication storage** — access and refresh tokens are held in browser storage and sent
  as `Authorization: Bearer`, not cookies. There is therefore no CSRF cookie surface, but XSS
  prevention depends on the frontend; no third-party scripts are loaded.
- **Rate limits and lockouts** — database-backed per-user notification limits; API, auth,
  complaint and geocoding limiters are in-process, so a multi-instance deployment needs a
  shared store such as Redis.
- **Backups** — Neon provides managed backups/point-in-time restore depending on plan; no
  backup automation or restore drill was performed from this workspace. Uploaded files are
  covered only if S3 versioning/backup is enabled. A local SQLite copy is not a production
  backup strategy.
- **Model artifacts** — the bundle is versioned and served from the repository; retraining and
  registry promotion are administrator actions, not part of deploy.

## 8. Known limitations and risks

- Availability prediction quality is modest (ROC-AUC ≈ 0.69); the failure model is stronger.
- Synthetic data only; outputs must never be presented as real government information.
- Render's free instance sleeps after inactivity, so first requests are slow; startup with
  seeded data and prediction generation takes time and memory.
- Local attachment storage is lost on redeploy; S3 is required for durability.
- No background worker: email outbox processing and prediction refresh are administrator
  triggered. Keep the Render service warm if automatic processing is later added.
- Auth verification/reset tokens are not emailed; SMTP covers notification messages only.
- `alembic check` on SQLite reports the intentional missing `verified_by` foreign key; a
  PostgreSQL deployment receives it from migration `0002`.
- CORS must list the exact deployed frontend origin; a wildcard is rejected at startup.
- No production secrets exist in this repository, and none were transmitted to external
  services.

## 9. What remains — requires explicit authorization

1. Push to GitHub (not performed).
2. Create the Neon database and provide `DATABASE_URL` (no paid resources were created).
3. Create the Render service from the blueprint and set the secret variables.
4. Deploy the frontend to Vercel and set `VITE_API_BASE_URL`.
5. Run the post-deployment checklist against the real URLs and update this report with measured
   results.

Authorization is required before creating paid resources, connecting external accounts,
publishing a public repository, performing destructive database operations, or committing any
production database URL.

## 10. Instructions for future updates

1. After the first authorized push, confirm the three CI jobs pass on GitHub; the workflow is
   committed but has not run there.
2. Apply schema changes with new Alembic revisions (`alembic revision --autogenerate` and
   review the diff); never edit an applied migration. Render applies them on deploy.
3. To change the frontend's API origin, update `VITE_API_BASE_URL` in Vercel and rebuild.
4. To enable notification email, set `EMAIL_PROVIDER=smtp`, `SMTP_*` and `APP_PUBLIC_URL`;
   process the outbox from the admin console or schedule
   `POST /api/v1/admin/notifications/email/process`. Auth verification/reset tokens are still
   not emailed.
5. To enable durable uploads, set `STORAGE_BACKEND=s3` and `STORAGE_S3_*`; verify a photo
   survives a redeploy.
6. Retrain with `python ml/generate_dataset.py` and `python ml/train.py`, then register and
   activate the candidate through the administrator API or UI.
7. Re-run the local suites and the post-deployment checklist in section 6 after every change.
