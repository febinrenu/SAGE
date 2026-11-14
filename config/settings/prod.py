"""Production settings. Fails fast when required secrets are missing."""

from __future__ import annotations

import os

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

from .base import *  # noqa: F403
from .base import BASE_DIR, env_list

load_dotenv(BASE_DIR / ".env")

DEBUG = False

SECRET_KEY = os.environ.get("SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured("SECRET_KEY must be set when running with production settings.")

ALLOWED_HOSTS = [h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()]
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("ALLOWED_HOSTS must be set when running with production settings.")

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"

SAGE_API_KEYS = env_list("SAGE_API_KEYS")
if not SAGE_API_KEYS:
    raise ImproperlyConfigured("SAGE_API_KEYS must be set when running with production settings.")
SAGE_CORS_ORIGINS = env_list("SAGE_CORS_ORIGINS")
SAGE_ALLOW_PROFILE_OVERRIDE = os.environ.get("SAGE_ALLOW_PROFILE_OVERRIDE", "").lower() == "true"
