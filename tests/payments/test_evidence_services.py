"""Pruebas de servicios, formularios y ciclo de vida de evidencias."""

import re
from pathlib import Path

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.storage import FileSystemStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.payments.files import MAX_EVIDENCE_FILES
from apps.payments.forms import (
    MultipleFileField,
    PaymentWithEvidenceForm,
    save_payment_from_form,
)
from apps.payments.models import Payment, PaymentEvidence
from apps.payments.services import (
    create_payment,
    remove_payment_evidence,
    update_payment,
)

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


def pdf_upload(name="comprobante.pdf"):
    return SimpleUploadedFile(name, PDF_BYTES, content_type="application/pdf")


def payment_payload(entry, **overrides):
    today = timezone.localdate()
    data = {
        "directory_entry": entry,
        "amount": "1200.00",
        "period_year": today.year,
        "period_month": today.month,
        "deposit_date": today,
        "notes": "Pago con evidencias",
    }
    data.update(overrides)
    return data


def form_payload(entry, **overrides):
    today = timezone.localdate()
    data = {
        "directory_entry": entry.pk,
        "amount": "1200.00",
        "period_year": str(today.year),
        "period_month": str(today.month),
        "deposit_date": today.isoformat(),
        "notes": "Pago desde formulario",
    }
    data.update(overrides)
    return data


def evidence_files(payment):
    return list(payment.evidence_files.order_by("id"))


def saved_files(media_root):
    root = media_root / "payments"
    if not root.exists():
        return []
    return [path for path in root.rglob("*") if path.is_file()]


def assert_private_path(media_root, evidence):
    today = timezone.localdate()
    name = Path(evidence.file.name)
    assert name.parent.as_posix() == f"payments/{today.year:04d}/{today.month:02d}"
    assert re.fullmatch(r"[0-9a-f]{32}\.[a-z0-9]+", name.name)
    assert (media_root / evidence.file.name).exists()


def test_create_payment_persists_valid_evidence_with_private_paths(
    make_entry,
    admin_user,
    media_root,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(
            make_entry(),
            evidence_files=[pdf_upload(), pdf_upload("segundo.pdf")],
        ),
    )

    evidences = evidence_files(payment)
    assert len(evidences) == 2
    for evidence in evidences:
        assert evidence.content_type == "application/pdf"
        assert evidence.size == len(PDF_BYTES)
        assert_private_path(media_root, evidence)


def test_create_payment_rejects_invalid_evidence_without_persisting(
    make_entry,
    admin_user,
    media_root,
):
    with pytest.raises(ValidationError):
        create_payment(
            actor=admin_user,
            data=payment_payload(
                make_entry(),
                evidence_files=[
                    pdf_upload("valido.pdf"),
                    SimpleUploadedFile("falso.pdf", b"sin firma", content_type="application/pdf"),
                ],
            ),
        )

    assert Payment.objects.count() == 0
    assert saved_files(media_root) == []
    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE


def test_create_payment_enforces_the_evidence_limit(make_entry, admin_user):
    files = [pdf_upload(f"evidencia-{index}.pdf") for index in range(11)]

    with pytest.raises(ValidationError):
        create_payment(
            actor=admin_user,
            data=payment_payload(make_entry(), evidence_files=files),
        )

    assert Payment.objects.count() == 0
    assert PaymentEvidence.objects.count() == 0


def test_create_payment_cleans_files_when_a_later_evidence_fails(
    make_entry,
    admin_user,
    media_root,
    monkeypatch,
):
    original_save = PaymentEvidence.save
    calls = {"count": 0}

    def failing_save(self, *args, **kwargs):
        calls["count"] += 1
        if calls["count"] == 2:
            raise RuntimeError("fallo simulado al guardar la evidencia")
        return original_save(self, *args, **kwargs)

    monkeypatch.setattr(PaymentEvidence, "save", failing_save)

    with pytest.raises(RuntimeError):
        create_payment(
            actor=admin_user,
            data=payment_payload(
                make_entry(),
                evidence_files=[pdf_upload("uno.pdf"), pdf_upload("dos.pdf")],
            ),
        )

    assert Payment.objects.count() == 0
    assert PaymentEvidence.objects.count() == 0
    assert saved_files(media_root) == []


def test_audit_events_do_not_store_file_names(make_entry, admin_user, media_root):
    create_payment(
        actor=admin_user,
        data=payment_payload(
            make_entry(),
            evidence_files=[pdf_upload("nombre-confidencial.pdf")],
        ),
    )

    event = AuditEvent.objects.get(
        action=AuditEvent.Action.CREATE_PAYMENT,
        result=AuditEvent.Result.SUCCESS,
    )
    assert "nombre-confidencial" not in event.description
    assert "payments/" not in event.description
    assert "nombre-confidencial" not in event.target_id


def test_update_payment_adds_and_removes_evidence_after_commit(
    make_entry,
    admin_user,
    media_root,
    django_capture_on_commit_callbacks,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(
            make_entry(),
            evidence_files=[pdf_upload("uno.pdf"), pdf_upload("dos.pdf")],
        ),
    )
    removed = evidence_files(payment)[0]
    removed_path = media_root / removed.file.name

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        updated = update_payment(
            actor=admin_user,
            payment=payment,
            data={
                "remove_evidence_ids": [str(removed.pk)],
                "evidence_files": [pdf_upload("nuevo.pdf")],
            },
        )

    assert len(callbacks) == 1
    assert not PaymentEvidence.objects.filter(pk=removed.pk).exists()
    assert not removed_path.exists()
    assert updated.evidence_files.count() == 2
    names = {evidence.original_name for evidence in evidence_files(updated)}
    assert names == {"dos.pdf", "nuevo.pdf"}
    assert updated.evidence_deletion_warnings == []


def test_update_rejects_evidence_from_another_payment(
    make_entry,
    admin_user,
    media_root,
):
    first = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    second = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("dos.pdf")]),
    )
    foreign = evidence_files(second)[0]
    foreign_path = media_root / foreign.file.name

    with pytest.raises(ValidationError):
        update_payment(
            actor=admin_user,
            payment=first,
            data={"remove_evidence_ids": [str(foreign.pk)]},
        )

    assert first.evidence_files.count() == 1
    assert second.evidence_files.count() == 1
    assert foreign_path.exists()
    event = AuditEvent.objects.get(
        action=AuditEvent.Action.UPDATE_PAYMENT,
        result=AuditEvent.Result.FAILURE,
    )
    assert event.result == AuditEvent.Result.FAILURE


def test_update_enforces_total_evidence_limit(make_entry, admin_user, media_root):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(
            make_entry(),
            evidence_files=[
                pdf_upload(f"evidencia-{index}.pdf") for index in range(MAX_EVIDENCE_FILES)
            ],
        ),
    )

    with pytest.raises(ValidationError):
        update_payment(
            actor=admin_user,
            payment=payment,
            data={"evidence_files": [pdf_upload("extra.pdf")]},
        )

    assert payment.evidence_files.count() == MAX_EVIDENCE_FILES
    assert len(list((media_root / "payments").rglob("*.pdf"))) == MAX_EVIDENCE_FILES


def test_invalid_update_keeps_existing_evidence(
    make_entry,
    admin_user,
    media_root,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    existing = evidence_files(payment)[0]
    existing_path = media_root / existing.file.name

    with pytest.raises(ValidationError):
        update_payment(
            actor=admin_user,
            payment=payment,
            data={
                "evidence_files": [
                    SimpleUploadedFile("roto.png", b"no es una imagen", content_type="image/png")
                ]
            },
        )

    assert payment.evidence_files.count() == 1
    assert existing_path.exists()


def test_update_cleans_new_files_when_audit_fails(
    make_entry,
    admin_user,
    media_root,
    monkeypatch,
):
    payment = create_payment(actor=admin_user, data=payment_payload(make_entry()))

    def failing_success(**kwargs):
        raise RuntimeError("fallo simulado de auditoría")

    monkeypatch.setattr("apps.payments.services.record_success", failing_success)

    with pytest.raises(RuntimeError):
        update_payment(
            actor=admin_user,
            payment=payment,
            data={"evidence_files": [pdf_upload("no-debe-quedar.pdf")]},
        )

    assert payment.evidence_files.count() == 0
    assert saved_files(media_root) == []


def test_remove_evidence_requires_change_permission(
    make_entry,
    admin_user,
    visor_user,
    media_root,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    evidence = evidence_files(payment)[0]
    evidence_path = media_root / evidence.file.name

    with pytest.raises(PermissionDenied):
        remove_payment_evidence(actor=visor_user, evidence=evidence)

    assert PaymentEvidence.objects.filter(pk=evidence.pk).exists()
    assert evidence_path.exists()
    event = AuditEvent.objects.get(
        action=AuditEvent.Action.UPDATE_PAYMENT,
        result=AuditEvent.Result.FAILURE,
    )
    assert event.actor == visor_user


def test_remove_evidence_deletes_the_file_after_commit(
    make_entry,
    admin_user,
    media_root,
    django_capture_on_commit_callbacks,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    evidence = evidence_files(payment)[0]
    evidence_path = media_root / evidence.file.name

    with django_capture_on_commit_callbacks(execute=True):
        warnings = remove_payment_evidence(actor=admin_user, evidence=evidence)

    assert warnings == []
    assert not PaymentEvidence.objects.filter(pk=evidence.pk).exists()
    assert not evidence_path.exists()
    event = AuditEvent.objects.get(
        action=AuditEvent.Action.UPDATE_PAYMENT,
        result=AuditEvent.Result.SUCCESS,
    )
    assert event.description == "Eliminación de evidencia de pago"


def test_remove_evidence_warns_when_physical_delete_fails(
    make_entry,
    admin_user,
    media_root,
    monkeypatch,
    django_capture_on_commit_callbacks,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    evidence = evidence_files(payment)[0]

    def failing_delete(self, name):
        raise OSError("fallo simulado de borrado")

    monkeypatch.setattr(FileSystemStorage, "delete", failing_delete)

    with django_capture_on_commit_callbacks(execute=True):
        warnings = remove_payment_evidence(actor=admin_user, evidence=evidence)

    assert warnings
    assert "No se pudieron eliminar" in warnings[0]
    assert not PaymentEvidence.objects.filter(pk=evidence.pk).exists()


def test_form_saves_multiple_evidence(make_entry, admin_user, media_root):
    form = PaymentWithEvidenceForm(
        data=form_payload(make_entry()),
        files={"evidence_files": [pdf_upload("uno.pdf"), pdf_upload("dos.pdf")]},
    )

    assert form.is_valid(), form.errors
    payment = save_payment_from_form(actor=admin_user, form=form)

    assert payment.evidence_files.count() == 2


def test_form_rejects_invalid_evidence(make_entry):
    form = PaymentWithEvidenceForm(
        data=form_payload(make_entry()),
        files={
            "evidence_files": [SimpleUploadedFile("falso.png", b"texto", content_type="image/png")]
        },
    )

    assert not form.is_valid()
    assert "evidence_files" in form.errors


def test_form_lists_existing_evidence_for_removal(
    make_entry,
    admin_user,
    media_root,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )

    form = PaymentWithEvidenceForm(instance=payment)

    choices = list(form.fields["remove_evidence_ids"].choices)
    assert len(choices) == 1
    assert choices[0][1] == "uno.pdf"


def test_update_payment_with_form_removes_evidence(
    make_entry,
    admin_user,
    media_root,
    django_capture_on_commit_callbacks,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    evidence = evidence_files(payment)[0]
    evidence_path = media_root / evidence.file.name
    form = PaymentWithEvidenceForm(
        instance=payment,
        data=form_payload(
            payment.directory_entry,
            remove_evidence_ids=[str(evidence.pk)],
        ),
    )

    assert form.is_valid(), form.errors
    with django_capture_on_commit_callbacks(execute=True):
        updated = save_payment_from_form(actor=admin_user, form=form)

    assert updated.evidence_files.count() == 0
    assert not evidence_path.exists()


def test_create_accepts_a_single_upload_object(make_entry, admin_user, media_root):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=pdf_upload()),
    )

    assert payment.evidence_files.count() == 1


def test_update_accepts_a_single_removal_id(
    make_entry,
    admin_user,
    media_root,
    django_capture_on_commit_callbacks,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    evidence = evidence_files(payment)[0]

    with django_capture_on_commit_callbacks(execute=True):
        updated = update_payment(
            actor=admin_user,
            payment=payment,
            data={"remove_evidence_ids": str(evidence.pk)},
        )

    assert updated.evidence_files.count() == 0


@pytest.mark.parametrize("value", ["abc", 0, -1])
def test_update_rejects_invalid_removal_ids(
    make_entry,
    admin_user,
    media_root,
    value,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )

    with pytest.raises(ValidationError):
        update_payment(
            actor=admin_user,
            payment=payment,
            data={"remove_evidence_ids": value},
        )

    assert payment.evidence_files.count() == 1


def test_remove_evidence_without_actor_is_denied(
    make_entry,
    admin_user,
    media_root,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    evidence = evidence_files(payment)[0]

    with pytest.raises(PermissionDenied):
        remove_payment_evidence(actor=None, evidence=evidence)

    assert PaymentEvidence.objects.filter(pk=evidence.pk).exists()


def test_remove_unpersisted_evidence_is_rejected(admin_user):
    with pytest.raises(ValueError):
        remove_payment_evidence(actor=admin_user, evidence=PaymentEvidence())

    event = AuditEvent.objects.get(
        action=AuditEvent.Action.UPDATE_PAYMENT,
        result=AuditEvent.Result.FAILURE,
    )
    assert event.result == AuditEvent.Result.FAILURE


def test_remove_missing_evidence_is_rejected(
    make_entry,
    admin_user,
    media_root,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    evidence = evidence_files(payment)[0]
    PaymentEvidence.objects.filter(pk=evidence.pk).delete()

    with pytest.raises(ValidationError):
        remove_payment_evidence(actor=admin_user, evidence=evidence)

    event = AuditEvent.objects.get(
        action=AuditEvent.Action.UPDATE_PAYMENT,
        result=AuditEvent.Result.FAILURE,
    )
    assert event.description == "Eliminación de evidencia rechazada"


def test_remove_evidence_rolls_back_when_audit_fails(
    make_entry,
    admin_user,
    media_root,
    monkeypatch,
):
    payment = create_payment(
        actor=admin_user,
        data=payment_payload(make_entry(), evidence_files=[pdf_upload("uno.pdf")]),
    )
    evidence = evidence_files(payment)[0]
    evidence_path = media_root / evidence.file.name

    def failing_success(**kwargs):
        raise RuntimeError("fallo simulado de auditoría")

    monkeypatch.setattr("apps.payments.services.record_success", failing_success)

    with pytest.raises(RuntimeError):
        remove_payment_evidence(actor=admin_user, evidence=evidence)

    assert PaymentEvidence.objects.filter(pk=evidence.pk).exists()
    assert evidence_path.exists()


def test_form_accepts_no_evidence(make_entry, admin_user, media_root):
    form = PaymentWithEvidenceForm(data=form_payload(make_entry()))

    assert form.is_valid(), form.errors
    payment = save_payment_from_form(actor=admin_user, form=form)

    assert payment.evidence_files.count() == 0


def test_multiple_file_field_accepts_single_data():
    cleaned = MultipleFileField().clean(pdf_upload())

    assert len(cleaned) == 1


def test_saving_an_invalid_form_raises():
    form = PaymentWithEvidenceForm(data={})

    with pytest.raises(ValidationError):
        save_payment_from_form(actor=None, form=form)
