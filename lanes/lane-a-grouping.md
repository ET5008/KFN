# Lane A brief: grouping algorithm

**You own:** `backend/grouping/` only. Pure Python. Never import Django here.
**Goal:** replace the placeholder `group_round` in `backend/grouping/core.py` with a solver that
minimizes repeat meetings, and make success checks 1, 2, 3 and 5 from `SPEC.md` pass.

## Context

- `w(i,j)` = number of confirmed rounds in which i and j shared a group (`derive_w`).
- Cost of a group = sum of `w(i,j)²` over every pair inside it. Total = sum over groups.
- Group sizes are fixed by `group_sizes(n, k)` (done, tested). Don't change its rules.
- `bruteforce.best_cost` gives the true optimum for n ≤ 9 (done, verified). Tests use it.
- Lane C calls `group_round(present_ids, w_counter, k, seed=...)` and reads `.groups` and
  `.total_cost`. Keep the signature and `GroupingResult` exactly as they are.

## Tasks, in order

1. Run `pytest grouping`. Expect everything to pass and 2 xfails.
2. **Greedy start.** Shuffle with `random.Random(seed)`. Seat each person into the open group
   (one that still has room, given the sizes) where they add the least cost. Break ties by
   order, so the same seed always gives the same answer.
3. **Swap improvement.** Repeatedly try swapping two people in different groups. Apply any swap
   that lowers the total cost. Stop when a full pass finds no improving swap. Compute the change in
   cost from just the two affected groups, not the whole total, so n = 50 stays fast.
4. **Restarts.** Run steps 2 and 3 `restarts` times with seeds derived from `seed`, and keep the
   lowest total. Ties go to the earliest run.
5. Remove the `xfail` markers in `tests/test_quality.py` once those tests pass.
6. Add tests: same seed gives same groups; a different seed can give a different grouping when
   costs tie; with empty history, cost is 0.

## Done when

- `pytest grouping`: all pass, no xfail left.
- Success check 2: at least 95% exact against brute force (the test prints nothing extra; it asserts).
- Success check 5: n = 50, k = 4 in under 2 s (and ideally under 0.5 s on a laptop).

## Don't

- Don't change `group_sizes`, `bruteforce.py` or the public names in `__init__.py`.
- Don't add dependencies. Standard library only.
- If 95% is out of reach, raise `restarts` or add a second move type (move-and-swap between
  three groups) before touching the tests. Report the measured rate in your status note.
