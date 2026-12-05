# Lane C Status

- Done: implemented confirm validation for uniqueness, known/active people, and group sizes.
- Done: confirm saves Round, Groups, and GroupMembers atomically; list rounds is prefetched and newest first.
- Done: graph returns active/edge nodes, positive sorted edges, and latest confirmed round.
- Done: removed round/rounds/graph stub responses and headers.
- Done: factored save_round into api services and updated seed_demo to create 3 k=3 rounds.
- Done: added confirm, rejection, graph, preview, and seed behavior tests.
- Validation: `backend/.venv/Scripts/python -m pytest api` - 14 passed.
- Validation: `backend/.venv/Scripts/python -m pytest` - 327 passed, 2 xfailed.
- Validation: `backend/.venv/Scripts/python manage.py check` - no issues.
- Validation: SQLite migrate plus `seed_demo --reset` - 16 people and 3 rounds created.
- Left: run UI/server smoke check; no Lane C code gaps remaining.
