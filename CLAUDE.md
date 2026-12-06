# KFN: instructions for coding agents

KFN (K Furthest Neighbors) splits a group into groups of size k made of people who have met
least, and runs in production on Render with a Supabase Postgres database. Design: `SPEC.md`.
Setup and layout: `README.md`. Deploy: `deploy/README.md`.

## Rules

- **Keep the interfaces.** The function signatures in `backend/grouping/__init__.py` and the JSON
  shapes in `contracts/` are what the API and the frontend build on. To change an API shape, change
  `contracts/*.json` and the types in `frontend/src/api.ts` together.
- **`backend/grouping/` stays pure Python.** Never import Django there.
- **Never weaken a test to make it pass.** Don't delete, skip or loosen an existing test.
- **Work on a branch** and keep the tests green before merging to `main`. Don't push to `main`
  or deploy unless a human asks: Render deploys `main` automatically once CI passes.
- **Production data is real.** Don't write to the live app's API or the Supabase database to test
  something; use local SQLite. Don't run `migrate` against Supabase yourself: the web service runs
  migrations at start (`deploy/start.sh`).
- **No new dependencies** without a human agreeing. Never commit secrets, tokens or `.env` files.
  Production secrets (`DJANGO_SECRET_KEY`, `DATABASE_URL`, `KFN_ACCESS_PASSWORD`) live only in the
  Render dashboard; `.env.example` lists every variable with placeholders.
- **Windows laptops:** the venv lives at `backend/.venv/Scripts/python`. Use forward slashes in commands.

## Commands

```bash
cd backend && .venv/Scripts/python -m pytest              # whole backend (grouping + api)
cd backend && .venv/Scripts/python manage.py check
cd frontend && npx tsc && npx vitest run                  # frontend
# Deploy: merge to main (Render deploys after CI passes), only when a human asks.
```
