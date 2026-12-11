"""Fixtures compartidas de las pruebas de Directorio."""

import itertools

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from apps.accounts import roles
from apps.directory.models import DirectoryEntry


@pytest.fixture
def make_user(db):
    """Crea usuarios activos con nombre y contraseña desechables."""
    user_model = get_user_model()
    counter = itertools.count(1)

    def _make_user(**overrides):
        username = overrides.pop("username", f"directorio-{next(counter)}")
        password = overrides.pop("password", "Clave-segura-2026")
        return user_model.objects.create_user(
            username=username,
            password=password,
            **overrides,
        )

    return _make_user


@pytest.fixture
def assign_role():
    """Asigna un rol existente a un usuario ya creado."""

    def _assign_role(user, role_name):
        user.groups.add(Group.objects.get(name=role_name))
        return user

    return _assign_role


@pytest.fixture
def admin_user(make_user, assign_role):
    return assign_role(make_user(), roles.ADMINISTRADOR)


@pytest.fixture
def editor_user(make_user, assign_role):
    return assign_role(make_user(), roles.EDITOR)


@pytest.fixture
def visor_user(make_user, assign_role):
    return assign_role(make_user(), roles.VISOR)


@pytest.fixture
def make_entry(make_user):
    """Crea registros de Directorio con folio y actores válidos."""
    counter = itertools.count(1)

    def _make_entry(**overrides):
        creator = overrides.pop("created_by", None) or make_user()
        folio = overrides.pop("folio", f"DIR-{next(counter):06d}")
        data = {
            "kind": DirectoryEntry.Kind.REPORTERO,
            "name": "Registro de prueba",
            "created_by": creator,
            "updated_by": creator,
        }
        data.update(overrides)
        return DirectoryEntry.objects.create(folio=folio, **data)

    return _make_entry
