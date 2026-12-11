"""Pruebas del servicio transaccional de eliminación del Directorio."""

import pytest
from django.core.exceptions import PermissionDenied
from django.db.models import ProtectedError

from apps.audit.models import AuditEvent
from apps.directory.models import (
    DirectoryBankAccount,
    DirectoryContact,
    DirectoryEntry,
)
from apps.directory.services import DirectoryDeletionBlocked, delete_entry

pytestmark = pytest.mark.django_db

DELETE = AuditEvent.Action.DELETE_DIRECTORY


def _events(result=None):
    events = AuditEvent.objects.filter(action=DELETE, module=AuditEvent.Module.DIRECTORY)
    if result is not None:
        events = events.filter(result=result)
    return events


def test_delete_requires_authenticated_actor(make_entry):
    entry = make_entry()

    with pytest.raises(PermissionDenied):
        delete_entry(actor=None, entry=entry)

    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()
    event = _events(AuditEvent.Result.FAILURE).get()
    assert event.actor is None
    assert event.target_id == entry.folio


def test_delete_requires_persisted_entry(admin_user):
    with pytest.raises(ValueError):
        delete_entry(actor=admin_user, entry=DirectoryEntry())

    assert _events(AuditEvent.Result.FAILURE).count() == 1


@pytest.mark.parametrize("role_fixture", ["editor_user", "visor_user"])
def test_delete_denied_for_non_admin(request, make_entry, role_fixture):
    user = request.getfixturevalue(role_fixture)
    entry = make_entry()

    with pytest.raises(PermissionDenied):
        delete_entry(actor=user, entry=entry)

    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()
    event = _events(AuditEvent.Result.FAILURE).get()
    assert event.actor == user
    assert event.target_id == entry.folio
    assert not _events(AuditEvent.Result.SUCCESS).exists()


def test_admin_deletes_entry_and_relations_with_one_event(admin_user, make_entry):
    entry = make_entry(name="Con relaciones")
    DirectoryContact.objects.create(
        entry=entry,
        kind=DirectoryContact.Kind.PHONE,
        value="999-111-2233",
    )
    DirectoryContact.objects.create(
        entry=entry,
        kind=DirectoryContact.Kind.EMAIL,
        value="contacto@example.com",
    )
    DirectoryBankAccount.objects.create(
        entry=entry,
        card_number="0000123456789012",
        account_number="000999888777",
        holder="Titular de prueba",
    )
    folio = entry.folio
    entry_pk = entry.pk

    result = delete_entry(actor=admin_user, entry=entry)

    assert result == folio
    assert not DirectoryEntry.objects.filter(pk=entry_pk).exists()
    assert not DirectoryContact.objects.filter(entry_id=entry_pk).exists()
    assert not DirectoryBankAccount.objects.filter(entry_id=entry_pk).exists()
    assert _events().count() == 1
    event = _events(AuditEvent.Result.SUCCESS).get()
    assert event.actor == admin_user
    assert event.target_id == folio


def test_delete_event_does_not_copy_sensitive_data(admin_user, make_entry):
    entry = make_entry()
    DirectoryContact.objects.create(
        entry=entry,
        kind=DirectoryContact.Kind.PHONE,
        value="9991112233",
    )
    DirectoryBankAccount.objects.create(
        entry=entry,
        card_number="0000123456789012",
        account_number="000999888777",
        key_number="0007",
    )

    delete_entry(actor=admin_user, entry=entry)

    event = _events(AuditEvent.Result.SUCCESS).get()
    payload = f"{event.target_type} {event.target_id} {event.description}"
    for sensitive_value in (
        "9991112233",
        "0000123456789012",
        "000999888777",
        "0007",
    ):
        assert sensitive_value not in payload


def test_delete_is_blocked_by_protected_relation(admin_user, make_entry, monkeypatch):
    entry = make_entry()
    folio = entry.folio

    def _raise_protected(*args, **kwargs):
        raise ProtectedError("relación protegida", set())

    monkeypatch.setattr(DirectoryEntry, "delete", _raise_protected)

    with pytest.raises(DirectoryDeletionBlocked):
        delete_entry(actor=admin_user, entry=entry)

    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()
    event = _events(AuditEvent.Result.FAILURE).get()
    assert event.target_id == folio
    assert "protegidas" in event.description
    assert not _events(AuditEvent.Result.SUCCESS).exists()
