"""Bridge between the database and the pure grouping package. Owner: lane C."""

from __future__ import annotations

from collections import Counter

from grouping import derive_w

from .models import GroupMember


def history_from_db() -> list[dict]:
    """Confirmed rounds in the shape grouping.derive_w expects: [{"groups": [[ids]]}]."""
    rounds: dict[int, dict[int, list[int]]] = {}
    rows = GroupMember.objects.filter(round__confirmed=True).values_list(
        "round_id", "group_id", "person_id"
    )
    for round_id, group_id, person_id in rows:
        rounds.setdefault(round_id, {}).setdefault(group_id, []).append(person_id)
    return [{"groups": list(groups.values())} for groups in rounds.values()]


def w_from_db() -> Counter:
    return derive_w(history_from_db())
