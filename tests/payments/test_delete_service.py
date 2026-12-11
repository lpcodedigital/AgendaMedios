"""Pruebas del servicio de eliminación física de pagos y evidencias."""

from pathlib import Path

import pytest
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.payments.models import Payment, PaymentEvidence
from apps.payments.services import create_payment, delete_payment

pytestmark = pytest.mark.django_db

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
DELETE = AuditEvent.Action.DELETE_PAYMENT


def _pdf_upload(name="comprobante.pdf"):
    return SimpleUploadedFile(name, PDF_BYTES, content_type="application/pdf")


def _payment_data(entry, **overrides):
    today = timezone.localdate()
    data = {
        "directory_entry": entry,
        "amount": "1500.00",
        "period_year": today.year,
        "period_month": today.month,
        "deposit_date": today,
        "notes": "",
    }
    data.update(overrides)
    return data


def _delete_events():
    return AuditEvent.objects.filter(action=DELETE, module=AuditEvent.Module.PAYMENTS)


def test_admin_deletes_payment_evidences_and_files(
    admin_user,
    make_entry,
    media_root,
    django_capture_on_commit_callbacks,
):
    payment = create_payment(
        actor=admin_user,
        data=_payment_data(
            make_entry(name="Destinatario eliminado"),
            evidence_files=[_pdf_upload()],
        ),
    )
    evidence = payment.evidence_files.get()
    evidence_path = Path(media_root / evidence.file.name)
    assert evidence_path.exists()

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        warnings = delete_payment(actor=admin_user, payment=payment)

    assert warnings == []
    assert len(callbacks) == 1
    assert not Payment.objects.filter(pk=payment.pk).exists()
    assert not PaymentEvidence.objects.filter(payment_id=payment.pk).exists()
    assert not evidence_path.exists()

    event = _delete_events().get()
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.actor == admin_user
    assert event.target_type == "payment"
    assert event.target_id == str(payment.pk)


def test_success_audit_keeps_snapshot_without_paths_or_file_names(
    admin_user,
    make_entry,
    media_root,
    django_capture_on_commit_callbacks,
):
    entry = make_entry(
        name="Reportera Histórica",
        medium="Radio Histórica",
    )
    payment = create_payment(
        actor=admin_user,
        data=_payment_data(entry, evidence_files=[_pdf_upload("evidencia-secreta.pdf")]),
        confirm_duplicate=True,
    )

    with django_capture_on_commit_callbacks(execute=True):
        delete_payment(actor=admin_user, payment=payment)

    event = _delete_events().get()
    assert "Reportera Histórica" in event.description
    assert "Radio Histórica" in event.description
    assert entry.folio in event.description
    assert f"{payment.period_month:02d}/{payment.period_year}" in event.description
    assert "1500.00" in event.description
    assert "payments/" not in event.description
    assert "evidencia-secreta.pdf" not in event.description
    assert ".pdf" not in event.description


@pytest.mark.parametrize("role_fixture", ["editor_user", "visor_user"])
def test_only_admin_can_delete_payments(request, role_fixture, make_payment):
    user = request.getfixturevalue(role_fixture)
    payment = make_payment()

    with pytest.raises(PermissionDenied):
        delete_payment(actor=user, payment=payment)

    assert Payment.objects.filter(pk=payment.pk).exists()
    event = _delete_events().get()
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor == user
    assert event.target_id == str(payment.pk)


def test_unauthenticated_actor_is_denied_and_audited(make_payment):
    payment = make_payment()

    with pytest.raises(PermissionDenied):
        delete_payment(actor=None, payment=payment)

    assert Payment.objects.filter(pk=payment.pk).exists()
    event = _delete_events().get()
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor is None
    assert event.description == "Eliminación de pago sin actor autenticado"


def test_non_persisted_payment_is_rejected_and_audited(admin_user):
    payment = Payment()

    with pytest.raises(ValueError):
        delete_payment(actor=admin_user, payment=payment)

    event = _delete_events().get()
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor == admin_user


def test_missing_payment_is_audited(admin_user, make_payment):
    payment = make_payment()
    payment_id = payment.pk
    Payment.objects.filter(pk=payment_id).delete()

    with pytest.raises(Payment.DoesNotExist):
        delete_payment(actor=admin_user, payment=payment)

    event = _delete_events().get()
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor == admin_user
    assert event.target_id == str(payment_id)
    assert event.description == "Pago no encontrado para eliminación"


def test_file_deletion_failure_returns_a_warning_and_keeps_payment_deleted(
    admin_user,
    make_entry,
    media_root,
    django_capture_on_commit_callbacks,
    monkeypatch,
):
    payment = create_payment(
        actor=admin_user,
        data=_payment_data(make_entry(), evidence_files=[_pdf_upload()]),
    )

    monkeypatch.setattr("apps.payments.services.delete_stored_files", lambda items: 1)

    with django_capture_on_commit_callbacks(execute=True):
        warnings = delete_payment(actor=admin_user, payment=payment)

    assert warnings == ["No se pudieron eliminar 1 archivo(s) de evidencia."]
    assert not Payment.objects.filter(pk=payment.pk).exists()
    event = _delete_events().get()
    assert event.result == AuditEvent.Result.SUCCESS


def test_rollback_keeps_payment_evidences_and_files_when_audit_fails(
    admin_user,
    make_entry,
    media_root,
    monkeypatch,
):
    payment = create_payment(
        actor=admin_user,
        data=_payment_data(make_entry(), evidence_files=[_pdf_upload()]),
    )
    evidence = payment.evidence_files.get()
    evidence_path = Path(media_root / evidence.file.name)

    def failing_success(**kwargs):
        raise RuntimeError("fallo simulado de auditoría")

    monkeypatch.setattr("apps.payments.services.record_success", failing_success)

    with pytest.raises(RuntimeError):
        delete_payment(actor=admin_user, payment=payment)

    assert Payment.objects.filter(pk=payment.pk).exists()
    assert PaymentEvidence.objects.filter(pk=evidence.pk).exists()
    assert evidence_path.exists()
    event = _delete_events().get()
    assert event.result == AuditEvent.Result.FAILURE
    assert event.description == "Eliminación de pago rechazada"
