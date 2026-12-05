# Lane briefs and kickoff prompts

Each lane has a brief an agent (Claude Code, Codex, Cursor or a person) can carry out alone.
Shared rules for all lanes are in `CLAUDE.md` (same text as `AGENTS.md`).

## Kickoff prompts (paste one into the agent, from the repo root)

**Lane A:**
> You are working on lane A (grouping algorithm) of the KFN repo. Read CLAUDE.md, then
> lanes/lane-a-grouping.md, then SPEC.md sections 3 and 5. Work on branch lane-a-grouping. Do the tasks
> in the brief in order, run the tests after each one, commit as you go, and finish by writing
> lanes/STATUS-A.md. Edit only files your lane owns.

**Lane B:**
> You are working on lane B (Databricks platform) of the KFN repo. Read CLAUDE.md, then
> lanes/lane-b-databricks.md, then databricks/README.md and SPEC.md section 4. Work on branch
> lane-b-databricks. First check that `databricks auth login` has been done and you have the Lakebase
> host, endpoint name and App service principal id; if not, ask me for them before deploying. Do the
> tasks in order, commit as you go, and finish by writing lanes/STATUS-B.md. Edit only files your lane owns.

**Lane C:**
> You are working on lane C (backend API) of the KFN repo. Read CLAUDE.md, then lanes/lane-c-api.md,
> then SPEC.md section 5 and contracts/. Work on branch lane-c-api. Do the tasks in the brief in order,
> run `pytest api` after each one, commit as you go, and finish by writing lanes/STATUS-C.md. Edit only
> files your lane owns.

**Lane D:**
> You are working on lane D (frontend) of the KFN repo. Read CLAUDE.md, then lanes/lane-d-frontend.md,
> then SPEC.md sections 5 and 8. Work on branch lane-d-frontend. Do the tasks in the brief in order,
> run `npx tsc && npx vitest run` after each one, commit as you go, and finish by writing
> lanes/STATUS-D.md. Edit only files your lane owns.

## Merging (human)

At the 1:30 checkpoint, merge lane branches into `main` in this order: A, C, D, B. Then run
`pytest` in `backend/` and `npx vitest run` in `frontend/` on `main`. Lanes rebase on `main` and continue.
