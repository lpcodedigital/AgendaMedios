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

from .files import delete_stored_files, validate_evidence_files
from .models import Payment, PaymentEvidence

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


def _evidence_uploads(data):
    uploads = data.get("evidence_files") or []
    if isinstance(uploads, (list, tuple)):
        return list(uploads)
    return [uploads]


def _evidence_removal_ids(data):
    values = data.get("remove_evidence_ids")
    if values is None:
        values = []
    if isinstance(values, (str, int)):
        values = [values]

    ids = []
    seen = set()
    for value in values:
        try:
            pk = int(value)
        except TypeError, ValueError:
            raise ValidationError(
                {"remove_evidence_ids": "La evidencia indicada no es válida."}
            ) from None
        if pk <= 0:
            raise ValidationError({"remove_evidence_ids": "La evidencia indicada no es válida."})
        if pk not in seen:
            seen.add(pk)
            ids.append(pk)
    return ids


def _evidences_for_removal(payment, evidence_ids):
    """Devuelve las evidencias del pago, o falla si alguna no le pertenece."""
    if not evidence_ids:
        return []
    evidences = list(payment.evidence_files.select_for_update().filter(pk__in=evidence_ids))
    if len(evidences) != len(evidence_ids):
        raise ValidationError({"remove_evidence_ids": "Alguna evidencia no pertenece a este pago."})
    return evidences


def _delete_evidence_rows(evidences):
    """Elimina filas de evidencia y recopila sus archivos para borrado diferido."""
    stored = []
    for evidence in evidences:
        if evidence.file and evidence.file.name:
            stored.append((evidence.file.storage, evidence.file.name))
        evidence.delete()
    return stored


def _collect_evidence_files(payment):
    """Recopila las rutas de las evidencias antes de eliminar el pago."""
    stored = []
    for evidence in payment.evidence_files.select_for_update().all():
        if evidence.file and evidence.file.name:
            stored.append((evidence.file.storage, evidence.file.name))
    return stored


def _deletion_description(payment):
    """Resume el snapshot eliminado sin rutas ni contenido de archivos.

    El plan conserva identificador, folio, nombre, medio, periodo y monto como
    evidencia histórica de la eliminación. La descripción se limita al máximo
    del campo de auditoría para no romper el registro.
    """
    parts = [
        f"Eliminación de pago {payment.pk}",
        f"folio={payment.recipient_folio}",
        f"nombre={payment.recipient_name}",
    ]
    if payment.recipient_medium:
        parts.append(f"medio={payment.recipient_medium}")
    parts.append(f"periodo={payment.period_month:02d}/{payment.period_year}")
    parts.append(f"monto={payment.amount}")
    return "; ".join(parts)[:255]


def _persist_evidence(payment, validated, stored_files):
    """Guarda el archivo y su fila; registra la ruta para limpieza en rollback."""
    evidence = PaymentEvidence(
        payment=payment,
        original_name=validated.original_name,
        content_type=validated.content_type,
        size=validated.size,
    )
    validated.upload.seek(0)
    evidence.file.save(validated.original_name, validated.upload, save=False)
    stored_files.append((evidence.file.storage, evidence.file.name))
    evidence.save()
    return evidence


def _cleanup_stored_files(stored_files):
    if stored_files:
        delete_stored_files(stored_files)


def _schedule_file_deletion(stored_files, warnings):
    """Elimina archivos físicos después del commit y agrega advertencias."""
    if not stored_files:
        return

    def _delete_after_commit():
        failures = delete_stored_files(stored_files)
        if failures:
            warnings.append(f"No se pudieron eliminar {failures} archivo(s) de evidencia.")

    transaction.on_commit(_delete_after_commit)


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
    stored_files = []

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

            validated_files = validate_evidence_files(_evidence_uploads(data))
            payment.save()
            for validated in validated_files:
                _persist_evidence(payment, validated, stored_files)

            _audit_success(
                actor=actor,
                action=action,
                target_id=_target_id(payment),
                description="Alta de pago",
            )
    except DuplicatePaymentWarning as warning:
        _cleanup_stored_files(stored_files)
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(warning.duplicate),
            description="Alta de pago detenida por duplicidad no confirmada",
        )
        raise
    except Exception:
        _cleanup_stored_files(stored_files)
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(payment),
            description="Alta de pago rechazada",
        )
        raise

    return payment


def update_payment(*, actor, payment, data, confirm_duplicate=False):
    """Actualiza un pago existente y sus evidencias.

    El destinatario y su snapshot son inmutables: si ``data`` intenta cambiarlos
    se rechaza la operación. ``evidence_files`` agrega archivos validados y
    ``remove_evidence_ids`` elimina evidencias del propio pago. La fila se
    bloquea con ``select_for_update`` y la auditoría de fallo se registra fuera
    del bloque revertido.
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
    stored_files = []
    files_to_delete = []
    deletion_warnings = []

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

            removal_ids = _evidence_removal_ids(data)
            evidences_to_remove = _evidences_for_removal(persisted, removal_ids)
            remaining = persisted.evidence_files.count() - len(evidences_to_remove)
            validated_files = validate_evidence_files(
                _evidence_uploads(data),
                existing_count=remaining,
            )

            persisted.save()
            files_to_delete = _delete_evidence_rows(evidences_to_remove)
            for validated in validated_files:
                _persist_evidence(persisted, validated, stored_files)

            _audit_success(
                actor=actor,
                action=action,
                target_id=_target_id(persisted),
                description="Edición de pago",
            )
    except DuplicatePaymentWarning as warning:
        _cleanup_stored_files(stored_files)
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(warning.duplicate),
            description="Edición de pago detenida por duplicidad no confirmada",
        )
        raise
    except Exception:
        _cleanup_stored_files(stored_files)
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(payment) or _target_id(persisted),
            description="Edición de pago rechazada",
        )
        raise

    _schedule_file_deletion(files_to_delete, deletion_warnings)
    persisted.evidence_deletion_warnings = deletion_warnings
    return persisted


def delete_payment(*, actor, payment):
    """Elimina físicamente un pago y sus evidencias.

    La operación es exclusiva del permiso ``delete_payment`` (Administrador).
    Dentro de una transacción se bloquea el pago, se recopilan las rutas de sus
    evidencias, se elimina la fila —con cascada de evidencias— y se audita el
    snapshot. Los archivos físicos se borran después del commit para no perder
    el registro si la transacción se revierte. Un fallo de borrado de archivos
    se devuelve como advertencia y no se presenta como éxito completo.
    """
    action = AuditEvent.Action.DELETE_PAYMENT

    if not _is_persisted_user(actor):
        _audit_failure(
            actor=None,
            action=action,
            description="Eliminación de pago sin actor autenticado",
        )
        raise PermissionDenied("Se requiere un usuario autenticado.")

    if not _is_persisted(payment):
        _audit_failure(
            actor=actor,
            action=action,
            description="Eliminación de pago rechazada",
        )
        raise ValueError("payment debe ser un pago persistido.")

    if not actor.has_perm(DELETE_PERMISSION):
        _audit_failure(
            actor=actor,
            action=action,
            target_id=_target_id(payment),
            description="Eliminación de pago denegada",
        )
        raise PermissionDenied("No tiene permiso para eliminar pagos.")

    payment_id = payment.pk
    stored_files = []
    warnings = []

    try:
        with transaction.atomic():
            persisted = Payment.objects.select_for_update().get(pk=payment_id)
            stored_files = _collect_evidence_files(persisted)
            description = _deletion_description(persisted)
            persisted.delete()
            _audit_success(
                actor=actor,
                action=action,
                target_id=str(payment_id),
                description=description,
            )
    except Payment.DoesNotExist:
        _audit_failure(
            actor=actor,
            action=action,
            target_id=str(payment_id),
            description="Pago no encontrado para eliminación",
        )
        raise
    except Exception:
        _audit_failure(
            actor=actor,
            action=action,
            target_id=str(payment_id),
            description="Eliminación de pago rechazada",
        )
        raise

    _schedule_file_deletion(stored_files, warnings)
    return warnings


def remove_payment_evidence(*, actor, evidence):
    """Elimina una evidencia del pago y programa el borrado de su archivo.

    Requiere permiso de edición. La fila se elimina dentro de una transacción y
    el archivo físico se borra con ``transaction.on_commit``. Devuelve la lista
    de advertencias; si el borrado físico falla se agrega un aviso sin afirmar
    que la operación fue completamente exitosa.
    """
    action = AuditEvent.Action.UPDATE_PAYMENT

    if not _is_persisted_user(actor):
        _audit_failure(
            actor=None,
            action=action,
            description="Eliminación de evidencia sin actor autenticado",
        )
        raise PermissionDenied("Se requiere un usuario autenticado.")

    if not _is_persisted(evidence):
        _audit_failure(
            actor=actor,
            action=action,
            description="Eliminación de evidencia rechazada",
        )
        raise ValueError("evidence debe ser una evidencia persistida.")

    payment_id = evidence.payment_id

    if not actor.has_perm(CHANGE_PERMISSION):
        _audit_failure(
            actor=actor,
            action=action,
            target_id=str(payment_id),
            description="Eliminación de evidencia denegada",
        )
        raise PermissionDenied("No tiene permiso para editar pagos.")

    stored_files = []
    removal_warnings = []

    try:
        with transaction.atomic():
            payment = Payment.objects.select_for_update().get(pk=payment_id)
            current = payment.evidence_files.select_for_update().filter(pk=evidence.pk).first()
            if current is None:
                raise ValidationError({"evidence": "La evidencia ya no existe en este pago."})

            stored_files = _delete_evidence_rows([current])
            _audit_success(
                actor=actor,
                action=action,
                target_id=_target_id(payment),
                description="Eliminación de evidencia de pago",
            )
    except Exception:
        _audit_failure(
            actor=actor,
            action=action,
            target_id=str(payment_id),
            description="Eliminación de evidencia rechazada",
        )
        raise

    _schedule_file_deletion(stored_files, removal_warnings)
    return removal_warnings
