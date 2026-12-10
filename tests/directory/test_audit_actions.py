"""Pruebas de las acciones y el módulo de auditoría del Directorio."""

import pytest

from apps.audit import services
from apps.audit.models import AuditEvent

pytestmark = pytest.mark.django_db

DIRECTORY_ACTIONS = {
    "CREATE_DIRECTORY",
    "UPDATE_DIRECTORY",
    "DELETE_DIRECTORY",
    "VIEW_DIRECTORY",
}


def test_directory_actions_are_registered():
    assert DIRECTORY_ACTIONS <= set(AuditEvent.Action.values)


def test_directory_module_is_registered():
    assert "DIRECTORY" in AuditEvent.Module.values


def test_record_event_accepts_every_directory_action(make_user):
    actor = make_user()

    for action in DIRECTORY_ACTIONS:
        event = services.record_success(
            action=action,
            module=AuditEvent.Module.DIRECTORY,
            actor=actor,
            target_type="directory_entry",
            target_id="DIR-000001",
            description="Operación de Directorio",
        )
        assert event.pk is not None

    assert AuditEvent.objects.filter(module=AuditEvent.Module.DIRECTORY).count() == 4


def test_directory_events_do_not_require_sensitive_payloads():
    event = services.record_failure(
        action=AuditEvent.Action.VIEW_DIRECTORY,
        module=AuditEvent.Module.DIRECTORY,
        description="Acceso denegado a Directorio",
    )

    assert event.actor is None
    assert event.result == AuditEvent.Result.FAILURE
    assert event.target_id == ""
