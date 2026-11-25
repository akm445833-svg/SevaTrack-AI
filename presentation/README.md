# SevaTrack AI — Final Presentation

An 18-slide, 16:9 academic deck for the B.Tech AIML mini project. The `.pptx` uses native,
editable PowerPoint objects for headings, cards, tables, diagrams and the chart.

- `SevaTrack_AI_Final_Presentation.pptx` — deliverable.
- `generate_presentation.py` — source generator.
- `assets/` — screenshots captured from the running local application with imported OSM data.
- `assets/capture_screenshots.mjs` — credential-safe Playwright capture script.
- `render_slides.py` — optional PowerPoint COM renderer for Windows.
- `render_check/` — 1600×900 PNG renders and contact sheet used for visual QA.

## Slide map

| # | Slide | # | Slide |
|---|-------|---|-------|
| 1 | Title | 10 | Major modules and features |
| 2 | Abstract | 11 | Database design |
| 3 | Introduction | 12 | AI/ML methodology |
| 4 | Problem statement | 13 | Dataset and data processing |
| 5 | Existing system and limitations | 14 | Testing and results |
| 6 | Proposed system | 15 | Screenshots and working demonstration |
| 7 | Project objectives | 16 | Limitations |
| 8 | System architecture | 17 | Future scope |
| 9 | Technology stack | 18 | Conclusion and references |

Slide 14 contains the native model-comparison chart; slides 5, 12, 13 and 14 contain native
tables. All 18 slides include speaker notes.

## Regenerate

From the repository root, using a Python environment with `python-pptx` and `Pillow`:

```bash
python presentation/generate_presentation.py
python presentation/render_slides.py
```

The first command overwrites the PPTX. The second requires Windows, PowerPoint and `pywin32`;
it exports every slide to `render_check/slide_NN.png` at 1600×900. Open the deck in PowerPoint
once before presenting.

## Verified facts used

| Content | Evidence |
|---|---|
| Synthetic training counts, date range and fingerprint | `ml/data/raw/metadata.json` |
| Model metrics and candidate comparison | `backend/app/ml/models/model_metrics.json` |
| Real OSM facilities, transport projections and eight-city coverage | `backend/scripts/osm-verification.json` |
| Library and framework versions | `backend/requirements.txt`, `frontend/package.json` |
| 204 backend, 77 frontend and 11 Playwright tests | Executed local verification, 24–25 November 2026 |
| Production build | `tsc -b && vite build` succeeded; Vite reports a 518 kB main-chunk warning |
| 41 application tables and migrations `0001`–`0013` | Models, Alembic versions and fresh SQLite rehearsal |
| Deployment status | `render.yaml`, `docs/DEPLOYMENT.md`, `RELEASE_REPORT.md` |

The deck separates two data layers:

- **ML demonstration:** 520 synthetic facilities and 92,448 synthetic operational records.
  Availability ROC-AUC is 0.694 and failure-risk ROC-AUC is 0.863.
- **Real directory data:** 5,362 OpenStreetMap facilities and 2,340 transport projections across
  Bengaluru, Chennai, Delhi, Hyderabad, Kolkata, Lucknow, Mumbai and Pune. Imported records are
  `open_data` and `unverified`, carry ODbL attribution, and receive no prediction without
  operational history.

The current release is locally verified but is **not claimed live**. Render automatically runs
Alembic on deployment, so production rollout remains gated on explicit approval for migrations
`0009`–`0013`, backup verification and an isolated PostgreSQL rehearsal.

## Re-capture screenshots

Start the backend with the intended local database and the frontend dev server, then run:

```bash
node presentation/assets/capture_screenshots.mjs
```

Set `CAPTURE_BASE_URL` if the frontend is not at `http://127.0.0.1:5173`. Supply
`CAPTURE_ADMIN_EMAIL` and `CAPTURE_ADMIN_PASSWORD` at run time; the script has no fallback
credentials and never writes them to disk. It captures 13 screenshots, including the assistant,
healthcare, transport and source-administration pages. Do not use production credentials.

## Scope

The generation and capture scripts touch only `presentation/`. They do not modify application
code, configuration, databases or migrations.
