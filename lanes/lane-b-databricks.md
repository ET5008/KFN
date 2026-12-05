# Lane B brief: Databricks platform

**You own:** `databricks/`, `backend/lakebase/`, `backend/config/spa.py`, and the `DATABASES` /
`ALLOWED_HOSTS` blocks in `backend/config/settings.py`.
**Goal:** the KFN app runs as one Databricks App on Free Edition with Lakebase as its database,
and data survives a redeploy (success check 4).

## Context

- `databricks/README.md` has the deploy steps, the files, and the Free Edition limits with sources.
- `KFN_DB=lakebase` makes Django use `backend/lakebase/base.py`: the Postgres backend with a fresh
  OAuth token (`WorkspaceClient().postgres.generate_database_credential(endpoint=...)`) as the
  password on every new connection. Tokens last one hour; `CONN_MAX_AGE` is 1800 s.
- `backend/config/spa.py` serves `frontend/dist` so the App is one origin.
- `sh databricks/build_app.sh` builds the frontend and assembles `build/app/` to upload.
- None of this has been run on a real workspace. Every `TODO(lane B)` and VERIFY is yours.

## What needs a human

An agent can't create the workspace login. A human must, before you start:
1. Install the Databricks CLI and run `databricks auth login` against the Free Edition workspace.
2. Create the Lakebase project and the App in the UI if the CLI can't (Free Edition: 1 Lakebase
   project, 3 Apps). Tell you the Lakebase host, endpoint name and the App's service principal client id.
If any of this is missing, do task 1 only, then stop and list exactly what you need in your status note.

## Tasks, in order

1. **Hello world first.** Deploy a minimal App (only `app.yaml`, `start.sh` printing a page) to
   confirm: the start command works, the port variable name (`DATABRICKS_APP_PORT`?), and the App's
   hostname suffix. Fix `start.sh` and `ALLOWED_HOSTS` from what you see.
2. Fill in `databricks/app.yaml` (Lakebase host, endpoint, service principal client id). Prefer an
   App secret or resource binding for `DJANGO_SECRET_KEY` if the UI offers one; otherwise a random value.
3. In the Lakebase SQL editor, create the Postgres role for the App's service principal and grant it
   rights on the database (Lakebase + Apps tutorial linked in `databricks/README.md`).
4. Optional local check: `KFN_DB=lakebase` plus the `PG*` and `ENDPOINT_NAME` variables with
   `PGUSER` = your Databricks email, then `python manage.py migrate` from `backend/`.
5. `sh databricks/build_app.sh`, upload `build/app/`, deploy. Open the App URL.
6. Success check 4: add a person, preview, confirm (or just add people while confirm is still a
   stub), redeploy, and confirm the data is still there.
7. Write the exact commands that worked into `databricks/README.md`, replacing the VERIFY steps.

## Done when

- The App URL serves the KFN UI and `/api/people/` returns data from Lakebase.
- Data survives a redeploy.
- `databricks/README.md` lists the working commands; `pytest` in `backend/` still passes on SQLite.

## Backup

If the App isn't working by the 2:00 mark, say so in your status note and deploy to Render
(see pair-y v1 `render.yaml`) so the demo has a URL. Don't spend the gate time debugging Databricks.
