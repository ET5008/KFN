"""KFN API. Owner: lane C. Contract: SPEC.md section 5 and contracts/*.json.

Status:
- people: done (same as pair-y v1).
- preview: done; wired to grouping.group_round (a placeholder until lane A lands).
- confirm, rounds, graph: STUBS that return the example JSON from contracts/ so lane D can
  build against the real server. Lane C replaces each body; keep the response shape.
"""

from __future__ import annotations

from rest_framework import status, viewsets
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from grouping import group_cost, group_round
from django.db.models import Prefetch

from .models import Group, GroupMember, Person, Round
from .serializers import ConfirmSerializer, PersonSerializer, PreviewSerializer
from .services import save_round, w_from_db


class PersonViewSet(viewsets.ModelViewSet):
    queryset = Person.objects.all()
    serializer_class = PersonSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]


def _person(p: Person) -> dict:
    return {"id": p.id, "name": p.name}


def _round(rnd: Round) -> dict:
    groups = []
    for group in rnd.groups.all():
        members = [_person(member.person) for member in group.members.all()]
        groups.append(members)
    return {
        "id": rnd.id,
        "created_at": rnd.created_at,
        "k": rnd.k,
        "groups": groups,
    }


def _prefetched_rounds(query):
    member_queryset = GroupMember.objects.select_related("person").order_by("id")
    return query.prefetch_related(
        Prefetch("groups", queryset=Group.objects.prefetch_related(
            Prefetch("members", queryset=member_queryset)
        ).order_by("index"))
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
def confirm_round(request: Request) -> Response:
    ser = ConfirmSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    saved = save_round(ser.validated_data["k"], ser.validated_data["groups"])
    return Response(_round(saved), status=status.HTTP_201_CREATED)


@api_view(["GET"])
def list_rounds(request: Request) -> Response:
    rounds = _prefetched_rounds(
        Round.objects.filter(confirmed=True).order_by("-created_at", "-id")
    )
    return Response([_round(rnd) for rnd in rounds])


@api_view(["GET"])
def graph(request: Request) -> Response:
    w = w_from_db()
    edges = []
    edge_people = set()
    for pair, value in sorted(w.items(), key=lambda item: tuple(sorted(item[0]))):
        if value <= 0:
            continue
        a, b = sorted(pair)
        if a >= b:
            continue
        edge_people.update((a, b))
        edges.append({"a": a, "b": b, "w": value})

    people = Person.objects.filter(active=True).values_list("id", flat=True)
    node_ids = set(people) | edge_people
    nodes = [
        _person(person) | {"active": person.active}
        for person in Person.objects.filter(id__in=node_ids).order_by("id")
    ]

    latest = (
        _prefetched_rounds(Round.objects.filter(confirmed=True).order_by("-created_at", "-id"))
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
