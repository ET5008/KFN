# KFN · K Furthest Neighbors

KNN finds the people most like you. KFN finds the ones you haven't met. Each round it splits a
group into small groups of size k made of the people who have met each other least, remembers
who has met whom, and shows it on a graph and a heatmap. Design: [SPEC.md](SPEC.md).

**Production:** one Render web service (Django serving the API and the built React app) with a
Supabase Postgres database, behind a shared password. Deploy and operations: [deploy/README.md](deploy/README.md).

## How it fits together

```
frontend/ (React + Vite) --HTTP /api--> backend/api/ (Django + DRF) --calls--> backend/grouping/
                                              |
                                  Django ORM -> SQLite locally, Supabase Postgres in production
```

| Folder | What it is |
| --- | --- |
| `backend/grouping/` | The grouping algorithm. Pure Python, no Django. `group_round`, `group_sizes`, `derive_w`, `group_cost`. |
| `backend/api/` | Models, REST API, `seed_demo` command. |
| `backend/config/` | Django settings (all configured by environment variables), the shared-password gate and SPA serving. |
| `frontend/` | The UI: roster, round panel (choose k, preview, regenerate, confirm), history, graph and heatmap. |
| `contracts/` | Example JSON for every endpoint. Frontend mock mode and backend shape tests both read it. |
| `deploy/` | `start.sh` (migrate, then gunicorn) and the deploy guide. |
| `render.yaml` | Render Blueprint: build and start commands, health check, environment. |
| `.env.example` | Every environment variable, with placeholders. Copy to `.env` (git-ignored). |

## API

| Method | Path | |
| --- | --- | --- |
| GET, POST, PATCH | `/api/people/` | Roster. Hide someone with `PATCH {"active": false}`. |
| POST | `/api/rounds/preview/` | `{present_ids, k, seed?}` → proposed groups. Writes nothing. |
| POST | `/api/rounds/confirm/` | `{k, groups: [[ids]]}` → saves the round. |
| GET | `/api/rounds/` | Confirmed rounds, newest first. |
| GET | `/api/graph/` | Who has met whom, and the latest round's groups. |
| GET | `/api/health/` | `200 {"status": "ok"}` when the database answers, else `503`. |

## Local setup

Requires Python 3.11+ and Node 20+.

```bash
# Backend
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt    # macOS/Linux: .venv/bin/pip
.venv/Scripts/python manage.py migrate
.venv/Scripts/python manage.py seed_demo             # 16 demo people and 3 rounds (optional)
.venv/Scripts/python manage.py runserver             # API on :8000

# Frontend, second terminal
cd frontend
npm install
npm run dev                                          # UI on :5173, /api proxied to :8000
VITE_MOCK=true npm run dev                           # or: no backend, answers from contracts/
```

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest         # grouping + API, on SQLite
cd frontend && npx tsc && npx vitest run
```

CI (`.github/workflows/ci.yml`) runs both on every push to `main` and every pull request, with the
backend on both SQLite and Postgres 15 plus `check --deploy`. Keep them green before merging: Render
deploys `main` automatically once CI passes, so merging to `main` is deploying.

To change an API shape, edit `contracts/*.json` and the matching types in `frontend/src/api.ts` together; the backend shape tests and the frontend tests
both read those files.

## Code map

A local, interactive graph of which files import which, plus which files read each contract. It uses
only the Python stdlib and the Cytoscape copy in `frontend/node_modules`, so run `npm install` in
`frontend/` first.

```bash
backend/.venv/Scripts/python tools/codemap/build.py --serve   # http://localhost:8765
```

Leave out `--serve` to just write `tools/codemap/site/index.html`, which you can open directly. This
file is gitignored. Add `--migrations` to include Django migrations.

## Read-only Slack integration

See [SLACK.md](SLACK.md) for hidden-input token configuration, isolated metadata export/replay,
review controls, and direct or external worker setup. Production synchronization is disabled
by default. No new dependencies, Slack writes, bot invitation, image downloads, or AI API are needed.

## Configuration

Settings come from environment variables, documented at the top of
[backend/config/settings.py](backend/config/settings.py) and listed with placeholders in
[.env.example](.env.example). Django does not read `.env` itself; load it into your shell with
`set -a; . ./.env; set +a`. In production (Render dashboard, see `render.yaml`): `DJANGO_DEBUG=false`,
`DJANGO_SECRET_KEY`, `DATABASE_URL` (Supabase session pooler) and `KFN_ACCESS_PASSWORD`.
Logs go to stdout and show in the Render dashboard.
