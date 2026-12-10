"""Servicio central para registrar eventos de auditoría sin secretos."""

from .models import AuditEvent

_TEXT_LIMITS = {
    "target_type": 64,
    "target_id": 64,
    "description": 255,
}


def _validate_choice(field_name, value, choices):
    if not isinstance(value, str) or value not in choices.values:
        raise ValueError(f"{field_name} no es un valor controlado válido: {value!r}")


def _validate_text(field_name, value):
    if not isinstance(value, str):
        raise TypeError(f"{field_name} debe ser texto.")
    limit = _TEXT_LIMITS[field_name]
    if len(value) > limit:
        raise ValueError(f"{field_name} supera el máximo de {limit} caracteres.")


def record_event(
    *,
    action,
    module,
    result,
    actor=None,
    target_type="",
    target_id="",
    description="",
    using="default",
):
    """Registra un evento con solo los campos controlados de auditoría.

    La firma no admite credenciales, contraseñas, tokens ni cuerpos de
    petición, por lo que esos datos no pueden persistirse por accidente.
    Para registrar un fallo de una operación atómica, invocar este servicio
    después de salir del bloque que se revierte.
    """
    _validate_choice("action", action, AuditEvent.Action)
    _validate_choice("module", module, AuditEvent.Module)
    _validate_choice("result", result, AuditEvent.Result)

    if actor is not None and getattr(actor, "pk", None) is None:
        raise ValueError("actor debe ser un usuario persistido o None.")

    _validate_text("target_type", target_type)
    _validate_text("target_id", target_id)
    _validate_text("description", description)

    event = AuditEvent(
        actor=actor,
        action=action,
        module=module,
        result=result,
        target_type=target_type,
        target_id=target_id,
        description=description,
    )
    event.save(using=using)
    return event


def record_success(**kwargs):
    """Atajo para un evento con resultado exitoso."""
    return record_event(result=AuditEvent.Result.SUCCESS, **kwargs)


def record_failure(**kwargs):
    """Atajo para un evento fallido sin datos sensibles."""
    return record_event(result=AuditEvent.Result.FAILURE, **kwargs)
