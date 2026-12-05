from unittest import mock

import pytest
from django.db import DatabaseError
from rest_framework.test import APIClient


@pytest.mark.django_db
def test_health_ok_when_database_answers():
    response = APIClient().get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


@pytest.mark.django_db
def test_health_503_when_database_fails():
    with mock.patch("api.views.connection.cursor", side_effect=DatabaseError("down")):
        response = APIClient().get("/api/health/")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unreachable"}
