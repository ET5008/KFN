"""Lane C contract tests: real responses must have the same shape as contracts/*.json.

These pass today against the stubs. Keep them passing as you replace each stub; lane D's
frontend is built against these shapes.
"""

import json
from pathlib import Path

import pytest
from rest_framework.test import APIClient

from api.models import Person

CONTRACTS = Path(__file__).resolve().parents[3] / "contracts"


def load(name: str):
    return json.loads((CONTRACTS / name).read_text())


def shape(value):
    """Keys and value types, ignoring the values themselves. Lists use their first item."""
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    if isinstance(value, list):
        return [shape(value[0])] if value else []
    if value is None:
        return "null"
    return type(value).__name__


def assert_same_shape(got, expected_file: str):
    expected = load(expected_file)
    if isinstance(expected, list):
        assert isinstance(got, list)
        if got and expected:
            assert shape(got[0]) == shape(expected[0])
    else:
        assert isinstance(got, dict)
        assert got.keys() == expected.keys()
        for key, expected_value in expected.items():
            got_value = got[key]
            if isinstance(expected_value, list):
                assert isinstance(got_value, list)
                if got_value and expected_value:
                    assert shape(got_value[0]) == shape(expected_value[0])
            elif isinstance(expected_value, dict):
                assert isinstance(got_value, dict)
                assert shape(got_value) == shape(expected_value)
            elif got_value is None:
                continue
            else:
                assert type(got_value).__name__ == type(expected_value).__name__


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def seven(db):
    return [Person.objects.create(name=n).id for n in ["Ana", "Ben", "Cai", "Dev", "Eli", "Fay", "Gus"]]


def test_people(client, seven):
    res = client.get("/api/people/")
    assert res.status_code == 200
    assert_same_shape(res.json(), "people.json")


def test_preview(client, seven):
    res = client.post("/api/rounds/preview/", {"present_ids": seven, "k": 3, "seed": 1}, format="json")
    assert res.status_code == 200, res.content
    assert_same_shape(res.json(), "preview_response.json")
    assert sorted(len(g["members"]) for g in res.json()["groups"]) == [3, 4]


def test_preview_rejects_k_below_2(client, seven):
    res = client.post("/api/rounds/preview/", {"present_ids": seven, "k": 1}, format="json")
    assert res.status_code == 400


def test_confirm(client, seven):
    groups = [seven[:3], seven[3:]]
    res = client.post("/api/rounds/confirm/", {"k": 3, "groups": groups}, format="json")
    assert res.status_code == 201
    assert_same_shape(res.json(), "round.json")


def test_rounds(client, db):
    res = client.get("/api/rounds/")
    assert res.status_code == 200
    assert_same_shape(res.json(), "rounds.json")


def test_graph(client, db):
    res = client.get("/api/graph/")
    assert res.status_code == 200
    assert_same_shape(res.json(), "graph.json")


# TODO(lane C): behaviour tests once the stubs are replaced, for example:
# confirm saves a round and rounds/ lists it; confirm rejects bad group sizes, duplicates,
# unknown or inactive people; preview after a confirmed round avoids repeats; graph w counts.
