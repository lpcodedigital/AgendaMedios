"""Pruebas de la auditoría emitida por los servicios del Directorio."""

import pytest
from django.core.exceptions import PermissionDenied, ValidationError

from apps.audit.models import AuditEvent
from apps.directory.models import DirectoryContact, DirectoryEntry
from apps.directory.services import create_entry, update_entry

pytestmark = pytest.mark.django_db


def _event_text():
    return " ".join(
        f"{event.target_type}|{event.target_id}|{event.description}"
        for event in AuditEvent.objects.all()
    )


def test_create_success_event_uses_folio_and_actor(admin_user):
    entry = create_entry(
        actor=admin_user,
        data={"kind": DirectoryEntry.Kind.REPORTERO, "name": "Registro auditado"},
    )

    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_DIRECTORY)
    assert event.module == AuditEvent.Module.DIRECTORY
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.actor == admin_user
    assert event.target_type == "directory_entry"
    assert event.target_id == entry.folio
    assert event.description == "Alta de registro de Directorio"


def test_update_success_is_a_single_event(admin_user):
    entry = create_entry(
        actor=admin_user,
        data={"kind": DirectoryEntry.Kind.REPORTERO, "name": "Original"},
    )

    update_entry(
        actor=admin_user,
        entry=entry,
        data={"name": "Actualizado"},
        contacts=[{"kind": DirectoryContact.Kind.PHONE, "value": "111"}],
    )

    events = AuditEvent.objects.filter(action=AuditEvent.Action.UPDATE_DIRECTORY)
    assert events.count() == 1
    event = events.get()
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.target_id == entry.folio


def test_permission_denials_are_audited_as_failures(visor_user, make_entry):
    with pytest.raises(PermissionDenied):
        create_entry(actor=visor_user, data={"kind": DirectoryEntry.Kind.REPORTERO, "name": "X"})

    entry = make_entry(name="Sin cambios")
    with pytest.raises(PermissionDenied):
        update_entry(actor=visor_user, entry=entry, data={"name": "Cambio"})

    create_event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_DIRECTORY)
    update_event = AuditEvent.objects.get(action=AuditEvent.Action.UPDATE_DIRECTORY)
    assert create_event.result == AuditEvent.Result.FAILURE
    assert update_event.result == AuditEvent.Result.FAILURE
    assert create_event.actor == visor_user
    assert update_event.actor == visor_user


def test_validation_failure_is_audited_after_rollback(admin_user):
    with pytest.raises(ValidationError):
        create_entry(
            actor=admin_user,
            data={"kind": DirectoryEntry.Kind.REPORTERO, "name": "No persistir"},
            contacts=[{"kind": DirectoryContact.Kind.EMAIL, "value": "incorrecto"}],
        )

    assert DirectoryEntry.objects.count() == 0
    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_DIRECTORY)
    assert event.result == AuditEvent.Result.FAILURE
    assert event.description == "Alta de Directorio rechazada"


def test_audit_does_not_contain_sensitive_values(admin_user):
    sensitive_values = [
        "999-888-7777",
        "privado@example.com",
        "0000123456789012",
        "000999888777",
        "0007",
    ]
    create_entry(
        actor=admin_user,
        data={"kind": DirectoryEntry.Kind.REPORTERO, "name": "Registro confidencial"},
        contacts=[
            {"kind": DirectoryContact.Kind.PHONE, "value": sensitive_values[0]},
            {"kind": DirectoryContact.Kind.EMAIL, "value": sensitive_values[1]},
        ],
        bank_accounts=[
            {
                "card_number": sensitive_values[2],
                "account_number": sensitive_values[3],
                "key_number": sensitive_values[4],
            }
        ],
    )

    text = _event_text()
    for value in sensitive_values:
        assert value not in text


def test_one_event_per_operation_with_multiple_related_rows(admin_user):
    create_entry(
        actor=admin_user,
        data={"kind": DirectoryEntry.Kind.MEDIO, "name": "Medio"},
        contacts=[
            {"kind": DirectoryContact.Kind.PHONE, "value": "111"},
            {"kind": DirectoryContact.Kind.PHONE, "value": "222"},
            {"kind": DirectoryContact.Kind.EMAIL, "value": "medio@example.com"},
        ],
        bank_accounts=[
            {"account_number": "0001"},
            {"account_number": "0002"},
        ],
    )

    assert AuditEvent.objects.filter(action=AuditEvent.Action.CREATE_DIRECTORY).count() == 1
