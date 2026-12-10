"""Configuración de production de AgendaMedios.

No define valores por defecto para secretos ni credenciales: las variables
obligatorias se exigen explícitamente y se rechazan los ejemplos de desarrollo.
La validación de dominio, TLS, proxy y HSTS queda pendiente de la feature de
producción; este módulo solo permite comprobar los ajustes aplicables sin
desplegar.
"""

import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import env_bool, env_list

_EXAMPLE_SECRET_KEYS = {
    "django-insecure-development-only-key",
    "testing-only-disposable-secret",
}

_EXAMPLE_PASSWORDS = {
    "agendamedios",
    "agendamedios_test_password",
    "change-me",
    "postgres",
}


def required(name: str) -> str:
    """Devuelve una variable obligatoria o falla sin exponer su valor."""
    value = os.environ.get(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"{name} es obligatoria en production.")
    return value


try:
    DEBUG = env_bool("DJANGO_DEBUG", False)
except ValueError as exc:
    raise ImproperlyConfigured(str(exc)) from exc

if DEBUG:
    raise ImproperlyConfigured("DJANGO_DEBUG no puede estar activo en production.")

SECRET_KEY = required("DJANGO_SECRET_KEY")
if (
    SECRET_KEY in _EXAMPLE_SECRET_KEYS
    or SECRET_KEY.startswith("django-insecure-")
    or len(SECRET_KEY) < 50
    or len(set(SECRET_KEY)) < 5
):
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY debe ser aleatoria, de al menos 50 caracteres y sin prefijo de ejemplo."
    )

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", [])
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS es obligatoria en production.")
if any("*" in host for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured("DJANGO_ALLOWED_HOSTS no admite comodines en production.")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": required("POSTGRES_DB"),
        "USER": required("POSTGRES_USER"),
        "PASSWORD": required("POSTGRES_PASSWORD"),
        "HOST": required("POSTGRES_HOST"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432").strip() or "5432",
        "CONN_MAX_AGE": 60,
    }
}

if DATABASES["default"]["PASSWORD"] in _EXAMPLE_PASSWORDS:
    raise ImproperlyConfigured("POSTGRES_PASSWORD no puede ser un valor de ejemplo.")

MEDIA_ROOT = required("MEDIA_ROOT")

try:
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
except ValueError as exc:
    raise ImproperlyConfigured(str(exc)) from exc

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# HSTS y subdominios permanecen desactivados hasta validar el dominio y TLS en
# la feature de producción; activarlos prematuramente es difícil de revertir.
SECURE_HSTS_SECONDS = 0
