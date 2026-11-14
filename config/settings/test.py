"""Test settings: in-memory database, no .env, no network.

Set SAGE_TEST_DATABASE_URL to a PostgreSQL connection URL to run the same tests against
another database, as the PostgreSQL job in CI does.
"""

from __future__ import annotations

import os

import dj_database_url

from .base import *  # noqa: F403

DEBUG = False
SECRET_KEY = "test-only-key"  # pragma: allowlist secret
ALLOWED_HOSTS = ["testserver", "localhost"]
_override = os.environ.get("SAGE_TEST_DATABASE_URL")
DATABASES = {
    "default": (
        dj_database_url.parse(_override)
        if _override
        else {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
    )
}
