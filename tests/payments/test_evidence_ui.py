"""Pruebas de la interfaz de evidencias, cámara, vista previa y formulario."""

from io import BytesIO
from pathlib import Path

import pytest
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from apps.directory.models import DirectoryEntry
from apps.payments.forms import MultipleFileField, PaymentWithEvidenceForm
from apps.payments.models import Payment, PaymentEvidence

pytestmark = pytest.mark.django_db

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


def _login(client, user, password="Clave-segura-2026"):
    assert client.login(username=user.username, password=password)


def _form_data(entry, **overrides):
    today = timezone.localdate()
    data = {
        "directory_entry": entry.pk,
        "amount": "1200.00",
        "period_year": str(today.year),
        "period_month": str(today.month),
        "deposit_date": today.isoformat(),
        "notes": "",
    }
    data.update(overrides)
    return data


def _image_upload(name="foto.jpg"):
    buffer = BytesIO()
    Image.new("RGB", (8, 8), "red").save(buffer, format="JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def _add_evidence(payment, name="comprobante.pdf"):
    evidence = PaymentEvidence.objects.create(
        payment=payment,
        original_name=name,
        content_type=PaymentEvidence.ContentType.PDF,
        size=len(PDF_BYTES),
    )
    evidence.file.save(name, ContentFile(PDF_BYTES), save=True)
    return evidence


def test_evidence_field_supports_multiple_files_and_states_limits():
    form = PaymentWithEvidenceForm()
    field = form.fields["evidence_files"]

    assert isinstance(field, MultipleFileField)
    assert field.widget.allow_multiple_selected is True
    assert field.widget.attrs["multiple"] is True
    assert ".jpg" in field.widget.attrs["accept"]
    assert ".pdf" in field.widget.attrs["accept"]
    assert "10" in field.help_text
    assert "15" in field.help_text


def test_create_form_renders_searchable_grouped_selector(client, admin_user, make_entry):
    make_entry(name="Reportera Uno")
    make_entry(
        name="Medio Dos",
        kind=DirectoryEntry.Kind.MEDIO,
        medium="Radio Local",
    )
    _login(client, admin_user)

    response = client.get(reverse("payments:create"))
    content = response.content.decode()

    assert response.status_code == 200
    assert 'id="recipient-search"' in content
    assert '<optgroup label="Reportero">' in content
    assert '<optgroup label="Medio">' in content
    assert "Reportera Uno" in content
    assert "Medio Dos" in content


def test_create_form_is_multipart_and_has_camera_preview_and_defaults(
    client,
    admin_user,
):
    _login(client, admin_user)
    today = timezone.localdate()

    response = client.get(reverse("payments:create"))
    content = response.content.decode()

    assert 'enctype="multipart/form-data"' in content
    assert 'name="evidence_files"' in content
    assert "multiple" in content
    assert 'capture="environment"' in content
    assert 'id="payment-camera"' in content
    assert 'id="payment-evidence-preview"' in content
    assert "payments/payment-form.js" in content
    assert f'max="{today.isoformat()}"' in content
    assert f'max="{today.year}"' in content
    assert f'value="{today.year}"' in content
    assert f'value="{today.month}"' in content


def test_edit_form_lists_existing_evidence_with_removal_controls(
    client,
    admin_user,
    make_payment,
    media_root,
):
    payment = make_payment()
    evidence = _add_evidence(payment)
    _login(client, admin_user)

    response = client.get(reverse("payments:edit", args=[payment.pk]))
    content = response.content.decode()

    assert response.status_code == 200
    assert "Evidencias existentes" in content
    assert evidence.original_name in content
    assert 'name="remove_evidence_ids"' in content
    assert f'value="{evidence.pk}"' in content
    assert "Quitar" in content
    assert reverse("payments:evidence", args=[evidence.pk]) in content


def test_edit_form_without_evidence_shows_empty_state(client, admin_user, make_payment):
    payment = make_payment()
    _login(client, admin_user)

    response = client.get(reverse("payments:edit", args=[payment.pk]))

    assert response.status_code == 200
    assert "Sin evidencias registradas." in response.content.decode()


def test_duplicate_warning_shows_confirm_control(
    client,
    admin_user,
    make_entry,
    make_payment,
):
    entry = make_entry()
    make_payment(directory_entry=entry)
    _login(client, admin_user)

    response = client.post(reverse("payments:create"), _form_data(entry))
    content = response.content.decode()

    assert response.status_code == 200
    assert "Este destinatario ya tiene un pago en este periodo" in content
    assert 'name="confirm_duplicate"' in content
    assert 'value="1"' in content
    assert "Continuar y guardar" in content


def test_bound_edit_form_preserves_selected_removal_checkboxes(
    client,
    admin_user,
    make_payment,
    media_root,
):
    payment = make_payment()
    evidence = _add_evidence(payment)
    _login(client, admin_user)

    response = client.post(
        reverse("payments:edit", args=[payment.pk]),
        {
            "amount": "0.00",
            "period_year": str(payment.period_year),
            "period_month": str(payment.period_month),
            "deposit_date": payment.deposit_date.isoformat(),
            "notes": "",
            "remove_evidence_ids": [str(evidence.pk)],
        },
    )
    content = response.content.decode()

    assert response.status_code == 200
    assert payment.evidence_files.filter(pk=evidence.pk).exists()
    marker = f'id="remove-evidence-{evidence.pk}"'
    assert marker in content
    assert content.index(marker) < content.index("checked", content.index(marker))


def test_static_script_implements_camera_preview_and_removal():
    script = Path(settings.BASE_DIR, "static", "payments", "payment-form.js").read_text(
        encoding="utf-8"
    )

    assert "payment-camera" in script
    assert "DataTransfer" in script
    assert "URL.createObjectURL" in script
    assert "recipient-search" in script
    assert "Quitar" in script


def test_create_form_has_clear_search_control_and_live_status(
    client,
    admin_user,
    make_entry,
):
    make_entry(name="Destinatario buscable")
    _login(client, admin_user)

    content = client.get(reverse("payments:create")).content.decode()

    assert 'id="recipient-search-clear"' in content
    assert "Limpiar búsqueda" in content
    assert 'id="recipient-search-status"' in content
    assert 'aria-live="polite"' in content
    assert 'aria-controls="id_directory_entry"' in content


def test_static_script_rebuilds_recipient_options_and_guards_enter():
    script = Path(settings.BASE_DIR, "static", "payments", "payment-form.js").read_text(
        encoding="utf-8"
    )

    # El filtrado reconstruye las opciones visibles en vez de depender de
    # `option.hidden`, que los select nativos no respetan de forma fiable.
    assert "option.hidden =" not in script
    assert "group.hidden =" not in script
    assert 'createElement("optgroup")' in script
    assert "applyRecipientFilter" in script
    assert "recipient-search-clear" in script
    assert "keydown" in script
    assert 'event.key === "Enter"' in script
    assert "preventDefault" in script


def test_created_payment_accepts_image_and_pdf_from_the_form(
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
            "evidence_files": [
                _image_upload(),
                SimpleUploadedFile(
                    "comprobante.pdf",
                    PDF_BYTES,
                    content_type="application/pdf",
                ),
            ],
        },
    )

    assert response.status_code == 302
    payment = Payment.objects.get()
    assert payment.evidence_files.count() == 2
    assert all(
        (media_root / evidence.file.name).exists() for evidence in payment.evidence_files.all()
    )
