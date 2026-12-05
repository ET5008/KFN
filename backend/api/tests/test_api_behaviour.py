import pytest
from django.db import IntegrityError
from rest_framework.test import APIClient

from api.models import Group, GroupMember, Person, Round
from api.services import save_round


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def people(db):
    return [Person.objects.create(name=name) for name in ["Ana", "Ben", "Cai", "Dev", "Eli", "Fay", "Gus"]]


def test_confirm_saves_and_rounds_lists_it(client, people):
    ordered_groups = [people[:4][::-1], people[4:][::-1]]
    response = client.post(
        "/api/rounds/confirm/",
        {"k": 3, "groups": [[person.id for person in group] for group in ordered_groups]},
        format="json",
    )
    assert response.status_code == 201
    saved = Round.objects.get()
    assert saved.confirmed
    assert saved.k == 3
    assert list(saved.groups.values_list("index", flat=True)) == [0, 1]
    assert response.json()["groups"] == [
        [{"id": person.id, "name": person.name} for person in group]
        for group in ordered_groups
    ]

    listed = client.get("/api/rounds/")
    assert listed.status_code == 200
    assert listed.json() == [response.json()]


def test_save_round_rolls_back_if_any_member_cannot_be_saved(people):
    person = people[0]
    with pytest.raises(IntegrityError):
        save_round(2, [[person.id], [person.id]])

    assert not Round.objects.exists()
    assert not Group.objects.exists()
    assert not GroupMember.objects.exists()


@pytest.mark.parametrize(
    ("groups", "error"),
    [
        (lambda ids: [ids[:2], ids[2:]], "required group sizes"),
        (lambda ids: [[ids[0], ids[0], ids[2]], ids[3:]], "only once"),
        (lambda ids: [[999999, ids[1], ids[2]], ids[3:]], "Unknown person"),
    ],
)
def test_confirm_rejects_wrong_size_duplicates_or_unknown(client, people, groups, error):
    ids = [person.id for person in people]
    response = client.post(
        "/api/rounds/confirm/",
        {"k": 3, "groups": groups(ids)},
        format="json",
    )
    assert response.status_code == 400
    assert error in response.json()["non_field_errors"][0]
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
    assert not Round.objects.exists()


def test_preview_and_confirm_reject_k_that_cannot_be_saved(client, people):
    ids = [person.id for person in people]
    preview = client.post(
        "/api/rounds/preview/", {"k": 32_768, "present_ids": ids}, format="json"
    )
    confirm = client.post(
        "/api/rounds/confirm/", {"k": 32_768, "groups": [ids]}, format="json"
    )

    assert preview.status_code == confirm.status_code == 400
    assert not Round.objects.exists()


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
    draft = Round.objects.create(k=2, confirmed=False)
    draft_group = Group.objects.create(round=draft, index=0)
    GroupMember.objects.bulk_create(
        GroupMember(group=draft_group, round=draft, person_id=person_id)
        for person_id in (ids[0], ids[1])
    )
    Person.objects.filter(pk=ids[0]).update(active=False)
    active_newcomer = Person.objects.create(name="Newcomer")
    inactive_newcomer = Person.objects.create(name="Away", active=False)

    listed = client.get("/api/rounds/")
    assert listed.status_code == 200
    assert listed.json() == [second.json(), first.json()]

    graph = client.get("/api/graph/")
    assert graph.status_code == 200
    data = graph.json()
    assert data["latest_round_id"] == second.json()["id"]
    assert data["latest_round_groups"] == [
        [ids[0], ids[3], ids[4]],
        [ids[1], ids[2], ids[5], ids[6]],
    ]

    nodes = {node["id"]: node["active"] for node in data["nodes"]}
    assert nodes[ids[0]] is False
    assert nodes[active_newcomer.id] is True
    assert inactive_newcomer.id not in nodes

    edge_pairs = [(edge["a"], edge["b"]) for edge in data["edges"]]
    assert all(a < b for a, b in edge_pairs)
    assert edge_pairs == sorted(set(edge_pairs))
    weights = {pair: edge["w"] for pair, edge in zip(edge_pairs, data["edges"])}
    assert weights[(ids[0], ids[1])] == 1
    assert weights[(ids[1], ids[2])] == 2
    assert (ids[0], ids[5]) not in weights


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
