# databricks/

Everything needed to run KFN as one Databricks App on Free Edition, with Lakebase (Postgres)
as the database. **Verified Dec 5:** the App serves the UI and `/api/people/` from Lakebase,
and data survives a redeploy.

Live App: https://kfn-7474660439731669.aws.databricksapps.com (needs a Databricks login).

## Files

| File | Purpose |
| --- | --- |
| `app.yaml` | App command and environment (Lakebase host, App service principal, endpoint) |
| `start.sh` | Runs migrations, then gunicorn on `$DATABRICKS_APP_PORT` with access logs on stdout |
| `build_app.sh` | Builds the frontend and assembles `build/app/` for upload |
| `SETUP-GUIDE.md` | First-time setup steps for a person in the Databricks web UI |
| `../backend/lakebase/base.py` | Django DB backend that puts a fresh OAuth token in the password |
| `../backend/config/spa.py` | Django serves `frontend/dist`, so the App has one origin |

## Workspace values (from `databricks apps get kfn` and `databricks postgres list-endpoints`)

| What | Value |
| --- | --- |
| CLI profile | `kfn` |
| App | `kfn`, service principal client id `f5e904a5-11c9-4eee-b89e-39e168c93e85` |
| Lakebase endpoint | `projects/kfn/branches/production/endpoints/primary` |
| Lakebase host | `ep-jolly-hall-d803brf3.database.us-east-2.cloud.databricks.com` |
| Upload folder | `/Workspace/Users/tran.ethan.000@gmail.com/kfn` |

## Redeploy (the commands that worked)

From the repo root in Git Bash. `MSYS_NO_PATHCONV=1` stops Git Bash rewriting `/Workspace/...` into a
Windows path. Use `workspace import-dir`, not `databricks sync`: `sync` skips `build/` because it is
in `.gitignore`, uploads nothing, and the deploy then fails with "no files found".

```bash
export MSYS_NO_PATHCONV=1
sh databricks/build_app.sh
databricks workspace import-dir build/app /Workspace/Users/tran.ethan.000@gmail.com/kfn --overwrite --profile kfn
databricks apps deploy kfn --source-code-path /Workspace/Users/tran.ethan.000@gmail.com/kfn --profile kfn
databricks apps logs kfn --profile kfn     # migrations + gunicorn "Listening at: http://0.0.0.0:8000"
# then check https://kfn-7474660439731669.aws.databricksapps.com/api/health/ -> {"status": "ok", "database": "ok"}
```

Call the API from a terminal (App URLs need a Databricks OAuth token):

```bash
TOK=$(databricks auth token --profile kfn -o json | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl -H "Authorization: Bearer $TOK" https://kfn-7474660439731669.aws.databricksapps.com/api/people/
```

## One-time setup (already done for this workspace)

1. Create the App `kfn` (Compute → Apps → custom app) and the Lakebase project `kfn`: see `SETUP-GUIDE.md`.
2. Create the App's Postgres role:
   ```bash
   databricks postgres create-role projects/kfn/branches/production --role-id <SP_CLIENT_ID> --profile kfn \
     --json '{"spec": {"identity_type": "SERVICE_PRINCIPAL", "postgres_role": "<SP_CLIENT_ID>", "auth_method": "LAKEBASE_OAUTH_V1"}}'
   ```
3. Grant it rights, as your own user (SQL editor, or psycopg with a token from `generate_database_credential`):
   ```sql
   GRANT CONNECT, CREATE ON DATABASE databricks_postgres TO "<SP_CLIENT_ID>";
   GRANT USAGE, CREATE ON SCHEMA public TO "<SP_CLIENT_ID>";
   ```
4. Put the host, client id and endpoint in `app.yaml`.
5. Create the secret scope and key, and attach it to the App (done Dec 5):
   ```bash
   databricks secrets create-scope kfn --profile kfn
   databricks secrets put-secret kfn django-secret-key --string-value "<random 48+ chars>" --profile kfn
   databricks apps update kfn --profile kfn --json '{"name":"kfn","description":"KFN · K Furthest Neighbors",
     "resources":[{"name":"django-secret","secret":{"scope":"kfn","key":"django-secret-key","permission":"READ"}}]}'
   ```

The App runs the migrations, so its service principal owns the tables. Don't run `migrate` against
Lakebase as yourself first, or the App can't change tables you created.

## Facts confirmed on the App runtime

- Port: `DATABRICKS_APP_PORT=8000`. Python 3.11. The App installs `requirements.txt` from the bundle root.
- PATH has a relative `.venv/bin`, so `start.sh` must not `cd` before calling `python` (this crashed the first deploy).
- The App's hostname ends in `.aws.databricksapps.com`, which the `.databricksapps.com` entry in `ALLOWED_HOSTS` matches.
- `DJANGO_SECRET_KEY` lives in secret scope `kfn`, key `django-secret-key`. The App reads it through its
  resource `django-secret` (READ), wired up in `app.yaml` with `valueFrom`. To rotate it:
  `databricks secrets put-secret kfn django-secret-key --string-value "$(python -c 'import secrets;print(secrets.token_urlsafe(48))')" --profile kfn`, then redeploy.

## Free Edition facts (read Dec 5)

- Up to 3 Apps per account. An App stops 24 hours after it was started, updated or redeployed:
  **redeploy on demo day.**
- One Lakebase project per account, with scale-to-zero compute (the first request after idle may be slow).
- Lakebase OAuth tokens expire after one hour; `settings.py` recycles connections after 30 minutes.

Sources: [Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations),
[Lakebase + Apps tutorial](https://docs.databricks.com/aws/en/oltp/projects/tutorial-databricks-apps-autoscaling).

## Backup

If the App stops working, deploy to Render with the pair-y v1 `render.yaml` pattern and point
`DATABASE_URL` at any Postgres.
