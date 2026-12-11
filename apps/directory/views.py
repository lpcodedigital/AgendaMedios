"""Vistas del Directorio: consulta, alta y edición.

Todas las rutas exigen autenticación y el permiso correspondiente. Las
denegaciones se resuelven en servidor, responden 403 y quedan auditadas como
fallos. Las consultas generan exactamente un evento ``VIEW_DIRECTORY`` y las
escrituras delegan en los servicios transaccionales, que auditan el resultado
sin incluir datos sensibles.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from apps.audit.models import AuditEvent
from apps.audit.services import record_failure, record_success

from .forms import (
    DirectoryBankAccountFormSet,
    DirectoryContactFormSet,
    DirectoryEntryForm,
    save_entry_from_forms,
)
from .models import DirectoryEntry, Municipality
from .selectors import filter_entries, get_entry_detail, paginate_entries
from .services import (
    ADD_PERMISSION,
    CHANGE_PERMISSION,
    DELETE_PERMISSION,
    DirectoryDeletionBlocked,
    delete_entry,
)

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


def _require_write_permission(request, *, permission, action, description, target_id=""):
    """Exige el permiso de escritura y audita la denegación."""
    if request.user.has_perm(permission):
        return
    record_failure(
        action=action,
        module=AuditEvent.Module.DIRECTORY,
        actor=request.user,
        target_type="directory_entry",
        target_id=str(target_id),
        description=description,
    )
    raise PermissionDenied


def _record_invalid_form(request, *, action, target_id=""):
    """Audita un formulario de alta o edición rechazado."""
    record_failure(
        action=action,
        module=AuditEvent.Module.DIRECTORY,
        actor=request.user,
        target_type="directory_entry",
        target_id=str(target_id),
        description="Datos del formulario de Directorio inválidos",
    )


def _get_entry_or_404(request, entry_id, *, action):
    """Recupera el registro o audita el intento sobre un identificador inexistente."""
    entry = get_entry_detail(entry_id)
    if entry is None:
        record_failure(
            action=action,
            module=AuditEvent.Module.DIRECTORY,
            actor=request.user,
            target_type="directory_entry",
            target_id=str(entry_id),
            description="Registro de Directorio no encontrado",
        )
        raise Http404("Registro no encontrado.")
    return entry


def _forms_are_valid(form, contact_formset, bank_account_formset):
    """Valida los tres formularios y conserva todos los errores para la plantilla."""
    form_valid = form.is_valid()
    contacts_valid = contact_formset.is_valid()
    accounts_valid = bank_account_formset.is_valid()
    return form_valid and contacts_valid and accounts_valid


def _validation_message(error):
    """Extrae un mensaje legible de un ``ValidationError`` de servicio."""
    if hasattr(error, "message_dict"):
        messages = [message for values in error.message_dict.values() for message in values]
        if messages:
            return " ".join(messages)
    if error.messages:
        return " ".join(error.messages)
    return "No fue posible guardar el registro. Revise los datos."


def _bound_forms(request, entry):
    """Construye el formulario principal y ambos formsets con sus prefijos."""
    return (
        DirectoryEntryForm(request.POST, instance=entry),
        DirectoryContactFormSet(request.POST, instance=entry, prefix="contacts"),
        DirectoryBankAccountFormSet(request.POST, instance=entry, prefix="accounts"),
    )


def _empty_forms(entry):
    """Construye los formularios no enlazados para la consulta GET."""
    return (
        DirectoryEntryForm(instance=entry),
        DirectoryContactFormSet(instance=entry, prefix="contacts"),
        DirectoryBankAccountFormSet(instance=entry, prefix="accounts"),
    )


def _render_entry_form(
    request,
    *,
    mode,
    entry,
    form,
    contact_formset,
    bank_account_formset,
):
    """Renderiza el formulario compartido conservando errores y valores."""
    return render(
        request,
        "directory/form.html",
        {
            "mode": mode,
            "entry": entry,
            "form": form,
            "contact_formset": contact_formset,
            "bank_account_formset": bank_account_formset,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def entry_create(request):
    """Alta de un registro con sus contactos y cuentas en una transacción."""
    _require_write_permission(
        request,
        permission=ADD_PERMISSION,
        action=AuditEvent.Action.CREATE_DIRECTORY,
        description="Alta de Directorio denegada",
    )
    entry = DirectoryEntry()

    if request.method == "POST":
        form, contact_formset, bank_account_formset = _bound_forms(request, entry)
        if _forms_are_valid(form, contact_formset, bank_account_formset):
            try:
                saved = save_entry_from_forms(
                    actor=request.user,
                    form=form,
                    contact_formset=contact_formset,
                    bank_account_formset=bank_account_formset,
                )
            except ValidationError as error:
                # El servicio es la única capa que audita el fallo de validación
                # de escritura; aquí solo se refleja el error en el formulario.
                form.add_error(None, _validation_message(error))
            else:
                messages.success(request, "Registro creado correctamente.")
                return redirect("directory:detail", entry_id=saved.pk)
        else:
            _record_invalid_form(request, action=AuditEvent.Action.CREATE_DIRECTORY)
    else:
        form, contact_formset, bank_account_formset = _empty_forms(entry)

    return _render_entry_form(
        request,
        mode="create",
        entry=entry,
        form=form,
        contact_formset=contact_formset,
        bank_account_formset=bank_account_formset,
    )


@login_required
@require_http_methods(["GET", "POST"])
def entry_edit(request, entry_id):
    """Edición de un registro y de sus contactos y cuentas de forma atómica."""
    _require_write_permission(
        request,
        permission=CHANGE_PERMISSION,
        action=AuditEvent.Action.UPDATE_DIRECTORY,
        description="Edición de Directorio denegada",
        target_id=entry_id,
    )
    entry = _get_entry_or_404(request, entry_id, action=AuditEvent.Action.UPDATE_DIRECTORY)

    if request.method == "POST":
        form, contact_formset, bank_account_formset = _bound_forms(request, entry)
        if _forms_are_valid(form, contact_formset, bank_account_formset):
            try:
                saved = save_entry_from_forms(
                    actor=request.user,
                    form=form,
                    contact_formset=contact_formset,
                    bank_account_formset=bank_account_formset,
                )
            except ValidationError as error:
                # El servicio es la única capa que audita el fallo de validación
                # de escritura; aquí solo se refleja el error en el formulario.
                form.add_error(None, _validation_message(error))
            else:
                messages.success(request, "Registro actualizado correctamente.")
                return redirect("directory:detail", entry_id=saved.pk)
        else:
            _record_invalid_form(
                request,
                action=AuditEvent.Action.UPDATE_DIRECTORY,
                target_id=entry.folio or "",
            )
    else:
        form, contact_formset, bank_account_formset = _empty_forms(entry)

    return _render_entry_form(
        request,
        mode="edit",
        entry=entry,
        form=form,
        contact_formset=contact_formset,
        bank_account_formset=bank_account_formset,
    )


@login_required
@require_http_methods(["GET", "POST"])
def entry_delete(request, entry_id):
    """Confirmación GET y eliminación POST exclusiva de administradores.

    La confirmación no elimina nada: solo el POST invoca el servicio
    transaccional, que exige ``delete_directoryentry``, borra contactos y
    cuentas en cascada y conserva el folio en la auditoría. Si una relación
    protegida impide el borrado, el servicio devuelve un error de negocio.
    """
    _require_write_permission(
        request,
        permission=DELETE_PERMISSION,
        action=AuditEvent.Action.DELETE_DIRECTORY,
        description="Eliminación de Directorio denegada",
        target_id=entry_id,
    )
    entry = _get_entry_or_404(request, entry_id, action=AuditEvent.Action.DELETE_DIRECTORY)

    if request.method == "POST":
        try:
            delete_entry(actor=request.user, entry=entry)
        except DirectoryDeletionBlocked as error:
            messages.error(request, str(error))
            return render(request, "directory/delete_confirm.html", {"entry": entry})
        except ValidationError as error:
            messages.error(request, _validation_message(error))
            return render(request, "directory/delete_confirm.html", {"entry": entry})
        else:
            messages.success(request, "Registro eliminado correctamente.")
            return redirect("directory:list")

    return render(request, "directory/delete_confirm.html", {"entry": entry})
