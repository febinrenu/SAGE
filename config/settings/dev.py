"""Local development settings. Reads a git-ignored .env file."""

from __future__ import annotations

import os

from dotenv import load_dotenv

from .base import *  # noqa: F403
from .base import BASE_DIR, env_list

load_dotenv(BASE_DIR / ".env")

DEBUG = True
SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-only-insecure-key"  # pragma: allowlist secret
# Extra hosts (for example the API's service name inside Docker Compose) come from ALLOWED_HOSTS.
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]", "testserver", *env_list("ALLOWED_HOSTS")]

SAGE_API_KEYS = env_list("SAGE_API_KEYS")
SAGE_CORS_ORIGINS = env_list("SAGE_CORS_ORIGINS")
SAGE_ALLOW_PROFILE_OVERRIDE = (
    os.environ.get("SAGE_ALLOW_PROFILE_OVERRIDE") or "true"
).lower() == "true"
