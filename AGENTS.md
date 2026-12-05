# KFN: instructions for coding agents

KFN (K Furthest Neighbors) splits a group into groups of size k made of people who have met
least, and runs as a Databricks App. Spec: `SPEC.md`. Setup: `README.md`.

## Before you do anything

1. You are working on **one lane**. Your prompt names it. If it doesn't, ask which lane you are on.
2. Read your lane brief in `lanes/` in full, then `SPEC.md` sections 3 and 5.
3. Run your lane's tests once to see the starting state.

| Lane | Brief | Owns |
| --- | --- | --- |
| A, grouping algorithm | `lanes/lane-a-grouping.md` | `backend/grouping/` |
| B, Databricks platform | `lanes/lane-b-databricks.md` | `databricks/`, `backend/lakebase/`, `backend/config/spa.py`, DB block of `backend/config/settings.py` |
| C, backend API | `lanes/lane-c-api.md` | `backend/api/` |
| D, frontend | `lanes/lane-d-frontend.md` | `frontend/` |

## Rules for every lane

- **Edit only files your lane owns.** If you need a change elsewhere, stop and write it in your
  handoff note (below) instead of making it.
- **Shared files are frozen:** `contracts/*.json`, `SPEC.md`, `README.md`, `CLAUDE.md`, `AGENTS.md`,
  `lanes/*`. Never change them without a human saying so.
- **Keep the interfaces.** Function signatures in `backend/grouping/__init__.py` and the JSON shapes
  in `contracts/` are what the other lanes build against.
- **Never weaken a test to make it pass.** Don't delete, skip or loosen an existing test.
  Removing an `xfail` marker once the test really passes is expected.
- **Small commits on your lane branch** (`lane-a-grouping`, `lane-b-databricks`, `lane-c-api`,
  `lane-d-frontend`). Don't push or merge to `main` unless a human asks.
- **No new dependencies** unless your brief allows it. Never commit secrets, tokens or `.env` files.
- **Windows laptops:** the venv lives at `backend/.venv/Scripts/python`. Use forward slashes in commands.
- **Time box:** this is a 3-hour hackathon. If you're stuck on one thing for 20 minutes, write it in
  the handoff note and move to the next task.

## Commands

```bash
cd backend && .venv/Scripts/python -m pytest grouping     # lane A
cd backend && .venv/Scripts/python -m pytest api          # lane C
cd backend && .venv/Scripts/python -m pytest              # whole backend
cd frontend && npx tsc && npx vitest run                  # lane D
sh databricks/build_app.sh                                # lane B (from repo root)
```

## When you finish (or stop)

Write `lanes/STATUS-<lane letter>.md` (the only file outside your folders you may create) with:
what's done, the test results you saw (paste the summary line), what's left, and any change you
need from another lane. Keep it under 20 lines.
