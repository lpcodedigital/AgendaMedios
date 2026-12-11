"""Pruebas del modelo append-only de auditoría."""

import pytest
from django.contrib.auth.models import Permission
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from apps.audit.models import AuditEvent, AuditEventImmutableError


def create_event(**overrides):
    """Crea un evento válido con valores controlados por defecto."""
    data = {
        "action": AuditEvent.Action.LOGIN,
        "module": AuditEvent.Module.AUTHENTICATION,
        "result": AuditEvent.Result.SUCCESS,
    }
    data.update(overrides)
    return AuditEvent.objects.create(**data)


@pytest.mark.django_db
def test_event_stores_required_fields_and_timestamp(make_user):
    actor = make_user()

    event = create_event(
        actor=actor,
        target_type="user",
        target_id=str(actor.pk),
        description="Inicio de sesión exitoso",
    )
    event.refresh_from_db()

    assert event.actor == actor
    assert event.action == AuditEvent.Action.LOGIN
    assert event.module == AuditEvent.Module.AUTHENTICATION
    assert event.result == AuditEvent.Result.SUCCESS
    assert event.target_type == "user"
    assert event.target_id == str(actor.pk)
    assert event.description == "Inicio de sesión exitoso"
    assert event.occurred_at is not None
    assert timezone.is_aware(event.occurred_at)


@pytest.mark.django_db
def test_event_allows_null_actor_for_anonymous_failures():
    event = create_event(
        action=AuditEvent.Action.LOGIN,
        result=AuditEvent.Result.FAILURE,
        target_type="username",
        target_id="desconocido",
    )

    assert event.actor is None


@pytest.mark.django_db
def test_view_audit_permission_is_created():
    permission = Permission.objects.get(
        content_type__app_label="audit",
        codename="view_audit",
    )

    assert permission.name == "Puede consultar la auditoría"


def test_event_has_indexes_for_date_actor_action_and_module():
    indexed_fields = {tuple(index.fields) for index in AuditEvent._meta.indexes}

    assert ("-occurred_at",) in indexed_fields
    assert ("actor",) in indexed_fields
    assert ("action",) in indexed_fields
    assert ("module",) in indexed_fields


@pytest.mark.django_db
def test_events_are_ordered_by_most_recent_first():
    first = create_event()
    second = create_event(action=AuditEvent.Action.LOGOUT)

    assert list(AuditEvent.objects.all()) == [second, first]


@pytest.mark.django_db
def test_event_cannot_be_updated_through_instance():
    event = create_event()
    event.description = "Intento de cambio"

    with pytest.raises(AuditEventImmutableError):
        event.save()


@pytest.mark.django_db
def test_event_cannot_be_deleted_through_instance():
    event = create_event()

    with pytest.raises(AuditEventImmutableError):
        event.delete()


@pytest.mark.django_db
def test_event_queryset_rejects_mass_updates_and_deletes():
    event = create_event()

    with pytest.raises(AuditEventImmutableError):
        AuditEvent.objects.filter(pk=event.pk).update(description="cambio")
    with pytest.raises(AuditEventImmutableError):
        AuditEvent.objects.all().delete()


@pytest.mark.django_db
def test_event_actor_is_protected_from_deletion(make_user):
    actor = make_user()
    create_event(actor=actor)

    with pytest.raises(ProtectedError):
        actor.delete()


def test_event_has_no_updated_at_field():
    field_names = {field.name for field in AuditEvent._meta.fields}

    assert "updated_at" not in field_names


@pytest.mark.django_db
def test_event_string_representation():
    event = create_event()

    assert str(event) == "LOGIN AUTHENTICATION (SUCCESS)"


def test_payments_actions_and_module_are_registered():
    assert {
        "CREATE_PAYMENT",
        "UPDATE_PAYMENT",
        "DELETE_PAYMENT",
        "VIEW_PAYMENT",
        "DOWNLOAD_PAYMENT_EVIDENCE",
    } <= set(AuditEvent.Action.values)
    assert "PAYMENTS" in AuditEvent.Module.values
