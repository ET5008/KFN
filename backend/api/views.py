"""KFN API. Owner: lane C. Contract: SPEC.md section 5 and contracts/*.json.

Status:
- people: done (same as pair-y v1).
- preview: done; wired to grouping.group_round (a placeholder until lane A lands).
- confirm, rounds, graph: STUBS that return the example JSON from contracts/ so lane D can
  build against the real server. Lane C replaces each body; keep the response shape.
"""

from __future__ import annotations

import json
from pathlib import Path

from rest_framework import status, viewsets
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response

from grouping import group_cost, group_round

from .models import Person
from .serializers import ConfirmSerializer, PersonSerializer, PreviewSerializer
from .services import w_from_db

CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"


def _contract(name: str):
    return json.loads((CONTRACTS / name).read_text())


def _stub(name: str, status_code: int = status.HTTP_200_OK) -> Response:
    return Response(_contract(name), status=status_code, headers={"X-KFN-Stub": name})


class PersonViewSet(viewsets.ModelViewSet):
    queryset = Person.objects.all()
    serializer_class = PersonSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]


def _person(p: Person) -> dict:
    return {"id": p.id, "name": p.name}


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
    # TODO(lane C): in one transaction create Round(k), a Group per list (index = position)
    # and GroupMember rows; return the saved round in the shape of contracts/round.json.
    return _stub("round.json", status.HTTP_201_CREATED)


@api_view(["GET"])
def list_rounds(request: Request) -> Response:
    # TODO(lane C): confirmed rounds, newest first, shape of contracts/rounds.json.
    return _stub("rounds.json")


@api_view(["GET"])
def graph(request: Request) -> Response:
    # TODO(lane C): nodes (active people + anyone in an edge), edges with w > 0 from
    # w_from_db(), latest_round_groups, latest_round_id. Shape of contracts/graph.json.
    return _stub("graph.json")
