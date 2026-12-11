"""Pruebas de esquema, snapshot e inmutabilidad de los modelos de Pagos."""

import re
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from apps.directory.models import DirectoryEntry
from apps.payments.models import Payment, PaymentEvidence, payment_evidence_path

pytestmark = pytest.mark.django_db


def test_payment_copies_snapshot_from_directory(make_entry, make_payment):
    entry = make_entry(
        name="Reportera Histórica",
        medium="Medio Histórico",
        kind=DirectoryEntry.Kind.MEDIO,
    )
    payment = make_payment(directory_entry=entry)

    payment.refresh_from_db()

    assert payment.directory_entry == entry
    assert payment.recipient_folio == entry.folio
    assert payment.recipient_name == "Reportera Histórica"
    assert payment.recipient_medium == "Medio Histórico"
    assert payment.recipient_kind == DirectoryEntry.Kind.MEDIO
    assert payment.amount == Decimal("1500.00")
    assert payment.created_at is not None
    assert timezone.is_aware(payment.created_at)
    assert payment.updated_at is not None
    assert payment.created_by_id is not None
    assert payment.updated_by_id is not None


def test_snapshot_survives_directory_changes(make_entry, make_payment):
    entry = make_entry(name="Nombre original", medium="Medio original")
    payment = make_payment(directory_entry=entry)
    original_snapshot = (
        payment.recipient_folio,
        payment.recipient_name,
        payment.recipient_medium,
        payment.recipient_kind,
    )

    entry.name = "Nombre editado"
    entry.medium = "Medio editado"
    entry.save()

    payment.refresh_from_db()

    assert (
        payment.recipient_folio,
        payment.recipient_name,
        payment.recipient_medium,
        payment.recipient_kind,
    ) == original_snapshot


def test_payment_fields_have_expected_editability(make_entry, make_payment):
    make_payment(directory_entry=make_entry())
    locked = (
        "created_at",
        "created_by",
        "updated_by",
    )

    assert Payment._meta.get_field("directory_entry").editable is True
    for field_name in locked:
        assert Payment._meta.get_field(field_name).editable is False


def test_snapshot_directory_and_creator_are_immutable(make_entry, make_payment, make_user):
    creator = make_entry().created_by
    other_user = make_user()
    other_entry = make_entry(name="Otro", created_by=other_user, updated_by=other_user)
    payment = make_payment(directory_entry=make_entry(created_by=creator, updated_by=creator))

    payment.recipient_name = "Cambio no permitido"
    with pytest.raises(ValidationError):
        payment.save()
    payment.refresh_from_db()
    assert payment.recipient_name != "Cambio no permitido"

    payment.directory_entry = other_entry
    with pytest.raises(ValidationError):
        payment.save()
    payment.refresh_from_db()
    assert payment.directory_entry != other_entry

    payment.created_by = other_entry.created_by
    with pytest.raises(ValidationError):
        payment.save()


def test_editable_fields_can_be_updated(make_payment, make_user):
    payment = make_payment()
    editor = make_user()
    yesterday = timezone.localdate() - timedelta(days=1)

    payment.amount = Decimal("2200.50")
    payment.period_year = yesterday.year
    payment.period_month = yesterday.month
    payment.deposit_date = yesterday
    payment.notes = "Nota editada"
    payment.updated_by = editor
    payment.save()

    payment.refresh_from_db()

    assert payment.amount == Decimal("2200.50")
    assert (payment.period_year, payment.period_month) == (yesterday.year, yesterday.month)
    assert payment.deposit_date == yesterday
    assert payment.notes == "Nota editada"
    assert payment.updated_by == editor


@pytest.mark.parametrize("amount", [Decimal("0.00"), Decimal("-1.00")])
def test_amount_must_be_positive(make_payment, amount):
    payment = make_payment()
    payment.amount = amount

    with pytest.raises(ValidationError):
        payment.full_clean()


def test_database_rejects_non_positive_amounts(make_payment):
    payment = make_payment()

    with transaction.atomic(), pytest.raises(IntegrityError):
        Payment.objects.filter(pk=payment.pk).update(amount=Decimal("0.00"))


@pytest.mark.parametrize("month", [0, 13])
def test_period_month_must_be_between_one_and_twelve(make_payment, month):
    payment = make_payment()
    payment.period_month = month

    with pytest.raises(ValidationError):
        payment.full_clean()


def test_database_rejects_invalid_month(make_payment):
    payment = make_payment()

    with transaction.atomic(), pytest.raises(IntegrityError):
        Payment.objects.filter(pk=payment.pk).update(period_month=13)


def test_future_period_is_rejected(make_payment):
    payment = make_payment()
    today = timezone.localdate()
    payment.period_year = today.year + 1
    payment.period_month = 1

    with pytest.raises(ValidationError) as excinfo:
        payment.full_clean()

    assert "period_month" in excinfo.value.message_dict


def test_past_period_is_allowed(make_payment):
    payment = make_payment()
    today = timezone.localdate()
    payment.period_year = today.year - 1
    payment.period_month = 12

    payment.full_clean()


def test_future_deposit_date_is_rejected(make_payment):
    payment = make_payment()
    payment.deposit_date = timezone.localdate() + timedelta(days=1)

    with pytest.raises(ValidationError) as excinfo:
        payment.full_clean()

    assert "deposit_date" in excinfo.value.message_dict


def test_payment_is_ordered_by_deposit_date_and_id(make_payment):
    today = timezone.localdate()
    older = make_payment(deposit_date=today - timedelta(days=5))
    newer = make_payment(deposit_date=today)
    same_day = make_payment(deposit_date=today)

    assert list(Payment.objects.all()) == [same_day, newer, older]


def test_payment_indexes_are_declared():
    index_names = {index.name for index in Payment._meta.indexes}

    assert {
        "payment_entry_period_idx",
        "payment_period_idx",
        "payment_deposit_date_idx",
        "payment_recipient_name_idx",
        "payment_recipient_medium_idx",
    } <= index_names
    assert Payment._meta.get_field("directory_entry").db_index is True


def test_constraints_are_declared():
    constraint_names = {constraint.name for constraint in Payment._meta.constraints}

    assert {"payment_amount_positive", "payment_period_month_range"} <= constraint_names


def test_directory_is_protected_while_a_payment_exists(make_entry, make_payment):
    entry = make_entry()
    make_payment(directory_entry=entry)

    with pytest.raises(ProtectedError):
        entry.delete()

    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()


def test_evidence_cascades_with_its_payment(make_payment):
    payment = make_payment()
    evidence = PaymentEvidence.objects.create(
        payment=payment,
        file="payments/2026/12/evidencia.pdf",
        original_name="comprobante.pdf",
        content_type=PaymentEvidence.ContentType.PDF,
        size=1024,
    )

    payment.delete()

    assert not PaymentEvidence.objects.filter(pk=evidence.pk).exists()


def test_evidence_size_must_be_positive(make_payment):
    payment = make_payment()
    evidence = PaymentEvidence(
        payment=payment,
        file="payments/2026/12/evidencia.pdf",
        original_name="comprobante.pdf",
        content_type=PaymentEvidence.ContentType.PDF,
        size=0,
    )

    with pytest.raises(ValidationError):
        evidence.full_clean()


def test_evidence_path_uses_year_month_and_uuid():
    path = payment_evidence_path(PaymentEvidence(), "Comprobante.JPG")

    assert re.fullmatch(r"payments/\d{4}/\d{2}/[0-9a-f]{32}\.jpg", path)


def test_evidence_path_never_uses_the_original_name():
    path = payment_evidence_path(PaymentEvidence(), "../../secreto.exe")

    assert "secreto" not in path
    assert ".." not in path
    assert path.endswith(".bin")


def test_string_representations(make_entry, make_payment):
    entry = make_entry(folio="DIR-000123", name="Destino")
    payment = make_payment(directory_entry=entry, period_year=2025, period_month=7)
    evidence = PaymentEvidence.objects.create(
        payment=payment,
        file="payments/2026/12/evidencia.pdf",
        original_name="comprobante.pdf",
        content_type=PaymentEvidence.ContentType.PDF,
        size=1024,
    )

    assert str(payment) == "DIR-000123 — Destino (07/2025)"
    assert str(evidence) == f"Evidencia de pago {payment.pk}: comprobante.pdf"
