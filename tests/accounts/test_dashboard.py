"""Pruebas del Dashboard y del nuevo layout con sidebar.

Cubren los indicadores del tablero, la base temporal por periodo y la
visibilidad de las opciones del menú según los permisos del rol.
"""

import itertools
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.urls import reverse
from django.utils import timezone

from apps.accounts import roles
from apps.directory.models import DirectoryEntry
from apps.payments.models import Payment

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
HOME_URL = reverse("accounts:home")

_entry_counter = itertools.count(1)


@pytest.fixture
def assign_role(db):
    def _assign_role(user, role_name):
        user.groups.add(Group.objects.get(name=role_name))
        return user

    return _assign_role


@pytest.fixture
def admin_user(make_user, assign_role):
    return assign_role(make_user(), roles.ADMINISTRADOR)


@pytest.fixture
def visor_user(make_user, assign_role):
    return assign_role(make_user(), roles.VISOR)


def _make_entry(user, kind=DirectoryEntry.Kind.REPORTERO):
    return DirectoryEntry.objects.create(
        folio=f"DIR-{next(_entry_counter):06d}",
        kind=kind,
        name="Registro de prueba",
        medium="Medio de prueba",
        created_by=user,
        updated_by=user,
    )


def _make_payment(user, entry, *, amount, year, month):
    return Payment.objects.create(
        directory_entry=entry,
        recipient_folio=entry.folio,
        recipient_name=entry.name,
        recipient_medium=entry.medium,
        recipient_kind=entry.kind,
        amount=Decimal(str(amount)),
        period_year=year,
        period_month=month,
        deposit_date=timezone.localdate(),
        created_by=user,
        updated_by=user,
    )


def _login(client, user):
    assert client.login(username=user.username, password=PASSWORD)


def test_dashboard_reports_counts_and_amounts(client, admin_user):
    today = timezone.localdate()
    other_month = (today.month % 12) + 1

    _make_entry(admin_user, DirectoryEntry.Kind.REPORTERO)
    _make_entry(admin_user, DirectoryEntry.Kind.REPORTERO)
    entry = _make_entry(admin_user, DirectoryEntry.Kind.MEDIO)

    _make_payment(admin_user, entry, amount="1000.00", year=today.year, month=today.month)
    _make_payment(admin_user, entry, amount="500.00", year=today.year, month=other_month)
    _make_payment(
        admin_user,
        entry,
        amount="250.00",
        year=today.year - 1,
        month=today.month,
    )

    _login(client, admin_user)
    response = client.get(HOME_URL)

    assert response.status_code == 200
    context = response.context
    assert context["reporters_count"] == 2
    assert context["media_count"] == 1
    assert context["payments_count"] == 3
    assert context["year_amount"] == Decimal("1500.00")
    assert context["month_amount"] == Decimal("1000.00")
    assert context["month_payments_count"] == 1

    monthly = context["dashboard_data"]["monthly_amounts"]
    assert len(monthly) == 12
    assert monthly[today.month - 1] == 1000.0
    assert monthly[other_month - 1] == 500.0

    content = response.content.decode()
    assert "Dashboard" in content
    assert "Mi perfil" in content
    assert "Bitácora" in content
    assert "Configuración" in content
    assert reverse("payments:list") in content
    assert reverse("directory:list") in content
    assert reverse("accounts:user_list") in content
    assert reverse("audit:event_list") in content


def test_visor_sees_money_but_not_configuration(client, visor_user):
    _make_payment(
        visor_user,
        _make_entry(visor_user),
        amount="1234.50",
        year=timezone.localdate().year,
        month=timezone.localdate().month,
    )

    _login(client, visor_user)
    content = client.get(HOME_URL).content.decode()

    assert "Monto del mes" in content
    assert "$1234.50" in content
    assert "Bitácora" in content
    assert reverse("payments:list") in content
    assert reverse("directory:list") in content
    assert "Configuración" not in content
    assert reverse("accounts:user_list") not in content
    assert reverse("audit:event_list") not in content


def test_user_without_roles_has_no_module_links(client, make_user):
    user = make_user()

    _login(client, user)
    content = client.get(HOME_URL).content.decode()

    assert "no tiene módulos asignados" in content
    assert "Bitácora" not in content
    assert reverse("directory:list") not in content
    assert reverse("payments:list") not in content
