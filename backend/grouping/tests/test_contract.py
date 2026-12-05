"""Contract tests for the grouping package. These pass today and must keep passing."""

import pytest

from grouping import derive_w, group_round, group_sizes


@pytest.mark.parametrize(
    "n,k,expected",
    [
        (0, 3, []),
        (1, 3, [1]),
        (3, 3, [3]),
        (4, 3, [4]),
        (10, 3, [3, 3, 4]),
        (11, 3, [3, 3, 3, 2]),
        (7, 2, [2, 2, 3]),
        (8, 2, [2, 2, 2, 2]),
        (16, 3, [3, 3, 3, 3, 4]),
    ],
)
def test_group_sizes_examples(n, k, expected):
    assert group_sizes(n, k) == expected


@pytest.mark.parametrize("k", range(2, 7))
@pytest.mark.parametrize("n", range(1, 61))
def test_success_check_1_sizes_and_partition(n, k):
    sizes = group_sizes(n, k)
    assert sum(sizes) == n
    assert all(s >= 1 for s in sizes)
    if n > k:
        assert all(s in (k, k + 1) for s in sizes[:-1])
        assert sizes.count(k + 1) <= 1
        assert all(s >= 2 for s in sizes)  # nobody is ever alone

    result = group_round(range(n), [], k, seed=n * 10 + k)
    flat = [p for g in result.groups for p in g]
    assert sorted(flat) == list(range(n))
    assert sorted(len(g) for g in result.groups) == sorted(sizes)


def test_derive_w_counts_every_pair_in_a_group():
    w = derive_w([{"groups": [[1, 2, 3]]}, {"groups": [[1, 2], [3, 4]]}])
    assert w[frozenset((1, 2))] == 2
    assert w[frozenset((1, 3))] == 1
    assert w[frozenset((3, 4))] == 1
    assert w[frozenset((1, 4))] == 0


def test_seed_is_deterministic():
    a = group_round(range(12), [], 3, seed=42)
    b = group_round(range(12), [], 3, seed=42)
    assert a == b


def test_duplicates_rejected():
    with pytest.raises(ValueError):
        group_round([1, 1, 2], [], 2)
