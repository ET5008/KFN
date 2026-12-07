"""KFN data model. See SPEC.md section 5.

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


class SlackIdentity(models.Model):
    workspace_id = models.CharField(max_length=32)
    user_id = models.CharField(max_length=32)
    real_name = models.CharField(max_length=255, blank=True)
    display_name = models.CharField(max_length=255, blank=True)
    name_checked_at = models.DateTimeField(null=True, blank=True)
    name_error = models.CharField(max_length=80, blank=True)
    # Intentionally no name/email matching: an organizer explicitly maps stable IDs.
    person = models.ForeignKey(Person, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace_id", "user_id"], name="slack_identity_unique")]


class SlackPost(models.Model):
    workspace_id = models.CharField(max_length=32)
    channel_id = models.CharField(max_length=32)
    ts = models.CharField(max_length=32)  # Slack timestamps must never become floats.
    author_id = models.CharField(max_length=32)
    mentioned_ids = models.JSONField(default=list)
    images = models.JSONField(default=list)  # Metadata only; no image bytes or private URLs.
    thread_ts = models.CharField(max_length=32, blank=True)
    edited_ts = models.CharField(max_length=32, blank=True)
    seen_scan = models.CharField(max_length=36, blank=True)
    unavailable = models.BooleanField(default=False)
    excluded = models.BooleanField(default=False)
    correction_note = models.CharField(max_length=500, blank=True)
    decision = models.CharField(max_length=16, default="auto")  # auto / separate / round
    linked_round = models.ForeignKey(Round, null=True, blank=True, on_delete=models.SET_NULL)
    participant_override = models.JSONField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace_id", "channel_id", "ts"], name="slack_post_unique")]


class SlackSyncState(models.Model):
    # Exactly one authorized channel. State and rows live in the same Postgres (Supabase) database.
    key = models.CharField(max_length=16, primary_key=True, default="pictures")
    channel_id = models.CharField(max_length=32, blank=True)
    channel_name = models.CharField(max_length=80, default="pictures")
    workspace_id = models.CharField(max_length=32, default="T04GZ4EBU2X")
    progress = models.JSONField(default=dict)
    poll_progress = models.JSONField(default=dict)
    last_poll = models.DateTimeField(null=True, blank=True)
    revision = models.PositiveBigIntegerField(default=0)
    last_sync = models.DateTimeField(null=True, blank=True)
    last_contact = models.DateTimeField(null=True, blank=True)
    next_run = models.DateTimeField(null=True, blank=True)
    retry_after = models.DateTimeField(null=True, blank=True)
    error = models.CharField(max_length=200, blank=True)
