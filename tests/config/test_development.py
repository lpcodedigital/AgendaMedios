"""Pruebas de la configuración de development y sus validaciones."""

import pytest
from django.conf import settings
from django.urls import resolve

from config.settings import development
from config.settings.base import env_bool, env_list


def test_development_uses_postgresql():
    assert settings.DATABASES["default"]["ENGINE"] == "django.db.backends.postgresql"


def test_development_debug_is_enabled():
    # Django desactiva DEBUG en el entorno de pruebas; se valida el módulo.
    assert development.DEBUG is True


def test_development_time_zone_is_approved():
    assert settings.TIME_ZONE == "America/Merida"


def test_development_allows_local_hosts():
    assert "localhost" in settings.ALLOWED_HOSTS
    assert "127.0.0.1" in settings.ALLOWED_HOSTS


def test_health_url_resolves():
    assert resolve("/health/").url_name == "health"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1", True),
        ("true", True),
        ("YES", True),
        ("on", True),
        ("0", False),
        ("false", False),
        ("No", False),
        ("off", False),
    ],
)
def test_env_bool_accepts_explicit_values(monkeypatch, raw, expected):
    monkeypatch.setenv("AGENDAMEDIOS_TEST_BOOL", raw)

    assert env_bool("AGENDAMEDIOS_TEST_BOOL", not expected) is expected


def test_env_bool_rejects_unknown_values(monkeypatch):
    monkeypatch.setenv("AGENDAMEDIOS_TEST_BOOL", "quizas")

    with pytest.raises(ValueError):
        env_bool("AGENDAMEDIOS_TEST_BOOL", False)


def test_env_bool_uses_default_when_absent(monkeypatch):
    monkeypatch.delenv("AGENDAMEDIOS_TEST_BOOL", raising=False)

    assert env_bool("AGENDAMEDIOS_TEST_BOOL", True) is True


def test_env_list_ignores_empty_items(monkeypatch):
    monkeypatch.setenv("AGENDAMEDIOS_TEST_HOSTS", "localhost, 127.0.0.1,, ")

    assert env_list("AGENDAMEDIOS_TEST_HOSTS", []) == ["localhost", "127.0.0.1"]
