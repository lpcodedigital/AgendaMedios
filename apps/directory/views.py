"""Vistas de consulta del Directorio: listado, búsqueda, filtros y detalle.

Todas las rutas exigen autenticación y el permiso de consulta. Las
denegaciones se resuelven en servidor, responden 403 y quedan auditadas como
fallos. Cada consulta genera exactamente un evento ``VIEW_DIRECTORY`` sin
bucles y sin datos sensibles.
"""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.audit.models import AuditEvent
from apps.audit.services import record_failure, record_success

from .models import Municipality
from .selectors import filter_entries, get_entry_detail, paginate_entries

VIEW_PERMISSION = "directory.view_directoryentry"


def _require_view(request, *, description, target_id=""):
    """Exige ``directory.view_directoryentry`` y audita la denegación."""
    if request.user.has_perm(VIEW_PERMISSION):
        return
    record_failure(
        action=AuditEvent.Action.VIEW_DIRECTORY,
        module=AuditEvent.Module.DIRECTORY,
        actor=request.user,
        target_type="directory_entry",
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
        "municipality": (request.GET.get("municipality") or "").strip(),
        "responsible": (request.GET.get("responsible") or "").strip(),
        "medium_type": (request.GET.get("medium_type") or "").strip(),
        "folio": (request.GET.get("folio") or "").strip(),
    }


def _query_string_without_page(request):
    """Conserva los filtros al paginar, excluyendo el número de página."""
    params = request.GET.copy()
    params.pop("page", None)
    return params.urlencode()


@login_required
@require_GET
def entry_list(request):
    """Listado con búsqueda general, filtros combinables y paginación."""
    _require_view(
        request,
        description="Acceso no autorizado al listado de Directorio",
    )
    filters = _filters_from_request(request)
    entries = filter_entries(**filters)
    page_obj = paginate_entries(entries, request.GET.get("page"))

    record_success(
        action=AuditEvent.Action.VIEW_DIRECTORY,
        module=AuditEvent.Module.DIRECTORY,
        actor=request.user,
        target_type="directory_entry",
        description="Consulta del listado de Directorio",
    )
    return render(
        request,
        "directory/list.html",
        {
            "page_obj": page_obj,
            "filters": filters,
            "municipalities": Municipality.objects.all(),
            "query_string": _query_string_without_page(request),
        },
    )


@login_required
@require_GET
def entry_detail(request, entry_id):
    """Detalle de un registro con contactos, cuentas y trazabilidad."""
    _require_view(
        request,
        description="Acceso no autorizado al detalle de Directorio",
        target_id=entry_id,
    )
    entry = get_entry_detail(entry_id)
    if entry is None:
        record_failure(
            action=AuditEvent.Action.VIEW_DIRECTORY,
            module=AuditEvent.Module.DIRECTORY,
            actor=request.user,
            target_type="directory_entry",
            target_id=str(entry_id),
            description="Registro de Directorio no encontrado",
        )
        raise Http404("Registro no encontrado.")

    record_success(
        action=AuditEvent.Action.VIEW_DIRECTORY,
        module=AuditEvent.Module.DIRECTORY,
        actor=request.user,
        target_type="directory_entry",
        target_id=entry.folio or "",
        description="Consulta del detalle de Directorio",
    )
    return render(request, "directory/detail.html", {"entry": entry})
