"""Pruebas de esquema de los modelos del Directorio."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from apps.directory.models import (
    DirectoryBankAccount,
    DirectoryContact,
    DirectoryEntry,
    Municipality,
)

pytestmark = pytest.mark.django_db


def test_municipalities_are_ordered_by_name():
    default_order = list(Municipality.objects.values_list("pk", flat=True))
    explicit_order = list(Municipality.objects.order_by("name").values_list("pk", flat=True))
    names = list(Municipality.objects.values_list("name", flat=True))

    assert Municipality._meta.ordering == ["name"]
    assert default_order == explicit_order
    assert names[0] == "Abalá"
    assert names[-1] == "Yobaín"
    assert len(names) == 106


def test_entry_stores_required_fields_and_timestamps(make_entry):
    entry = make_entry(folio="DIR-000001", name="Reportero de prueba")
    entry.refresh_from_db()

    assert entry.folio == "DIR-000001"
    assert entry.kind == DirectoryEntry.Kind.REPORTERO
    assert entry.name == "Reportero de prueba"
    assert entry.medium == ""
    assert entry.medium_type == ""
    assert entry.responsible == ""
    assert entry.municipality is None
    assert entry.locality == ""
    assert entry.agreed_amount is None
    assert entry.created_at is not None
    assert timezone.is_aware(entry.created_at)
    assert entry.updated_at is not None
    assert entry.created_by_id is not None
    assert entry.updated_by_id is not None


def test_folio_is_unique(make_entry):
    first = make_entry(folio="DIR-000002")

    with transaction.atomic(), pytest.raises(IntegrityError):
        DirectoryEntry.objects.create(
            folio=first.folio,
            kind=DirectoryEntry.Kind.MEDIO,
            name="Otro registro",
            created_by=first.created_by,
            updated_by=first.updated_by,
        )


def test_folio_allows_initial_assignment_and_then_is_immutable(make_entry):
    entry = make_entry(folio=None)

    assert entry.folio is None

    entry.folio = "DIR-000003"
    entry.save()
    entry.refresh_from_db()
    assert entry.folio == "DIR-000003"

    entry.folio = "DIR-000004"
    with pytest.raises(ValidationError):
        entry.save()

    entry.refresh_from_db()
    assert entry.folio == "DIR-000003"


def test_folio_and_actors_are_not_editable():
    field_names = ("folio", "created_at", "updated_at", "created_by", "updated_by")

    for field_name in field_names:
        assert DirectoryEntry._meta.get_field(field_name).editable is False


def test_agreed_amount_accepts_two_decimals(make_entry):
    entry = make_entry(agreed_amount=Decimal("1500.25"))
    entry.refresh_from_db()

    assert entry.agreed_amount == Decimal("1500.25")


def test_agreed_amount_rejects_negative_values(make_entry):
    entry = make_entry()

    with pytest.raises(ValidationError):
        entry.agreed_amount = Decimal("-0.01")
        entry.full_clean()


def test_database_rejects_negative_amounts(make_entry):
    entry = make_entry()

    with transaction.atomic(), pytest.raises(IntegrityError):
        DirectoryEntry.objects.filter(pk=entry.pk).update(agreed_amount=Decimal("-1.00"))


def test_municipality_is_optional_and_protects_its_entries(make_entry):
    municipality = Municipality.objects.get(code="31050")
    entry = make_entry(municipality=municipality)

    entry.municipality = None
    entry.save()
    entry.refresh_from_db()
    assert entry.municipality is None

    entry.municipality = municipality
    entry.save()
    with pytest.raises(ProtectedError):
        municipality.delete()


def test_contacts_and_accounts_cascade_with_the_entry(make_entry):
    entry = make_entry()
    DirectoryContact.objects.create(entry=entry, kind=DirectoryContact.Kind.PHONE, value="9999")
    DirectoryContact.objects.create(
        entry=entry,
        kind=DirectoryContact.Kind.EMAIL,
        value="correo@example.com",
    )
    DirectoryBankAccount.objects.create(entry=entry, account_number="000123")

    assert entry.contacts.count() == 2
    assert entry.bank_accounts.count() == 1

    entry.delete()

    assert DirectoryContact.objects.count() == 0
    assert DirectoryBankAccount.objects.count() == 0


def test_entry_is_protected_by_its_creator(make_entry, make_user):
    creator = make_user()
    make_entry(created_by=creator, updated_by=creator)

    with pytest.raises(ProtectedError):
        creator.delete()


def test_entry_order_is_stable(make_entry):
    make_entry(name="Zeta", folio="DIR-000010")
    make_entry(name="Alfa", folio="DIR-000011")
    make_entry(name="Alfa", folio="DIR-000012")

    assert list(DirectoryEntry.objects.values_list("name", "folio")) == [
        ("Alfa", "DIR-000011"),
        ("Alfa", "DIR-000012"),
        ("Zeta", "DIR-000010"),
    ]


def test_filter_indexes_are_declared():
    names = {index.name for index in DirectoryEntry._meta.indexes}

    assert {"directory_entry_kind_idx", "directory_entry_name_idx"} <= names


def test_string_representations(make_entry):
    entry = make_entry(folio="DIR-000020", name="Medio de prueba")

    assert str(entry) == "DIR-000020 — Medio de prueba"
    assert str(Municipality.objects.get(code="31001")) == "31001 — Abalá"
