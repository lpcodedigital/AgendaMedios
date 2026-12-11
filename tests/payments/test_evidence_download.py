"""Pruebas de descarga autenticada y auditoría de evidencias de Pagos."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.audit.models import AuditEvent
from apps.payments.models import PaymentEvidence

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
LOGIN_URL = reverse("accounts:login")
DOWNLOAD = AuditEvent.Action.DOWNLOAD_PAYMENT_EVIDENCE


def _login(client, user, password=PASSWORD):
    assert client.login(username=user.username, password=password)


def _make_evidence(payment, *, name, content_type, content):
    upload = SimpleUploadedFile(name, content, content_type=content_type)
    return PaymentEvidence.objects.create(
        payment=payment,
        file=upload,
        original_name=name,
        content_type=content_type,
        size=len(content),
    )


def _url(evidence):
    return reverse("payments:evidence", args=[evidence.pk])


def _download_events():
    return AuditEvent.objects.filter(
        action=DOWNLOAD,
        module=AuditEvent.Module.PAYMENTS,
    )


def test_evidence_requires_authentication(client, media_root, make_payment):
    evidence = _make_evidence(
        make_payment(),
        name="comprobante.png",
        content_type="image/png",
        content=b"imagen",
    )

    response = client.get(_url(evidence))

    assert response.status_code == 302
    assert response["Location"].startswith(LOGIN_URL)
    assert not _download_events().exists()


def test_user_without_permission_is_denied_and_audited(
    client,
    media_root,
    make_user,
    make_payment,
):
    evidence = _make_evidence(
        make_payment(),
        name="comprobante.png",
        content_type="image/png",
        content=b"imagen",
    )
    user = make_user()
    _login(client, user)

    response = client.get(_url(evidence))

    assert response.status_code == 403
    event = _download_events().get()
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor_id == user.pk
    assert event.target_type == "payment_evidence"
    assert event.target_id == str(evidence.pk)
    assert event.description == "Descarga de evidencia de pago denegada"


def test_image_is_inline_audited_and_not_public(
    client,
    media_root,
    visor_user,
    make_payment,
):
    content = b"\x89PNG\r\n\x1a\ncontenido"
    evidence = _make_evidence(
        make_payment(),
        name="foto.png",
        content_type="image/png",
        content=content,
    )
    _login(client, visor_user)

    response = client.get(_url(evidence))

    assert response.status_code == 200
    assert response["Content-Type"] == "image/png"
    assert response["Content-Disposition"].startswith("inline")
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Cache-Control"] == "private, no-store"
    assert b"".join(response.streaming_content) == content

    event = _download_events().get()
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.actor_id == visor_user.pk
    assert event.target_type == "payment_evidence"
    assert event.target_id == str(evidence.pk)
    assert event.description == "Descarga de evidencia de pago"
    assert not AuditEvent.objects.filter(
        action=AuditEvent.Action.VIEW_PAYMENT,
        module=AuditEvent.Module.PAYMENTS,
    ).exists()


def test_pdf_is_delivered_as_attachment(client, media_root, visor_user, make_payment):
    content = b"%PDF-1.4\ncontenido de prueba\n%%EOF"
    evidence = _make_evidence(
        make_payment(),
        name="comprobante.pdf",
        content_type="application/pdf",
        content=content,
    )
    _login(client, visor_user)

    response = client.get(_url(evidence))

    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert response["Content-Disposition"].startswith("attachment")
    assert "comprobante.pdf" in response["Content-Disposition"]
    assert response["X-Content-Type-Options"] == "nosniff"
    assert b"".join(response.streaming_content) == content
    assert _download_events().get().result == AuditEvent.Result.SUCCESS


def test_missing_evidence_returns_404_and_is_audited(client, visor_user):
    _login(client, visor_user)

    response = client.get(reverse("payments:evidence", args=[999_999]))

    assert response.status_code == 404
    event = _download_events().get()
    assert event.result == AuditEvent.Result.FAILURE
    assert event.target_id == "999999"
    assert event.description == "Evidencia de pago no encontrada"


def test_missing_physical_file_returns_404_and_is_audited(
    client,
    media_root,
    visor_user,
    make_payment,
):
    evidence = _make_evidence(
        make_payment(),
        name="foto.png",
        content_type="image/png",
        content=b"imagen",
    )
    evidence.file.storage.delete(evidence.file.name)
    _login(client, visor_user)

    response = client.get(_url(evidence))

    assert response.status_code == 404
    event = _download_events().get()
    assert event.result == AuditEvent.Result.FAILURE
    assert event.target_id == str(evidence.pk)
    assert event.description == "Archivo de evidencia de pago no encontrado"


def test_detail_lists_evidence_with_authenticated_link(
    client,
    media_root,
    visor_user,
    make_payment,
):
    evidence = _make_evidence(
        make_payment(),
        name="foto-detail.png",
        content_type="image/png",
        content=b"imagen",
    )
    _login(client, visor_user)

    response = client.get(reverse("payments:detail", args=[evidence.payment_id]))
    content = response.content.decode()

    assert response.status_code == 200
    assert "foto-detail.png" in content
    assert _url(evidence) in content
