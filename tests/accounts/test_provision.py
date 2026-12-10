"""Pruebas del aprovisionamiento idempotente de cuentas iniciales."""

from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts import roles

pytestmark = pytest.mark.django_db

USER_MODEL = get_user_model()

ADMIN_PASSWORD = "Faro-9-Tinta-2026!"
EDITOR_PASSWORD = "Lima-7-Cobre-2026!"
VISOR_PASSWORD = "Nube-4-Sable-2026!"
NEW_ADMIN_PASSWORD = "Rio-8-Marea-2026!"
NEW_EDITOR_PASSWORD = "Sol-3-Brisa-2026!"
NEW_VISOR_PASSWORD = "Luna-5-Cedro-2026!"


def _configure(
    monkeypatch,
    *,
    admin_user="admin",
    editor_user="editor",
    visor_user="visor",
    admin_password=ADMIN_PASSWORD,
    editor_password=EDITOR_PASSWORD,
    visor_password=VISOR_PASSWORD,
):
    monkeypatch.setenv("INITIAL_ADMIN_USERNAME", admin_user)
    monkeypatch.setenv("INITIAL_ADMIN_PASSWORD", admin_password)
    monkeypatch.setenv("INITIAL_EDITOR_USERNAME", editor_user)
    monkeypatch.setenv("INITIAL_EDITOR_PASSWORD", editor_password)
    monkeypatch.setenv("INITIAL_VISOR_USERNAME", visor_user)
    monkeypatch.setenv("INITIAL_VISOR_PASSWORD", visor_password)


def _provision():
    output = StringIO()
    call_command("provision_initial_users", stdout=output)
    return output.getvalue()


def test_provision_creates_one_account_per_role_without_mandatory_change(monkeypatch):
    _configure(monkeypatch)

    output = _provision()

    admin = USER_MODEL.objects.get(username="admin")
    editor = USER_MODEL.objects.get(username="editor")
    visor = USER_MODEL.objects.get(username="visor")

    assert roles.get_user_role(admin) == roles.ADMINISTRADOR
    assert roles.get_user_role(editor) == roles.EDITOR
    assert roles.get_user_role(visor) == roles.VISOR

    assert admin.check_password(ADMIN_PASSWORD)
    assert editor.check_password(EDITOR_PASSWORD)
    assert visor.check_password(VISOR_PASSWORD)

    assert admin.profile.must_change_password is False
    assert editor.profile.must_change_password is False
    assert visor.profile.must_change_password is False

    for password in (ADMIN_PASSWORD, EDITOR_PASSWORD, VISOR_PASSWORD):
        assert password not in output


def test_provision_is_idempotent_and_keeps_password_hashes(monkeypatch):
    _configure(monkeypatch)
    _provision()
    before = {user.username: user.password for user in USER_MODEL.objects.all()}

    _configure(
        monkeypatch,
        admin_password=NEW_ADMIN_PASSWORD,
        editor_password=NEW_EDITOR_PASSWORD,
        visor_password=NEW_VISOR_PASSWORD,
    )
    _provision()

    after = {user.username: user.password for user in USER_MODEL.objects.all()}
    assert after == before
    assert USER_MODEL.objects.count() == 3

    admin = USER_MODEL.objects.get(username="admin")
    assert admin.check_password(ADMIN_PASSWORD)
    assert not admin.check_password(NEW_ADMIN_PASSWORD)


def test_provision_accepts_configurable_usernames(monkeypatch):
    _configure(
        monkeypatch,
        admin_user="raiz",
        editor_user="redactor",
        visor_user="lector",
    )

    _provision()

    assert roles.get_user_role(USER_MODEL.objects.get(username="raiz")) == roles.ADMINISTRADOR
    assert roles.get_user_role(USER_MODEL.objects.get(username="redactor")) == roles.EDITOR
    assert roles.get_user_role(USER_MODEL.objects.get(username="lector")) == roles.VISOR


def test_provision_fails_without_password_for_a_new_account(monkeypatch):
    _configure(monkeypatch, visor_password="")

    with pytest.raises(CommandError) as excinfo:
        _provision()

    assert "INITIAL_VISOR_PASSWORD" in str(excinfo.value)
    assert USER_MODEL.objects.count() == 0


def test_provision_does_not_overwrite_an_existing_password(monkeypatch):
    existing = USER_MODEL.objects.create_user(
        username="admin",
        password=ADMIN_PASSWORD,
    )
    roles.set_user_role(existing, roles.ADMINISTRADOR)
    _configure(monkeypatch, admin_password=NEW_ADMIN_PASSWORD)

    _provision()

    existing.refresh_from_db()
    assert existing.check_password(ADMIN_PASSWORD)
    assert not existing.check_password(NEW_ADMIN_PASSWORD)


def test_provision_rejects_a_weak_new_password(monkeypatch):
    _configure(monkeypatch, admin_password="corta")

    with pytest.raises(CommandError) as excinfo:
        _provision()

    assert "INITIAL_ADMIN_PASSWORD" not in str(excinfo.value)
    assert ADMIN_PASSWORD not in str(excinfo.value)
    assert USER_MODEL.objects.count() == 0


def test_provision_rejects_duplicate_usernames(monkeypatch):
    _configure(monkeypatch, admin_user="mismo", editor_user="mismo")

    with pytest.raises(CommandError):
        _provision()

    assert USER_MODEL.objects.count() == 0


def test_provision_rejects_an_existing_account_with_another_role(monkeypatch):
    existing = USER_MODEL.objects.create_user(
        username="admin",
        password=ADMIN_PASSWORD,
    )
    roles.set_user_role(existing, roles.EDITOR)
    _configure(monkeypatch)

    with pytest.raises(CommandError):
        _provision()

    assert roles.get_user_role(existing) == roles.EDITOR
    assert USER_MODEL.objects.count() == 1


def test_provision_assigns_a_role_to_an_existing_account_without_one(monkeypatch):
    existing = USER_MODEL.objects.create_user(
        username="admin",
        password=ADMIN_PASSWORD,
    )
    _configure(monkeypatch)

    _provision()

    existing.refresh_from_db()
    assert roles.get_user_role(existing) == roles.ADMINISTRADOR
    assert existing.check_password(ADMIN_PASSWORD)


def test_provision_rejects_an_existing_account_with_multiple_roles(monkeypatch):
    existing = USER_MODEL.objects.create_user(
        username="admin",
        password=ADMIN_PASSWORD,
    )
    existing.groups.add(
        Group.objects.get(name=roles.ADMINISTRADOR),
        Group.objects.get(name=roles.EDITOR),
    )
    _configure(monkeypatch)

    with pytest.raises(CommandError):
        _provision()

    assert existing.groups.filter(name__in=roles.ROLE_NAMES).count() == 2
