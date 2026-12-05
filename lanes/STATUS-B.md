# Lane B status (blocked on workspace access, tasks 2-7 not started)
- Done: branch `lane-b-databricks` merged with `origin/main`; `backend/.venv` created.
- Backend tests (SQLite): `332 passed in 13.64s`.
- `sh databricks/build_app.sh` now builds; fixed it to drop `backend/.venv` (bundle 87 MB -> 868 KB).
- Local smoke test of `build/app` (DEBUG=false, runserver): `/`, client routes and JS assets return 200;
  `/api/people/` returns `[]`. So spa.py + settings work in production mode.
- Task 1 hello-world App written (outside the repo) and ready: echoes port env vars and Host header.
- Not done: no deploy. The Databricks CLI is not installed and no workspace login exists.
- Unverified: `DATABRICKS_APP_PORT`, the `.databricksapps.com` suffix, Lakebase token auth, persistence.
- Needed from a human: CLI installed + `databricks auth login`; App created (name + SP client id);
  Lakebase project (host + `projects/.../branches/.../endpoints/...`); Databricks email.
- Then: hello world -> fill app.yaml -> SP role/grants in Lakebase SQL -> build, sync, deploy ->
  redeploy persistence check -> rewrite databricks/README.md with the working commands.
- Cross-lane asks: none.
