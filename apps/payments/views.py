"""Vistas de Pagos: listado, detalle y descarga autenticada de evidencias.

Todas las rutas exigen autenticación y ``payments.view_payment``. Las
denegaciones se resuelven en servidor, responden 403 y quedan auditadas. Las
consultas generan exactamente un evento ``VIEW_PAYMENT`` y cada descarga de
evidencia genera un evento ``DOWNLOAD_PAYMENT_EVIDENCE`` de éxito o fallo. Los
archivos se sirven únicamente por estas vistas privadas, nunca por
``MEDIA_URL``.
"""

from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from apps.audit.models import AuditEvent
from apps.audit.services import record_failure, record_success

from .files import MAX_EVIDENCE_FILES, MAX_EVIDENCE_SIZE
from .forms import PaymentWithEvidenceForm, save_payment_from_form
from .models import Payment, PaymentEvidence
from .selectors import (
    filter_payments,
    get_payment_detail,
    get_payment_evidence,
    paginate_payments,
)
from .services import (
    ADD_PERMISSION,
    CHANGE_PERMISSION,
    DELETE_PERMISSION,
    DuplicatePaymentWarning,
    delete_payment,
)

VIEW_PERMISSION = "payments.view_payment"

MONTH_NAMES = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
MONTH_CHOICES = tuple(
    (number, f"{number:02d} — {name}") for number, name in enumerate(MONTH_NAMES, start=1)
)


def _require_view(request, *, description, target_id=""):
    """Exige ``payments.view_payment`` y audita la denegación."""
    if request.user.has_perm(VIEW_PERMISSION):
        return
    record_failure(
        action=AuditEvent.Action.VIEW_PAYMENT,
        module=AuditEvent.Module.PAYMENTS,
        actor=request.user,
        target_type="payment",
        target_id=str(target_id),
        description=description,
    )
    raise PermissionDenied


def _filters_from_request(request):
    """Normaliza la búsqueda general y los filtros opcionales del listado."""
    return {
        "q": (request.GET.get("q") or "").strip(),
        "name": (request.GET.get("name") or "").strip(),
        "medium": (request.GET.get("medium") or "").strip(),
        "period_year": (request.GET.get("period_year") or "").strip(),
        "period_month": (request.GET.get("period_month") or "").strip(),
        "deposit_date": (request.GET.get("deposit_date") or "").strip(),
        "created_by": (request.GET.get("created_by") or "").strip(),
    }


def _query_string_without_page(request):
    """Conserva los filtros al paginar, excluyendo el número de página."""
    params = request.GET.copy()
    params.pop("page", None)
    return params.urlencode()


def _require_write(request, *, permission, action, description, target_id=""):
    """Exige un permiso de escritura y audita la denegación en servidor."""
    if request.user.has_perm(permission):
        return
    record_failure(
        action=action,
        module=AuditEvent.Module.PAYMENTS,
        actor=request.user,
        target_type="payment",
        target_id=str(target_id),
        description=description,
    )
    raise PermissionDenied


def _record_invalid_form(request, *, action, target_id=""):
    """Audita un formulario de alta o edición rechazado.

    El servicio solo audita los fallos que ocurren después de un formulario
    válido; por eso este evento es el único registro de una validación de
    formulario fallida.
    """
    record_failure(
        action=action,
        module=AuditEvent.Module.PAYMENTS,
        actor=request.user,
        target_type="payment",
        target_id=str(target_id),
        description="Datos del formulario de pago inválidos",
    )


def _validation_message(error):
    """Extrae un mensaje legible de un ``ValidationError`` del servicio."""
    if hasattr(error, "message_dict"):
        messages_text = [message for values in error.message_dict.values() for message in values]
        if messages_text:
            return " ".join(messages_text)
    if error.messages:
        return " ".join(error.messages)
    return "No fue posible guardar el pago. Revise los datos."


def _render_payment_form(request, *, mode, form, payment=None, duplicate=None):
    """Renderiza el formulario compartido conservando errores y advertencias."""
    return render(
        request,
        "payments/form.html",
        {
            "mode": mode,
            "form": form,
            "payment": payment,
            "duplicate": duplicate,
            "today": timezone.localdate(),
            "max_evidence_files": MAX_EVIDENCE_FILES,
            "max_evidence_size_mb": MAX_EVIDENCE_SIZE // (1024 * 1024),
        },
    )


def _get_payment_or_404(request, payment_id, *, action):
    """Recupera el pago o audita el intento sobre un identificador inexistente."""
    payment = get_payment_detail(payment_id)
    if payment is None:
        record_failure(
            action=action,
            module=AuditEvent.Module.PAYMENTS,
            actor=request.user,
            target_type="payment",
            target_id=str(payment_id),
            description="Pago no encontrado",
        )
        raise Http404("Pago no encontrado.")
    return payment


@login_required
@require_GET
def payment_list(request):
    """Listado de pagos con snapshot, filtros combinables y paginación."""
    _require_view(
        request,
        description="Acceso no autorizado al listado de pagos",
    )
    filters = _filters_from_request(request)
    payments = filter_payments(**filters)
    page_obj = paginate_payments(payments, request.GET.get("page"))

    record_success(
        action=AuditEvent.Action.VIEW_PAYMENT,
        module=AuditEvent.Module.PAYMENTS,
        actor=request.user,
        target_type="payment",
        description="Consulta del listado de pagos",
    )
    return render(
        request,
        "payments/list.html",
        {
            "page_obj": page_obj,
            "filters": filters,
            "query_string": _query_string_without_page(request),
            "month_choices": MONTH_CHOICES,
        },
    )


@login_required
@require_GET
def payment_detail(request, payment_id):
    """Detalle de un pago con snapshot, datos, evidencias y trazabilidad."""
    _require_view(
        request,
        description="Acceso no autorizado al detalle de pago",
        target_id=payment_id,
    )
    payment = get_payment_detail(payment_id)
    if payment is None:
        record_failure(
            action=AuditEvent.Action.VIEW_PAYMENT,
            module=AuditEvent.Module.PAYMENTS,
            actor=request.user,
            target_type="payment",
            target_id=str(payment_id),
            description="Pago no encontrado",
        )
        raise Http404("Pago no encontrado.")

    record_success(
        action=AuditEvent.Action.VIEW_PAYMENT,
        module=AuditEvent.Module.PAYMENTS,
        actor=request.user,
        target_type="payment",
        target_id=str(payment.pk),
        description="Consulta del detalle de pago",
    )
    return render(request, "payments/detail.html", {"payment": payment})


@login_required
@require_http_methods(["GET", "POST"])
def payment_create(request):
    """Alta de un pago con snapshot y evidencias opcionales.

    El servicio es la única capa que audita el éxito y los fallos de escritura.
    La vista audita la denegación de permisos y un formulario inválido, y
    presenta la advertencia de duplicidad sin haber persistido nada.
    """
    action = AuditEvent.Action.CREATE_PAYMENT
    _require_write(
        request,
        permission=ADD_PERMISSION,
        action=action,
        description="Alta de pago denegada",
    )

    if request.method == "POST":
        form = PaymentWithEvidenceForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                payment = save_payment_from_form(actor=request.user, form=form)
            except DuplicatePaymentWarning as warning:
                messages.warning(request, str(warning))
                return _render_payment_form(
                    request,
                    mode="create",
                    form=form,
                    duplicate=warning.duplicate,
                )
            except ValidationError as error:
                # El servicio ya auditó este fallo; no se registra dos veces.
                form.add_error(None, _validation_message(error))
            else:
                messages.success(request, "Pago registrado correctamente.")
                return redirect("payments:detail", payment_id=payment.pk)
        else:
            _record_invalid_form(request, action=action)
    else:
        form = PaymentWithEvidenceForm()

    return _render_payment_form(request, mode="create", form=form)


@login_required
@require_http_methods(["GET", "POST"])
def payment_edit(request, payment_id):
    """Edición de monto, periodo, fecha, notas y evidencias de un pago.

    El destinatario y su snapshot son inmutables: la plantilla no permite
    cambiarlos y el servicio ignora cualquier intento. Una advertencia de
    duplicidad excluye el propio pago y no persiste nada hasta confirmar.
    """
    action = AuditEvent.Action.UPDATE_PAYMENT
    _require_write(
        request,
        permission=CHANGE_PERMISSION,
        action=action,
        description="Edición de pago denegada",
        target_id=payment_id,
    )
    payment = _get_payment_or_404(request, payment_id, action=action)

    if request.method == "POST":
        form = PaymentWithEvidenceForm(request.POST, request.FILES, instance=payment)
        if form.is_valid():
            try:
                saved = save_payment_from_form(actor=request.user, form=form)
            except DuplicatePaymentWarning as warning:
                messages.warning(request, str(warning))
                return _render_payment_form(
                    request,
                    mode="edit",
                    form=form,
                    payment=payment,
                    duplicate=warning.duplicate,
                )
            except ValidationError as error:
                # El servicio ya auditó este fallo; no se registra dos veces.
                form.add_error(None, _validation_message(error))
            else:
                messages.success(request, "Pago actualizado correctamente.")
                return redirect("payments:detail", payment_id=saved.pk)
        else:
            _record_invalid_form(request, action=action, target_id=payment.pk)
    else:
        form = PaymentWithEvidenceForm(instance=payment)

    return _render_payment_form(
        request,
        mode="edit",
        form=form,
        payment=payment,
    )


@login_required
@require_http_methods(["GET", "POST"])
def payment_delete(request, payment_id):
    """Confirmación GET y eliminación POST exclusiva de administradores.

    La confirmación no elimina nada: solo el POST invoca el servicio
    transaccional, que exige ``delete_payment``, borra el pago y sus evidencias
    y conserva el evento de auditoría con el snapshot. Los fallos de borrado
    físico de archivos se informan como advertencia después de eliminar el pago.
    """
    action = AuditEvent.Action.DELETE_PAYMENT
    _require_write(
        request,
        permission=DELETE_PERMISSION,
        action=action,
        description="Eliminación de pago denegada",
        target_id=payment_id,
    )
    payment = _get_payment_or_404(request, payment_id, action=action)

    if request.method == "POST":
        try:
            warnings = delete_payment(actor=request.user, payment=payment)
        except Payment.DoesNotExist:
            raise Http404("Pago no encontrado.") from None
        messages.success(request, "Pago eliminado correctamente.")
        for warning in warnings:
            messages.warning(request, warning)
        return redirect("payments:list")

    return render(request, "payments/delete_confirm.html", {"payment": payment})


@login_required
@require_GET
def payment_evidence(request, evidence_id):
    """Entrega una evidencia autenticada y audita éxito o fallo.

    Las imágenes se muestran en línea y los PDF se descargan como adjunto. Se
    usa siempre el tipo canónico guardado al validar el archivo y se añade
    ``X-Content-Type-Options: nosniff``. Un archivo ausente responde 404 sin
    revelar rutas internas.
    """
    if not request.user.has_perm(VIEW_PERMISSION):
        record_failure(
            action=AuditEvent.Action.DOWNLOAD_PAYMENT_EVIDENCE,
            module=AuditEvent.Module.PAYMENTS,
            actor=request.user,
            target_type="payment_evidence",
            target_id=str(evidence_id),
            description="Descarga de evidencia de pago denegada",
        )
        raise PermissionDenied

    evidence = get_payment_evidence(evidence_id)
    if evidence is None:
        record_failure(
            action=AuditEvent.Action.DOWNLOAD_PAYMENT_EVIDENCE,
            module=AuditEvent.Module.PAYMENTS,
            actor=request.user,
            target_type="payment_evidence",
            target_id=str(evidence_id),
            description="Evidencia de pago no encontrada",
        )
        raise Http404("Evidencia no encontrada.")

    if not evidence.file or not evidence.file.name:
        record_failure(
            action=AuditEvent.Action.DOWNLOAD_PAYMENT_EVIDENCE,
            module=AuditEvent.Module.PAYMENTS,
            actor=request.user,
            target_type="payment_evidence",
            target_id=str(evidence.pk),
            description="Archivo de evidencia de pago no encontrado",
        )
        raise Http404("Evidencia no encontrada.")

    try:
        stored_file = evidence.file.storage.open(evidence.file.name, "rb")
    except FileNotFoundError, OSError, ValueError:
        record_failure(
            action=AuditEvent.Action.DOWNLOAD_PAYMENT_EVIDENCE,
            module=AuditEvent.Module.PAYMENTS,
            actor=request.user,
            target_type="payment_evidence",
            target_id=str(evidence.pk),
            description="Archivo de evidencia de pago no encontrado",
        )
        raise Http404("Evidencia no encontrada.") from None

    record_success(
        action=AuditEvent.Action.DOWNLOAD_PAYMENT_EVIDENCE,
        module=AuditEvent.Module.PAYMENTS,
        actor=request.user,
        target_type="payment_evidence",
        target_id=str(evidence.pk),
        description="Descarga de evidencia de pago",
    )

    is_pdf = evidence.content_type == PaymentEvidence.ContentType.PDF
    response = FileResponse(
        stored_file,
        as_attachment=is_pdf,
        filename=Path(evidence.original_name).name,
        content_type=evidence.content_type,
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response
