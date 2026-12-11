"""Pruebas del ciclo de vida físico de las evidencias de Pagos."""

from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.audit.models import AuditEvent
from apps.payments.models import Payment, PaymentEvidence
from apps.payments.services import (
    create_payment,
    remove_payment_evidence,
    update_payment,
)

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


def pdf_upload(name="comprobante.pdf"):
    return SimpleUploadedFile(name, PDF_BYTES, content_type="application/pdf")


def payload(entry, **overrides):
    from django.utils import timezone

    today = timezone.localdate()
    data = {
        "directory_entry": entry,
        "amount": "900.00",
        "period_year": today.year,
        "period_month": today.month,
        "deposit_date": today,
        "notes": "",
    }
    data.update(overrides)
    return data


def saved_files(media_root):
    root = media_root / "payments"
    if not root.exists():
        return []
    return [path for path in root.rglob("*") if path.is_file()]


def test_create_rollback_removes_files_when_audit_fails(
    make_entry,
    admin_user,
    media_root,
    monkeypatch,
):
    def failing_success(**kwargs):
        raise RuntimeError("fallo simulado de auditoría")

    monkeypatch.setattr("apps.payments.services.record_success", failing_success)

    with pytest.raises(RuntimeError):
        create_payment(
            actor=admin_user,
            data=payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
        )

    assert Payment.objects.count() == 0
    assert PaymentEvidence.objects.count() == 0
    assert saved_files(media_root) == []
    event = AuditEvent.objects.get(
        action=AuditEvent.Action.CREATE_PAYMENT,
        result=AuditEvent.Result.FAILURE,
    )
    assert event.result == AuditEvent.Result.FAILURE


def test_update_rollback_restores_evidence_rows_and_keeps_old_files(
    make_entry,
    admin_user,
    media_root,
    monkeypatch,
):
    payment = create_payment(
        actor=admin_user,
        data=payload(make_entry(), evidence_files=[pdf_upload("existente.pdf")]),
    )
    existing = payment.evidence_files.get()
    existing_path = media_root / existing.file.name

    def failing_success(**kwargs):
        raise RuntimeError("fallo simulado de auditoría")

    monkeypatch.setattr("apps.payments.services.record_success", failing_success)

    with pytest.raises(RuntimeError):
        update_payment(
            actor=admin_user,
            payment=payment,
            data={
                "remove_evidence_ids": [str(existing.pk)],
                "evidence_files": [pdf_upload("nuevo.pdf")],
            },
        )

    assert payment.evidence_files.count() == 1
    assert PaymentEvidence.objects.filter(pk=existing.pk).exists()
    assert existing_path.exists()
    assert len(saved_files(media_root)) == 1


def test_evidence_file_is_deleted_only_when_on_commit_runs(
    make_entry,
    admin_user,
    media_root,
    django_capture_on_commit_callbacks,
):
    payment = create_payment(
        actor=admin_user,
        data=payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    evidence = payment.evidence_files.get()
    evidence_path = Path(media_root / evidence.file.name)

    with django_capture_on_commit_callbacks() as callbacks:
        update_payment(
            actor=admin_user,
            payment=payment,
            data={"remove_evidence_ids": [str(evidence.pk)]},
        )

    assert len(callbacks) == 1
    assert not PaymentEvidence.objects.filter(pk=evidence.pk).exists()
    assert evidence_path.exists()

    callbacks[0]()

    assert not evidence_path.exists()


def test_file_cleanup_is_idempotent_when_file_is_already_gone(
    make_entry,
    admin_user,
    media_root,
    django_capture_on_commit_callbacks,
):
    payment = create_payment(
        actor=admin_user,
        data=payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    evidence = payment.evidence_files.get()
    evidence_path = media_root / evidence.file.name
    evidence_path.unlink()

    with django_capture_on_commit_callbacks(execute=True):
        warnings = remove_payment_evidence(actor=admin_user, evidence=evidence)

    assert warnings == []
    assert not evidence_path.exists()
