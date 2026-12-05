"""KFN grouping core. Owner: lane A. Pure Python: never import Django here.

Contract (SPEC.md section 3), fixed in the first 15 minutes; other lanes depend on it:

    group_sizes(n, k) -> list[int]
    derive_w(history) -> Counter            # w keyed by frozenset({a, b})
    group_round(present_ids, history, k, seed=None, restarts=30) -> GroupingResult

``history`` is either an iterable of confirmed rounds, each ``{"groups": [[ids], ...]}``,
or a precomputed ``w`` Counter from ``derive_w``.

Status: group_sizes, derive_w and the cost helpers are done. group_round is a PLACEHOLDER
(shuffle and chunk) so lanes C and D can run end to end today. Lane A replaces its body with
the greedy start + swap local search described in the spec. Keep the signature.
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


def group_round(
    present_ids: Iterable[PersonId],
    history: History,
    k: int,
    seed: int | None = None,
    restarts: int = 30,
) -> GroupingResult:
    """Split present people into groups that minimize repeat meetings.

    PLACEHOLDER: shuffles and chunks by group_sizes. Valid, but ignores history.
    TODO(lane A): greedy start + pairwise-swap local search, best of ``restarts`` seeded runs.
    """
    present = list(present_ids)
    if len(set(present)) != len(present):
        raise ValueError("present_ids contains duplicates")
    w = _as_w(history)
    rng = random.Random(seed)
    rng.shuffle(present)

    groups: list[list[PersonId]] = []
    start = 0
    for size in group_sizes(len(present), k):
        groups.append(present[start : start + size])
        start += size
    return GroupingResult(groups=groups, total_cost=total_cost(groups, w))
