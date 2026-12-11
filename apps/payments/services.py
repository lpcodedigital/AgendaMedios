"""Servicios transaccionales de Pagos.

El servicio concentra las reglas que no pertenecen a un formulario: validación
del actor, comprobación del permiso de escritura, snapshot del destinatario,
detección de duplicidad y auditoría de éxito o fallo. Los datos del cliente
nunca sobrescriben el destinatario ni su snapshot.

Las operaciones de escritura se ejecutan dentro de ``transaction.atomic`` para
que una validación fallida no deje pagos parciales. La auditoría de fallo se
registra después de salir del bloque revertido.
"""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.audit.models import AuditEvent
from apps.audit.services import record_failure, record_success

from .models import Payment

VIEW_PERMISSION = "payments.view_payment"
ADD_PERMISSION = "payments.add_payment"
CHANGE_PERMISSION = "payments.change_payment"
DELETE_PERMISSION = "payments.delete_payment"

EDITABLE_FIELDS = ("amount", "period_year", "period_month", "deposit_date", "notes")

DUPLICATE_MESSAGE = (
    "Este destinatario ya tiene un pago registrado en este periodo. ¿Deseas continuar?"
)

SNAPSHOT_FIELDS = (
    "recipient_folio",
    "recipient_name",
    "recipient_medium",
    "recipient_kind",
)


class DuplicatePaymentWarning(Exception):
    """Advertencia no bloqueante cuando ya existe un pago del mismo periodo.

    No representa un error definitivo: el usuario puede confirmar y reintentar
    la operación con ``confirm_duplicate=True``. Expone el pago existente para
    que la interfaz pueda mostrarlo sin revelar datos internos.
    """

    def __init__(self, duplicate):
        self.duplicate = duplicate
        super().__init__(DUPLICATE_MESSAGE)


def _is_persisted_user(user):
    return user is not None and getattr(user, "pk", None) is not None


def _is_persisted(instance):
    return instance is not None and getattr(instance, "pk", None) is not None


def _target_id(payment):
    """Devuelve el identificador seguro del pago o una cadena vacía."""
    if not _is_persisted(payment):
        return ""
    return str(payment.pk)


def _audit_failure(*, actor, action, target_id="", description):
    return record_failure(
        action=action,
        module=AuditEvent.Module.PAYMENTS,
        actor=actor,
        target_type="payment",
        target_id=target_id,
        description=description,
    )


def _audit_success(*, actor, action, target_id, description):
    return record_success(
        action=action,
        module=AuditEvent.Module.PAYMENTS,
        actor=actor,
        target_type="payment",
        target_id=target_id,
        description=description,
    )


def _normalize_editable_values(data, *, complete):
    """Normaliza únicamente los campos editables del pago.

    Cualquier clave ajena a ``EDITABLE_FIELDS`` —incluidos el destinatario y su
    snapshot— se ignora. Con ``complete=True`` se rellenan los campos ausentes
    con ``None`` para que ``full_clean`` los marque como obligatorios.
    """
    values = {}
    for field in EDITABLE_FIELDS:
        if not complete and field not in data:
            continue
        value = data.get(field)
        if field == "notes":
            if value is None:
                value = ""
            elif isinstance(value, str):
                value = value.strip()
        values[field] = value
    return values


def _build_snapshot(directory_entry):
    """Copia folio, nombre, medio y tipo desde un registro persistido."""
    if not _is_persisted(directory_entry):
        raise ValidationError(
            {"directory_entry": "Seleccione un destinatario existente del Directorio."}
        )
    return {
        "directory_entry": directory_entry,
        "recipient_folio": directory_entry.folio or "",
        "recipient_name": directory_entry.name,
        "recipient_medium": directory_entry.medium,
        "recipient_kind": directory_entry.kind,
    }


def find_duplicate_payment(
    *,
    directory_entry,
    period_year,
    period_month,
    exclude=None,
):
    """Devuelve otro pago del mismo destinatario y periodo, o ``None``.

    En edición, ``exclude`` permite omitir el propio pago. No aplica una
    restricción única: los duplicados legítimos siguen permitidos.
    """
    if not _is_persisted(directory_entry):
        return None
    if period_year is None or period_month is None:
        return None

    duplicates = Payment.objects.filter(
        directory_entry=directory_entry,
        period_year=period_year,
        period_month=period_month,
    )
    if _is_persisted(exclude):
        duplicates = duplicates.exclude(pk=exclude.pk)
    return duplicates.order_by("id").first()


def create_payment(*, actor, data, confirm_duplicate=False):
    """Crea un pago con snapshot del Directorio en una transacción.

    Valida actor, permiso, datos y duplicidad antes de escribir. Si ya existe
    otro pago del mismo destinatario y periodo y no hay confirmación, lanza
    ``DuplicatePaymentWarning`` sin persistir nada.
    """
    action = AuditEvent.Action.CREATE_PAYMENT

    if not _is_persisted_user(actor):
        _audit_failure(
            actor=None,
            action=action,
            description="Alta de pago sin actor autenticado",
        )
        raise PermissionDenied("Se requiere un usuario autenticado.")

    if not actor.has_perm(ADD_PERMISSION):
        _audit_failure(
            actor=actor,
            action=action,
            description="Alta de pago denegada",
        )
        raise PermissionDenied("No tiene permiso para crear pagos.")

    try:
        snapshot = _build_snapshot(data.get("directory_entry"))
    except ValidationError:
        _audit_failure(
            actor=actor,
            action=action,
            description="Alta de pago rechazada",
        )
        raise

    payment = Payment(
        **snapshot,
        **_normalize_editable_values(data, complete=True),
        created_by=actor,
        updated_by=actor,
    )

    try:
        with transaction.atomic():
            payment.full_clean()
            duplicate = find_duplicate_payment(
                directory_entry=payment.directory_entry,
                period_year=payment.period_year,
                period_month=payment.period_month,
            )
            if duplicate is not None and not confirm_duplicate:
                raise DuplicatePaymentWarning(duplicate)

            payment.save()
            _audit_success(
                actor=actor,
                action=action,
                target_id=_target_id(payment),
                description="Alta de pago",
            )
    except DuplicatePaymentWarning as warning:
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(warning.duplicate),
            description="Alta de pago detenida por duplicidad no confirmada",
        )
        raise
    except Exception:
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(payment),
            description="Alta de pago rechazada",
        )
        raise

    return payment


def update_payment(*, actor, payment, data, confirm_duplicate=False):
    """Actualiza monto, periodo, fecha y notas de un pago existente.

    El destinatario y su snapshot son inmutables: si ``data`` intenta cambiarlos
    se rechaza la operación. La fila se bloquea con ``select_for_update`` y la
    auditoría de fallo se registra fuera del bloque revertido.
    """
    action = AuditEvent.Action.UPDATE_PAYMENT

    if not _is_persisted_user(actor):
        _audit_failure(
            actor=None,
            action=action,
            target_id=_target_id(payment),
            description="Edición de pago sin actor autenticado",
        )
        raise PermissionDenied("Se requiere un usuario autenticado.")

    if not _is_persisted(payment):
        _audit_failure(
            actor=actor,
            action=action,
            description="Edición de pago rechazada",
        )
        raise ValueError("payment debe ser un pago persistido.")

    if not actor.has_perm(CHANGE_PERMISSION):
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(payment),
            description="Edición de pago denegada",
        )
        raise PermissionDenied("No tiene permiso para editar pagos.")

    requested_entry = data.get("directory_entry")
    if (
        requested_entry is not None
        and getattr(requested_entry, "pk", None) != payment.directory_entry_id
    ):
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(payment),
            description="Edición de pago rechazada",
        )
        raise ValidationError(
            {"directory_entry": "El destinatario y su snapshot no pueden modificarse."}
        )

    editable_values = _normalize_editable_values(data, complete=False)
    persisted = None

    try:
        with transaction.atomic():
            persisted = Payment.objects.select_for_update().get(pk=payment.pk)
            for field, value in editable_values.items():
                setattr(persisted, field, value)
            persisted.updated_by = actor
            persisted.full_clean()
            duplicate = find_duplicate_payment(
                directory_entry=persisted.directory_entry,
                period_year=persisted.period_year,
                period_month=persisted.period_month,
                exclude=persisted,
            )
            if duplicate is not None and not confirm_duplicate:
                raise DuplicatePaymentWarning(duplicate)

            persisted.save()
            _audit_success(
                actor=actor,
                action=action,
                target_id=_target_id(persisted),
                description="Edición de pago",
            )
    except DuplicatePaymentWarning as warning:
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(warning.duplicate),
            description="Edición de pago detenida por duplicidad no confirmada",
        )
        raise
    except Exception:
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(payment) or _target_id(persisted),
            description="Edición de pago rechazada",
        )
        raise

    return persisted
