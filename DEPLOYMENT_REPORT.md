# SevaTrack AI — Deployment Report

**Report date:** 2026-11-22
**Model version:** `sevatrack-20261121-1.0`
**Local status:** complete and verified
**Production status:** **not deployed** — external deployment requires the owner's accounts
and explicit authorization (GitHub push, Neon, Render, Vercel). No production URL is reported
because none exists yet.

## 1. What was built

- Full-stack application: FastAPI + SQLAlchemy + Pydantic backend, React 18 + TypeScript +
  Vite frontend, SQLite locally and PostgreSQL (Neon) for production.
- Seven pages: Landing, Login, Register, Citizen Dashboard, Facility Explorer, Facility
  Details, AI Analytics, Administrator Console, plus a full-screen map view and 404.
- Synthetic India-wide dataset with explicit synthetic marking on every record and on the UI.
- ML pipeline comparing Logistic Regression, Random Forest and XGBoost, weighted reliability
  scoring, Isolation Forest anomalies, confidence separate from probability, refusal to
  predict without sufficient history.
- Repository artifacts: `.gitignore`, `.env.example`, `frontend/.env.example`,
  `database/schema.sql`, Alembic environment plus initial migration, `render.yaml`,
  `frontend/vercel.json`, `README.md`.

## 2. Verification evidence (actually executed)

| Check | Command | Result |
| --- | --- | --- |
| Backend test suite | `cd backend && pytest` | **27 passed**, exit code 0 |
| Frontend test suite | `cd frontend && npm test` | **11 passed** in 5 files |
| TypeScript + production build | `cd frontend && npm run build` | success, 5 chunks, 7.7 s |
| Alembic migration | `alembic upgrade head` on a fresh SQLite DB | creates all 6 tables + `alembic_version` |
| Alembic drift check | `alembic check` | “No new upgrade operations detected” |
| API health | `GET /health` | `status=healthy`, database connected, models loaded |
| Browser smoke test | in-app browser against Vite preview/dev + uvicorn | all pages rendered live API data |

Production build output (gzip): `react` 53.7 kB, `charts` 119.4 kB, `maps` 45.2 kB,
`index` 57.1 kB, CSS 12.8 kB.

Browser checks performed:

- Landing page: live 520 facilities, 408 available, 213 high/critical risk, reliability 79.0,
  availability 61.6%, category donut.
- Admin login → `/admin`: 520 facilities, risk table, refresh-all-predictions control.
- Admin facilities: create form submitted → banner + row `#521`; edit renamed → banner;
  operational record `manual-admin-entry` saved; delete with confirmation → related records
  removed. Dataset restored to exactly **520** facilities afterwards.
- Facility detail: map, gauges, charts, on-demand failure prediction (60.5%, High, 7-day
  horizon, contributing factors, 3 stored snapshots).
- Analytics: 8 charts, model metric cards, state table, trend series.
- Map: 520 markers, 8 loaded tiles, prediction-vs-live-status banner.
- Citizen dashboard: stat cards, charts, recent predictions, priority watchlist.

## 3. Dataset and model facts

- 520 facilities, 25 states, 77 districts, 10 categories.
- 92,448 operational records, 1,942 maintenance records, 6,081 complaints.
- Date range 2026-05-25 → 2026-11-20; synthetic ratio 100%.
- 81,650 feature rows; chronological split 61,637 / 16,416 with a 7-day purge.
- Availability ROC-AUC 0.6944 (Logistic Regression); failure-risk ROC-AUC 0.8626.
- The availability result is modest and is reported as measured, not inflated.

## 4. Configuration prepared

- `render.yaml`: Python web service, root `backend`, `uvicorn app.main:app --host 0.0.0.0
  --port $PORT`, health check `/health`, `SEED_ON_STARTUP=true`, generated `SECRET_KEY`,
  secrets left unsynced (`DATABASE_URL`, `CORS_ORIGINS`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`).
- `frontend/vercel.json`: Vite framework, SPA rewrite to `index.html`, basic security headers.
- Alembic environment reads `DATABASE_URL` from application settings; initial revision matches
  the models (verified by `alembic check`).
- The demo administrator hint on the login page is only rendered in development builds, so a
  production bundle does not advertise default credentials.

## 5. What remains — requires explicit authorization

1. **GitHub**: initialize/commit locally and push a repository (push not performed).
2. **Neon**: create the PostgreSQL database and provide `DATABASE_URL` (with `sslmode=require`).
3. **Render**: create the web service from the blueprint; set the four secret variables.
4. **Vercel**: import the repo with root `frontend`; set `VITE_API_BASE_URL` to the Render URL.
5. **Production verification**: re-run the checklist against live URLs and update this report
   with measured results.

Authorization is also required before creating any paid resources, connecting external
accounts, publishing a public repository, performing destructive database operations, or
committing any production database URL.

## 6. Known limitations and risks

- Availability prediction quality is modest (ROC-AUC ≈ 0.69); the failure model is stronger but
  the served Logistic Regression trades recall for precision.
- Synthetic data only; outputs must never be presented as real government information.
- On Render's free tier, startup seeding of ~100k rows plus prediction refresh takes time and
  memory; Neon keeps data durable across restarts. The 43.6 MB model bundle is committed
  because retraining at build time is slower and memory-heavy.
- SQLite is a development fallback only; production must use PostgreSQL.
- CORS must include the exact Vercel origin; localhost regexes are development-only support.
- Default admin credentials must be replaced before deployment.
