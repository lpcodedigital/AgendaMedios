"""Servicios de cuenta compartidos por autenticación, sesiones y administración."""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.audit.services import record_failure, record_success

from .models import UserProfile
from .roles import (
    ADMINISTRADOR,
    ROLE_NAMES,
    get_user_role,
    set_user_role,
)

# Clave de sesión que fija la versión de cuenta al iniciar sesión.
SESSION_VERSION_KEY = "account_session_version"


class UserManagementError(Exception):
    """Error controlado al administrar cuentas de usuario."""


def get_profile(user):
    """Devuelve el perfil del usuario, creándolo si la invariante faltara."""
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def bind_session_to_user(request, user):
    """Fija en la sesión la versión actual del perfil del usuario."""
    profile = get_profile(user)
    request.session[SESSION_VERSION_KEY] = profile.session_version
    return profile


def session_is_current(request, user, profile=None):
    """Indica si la sesión corresponde a la versión vigente de la cuenta."""
    profile = profile or get_profile(user)
    return request.session.get(SESSION_VERSION_KEY) == profile.session_version


def invalidate_user_sessions(user):
    """Incrementa la versión de sesión para expulsar sesiones anteriores."""
    profile = get_profile(user)
    profile.session_version += 1
    profile.save(update_fields=["session_version", "updated_at"])
    return profile.session_version


def _record_management_failure(*, action, actor, target_id="", description):
    """Registra un fallo de administración sin datos sensibles."""
    return record_failure(
        action=action,
        module=AuditEvent.Module.ACCOUNTS,
        actor=actor,
        target_type="user",
        target_id=str(target_id),
        description=description,
    )


def _validate_actor(actor):
    if actor is None or getattr(actor, "pk", None) is None:
        raise ValueError("actor debe ser un usuario persistido.")


def _validate_role(role):
    if role not in ROLE_NAMES:
        raise UserManagementError("El rol seleccionado no es válido.")


def _validate_username(username, *, exclude_user=None):
    normalized = (username or "").strip()
    if not normalized:
        raise UserManagementError("El nombre de usuario es obligatorio.")

    user_model = get_user_model()
    existing = user_model.objects.filter(username=normalized)
    if exclude_user is not None:
        existing = existing.exclude(pk=exclude_user.pk)
    if existing.exists():
        raise UserManagementError("Ya existe una cuenta con ese nombre de usuario.")

    return normalized


def _other_active_administrator_exists(target_user):
    return (
        get_user_model()
        .objects.filter(is_active=True, groups__name=ADMINISTRADOR)
        .exclude(pk=target_user.pk)
        .exists()
    )


def _is_active_administrator(user):
    return user.is_active and get_user_role(user) == ADMINISTRADOR


def create_managed_user(*, actor, username, role):
    """Crea una cuenta con contraseña temporal y cambio obligatorio.

    Devuelve ``(usuario, contraseña_temporal)``. La temporal solo vive en
    memoria para mostrarse una vez; no se persiste en texto legible.
    """
    _validate_actor(actor)

    # Importación diferida para evitar el ciclo services <-> password_services.
    from .password_services import generate_temporary_password

    try:
        _validate_role(role)
        normalized_username = _validate_username(username)
    except UserManagementError:
        _record_management_failure(
            action=AuditEvent.Action.CREATE_USER,
            actor=actor,
            target_id="",
            description="Alta de usuario rechazada",
        )
        raise

    user_model = get_user_model()
    with transaction.atomic():
        user = user_model.objects.create_user(
            username=normalized_username,
            password=None,
            is_active=True,
        )
        temporary_password = generate_temporary_password(user)
        user.set_password(temporary_password)
        user.save(update_fields=["password"])

        profile = get_profile(user)
        profile.must_change_password = True
        profile.created_by = actor
        profile.updated_by = actor
        profile.save(
            update_fields=[
                "must_change_password",
                "created_by",
                "updated_by",
                "updated_at",
            ]
        )
        set_user_role(user, role)

        record_success(
            action=AuditEvent.Action.CREATE_USER,
            module=AuditEvent.Module.ACCOUNTS,
            actor=actor,
            target_type="user",
            target_id=str(user.pk),
            description="Alta de usuario con cambio obligatorio",
        )

    return user, temporary_password


def update_managed_user(*, actor, target_user, username, role):
    """Edita el nombre y el rol único de una cuenta existente."""
    _validate_actor(actor)

    try:
        _validate_role(role)
        normalized_username = _validate_username(username, exclude_user=target_user)
        current_role = get_user_role(target_user)
        role_changed = current_role != role

        if (
            role_changed
            and role != ADMINISTRADOR
            and _is_active_administrator(target_user)
            and not _other_active_administrator_exists(target_user)
        ):
            raise UserManagementError("No se puede quitar el rol al último administrador activo.")
    except UserManagementError:
        _record_management_failure(
            action=AuditEvent.Action.UPDATE_USER,
            actor=actor,
            target_id=target_user.pk,
            description="Edición de usuario rechazada",
        )
        raise

    user_model = get_user_model()
    with transaction.atomic():
        # El formulario puede haber mutado la instancia en memoria; se relee la
        # fila persistida para comparar y proteger frente a escrituras parciales.
        persisted_user = user_model.objects.select_for_update().get(pk=target_user.pk)
        username_changed = persisted_user.username != normalized_username
        if username_changed:
            persisted_user.username = normalized_username
            persisted_user.save(update_fields=["username"])

        if role_changed:
            set_user_role(persisted_user, role)

        profile = get_profile(persisted_user)
        profile.updated_by = actor
        profile.save(update_fields=["updated_by", "updated_at"])

        record_success(
            action=AuditEvent.Action.UPDATE_USER,
            module=AuditEvent.Module.ACCOUNTS,
            actor=actor,
            target_type="user",
            target_id=str(persisted_user.pk),
            description="Edición de usuario",
        )
        if role_changed:
            record_success(
                action=AuditEvent.Action.CHANGE_ROLE,
                module=AuditEvent.Module.ACCOUNTS,
                actor=actor,
                target_type="user",
                target_id=str(persisted_user.pk),
                description="Cambio de rol de usuario",
            )

    return persisted_user


def deactivate_user(*, actor, target_user):
    """Desactiva una cuenta e invalida sus sesiones existentes."""
    _validate_actor(actor)

    try:
        if actor.pk == target_user.pk:
            raise UserManagementError("No puede desactivar su propia cuenta.")
        if not target_user.is_active:
            raise UserManagementError("La cuenta ya está desactivada.")
        if _is_active_administrator(target_user) and not _other_active_administrator_exists(
            target_user
        ):
            raise UserManagementError("No se puede desactivar al último administrador activo.")
    except UserManagementError:
        _record_management_failure(
            action=AuditEvent.Action.DEACTIVATE_USER,
            actor=actor,
            target_id=target_user.pk,
            description="Desactivación de usuario rechazada",
        )
        raise

    with transaction.atomic():
        target_user.is_active = False
        target_user.save(update_fields=["is_active"])

        profile = get_profile(target_user)
        profile.deactivated_at = timezone.now()
        profile.deactivated_by = actor
        profile.updated_by = actor
        profile.session_version += 1
        profile.save(
            update_fields=[
                "deactivated_at",
                "deactivated_by",
                "updated_by",
                "session_version",
                "updated_at",
            ]
        )

        record_success(
            action=AuditEvent.Action.DEACTIVATE_USER,
            module=AuditEvent.Module.ACCOUNTS,
            actor=actor,
            target_type="user",
            target_id=str(target_user.pk),
            description="Desactivación de usuario",
        )

    return target_user


def reactivate_user(*, actor, target_user):
    """Reactiva una cuenta; las sesiones anteriores no se restauran."""
    _validate_actor(actor)

    try:
        if target_user.is_active:
            raise UserManagementError("La cuenta ya está activa.")
    except UserManagementError:
        _record_management_failure(
            action=AuditEvent.Action.REACTIVATE_USER,
            actor=actor,
            target_id=target_user.pk,
            description="Reactivación de usuario rechazada",
        )
        raise

    with transaction.atomic():
        target_user.is_active = True
        target_user.save(update_fields=["is_active"])

        profile = get_profile(target_user)
        profile.updated_by = actor
        profile.session_version += 1
        profile.save(update_fields=["updated_by", "session_version", "updated_at"])

        record_success(
            action=AuditEvent.Action.REACTIVATE_USER,
            module=AuditEvent.Module.ACCOUNTS,
            actor=actor,
            target_type="user",
            target_id=str(target_user.pk),
            description="Reactivación de usuario",
        )

    return target_user
