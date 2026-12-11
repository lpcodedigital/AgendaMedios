"""Pruebas de las vistas de confirmación y eliminación de Pagos."""

from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.payments.models import Payment
from apps.payments.services import create_payment

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
LOGIN_URL = reverse("accounts:login")
DELETE = AuditEvent.Action.DELETE_PAYMENT


def _login(client, user, password=PASSWORD):
    assert client.login(username=user.username, password=password)


def _delete_url(payment):
    return reverse("payments:delete", args=[payment.pk])


def _delete_events():
    return AuditEvent.objects.filter(action=DELETE, module=AuditEvent.Module.PAYMENTS)


def _pdf_upload(name="comprobante.pdf"):
    return SimpleUploadedFile(name, PDF_BYTES, content_type="application/pdf")


def _create_payment_with_file(actor, make_entry):
    today = timezone.localdate()
    return create_payment(
        actor=actor,
        data={
            "directory_entry": make_entry(),
            "amount": "1500.00",
            "period_year": today.year,
            "period_month": today.month,
            "deposit_date": today,
            "notes": "",
            "evidence_files": [_pdf_upload()],
        },
    )


def test_delete_requires_authentication(client, make_payment):
    payment = make_payment()
    url = _delete_url(payment)

    get_response = client.get(url)
    post_response = client.post(url)

    assert get_response.status_code == 302
    assert get_response["Location"].startswith(LOGIN_URL)
    assert post_response.status_code == 302
    assert post_response["Location"].startswith(LOGIN_URL)
    assert Payment.objects.filter(pk=payment.pk).exists()
    assert not _delete_events().exists()


@pytest.mark.parametrize("role_fixture", ["editor_user", "visor_user"])
def test_non_admin_roles_cannot_delete_and_are_audited(
    request,
    client,
    role_fixture,
    make_payment,
):
    user = request.getfixturevalue(role_fixture)
    payment = make_payment()
    _login(client, user)
    url = _delete_url(payment)

    get_response = client.get(url)
    post_response = client.post(url)

    assert get_response.status_code == 403
    assert post_response.status_code == 403
    assert Payment.objects.filter(pk=payment.pk).exists()
    events = _delete_events().filter(actor=user)
    assert events.count() == 2
    assert set(events.values_list("result", flat=True)) == {AuditEvent.Result.FAILURE}
    assert set(events.values_list("target_id", flat=True)) == {str(payment.pk)}


def test_admin_get_shows_confirmation_without_deleting(client, admin_user, make_payment):
    payment = make_payment(recipient_folio="DIR-000700", recipient_name="Destinatario visible")
    _login(client, admin_user)

    response = client.get(_delete_url(payment))
    content = response.content.decode()

    assert response.status_code == 200
    assert "DIR-000700" in content
    assert "Destinatario visible" in content
    assert _delete_url(payment) in content
    assert Payment.objects.filter(pk=payment.pk).exists()
    assert not _delete_events().exists()


def test_admin_get_does_not_delete_even_with_evidence(
    client,
    admin_user,
    make_entry,
    media_root,
):
    payment = _create_payment_with_file(admin_user, make_entry)
    _login(client, admin_user)

    response = client.get(_delete_url(payment))

    assert response.status_code == 200
    assert Payment.objects.filter(pk=payment.pk).exists()
    assert payment.evidence_files.exists()
    assert not _delete_events().exists()


def test_admin_post_deletes_payment_and_redirects(client, admin_user, make_payment):
    payment = make_payment()
    payment_id = payment.pk
    _login(client, admin_user)

    response = client.post(_delete_url(payment), follow=True)

    assert response.status_code == 200
    assert response.redirect_chain[-1][0].endswith(reverse("payments:list"))
    assert "Pago eliminado correctamente." in response.content.decode()
    assert not Payment.objects.filter(pk=payment_id).exists()
    event = _delete_events().get()
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.actor == admin_user
    assert event.target_id == str(payment_id)


def test_admin_post_deletes_evidences_and_files(
    client,
    admin_user,
    make_entry,
    media_root,
    django_capture_on_commit_callbacks,
):
    payment = _create_payment_with_file(admin_user, make_entry)
    evidence = payment.evidence_files.get()
    evidence_path = Path(media_root / evidence.file.name)
    _login(client, admin_user)

    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(_delete_url(payment))

    assert response.status_code == 302
    assert response["Location"] == reverse("payments:list")
    assert not Payment.objects.filter(pk=payment.pk).exists()
    assert not evidence_path.exists()


@pytest.mark.django_db(transaction=True)
def test_file_deletion_failure_is_reported_as_warning(
    client,
    admin_user,
    make_entry,
    media_root,
    monkeypatch,
):
    payment = _create_payment_with_file(admin_user, make_entry)
    _login(client, admin_user)
    monkeypatch.setattr("apps.payments.services.delete_stored_files", lambda items: 1)

    response = client.post(_delete_url(payment), follow=True)

    content = response.content.decode()
    assert "Pago eliminado correctamente." in content
    assert "No se pudieron eliminar 1 archivo(s) de evidencia." in content
    assert not Payment.objects.filter(pk=payment.pk).exists()


def test_unknown_payment_returns_404_and_is_audited(client, admin_user):
    _login(client, admin_user)
    url = reverse("payments:delete", args=[999_999])

    response = client.get(url)

    assert response.status_code == 404
    event = _delete_events().get()
    assert event.result == AuditEvent.Result.FAILURE
    assert event.target_id == "999999"
    assert event.description == "Pago no encontrado"


def test_delete_view_only_accepts_get_and_post(client, admin_user, make_payment):
    payment = make_payment()
    _login(client, admin_user)

    response = client.put(_delete_url(payment))

    assert response.status_code == 405
    assert Payment.objects.filter(pk=payment.pk).exists()


def test_delete_actions_depend_on_admin_permission(
    client,
    admin_user,
    editor_user,
    make_payment,
):
    payment = make_payment()

    _login(client, admin_user)
    admin_detail = client.get(reverse("payments:detail", args=[payment.pk]))
    admin_list = client.get(reverse("payments:list"))
    assert _delete_url(payment) in admin_detail.content.decode()
    assert _delete_url(payment) in admin_list.content.decode()

    client.logout()
    _login(client, editor_user)
    editor_detail = client.get(reverse("payments:detail", args=[payment.pk]))
    editor_list = client.get(reverse("payments:list"))
    assert _delete_url(payment) not in editor_detail.content.decode()
    assert _delete_url(payment) not in editor_list.content.decode()
