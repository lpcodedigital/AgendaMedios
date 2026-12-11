"""Pruebas de la definición de roles y la sincronización de grupos."""

import pytest
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import ImproperlyConfigured

from apps.accounts import roles


def test_role_names_are_centralized():
    assert roles.ROLE_NAMES == ("Administrador", "Editor", "Visor")
    assert set(roles.ROLE_PERMISSIONS) == set(roles.ROLE_NAMES)


@pytest.mark.django_db
def test_sync_creates_the_three_role_groups():
    assert Group.objects.filter(name__in=roles.ROLE_NAMES).count() == 3


@pytest.mark.django_db
def test_administrator_permissions_are_exact():
    administrator = Group.objects.get(name=roles.ADMINISTRADOR)

    permissions = set(administrator.permissions.values_list("content_type__app_label", "codename"))

    assert permissions == {
        ("accounts", "manage_users"),
        ("audit", "view_audit"),
        ("directory", "view_directoryentry"),
        ("directory", "add_directoryentry"),
        ("directory", "change_directoryentry"),
        ("directory", "delete_directoryentry"),
        ("payments", "view_payment"),
        ("payments", "add_payment"),
        ("payments", "change_payment"),
        ("payments", "delete_payment"),
    }


@pytest.mark.django_db
def test_editor_and_visor_have_only_operational_permissions():
    for role_name in (roles.EDITOR, roles.VISOR):
        permissions = Group.objects.get(name=role_name).permissions
        assert set(permissions.values_list("content_type__app_label", flat=True)) == {
            "directory",
            "payments",
        }
        assert not permissions.filter(content_type__app_label__in=["accounts", "audit"]).exists()


@pytest.mark.django_db
def test_sync_is_idempotent():
    roles.sync_role_groups()
    roles.sync_role_groups()

    assert Group.objects.filter(name__in=roles.ROLE_NAMES).count() == 3
    assert Group.objects.get(name=roles.ADMINISTRADOR).permissions.count() == 10


@pytest.mark.django_db
def test_sync_removes_stale_permissions():
    editor = Group.objects.get(name=roles.EDITOR)
    extra = Permission.objects.get(
        content_type__app_label="accounts",
        codename="view_userprofile",
    )
    editor.permissions.add(extra)

    roles.sync_role_groups()

    assert not editor.permissions.filter(content_type__app_label="accounts").exists()
    assert editor.permissions.count() == 6


@pytest.mark.django_db
def test_role_permissions_are_inherited_by_group_members(make_user):
    user = make_user()
    user.groups.add(Group.objects.get(name=roles.ADMINISTRADOR))

    assert user.has_perm("accounts.manage_users")
    assert user.has_perm("audit.view_audit")
    assert user.has_perm("directory.delete_directoryentry")
    assert user.has_perm("payments.delete_payment")


@pytest.mark.django_db
def test_editor_and_visor_do_not_inherit_administrative_permissions(make_user):
    for role_name in (roles.EDITOR, roles.VISOR):
        user = make_user()
        user.groups.add(Group.objects.get(name=role_name))

        assert not user.has_perm("accounts.manage_users")
        assert not user.has_perm("audit.view_audit")
        assert not user.has_perm("payments.delete_payment")


@pytest.mark.django_db
def test_set_user_role_replaces_the_previous_role(make_user):
    user = make_user()

    roles.set_user_role(user, roles.EDITOR)
    roles.set_user_role(user, roles.ADMINISTRADOR)

    assert roles.get_user_role(user) == roles.ADMINISTRADOR
    assert user.groups.filter(name__in=roles.ROLE_NAMES).count() == 1


@pytest.mark.django_db
def test_set_user_role_rejects_unknown_roles(make_user):
    user = make_user()

    with pytest.raises(ValueError):
        roles.set_user_role(user, "Superusuario")


@pytest.mark.django_db
def test_get_user_role_rejects_multiple_roles(make_user):
    user = make_user()
    user.groups.add(
        Group.objects.get(name=roles.EDITOR),
        Group.objects.get(name=roles.VISOR),
    )

    with pytest.raises(ValueError):
        roles.get_user_role(user)


@pytest.mark.django_db
def test_sync_fails_when_a_configured_permission_is_missing(monkeypatch):
    monkeypatch.setitem(roles.ROLE_PERMISSIONS, roles.ADMINISTRADOR, ("accounts.no_existe",))

    with pytest.raises(ImproperlyConfigured):
        roles.sync_role_groups()
