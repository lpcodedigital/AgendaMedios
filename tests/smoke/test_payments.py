"""Humo de integración de Pagos en el entorno testing aislado.

Cubre el snapshot inmutable del destinatario, la advertencia de duplicidad con
confirmación explícita, la matriz de permisos, la validación temporal, las
evidencias privadas con descarga autenticada, la eliminación física exclusiva de
Administrador y la protección del Directorio cuando existen pagos. Las
credenciales y los archivos se generan en tiempo de ejecución; no se leen
`.env` ni secretos reales y los archivos viven en un directorio temporal.
"""

import re
import secrets
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import empty
from PIL import Image

from apps.accounts import roles
from apps.audit.models import AuditEvent
from apps.directory.models import DirectoryEntry
from apps.payments.models import Payment, PaymentEvidence

pytestmark = pytest.mark.django_db

USER_MODEL = get_user_model()

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF\n"
NOTES = "Nota interna de humo de pagos"
DUPLICATE_FRAGMENT = "ya tiene un pago registrado en este periodo"

LOGIN_URL = reverse("accounts:login")
LIST_URL = reverse("payments:list")
CREATE_URL = reverse("payments:create")
DIRECTORY_DELETE_URL = "directory:delete"

CREATE = AuditEvent.Action.CREATE_PAYMENT
UPDATE = AuditEvent.Action.UPDATE_PAYMENT
DELETE = AuditEvent.Action.DELETE_PAYMENT
VIEW = AuditEvent.Action.VIEW_PAYMENT
DOWNLOAD = AuditEvent.Action.DOWNLOAD_PAYMENT_EVIDENCE
SUCCESS = AuditEvent.Result.SUCCESS
FAILURE = AuditEvent.Result.FAILURE
PAYMENTS = AuditEvent.Module.PAYMENTS


def _password():
    """Genera una contraseña desechable que cumple los validadores activos."""
    return f"Clave-{secrets.token_urlsafe(18)}-2026"


def _token():
    return secrets.token_hex(4)


@pytest.fixture
def media_root(settings, tmp_path):
    """Aísla las evidencias en un directorio temporal por prueba."""
    root = tmp_path / "media"
    root.mkdir()
    settings.MEDIA_ROOT = str(root)
    # La instancia perezosa pudo haberse inicializado antes con otro MEDIA_ROOT.
    default_storage._wrapped = empty
    return root


@pytest.fixture
def make_user():
    """Crea usuarios con rol y contraseña desechable conocida."""

    def _make_user(role):
        password = _password()
        user = USER_MODEL.objects.create_user(
            username=f"smoke-pagos-{_token()}",
            password=password,
        )
        roles.set_user_role(user, role)
        user.smoke_password = password
        return user

    return _make_user


@pytest.fixture
def admin_user(make_user):
    return make_user(roles.ADMINISTRADOR)


@pytest.fixture
def editor_user(make_user):
    return make_user(roles.EDITOR)


@pytest.fixture
def visor_user(make_user):
    return make_user(roles.VISOR)


def _login(client, user):
    assert client.login(username=user.username, password=user.smoke_password)


def _make_entry(actor, *, name=None, medium="", **overrides):
    suffix = _token()
    data = {
        "kind": DirectoryEntry.Kind.REPORTERO,
        "name": name or f"Destinatario de humo {suffix}",
        "medium": medium,
        "created_by": actor,
        "updated_by": actor,
    }
    data.update(overrides)
    return DirectoryEntry.objects.create(folio=f"DIR-9{suffix[:5].upper()}", **data)


def _make_payment(actor, entry, **overrides):
    today = timezone.localdate()
    data = {
        "directory_entry": entry,
        "recipient_folio": entry.folio,
        "recipient_name": entry.name,
        "recipient_medium": entry.medium,
        "recipient_kind": entry.kind,
        "amount": Decimal("1200.00"),
        "period_year": today.year,
        "period_month": today.month,
        "deposit_date": today,
        "notes": NOTES,
        "created_by": actor,
        "updated_by": actor,
    }
    data.update(overrides)
    return Payment.objects.create(**data)


def _make_evidence(payment, *, name="comprobante.pdf"):
    upload = SimpleUploadedFile(name, PDF_BYTES, content_type="application/pdf")
    return PaymentEvidence.objects.create(
        payment=payment,
        file=upload,
        original_name=name,
        content_type=PaymentEvidence.ContentType.PDF,
        size=len(PDF_BYTES),
    )


def _image_upload(name="evidencia.jpg"):
    buffer = BytesIO()
    Image.new("RGB", (8, 8), "blue").save(buffer, format="JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def _pdf_upload(name="comprobante.pdf"):
    return SimpleUploadedFile(name, PDF_BYTES, content_type="application/pdf")


def _payload(entry, **overrides):
    today = timezone.localdate()
    data = {
        "directory_entry": str(entry.pk),
        "amount": "1500.00",
        "period_year": str(today.year),
        "period_month": str(today.month),
        "deposit_date": today.isoformat(),
        "notes": NOTES,
    }
    data.update(overrides)
    return data


def _events(action, result=None):
    events = AuditEvent.objects.filter(action=action, module=PAYMENTS)
    if result is not None:
        events = events.filter(result=result)
    return events


def _audit_text():
    fields = (
        "actor_id",
        "action",
        "module",
        "result",
        "target_type",
        "target_id",
        "description",
    )
    return [
        " ".join("" if value is None else str(value) for value in row)
        for row in AuditEvent.objects.values_list(*fields)
    ]


def _assert_not_recorded(*values):
    texts = _audit_text()
    for value in values:
        assert all(str(value) not in text for text in texts), f"Dato sensible en auditoría: {value}"


def _assert_private_path(media_root, evidence):
    today = timezone.localdate()
    name = Path(evidence.file.name)
    assert name.parent.as_posix() == f"payments/{today.year:04d}/{today.month:02d}"
    assert re.fullmatch(r"[0-9a-f]{32}\.[a-z0-9]+", name.name)
    assert (media_root / evidence.file.name).exists()


def test_snapshot_is_immutable_and_edit_cannot_change_recipient(
    client,
    admin_user,
    media_root,
):
    entry = _make_entry(
        admin_user,
        name="Destinatario histórico",
        medium="Medio histórico",
    )
    other = _make_entry(admin_user, name="Destinatario alterno")
    _login(client, admin_user)

    response = client.post(CREATE_URL, _payload(entry))

    payment = Payment.objects.get()
    assert response.status_code == 302
    assert response["Location"] == reverse("payments:detail", args=[payment.pk])
    assert payment.directory_entry == entry
    assert payment.recipient_folio == entry.folio
    assert payment.recipient_name == "Destinatario histórico"
    assert payment.recipient_medium == "Medio histórico"
    assert payment.recipient_kind == entry.kind
    assert _events(CREATE, SUCCESS).count() == 1

    entry.name = "Destinatario actualizado"
    entry.medium = "Medio actualizado"
    entry.save()
    payment.refresh_from_db()
    assert payment.recipient_name == "Destinatario histórico"
    assert payment.recipient_medium == "Medio histórico"

    detail = client.get(reverse("payments:detail", args=[payment.pk]))
    content = detail.content.decode()
    assert detail.status_code == 200
    assert "Destinatario histórico" in content
    assert "Destinatario actualizado" not in content

    edit = client.post(
        reverse("payments:edit", args=[payment.pk]),
        {
            **_payload(entry),
            "directory_entry": str(other.pk),
            "amount": "2000.00",
        },
    )

    payment.refresh_from_db()
    assert edit.status_code == 302
    assert payment.directory_entry == entry
    assert payment.recipient_name == "Destinatario histórico"
    assert payment.recipient_medium == "Medio histórico"
    assert payment.amount == Decimal("2000.00")
    assert payment.updated_by == admin_user
    assert _events(UPDATE, SUCCESS).count() == 1
    _assert_not_recorded(admin_user.smoke_password, NOTES)


def test_duplicate_warning_requires_explicit_confirmation(
    client,
    editor_user,
    media_root,
):
    entry = _make_entry(editor_user)
    _login(client, editor_user)

    first = client.post(CREATE_URL, _payload(entry, amount="100.00"))
    assert first.status_code == 302
    assert Payment.objects.count() == 1

    duplicate = client.post(CREATE_URL, _payload(entry, amount="200.00", notes="Duplicado"))
    assert duplicate.status_code == 200
    assert DUPLICATE_FRAGMENT in duplicate.content.decode()
    assert Payment.objects.count() == 1
    failure = _events(CREATE, FAILURE).get()
    assert "duplicidad" in failure.description
    assert failure.result == FAILURE

    confirmed = client.post(
        CREATE_URL,
        _payload(
            entry,
            amount="200.00",
            notes="Duplicado",
            confirm_duplicate="on",
        ),
    )
    assert confirmed.status_code == 302
    assert Payment.objects.count() == 2
    assert _events(CREATE, SUCCESS).count() == 2

    own_entry = _make_entry(editor_user, name="Edición sin duplicado")
    own_created = client.post(CREATE_URL, _payload(own_entry, amount="300.00"))
    assert own_created.status_code == 302
    own = Payment.objects.get(directory_entry=own_entry)
    edit = client.post(
        reverse("payments:edit", args=[own.pk]),
        _payload(own_entry, amount="150.00"),
    )
    assert edit.status_code == 302
    assert _events(CREATE, FAILURE).count() == 1
    assert _events(UPDATE, SUCCESS).count() == 1
    _assert_not_recorded(editor_user.smoke_password)


def test_invalid_amount_and_future_dates_are_rejected_without_partial_writes(
    client,
    editor_user,
    media_root,
):
    entry = _make_entry(editor_user)
    _login(client, editor_user)
    today = timezone.localdate()
    future = today + timedelta(days=1)

    zero = client.post(CREATE_URL, _payload(entry, amount="0"))
    future_deposit = client.post(
        CREATE_URL,
        _payload(entry, deposit_date=future.isoformat()),
    )
    future_period = client.post(
        CREATE_URL,
        _payload(
            entry,
            period_year=str(today.year + 1),
            period_month=str(today.month),
        ),
    )

    assert zero.status_code == 200
    assert future_deposit.status_code == 200
    assert future_period.status_code == 200
    assert Payment.objects.count() == 0
    assert _events(CREATE, FAILURE).count() == 3
    assert not _events(CREATE, SUCCESS).exists()


def test_permissions_matrix_is_enforced_on_the_server_and_audited(
    client,
    admin_user,
    editor_user,
    visor_user,
    media_root,
):
    entry = _make_entry(admin_user)
    payment = _make_payment(admin_user, entry)
    evidence = _make_evidence(payment)
    routes = {
        "list": LIST_URL,
        "detail": reverse("payments:detail", args=[payment.pk]),
        "create": CREATE_URL,
        "edit": reverse("payments:edit", args=[payment.pk]),
        "delete": reverse("payments:delete", args=[payment.pk]),
        "evidence": reverse("payments:evidence", args=[evidence.pk]),
    }

    anonymous = Client()
    for url in routes.values():
        response = anonymous.get(url)
        assert response.status_code == 302
        assert response["Location"].startswith(LOGIN_URL)

    admin_client = Client()
    _login(admin_client, admin_user)
    for name, url in routes.items():
        response = admin_client.get(url)
        assert response.status_code == 200, name

    editor_client = Client()
    _login(editor_client, editor_user)
    for name in ("list", "detail", "create", "edit", "evidence"):
        assert editor_client.get(routes[name]).status_code == 200, name
    assert editor_client.get(routes["delete"]).status_code == 403
    assert editor_client.post(routes["delete"]).status_code == 403

    visor_client = Client()
    _login(visor_client, visor_user)
    for name in ("list", "detail", "evidence"):
        assert visor_client.get(routes[name]).status_code == 200, name
    for name in ("create", "edit", "delete"):
        assert visor_client.get(routes[name]).status_code == 403
        assert visor_client.post(routes[name]).status_code == 403

    editor_delete_failures = _events(DELETE, FAILURE).filter(actor=editor_user)
    assert editor_delete_failures.count() == 2
    assert _events(CREATE, FAILURE).filter(actor=visor_user).count() == 2
    assert _events(UPDATE, FAILURE).filter(actor=visor_user).count() == 2
    assert _events(DELETE, FAILURE).filter(actor=visor_user).count() == 2
    _assert_not_recorded(
        admin_user.smoke_password,
        editor_user.smoke_password,
        visor_user.smoke_password,
    )


def test_evidence_upload_and_private_download_are_audited(
    client,
    admin_user,
    media_root,
):
    entry = _make_entry(admin_user)
    _login(client, admin_user)

    response = client.post(
        CREATE_URL,
        {
            **_payload(entry),
            "evidence_files": [_image_upload(), _pdf_upload()],
        },
    )

    payment = Payment.objects.get()
    assert response.status_code == 302
    evidences = list(payment.evidence_files.order_by("id"))
    assert len(evidences) == 2
    for evidence in evidences:
        _assert_private_path(media_root, evidence)

    image, pdf = evidences
    image_response = client.get(reverse("payments:evidence", args=[image.pk]))
    pdf_response = client.get(reverse("payments:evidence", args=[pdf.pk]))

    assert image_response.status_code == 200
    assert image_response["Content-Type"] == "image/jpeg"
    assert image_response["X-Content-Type-Options"] == "nosniff"
    assert image_response["Cache-Control"] == "private, no-store"
    assert "inline" in image_response["Content-Disposition"]
    assert pdf_response.status_code == 200
    assert pdf_response["Content-Type"] == "application/pdf"
    assert pdf_response["X-Content-Type-Options"] == "nosniff"
    assert "attachment" in pdf_response["Content-Disposition"]
    assert _events(DOWNLOAD, SUCCESS).count() == 2

    image_path = media_root / image.file.name
    image_path.unlink()
    missing_file = client.get(reverse("payments:evidence", args=[image.pk]))
    missing_id = client.get(reverse("payments:evidence", args=[pdf.pk + 999999]))

    assert missing_file.status_code == 404
    assert missing_id.status_code == 404
    failures = _events(DOWNLOAD, FAILURE)
    assert failures.count() == 2
    assert all("no encontrad" in event.description for event in failures)
    _assert_not_recorded(
        admin_user.smoke_password,
        NOTES,
        str(media_root),
        image.file.name,
        pdf.file.name,
        PDF_BYTES.decode(),
    )


def test_admin_delete_removes_payment_evidence_and_files(
    client,
    admin_user,
    media_root,
    django_capture_on_commit_callbacks,
):
    entry = _make_entry(admin_user, name="Pago por eliminar")
    _login(client, admin_user)

    created = client.post(
        CREATE_URL,
        {**_payload(entry), "evidence_files": [_pdf_upload()]},
    )
    assert created.status_code == 302
    payment = Payment.objects.get()
    evidence = payment.evidence_files.get()
    payment_pk = payment.pk
    evidence_path = media_root / evidence.file.name
    assert evidence_path.exists()

    delete_url = reverse("payments:delete", args=[payment_pk])
    confirmation = client.get(delete_url)
    assert confirmation.status_code == 200
    assert "Eliminar definitivamente" in confirmation.content.decode()
    assert Payment.objects.filter(pk=payment_pk).exists()

    with django_capture_on_commit_callbacks(execute=True):
        deleted = client.post(delete_url)

    assert deleted.status_code == 302
    assert deleted["Location"] == LIST_URL
    assert not Payment.objects.filter(pk=payment_pk).exists()
    assert not PaymentEvidence.objects.filter(pk=evidence.pk).exists()
    assert not evidence_path.exists()
    assert [path for path in (media_root / "payments").rglob("*") if path.is_file()] == []
    event = _events(DELETE, SUCCESS).get()
    assert event.target_id == str(payment_pk)
    assert entry.folio in event.description
    assert "Pago por eliminar" in event.description
    assert "1500.00" in event.description
    _assert_not_recorded(admin_user.smoke_password, str(media_root), evidence.file.name)


def test_directory_entry_with_payment_cannot_be_deleted(
    client,
    admin_user,
    media_root,
):
    entry = _make_entry(admin_user, name="Registro protegido de humo")
    payment = _make_payment(admin_user, entry)
    _login(client, admin_user)

    response = client.post(
        reverse(DIRECTORY_DELETE_URL, args=[entry.pk]),
        follow=True,
    )

    content = response.content.decode()
    assert response.status_code == 200
    assert "no puede eliminarse" in content
    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()
    assert Payment.objects.filter(pk=payment.pk).exists()
    event = AuditEvent.objects.filter(
        action=AuditEvent.Action.DELETE_DIRECTORY,
        module=AuditEvent.Module.DIRECTORY,
        result=FAILURE,
    ).get()
    assert event.actor == admin_user
    assert event.target_id == entry.folio
    _assert_not_recorded(admin_user.smoke_password)
