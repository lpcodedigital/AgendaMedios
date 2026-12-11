"""Pruebas de los servicios transaccionales de Pagos."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.directory.models import DirectoryEntry
from apps.payments.models import Payment
from apps.payments.services import create_payment, update_payment

pytestmark = pytest.mark.django_db


def payment_data(entry, **overrides):
    today = timezone.localdate()
    data = {
        "directory_entry": entry,
        "amount": Decimal("1200.00"),
        "period_year": today.year,
        "period_month": today.month,
        "deposit_date": today,
        "notes": "Pago de prueba",
    }
    data.update(overrides)
    return data


def test_create_copies_snapshot_and_ignores_client_snapshot(make_entry, admin_user):
    entry = make_entry(name="Reportera Histórica", medium="Medio Histórico")
    data = payment_data(
        entry,
        recipient_folio="FALSO",
        recipient_name="Nombre falsificado",
        recipient_medium="Medio falsificado",
        recipient_kind=DirectoryEntry.Kind.MEDIO,
    )

    payment = create_payment(actor=admin_user, data=data)

    payment.refresh_from_db()
    assert payment.directory_entry == entry
    assert payment.recipient_folio == entry.folio
    assert payment.recipient_name == "Reportera Histórica"
    assert payment.recipient_medium == "Medio Histórico"
    assert payment.recipient_kind == entry.kind
    assert payment.created_by == admin_user
    assert payment.updated_by == admin_user


def test_create_defaults_notes_to_empty(make_entry, admin_user):
    data = payment_data(make_entry())
    data.pop("notes")

    payment = create_payment(actor=admin_user, data=data)

    assert payment.notes == ""


def test_editor_can_create_payment(make_entry, editor_user):
    payment = create_payment(actor=editor_user, data=payment_data(make_entry()))

    assert payment.pk is not None
    assert payment.created_by == editor_user


def test_visor_cannot_create_payment_and_is_audited(make_entry, visor_user):
    with pytest.raises(PermissionDenied):
        create_payment(actor=visor_user, data=payment_data(make_entry()))

    assert Payment.objects.count() == 0
    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor == visor_user
    assert event.module == AuditEvent.Module.PAYMENTS
    assert event.target_type == "payment"


def test_create_without_actor_is_denied_and_audited(make_entry):
    with pytest.raises(PermissionDenied):
        create_payment(actor=None, data=payment_data(make_entry()))

    assert Payment.objects.count() == 0
    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor is None


def test_create_requires_a_persisted_directory_entry(admin_user):
    with pytest.raises(ValidationError):
        create_payment(actor=admin_user, data=payment_data(DirectoryEntry()))

    assert Payment.objects.count() == 0
    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE


@pytest.mark.parametrize(
    "amount",
    [Decimal("0.00"), Decimal("-0.01"), Decimal("100.123"), None],
)
def test_create_rejects_invalid_amounts_without_partial_persistence(
    make_entry,
    admin_user,
    amount,
):
    with pytest.raises(ValidationError):
        create_payment(actor=admin_user, data=payment_data(make_entry(), amount=amount))

    assert Payment.objects.count() == 0
    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE


@pytest.mark.parametrize("month", [0, 13])
def test_create_rejects_invalid_period_months(make_entry, admin_user, month):
    with pytest.raises(ValidationError):
        create_payment(actor=admin_user, data=payment_data(make_entry(), period_month=month))

    assert Payment.objects.count() == 0


def test_create_rejects_a_future_period(make_entry, admin_user):
    today = timezone.localdate()
    with pytest.raises(ValidationError) as excinfo:
        create_payment(
            actor=admin_user,
            data=payment_data(make_entry(), period_year=today.year + 1, period_month=1),
        )

    assert "period_month" in excinfo.value.message_dict
    assert Payment.objects.count() == 0


def test_create_rejects_a_future_deposit_date(make_entry, admin_user):
    tomorrow = timezone.localdate() + timedelta(days=1)
    with pytest.raises(ValidationError) as excinfo:
        create_payment(
            actor=admin_user,
            data=payment_data(make_entry(), deposit_date=tomorrow),
        )

    assert "deposit_date" in excinfo.value.message_dict
    assert Payment.objects.count() == 0


def test_update_changes_editable_fields_and_preserves_creation_data(
    make_payment,
    editor_user,
):
    payment = make_payment()
    original_snapshot = (
        payment.directory_entry_id,
        payment.recipient_folio,
        payment.recipient_name,
        payment.recipient_medium,
        payment.recipient_kind,
    )
    creator = payment.created_by
    editor = editor_user
    yesterday = timezone.localdate() - timedelta(days=1)

    updated = update_payment(
        actor=editor,
        payment=payment,
        data={
            "amount": Decimal("2200.50"),
            "period_year": yesterday.year,
            "period_month": yesterday.month,
            "deposit_date": yesterday,
            "notes": "Nota actualizada",
        },
    )

    assert updated.amount == Decimal("2200.50")
    assert (updated.period_year, updated.period_month) == (yesterday.year, yesterday.month)
    assert updated.deposit_date == yesterday
    assert updated.notes == "Nota actualizada"
    assert updated.updated_by == editor
    assert (
        updated.directory_entry_id,
        updated.recipient_folio,
        updated.recipient_name,
        updated.recipient_medium,
        updated.recipient_kind,
    ) == original_snapshot
    assert updated.created_by == creator


def test_update_rejects_a_different_directory_entry(make_entry, make_payment, admin_user):
    payment = make_payment()
    original_entry = payment.directory_entry
    other_entry = make_entry(name="Otro destinatario")

    with pytest.raises(ValidationError) as excinfo:
        update_payment(
            actor=admin_user,
            payment=payment,
            data={"directory_entry": other_entry},
        )

    assert "directory_entry" in excinfo.value.message_dict
    payment.refresh_from_db()
    assert payment.directory_entry == original_entry
    event = AuditEvent.objects.get(action=AuditEvent.Action.UPDATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE


def test_update_accepts_the_same_directory_entry(make_payment, admin_user):
    payment = make_payment()

    updated = update_payment(
        actor=admin_user,
        payment=payment,
        data={"directory_entry": payment.directory_entry, "amount": Decimal("99.00")},
    )

    assert updated.amount == Decimal("99.00")


def test_update_without_actor_is_denied_and_audited(make_payment):
    payment = make_payment()

    with pytest.raises(PermissionDenied):
        update_payment(
            actor=None,
            payment=payment,
            data={"amount": Decimal("99.00")},
        )

    payment.refresh_from_db()
    assert payment.amount == Decimal("1500.00")
    event = AuditEvent.objects.get(action=AuditEvent.Action.UPDATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor is None


def test_visor_cannot_update_and_is_audited(make_payment, visor_user):
    payment = make_payment()

    with pytest.raises(PermissionDenied):
        update_payment(
            actor=visor_user,
            payment=payment,
            data={"amount": Decimal("99.00")},
        )

    payment.refresh_from_db()
    assert payment.amount == Decimal("1500.00")
    event = AuditEvent.objects.get(action=AuditEvent.Action.UPDATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor == visor_user


def test_update_requires_a_persisted_payment(admin_user):
    with pytest.raises(ValueError):
        update_payment(actor=admin_user, payment=Payment(), data={})

    event = AuditEvent.objects.get(action=AuditEvent.Action.UPDATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE


def test_update_rolls_back_invalid_values_and_keeps_previous_state(make_payment, admin_user):
    payment = make_payment(amount=Decimal("1500.00"))

    with pytest.raises(ValidationError):
        update_payment(
            actor=admin_user,
            payment=payment,
            data={"amount": Decimal("0.00"), "notes": "No debe persistir"},
        )

    payment.refresh_from_db()
    assert payment.amount == Decimal("1500.00")
    assert payment.notes == ""
    failure = AuditEvent.objects.get(
        action=AuditEvent.Action.UPDATE_PAYMENT,
        result=AuditEvent.Result.FAILURE,
    )
    assert failure.result == AuditEvent.Result.FAILURE
    assert not AuditEvent.objects.filter(
        action=AuditEvent.Action.UPDATE_PAYMENT,
        result=AuditEvent.Result.SUCCESS,
    ).exists()
