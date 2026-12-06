"""Django settings, configured through environment variables.

KFN_DB                "lakebase" on Databricks (uses PGHOST, PGDATABASE, PGUSER, PGPORT,
                      PGSSLMODE, ENDPOINT_NAME; see lakebase/base.py). Unset -> DATABASE_URL.
DATABASE_URL          Any Postgres URL; unset -> local SQLite file (local dev and tests).
KFN_FRONTEND_DIST     Built React app that Django serves (default: ../frontend/dist).
DJANGO_SECRET_KEY     Required when DJANGO_DEBUG is false.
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
# Render (backup host) sets this automatically for web services.
if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
# Databricks Apps. Verified Dec 5: App URLs look like kfn-<id>.aws.databricksapps.com.
if os.environ.get("KFN_DB") == "lakebase":
    ALLOWED_HOSTS.append(".databricksapps.com")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "rest_framework",
    "api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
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

if os.environ.get("KFN_DB") == "lakebase":
    # ENGINE "lakebase" is backend/lakebase/base.py: Postgres with a fresh OAuth
    # token as the password on every new connection. Tokens last 1 hour, so connections
    # are recycled well before that.
    DATABASES = {
        "default": {
            "ENGINE": "lakebase",
            "HOST": os.environ.get("PGHOST", ""),
            "NAME": os.environ.get("PGDATABASE", "databricks_postgres"),
            "USER": os.environ.get("PGUSER", ""),
            "PORT": os.environ.get("PGPORT", "5432"),
            "OPTIONS": {"sslmode": os.environ.get("PGSSLMODE", "require")},
            "CONN_MAX_AGE": 1800,
            "CONN_HEALTH_CHECKS": True,
        }
    }
else:
    DATABASES = {
        "default": dj_database_url.config(
            default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
            conn_max_age=600,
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
    if os.environ.get("KFN_DB") or os.environ.get("DATABASE_URL"):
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
    # No CSRF middleware: the API uses no cookies or sessions, so there is nothing to forge.

# Everything goes to stdout so the Databricks App log viewer (`databricks apps logs`) shows it.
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
