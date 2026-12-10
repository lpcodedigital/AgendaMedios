"""Pruebas de la configuración de testing y sus valores desechables."""

from config.settings import testing


def test_testing_uses_postgresql():
    assert testing.DATABASES["default"]["ENGINE"] == "django.db.backends.postgresql"


def test_testing_debug_is_disabled():
    assert testing.DEBUG is False


def test_testing_uses_disposable_secret():
    assert testing.SECRET_KEY
    assert "insecure-development" not in testing.SECRET_KEY


def test_testing_allowed_hosts_are_local():
    assert set(testing.ALLOWED_HOSTS) <= {"localhost", "127.0.0.1", "[::1]"}


def test_testing_time_zone_is_approved():
    assert testing.TIME_ZONE == "America/Merida"


def test_testing_database_is_not_development_database():
    assert testing.DATABASES["default"]["NAME"] != "agendamedios"
