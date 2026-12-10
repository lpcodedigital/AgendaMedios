"""Pruebas de las vistas de consulta de auditoría."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone

from apps.accounts import roles
from apps.audit.models import AuditEvent
from apps.audit.services import record_event

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
LIST_URL = reverse("audit:event_list")
LOGIN_URL = reverse("accounts:login")

USER_MODEL = get_user_model()


def _detail_url(event):
    return reverse("audit:event_detail", args=[event.pk])


def _login(client, user):
    assert client.login(username=user.username, password=PASSWORD)


def _admin(make_user):
    user = make_user()
    roles.set_user_role(user, roles.ADMINISTRADOR)
    return user


def _record(
    *,
    action=AuditEvent.Action.CREATE_USER,
    module=AuditEvent.Module.ACCOUNTS,
    result=AuditEvent.Result.SUCCESS,
    actor=None,
    description="evento de prueba",
):
    return record_event(
        action=action,
        module=module,
        result=result,
        actor=actor,
        target_type="user",
        target_id="1",
        description=description,
    )


def test_audit_list_requires_authentication(client):
    response = client.get(LIST_URL)

    assert response.status_code == 302
    assert response["Location"].startswith(LOGIN_URL)


@pytest.mark.parametrize("role_name", [roles.EDITOR, roles.VISOR])
def test_non_admin_roles_are_denied_and_audited(client, make_user, role_name):
    user = make_user()
    roles.set_user_role(user, role_name)
    event = _record(actor=user)
    _login(client, user)

    assert client.get(LIST_URL).status_code == 403
    assert client.get(_detail_url(event)).status_code == 403
    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.VIEW_AUDIT,
            result=AuditEvent.Result.FAILURE,
        ).count()
        == 2
    )


def test_admin_lists_events_and_the_query_is_audited_once(client, make_user):
    admin = _admin(make_user)
    event = _record(actor=admin)
    _login(client, admin)

    assert AuditEvent.objects.filter(action=AuditEvent.Action.VIEW_AUDIT).count() == 0

    response = client.get(LIST_URL)

    assert response.status_code == 200
    assert any(listed.pk == event.pk for listed in response.context["events"])

    access = AuditEvent.objects.get(
        action=AuditEvent.Action.VIEW_AUDIT,
        result=AuditEvent.Result.SUCCESS,
    )
    assert access.actor == admin
    assert access.module == AuditEvent.Module.AUDIT


def test_admin_views_detail_and_the_query_is_audited(client, make_user):
    admin = _admin(make_user)
    event = _record(actor=admin, description="detalle auditado")
    _login(client, admin)

    response = client.get(_detail_url(event))

    assert response.status_code == 200
    assert "detalle auditado" in response.content.decode()

    access = AuditEvent.objects.get(
        action=AuditEvent.Action.VIEW_AUDIT,
        result=AuditEvent.Result.SUCCESS,
    )
    assert access.actor == admin
    assert access.target_id == str(event.pk)


def test_missing_event_returns_404_and_is_audited(client, make_user):
    admin = _admin(make_user)
    _login(client, admin)

    response = client.get(reverse("audit:event_detail", args=[999999]))

    assert response.status_code == 404
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.VIEW_AUDIT,
        result=AuditEvent.Result.FAILURE,
        target_id="999999",
    ).exists()


def test_filters_by_controlled_fields_and_actor(client, make_user):
    admin = _admin(make_user)
    actor_one = make_user(username="actor-uno")
    actor_two = make_user(username="actor-dos")
    _record(
        action=AuditEvent.Action.LOGIN,
        module=AuditEvent.Module.AUTHENTICATION,
        result=AuditEvent.Result.SUCCESS,
        actor=actor_one,
        description="evento-uno",
    )
    _record(
        action=AuditEvent.Action.CREATE_USER,
        module=AuditEvent.Module.ACCOUNTS,
        result=AuditEvent.Result.FAILURE,
        actor=actor_two,
        description="evento-dos",
    )
    _login(client, admin)

    by_action = client.get(LIST_URL, {"action": "LOGIN"}).context["events"]
    assert all(event.action == AuditEvent.Action.LOGIN for event in by_action)
    assert any(event.actor_id == actor_one.pk for event in by_action)

    by_module = client.get(LIST_URL, {"module": "ACCOUNTS"}).context["events"]
    assert all(event.module == AuditEvent.Module.ACCOUNTS for event in by_module)
    assert any(event.action == AuditEvent.Action.CREATE_USER for event in by_module)

    by_result = client.get(LIST_URL, {"result": "FAILURE"}).context["events"]
    assert all(event.result == AuditEvent.Result.FAILURE for event in by_result)
    assert any(event.actor_id == actor_two.pk for event in by_result)

    by_actor = client.get(LIST_URL, {"actor": "actor-uno"}).context["events"]
    assert all(event.actor_id == actor_one.pk for event in by_actor)


def test_filters_accept_a_date_range(client, make_user):
    admin = _admin(make_user)
    event = _record(actor=admin)
    _login(client, admin)
    today = timezone.localdate().isoformat()

    response = client.get(LIST_URL, {"date_from": today, "date_to": today})

    assert response.status_code == 200
    assert any(listed.pk == event.pk for listed in response.context["events"])


def test_invalid_filters_are_ignored(client, make_user):
    admin = _admin(make_user)
    event = _record(actor=admin)
    _login(client, admin)

    response = client.get(
        LIST_URL,
        {
            "date_from": "no-es-fecha",
            "date_to": "tampoco",
            "action": "INVENTADA",
            "module": "INVENTADO",
            "result": "INVENTADO",
        },
    )

    assert response.status_code == 200
    assert any(listed.pk == event.pk for listed in response.context["events"])


def test_audit_views_are_read_only(client, make_user):
    admin = _admin(make_user)
    event = _record(actor=admin)
    _login(client, admin)

    assert client.post(LIST_URL).status_code == 405
    assert client.post(_detail_url(event)).status_code == 405
