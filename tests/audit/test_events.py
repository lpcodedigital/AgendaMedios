"""Pruebas del servicio central de registro de auditoría."""

import pytest
from django.db import transaction

from apps.audit import services
from apps.audit.models import AuditEvent

pytestmark = pytest.mark.django_db


def test_record_event_persists_a_success(make_user):
    actor = make_user()

    event = services.record_event(
        action=AuditEvent.Action.CREATE_USER,
        module=AuditEvent.Module.ACCOUNTS,
        result=AuditEvent.Result.SUCCESS,
        actor=actor,
        target_type="user",
        target_id=str(actor.pk),
        description="Alta de usuario",
    )

    assert event.pk is not None
    assert AuditEvent.objects.get(pk=event.pk).actor == actor
    assert AuditEvent.objects.get(pk=event.pk).result == AuditEvent.Result.SUCCESS


def test_record_event_persists_a_failure_without_actor():
    event = services.record_event(
        action=AuditEvent.Action.LOGIN,
        module=AuditEvent.Module.AUTHENTICATION,
        result=AuditEvent.Result.FAILURE,
        target_type="username",
        target_id="desconocido",
        description="Intento de inicio de sesión fallido",
    )

    assert event.actor is None
    assert event.result == AuditEvent.Result.FAILURE


@pytest.mark.parametrize(
    "overrides",
    [
        {"action": "ACCION_INVENTADA"},
        {"module": "MODULO_INVENTADO"},
        {"result": "RESULTADO_INVENTADO"},
    ],
)
def test_record_event_rejects_unknown_controlled_values(overrides):
    data = {
        "action": AuditEvent.Action.LOGIN,
        "module": AuditEvent.Module.AUTHENTICATION,
        "result": AuditEvent.Result.SUCCESS,
    }
    data.update(overrides)

    with pytest.raises(ValueError):
        services.record_event(**data)


def test_record_event_requires_text_fields():
    with pytest.raises(TypeError):
        services.record_event(
            action=AuditEvent.Action.LOGIN,
            module=AuditEvent.Module.AUTHENTICATION,
            result=AuditEvent.Result.SUCCESS,
            description=None,
        )


def test_record_event_rejects_overlong_text():
    with pytest.raises(ValueError):
        services.record_event(
            action=AuditEvent.Action.LOGIN,
            module=AuditEvent.Module.AUTHENTICATION,
            result=AuditEvent.Result.SUCCESS,
            description="x" * 256,
        )


def test_record_event_rejects_unpersisted_actor():
    with pytest.raises(ValueError):
        services.record_event(
            action=AuditEvent.Action.LOGIN,
            module=AuditEvent.Module.AUTHENTICATION,
            result=AuditEvent.Result.SUCCESS,
            actor=object(),
        )


def test_record_event_does_not_accept_credentials():
    with pytest.raises(TypeError):
        services.record_event(
            action=AuditEvent.Action.LOGIN,
            module=AuditEvent.Module.AUTHENTICATION,
            result=AuditEvent.Result.SUCCESS,
            password="no-debe-registrarse",
        )


def test_recording_an_event_does_not_generate_another_event():
    services.record_success(
        action=AuditEvent.Action.VIEW_AUDIT,
        module=AuditEvent.Module.AUDIT,
        description="Consulta de auditoría",
    )

    assert AuditEvent.objects.count() == 1


def test_success_and_failure_helpers_set_the_result():
    success = services.record_success(
        action=AuditEvent.Action.VIEW_USERS,
        module=AuditEvent.Module.ACCOUNTS,
    )
    failure = services.record_failure(
        action=AuditEvent.Action.VIEW_USERS,
        module=AuditEvent.Module.ACCOUNTS,
    )

    assert success.result == AuditEvent.Result.SUCCESS
    assert failure.result == AuditEvent.Result.FAILURE


def test_failure_can_be_recorded_after_a_rolled_back_operation():
    with pytest.raises(RuntimeError):
        with transaction.atomic():
            raise RuntimeError("operación fallida")

    event = services.record_failure(
        action=AuditEvent.Action.UPDATE_USER,
        module=AuditEvent.Module.ACCOUNTS,
        description="Edición de usuario fallida",
    )

    assert AuditEvent.objects.filter(pk=event.pk).exists()
