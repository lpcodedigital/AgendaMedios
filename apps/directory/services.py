"""Servicios transaccionales de alta y edición del Directorio.

Los servicios concentran las reglas que no pertenecen a un formulario:
validación del actor, comprobación del permiso de escritura, asignación del
folio y registro de auditoría de éxito o fallo. Ningún evento de auditoría
incluye contactos, cuentas, correos, teléfonos ni números completos.
"""

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import ProtectedError

from apps.audit.models import AuditEvent
from apps.audit.services import record_failure, record_success

from .models import DirectoryBankAccount, DirectoryContact, DirectoryEntry

ADD_PERMISSION = "directory.add_directoryentry"
CHANGE_PERMISSION = "directory.change_directoryentry"
DELETE_PERMISSION = "directory.delete_directoryentry"


class DirectoryDeletionBlocked(Exception):
    """Se lanza cuando una relación ``PROTECT`` impide eliminar el registro.

    En esta fase no existen pagos, pero la captura queda preparada para que la
    feature ``04-pagos`` pueda bloquear la eliminación de registros con pagos
    asociados sin cambiar el contrato de la vista.
    """


ENTRY_FIELDS = (
    "kind",
    "name",
    "medium",
    "medium_type",
    "responsible",
    "municipality",
    "locality",
    "agreed_amount",
)
CONTACT_FIELDS = ("kind", "value")
ACCOUNT_FIELDS = (
    "card_number",
    "account_number",
    "key_number",
    "bank_name",
    "holder",
)

_ENTRY_TEXT_FIELDS = {
    "kind",
    "name",
    "medium",
    "medium_type",
    "responsible",
    "locality",
}
_ENTRY_DEFAULTS = {
    "kind": "",
    "name": "",
    "medium": "",
    "medium_type": "",
    "responsible": "",
    "municipality": None,
    "locality": "",
    "agreed_amount": None,
}


def _is_persisted_user(user):
    return user is not None and getattr(user, "pk", None) is not None


def _target_id(entry):
    """Devuelve el folio como objetivo seguro, nunca datos del registro."""
    if entry is None or getattr(entry, "pk", None) is None:
        return ""
    return entry.folio or ""


def _audit_failure(*, actor, action, target_id="", description):
    return record_failure(
        action=action,
        module=AuditEvent.Module.DIRECTORY,
        actor=actor,
        target_type="directory_entry",
        target_id=target_id,
        description=description,
    )


def _audit_success(*, actor, action, target_id, description):
    return record_success(
        action=action,
        module=AuditEvent.Module.DIRECTORY,
        actor=actor,
        target_type="directory_entry",
        target_id=target_id,
        description=description,
    )


def _normalize_entry_values(data, *, complete):
    """Normaliza el conjunto de campos editables del registro.

    Con ``complete=True`` se rellenan los campos ausentes con sus valores por
    defecto, como exige un alta. Con ``complete=False`` solo se consideran las
    claves presentes, permitiendo actualizaciones parciales.
    """
    values = {}
    for field in ENTRY_FIELDS:
        if not complete and field not in data:
            continue
        value = data.get(field, _ENTRY_DEFAULTS[field])
        if field in _ENTRY_TEXT_FIELDS and value is None:
            value = ""
        if isinstance(value, str):
            value = value.strip()
        values[field] = value
    return values


def _normalize_related(rows, fields):
    """Normaliza filas relacionadas y descarta las totalmente vacías."""
    normalized_rows = []
    for row in rows or ():
        normalized = {}
        for field in fields:
            value = row.get(field)
            if value is None:
                value = ""
            elif isinstance(value, str):
                value = value.strip()
            normalized[field] = value
        if not any(normalized.values()):
            continue
        normalized_rows.append(normalized)
    return normalized_rows


def _save_contacts(entry, rows):
    for row in rows:
        contact = DirectoryContact(entry=entry, **row)
        contact.full_clean()
        if contact.kind == DirectoryContact.Kind.EMAIL:
            try:
                validate_email(contact.value)
            except ValidationError as exc:
                raise ValidationError({"value": exc.messages}) from exc
        contact.save()


def _save_bank_accounts(entry, rows):
    for row in rows:
        account = DirectoryBankAccount(entry=entry, **row)
        account.full_clean()
        account.save()


def _replace_related(entry, contacts, bank_accounts):
    """Sustituye el conjunto de contactos y cuentas dentro de la transacción.

    ``None`` conserva el conjunto actual; una lista vacía lo elimina por
    completo. Las filas vacías ya fueron descartadas por la normalización.
    """
    if contacts is not None:
        entry.contacts.all().delete()
        _save_contacts(entry, contacts)
    if bank_accounts is not None:
        entry.bank_accounts.all().delete()
        _save_bank_accounts(entry, bank_accounts)


def create_entry(*, actor, data, contacts=(), bank_accounts=()):
    """Crea un registro con folio y relaciones en una única transacción."""
    action = AuditEvent.Action.CREATE_DIRECTORY

    if not _is_persisted_user(actor):
        _audit_failure(
            actor=None,
            action=action,
            description="Alta de Directorio sin actor autenticado",
        )
        raise PermissionDenied("Se requiere un usuario autenticado.")

    if not actor.has_perm(ADD_PERMISSION):
        _audit_failure(
            actor=actor,
            action=action,
            description="Alta de Directorio denegada",
        )
        raise PermissionDenied("No tiene permiso para crear registros de Directorio.")

    entry_values = _normalize_entry_values(data, complete=True)
    contact_rows = _normalize_related(contacts, CONTACT_FIELDS)
    account_rows = _normalize_related(bank_accounts, ACCOUNT_FIELDS)

    entry = None
    try:
        with transaction.atomic():
            entry = DirectoryEntry(
                **entry_values,
                created_by=actor,
                updated_by=actor,
            )
            entry.full_clean()
            entry.save()
            entry.folio = f"DIR-{entry.pk:06d}"
            entry.save(update_fields=["folio"])
            _replace_related(entry, contact_rows, account_rows)
            _audit_success(
                actor=actor,
                action=action,
                target_id=entry.folio,
                description="Alta de registro de Directorio",
            )
    except Exception:
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(entry),
            description="Alta de Directorio rechazada",
        )
        raise

    return entry


def update_entry(*, actor, entry, data=None, contacts=None, bank_accounts=None):
    """Actualiza un registro y, si se indican, sus relaciones de forma atómica."""
    action = AuditEvent.Action.UPDATE_DIRECTORY

    if not _is_persisted_user(actor):
        _audit_failure(
            actor=None,
            action=action,
            target_id=_target_id(entry),
            description="Edición de Directorio sin actor autenticado",
        )
        raise PermissionDenied("Se requiere un usuario autenticado.")

    if entry is None or getattr(entry, "pk", None) is None:
        _audit_failure(
            actor=actor,
            action=action,
            description="Edición de Directorio rechazada",
        )
        raise ValueError("entry debe ser un registro persistido.")

    if not actor.has_perm(CHANGE_PERMISSION):
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(entry),
            description="Edición de Directorio denegada",
        )
        raise PermissionDenied("No tiene permiso para editar registros de Directorio.")

    entry_values = _normalize_entry_values(data or {}, complete=False)
    contact_rows = None
    if contacts is not None:
        contact_rows = _normalize_related(contacts, CONTACT_FIELDS)
    account_rows = None
    if bank_accounts is not None:
        account_rows = _normalize_related(bank_accounts, ACCOUNT_FIELDS)

    persisted = None
    try:
        with transaction.atomic():
            persisted = DirectoryEntry.objects.select_for_update().get(pk=entry.pk)
            for field, value in entry_values.items():
                setattr(persisted, field, value)
            persisted.updated_by = actor
            persisted.full_clean()
            persisted.save()
            _replace_related(persisted, contact_rows, account_rows)
            _audit_success(
                actor=actor,
                action=action,
                target_id=persisted.folio,
                description="Edición de registro de Directorio",
            )
    except Exception:
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(entry) or _target_id(persisted),
            description="Edición de Directorio rechazada",
        )
        raise

    return persisted


def delete_entry(*, actor, entry):
    """Elimina un registro y sus relaciones en una única transacción.

    La eliminación es exclusiva del permiso ``delete_directoryentry``. Los
    contactos y cuentas se eliminan en cascada; el evento de auditoría y el
    folio permanecen porque la auditoría guarda el folio como texto y no una
    clave foránea al registro. Las relaciones ``PROTECT`` futuras (por ejemplo
    pagos) se capturan y se convierten en un error de negocio.
    """
    action = AuditEvent.Action.DELETE_DIRECTORY

    if not _is_persisted_user(actor):
        _audit_failure(
            actor=None,
            action=action,
            target_id=_target_id(entry),
            description="Eliminación de Directorio sin actor autenticado",
        )
        raise PermissionDenied("Se requiere un usuario autenticado.")

    if entry is None or getattr(entry, "pk", None) is None:
        _audit_failure(
            actor=actor,
            action=action,
            description="Eliminación de Directorio rechazada",
        )
        raise ValueError("entry debe ser un registro persistido.")

    if not actor.has_perm(DELETE_PERMISSION):
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(entry),
            description="Eliminación de Directorio denegada",
        )
        raise PermissionDenied("No tiene permiso para eliminar registros de Directorio.")

    entry_id = entry.pk
    target_id = _target_id(entry)

    try:
        with transaction.atomic():
            persisted = DirectoryEntry.objects.select_for_update().get(pk=entry_id)
            target_id = persisted.folio or target_id
            persisted.delete()
            _audit_success(
                actor=actor,
                action=action,
                target_id=target_id,
                description="Eliminación de registro de Directorio",
            )
    except ProtectedError as exc:
        _audit_failure(
            actor=actor,
            action=action,
            target_id=target_id,
            description="Eliminación de Directorio bloqueada por relaciones protegidas",
        )
        raise DirectoryDeletionBlocked(
            "El registro tiene pagos u otras relaciones protegidas y no puede eliminarse."
        ) from exc
    except Exception:
        _audit_failure(
            actor=actor,
            action=action,
            target_id=target_id,
            description="Eliminación de Directorio rechazada",
        )
        raise

    return target_id
