# deploy/

KFN runs in production as one **Render** web service. Django serves the API and the built React app
from a single origin, and the data lives in a **Supabase** Postgres database. A shared password guards
the whole site.

| File | Purpose |
| --- | --- |
| `../render.yaml` | Render Blueprint: build and start commands, health check, environment variable names |
| `start.sh` | Runs `migrate`, then gunicorn on `$PORT` (plus the opt-in Slack worker, see `SLACK.md`) |
| `../.env.example` | Every environment variable, with placeholders |
| `../backend/config/access.py` | Shared-password gate (HTTP Basic, any username) |
| `../backend/config/spa.py` | Django serves `frontend/dist` |

## How a deploy happens

1. Merge to `main`, only when a human decides to ship.
2. GitHub Actions CI runs (`.github/workflows/ci.yml`): backend tests on SQLite and Postgres 15,
   `check --deploy`, then the frontend type check, tests and build.
3. Once CI passes, Render builds (`npm ci && npm run build` in `frontend/`, then
   `pip install -r backend/requirements.txt`) and starts the service with `sh deploy/start.sh`.
4. `start.sh` runs migrations against Supabase, then starts gunicorn. Render switches traffic over
   once `/api/health/` returns 200.

To redeploy without a new commit, use **Manual Deploy** in the Render dashboard. To roll back, use
**Rollback** on an earlier deploy in the dashboard. A migration that has already run is not undone, so
roll back the schema with a new migration.

## One-time setup

### 1. Supabase

1. Create a project and save the database password in a password manager.
2. **Turn off the Data API:** Project Settings → Data API, or remove `public` from the exposed schemas.
   Django's tables have no row-level security, so with the Data API on, anyone holding the project's
   anon key could read and write them over HTTP. KFN only connects with `DATABASE_URL`.
3. Click **Connect** and copy the **Session pooler** URI. Add `?sslmode=require` to the end:
   ```
   postgresql://postgres.<project-ref>:<db-password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
   ```
   - Use the session pooler, not the direct host: on the free plan the direct host has IPv6 only, and
     Render can't reach IPv6.
   - Don't use the transaction pooler (port 6543): Django keeps connections open between requests, and
     that pooler doesn't support that.
   - Pick a Supabase region near Render's `oregon` region (for example `us-west-1`), or change
     `region` in `render.yaml` to match.

### 2. Render

1. New → **Blueprint**, then pick this GitHub repository. Render reads `render.yaml`.
2. Fill in the variables marked `sync: false`:
   - `DATABASE_URL`: the Supabase URI from step 1.
   - `KFN_ACCESS_PASSWORD`: a long random password; share it only with organizers. Generate one with
     `python -c "import secrets; print(secrets.token_urlsafe(24))"`.
   - `KFN_SLACK_WORKER_KEY`: leave it empty unless you set up Slack sync (`SLACK.md`).

   Render generates `DJANGO_SECRET_KEY` itself.
3. Deploy. The first start creates the tables, and the database starts empty. To load demo data,
   open the Render **Shell** and run `python backend/manage.py seed_demo`. Do this only on a fresh
   database.
4. Optional custom domain: add it in Render, then set `KFN_PUBLIC_HOST` to the bare hostname.

## Operations

- **Logs:** Render dashboard → Logs. Django logs every 5xx with its traceback, and gunicorn writes access logs.
- **Health:** `curl https://<service>.onrender.com/api/health/` returns `{"status": "ok", "database": "ok"}`
  without a password, or a 503 when the database is unreachable.
- **Calling the API:** `curl -u kfn:$KFN_ACCESS_PASSWORD https://<service>.onrender.com/api/people/`.
  Production data is real, so only read from it.
- **Rotate the access password:** change `KFN_ACCESS_PASSWORD` in Render (the service restarts), then
  tell the organizers. If an external Slack worker runs, update its environment file too.
- **Rotate `DJANGO_SECRET_KEY`:** generate a new value in Render. KFN uses no sessions or signed
  cookies, so nothing breaks.
- **Rotate the database password:** reset it in Supabase, then update `DATABASE_URL` in Render.
- **Backups:** Supabase's free plan has no point-in-time recovery. Take a dump now and then:
  `pg_dump "$DATABASE_URL" > kfn-$(date +%F).sql`, and keep it out of Git.

## Free-plan limits

- **Render:** the service sleeps after 15 minutes without traffic, and the next request takes
  about a minute to wake it. Open the site a minute before a demo.
- **Supabase:** a free project pauses after a week without activity. Restore it from the dashboard.
  Free projects also have small connection limits; two gunicorn workers fit well within them.
