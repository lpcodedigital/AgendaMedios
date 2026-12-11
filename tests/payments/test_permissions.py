"""Pruebas de la matriz de permisos de Pagos por rol."""

import pytest
from django.contrib.auth.models import Group

from apps.accounts import roles

pytestmark = pytest.mark.django_db

PAYMENT_PERMISSIONS = {
    "view_payment",
    "add_payment",
    "change_payment",
    "delete_payment",
}


def payment_codenames(role_name):
    group = Group.objects.get(name=role_name)
    return set(
        group.permissions.filter(content_type__app_label="payments").values_list(
            "codename",
            flat=True,
        )
    )


def test_administrator_has_all_payment_permissions():
    assert payment_codenames(roles.ADMINISTRADOR) == PAYMENT_PERMISSIONS


def test_editor_can_query_create_and_edit_but_not_delete():
    assert payment_codenames(roles.EDITOR) == {
        "view_payment",
        "add_payment",
        "change_payment",
    }


def test_visor_can_only_query_payments():
    assert payment_codenames(roles.VISOR) == {"view_payment"}


def test_roles_do_not_grant_unexpected_payment_permissions():
    for role_name in roles.ROLE_NAMES:
        assert payment_codenames(role_name) <= PAYMENT_PERMISSIONS


def test_permissions_are_inherited_by_group_members(make_user):
    user = make_user()
    user.groups.add(Group.objects.get(name=roles.EDITOR))

    assert user.has_perm("payments.view_payment")
    assert user.has_perm("payments.add_payment")
    assert user.has_perm("payments.change_payment")
    assert not user.has_perm("payments.delete_payment")


def test_visor_can_only_view_payments(make_user):
    user = make_user()
    user.groups.add(Group.objects.get(name=roles.VISOR))

    assert user.has_perm("payments.view_payment")
    assert not user.has_perm("payments.add_payment")
    assert not user.has_perm("payments.change_payment")
    assert not user.has_perm("payments.delete_payment")
