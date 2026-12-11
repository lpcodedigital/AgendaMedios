"""Pruebas de las acciones y el módulo de auditoría de Pagos."""

import pytest

from apps.audit import services
from apps.audit.models import AuditEvent

pytestmark = pytest.mark.django_db

PAYMENT_ACTIONS = {
    "CREATE_PAYMENT",
    "UPDATE_PAYMENT",
    "DELETE_PAYMENT",
    "VIEW_PAYMENT",
    "DOWNLOAD_PAYMENT_EVIDENCE",
}


def test_payment_actions_are_registered():
    assert PAYMENT_ACTIONS <= set(AuditEvent.Action.values)


def test_payments_module_is_registered():
    assert "PAYMENTS" in AuditEvent.Module.values


def test_record_event_accepts_every_payment_action(make_user):
    actor = make_user()

    for action in PAYMENT_ACTIONS:
        event = services.record_success(
            action=action,
            module=AuditEvent.Module.PAYMENTS,
            actor=actor,
            target_type="payment",
            target_id="42",
            description="Operación de Pagos",
        )
        assert event.pk is not None

    assert AuditEvent.objects.filter(module=AuditEvent.Module.PAYMENTS).count() == 5


def test_payment_events_do_not_require_sensitive_payloads():
    event = services.record_failure(
        action=AuditEvent.Action.DOWNLOAD_PAYMENT_EVIDENCE,
        module=AuditEvent.Module.PAYMENTS,
        description="Descarga de evidencia denegada",
    )

    assert event.actor is None
    assert event.result == AuditEvent.Result.FAILURE
    assert event.target_id == ""
