"""Exact solver for small n, used only by tests to judge group_round. Owner: lane A.

Enumerates every way to split people into groups with the given sizes. Fine up to n = 9.
"""

from __future__ import annotations

from itertools import combinations
from typing import Hashable, Mapping, Sequence

from .core import group_cost, group_sizes


def best_cost(present: Sequence[Hashable], w: Mapping, k: int) -> int:
    best = [None]

    def rec(remaining: list, sizes_left: tuple[int, ...], acc: int) -> None:
        if best[0] is not None and acc >= best[0]:
            return
        if not remaining:
            best[0] = acc
            return
        first, others = remaining[0], remaining[1:]
        # The first remaining person goes into a group of each distinct size still open.
        # Fixing who leads each group avoids counting the same split in different orders.
        for size in set(sizes_left):
            rest_sizes = list(sizes_left)
            rest_sizes.remove(size)
            for mates in combinations(others, size - 1):
                left = [p for p in others if p not in mates]
                rec(left, tuple(rest_sizes), acc + group_cost((first, *mates), w))

    rec(list(present), tuple(group_sizes(len(present), k)), 0)
    return best[0] if best[0] is not None else 0
