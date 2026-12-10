"""Pruebas del formulario principal y los formularios relacionados."""

import pytest

from apps.directory.forms import (
    DirectoryBankAccountForm,
    DirectoryBankAccountFormSet,
    DirectoryContactForm,
    DirectoryContactFormSet,
    DirectoryEntryForm,
)
from apps.directory.models import DirectoryContact, DirectoryEntry
from apps.directory.services import ACCOUNT_FIELDS

pytestmark = pytest.mark.django_db


def test_entry_form_excludes_protected_fields():
    form = DirectoryEntryForm()

    assert set(form.fields) == {
        "kind",
        "name",
        "medium",
        "medium_type",
        "responsible",
        "municipality",
        "locality",
        "agreed_amount",
    }
    for protected in ("folio", "created_at", "updated_at", "created_by", "updated_by"):
        assert protected not in form.fields


def test_entry_form_accepts_minimal_data_and_strips_name():
    form = DirectoryEntryForm(data={"kind": DirectoryEntry.Kind.REPORTERO, "name": "  Registro  "})

    assert form.is_valid()
    assert form.cleaned_data["name"] == "Registro"


def test_entry_form_requires_name_and_kind():
    form = DirectoryEntryForm(data={"kind": "", "name": "   "})

    assert not form.is_valid()
    assert "kind" in form.errors
    assert "name" in form.errors


def test_entry_form_rejects_negative_amount():
    form = DirectoryEntryForm(
        data={
            "kind": DirectoryEntry.Kind.REPORTERO,
            "name": "Registro",
            "agreed_amount": "-0.01",
        }
    )

    assert not form.is_valid()
    assert "agreed_amount" in form.errors


def test_entry_form_accepts_two_decimals_and_municipality():
    municipality = DirectoryEntryForm().fields["municipality"].queryset.first()
    form = DirectoryEntryForm(
        data={
            "kind": DirectoryEntry.Kind.MEDIO,
            "name": "Medio",
            "municipality": municipality.pk,
            "agreed_amount": "1500.25",
        }
    )

    assert form.is_valid()
    assert form.cleaned_data["municipality"] == municipality


def test_entry_form_municipality_queryset_has_the_full_catalog():
    form = DirectoryEntryForm()

    assert form.fields["municipality"].queryset.count() == 106
    assert form.fields["municipality"].empty_label == "Sin municipio"


@pytest.mark.parametrize(
    ("kind", "value"),
    [
        (DirectoryContact.Kind.PHONE, "999-123-4567"),
        (DirectoryContact.Kind.EMAIL, "contacto@example.com"),
    ],
)
def test_contact_form_accepts_phone_and_email(kind, value):
    form = DirectoryContactForm(data={"kind": kind, "value": value})

    assert form.is_valid()


def test_contact_form_rejects_invalid_email():
    form = DirectoryContactForm(data={"kind": DirectoryContact.Kind.EMAIL, "value": "no-es-correo"})

    assert not form.is_valid()
    assert "value" in form.errors


def test_contact_form_requires_kind_and_value():
    form = DirectoryContactForm(data={"kind": "", "value": ""})

    assert not form.is_valid()
    assert "kind" in form.errors
    assert "value" in form.errors


def test_bank_account_form_accepts_fully_empty_values():
    form = DirectoryBankAccountForm(data={field: "" for field in ACCOUNT_FIELDS})

    assert form.is_valid()


def test_formsets_expose_their_own_prefixes():
    entry = DirectoryEntry()

    assert DirectoryContactFormSet(instance=entry, prefix="contacts").prefix == "contacts"
    assert DirectoryBankAccountFormSet(instance=entry, prefix="accounts").prefix == "accounts"
