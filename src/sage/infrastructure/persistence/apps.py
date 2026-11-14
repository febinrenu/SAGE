"""Django app configuration for the evidence store."""

from django.apps import AppConfig


class PersistenceConfig(AppConfig):
    name = "sage.infrastructure.persistence"
    label = "sage_store"
    verbose_name = "Sage evidence store"
