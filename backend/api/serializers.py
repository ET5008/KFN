"""Request validation. Owner: lane C."""

from __future__ import annotations

from rest_framework import serializers

from grouping import group_sizes

from .models import Person


# Round.k is a PositiveSmallIntegerField on every supported database.
MAX_ROUND_K = 32_767


class PersonSerializer(serializers.ModelSerializer):
    class Meta:
        model = Person
        fields = ["id", "name", "active", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_name(self, value: str) -> str:
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")
        return value


def _unique_ids(ids: list[int]) -> list[int]:
    if len(set(ids)) != len(ids):
        raise serializers.ValidationError("Each person may appear only once.")
    return ids


def active_people(ids: set[int], *, lock: bool = False) -> dict[int, Person]:
    roster = Person.objects.filter(pk__in=ids)
    if lock:
        roster = roster.order_by("pk").select_for_update()
    people = {person.id: person for person in roster}
    missing = sorted(ids - people.keys())
    if missing:
        raise serializers.ValidationError(f"Unknown person id(s): {missing}")
    inactive = sorted(pid for pid, p in people.items() if not p.active)
    if inactive:
        raise serializers.ValidationError(f"Inactive person id(s): {inactive}")
    return people


class PreviewSerializer(serializers.Serializer):
    present_ids = serializers.ListField(child=serializers.IntegerField(), allow_empty=True)
    k = serializers.IntegerField(min_value=2, max_value=MAX_ROUND_K)
    seed = serializers.IntegerField(required=False, allow_null=True)

    def validate_present_ids(self, value: list[int]) -> list[int]:
        _unique_ids(value)
        self.context["people"] = active_people(set(value))
        return value


class ConfirmSerializer(serializers.Serializer):
    k = serializers.IntegerField(min_value=2, max_value=MAX_ROUND_K)
    groups = serializers.ListField(
        child=serializers.ListField(child=serializers.IntegerField(), allow_empty=False),
        allow_empty=False,
    )

    def validate(self, attrs: dict) -> dict:
        groups = attrs["groups"]
        ids = [person_id for group in groups for person_id in group]
        _unique_ids(ids)

        if sorted(map(len, groups)) != sorted(group_sizes(len(ids), attrs["k"])):
            raise serializers.ValidationError(
                "Groups do not match the required group sizes."
            )

        active_people(set(ids), lock=True)
        return attrs
