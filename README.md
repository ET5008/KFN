# KFN: K Furthest Neighbors

KNN finds the people most like you. KFN finds the ones you haven't met. Each round it splits a
group into small groups of size k made of the people who have met each other least, and it runs
as a Databricks App. Full spec: [SPEC.md](SPEC.md). Built on pair-y v1.

## Who owns what

Each lane works only in its own folders. Anything shared (contracts, `api.ts` types, settings) is
changed only after the owners agree.

| Lane | Owner | Folders you own | Runs alone with |
| --- | --- | --- | --- |
| A. Grouping algorithm | TBD | `backend/grouping/` | `pytest grouping` (no Django, no DB) |
| B. Databricks platform | TBD | `databricks/`, `backend/lakebase/`, `backend/config/spa.py`, the DB block in `backend/config/settings.py` | a hello-world App deploy; `sh databricks/build_app.sh` |
| C. Backend API | TBD | `backend/api/` | `pytest api` on SQLite; `runserver` |
| D. Frontend, demo, pitch | TBD | `frontend/` | `VITE_MOCK=true npm run dev` (no backend) |
| Shared, change by agreement | all | `contracts/`, `SPEC.md`, this README | |

**Using an agent for a lane?** Paste the kickoff prompt from [lanes/README.md](lanes/README.md). Shared agent rules: [CLAUDE.md](CLAUDE.md) (same as `AGENTS.md`).

## The seams between lanes

```
contracts/*.json  <- example request/response for every endpoint (SPEC.md section 5)
     |                 D mocks from them; C's tests check real responses keep their shape
     v
frontend (D) --HTTP /api--> backend/api (C) --calls--> backend/grouping (A)
                                 |
                       Django ORM -> SQLite locally, Lakebase on Databricks (B)
```

- **A to C:** `from grouping import group_round, group_sizes, derive_w, group_cost`. Signatures are
  in `backend/grouping/core.py`. `group_round` is a placeholder (shuffle and chunk) today, so C and D
  get valid groups now. A swaps in the real solver without changing the signature.
- **C to D:** the JSON in `contracts/`. `confirm`, `rounds` and `graph` are stubs that return
  those files (with an `X-KFN-Stub` header) until C replaces them. `people` and `preview` already work.
- **B to everyone:** `KFN_DB=lakebase` switches the database. Nothing else in the code knows it's on Databricks.

Search for `TODO(lane A)`, `TODO(lane B)` and so on to find your starting points.

## Status of the boilerplate

| Piece | State |
| --- | --- |
| `group_sizes`, `derive_w`, cost helpers, brute-force checker | done, tested |
| `group_round` | placeholder; quality tests marked xfail until lane A lands |
| Models, migration, people API, preview API | done |
| confirm, rounds, graph API | stubs returning `contracts/` |
| Lakebase DB backend, SPA serving, App files | written, **not yet run on Databricks** |
| Frontend: k selector, group preview, history, graph and heatmap for groups | working against contracts |
| `seed_demo` | adds 16 people; rounds are a lane C TODO |

## Local setup

Requires Python 3.11+ and Node 20+.

```bash
# Backend (lanes A, B, C)
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt        # macOS/Linux: .venv/bin/pip
.venv/Scripts/python -m pytest                       # all backend tests
.venv/Scripts/python -m pytest grouping              # lane A only
.venv/Scripts/python -m pytest api                   # lane C only
.venv/Scripts/python manage.py migrate
.venv/Scripts/python manage.py seed_demo
.venv/Scripts/python manage.py runserver             # API on :8000

# Frontend (lane D), second terminal
cd frontend
npm install
npm run dev                                          # UI on :5173, /api proxied to :8000
# or, with no backend at all (Windows PowerShell: $env:VITE_MOCK="true"; npm run dev)
VITE_MOCK=true npm run dev
npx vitest run                                       # frontend tests
```

## Deploy to Databricks

See [databricks/README.md](databricks/README.md) (lane B).

## Rules for working in parallel

- One branch per lane: `lane-a-grouping`, `lane-b-databricks`, `lane-c-api`, `lane-d-frontend`.
  Merge into `main` at the 1:30 checkpoint and again before the 2:15 gate.
- Keep `pytest` and `npx vitest run` green on your branch before merging.
- To change a contract: edit `contracts/*.json`, the matching types in `frontend/src/api.ts`, and tell
  the other lanes. C's shape tests and D's tests both read these files, so a mismatch fails fast.
