"""Settings shared by every environment. Secrets come from the environment, never from files."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parents[2]


def env_list(name: str) -> list[str]:
    """Comma-separated environment variable as a list; empty or unset gives []."""
    return [item.strip() for item in os.environ.get(name, "").split(",") if item.strip()]


# The application code lives in src/ (imported as `sage`).
_SRC = str(BASE_DIR / "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "rest_framework",
    "drf_spectacular",
    "sage.infrastructure.persistence.apps.PersistenceConfig",
    "sage.bootstrap",
]

MIDDLEWARE = [
    "sage.interfaces.api.middleware.RequestIdMiddleware",
    "sage.interfaces.api.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "sage.interfaces.api.middleware.ApiGuardMiddleware",
]

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": []},
    }
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=60,
    )
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

# Request bodies are tiny (a question of at most 1000 characters). Reject anything larger early.
DATA_UPLOAD_MAX_MEMORY_SIZE = 16 * 1024

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "sage.interfaces.api.errors.drf_exception_handler",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Sage API",
    "DESCRIPTION": "A support agent that judges evidence before it answers.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SWAGGER_UI_DIST": "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.17.14",
}

# Tunable thresholds (versioned in the repository, tuned on the dev split only).
SAGE_CONFIG_PATH = BASE_DIR / "config" / "sage.yaml"
SAGE_KB_DIR = BASE_DIR / "data" / "kb"
SAGE_DERIVED_DIR = BASE_DIR / "data" / "derived"

# API access control and throttling. Keys come from the environment (see dev/prod settings).
SAGE_API_KEYS: list[str] = []
SAGE_CORS_ORIGINS: list[str] = []
SAGE_THROTTLE_ANON_PER_MIN = 60
SAGE_THROTTLE_KEY_PER_MIN = 300

# Per-request model profile (`options.profile` on /ask). Off unless a settings module enables it.
SAGE_ALLOW_PROFILE_OVERRIDE = False
# Request traces (timings, outcome, model) feed the activity and model-status views.
SAGE_TRACE_RETENTION_DAYS = 30
# Shown by the overview endpoint when the deployment sets it (for example the git commit).
SAGE_BUILD_SHA = os.environ.get("SAGE_BUILD_SHA", "")

# Imported here because `src/` is only on sys.path after the block above has run.
from sage.infrastructure.observability.logging import logging_config  # noqa: E402

LOGGING = logging_config(os.environ.get("SAGE_LOG_LEVEL", "INFO"))
