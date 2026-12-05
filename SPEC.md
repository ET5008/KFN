# KFN (K Furthest Neighbors): MVP spec for the hackathon build (3 hours, 4 people)

As of 2026-12-05. By Sapiens hackathon, SF. Builds on Ethan's pair-y v1 ([github.com/ET5008/pair-y](https://github.com/ET5008/pair-y)). Track: TBD (see open questions).

**One line:** KFN is k-nearest-neighbors turned around. Each round it splits a group into small groups of size k made of the people who know each other *least*, and it runs on Databricks.

**Changes from v1, decided by Ethan on Dec 5:**
- The product is renamed KFN.
- The main feature is groups of size k. Pairs are just k = 2.
- Nobody sits out. If the headcount doesn't divide by k, the leftover people form their own smaller group. If exactly one person is left over, they join an existing group.
- The whole app runs on Databricks Free Edition.

**MVP only (Ethan, Dec 5):** roster, choose k, preview / regenerate / confirm groups, history, graph and heatmap, all running on Databricks. Nothing else.

**Kept from v1:** Django + DRF, React + Vite, the roster page, Cytoscape graph and heatmap, and `w` derived from history and never stored. One solver now handles every k, including 2, so the blossom solver and the sit-out cost are no longer used (the code can stay in the repo).

**Success check (proposed, not yet confirmed by Ethan):**
1. **Valid groups.** For every n from 1 to 60 and k from 2 to 6, the group sizes follow the rule in section 3 and everyone present is in exactly one group.
2. **Close to the best answer.** For n = 3 to 9 and k = 2 to 4, on 200 random histories, the solver's cost equals the brute-force best on at least 95% of cases.
3. **Spreads people out.** With 16 people and k = 3, nobody shares a group twice during the first 3 rounds [inferred to be feasible: 3 rounds use 54 of the 120 possible pairs].
4. **Runs on Databricks.** Deployed as a Databricks App on Free Edition: add people, preview, confirm, redeploy the App, and the data is still there.
5. **Fast.** A preview for 50 people with k = 4 returns in under 2 seconds.

---

## 1. Problem and users

- **Organizer:** someone running a team, cohort, lab, club or class of 8 to 60 people who wants everyone to meet everyone over time. They choose who is present this round and the value of k (2 for one-on-ones, 3 to 5 for small-group lunches or study groups), then confirm.
- **Members:** they get told their group. They don't need logins.
- **The gap:** random-grouping tools repeat combinations and forget history. Pairing tools (Donut and similar) mostly do pairs. [VERIFY: whether Donut supports groups and how it chooses them; I have not opened their docs.] KFN chooses groups to maximize how many new people each person meets, keeps track of that across rounds, and shows it on the graph.
- **Pitch line:** "KNN finds the people most like you. KFN finds the ones you haven't met."

## 2. Scope for 3 hours

**In:**
- Roster (v1 page, unchanged)
- Grouping for any k ≥ 2, following the size rule
- A k selector on the round page; group cards in place of pair cards; preview, regenerate, confirm
- History, graph and heatmap updated for groups (two people "met" if they shared a group)
- The whole app on Databricks: one App runs Django and serves the built React app, and data is stored in Lakebase (Postgres)
- `seed_demo` updated for groups

**Later (not in this build):** fair rotation of who lands in the odd-sized group, stats line, drift detection from calendars, reason sentences, calendar invites, a Delta copy of history with a notebook chart, keeping v1 data (the MVP starts from a fresh database).

## 3. How grouping works

**Group sizes.** For n present and size k, let `q, r = divmod(n, k)`:
- If n ≤ k: one group of n.
- If r = 0: q groups of k.
- If r = 1: q − 1 groups of k and one group of k + 1 (the leftover person joins a group).
- If r ≥ 2: q groups of k and one group of r.

Examples: n = 10, k = 3 gives 3, 3, 4. n = 11, k = 3 gives 3, 3, 3, 2. n = 7, k = 2 gives 2, 2, 3.

**History.** `w(i,j)` is the number of confirmed rounds in which i and j were in the same group. It is derived from confirmed group rows, as in v1.

**Cost.**
```
group_cost(G) = sum over pairs {i,j} in G of w(i,j)²
total         = sum of group_cost over all groups
```
Squaring, as in v1, makes a third meeting cost far more than a second.

**Solver.**
Finding the exact best grouping for k ≥ 3 is NP-hard [VERIFY: clique partitioning / "k-partition" hardness reference]. One local search handles every k, including 2:
  1. Fixed group sizes from the rule above.
  2. Greedy start: seat people in a shuffled order, each into the open group where they add the least cost.
  3. Improve: repeatedly try swapping any two people in different groups. Keep any swap that lowers the total cost. Stop when no swap helps.
  4. Repeat from about 30 random starts (seeded) and keep the best. Fall back to fewer starts if n × starts gets slow.
- `seed` works as in v1: "Regenerate" passes a new seed.

**Interface (lane A, `backend/pairing/core.py`, still pure Python):**
```python
group_sizes(n: int, k: int) -> list[int]
derive_w(history) -> Counter                    # w keyed by frozenset pair
group_round(present_ids, history, k: int, seed: int | None = None, restarts: int = 30) -> GroupingResult
# GroupingResult(groups: list[list[id]], total_cost: int)
# history: iterable of {"groups": [[ids]]}  or a precomputed w Counter
```

## 4. Running on Databricks (Free Edition)

What the docs say (read Dec 5):
- Free Edition allows "Up to 3 Databricks Apps per account", which "run for up to 24 hours after being started, updated, or redeployed", then stop. It also gives "One Lakebase project per account, with scale-to-zero compute" and "One SQL warehouse, limited to a 2X-Small cluster size". Outbound internet is "restricted to a limited set of trusted domains." ([Free Edition limitations](https://docs.databricks.com/aws/en/getting-started/free-edition-limitations))
- Apps are written in Python or Node.js ([Databricks Apps](https://docs.databricks.com/aws/en/dev-tools/databricks-apps/)).
- Apps reach Lakebase with OAuth tokens that "expire after one hour". The tutorial makes a new token for each new connection with `databricks-sdk` ≥ 0.81.0 `generate_database_credential()`, and sets `PGHOST`, `PGDATABASE`, `PGUSER`, `PGPORT`, `PGSSLMODE` in `app.yaml` ([Lakebase + Apps tutorial](https://docs.databricks.com/aws/en/oltp/projects/tutorial-databricks-apps-autoscaling)).

**Plan:**
- **One App** runs Django under gunicorn. Django also serves the built React files from `frontend/dist`, so the frontend and API share an origin and CORS goes away. [VERIFY: `app.yaml` `command` can start gunicorn, and the port to bind to, by deploying a hello-world app in the first 30 minutes.]
- **Lakebase is the database.** It's Postgres, so the Django ORM, migrations and v1 models carry over. This replaces my earlier FastAPI idea, which would have meant rewriting the ORM layer.
- **Token handling:** a small custom Django database backend (subclassing the PostgreSQL backend) sets the password to a fresh token in `get_connection_params()`. Set `CONN_MAX_AGE` to at most 30 minutes so no connection outlives its token.
- **Local development** keeps SQLite (no `DATABASE_URL`), so lanes A, C and D never wait on Databricks.
- **Backup:** v1's `render.yaml` still deploys to Render if Databricks deployment fails at the gate.
- **The 24-hour stop:** redeploy the App on the morning of the demo, or it may be stopped on stage.

## 5. Data model and API (lane C)

**Models:** `Person` (unchanged). `Round` gains `k` (int). New `Group` (`round`, `index`) and `GroupMember` (`group`, `person`, unique per round). `Pair` is removed. No data migration: the MVP starts from a fresh database.

**API:**
| Method | Path | Change |
| --- | --- | --- |
| GET/POST/PATCH | `/api/people/` | unchanged |
| POST | `/api/rounds/preview/` | body `{present_ids, k, seed?}` → `{k, groups: [{members: [person], cost, max_w}], total_cost}`. Writes nothing. |
| POST | `/api/rounds/confirm/` | body `{k, groups: [[ids]]}`. Returns 400 unless the groups split the present people and follow the size rule. |
| GET | `/api/rounds/` | rounds with their groups, newest first |
| GET | `/api/graph/` | edges where w > 0 (shared a group), `latest_round_groups` |

## 6. Owner lanes

| Lane | Owner | Builds | Done when |
| --- | --- | --- | --- |
| A. Grouping algorithm | TBD | `group_sizes`, `derive_w`, `group_round` with local search; brute-force tests for small n | Success checks 1, 2, 3 and 5 pass in pytest |
| B. Databricks platform | TBD | Lakebase project and Postgres role for the App; `app.yaml`; custom DB backend with token refresh; Django serving `frontend/dist`; deploy script | Success check 4: data survives a redeploy |
| C. Backend | TBD | Models, fresh migration, preview/confirm/rounds/graph changes, API tests, `seed_demo` for groups | API tests pass on SQLite and on Lakebase |
| D. Frontend, demo, pitch | TBD (best: whoever pitches) | k selector, group cards, History for groups, graph and heatmap from group data; demo script and backup video | Full flow works locally by 1:30 and on the Databricks App by 2:00 |

## 7. Hour-by-hour plan

| Time | A: Algorithm | B: Databricks | C: Backend | D: Frontend |
| --- | --- | --- | --- | --- |
| 0:00 to 0:15 | All: read this spec, agree on sections 3 and 5, pick lanes, clone v1 and run its tests | | | |
| 0:15 to 1:00 | `group_sizes` + tests; greedy start | Hello-world Django App deployed; Lakebase project created; App connects | Models + data migration | k selector and group cards against a mocked preview |
| 1:00 to 1:30 | Swap improvement + restarts; brute-force tests | Token-refresh backend; Django serves `frontend/dist` | Preview/confirm with a stub `group_round` | History and graph from group data |
| **1:30 checkpoint** | Local app: choose k, preview, confirm, see groups on the graph | | | |
| 1:30 to 2:00 | Speed test at n = 50 | Deploy the real app; run migrations against Lakebase | `seed_demo` | Polish |
| 2:00 to 2:15 | All: run success checks 1 to 5 on the deployed App | | | |
| **2:15 gate** | All five pass (or Render backup is live for check 4) | | | |
| 2:15 to 2:45 | If failed: fix only that. If passed: tune restarts | Redeploy check | Bug fixes | Demo script, backup video |
| 2:45 to 3:00 | All: rehearse the live demo and 2-minute pitch | | | |

## 8. Demo (2 minutes)

1. "KNN finds your nearest neighbors. KFN finds your furthest."
2. Open the App on Databricks with 16 seeded people. Set k = 3. Preview: groups of 3, 3, 3, 3, 4.
3. Confirm 3 rounds. The graph fills in with no repeated edges.
4. Change k to 2 for a one-on-one round: same tool, same history.
5. Close on why it matters: people meet those outside their usual circle without anyone planning it.

## 9. Risks

| Risk | Mitigation |
| --- | --- |
| Django won't start as a Databricks App | Hello-world deploy in the first 30 minutes; Render backup |
| Lakebase tokens expire mid-demo | New token per connection; `CONN_MAX_AGE` ≤ 30 min; redeploy before the demo |
| App stopped by the 24-hour limit | Redeploy the morning of the demo |
| Local search misses the best grouping | Brute-force tests; more restarts; it's labeled as near-optimal, not optimal |
| Looks like a plain grouping tool | Lead with the KFN framing and the graph filling in |

## 10. Open questions

- [ ] Is the success check right?
- [ ] Track: Learning and Thinking (meeting people outside your circle exposes you to new ideas), or Diogenes (open)?
- [ ] Who takes each lane, and when does the 3-hour window start?
- [ ] Can the other three clone github.com/ET5008/pair-y?
