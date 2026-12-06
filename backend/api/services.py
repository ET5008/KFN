"""Bridge between the database and the pure grouping package."""

from __future__ import annotations

from collections import Counter

from django.db import transaction

from grouping import derive_w


from .models import Group, GroupMember, Round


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
    from .slack_sync import slack_encounters

    weights = derive_w(history_from_db())
    for _, encounter in slack_encounters():
        weights.update(frozenset(pair) for pair in encounter["counted_pairs"])
    return weights


@transaction.atomic
def save_round(k: int, groups: list[list[int]]) -> Round:
    """Persist a confirmed round and its groups in one transaction."""
    saved = Round.objects.create(k=k, confirmed=True)
    members = []
    for index, person_ids in enumerate(groups):
        group = Group.objects.create(round=saved, index=index)
        members.extend(
            GroupMember(group=group, round=saved, person_id=person_id)
            for person_id in person_ids
        )
    GroupMember.objects.bulk_create(members)
    return saved
