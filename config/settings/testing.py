"""Configuración de testing.

Usa valores desechables y una base de prueba aislada; no reutiliza los datos de
development ni de production.
"""

import os

from .base import *  # noqa: F403

DEBUG = False
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "testing-only-disposable-secret")
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "[::1]"]
TIME_ZONE = "America/Merida"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "agendamedios_test"),
        "USER": os.environ.get("POSTGRES_USER", "agendamedios_test"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "agendamedios_test_password"),
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 0,
    }
}
