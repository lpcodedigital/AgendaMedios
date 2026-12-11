"""Vistas de Pagos: listado, detalle y descarga autenticada de evidencias.

Todas las rutas exigen autenticación y ``payments.view_payment``. Las
denegaciones se resuelven en servidor, responden 403 y quedan auditadas. Las
consultas generan exactamente un evento ``VIEW_PAYMENT`` y cada descarga de
evidencia genera un evento ``DOWNLOAD_PAYMENT_EVIDENCE`` de éxito o fallo. Los
archivos se sirven únicamente por estas vistas privadas, nunca por
``MEDIA_URL``.
"""

from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.audit.models import AuditEvent
from apps.audit.services import record_failure, record_success

from .models import PaymentEvidence
from .selectors import (
    filter_payments,
    get_payment_detail,
    get_payment_evidence,
    paginate_payments,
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
