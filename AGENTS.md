# KFN: instructions for coding agents

KFN (K Furthest Neighbors) splits a group into groups of size k made of people who have met
least, and runs in production as a Databricks App with Lakebase. Design: `SPEC.md`.
Setup and layout: `README.md`. Deploy: `databricks/README.md`.

## Rules

- **Keep the interfaces.** The function signatures in `backend/grouping/__init__.py` and the JSON
  shapes in `contracts/` are what the API and the frontend build on. To change an API shape, change
  `contracts/*.json` and the types in `frontend/src/api.ts` together.
- **`backend/grouping/` stays pure Python.** Never import Django there.
- **Never weaken a test to make it pass.** Don't delete, skip or loosen an existing test.
- **Work on a branch** and keep the tests green before merging to `main`. Don't push to `main`
  or deploy unless a human asks.
- **Production data is real.** Don't write to the live App's API or database to test something;
  use local SQLite. Don't run `migrate` against Lakebase as yourself: the App's service principal
  must own the tables (it runs migrations at start).
- **No new dependencies** without a human agreeing. Never commit secrets, tokens or `.env` files.
  The Django secret key lives in the Databricks secret scope `kfn`.
- **Windows laptops:** the venv lives at `backend/.venv/Scripts/python`. Use forward slashes in commands.

## Commands

```bash
cd backend && .venv/Scripts/python -m pytest              # whole backend (grouping + api)
cd backend && .venv/Scripts/python manage.py check
cd frontend && npx tsc && npx vitest run                  # frontend
sh databricks/build_app.sh                                # build the App bundle (from repo root)
sh databricks/deploy.sh                                   # deploy to production (only when a human asks)
```
