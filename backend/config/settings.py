"""Django settings, configured through environment variables.

DATABASE_URL          Postgres URL (production: Supabase session pooler, see .env.example).
                      Unset -> local SQLite file (local dev and tests).
KFN_FRONTEND_DIST     Built React app that Django serves (default: ../frontend/dist).
DJANGO_SECRET_KEY     Required when DJANGO_DEBUG is false.
KFN_ACCESS_PASSWORD   Shared password for the whole app (config/access.py). Required when
                      DJANGO_DEBUG is false; unset -> no gate (local dev and tests).
DJANGO_DEBUG          "true"/"false" (default "true" for local dev).
ALLOWED_HOSTS         Comma-separated (default "localhost,127.0.0.1").
DJANGO_LOG_LEVEL      Log level for the app and Django (default "INFO").
"""

import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_list(name: str, default: str) -> list[str]:
    return [x.strip() for x in os.environ.get(name, default).split(",") if x.strip()]


DEBUG = os.environ.get("DJANGO_DEBUG", "true").lower() in ("1", "true", "yes")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise RuntimeError("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false")
    SECRET_KEY = "dev-only-insecure-key"

ALLOWED_HOSTS = _env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
# Render sets this automatically for web services (kfn-xxxx.onrender.com).
if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
# A custom domain in front of the service, if any.
if os.environ.get("KFN_PUBLIC_HOST"):
    ALLOWED_HOSTS.append(os.environ["KFN_PUBLIC_HOST"])

ACCESS_PASSWORD = os.environ.get("KFN_ACCESS_PASSWORD", "")
if not ACCESS_PASSWORD and not DEBUG:
    raise RuntimeError("KFN_ACCESS_PASSWORD must be set when DJANGO_DEBUG is false")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "rest_framework",
    "api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "config.access.SharedPasswordMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
    }
]

# Supabase in production. Use the session pooler URL with ?sslmode=require (.env.example says why).
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
        conn_health_checks=True,
    )
}

FRONTEND_DIST = Path(os.environ.get("KFN_FRONTEND_DIST", BASE_DIR.parent / "frontend" / "dist"))

# Off until a metadata-only export has been reviewed in a separate local SQLite DB.
SLACK_SYNC_ENABLED = os.environ.get("KFN_SLACK_SYNC_ENABLED", "false").lower() == "true"
SLACK_TEST_MODE = os.environ.get("KFN_SLACK_TEST_MODE", "false").lower() == "true"
SLACK_WORKER_KEY = os.environ.get("KFN_SLACK_WORKER_KEY", "")
SLACK_WORKSPACE_ID = "T04GZ4EBU2X"
SLACK_CHANNEL_NAME = "pictures"
if SLACK_TEST_MODE:
    if os.environ.get("DATABASE_URL"):
        raise RuntimeError("Slack test mode must not use production database configuration")
    private_dir = BASE_DIR.parent / ".local"
    private_dir.mkdir(mode=0o700, exist_ok=True)
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": private_dir / "slack-test.sqlite3"}}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"

# No CORS: Django serves the frontend in production, and Vite proxies /api in development.

REST_FRAMEWORK = {
    # Single organizer, no logins (SPEC.md).
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_HSTS_SECONDS = 3600
    # No SECURE_SSL_REDIRECT: the platform terminates TLS and its health checks use plain HTTP.
    # No CSRF middleware: there are no cookies or sessions. The shared-password gate refuses
    # cross-origin changes instead (config/access.py), since browsers resend Basic credentials.

# Everything goes to stdout so the Render log viewer shows it.
# django.request logs every 5xx with its traceback, even when DEBUG is false.
LOG_LEVEL = os.environ.get("DJANGO_LOG_LEVEL", "INFO").upper()
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "stream": "ext://sys.stdout", "formatter": "plain"},
    },
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
    "loggers": {
        "django": {"handlers": ["console"], "level": LOG_LEVEL, "propagate": False},
        "django.db.backends": {"level": "WARNING"},
    },
}
