"""Settings shared by every environment. Secrets come from the environment, never from files."""

from __future__ import annotations

import sys
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parents[2]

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
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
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
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Sage API",
    "DESCRIPTION": "A support agent that judges evidence before it answers.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# Tunable thresholds (versioned in the repository, tuned on the dev split only).
SAGE_CONFIG_PATH = BASE_DIR / "config" / "sage.yaml"
SAGE_KB_DIR = BASE_DIR / "data" / "kb"
SAGE_DERIVED_DIR = BASE_DIR / "data" / "derived"
