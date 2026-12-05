"""KFN data model. Owner: lane C (SPEC.md section 5).

w (times two people shared a group) is never stored. It is derived from confirmed
GroupMember rows in services.py, as in pair-y v1.
"""

from django.db import models


class Person(models.Model):
    name = models.CharField(max_length=100)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self) -> str:
        return self.name


class Round(models.Model):
    k = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    confirmed = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class Group(models.Model):
    round = models.ForeignKey(Round, related_name="groups", on_delete=models.CASCADE)
    index = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["round", "index"]
        constraints = [
            models.UniqueConstraint(fields=["round", "index"], name="group_index_unique_per_round"),
        ]


class GroupMember(models.Model):
    group = models.ForeignKey(Group, related_name="members", on_delete=models.CASCADE)
    # Denormalized so "one group per person per round" is a database constraint.
    round = models.ForeignKey(Round, related_name="+", on_delete=models.CASCADE)
    person = models.ForeignKey(Person, related_name="+", on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["round", "person"], name="one_group_per_person_per_round"),
        ]
