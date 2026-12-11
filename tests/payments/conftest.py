"""Fixtures compartidas de las pruebas de Pagos."""

import itertools
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.storage import default_storage
from django.utils import timezone
from django.utils.functional import empty

from apps.accounts import roles
from apps.directory.models import DirectoryEntry
from apps.payments.models import Payment


@pytest.fixture
def media_root(settings, tmp_path):
    """Aísla los archivos de evidencia en un directorio temporal."""
    root = tmp_path / "media"
    root.mkdir()
    settings.MEDIA_ROOT = str(root)
    # La instancia perezosa pudo haberse inicializado antes con otro MEDIA_ROOT.
    default_storage._wrapped = empty
    return root


@pytest.fixture
def make_user(db):
    """Crea usuarios activos con nombre y contraseña desechables."""
    user_model = get_user_model()
    counter = itertools.count(1)

    def _make_user(**overrides):
        username = overrides.pop("username", f"pagos-{next(counter)}")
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
            "medium": "Medio de prueba",
            "created_by": creator,
            "updated_by": creator,
        }
        data.update(overrides)
        return DirectoryEntry.objects.create(folio=folio, **data)

    return _make_entry


@pytest.fixture
def make_payment(make_user, make_entry):
    """Crea pagos válidos con snapshot tomado del Directorio."""
    counter = itertools.count(1)

    def _make_payment(**overrides):
        creator = overrides.pop("created_by", None) or make_user()
        entry = overrides.pop("directory_entry", None)
        if entry is None:
            entry = make_entry(
                created_by=creator,
                updated_by=creator,
                name=f"Destinatario {next(counter)}",
            )
        today = timezone.localdate()
        data = {
            "directory_entry": entry,
            "recipient_folio": entry.folio,
            "recipient_name": entry.name,
            "recipient_medium": entry.medium,
            "recipient_kind": entry.kind,
            "amount": Decimal("1500.00"),
            "period_year": today.year,
            "period_month": today.month,
            "deposit_date": today,
            "created_by": creator,
            "updated_by": creator,
        }
        data.update(overrides)
        return Payment.objects.create(**data)

    return _make_payment
