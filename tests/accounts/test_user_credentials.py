"""Pruebas de credenciales temporales emitidas desde la administración."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.test import Client
from django.urls import reverse

from apps.accounts import roles
from apps.audit.models import AuditEvent

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
USER_MODEL = get_user_model()
CREATE_URL = reverse("accounts:user_create")
HOME_URL = reverse("accounts:home")
CHANGE_URL = reverse("accounts:password_change")


def _admin(make_user):
    user = make_user()
    roles.set_user_role(user, roles.ADMINISTRADOR)
    return user


def _create_user(client, username, role=roles.EDITOR):
    return client.post(CREATE_URL, {"username": username, "role": role})


def _event_text(events):
    return " ".join(
        " ".join(
            [
                str(event.actor_id or ""),
                event.action,
                event.module,
                event.result,
                event.target_type,
                event.target_id,
                event.description,
            ]
        )
        for event in events
    )


def test_created_temporary_password_meets_the_active_validators(client, make_user):
    admin = _admin(make_user)
    assert client.login(username=admin.username, password=PASSWORD)

    response = _create_user(client, "validada")

    target = USER_MODEL.objects.get(username="validada")
    temporary_password = response.context["temporary_password"]
    validate_password(temporary_password, user=target)
    assert target.check_password(temporary_password)


def test_new_account_must_change_the_password_before_operating(client, make_user):
    admin = _admin(make_user)
    assert client.login(username=admin.username, password=PASSWORD)
    response = _create_user(client, "obligada", role=roles.ADMINISTRADOR)
    temporary_password = response.context["temporary_password"]

    new_client = Client()
    assert new_client.login(username="obligada", password=temporary_password)

    response = new_client.get(HOME_URL)
    assert response.status_code == 302
    assert response["Location"] == CHANGE_URL

    response = new_client.get(reverse("accounts:user_list"))
    assert response.status_code == 302
    assert response["Location"] == CHANGE_URL


def test_temporary_password_is_absent_from_urls_and_later_responses(client, make_user):
    admin = _admin(make_user)
    assert client.login(username=admin.username, password=PASSWORD)

    response = _create_user(client, "sinfuga")

    temporary_password = response.context["temporary_password"]
    target = USER_MODEL.objects.get(username="sinfuga")
    assert temporary_password not in response.wsgi_request.get_full_path()
    assert temporary_password not in response["Content-Type"]
    assert "Location" not in response

    detail = client.get(reverse("accounts:user_detail", args=[target.pk]))
    assert temporary_password not in detail.content.decode()


def test_creation_does_not_log_or_audit_the_temporary_password(caplog, client, make_user):
    admin = _admin(make_user)
    assert client.login(username=admin.username, password=PASSWORD)

    with caplog.at_level("DEBUG"):
        response = _create_user(client, "silenciosa")

    temporary_password = response.context["temporary_password"]
    events = AuditEvent.objects.all()
    assert temporary_password not in caplog.text
    assert temporary_password not in _event_text(events)


def test_creation_audits_the_actor_and_the_new_account(client, make_user):
    admin = _admin(make_user)
    assert client.login(username=admin.username, password=PASSWORD)

    _create_user(client, "auditada")

    target = USER_MODEL.objects.get(username="auditada")
    event = AuditEvent.objects.get(
        action=AuditEvent.Action.CREATE_USER,
        result=AuditEvent.Result.SUCCESS,
    )
    assert event.actor == admin
    assert event.target_id == str(target.pk)
    assert event.target_type == "user"


def test_created_account_has_exactly_one_role(client, make_user):
    admin = _admin(make_user)
    assert client.login(username=admin.username, password=PASSWORD)

    _create_user(client, "conrol", role=roles.VISOR)

    target = USER_MODEL.objects.get(username="conrol")
    assert target.groups.filter(name__in=roles.ROLE_NAMES).count() == 1
    assert roles.get_user_role(target) == roles.VISOR
    assert not target.has_perm("accounts.manage_users")
