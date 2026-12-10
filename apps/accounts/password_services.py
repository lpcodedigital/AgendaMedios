"""Servicios de contraseñas temporales y restablecimiento administrativo."""

import secrets
import string

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.audit.models import AuditEvent
from apps.audit.services import record_event

from .services import get_profile

TEMP_PASSWORD_LENGTH = 20
TEMP_PASSWORD_ALPHABET = string.ascii_letters + string.digits + "!@#$%^*()-_=+"
MAX_GENERATION_ATTEMPTS = 100


class PasswordResetError(Exception):
    """Error controlado al restablecer una contraseña administrativa."""


def generate_temporary_password(user):
    """Genera una contraseña aleatoria que cumple los validadores activos."""
    for _ in range(MAX_GENERATION_ATTEMPTS):
        candidate = "".join(
            secrets.choice(TEMP_PASSWORD_ALPHABET) for _ in range(TEMP_PASSWORD_LENGTH)
        )
        try:
            validate_password(candidate, user=user)
        except ValidationError:
            continue
        return candidate

    raise PasswordResetError("No se pudo generar una contraseña temporal válida.")


def reset_user_password(*, target_user, actor=None):
    """Restablece la contraseña de una cuenta activa con una temporal.

    La contraseña temporal solo se devuelve en memoria para que la vista la
    muestre una única vez. No se guarda en el perfil, la sesión ni la auditoría.
    """
    if not target_user.is_active:
        raise PasswordResetError("Solo se puede restablecer una cuenta activa.")
    if actor is not None and getattr(actor, "pk", None) is None:
        raise ValueError("actor debe ser un usuario persistido o None.")
    if actor is not None and actor.pk == target_user.pk:
        raise PasswordResetError("Use el cambio de contraseña propio para su cuenta.")

    temporary_password = generate_temporary_password(target_user)

    with transaction.atomic():
        target_user.set_password(temporary_password)
        target_user.save(update_fields=["password"])

        profile = get_profile(target_user)
        profile.must_change_password = True
        profile.updated_by = actor
        profile.save(update_fields=["must_change_password", "updated_by", "updated_at"])

        record_event(
            action=AuditEvent.Action.RESET_PASSWORD,
            module=AuditEvent.Module.ACCOUNTS,
            result=AuditEvent.Result.SUCCESS,
            actor=actor,
            target_type="user",
            target_id=str(target_user.pk),
            description="Restablecimiento administrativo de contraseña",
        )

    return temporary_password
