# Lane B status: deployed, success check 4 passes
- Live: https://kfn-7474660439731669.aws.databricksapps.com (App `kfn`, Lakebase `projects/kfn/.../primary`).
- Hello world confirmed `DATABRICKS_APP_PORT=8000`, Python 3.11, host suffix `.aws.databricksapps.com`.
- Lakebase role for the App service principal created by CLI; CONNECT/CREATE grants applied by psycopg.
- `app.yaml` filled in. `start.sh` fixed: no `cd` (the App's PATH has a relative `.venv/bin`), and it
  makes a random `DJANGO_SECRET_KEY` because creating a secret scope was not allowed in this session.
- Deploy: migrations ran on Lakebase as the App; `/` 200; `/api/people/` 200.
- Success check 4: POST "Persistence Test" (id 1) → redeploy → still returned by GET. That row is
  still in the live DB (no delete endpoint); PATCH `active:false` to hide it if needed.
- Backend tests (SQLite): `332 passed in 3.93s`.
- `databricks/README.md` rewritten with the working commands (use `workspace import-dir`, not `sync`).
- Left: redeploy on demo day (Free Edition Apps stop after 24 h); redeploy after other lanes merge.
- Cross-lane asks: none.
