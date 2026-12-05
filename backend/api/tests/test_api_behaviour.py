import pytest
from rest_framework.test import APIClient

from api.models import Person, Round


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def people(db):
    return [Person.objects.create(name=name) for name in ["Ana", "Ben", "Cai", "Dev", "Eli", "Fay", "Gus"]]


def test_confirm_saves_and_rounds_lists_it(client, people):
    ids = [person.id for person in people]
    response = client.post(
        "/api/rounds/confirm/",
        {"k": 3, "groups": [ids[:3], ids[3:]]},
        format="json",
    )
    assert response.status_code == 201
    assert Round.objects.count() == 1

    listed = client.get("/api/rounds/")
    assert listed.status_code == 200
    assert listed.json()[0]["groups"] == [
        [{"id": person.id, "name": person.name} for person in people[:3]],
        [{"id": person.id, "name": person.name} for person in people[3:]],
    ]


@pytest.mark.parametrize(
    "groups",
    [
        lambda ids: [ids[:2], ids[2:]],
        lambda ids: [[ids[0], ids[0], ids[1]], ids[2:]],
        lambda ids: [[ids[0], ids[1], ids[2]], ids[3:] + [999999]],
    ],
)
def test_confirm_rejects_wrong_size_duplicates_or_unknown(client, people, groups):
    ids = [person.id for person in people]
    response = client.post(
        "/api/rounds/confirm/",
        {"k": 3, "groups": groups(ids)},
        format="json",
    )
    assert response.status_code == 400
    assert Round.objects.count() == 0


def test_confirm_rejects_inactive_person(client, people):
    people[0].active = False
    people[0].save()
    ids = [person.id for person in people]
    response = client.post(
        "/api/rounds/confirm/",
        {"k": 3, "groups": [ids[:3], ids[3:]]},
        format="json",
    )
    assert response.status_code == 400


def test_graph_counts_w_after_two_rounds(client, people):
    ids = [person.id for person in people]
    first = client.post(
        "/api/rounds/confirm/",
        {"k": 3, "groups": [ids[:3], ids[3:]]},
        format="json",
    )
    second = client.post(
        "/api/rounds/confirm/",
        {"k": 3, "groups": [ids[0:1] + ids[3:5], ids[1:3] + ids[5:]]},
        format="json",
    )
    assert first.status_code == 201
    assert second.status_code == 201

    graph = client.get("/api/graph/")
    assert graph.status_code == 200
    data = graph.json()
    assert data["latest_round_id"] == second.json()["id"]
    assert data["latest_round_groups"] == [
        [ids[0], ids[3], ids[4]],
        [ids[1], ids[2], ids[5], ids[6]],
    ]

    first_a, first_b = ids[0], ids[1]
    edge = next(edge for edge in data["edges"] if edge["a"] == first_a and edge["b"] == first_b)
    assert edge["w"] == 1


def test_preview_after_confirm_returns_valid_groups(client, people):
    ids = [person.id for person in people]
    response = client.post(
        "/api/rounds/confirm/",
        {"k": 3, "groups": [ids[:3], ids[3:]]},
        format="json",
    )
    assert response.status_code == 201

    preview = client.post(
        "/api/rounds/preview/",
        {"present_ids": ids, "k": 3, "seed": 2},
        format="json",
    )
    assert preview.status_code == 200
    groups = preview.json()["groups"]
    assert sorted(len(group["members"]) for group in groups) == [3, 4]
    assert sorted(member["id"] for group in groups for member in group["members"]) == sorted(ids)
