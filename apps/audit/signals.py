"""Señales de autenticación que alimentan la auditoría."""

from django.contrib.auth.signals import (
    user_logged_in,
    user_logged_out,
    user_login_failed,
)
from django.dispatch import receiver

from .models import AuditEvent
from .services import record_event


def _safe_identifier(value):
    """Convierte un identificador en texto corto y seguro para auditoría."""
    if value is None:
        return ""
    return str(value)[:64]


@receiver(user_logged_in, dispatch_uid="audit.user_logged_in")
def audit_user_logged_in(sender, request, user, **kwargs):
    """Registra un inicio de sesión exitoso."""
    record_event(
        action=AuditEvent.Action.LOGIN,
        module=AuditEvent.Module.AUTHENTICATION,
        result=AuditEvent.Result.SUCCESS,
        actor=user,
        target_type="user",
        target_id=_safe_identifier(user.pk),
        description="Inicio de sesión exitoso",
    )


@receiver(user_logged_out, dispatch_uid="audit.user_logged_out")
def audit_user_logged_out(sender, request, user, **kwargs):
    """Registra un cierre de sesión, incluso si ya no había usuario."""
    actor = user if user is not None and getattr(user, "is_authenticated", False) else None
    record_event(
        action=AuditEvent.Action.LOGOUT,
        module=AuditEvent.Module.AUTHENTICATION,
        result=AuditEvent.Result.SUCCESS,
        actor=actor,
        target_type="user" if actor is not None else "",
        target_id=_safe_identifier(actor.pk) if actor is not None else "",
        description="Cierre de sesión",
    )


@receiver(user_login_failed, dispatch_uid="audit.user_login_failed")
def audit_user_login_failed(sender, credentials, request=None, **kwargs):
    """Registra un intento fallido sin almacenar la contraseña."""
    username = credentials.get("username", "") if isinstance(credentials, dict) else ""
    has_username = bool(username)
    record_event(
        action=AuditEvent.Action.LOGIN,
        module=AuditEvent.Module.AUTHENTICATION,
        result=AuditEvent.Result.FAILURE,
        actor=None,
        target_type="username" if has_username else "",
        target_id=_safe_identifier(username),
        description="Intento de inicio de sesión fallido",
    )
