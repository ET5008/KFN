"""KFN grouping core. Owner: lane A. Pure Python: never import Django here.

Contract (SPEC.md section 3), fixed in the first 15 minutes; other lanes depend on it:

    group_sizes(n, k) -> list[int]
    derive_w(history) -> Counter            # w keyed by frozenset({a, b})
    group_round(present_ids, history, k, seed=None, restarts=30) -> GroupingResult

``history`` is either an iterable of confirmed rounds, each ``{"groups": [[ids], ...]}``,
or a precomputed ``w`` Counter from ``derive_w``.

group_round: greedy start (each person seated where they add the least cost) followed by
pairwise-swap local search, best of ``restarts`` seeded runs. Same seed, same answer.
"""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from typing import Hashable, Iterable, Mapping, Sequence

PersonId = Hashable
History = Iterable[Mapping] | Counter


@dataclass(frozen=True)
class GroupingResult:
    groups: list[list[PersonId]]
    total_cost: int


def group_sizes(n: int, k: int) -> list[int]:
    """Group sizes for n present people and target size k (SPEC.md section 3).

    n <= k: one group of n. r == 0: q groups of k. r == 1: the leftover person joins a
    group (q - 1 groups of k, one of k + 1). r >= 2: the leftovers form their own group.
    """
    if k < 2:
        raise ValueError("k must be at least 2")
    if n < 0:
        raise ValueError("n must be non-negative")
    if n == 0:
        return []
    if n <= k:
        return [n]
    q, r = divmod(n, k)
    if r == 0:
        return [k] * q
    if r == 1:
        return [k] * (q - 1) + [k + 1]
    return [k] * q + [r]


def derive_w(history: Iterable[Mapping]) -> Counter:
    """w(i, j) = number of confirmed rounds in which i and j shared a group."""
    w: Counter = Counter()
    for rnd in history:
        for group in rnd.get("groups", ()):
            for a, b in combinations(group, 2):
                w[frozenset((a, b))] += 1
    return w


def _as_w(history: History) -> Counter:
    return history if isinstance(history, Counter) else derive_w(history)


def group_cost(group: Sequence[PersonId], w: Mapping) -> int:
    """Sum of w(i, j)^2 over every pair inside the group."""
    return sum(w.get(frozenset((a, b)), 0) ** 2 for a, b in combinations(group, 2))


def total_cost(groups: Iterable[Sequence[PersonId]], w: Mapping) -> int:
    return sum(group_cost(g, w) for g in groups)


def _greedy(order: list[int], sizes: list[int], c: list[list[int]]) -> list[list[int]]:
    """Seat each person into the open group where they add the least cost (ties: lowest index)."""
    groups: list[list[int]] = [[] for _ in sizes]
    for p in order:
        row = c[p]
        best_g, best_add = -1, 0
        for gi, g in enumerate(groups):
            if len(g) >= sizes[gi]:
                continue
            add = sum(row[x] for x in g)
            if best_g < 0 or add < best_add:
                best_g, best_add = gi, add
        groups[best_g].append(p)
    return groups


def _improve(groups: list[list[int]], c: list[list[int]]) -> None:
    """Apply improving swaps between groups until a full pass finds none. Mutates groups."""
    improved = True
    while improved:
        improved = False
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                g1, g2 = groups[i], groups[j]
                for ai in range(len(g1)):
                    for bi in range(len(g2)):
                        a, b = g1[ai], g2[bi]
                        ca, cb = c[a], c[b]
                        a_in_1 = sum(ca[x] for x in g1) - ca[a]
                        b_in_2 = sum(cb[x] for x in g2) - cb[b]
                        a_in_2 = sum(ca[x] for x in g2) - ca[b]
                        b_in_1 = sum(cb[x] for x in g1) - cb[a]
                        if (a_in_2 + b_in_1) - (a_in_1 + b_in_2) < 0:
                            g1[ai], g2[bi] = b, a
                            improved = True


def _index_cost(groups: list[list[int]], c: list[list[int]]) -> int:
    return sum(c[a][b] for g in groups for a, b in combinations(g, 2))


def group_round(
    present_ids: Iterable[PersonId],
    history: History,
    k: int,
    seed: int | None = None,
    restarts: int = 30,
) -> GroupingResult:
    """Split present people into groups that minimize repeat meetings.

    Cost of a grouping = sum over groups of w(i, j)^2 for every pair inside. Runs a greedy
    start plus pairwise-swap local search ``restarts`` times from seeds derived from ``seed``
    and keeps the lowest cost (ties go to the earliest run).
    """
    present = list(present_ids)
    if len(set(present)) != len(present):
        raise ValueError("present_ids contains duplicates")
    w = _as_w(history)
    sizes = group_sizes(len(present), k)
    if not present:
        return GroupingResult(groups=[], total_cost=0)

    n = len(present)
    c = [[0] * n for _ in range(n)]
    for i, j in combinations(range(n), 2):
        v = w.get(frozenset((present[i], present[j])), 0) ** 2
        c[i][j] = c[j][i] = v

    master = random.Random(seed)
    best: list[list[int]] | None = None
    best_cost = 0
    for _ in range(max(1, restarts)):
        order = list(range(n))
        random.Random(master.getrandbits(64)).shuffle(order)
        groups = _greedy(order, sizes, c)
        _improve(groups, c)
        cost = _index_cost(groups, c)
        if best is None or cost < best_cost:
            best, best_cost = groups, cost
            if cost == 0:
                break

    out = [[present[i] for i in g] for g in best]
    return GroupingResult(groups=out, total_cost=total_cost(out, w))
