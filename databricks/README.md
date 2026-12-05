# databricks/ (lane B)

Everything needed to run KFN as one Databricks App on Free Edition, with Lakebase (Postgres)
as the database. Nothing here is verified on a real workspace yet: lane B's first job
(0:15 to 1:00) is a hello-world deploy to confirm the steps below.

## Files

| File | Purpose |
| --- | --- |
| `app.yaml` | App command and environment (Lakebase connection details are TODO) |
| `start.sh` | Runs migrations, then gunicorn on the App's port |
| `build_app.sh` | Builds the frontend and assembles `build/app/` for upload |
| `../backend/lakebase/base.py` | Django DB backend that puts a fresh OAuth token in the password |
| `../backend/config/spa.py` | Django serves `frontend/dist`, so the App has one origin |

## Steps (VERIFY each one)

1. In the workspace, create the Lakebase project (Free Edition allows one) and note its host and
   endpoint name (`projects/.../branches/.../endpoints/...`).
2. Create the App in the UI (Compute → Apps) so it gets a service principal. Note its client id.
3. In the Lakebase SQL editor, create a Postgres role for that service principal with OAuth
   authentication, and grant it rights on the database (see the tutorial below).
4. Fill in the TODO values in `app.yaml`.
5. `sh databricks/build_app.sh` from the repo root.
6. Upload and deploy, for example with the Databricks CLI:
   `databricks sync build/app /Workspace/Users/<you>/kfn` then
   `databricks apps deploy <app-name> --source-code-path /Workspace/Users/<you>/kfn`.
7. Success check 4: add a person, preview, confirm, redeploy, and check the data is still there.

Local test against Lakebase (optional): set `KFN_DB=lakebase` and the `PG*` and `ENDPOINT_NAME`
variables in your shell, with `PGUSER` set to your Databricks email, after `databricks auth login`.

## Free Edition facts (read Dec 5)

- Up to 3 Apps per account. An App stops 24 hours after it was started, updated or redeployed:
  **redeploy on demo day.**
- One Lakebase project per account, with scale-to-zero compute (the first request after idle may be slow).
- Lakebase OAuth tokens expire after one hour; `settings.py` recycles connections after 30 minutes.

Sources: [Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations),
[Lakebase + Apps tutorial](https://docs.databricks.com/aws/en/oltp/projects/tutorial-databricks-apps-autoscaling).

## Backup

If the App isn't working at the 2:15 gate, deploy to Render with the pair-y v1 `render.yaml`
pattern and point `DATABASE_URL` at any Postgres.
