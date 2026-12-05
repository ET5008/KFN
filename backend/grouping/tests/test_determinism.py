"""Lane A: seeding and empty-history behaviour of group_round."""

from grouping import group_round

HISTORY = [
    {"groups": [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]]},
    {"groups": [[0, 3, 6], [1, 4, 9], [2, 7, 10], [5, 8, 11]]},
]


def test_same_seed_same_groups_with_history():
    a = group_round(range(12), HISTORY, 3, seed=7)
    b = group_round(range(12), HISTORY, 3, seed=7)
    assert a == b


def test_different_seeds_can_differ_when_costs_tie():
    results = {tuple(map(tuple, group_round(range(12), [], 3, seed=s).groups)) for s in range(10)}
    assert len(results) > 1


def test_empty_history_costs_zero():
    for seed in range(5):
        assert group_round(range(13), [], 4, seed=seed).total_cost == 0
