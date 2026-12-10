"""Pruebas de las señales de autenticación auditadas."""

import pytest
from django.contrib.auth.signals import (
    user_logged_in,
    user_logged_out,
    user_login_failed,
)
from django.test import RequestFactory

from apps.audit.models import AuditEvent

pytestmark = pytest.mark.django_db


def test_successful_login_signal_records_an_event(make_user):
    user = make_user()
    request = RequestFactory().post("/accounts/login/")

    user_logged_in.send(sender=user.__class__, request=request, user=user)

    event = AuditEvent.objects.get()
    assert event.action == AuditEvent.Action.LOGIN
    assert event.module == AuditEvent.Module.AUTHENTICATION
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.actor == user
    assert event.target_type == "user"
    assert event.target_id == str(user.pk)


def test_logout_signal_records_an_event(make_user):
    user = make_user()
    request = RequestFactory().post("/accounts/logout/")

    user_logged_out.send(sender=user.__class__, request=request, user=user)

    event = AuditEvent.objects.get()
    assert event.action == AuditEvent.Action.LOGOUT
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.actor == user


def test_anonymous_logout_is_recorded_without_actor():
    request = RequestFactory().post("/accounts/logout/")

    user_logged_out.send(sender=None, request=request, user=None)

    event = AuditEvent.objects.get()
    assert event.action == AuditEvent.Action.LOGOUT
    assert event.actor is None


def test_failed_login_signal_records_failure_without_password():
    secret = "Clave-que-no-debe-registrarse-2026"
    request = RequestFactory().post("/accounts/login/")

    user_login_failed.send(
        sender="django.contrib.auth.backends.ModelBackend",
        credentials={"username": "ana", "password": secret},
        request=request,
    )

    event = AuditEvent.objects.get()
    assert event.action == AuditEvent.Action.LOGIN
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor is None
    assert event.target_type == "username"
    assert event.target_id == "ana"
    assert secret not in event.description
    assert secret not in event.target_id
    assert secret not in event.target_type
    assert secret not in str(event)


def test_client_login_records_success(client, make_user):
    user = make_user()

    assert client.login(username=user.username, password="Clave-segura-2026")

    event = AuditEvent.objects.get()
    assert event.action == AuditEvent.Action.LOGIN
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.actor == user


def test_client_failed_login_records_failure(client):
    secret = "Clave-que-no-debe-registrarse-2026"

    assert not client.login(username="fantasma", password=secret)

    event = AuditEvent.objects.get()
    assert event.action == AuditEvent.Action.LOGIN
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor is None


def test_login_signal_without_session_still_records_an_event(make_user):
    user = make_user()
    request = RequestFactory().post("/accounts/login/")

    user_logged_in.send(sender=user.__class__, request=request, user=user)

    event = AuditEvent.objects.get()
    assert event.action == AuditEvent.Action.LOGIN
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.actor == user


def test_logout_view_records_the_authenticated_actor(client, make_user):
    user = make_user()

    assert client.login(username=user.username, password="Clave-segura-2026")
    assert client.post("/accounts/logout/").status_code == 302

    event = AuditEvent.objects.get(action=AuditEvent.Action.LOGOUT)
    assert event.actor == user
    assert event.result == AuditEvent.Result.SUCCESS
