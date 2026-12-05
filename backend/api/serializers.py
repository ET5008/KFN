"""Request validation. Owner: lane C."""

from __future__ import annotations

from rest_framework import serializers

from .models import Person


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


def active_people(ids: set[int]) -> dict[int, Person]:
    people = {p.id: p for p in Person.objects.filter(id__in=ids)}
    missing = sorted(ids - people.keys())
    if missing:
        raise serializers.ValidationError(f"Unknown person id(s): {missing}")
    inactive = sorted(pid for pid, p in people.items() if not p.active)
    if inactive:
        raise serializers.ValidationError(f"Inactive person id(s): {inactive}")
    return people


class PreviewSerializer(serializers.Serializer):
    present_ids = serializers.ListField(child=serializers.IntegerField(), allow_empty=True)
    k = serializers.IntegerField(min_value=2)
    seed = serializers.IntegerField(required=False, allow_null=True)

    def validate_present_ids(self, value: list[int]) -> list[int]:
        _unique_ids(value)
        self.context["people"] = active_people(set(value))
        return value


class ConfirmSerializer(serializers.Serializer):
    k = serializers.IntegerField(min_value=2)
    groups = serializers.ListField(
        child=serializers.ListField(child=serializers.IntegerField(), allow_empty=False),
        allow_empty=False,
    )

    def validate(self, attrs: dict) -> dict:
        # TODO(lane C): reject unless the groups split the people and follow
        # grouping.group_sizes(n, k) (compare sorted sizes). Then check active_people().
        return attrs
