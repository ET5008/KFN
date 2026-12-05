# Lane C brief: backend API

**You own:** `backend/api/` (models, serializers, views, services, urls, tests, `seed_demo`).
**Goal:** replace the three stub endpoints with real ones, matching `contracts/*.json` exactly,
and make `seed_demo` create a demo history.

## Context

- Models are in place: `Person`, `Round(k)`, `Group(round, index)`, `GroupMember(group, round, person)`.
  Migration `0001_initial` exists. If you change models, add a new migration with `makemigrations`.
- `services.history_from_db()` and `w_from_db()` already derive history and `w` from confirmed rows.
- People and preview are done. Preview calls `grouping.group_round` (lane A's placeholder for now;
  your code must not depend on which groups it returns, only that they're valid).
- Stubs return `contracts/round.json`, `rounds.json`, `graph.json` with an `X-KFN-Stub` header.
- `tests/test_contract_shapes.py` checks every response has the same keys and types as the
  contract. Keep it passing; it's how lane D stays safe.

## Tasks, in order

1. Run `pytest api`. Everything should pass.
2. **Confirm validation** (`ConfirmSerializer.validate`): reject (400) unless every id is unique,
   all ids are known and active, and `sorted(len(g) for g in groups) == sorted(group_sizes(n, k))`
   where n = total people. Use `grouping.group_sizes`; don't reimplement it.
3. **Confirm** (`confirm_round`): in one transaction create `Round(k=...)`, a `Group` per list with
   `index` = its position, and `GroupMember` rows. Return 201 with the saved round in the shape of
   `contracts/round.json` (groups as lists of `{id, name}`, in the order given).
4. **Rounds** (`list_rounds`): confirmed rounds, newest first, same shape. Avoid N+1 queries
   (`prefetch_related`).
5. **Graph** (`graph`): `nodes` = active people plus anyone who appears in an edge (with `active`);
   `edges` = every pair with w > 0 from `w_from_db()`, sorted by (a, b), with a < b;
   `latest_round_groups` = id lists from the latest confirmed round; `latest_round_id` or null.
6. Delete the `_stub` helper and `X-KFN-Stub` header once nothing uses them.
7. **seed_demo:** after creating 16 people, confirm 3 rounds with k = 3 using `group_round`
   (seed 0, 1, 2) and the same code path as the confirm view (factor out a `save_round(k, groups)`
   function in `services.py`).
8. **Behaviour tests** (new file `tests/test_api_behaviour.py`): confirm saves and rounds lists it;
   confirm rejects wrong sizes, duplicates, unknown and inactive people; graph counts w correctly
   after two rounds (use `contracts/confirm_request.json` style data); preview after confirmed rounds
   returns valid groups; seed_demo creates 3 rounds.

## Done when

- `pytest api` passes, including the contract shape tests and your new behaviour tests.
- No endpoint returns a stub. `python manage.py seed_demo --reset && python manage.py runserver`
  shows real history in the UI.

## Don't

- Don't edit `contracts/`. If the contract is wrong, write the change you need in your status note.
- Don't import from `backend/lakebase/` or assume Postgres; tests run on SQLite.
