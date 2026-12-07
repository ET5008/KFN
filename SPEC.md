# KFN (K Furthest Neighbors): product and design spec

Written 2026-12-05 for the first build. Builds on pair-y v1 ([github.com/ET5008/pair-y](https://github.com/ET5008/pair-y)).

**One line:** KFN is k-nearest-neighbors turned around. Each round it splits a group into small groups of size k made of the people who know each other *least*. It runs on Render with a Supabase Postgres database (§4; it ran on Databricks until Dec 5, 2026).

**Changes from v1, decided by Ethan on Dec 5:**
- The product is renamed KFN.
- The main feature is groups of size k. Pairs are just k = 2.
- Nobody sits out. If the headcount doesn't divide by k, the leftover people form their own smaller group. If exactly one person is left over, they join an existing group.
- The whole app runs on Databricks Free Edition. *(Superseded Dec 5, 2026: Render + Supabase, see §4.)*

**MVP only (Ethan, Dec 5):** roster, choose k, preview / regenerate / confirm groups, history, graph and heatmap, all running on Databricks. Nothing else.

**Kept from v1:** Django + DRF, React + Vite, the roster page, Cytoscape graph and heatmap, and `w` derived from history and never stored. One solver now handles every k, including 2, so the blossom solver and the sit-out cost are no longer used (the code can stay in the repo).

**Success checks (all pass on the deployed App, Dec 5):**
1. **Valid groups.** For every n from 1 to 60 and k from 2 to 6, the group sizes follow the rule in section 3 and everyone present is in exactly one group.
2. **Close to the best answer.** For n = 3 to 9 and k = 2 to 4, on 200 random histories, the solver's cost equals the brute-force best on at least 95% of cases.
3. **Spreads people out.** With 16 people and k = 3, nobody shares a group twice during the first 3 rounds [inferred to be feasible: 3 rounds use 54 of the 120 possible pairs].
4. **Survives a redeploy.** Deployed (originally as a Databricks App, now on Render + Supabase): add people, preview, confirm, redeploy, and the data is still there.
5. **Fast.** A preview for 50 people with k = 4 returns in under 2 seconds.

---

## 1. Problem and users

- **Organizer:** someone running a team, cohort, lab, club or class of 8 to 60 people who wants everyone to meet everyone over time. They choose who is present this round and the value of k (2 for one-on-ones, 3 to 5 for small-group lunches or study groups), then confirm.
- **Members:** they get told their group. They don't need logins.
- **The gap:** random-grouping tools repeat combinations and forget history. Pairing tools (Donut and similar) mostly do pairs. [VERIFY: whether Donut supports groups and how it chooses them; I have not opened their docs.] KFN chooses groups to maximize how many new people each person meets, keeps track of that across rounds, and shows it on the graph.
- **Pitch line:** "KNN finds the people most like you. KFN finds the ones you haven't met."

## 2. Scope

**In:**
- Roster (v1 page, unchanged)
- Grouping for any k ≥ 2, following the size rule
- A k selector on the round page; group cards in place of pair cards; preview, regenerate, confirm
- History, graph and heatmap updated for groups (two people "met" if they shared a group)
- The whole app as one web service: Django serves the built React app, and data is stored in Postgres (Supabase; originally Lakebase on Databricks)
- `seed_demo` updated for groups

**Later:** fair rotation of who lands in the odd-sized group, stats line, drift detection from calendars, reason sentences, calendar invites, a Delta copy of history with a notebook chart, keeping v1 data (the MVP starts from a fresh database).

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

**Interface (`backend/grouping/core.py`, pure Python):**
```python
group_sizes(n: int, k: int) -> list[int]
derive_w(history) -> Counter                    # w keyed by frozenset pair
group_round(present_ids, history, k: int, seed: int | None = None, restarts: int = 30) -> GroupingResult
# GroupingResult(groups: list[list[id]], total_cost: int)
# history: iterable of {"groups": [[ids]]}  or a precomputed w Counter
```

## 4. Running in production (Render + Supabase)

**Update, Dec 5, 2026:** production moved off Databricks. The first build ran as a Databricks App with
Lakebase. Lakebase needed a custom database backend that fetched a fresh OAuth token for every connection,
and the App stopped after 24 hours on Free Edition. That code is gone; git history keeps it.

- **One Render web service** runs Django under gunicorn (`deploy/start.sh`, `render.yaml`). Django also
  serves the built React files from `frontend/dist`, so the frontend and API share an origin and need no CORS.
- **Supabase is the database.** It's plain Postgres reached through `DATABASE_URL`: use the session pooler
  with `sslmode=require` (see `.env.example`). The Django ORM and migrations are unchanged, and the service
  runs `migrate` at start.
- **Access:** members still need no logins, but the public URL is behind one shared password
  (`KFN_ACCESS_PASSWORD`, HTTP Basic, `config/access.py`). Previously the Databricks login did this job.
- **Local development** keeps SQLite (no `DATABASE_URL`), so development and tests need no cloud services.
  CI also runs the backend tests on Postgres 15.
- **Deploys:** Render deploys `main` after CI passes. Free plans: the service sleeps after 15 minutes idle,
  so open it a minute before a demo; Supabase pauses a free project after a week without activity.

## 5. Data model and API

**Models:** `Person` (unchanged). `Round` gains `k` (int). New `Group` (`round`, `index`) and `GroupMember` (`group`, `person`, unique per round). `Pair` is removed. No data migration: the MVP starts from a fresh database.

**API:**
| Method | Path | Change |
| --- | --- | --- |
| GET/POST/PATCH | `/api/people/` | unchanged |
| POST | `/api/rounds/preview/` | body `{present_ids, k, seed?}` → `{k, groups: [{members: [person], cost, max_w}], total_cost}`. Writes nothing. |
| POST | `/api/rounds/confirm/` | body `{k, groups: [[ids]]}`. Returns 400 unless the groups split the present people and follow the size rule. |
| GET | `/api/rounds/` | rounds with their groups, newest first |
| GET | `/api/graph/` | edges where w > 0 (shared a group), `latest_round_groups` |

## 6. Demo (2 minutes)

1. "KNN finds your nearest neighbors. KFN finds your furthest."
2. Open the app with 16 seeded people. Set k = 3. Preview: groups of 3, 3, 3, 3, 4.
3. Confirm 3 rounds. The graph fills in with no repeated edges.
4. Change k to 2 for a one-on-one round: same tool, same history.
5. Close on why it matters: people meet those outside their usual circle without anyone planning it.

## 7. Risks

| Risk | Mitigation |
| --- | --- |
| Free Render service asleep at demo time | Open the app a minute before; it wakes on the first request |
| Supabase free project paused after a week idle | Restore it in the Supabase dashboard before the demo |
| Local search misses the best grouping | Brute-force tests; more restarts; it's labeled as near-optimal, not optimal |

## 8. Read-only Slack extension (requested after MVP)

The solver and existing API contracts stay unchanged. `services.w_from_db()` adds one increment
for every unique pair of explicitly identified, mapped people in an accessible picture post,
including thread replies. Multiple images are one encounter. `SlackPost`, `SlackIdentity`, and
`SlackSyncState` persist source metadata, organizer corrections, stable-ID mappings, and resumable
scan state in the same database (Lakebase in production). We still derive weights rather than store them.

Only the authorized workspace's pictures channel is collected. A user OAuth token stays server-side;
the client has a GET-only method allowlist and never joins channels or downloads images. Separate
local test mode forces an ignored SQLite database and rejects production DB configuration.

Round/post equivalence cannot be inferred from participant identity alone. By default, overlapping
pairs from a confirmed round on the post's UTC date are withheld for review. An organizer may mark a
post as separate, link it to a specific round (exclude only that round's pairs), exclude it entirely,
or correct its participants. This conservative heuristic also runs when a round is recorded after
an import. It may hold distinct same-day meetings until reviewed; meetings posted on another date
must be explicitly linked to their round. No algorithm can guarantee semantic deduplication without
that organizer decision. Other pairs in the post continue to count.

The worker schedules 60-second scans independently of browser tabs. Long backfills yield to recent
message polling every 60 seconds. Full history and thread reconciliation detects edits and messages
that disappear; records become unavailable, not erased. Missing content can mean deletion, retention,
or lost visibility. No deletions are inferred from a failed/partial scan. Rate limits and platform
downtime can delay synchronization. See SLACK.md for deployment constraints and API extensions.
| Looks like a plain grouping tool | Lead with the KFN framing and the graph filling in |
