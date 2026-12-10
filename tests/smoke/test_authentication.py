"""Humo de integración de autenticación, roles, cambio obligatorio y auditoría.

Estas pruebas usan exclusivamente credenciales desechables generadas en tiempo
de ejecución. No leen `.env`, no reutilizan cuentas reales y no registran
contraseñas en la auditoría.
"""

import secrets
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client
from django.urls import NoReverseMatch, reverse

from apps.accounts import roles
from apps.accounts.services import SESSION_VERSION_KEY
from apps.audit.models import AuditEvent

pytestmark = pytest.mark.django_db

USER_MODEL = get_user_model()

LOGIN_URL = reverse("accounts:login")
LOGOUT_URL = reverse("accounts:logout")
HOME_URL = reverse("accounts:home")
CHANGE_URL = reverse("accounts:password_change")
HEALTH_URL = reverse("health")
USERS_URL = reverse("accounts:user_list")
AUDIT_URL = reverse("audit:event_list")
CREATE_URL = reverse("accounts:user_create")

GENERIC_ERROR = "Usuario o contraseña incorrectos."
DISPOSABLE_PASSWORD_MARKER = "Clave"


def _password():
    """Genera una contraseña desechable que cumple los validadores activos."""
    return f"{DISPOSABLE_PASSWORD_MARKER}-{secrets.token_urlsafe(18)}-2026"


def _username(prefix="smoke"):
    return f"{prefix}-{secrets.token_hex(4)}"


@pytest.fixture
def make_user(db):
    """Crea usuarios con rol opcional y contraseña desechable conocida."""

    def _make_user(*, role=None, password=None, **overrides):
        username = overrides.pop("username", _username())
        password = password or _password()
        user = USER_MODEL.objects.create_user(
            username=username,
            password=password,
            **overrides,
        )
        if role is not None:
            roles.set_user_role(user, role)
        user.smoke_password = password
        return user

    return _make_user


def _login(client, user, password=None):
    assert client.login(username=user.username, password=password or user.smoke_password)


def _set_profile(user, **fields):
    profile = user.profile
    for name, value in fields.items():
        setattr(profile, name, value)
    profile.save(update_fields=[*fields, "updated_at"])
    return profile


def _event_text(event):
    return " ".join(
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


def _assert_not_recorded(value):
    """Comprueba que un valor sensible no aparece en ningún evento."""
    for event in AuditEvent.objects.all():
        assert value not in _event_text(event)


def _configure_initial_accounts(monkeypatch):
    """Configura cuentas iniciales con credenciales desechables."""
    specs = {
        roles.ADMINISTRADOR: ("smoke-admin", "INITIAL_ADMIN"),
        roles.EDITOR: ("smoke-editor", "INITIAL_EDITOR"),
        roles.VISOR: ("smoke-visor", "INITIAL_VISOR"),
    }
    passwords = {role: _password() for role in specs}
    for role, (username, prefix) in specs.items():
        monkeypatch.setenv(f"{prefix}_USERNAME", username)
        monkeypatch.setenv(f"{prefix}_PASSWORD", passwords[role])
    return specs, passwords


def test_only_health_and_login_are_public(client):
    assert client.get(HEALTH_URL).status_code == 200
    assert client.get(HEALTH_URL).json() == {"status": "ok"}
    assert client.get(LOGIN_URL).status_code == 200

    for protected_url in (HOME_URL, CHANGE_URL, USERS_URL, AUDIT_URL):
        response = client.get(protected_url)
        assert response.status_code == 302
        assert response["Location"].startswith(LOGIN_URL)


def test_login_logout_uses_generic_errors_and_leaves_audit(client, make_user):
    user = make_user()
    wrong_password = _password()

    failed = client.post(
        LOGIN_URL,
        {"username": user.username, "password": wrong_password},
    )
    unknown = client.post(
        LOGIN_URL,
        {"username": _username("fantasma"), "password": wrong_password},
    )

    assert failed.status_code == 200
    assert unknown.status_code == 200
    assert GENERIC_ERROR in failed.content.decode()
    assert GENERIC_ERROR in unknown.content.decode()
    assert "_auth_user_id" not in client.session

    success = client.post(
        LOGIN_URL,
        {"username": user.username, "password": user.smoke_password},
    )

    assert success.status_code == 302
    assert success["Location"] == HOME_URL
    assert client.session[SESSION_VERSION_KEY] == user.profile.session_version
    assert client.get(HOME_URL).status_code == 200

    assert client.get(LOGOUT_URL).status_code == 405
    logged_out = client.post(LOGOUT_URL)
    assert logged_out.status_code == 302
    assert logged_out["Location"] == LOGIN_URL
    assert client.get(HOME_URL).status_code == 302

    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.LOGIN,
            result=AuditEvent.Result.FAILURE,
        ).count()
        == 2
    )
    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.LOGIN,
            result=AuditEvent.Result.SUCCESS,
            actor=user,
        ).count()
        == 1
    )
    assert AuditEvent.objects.filter(action=AuditEvent.Action.LOGOUT, actor=user).exists()

    _assert_not_recorded(user.smoke_password)
    _assert_not_recorded(wrong_password)


def test_inactive_account_cannot_authenticate(client, make_user):
    user = make_user(is_active=False)

    response = client.post(
        LOGIN_URL,
        {"username": user.username, "password": user.smoke_password},
    )

    assert response.status_code == 200
    assert GENERIC_ERROR in response.content.decode()
    assert "_auth_user_id" not in client.session


def test_initial_accounts_get_roles_and_can_login_without_forced_change(monkeypatch):
    specs, passwords = _configure_initial_accounts(monkeypatch)
    output = StringIO()

    call_command("provision_initial_users", stdout=output)

    rendered = output.getvalue()
    assert USER_MODEL.objects.count() == 3

    for role, (username, _prefix) in specs.items():
        user = USER_MODEL.objects.get(username=username)
        assert roles.get_user_role(user) == role
        assert user.check_password(passwords[role])
        assert user.profile.must_change_password is False

        account_client = Client()
        assert account_client.login(username=username, password=passwords[role])
        assert account_client.get(HOME_URL).status_code == 200

        assert passwords[role] not in rendered
        _assert_not_recorded(passwords[role])


def test_role_matrix_is_enforced_on_the_server(client, make_user):
    admin = make_user(role=roles.ADMINISTRADOR)
    editor = make_user(role=roles.EDITOR)
    visor = make_user(role=roles.VISOR)

    _login(client, admin)
    assert client.get(HOME_URL).status_code == 200
    assert client.get(USERS_URL).status_code == 200
    assert client.get(AUDIT_URL).status_code == 200

    for non_admin in (editor, visor):
        non_admin_client = Client()
        _login(non_admin_client, non_admin)

        assert non_admin_client.get(HOME_URL).status_code == 200
        assert non_admin_client.get(USERS_URL).status_code == 403
        assert non_admin_client.get(CREATE_URL).status_code == 403
        assert (
            non_admin_client.get(
                reverse("accounts:user_detail", args=[admin.pk]),
            ).status_code
            == 403
        )
        assert non_admin_client.get(AUDIT_URL).status_code == 403

        assert (
            AuditEvent.objects.filter(
                actor=non_admin,
                action=AuditEvent.Action.VIEW_USERS,
                result=AuditEvent.Result.FAILURE,
            ).count()
            == 2
        )

    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.VIEW_AUDIT,
            result=AuditEvent.Result.FAILURE,
        ).count()
        == 2
    )


def test_audit_query_is_single_admin_only_and_read_only(client, make_user):
    admin = make_user(role=roles.ADMINISTRADOR)
    _login(client, admin)

    assert client.get(AUDIT_URL).status_code == 200
    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.VIEW_AUDIT,
            result=AuditEvent.Result.SUCCESS,
        ).count()
        == 1
    )

    assert client.get(AUDIT_URL).status_code == 200
    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.VIEW_AUDIT,
            result=AuditEvent.Result.SUCCESS,
        ).count()
        == 2
    )

    event = AuditEvent.objects.exclude(action=AuditEvent.Action.VIEW_AUDIT).first()
    detail = client.get(reverse("audit:event_detail", args=[event.pk]))
    assert detail.status_code == 200
    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.VIEW_AUDIT,
            result=AuditEvent.Result.SUCCESS,
        ).count()
        == 3
    )

    for read_only_route in (
        "audit:event_create",
        "audit:event_edit",
        "audit:event_delete",
    ):
        with pytest.raises(NoReverseMatch):
            reverse(read_only_route)


def test_forced_change_blocks_and_then_restores_operational_access(client, make_user):
    user = make_user()
    _login(client, user)
    _set_profile(user, must_change_password=True)

    blocked = client.get(HOME_URL)
    assert blocked.status_code == 302
    assert blocked["Location"] == CHANGE_URL
    assert client.get(USERS_URL).status_code == 302
    assert "Debes cambiar tu contraseña" in client.get(CHANGE_URL).content.decode()
    assert client.get(HEALTH_URL).status_code == 200
    assert client.post(LOGOUT_URL).status_code == 302

    _login(client, user)
    new_password = _password()
    changed = client.post(
        CHANGE_URL,
        {
            "old_password": user.smoke_password,
            "new_password1": new_password,
            "new_password2": new_password,
        },
    )

    assert changed.status_code == 302
    assert changed["Location"] == HOME_URL
    user.refresh_from_db()
    assert user.check_password(new_password)
    assert not user.check_password(user.smoke_password)
    assert user.profile.must_change_password is False
    assert client.get(HOME_URL).status_code == 200

    stale_client = Client()
    stale = stale_client.post(
        LOGIN_URL,
        {"username": user.username, "password": user.smoke_password},
    )
    assert stale.status_code == 200
    assert GENERIC_ERROR in stale.content.decode()
    assert "_auth_user_id" not in stale_client.session

    _assert_not_recorded(user.smoke_password)
    _assert_not_recorded(new_password)


def test_administrative_reset_forces_change_and_shows_temporary_once(client, make_user):
    admin = make_user(role=roles.ADMINISTRADOR)
    target = make_user(role=roles.EDITOR)
    _login(client, admin)

    response = client.post(reverse("accounts:password_reset", args=[target.pk]))

    assert response.status_code == 200
    temporary_password = response.context["temporary_password"]
    assert "no-store" in response["Cache-Control"]

    target.refresh_from_db()
    assert target.check_password(temporary_password)
    assert target.profile.must_change_password is True
    reset_event = AuditEvent.objects.get(
        action=AuditEvent.Action.RESET_PASSWORD,
        result=AuditEvent.Result.SUCCESS,
    )
    assert temporary_password not in _event_text(reset_event)

    detail = client.get(reverse("accounts:user_detail", args=[target.pk]))
    assert temporary_password not in detail.content.decode()

    target_client = Client()
    assert target_client.login(username=target.username, password=temporary_password)
    forced = target_client.get(HOME_URL)
    assert forced.status_code == 302
    assert forced["Location"] == CHANGE_URL
    assert target_client.get(HEALTH_URL).status_code == 200

    new_password = _password()
    changed = target_client.post(
        CHANGE_URL,
        {
            "old_password": temporary_password,
            "new_password1": new_password,
            "new_password2": new_password,
        },
    )
    assert changed.status_code == 302
    assert changed["Location"] == HOME_URL

    target.refresh_from_db()
    assert target.check_password(new_password)
    assert not target.check_password(temporary_password)
    assert target.profile.must_change_password is False
    assert target_client.get(HOME_URL).status_code == 200

    stale_client = Client()
    stale = stale_client.post(
        LOGIN_URL,
        {"username": target.username, "password": temporary_password},
    )
    assert stale.status_code == 200
    assert GENERIC_ERROR in stale.content.decode()
    assert "_auth_user_id" not in stale_client.session

    assert AuditEvent.objects.filter(
        action=AuditEvent.Action.CHANGE_PASSWORD,
        result=AuditEvent.Result.SUCCESS,
        actor=target,
    ).exists()
    _assert_not_recorded(temporary_password)
    _assert_not_recorded(new_password)
