"""Pruebas de la integración entre formularios, formsets y servicios."""

import pytest
from django.core.exceptions import ValidationError

from apps.audit.models import AuditEvent
from apps.directory.forms import (
    DirectoryBankAccountFormSet,
    DirectoryContactFormSet,
    DirectoryEntryForm,
    save_entry_from_forms,
)
from apps.directory.models import DirectoryContact, DirectoryEntry
from apps.directory.services import create_entry

pytestmark = pytest.mark.django_db


def _management(prefix, total, initial=0):
    return {
        f"{prefix}-TOTAL_FORMS": str(total),
        f"{prefix}-INITIAL_FORMS": str(initial),
        f"{prefix}-MIN_NUM_FORMS": "0",
        f"{prefix}-MAX_NUM_FORMS": "1000",
    }


def _entry_form_data(**overrides):
    data = {
        "kind": DirectoryEntry.Kind.REPORTERO,
        "name": "Registro",
        "medium": "",
        "medium_type": "",
        "responsible": "",
        "municipality": "",
        "locality": "",
        "agreed_amount": "",
    }
    data.update(overrides)
    return data


def test_save_entry_from_forms_creates_entry_and_related_rows(admin_user):
    form = DirectoryEntryForm(data=_entry_form_data(name="Nuevo"), instance=DirectoryEntry())
    contacts = DirectoryContactFormSet(
        data={
            **_management("contacts", 3),
            "contacts-0-kind": DirectoryContact.Kind.PHONE,
            "contacts-0-value": "999-111",
            "contacts-1-kind": DirectoryContact.Kind.EMAIL,
            "contacts-1-value": "nuevo@example.com",
            "contacts-2-kind": "",
            "contacts-2-value": "",
        },
        instance=DirectoryEntry(),
        prefix="contacts",
    )
    accounts = DirectoryBankAccountFormSet(
        data={
            **_management("accounts", 2),
            "accounts-0-account_number": "000123",
            "accounts-0-bank_name": "Banco",
            "accounts-1-holder": "",
        },
        instance=DirectoryEntry(),
        prefix="accounts",
    )

    entry = save_entry_from_forms(
        actor=admin_user,
        form=form,
        contact_formset=contacts,
        bank_account_formset=accounts,
    )

    assert entry.pk is not None
    assert entry.folio == f"DIR-{entry.pk:06d}"
    assert list(entry.contacts.values_list("kind", "value")) == [
        (DirectoryContact.Kind.PHONE, "999-111"),
        (DirectoryContact.Kind.EMAIL, "nuevo@example.com"),
    ]
    assert entry.bank_accounts.count() == 1
    assert entry.bank_accounts.get().account_number == "000123"
    assert form.instance == entry
    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_DIRECTORY)
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.target_id == entry.folio


def test_save_entry_from_forms_allows_zero_related_rows(admin_user):
    form = DirectoryEntryForm(data=_entry_form_data(), instance=DirectoryEntry())
    contacts = DirectoryContactFormSet(
        data=_management("contacts", 0),
        instance=DirectoryEntry(),
        prefix="contacts",
    )
    accounts = DirectoryBankAccountFormSet(
        data=_management("accounts", 0),
        instance=DirectoryEntry(),
        prefix="accounts",
    )

    entry = save_entry_from_forms(
        actor=admin_user,
        form=form,
        contact_formset=contacts,
        bank_account_formset=accounts,
    )

    assert entry.contacts.count() == 0
    assert entry.bank_accounts.count() == 0


def test_save_entry_from_forms_ignores_whitespace_only_rows(admin_user):
    form = DirectoryEntryForm(data=_entry_form_data(), instance=DirectoryEntry())
    contacts = DirectoryContactFormSet(
        data={
            **_management("contacts", 1),
            "contacts-0-kind": "",
            "contacts-0-value": "   ",
        },
        instance=DirectoryEntry(),
        prefix="contacts",
    )
    accounts = DirectoryBankAccountFormSet(
        data={
            **_management("accounts", 1),
            "accounts-0-holder": "   ",
            "accounts-0-bank_name": "   ",
        },
        instance=DirectoryEntry(),
        prefix="accounts",
    )

    entry = save_entry_from_forms(
        actor=admin_user,
        form=form,
        contact_formset=contacts,
        bank_account_formset=accounts,
    )

    assert entry.contacts.count() == 0
    assert entry.bank_accounts.count() == 0


def test_save_entry_from_forms_updates_and_deletes_relation_rows(admin_user):
    entry = create_entry(
        actor=admin_user,
        data={"kind": DirectoryEntry.Kind.REPORTERO, "name": "Original"},
        contacts=[
            {"kind": DirectoryContact.Kind.PHONE, "value": "111"},
            {"kind": DirectoryContact.Kind.EMAIL, "value": "anterior@example.com"},
        ],
        bank_accounts=[{"account_number": "0001"}],
    )
    phone = entry.contacts.get(kind=DirectoryContact.Kind.PHONE)
    email = entry.contacts.get(kind=DirectoryContact.Kind.EMAIL)
    account = entry.bank_accounts.get()

    form = DirectoryEntryForm(data=_entry_form_data(name="Actualizado"), instance=entry)
    contacts = DirectoryContactFormSet(
        data={
            **_management("contacts", 2, initial=2),
            "contacts-0-id": str(phone.pk),
            "contacts-0-kind": DirectoryContact.Kind.PHONE,
            "contacts-0-value": "111",
            "contacts-0-DELETE": "on",
            "contacts-1-id": str(email.pk),
            "contacts-1-kind": DirectoryContact.Kind.EMAIL,
            "contacts-1-value": "anterior@example.com",
        },
        instance=entry,
        prefix="contacts",
    )
    accounts = DirectoryBankAccountFormSet(
        data={
            **_management("accounts", 1, initial=1),
            "accounts-0-id": str(account.pk),
            "accounts-0-account_number": "0001",
        },
        instance=entry,
        prefix="accounts",
    )

    saved = save_entry_from_forms(
        actor=admin_user,
        form=form,
        contact_formset=contacts,
        bank_account_formset=accounts,
    )

    assert saved.pk == entry.pk
    assert saved.folio == entry.folio
    assert saved.name == "Actualizado"
    assert list(saved.contacts.values_list("kind", flat=True)) == [DirectoryContact.Kind.EMAIL]
    assert saved.bank_accounts.count() == 1
    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.UPDATE_DIRECTORY,
            result=AuditEvent.Result.SUCCESS,
        ).count()
        == 1
    )


def test_invalid_related_formset_prevents_any_persistence(admin_user):
    form = DirectoryEntryForm(data=_entry_form_data(name="No persistir"), instance=DirectoryEntry())
    contacts = DirectoryContactFormSet(
        data={
            **_management("contacts", 1),
            "contacts-0-kind": DirectoryContact.Kind.EMAIL,
            "contacts-0-value": "incorrecto",
        },
        instance=DirectoryEntry(),
        prefix="contacts",
    )
    accounts = DirectoryBankAccountFormSet(
        data=_management("accounts", 0),
        instance=DirectoryEntry(),
        prefix="accounts",
    )

    assert not contacts.is_valid()

    with pytest.raises(ValidationError):
        save_entry_from_forms(
            actor=admin_user,
            form=form,
            contact_formset=contacts,
            bank_account_formset=accounts,
        )

    assert DirectoryEntry.objects.count() == 0
    assert AuditEvent.objects.filter(action=AuditEvent.Action.CREATE_DIRECTORY).count() == 0
