"""Pruebas de las vistas de alta y edición de Pagos."""

from datetime import timedelta
from io import BytesIO
from pathlib import Path

import pytest
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.audit.models import AuditEvent
from apps.payments.models import Payment, PaymentEvidence

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
CREATE = AuditEvent.Action.CREATE_PAYMENT
UPDATE = AuditEvent.Action.UPDATE_PAYMENT


def _login(client, user, password=PASSWORD):
    assert client.login(username=user.username, password=password)


def _form_data(entry, **overrides):
    today = timezone.localdate()
    data = {
        "directory_entry": entry.pk,
        "amount": "1200.00",
        "period_year": str(today.year),
        "period_month": str(today.month),
        "deposit_date": today.isoformat(),
        "notes": "Pago de prueba",
    }
    data.update(overrides)
    return data


def _image_upload(name="foto.jpg"):
    buffer = BytesIO()
    Image.new("RGB", (8, 8), "red").save(buffer, format="JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def _pdf_upload(name="comprobante.pdf"):
    return SimpleUploadedFile(name, PDF_BYTES, content_type="application/pdf")


def _payment_events(action):
    return AuditEvent.objects.filter(action=action, module=AuditEvent.Module.PAYMENTS)


def test_create_and_edit_require_authentication(client, make_payment):
    payment = make_payment()

    create_response = client.get(reverse("payments:create"))
    edit_response = client.get(reverse("payments:edit", args=[payment.pk]))

    assert create_response.status_code == 302
    assert edit_response.status_code == 302
    assert reverse("accounts:login") in create_response["Location"]
    assert reverse("accounts:login") in edit_response["Location"]
    assert not _payment_events(CREATE).exists()
    assert not _payment_events(UPDATE).exists()


def test_roles_without_write_permission_are_denied_and_audited(
    client,
    visor_user,
    make_payment,
):
    payment = make_payment()
    _login(client, visor_user)

    create_response = client.get(reverse("payments:create"))
    edit_response = client.get(reverse("payments:edit", args=[payment.pk]))

    assert create_response.status_code == 403
    assert edit_response.status_code == 403
    assert _payment_events(CREATE).get().result == AuditEvent.Result.FAILURE
    assert _payment_events(UPDATE).get().result == AuditEvent.Result.FAILURE


def test_editor_can_create_a_minimal_payment(client, editor_user, make_entry):
    entry = make_entry(name="Destinatario del alta", medium="Medio del alta")
    _login(client, editor_user)

    list_response = client.get(reverse("payments:create"))
    assert list_response.status_code == 200

    response = client.post(reverse("payments:create"), _form_data(entry))

    payment = Payment.objects.get()
    assert response.status_code == 302
    assert response["Location"] == reverse("payments:detail", args=[payment.pk])
    assert payment.directory_entry == entry
    assert payment.recipient_name == "Destinatario del alta"
    assert payment.recipient_medium == "Medio del alta"
    assert payment.created_by == editor_user
    assert payment.updated_by == editor_user
    assert _payment_events(CREATE).get().result == AuditEvent.Result.SUCCESS


def test_admin_can_create_a_payment_with_multiple_evidences(
    client,
    admin_user,
    make_entry,
    media_root,
):
    entry = make_entry()
    _login(client, admin_user)

    response = client.post(
        reverse("payments:create"),
        {
            **_form_data(entry),
            "evidence_files": [_image_upload("foto.jpg"), _pdf_upload("comprobante.pdf")],
        },
    )

    payment = Payment.objects.get()
    assert response.status_code == 302
    evidences = list(payment.evidence_files.order_by("id"))
    assert [evidence.content_type for evidence in evidences] == [
        PaymentEvidence.ContentType.JPEG,
        PaymentEvidence.ContentType.PDF,
    ]
    assert all((media_root / evidence.file.name).exists() for evidence in evidences)
    assert _payment_events(CREATE).get().result == AuditEvent.Result.SUCCESS


def test_create_rejects_invalid_form_without_writing_and_audits_once(
    client,
    admin_user,
    make_entry,
):
    entry = make_entry()
    _login(client, admin_user)

    response = client.post(reverse("payments:create"), _form_data(entry, amount="0.00"))

    assert response.status_code == 200
    assert Payment.objects.count() == 0
    assert _payment_events(CREATE).count() == 1
    assert _payment_events(CREATE).get().result == AuditEvent.Result.FAILURE
    assert "El monto debe ser mayor que cero." in response.content.decode()


def test_create_rejects_future_period_and_date(
    client,
    admin_user,
    make_entry,
):
    entry = make_entry()
    _login(client, admin_user)
    today = timezone.localdate()

    response = client.post(
        reverse("payments:create"),
        _form_data(
            entry,
            period_year=str(today.year + 1),
            period_month="1",
            deposit_date=(today + timedelta(days=1)).isoformat(),
        ),
    )

    assert response.status_code == 200
    assert Payment.objects.count() == 0
    content = response.content.decode()
    assert "El periodo no puede ser futuro." in content
    assert "La fecha de depósito no puede ser futura." in content


def test_duplicate_warning_does_not_write_and_confirm_persists(
    client,
    admin_user,
    make_entry,
    make_payment,
):
    entry = make_entry()
    make_payment(directory_entry=entry)
    _login(client, admin_user)

    warning = client.post(reverse("payments:create"), _form_data(entry))

    assert warning.status_code == 200
    assert Payment.objects.filter(directory_entry=entry).count() == 1
    assert "Este destinatario ya tiene un pago en este periodo" in warning.content.decode()
    assert _payment_events(CREATE).count() == 1
    assert _payment_events(CREATE).get().result == AuditEvent.Result.FAILURE

    confirmed = client.post(
        reverse("payments:create"),
        _form_data(entry, confirm_duplicate="1"),
    )

    assert confirmed.status_code == 302
    assert Payment.objects.filter(directory_entry=entry).count() == 2
    assert _payment_events(CREATE).filter(result=AuditEvent.Result.SUCCESS).count() == 1


def test_edit_shows_the_historical_snapshot_without_editable_entry(
    client,
    admin_user,
    make_payment,
):
    payment = make_payment(
        recipient_folio="DIR-000900",
        recipient_name="Nombre Histórico",
        recipient_medium="Medio Histórico",
    )
    _login(client, admin_user)

    response = client.get(reverse("payments:edit", args=[payment.pk]))
    content = response.content.decode()

    assert response.status_code == 200
    assert "DIR-000900" in content
    assert "Nombre Histórico" in content
    assert "Medio Histórico" in content
    assert "Destinatario histórico (no editable)" in content
    assert 'name="directory_entry"' not in content


def test_edit_updates_editable_fields_and_keeps_the_snapshot(
    client,
    admin_user,
    make_payment,
):
    payment = make_payment()
    original_entry = payment.directory_entry
    original_name = payment.recipient_name
    _login(client, admin_user)

    response = client.post(
        reverse("payments:edit", args=[payment.pk]),
        {
            "amount": "2500.50",
            "period_year": str(payment.period_year),
            "period_month": str(payment.period_month),
            "deposit_date": payment.deposit_date.isoformat(),
            "notes": "Notas editadas",
        },
    )

    payment.refresh_from_db()
    assert response.status_code == 302
    assert str(payment.amount) == "2500.50"
    assert payment.notes == "Notas editadas"
    assert payment.directory_entry == original_entry
    assert payment.recipient_name == original_name
    assert _payment_events(UPDATE).count() == 1
    assert _payment_events(UPDATE).get().result == AuditEvent.Result.SUCCESS


def test_edit_duplicate_check_excludes_the_payment_itself(
    client,
    admin_user,
    make_payment,
):
    payment = make_payment()
    _login(client, admin_user)

    response = client.post(
        reverse("payments:edit", args=[payment.pk]),
        {
            "amount": "1900.00",
            "period_year": str(payment.period_year),
            "period_month": str(payment.period_month),
            "deposit_date": payment.deposit_date.isoformat(),
            "notes": "",
        },
    )

    payment.refresh_from_db()
    assert response.status_code == 302
    assert str(payment.amount) == "1900.00"


def test_edit_removes_a_selected_evidence_and_its_file(
    client,
    admin_user,
    make_payment,
    media_root,
    django_capture_on_commit_callbacks,
):
    payment = make_payment()
    evidence = PaymentEvidence.objects.create(
        payment=payment,
        original_name="viejo.pdf",
        content_type=PaymentEvidence.ContentType.PDF,
        size=len(PDF_BYTES),
    )
    evidence.file.save("viejo.pdf", ContentFile(PDF_BYTES), save=True)
    stored_path = Path(media_root / evidence.file.name)
    assert stored_path.exists()
    _login(client, admin_user)

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            reverse("payments:edit", args=[payment.pk]),
            {
                "amount": "1300.00",
                "period_year": str(payment.period_year),
                "period_month": str(payment.period_month),
                "deposit_date": payment.deposit_date.isoformat(),
                "notes": "",
                "remove_evidence_ids": [str(evidence.pk)],
            },
        )

    assert response.status_code == 302
    assert not PaymentEvidence.objects.filter(pk=evidence.pk).exists()
    assert not stored_path.exists()


def test_edit_invalid_form_is_audited_once(
    client,
    admin_user,
    make_payment,
):
    payment = make_payment()
    _login(client, admin_user)

    response = client.post(
        reverse("payments:edit", args=[payment.pk]),
        {
            "amount": "-1.00",
            "period_year": str(payment.period_year),
            "period_month": str(payment.period_month),
            "deposit_date": payment.deposit_date.isoformat(),
            "notes": "",
        },
    )

    assert response.status_code == 200
    assert _payment_events(UPDATE).count() == 1
    assert _payment_events(UPDATE).get().result == AuditEvent.Result.FAILURE
    payment.refresh_from_db()
    assert str(payment.amount) == "1500.00"


def test_list_shows_new_payment_action_for_write_roles(client, admin_user, editor_user):
    _login(client, admin_user)
    admin_content = client.get(reverse("payments:list")).content.decode()

    assert reverse("payments:create") in admin_content
    assert "Nuevo pago" in admin_content

    client.logout()
    _login(client, editor_user)
    editor_content = client.get(reverse("payments:list")).content.decode()

    assert reverse("payments:create") in editor_content
    assert "Nuevo pago" in editor_content


def test_list_hides_new_payment_action_from_visor(client, visor_user):
    _login(client, visor_user)

    content = client.get(reverse("payments:list")).content.decode()

    assert reverse("payments:create") not in content
    assert "Nuevo pago" not in content


def test_detail_shows_edit_action_for_write_roles(
    client,
    admin_user,
    editor_user,
    make_payment,
):
    payment = make_payment()
    _login(client, admin_user)
    admin_content = client.get(reverse("payments:detail", args=[payment.pk])).content.decode()

    assert reverse("payments:edit", args=[payment.pk]) in admin_content
    assert "Editar" in admin_content

    client.logout()
    _login(client, editor_user)
    editor_content = client.get(reverse("payments:detail", args=[payment.pk])).content.decode()

    assert reverse("payments:edit", args=[payment.pk]) in editor_content
    assert "Editar" in editor_content


def test_detail_hides_edit_action_from_visor(client, visor_user, make_payment):
    payment = make_payment()
    _login(client, visor_user)

    content = client.get(reverse("payments:detail", args=[payment.pk])).content.decode()

    assert reverse("payments:edit", args=[payment.pk]) not in content
    assert "Editar" not in content
