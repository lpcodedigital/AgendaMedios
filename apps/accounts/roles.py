"""Definición central de roles y sincronización idempotente de grupos."""

from django.apps import apps
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction

ADMINISTRADOR = "Administrador"
EDITOR = "Editor"
VISOR = "Visor"

ROLE_NAMES = (ADMINISTRADOR, EDITOR, VISOR)

# Permisos asignados a cada grupo. Las features operativas ampliarán este mapa
# mediante cambios controlados y aprobados.
ROLE_PERMISSIONS = {
    ADMINISTRADOR: (
        "accounts.manage_users",
        "audit.view_audit",
        "directory.view_directoryentry",
        "directory.add_directoryentry",
        "directory.change_directoryentry",
        "directory.delete_directoryentry",
        "payments.view_payment",
        "payments.add_payment",
        "payments.change_payment",
        "payments.delete_payment",
    ),
    EDITOR: (
        "directory.view_directoryentry",
        "directory.add_directoryentry",
        "directory.change_directoryentry",
        "payments.view_payment",
        "payments.add_payment",
        "payments.change_payment",
    ),
    VISOR: (
        "directory.view_directoryentry",
        "payments.view_payment",
    ),
}


def _resolve_permission(permission_model, alias, using):
    """Devuelve el permiso ``app_label.codename`` o falla de forma explícita."""
    try:
        app_label, codename = alias.split(".", 1)
    except ValueError as exc:
        raise ImproperlyConfigured(
            f"Permiso con formato inválido: {alias!r}; se esperaba 'app.codename'."
        ) from exc

    try:
        return permission_model.objects.using(using).get(
            content_type__app_label=app_label,
            codename=codename,
        )
    except permission_model.DoesNotExist as exc:
        raise ImproperlyConfigured(f"El permiso {alias!r} no existe.") from exc


def sync_role_groups(sender=None, *, using="default", **kwargs):
    """Crea o actualiza los grupos de rol y sus permisos exactos.

    Es idempotente: puede ejecutarse varias veces sin duplicar grupos ni
    permisos. Se conecta a ``post_migrate`` desde ``AccountsConfig.ready``.
    """
    group_model = apps.get_model("auth", "Group")
    permission_model = apps.get_model("auth", "Permission")

    with transaction.atomic(using=using):
        for role_name, permission_aliases in ROLE_PERMISSIONS.items():
            group, _ = group_model.objects.using(using).get_or_create(name=role_name)
            permissions = [
                _resolve_permission(permission_model, alias, using) for alias in permission_aliases
            ]
            group.permissions.set(permissions)


def get_user_role(user):
    """Devuelve el rol único del usuario o ``None`` si no tiene ninguno."""
    role_names = list(user.groups.filter(name__in=ROLE_NAMES).values_list("name", flat=True))
    if len(role_names) > 1:
        raise ValueError("El usuario tiene más de un rol asignado.")
    return role_names[0] if role_names else None


def set_user_role(user, role):
    """Asigna exactamente un rol, sustituyendo cualquier rol previo."""
    if role not in ROLE_NAMES:
        raise ValueError(f"Rol no reconocido: {role!r}")

    group_model = apps.get_model("auth", "Group")
    with transaction.atomic():
        previous_groups = group_model.objects.filter(name__in=ROLE_NAMES)
        user.groups.remove(*previous_groups)
        user.groups.add(group_model.objects.get(name=role))
