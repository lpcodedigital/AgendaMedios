"""Pruebas de versión de sesión, cuentas inactivas y cambio obligatorio."""

import pytest
from django.urls import reverse

from apps.accounts.services import SESSION_VERSION_KEY, invalidate_user_sessions

pytestmark = pytest.mark.django_db

LOGIN_URL = reverse("accounts:login")
HOME_URL = reverse("accounts:home")
CHANGE_URL = reverse("accounts:password_change")
HEALTH_URL = reverse("health")
LOGOUT_URL = reverse("accounts:logout")
PASSWORD = "Clave-segura-2026"


def _login(client, user):
    assert client.login(username=user.username, password=PASSWORD)


def _set_profile(user, **fields):
    profile = user.profile
    for name, value in fields.items():
        setattr(profile, name, value)
    profile.save(update_fields=[*fields, "updated_at"])
    return profile


def test_login_binds_the_session_to_the_current_version(client, make_user):
    user = make_user(password=PASSWORD)

    _login(client, user)

    assert client.session[SESSION_VERSION_KEY] == user.profile.session_version


def test_incrementing_the_version_expels_the_previous_session(client, make_user):
    user = make_user(password=PASSWORD)
    _login(client, user)

    assert invalidate_user_sessions(user) == 1

    response = client.get(HOME_URL)

    assert response.status_code == 302
    assert response["Location"] == LOGIN_URL
    assert "_auth_user_id" not in client.session


def test_inactive_user_loses_an_existing_session(client, make_user):
    user = make_user(password=PASSWORD)
    _login(client, user)
    user.is_active = False
    user.save(update_fields=["is_active"])

    response = client.get(HOME_URL)

    assert response.status_code == 302
    assert response["Location"].startswith(LOGIN_URL)
    assert "_auth_user_id" not in client.session


def test_forced_change_redirects_to_the_change_screen(client, make_user):
    user = make_user(password=PASSWORD)
    _login(client, user)
    _set_profile(user, must_change_password=True)

    response = client.get(HOME_URL)

    assert response.status_code == 302
    assert response["Location"] == CHANGE_URL

    screen = client.get(CHANGE_URL)
    assert screen.status_code == 200
    assert "Debes cambiar tu contraseña" in screen.content.decode()


def test_forced_change_keeps_health_and_logout_available(client, make_user):
    user = make_user(password=PASSWORD)
    _login(client, user)
    _set_profile(user, must_change_password=True)

    assert client.get(HEALTH_URL).status_code == 200
    assert client.post(LOGOUT_URL).status_code == 302


def test_forced_change_allows_navigation_after_clearing_the_flag(client, make_user):
    user = make_user(password=PASSWORD)
    _login(client, user)
    _set_profile(user, must_change_password=True)
    assert client.get(HOME_URL).status_code == 302

    _set_profile(user, must_change_password=False)

    response = client.get(HOME_URL)
    assert response.status_code == 200
    assert "Bienvenido a AgendaMedios" in response.content.decode()
