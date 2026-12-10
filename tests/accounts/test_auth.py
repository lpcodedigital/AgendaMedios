"""Pruebas de inicio y cierre de sesión."""

import pytest
from django.urls import reverse

from apps.audit.models import AuditEvent

pytestmark = pytest.mark.django_db

LOGIN_URL = reverse("accounts:login")
HOME_URL = reverse("accounts:home")
LOGOUT_URL = reverse("accounts:logout")
CREDENTIALS = {"username": "ana", "password": "Clave-segura-2026"}


def test_anonymous_user_is_redirected_to_login(client):
    response = client.get(HOME_URL)

    assert response.status_code == 302
    assert response["Location"].startswith(LOGIN_URL)
    assert "next=" in response["Location"]


def test_login_page_is_public(client):
    response = client.get(LOGIN_URL)

    assert response.status_code == 200
    assert "Iniciar sesión" in response.content.decode()


def test_successful_login_redirects_to_home(client, make_user):
    user = make_user(**CREDENTIALS)

    response = client.post(LOGIN_URL, CREDENTIALS)

    assert response.status_code == 302
    assert response["Location"] == HOME_URL
    assert client.session["_auth_user_id"] == str(user.pk)


def test_login_respects_a_local_next(client, make_user):
    make_user(**CREDENTIALS)

    response = client.post(f"{LOGIN_URL}?next={HOME_URL}", CREDENTIALS)

    assert response.status_code == 302
    assert response["Location"] == HOME_URL


def test_login_rejects_an_external_next(client, make_user):
    make_user(**CREDENTIALS)

    response = client.post(f"{LOGIN_URL}?next=https://evil.example/", CREDENTIALS)

    assert response.status_code == 302
    assert response["Location"] == HOME_URL


def test_invalid_credentials_use_the_same_generic_message(client, make_user):
    make_user(**CREDENTIALS)
    wrong_password = {"username": "ana", "password": "incorrecta"}
    unknown_user = {"username": "fantasma", "password": "incorrecta"}

    existing = client.post(LOGIN_URL, wrong_password)
    missing = client.post(LOGIN_URL, unknown_user)

    assert existing.status_code == 200
    assert missing.status_code == 200
    assert "Usuario o contraseña incorrectos." in existing.content.decode()
    assert "Usuario o contraseña incorrectos." in missing.content.decode()
    assert "inactiva" not in existing.content.decode().lower()
    assert "_auth_user_id" not in client.session


def test_inactive_user_cannot_login(client, make_user):
    make_user(is_active=False, **CREDENTIALS)

    response = client.post(LOGIN_URL, CREDENTIALS)

    assert response.status_code == 200
    assert "Usuario o contraseña incorrectos." in response.content.decode()
    assert "_auth_user_id" not in client.session


def test_logout_requires_post_and_ends_the_session(client, make_user):
    user = make_user(**CREDENTIALS)
    client.force_login(user)

    assert client.get(LOGOUT_URL).status_code == 405

    response = client.post(LOGOUT_URL)

    assert response.status_code == 302
    assert response["Location"] == LOGIN_URL
    assert client.get(HOME_URL).status_code == 302


def test_login_view_records_success_and_failure_events(client, make_user):
    make_user(**CREDENTIALS)

    client.post(LOGIN_URL, {"username": "ana", "password": "incorrecta"})
    client.post(LOGIN_URL, CREDENTIALS)

    failures = AuditEvent.objects.filter(
        action=AuditEvent.Action.LOGIN,
        result=AuditEvent.Result.FAILURE,
    )
    successes = AuditEvent.objects.filter(
        action=AuditEvent.Action.LOGIN,
        result=AuditEvent.Result.SUCCESS,
    )
    assert failures.count() == 1
    assert successes.count() == 1


def test_logout_view_records_an_event(client, make_user):
    user = make_user(**CREDENTIALS)
    client.force_login(user)

    client.post(LOGOUT_URL)

    event = AuditEvent.objects.get(action=AuditEvent.Action.LOGOUT)
    assert event.actor == user
    assert event.result == AuditEvent.Result.SUCCESS
