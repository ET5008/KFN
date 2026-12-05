"""KFN API. Contract: SPEC.md section 5 and contracts/*.json."""

from __future__ import annotations

import logging

from django.db import DatabaseError, connection, transaction
from django.db.models import Prefetch, Q, prefetch_related_objects
from rest_framework import status, viewsets
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from grouping import group_cost, group_round

from .models import Group, GroupMember, Person, Round
from .serializers import ConfirmSerializer, PersonSerializer, PreviewSerializer
from .services import save_round, w_from_db

logger = logging.getLogger(__name__)


class PersonViewSet(viewsets.ModelViewSet):
    queryset = Person.objects.all()
    serializer_class = PersonSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]


def _person(p: Person) -> dict:
    return {"id": p.id, "name": p.name}


def _round(rnd: Round) -> dict:
    return {
        "id": rnd.id,
        "created_at": rnd.created_at,
        "k": rnd.k,
        "groups": [
            [_person(member.person) for member in group.members.all()]
            for group in rnd.groups.all()
        ],
    }


def _round_groups(*, include_people: bool) -> Prefetch:
    members = GroupMember.objects.order_by("id")
    if include_people:
        members = members.select_related("person")
    return Prefetch(
        "groups",
        queryset=Group.objects.order_by("index").prefetch_related(
            Prefetch("members", queryset=members)
        ),
    )


@api_view(["POST"])
def preview_round(request: Request) -> Response:
    ser = PreviewSerializer(data=request.data, context={})
    ser.is_valid(raise_exception=True)
    people = ser.context["people"]
    k = ser.validated_data["k"]
    w = w_from_db()
    result = group_round(ser.validated_data["present_ids"], w, k, seed=ser.validated_data.get("seed"))
    groups = []
    for g in result.groups:
        members = sorted((people[i] for i in g), key=lambda p: (p.name.lower(), p.id))
        max_w = max(
            (w.get(frozenset((a.id, b.id)), 0) for i, a in enumerate(members) for b in members[i + 1 :]),
            default=0,
        )
        groups.append({"members": [_person(p) for p in members], "cost": group_cost(g, w), "max_w": max_w})
    return Response({"k": k, "groups": groups, "total_cost": result.total_cost})


@api_view(["POST"])
@transaction.atomic
def confirm_round(request: Request) -> Response:
    ser = ConfirmSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    saved = save_round(ser.validated_data["k"], ser.validated_data["groups"])
    prefetch_related_objects([saved], _round_groups(include_people=True))
    return Response(_round(saved), status=status.HTTP_201_CREATED)


@api_view(["GET"])
def list_rounds(request: Request) -> Response:
    rounds = Round.objects.filter(confirmed=True).prefetch_related(
        _round_groups(include_people=True)
    )
    return Response([_round(rnd) for rnd in rounds])


@api_view(["GET"])
def graph(request: Request) -> Response:
    w = w_from_db()
    edges = []
    edge_people = set()
    for pair, value in w.items():
        if value <= 0:
            continue
        a, b = sorted(pair)
        edge_people.update((a, b))
        edges.append({"a": a, "b": b, "w": value})
    edges.sort(key=lambda edge: (edge["a"], edge["b"]))

    people = Person.objects.filter(Q(active=True) | Q(pk__in=edge_people)).order_by("id")
    nodes = [
        _person(person) | {"active": person.active}
        for person in people
    ]

    latest = (
        Round.objects.filter(confirmed=True)
        .prefetch_related(_round_groups(include_people=False))
        .first()
    )
    latest_groups = []
    latest_id = None
    if latest:
        latest_id = latest.id
        latest_groups = [
            [member.person_id for member in group.members.all()]
            for group in latest.groups.all()
        ]

    return Response({
        "nodes": nodes,
        "edges": edges,
        "latest_round_groups": latest_groups,
        "latest_round_id": latest_id,
    })


@api_view(["GET"])
def health(request: Request) -> Response:
    """Liveness and database check for uptime monitors: 200 when the database answers, else 503."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        logger.exception("Health check: database unreachable")
        return Response({"status": "error", "database": "unreachable"}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"status": "ok", "database": "ok"})
