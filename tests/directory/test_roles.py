"""Pruebas de la matriz de permisos del Directorio por rol."""

import pytest
from django.contrib.auth.models import Group

from apps.accounts import roles

pytestmark = pytest.mark.django_db

DIRECTORY_PERMISSIONS = {
    "view_directoryentry",
    "add_directoryentry",
    "change_directoryentry",
    "delete_directoryentry",
}


def directory_codenames(role_name):
    group = Group.objects.get(name=role_name)
    return set(
        group.permissions.filter(content_type__app_label="directory").values_list(
            "codename",
            flat=True,
        )
    )


def test_administrator_has_all_directory_permissions():
    assert directory_codenames(roles.ADMINISTRADOR) == DIRECTORY_PERMISSIONS


def test_editor_can_query_create_and_edit_but_not_delete():
    assert directory_codenames(roles.EDITOR) == {
        "view_directoryentry",
        "add_directoryentry",
        "change_directoryentry",
    }


def test_visor_can_only_query():
    assert directory_codenames(roles.VISOR) == {"view_directoryentry"}


def test_roles_do_not_grant_independent_contact_or_account_permissions():
    for role_name in roles.ROLE_NAMES:
        codenames = directory_codenames(role_name)
        assert codenames <= DIRECTORY_PERMISSIONS


def test_permissions_are_inherited_by_group_members(make_user):
    user = make_user()
    user.groups.add(Group.objects.get(name=roles.EDITOR))

    assert user.has_perm("directory.view_directoryentry")
    assert user.has_perm("directory.add_directoryentry")
    assert user.has_perm("directory.change_directoryentry")
    assert not user.has_perm("directory.delete_directoryentry")
