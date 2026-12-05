"""Quality tests for lane A: success checks 2, 3 and 5.

Marked xfail while group_round is the placeholder. Lane A: delete each xfail marker once
that test passes.
"""

import random
import time

import pytest

from grouping import derive_w, group_round
from grouping.bruteforce import best_cost


def _random_history(rng: random.Random, n: int) -> list[dict]:
    rounds = []
    for _ in range(rng.randint(0, 6)):
        people = list(range(n))
        rng.shuffle(people)
        size = rng.choice([2, 3])
        rounds.append({"groups": [people[i : i + size] for i in range(0, n, size)]})
    return rounds


@pytest.mark.xfail(reason="TODO(lane A): replace placeholder group_round", strict=False)
def test_success_check_2_matches_brute_force_95_percent():
    rng = random.Random(2026)
    hits = total = 0
    for _ in range(200):
        n = rng.randint(3, 9)
        k = rng.randint(2, 4)
        w = derive_w(_random_history(rng, n))
        got = group_round(range(n), w, k, seed=rng.randint(0, 10**6)).total_cost
        best = best_cost(list(range(n)), w, k)
        assert got >= best
        hits += got == best
        total += 1
    assert hits / total >= 0.95


@pytest.mark.xfail(reason="TODO(lane A): replace placeholder group_round", strict=False)
def test_success_check_3_no_repeats_in_first_3_rounds():
    history: list[dict] = []
    for r in range(3):
        result = group_round(range(16), history, 3, seed=r)
        history.append({"groups": result.groups})
    w = derive_w(history)
    assert max(w.values()) == 1


def test_success_check_5_speed_50_people():
    rng = random.Random(5)
    history = [{"groups": [list(range(i, min(i + 4, 50))) for i in range(0, 50, 4)]}]
    for _ in range(5):
        people = list(range(50))
        rng.shuffle(people)
        history.append({"groups": [people[i : i + 4] for i in range(0, 50, 4)]})
    start = time.perf_counter()
    group_round(range(50), history, 4, seed=1)
    assert time.perf_counter() - start < 2.0
