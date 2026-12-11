"""Pruebas de auditoría de los servicios de Pagos."""

from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError

from apps.audit.models import AuditEvent
from apps.payments.services import (
    DuplicatePaymentWarning,
    create_payment,
    update_payment,
)

pytestmark = pytest.mark.django_db


def payment_data(entry, **overrides):
    data = {
        "directory_entry": entry,
        "amount": Decimal("1200.00"),
        "period_year": 2026,
        "period_month": 1,
        "deposit_date": "2026-01-15",
        "notes": "",
    }
    data.update(overrides)
    return data


def test_successful_creation_records_one_success_event(make_entry, admin_user):
    payment = create_payment(actor=admin_user, data=payment_data(make_entry()))

    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_PAYMENT)
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.module == AuditEvent.Module.PAYMENTS
    assert event.actor == admin_user
    assert event.target_type == "payment"
    assert event.target_id == str(payment.pk)
    assert AuditEvent.objects.filter(module=AuditEvent.Module.PAYMENTS).count() == 1


def test_successful_update_records_one_success_event(make_payment, admin_user):
    payment = make_payment()

    update_payment(
        actor=admin_user,
        payment=payment,
        data={"amount": Decimal("1800.00")},
    )

    event = AuditEvent.objects.get(action=AuditEvent.Action.UPDATE_PAYMENT)
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.module == AuditEvent.Module.PAYMENTS
    assert event.actor == admin_user
    assert event.target_type == "payment"
    assert event.target_id == str(payment.pk)
    assert AuditEvent.objects.filter(module=AuditEvent.Module.PAYMENTS).count() == 1


def test_validation_failure_records_one_failure_event(make_entry, admin_user):
    with pytest.raises(ValidationError):
        create_payment(actor=admin_user, data=payment_data(make_entry(), amount=Decimal("0")))

    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE
    assert event.module == AuditEvent.Module.PAYMENTS
    assert event.actor == admin_user
    assert not AuditEvent.objects.filter(
        action=AuditEvent.Action.CREATE_PAYMENT,
        result=AuditEvent.Result.SUCCESS,
    ).exists()
    assert AuditEvent.objects.filter(module=AuditEvent.Module.PAYMENTS).count() == 1


def test_permission_denial_records_a_failure_event(make_entry, visor_user):
    with pytest.raises(PermissionDenied):
        create_payment(actor=visor_user, data=payment_data(make_entry()))

    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE
    assert event.actor == visor_user
    assert AuditEvent.objects.filter(module=AuditEvent.Module.PAYMENTS).count() == 1


def test_duplicate_warning_records_a_failure_event(make_entry, make_payment, admin_user):
    entry = make_entry()
    existing = make_payment(
        directory_entry=entry,
        period_year=2026,
        period_month=1,
    )

    with pytest.raises(DuplicatePaymentWarning):
        create_payment(actor=admin_user, data=payment_data(entry))

    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_PAYMENT)
    assert event.result == AuditEvent.Result.FAILURE
    assert event.target_id == str(existing.pk)
    assert AuditEvent.objects.filter(module=AuditEvent.Module.PAYMENTS).count() == 1


def test_audit_does_not_store_payment_sensitive_data(make_entry, admin_user):
    entry = make_entry(
        name="Nombre que no debe auditarse",
        medium="Medio que no debe auditarse",
    )
    payment = create_payment(
        actor=admin_user,
        data=payment_data(entry, notes="Nota confidencial que no debe auditarse"),
    )

    event = AuditEvent.objects.get(action=AuditEvent.Action.CREATE_PAYMENT)
    texts = f"{event.target_type} {event.target_id} {event.description}"
    assert "Nombre que no debe auditarse" not in texts
    assert "Medio que no debe auditarse" not in texts
    assert "Nota confidencial" not in texts
    assert entry.folio not in texts
    assert event.target_id == str(payment.pk)


def test_update_failure_does_not_leave_a_success_event(make_payment, admin_user):
    payment = make_payment()

    with pytest.raises(ValidationError):
        update_payment(
            actor=admin_user,
            payment=payment,
            data={"amount": Decimal("-1.00")},
        )

    assert not AuditEvent.objects.filter(
        action=AuditEvent.Action.UPDATE_PAYMENT,
        result=AuditEvent.Result.SUCCESS,
    ).exists()
    assert (
        AuditEvent.objects.filter(
            action=AuditEvent.Action.UPDATE_PAYMENT,
            result=AuditEvent.Result.FAILURE,
        ).count()
        == 1
    )
