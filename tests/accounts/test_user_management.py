"""Pruebas de administración de usuarios, roles y protecciones."""

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from apps.accounts import roles
from apps.audit.models import AuditEvent

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
USER_MODEL = get_user_model()

LIST_URL = reverse("accounts:user_list")
CREATE_URL = reverse("accounts:user_create")
LOGIN_URL = reverse("accounts:login")
HOME_URL = reverse("accounts:home")


def _url(name, user):
    return reverse(f"accounts:{name}", args=[user.pk])


def _login(client, user, password=PASSWORD):
    assert client.login(username=user.username, password=password)


def _grant(user, role):
    roles.set_user_role(user, role)


def _admin(make_user):
    user = make_user()
    _grant(user, roles.ADMINISTRADOR)
    return user


def test_management_routes_require_authentication(client):
    response = client.get(LIST_URL)

    assert response.status_code == 302
    assert response["Location"].startswith(LOGIN_URL)


@pytest.mark.parametrize("role_name", [roles.EDITOR, roles.VISOR])
def test_non_admin_roles_are_denied_in_server(client, make_user, role_name):
    user = make_user()
    _grant(user, role_name)
    target = make_user()
    _login(client, user)

    assert client.get(LIST_URL).status_code == 403
    assert client.get(CREATE_URL).status_code == 403
    assert client.get(_url("user_detail", target)).status_code == 403
    assert client.get(_url("user_edit", target)).status_code == 403
    assert client.post(_url("user_deactivate", target)).status_code == 403
    assert client.post(_url("user_reactivate", target)).status_code == 403
    assert client.post(CREATE_URL, {"username": "intruso", "role": roles.EDITOR}).status_code == 403

    target.refresh_from_db()
    assert target.is_active is True
    assert not USER_MODEL.objects.filter(username="intruso").exists()
    assert AuditEvent.objects.filter(result=AuditEvent.Result.FAILURE).exists()


def test_admin_can_list_and_view_details_and_both_are_audited(client, make_user):
    admin = _admin(make_user)
    target = make_user()
    _login(client, admin)

    listing = client.get(LIST_URL)
    detail = client.get(_url("user_detail", target))

    assert listing.status_code == 200
    assert target.username in listing.content.decode()
    assert detail.status_code == 200
    assert target.username in detail.content.decode()
    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.VIEW_USERS,
            result=AuditEvent.Result.SUCCESS,
        ).count()
        == 2
    )


def test_admin_creates_user_with_temporary_password_and_mandatory_change(client, make_user):
    admin = _admin(make_user)
    _login(client, admin)

    response = client.post(CREATE_URL, {"username": "nueva", "role": roles.EDITOR})

    assert response.status_code == 200
    temporary_password = response.context["temporary_password"]
    target = USER_MODEL.objects.get(username="nueva")
    assert target.check_password(temporary_password)
    assert target.is_active is True
    assert target.profile.must_change_password is True
    assert roles.get_user_role(target) == roles.EDITOR
    assert "no-store" in response["Cache-Control"]
    assert all(temporary_password not in str(value) for value in client.session.values())

    event = AuditEvent.objects.get(
        action=AuditEvent.Action.CREATE_USER,
        result=AuditEvent.Result.SUCCESS,
    )
    assert event.actor == admin
    assert event.target_id == str(target.pk)
    assert temporary_password not in event.description


def test_created_password_is_not_visible_after_the_initial_response(client, make_user):
    admin = _admin(make_user)
    _login(client, admin)

    response = client.post(CREATE_URL, {"username": "efimera", "role": roles.EDITOR})
    temporary_password = response.context["temporary_password"]
    target = USER_MODEL.objects.get(username="efimera")

    detail = client.get(_url("user_detail", target))
    form = client.get(CREATE_URL)

    assert temporary_password not in detail.content.decode()
    assert temporary_password not in form.content.decode()
    assert all(temporary_password not in str(value) for value in client.session.values())


def test_create_rejects_a_duplicate_username_and_audits_the_failure(client, make_user):
    admin = _admin(make_user)
    make_user(username="repetido")
    _login(client, admin)

    response = client.post(CREATE_URL, {"username": "repetido", "role": roles.EDITOR})

    assert response.status_code == 200
    assert USER_MODEL.objects.filter(username="repetido").count() == 1
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.CREATE_USER,
        result=AuditEvent.Result.FAILURE,
    ).exists()


def test_create_rejects_an_unknown_role(client, make_user):
    admin = _admin(make_user)
    _login(client, admin)

    response = client.post(CREATE_URL, {"username": "sinrol", "role": "Superusuario"})

    assert response.status_code == 200
    assert not USER_MODEL.objects.filter(username="sinrol").exists()
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.CREATE_USER,
        result=AuditEvent.Result.FAILURE,
    ).exists()


def test_admin_edits_username_and_role_with_audit(client, make_user):
    admin = _admin(make_user)
    target = make_user(username="anterior")
    _grant(target, roles.EDITOR)
    _login(client, admin)

    response = client.post(
        _url("user_edit", target),
        {"username": "renombrado", "role": roles.ADMINISTRADOR},
    )

    assert response.status_code == 302
    assert response["Location"] == _url("user_detail", target)

    target.refresh_from_db()
    assert target.username == "renombrado"
    assert roles.get_user_role(target) == roles.ADMINISTRADOR
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.UPDATE_USER,
        result=AuditEvent.Result.SUCCESS,
    ).exists()
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.CHANGE_ROLE,
        result=AuditEvent.Result.SUCCESS,
    ).exists()


def test_edit_rejects_a_duplicate_username_without_changing_data(client, make_user):
    admin = _admin(make_user)
    make_user(username="ocupado")
    target = make_user(username="libre")
    _login(client, admin)

    response = client.post(
        _url("user_edit", target),
        {"username": "ocupado", "role": roles.EDITOR},
    )

    assert response.status_code == 200
    target.refresh_from_db()
    assert target.username == "libre"
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.UPDATE_USER,
        result=AuditEvent.Result.FAILURE,
    ).exists()


def test_deactivation_blocks_sessions_and_reactivation_allows_a_new_login(client, make_user):
    admin = _admin(make_user)
    target = make_user()
    _grant(target, roles.EDITOR)
    target_client = Client()
    _login(target_client, target)
    _login(client, admin)

    assert client.post(_url("user_deactivate", target)).status_code == 302

    target.refresh_from_db()
    target.profile.refresh_from_db()
    assert target.is_active is False
    assert target.profile.session_version == 1
    response = target_client.get(HOME_URL)
    assert response.status_code == 302
    assert response["Location"].startswith(LOGIN_URL)
    assert "_auth_user_id" not in target_client.session
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.DEACTIVATE_USER,
        result=AuditEvent.Result.SUCCESS,
    ).exists()

    assert client.post(_url("user_reactivate", target)).status_code == 302

    target.refresh_from_db()
    assert target.is_active is True
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.REACTIVATE_USER,
        result=AuditEvent.Result.SUCCESS,
    ).exists()
    assert target_client.login(username=target.username, password=PASSWORD)


def test_admin_cannot_deactivate_itself(client, make_user):
    admin = _admin(make_user)
    _login(client, admin)

    response = client.post(_url("user_deactivate", admin))

    assert response.status_code == 302
    admin.refresh_from_db()
    assert admin.is_active is True
    event = AuditEvent.objects.get(
        action=AuditEvent.Action.DEACTIVATE_USER,
        result=AuditEvent.Result.FAILURE,
    )
    assert event.actor == admin
    assert event.target_id == str(admin.pk)


def test_last_active_admin_cannot_be_deactivated(client, make_user):
    superuser = make_user(is_staff=True, is_superuser=True)
    admin = _admin(make_user)
    _login(client, superuser)

    client.post(_url("user_deactivate", admin))

    admin.refresh_from_db()
    assert admin.is_active is True
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.DEACTIVATE_USER,
        result=AuditEvent.Result.FAILURE,
    ).exists()


def test_last_active_admin_cannot_lose_the_administrator_role(client, make_user):
    admin = _admin(make_user)
    _login(client, admin)

    response = client.post(
        _url("user_edit", admin),
        {"username": admin.username, "role": roles.EDITOR},
    )

    assert response.status_code == 200
    assert roles.get_user_role(admin) == roles.ADMINISTRADOR
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.UPDATE_USER,
        result=AuditEvent.Result.FAILURE,
    ).exists()


def test_a_second_active_admin_allows_deactivation(client, make_user):
    admin = _admin(make_user)
    second_admin = _admin(make_user)
    _login(client, admin)

    client.post(_url("user_deactivate", second_admin))

    second_admin.refresh_from_db()
    assert second_admin.is_active is False


def test_deactivation_and_reactivation_require_post(client, make_user):
    admin = _admin(make_user)
    target = make_user()
    _login(client, admin)

    assert client.get(_url("user_deactivate", target)).status_code == 405
    assert client.get(_url("user_reactivate", target)).status_code == 405


def test_missing_user_is_not_found_and_audited(client, make_user):
    admin = _admin(make_user)
    _login(client, admin)

    response = client.get(reverse("accounts:user_detail", args=[999999]))

    assert response.status_code == 404
    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.VIEW_USERS,
        result=AuditEvent.Result.FAILURE,
    ).exists()
