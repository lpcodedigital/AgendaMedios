"""Pruebas de protección del Directorio cuando existen pagos asociados."""

import pytest
from django.urls import reverse

from apps.audit.models import AuditEvent
from apps.directory.models import DirectoryEntry
from apps.directory.services import DirectoryDeletionBlocked, delete_entry
from apps.payments.models import Payment

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"


def _blocked_events():
    return AuditEvent.objects.filter(
        action=AuditEvent.Action.DELETE_DIRECTORY,
        module=AuditEvent.Module.DIRECTORY,
        result=AuditEvent.Result.FAILURE,
    )


def test_directory_entry_with_payment_cannot_be_deleted(admin_user, make_entry, make_payment):
    entry = make_entry(name="Con pago")
    payment = make_payment(directory_entry=entry)

    with pytest.raises(DirectoryDeletionBlocked):
        delete_entry(actor=admin_user, entry=entry)

    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()
    assert entry.payments.filter(pk=payment.pk).exists()
    event = _blocked_events().get()
    assert event.actor == admin_user
    assert event.target_id == entry.folio


def test_directory_entry_without_payments_can_still_be_deleted(admin_user, make_entry):
    entry = make_entry(name="Sin pagos")
    folio = entry.folio
    entry_pk = entry.pk

    result = delete_entry(actor=admin_user, entry=entry)

    assert result == folio
    assert not DirectoryEntry.objects.filter(pk=entry_pk).exists()
    assert not _blocked_events().exists()


def test_directory_delete_view_reports_business_error_and_keeps_data(
    client,
    admin_user,
    make_entry,
    make_payment,
):
    entry = make_entry(name="Con pago")
    payment = make_payment(directory_entry=entry)
    assert client.login(username=admin_user.username, password=PASSWORD)

    response = client.post(
        reverse("directory:delete", args=[entry.pk]),
        follow=True,
    )

    content = response.content.decode()
    assert response.status_code == 200
    assert "no puede eliminarse" in content
    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()
    assert Payment.objects.filter(pk=payment.pk).exists()
    event = _blocked_events().get()
    assert event.actor == admin_user
    assert event.target_id == entry.folio
