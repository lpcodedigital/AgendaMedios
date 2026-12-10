"""Fixtures compartidas de las pruebas de auditoría."""

import itertools

import pytest
from django.contrib.auth import get_user_model


@pytest.fixture
def make_user(db):
    """Crea usuarios activos con nombre y contraseña desechables."""
    user_model = get_user_model()
    counter = itertools.count(1)

    def _make_user(**overrides):
        username = overrides.pop("username", f"audit-user-{next(counter)}")
        password = overrides.pop("password", "Clave-segura-2026")
        return user_model.objects.create_user(
            username=username,
            password=password,
            **overrides,
        )

    return _make_user
