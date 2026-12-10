"""Vistas de consulta de auditoría, exclusivas de administradores."""

from datetime import date

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from .models import AuditEvent
from .services import filter_events, record_audit_access, record_failure

VIEW_AUDIT_PERMISSION = "audit.view_audit"


def _require_view_audit(request, *, description, target_id=""):
    """Exige ``audit.view_audit`` y audita la denegación."""
    if request.user.has_perm(VIEW_AUDIT_PERMISSION):
        return
    record_failure(
        action=AuditEvent.Action.VIEW_AUDIT,
        module=AuditEvent.Module.AUDIT,
        actor=request.user,
        target_type="audit_event",
        target_id=str(target_id),
        description=description,
    )
    raise PermissionDenied


def _parse_date(value):
    """Convierte una fecha ISO en ``date`` o devuelve ``None`` si no es válida."""
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except TypeError, ValueError:
        return None


def _choice(value, choices):
    """Devuelve el valor solo si pertenece a las opciones controladas."""
    if value in choices.values:
        return value
    return ""


def _filters_from_request(request):
    """Normaliza los filtros simples de la consulta de auditoría."""
    return {
        "date_from": (request.GET.get("date_from") or "").strip(),
        "date_to": (request.GET.get("date_to") or "").strip(),
        "actor": (request.GET.get("actor") or "").strip(),
        "action": _choice(request.GET.get("action"), AuditEvent.Action),
        "module": _choice(request.GET.get("module"), AuditEvent.Module),
        "result": _choice(request.GET.get("result"), AuditEvent.Result),
    }


@login_required
@require_GET
def event_list(request):
    """Listado de auditoría con filtros simples y registro de la consulta."""
    _require_view_audit(
        request,
        description="Acceso no autorizado al listado de auditoría",
    )
    filters = _filters_from_request(request)
    events = list(
        filter_events(
            date_from=_parse_date(filters["date_from"]),
            date_to=_parse_date(filters["date_to"]),
            actor=filters["actor"],
            action=filters["action"],
            module=filters["module"],
            result=filters["result"],
        )
    )
    record_audit_access(
        actor=request.user,
        description="Consulta del listado de auditoría",
        target_type="audit_event",
    )
    return render(
        request,
        "audit/event_list.html",
        {
            "events": events,
            "filters": filters,
            "action_choices": AuditEvent.Action.choices,
            "module_choices": AuditEvent.Module.choices,
            "result_choices": AuditEvent.Result.choices,
        },
    )


@login_required
@require_GET
def event_detail(request, event_id):
    """Detalle de solo lectura de un evento de auditoría."""
    _require_view_audit(
        request,
        description="Acceso no autorizado al detalle de auditoría",
        target_id=event_id,
    )
    event = AuditEvent.objects.select_related("actor").filter(pk=event_id).first()
    if event is None:
        record_failure(
            action=AuditEvent.Action.VIEW_AUDIT,
            module=AuditEvent.Module.AUDIT,
            actor=request.user,
            target_type="audit_event",
            target_id=str(event_id),
            description="Evento de auditoría no encontrado",
        )
        raise Http404("Evento no encontrado.")

    record_audit_access(
        actor=request.user,
        description="Consulta del detalle de auditoría",
        target_type="audit_event",
        target_id=str(event.pk),
    )
    return render(request, "audit/event_detail.html", {"event": event})
