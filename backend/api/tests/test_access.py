"""Shared-password gate (config/access.py): the only access control on a public host."""

import base64
import os
import subprocess
import sys
from pathlib import Path

import pytest
from rest_framework.test import APIClient

BACKEND = Path(__file__).resolve().parents[2]


def basic(user: str, password: str) -> str:
    return "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()


@pytest.mark.django_db
def test_open_when_no_password_is_set(settings):
    settings.ACCESS_PASSWORD = ""
    assert APIClient().get("/api/people/").status_code == 200


@pytest.mark.django_db
def test_missing_header_is_challenged(settings):
    settings.ACCESS_PASSWORD = "pw"
    response = APIClient().get("/api/people/")
    assert response.status_code == 401
    assert response["WWW-Authenticate"].startswith("Basic")


@pytest.mark.django_db
@pytest.mark.parametrize("header", [basic("kfn", "wrong"), basic("kfn", ""), "Basic !!!notbase64", "Bearer pw", basic("pw", "")])
def test_wrong_credentials_are_refused(settings, header):
    settings.ACCESS_PASSWORD = "pw"
    assert APIClient().get("/api/people/", HTTP_AUTHORIZATION=header).status_code == 401


@pytest.mark.django_db
@pytest.mark.parametrize("user", ["kfn", "", "anyone"])
def test_right_password_with_any_username_is_let_in(settings, user):
    settings.ACCESS_PASSWORD = "pw"
    assert APIClient().get("/api/people/", HTTP_AUTHORIZATION=basic(user, "pw")).status_code == 200


@pytest.mark.django_db
def test_health_check_stays_open(settings):
    settings.ACCESS_PASSWORD = "pw"
    assert APIClient().get("/api/health/").status_code == 200


def test_frontend_is_gated_too(settings):
    settings.ACCESS_PASSWORD = "pw"
    assert APIClient().get("/").status_code == 401


def test_production_refuses_to_start_without_a_password():
    env = {k: v for k, v in os.environ.items() if not k.startswith(("DJANGO_", "KFN_", "DATABASE_URL"))}
    env.update(DJANGO_DEBUG="false", DJANGO_SECRET_KEY="x" * 50, DJANGO_SETTINGS_MODULE="config.settings")
    code = "import django; django.setup()"
    result = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "KFN_ACCESS_PASSWORD" in result.stderr
    env["KFN_ACCESS_PASSWORD"] = "pw"
    assert subprocess.run([sys.executable, "-c", code], cwd=BACKEND, env=env, capture_output=True).returncode == 0


@pytest.mark.django_db
def test_cross_site_changes_are_refused_even_with_the_saved_password(settings):
    # Browsers attach cached Basic credentials to cross-site form posts, so the gate checks Origin.
    settings.ACCESS_PASSWORD = "pw"
    api = APIClient(HTTP_AUTHORIZATION=basic("kfn", "pw"))
    assert api.post("/api/people/", {"name": "Mallory"}, HTTP_ORIGIN="https://evil.invalid").status_code == 403
    assert api.post("/api/people/", {"name": "Ada"}, format="json", HTTP_ORIGIN="http://testserver").status_code == 201
    assert api.post("/api/people/", {"name": "Grace"}, format="json").status_code == 201  # non-browser client
    assert api.get("/api/people/", HTTP_ORIGIN="https://evil.invalid").status_code == 200
