"""Pruebas de la configuración estricta de production."""

import importlib
import sys

import pytest
from django.core.exceptions import ImproperlyConfigured

PRODUCTION_MODULE = "config.settings.production"

BASE_ENV = {
    "DJANGO_SECRET_KEY": (
        "check-only-0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    ),
    "DJANGO_DEBUG": "False",
    "DJANGO_ALLOWED_HOSTS": "agendamedios.example",
    "DJANGO_TIME_ZONE": "America/Merida",
    "POSTGRES_DB": "agendamedios_prod",
    "POSTGRES_USER": "agendamedios_prod",
    "POSTGRES_PASSWORD": "check-only-not-a-real-password-0123456789",
    "POSTGRES_HOST": "db",
    "POSTGRES_PORT": "5432",
    "MEDIA_ROOT": "/data/media",
}


def _load(monkeypatch, **overrides):
    for name, value in BASE_ENV.items():
        monkeypatch.setenv(name, value)
    for name, value in overrides.items():
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    sys.modules.pop(PRODUCTION_MODULE, None)
    return importlib.import_module(PRODUCTION_MODULE)


@pytest.fixture(autouse=True)
def _forget_production_module():
    yield
    sys.modules.pop(PRODUCTION_MODULE, None)


def test_valid_production_configuration(monkeypatch):
    production = _load(monkeypatch)

    assert production.DEBUG is False
    assert production.SECRET_KEY == BASE_ENV["DJANGO_SECRET_KEY"]
    assert production.ALLOWED_HOSTS == ["agendamedios.example"]
    assert production.DATABASES["default"]["NAME"] == "agendamedios_prod"
    assert production.DATABASES["default"]["USER"] == "agendamedios_prod"
    assert production.DATABASES["default"]["PASSWORD"] == BASE_ENV["POSTGRES_PASSWORD"]
    assert production.DATABASES["default"]["HOST"] == "db"
    assert production.MEDIA_ROOT == "/data/media"


def test_production_enables_secure_cookies_and_redirect(monkeypatch):
    production = _load(monkeypatch)

    assert production.SESSION_COOKIE_SECURE is True
    assert production.CSRF_COOKIE_SECURE is True
    assert production.SECURE_SSL_REDIRECT is True
    assert production.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")
    assert production.SECURE_HSTS_SECONDS == 0


def test_production_keeps_debug_disabled_when_absent(monkeypatch):
    production = _load(monkeypatch, DJANGO_DEBUG=None)

    assert production.DEBUG is False


def test_production_rejects_enabled_debug(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        _load(monkeypatch, DJANGO_DEBUG="True")


def test_production_rejects_invalid_debug_value(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        _load(monkeypatch, DJANGO_DEBUG="quizas")


@pytest.mark.parametrize(
    "secret",
    [
        None,
        "   ",
        "short",
        "django-insecure-development-only-key",
        "testing-only-disposable-secret",
    ],
)
def test_production_rejects_unsafe_secret(monkeypatch, secret):
    with pytest.raises(ImproperlyConfigured):
        _load(monkeypatch, DJANGO_SECRET_KEY=secret)


@pytest.mark.parametrize("hosts", [None, "   ", "*.example.com"])
def test_production_requires_safe_allowed_hosts(monkeypatch, hosts):
    with pytest.raises(ImproperlyConfigured):
        _load(monkeypatch, DJANGO_ALLOWED_HOSTS=hosts)


@pytest.mark.parametrize("name", ["POSTGRES_DB", "POSTGRES_USER", "POSTGRES_HOST"])
def test_production_requires_database_identity(monkeypatch, name):
    with pytest.raises(ImproperlyConfigured):
        _load(monkeypatch, **{name: None})


@pytest.mark.parametrize(
    "password",
    [None, "agendamedios", "agendamedios_test_password", "postgres"],
)
def test_production_rejects_example_database_passwords(monkeypatch, password):
    with pytest.raises(ImproperlyConfigured):
        _load(monkeypatch, POSTGRES_PASSWORD=password)


def test_production_requires_media_root(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        _load(monkeypatch, MEDIA_ROOT=None)


def test_production_rejects_invalid_secure_redirect_value(monkeypatch):
    with pytest.raises(ImproperlyConfigured):
        _load(monkeypatch, DJANGO_SECURE_SSL_REDIRECT="quizas")
