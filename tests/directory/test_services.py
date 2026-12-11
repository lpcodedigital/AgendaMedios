"""Pruebas de los servicios transaccionales del Directorio."""

from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError

from apps.audit.models import AuditEvent
from apps.directory.models import (
    DirectoryBankAccount,
    DirectoryContact,
    DirectoryEntry,
    Municipality,
)
from apps.directory.services import create_entry, update_entry

pytestmark = pytest.mark.django_db


def entry_data(**overrides):
    data = {"kind": DirectoryEntry.Kind.REPORTERO, "name": "Registro de prueba"}
    data.update(overrides)
    return data


def test_create_assigns_sequential_folios(admin_user):
    first = create_entry(actor=admin_user, data=entry_data(name="Primero"))
    second = create_entry(actor=admin_user, data=entry_data(name="Segundo"))

    assert first.folio == f"DIR-{first.pk:06d}"
    assert second.folio == f"DIR-{second.pk:06d}"
    assert first.folio != second.folio
    assert second.pk > first.pk
    assert first.created_by == admin_user
    assert first.updated_by == admin_user


def test_editor_can_create_entries(editor_user):
    entry = create_entry(actor=editor_user, data=entry_data())

    assert entry.pk is not None
    assert entry.updated_by == editor_user


def test_create_minimal_leaves_optional_fields_empty(admin_user):
    entry = create_entry(actor=admin_user, data=entry_data())
    entry.refresh_from_db()

    assert entry.medium == ""
    assert entry.medium_type == ""
    assert entry.responsible == ""
    assert entry.municipality is None
    assert entry.locality == ""
    assert entry.agreed_amount is None
    assert entry.contacts.count() == 0
    assert entry.bank_accounts.count() == 0


def test_create_full_persists_related_rows_and_preserves_leading_zeros(admin_user):
    municipality = Municipality.objects.get(name="Mérida")
    entry = create_entry(
        actor=admin_user,
        data=entry_data(
            medium="Diario",
            medium_type="Impreso",
            responsible="Ana",
            municipality=municipality,
            locality="Centro",
            agreed_amount=Decimal("1500.50"),
        ),
        contacts=[
            {"kind": DirectoryContact.Kind.PHONE, "value": "999-123-4567"},
            {"kind": DirectoryContact.Kind.EMAIL, "value": "ana@example.com"},
        ],
        bank_accounts=[
            {
                "card_number": "000012345",
                "account_number": "000123456789",
                "key_number": "0007",
                "bank_name": "Banco",
                "holder": "Ana",
            }
        ],
    )

    entry.refresh_from_db()
    assert entry.medium == "Diario"
    assert entry.medium_type == "Impreso"
    assert entry.responsible == "Ana"
    assert entry.municipality == municipality
    assert entry.locality == "Centro"
    assert entry.agreed_amount == Decimal("1500.50")
    assert list(entry.contacts.values_list("kind", "value")) == [
        (DirectoryContact.Kind.PHONE, "999-123-4567"),
        (DirectoryContact.Kind.EMAIL, "ana@example.com"),
    ]
    account = entry.bank_accounts.get()
    assert account.card_number == "000012345"
    assert account.account_number == "000123456789"
    assert account.key_number == "0007"


def test_create_ignores_fully_empty_related_rows(admin_user):
    entry = create_entry(
        actor=admin_user,
        data=entry_data(),
        contacts=[
            {"kind": "", "value": ""},
            {"kind": "", "value": "   "},
        ],
        bank_accounts=[
            {field: "" for field in ("card_number", "account_number", "key_number")},
            {"bank_name": "   ", "holder": ""},
        ],
    )

    assert entry.contacts.count() == 0
    assert entry.bank_accounts.count() == 0


def test_create_without_add_permission_is_denied_and_audited(visor_user):
    with pytest.raises(PermissionDenied):
        create_entry(actor=visor_user, data=entry_data())

    assert DirectoryEntry.objects.count() == 0
    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_DIRECTORY)
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor == visor_user


def test_create_without_actor_is_denied_and_audited():
    with pytest.raises(PermissionDenied):
        create_entry(actor=None, data=entry_data())

    assert DirectoryEntry.objects.count() == 0
    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_DIRECTORY)
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor is None


def test_create_rejects_negative_amount_without_partial_persistence(admin_user):
    with pytest.raises(ValidationError):
        create_entry(actor=admin_user, data=entry_data(agreed_amount=Decimal("-0.01")))

    assert DirectoryEntry.objects.count() == 0
    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_DIRECTORY)
    assert event.result == AuditEvent.Result.FAILURE


def test_create_rejects_invalid_email_and_rolls_back_everything(admin_user):
    with pytest.raises(ValidationError):
        create_entry(
            actor=admin_user,
            data=entry_data(name="No debe persistir"),
            contacts=[{"kind": DirectoryContact.Kind.EMAIL, "value": "no-es-correo"}],
            bank_accounts=[{"account_number": "0001"}],
        )

    assert DirectoryEntry.objects.count() == 0
    assert DirectoryContact.objects.count() == 0
    assert DirectoryBankAccount.objects.count() == 0
    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_DIRECTORY)
    assert event.result == AuditEvent.Result.FAILURE


def test_update_changes_fields_and_preserves_folio_and_creator(admin_user, editor_user):
    entry = create_entry(
        actor=admin_user,
        data=entry_data(name="Original", medium="Medio original"),
    )
    folio = entry.folio

    updated = update_entry(
        actor=editor_user,
        entry=entry,
        data={"name": "Actualizado", "kind": DirectoryEntry.Kind.MEDIO},
    )

    assert updated.pk == entry.pk
    assert updated.folio == folio
    assert updated.name == "Actualizado"
    assert updated.kind == DirectoryEntry.Kind.MEDIO
    assert updated.medium == "Medio original"
    assert updated.created_by == admin_user
    assert updated.updated_by == editor_user


def test_update_replaces_related_rows_and_records_single_event(admin_user):
    entry = create_entry(
        actor=admin_user,
        data=entry_data(),
        contacts=[
            {"kind": DirectoryContact.Kind.PHONE, "value": "111"},
            {"kind": DirectoryContact.Kind.EMAIL, "value": "anterior@example.com"},
        ],
        bank_accounts=[{"account_number": "0001"}],
    )

    updated = update_entry(
        actor=admin_user,
        entry=entry,
        data={},
        contacts=[{"kind": DirectoryContact.Kind.PHONE, "value": "222"}],
        bank_accounts=[],
    )

    assert list(updated.contacts.values_list("kind", "value")) == [
        (DirectoryContact.Kind.PHONE, "222")
    ]
    assert updated.bank_accounts.count() == 0
    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.UPDATE_DIRECTORY,
            result=AuditEvent.Result.SUCCESS,
        ).count()
        == 1
    )


def test_update_without_change_permission_is_denied_and_audited(visor_user, make_entry):
    entry = make_entry(name="Sin cambios")

    with pytest.raises(PermissionDenied):
        update_entry(actor=visor_user, entry=entry, data={"name": "Cambio"})

    entry.refresh_from_db()
    assert entry.name == "Sin cambios"
    event = AuditEvent.objects.get(action=AuditEvent.Action.UPDATE_DIRECTORY)
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor == visor_user
    assert event.target_id == entry.folio


def test_update_requires_a_persisted_entry(admin_user):
    with pytest.raises(ValueError):
        update_entry(actor=admin_user, entry=DirectoryEntry(), data={})

    event = AuditEvent.objects.get(action=AuditEvent.Action.UPDATE_DIRECTORY)
    assert event.result == AuditEvent.Result.FAILURE


def test_update_rejects_invalid_related_data_and_keeps_previous_state(admin_user):
    entry = create_entry(
        actor=admin_user,
        data=entry_data(name="Original"),
        contacts=[{"kind": DirectoryContact.Kind.PHONE, "value": "111"}],
    )

    with pytest.raises(ValidationError):
        update_entry(
            actor=admin_user,
            entry=entry,
            data={"name": "Nuevo"},
            contacts=[{"kind": DirectoryContact.Kind.EMAIL, "value": "incorrecto"}],
        )

    entry.refresh_from_db()
    assert entry.name == "Original"
    assert list(entry.contacts.values_list("value", flat=True)) == ["111"]
    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.UPDATE_DIRECTORY,
            result=AuditEvent.Result.FAILURE,
        ).count()
        == 1
    )
