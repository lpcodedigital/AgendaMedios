"""Vistas de cuentas: inicio, administración de usuarios y cambios."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.audit.models import AuditEvent
from apps.audit.services import record_failure, record_success
from apps.core.dashboard import build_dashboard_context

from .forms import UserAccountForm
from .roles import EDITOR, ROLE_NAMES, get_user_role
from .services import (
    UserManagementError,
    create_managed_user,
    deactivate_user,
    reactivate_user,
    update_managed_user,
)

MANAGE_USERS_PERMISSION = "accounts.manage_users"


@login_required
def home(request):
    """Dashboard: primer tablero que se muestra tras iniciar sesión."""
    context = build_dashboard_context(request.user)
    context["role"] = get_user_role(request.user)
    return render(request, "accounts/dashboard.html", context)


def _require_manage_users(request, *, action, description, target_id=""):
    """Exige el permiso de administración y audita la denegación."""
    if request.user.has_perm(MANAGE_USERS_PERMISSION):
        return
    record_failure(
        action=action,
        module=AuditEvent.Module.ACCOUNTS,
        actor=request.user,
        target_type="user",
        target_id=str(target_id),
        description=description,
    )
    raise PermissionDenied


def _record_invalid_form(request, *, action, target_id=""):
    """Audita un formulario de administración rechazado."""
    record_failure(
        action=action,
        module=AuditEvent.Module.ACCOUNTS,
        actor=request.user,
        target_type="user",
        target_id=str(target_id),
        description="Datos de usuario inválidos",
    )


def _get_target_or_404(request, user_id, *, action):
    target_user = get_user_model().objects.filter(pk=user_id).first()
    if target_user is None:
        record_failure(
            action=action,
            module=AuditEvent.Module.ACCOUNTS,
            actor=request.user,
            target_type="user",
            target_id=str(user_id),
            description="Cuenta de usuario no encontrada",
        )
        raise Http404("Cuenta no encontrada.")
    return target_user


def _single_role(user):
    try:
        return get_user_role(user) or ""
    except ValueError:
        return ""


def _role_label(user):
    roles = [group.name for group in user.groups.all() if group.name in ROLE_NAMES]
    if not roles:
        return "Sin rol"
    if len(roles) == 1:
        return roles[0]
    return ", ".join(sorted(roles))


@login_required
@require_GET
def user_list(request):
    """Listado de cuentas para administradores."""
    _require_manage_users(
        request,
        action=AuditEvent.Action.VIEW_USERS,
        description="Acceso no autorizado al listado de usuarios",
    )

    users = (
        get_user_model()
        .objects.select_related("profile")
        .prefetch_related("groups")
        .order_by("username")
    )
    rows = [{"user": user, "role": _role_label(user)} for user in users]

    record_success(
        action=AuditEvent.Action.VIEW_USERS,
        module=AuditEvent.Module.ACCOUNTS,
        actor=request.user,
        target_type="user",
        target_id="",
        description="Consulta del listado de usuarios",
    )
    return render(request, "accounts/user_list.html", {"rows": rows})


@login_required
@require_GET
def user_detail(request, user_id):
    """Detalle de una cuenta para administradores."""
    _require_manage_users(
        request,
        action=AuditEvent.Action.VIEW_USERS,
        description="Acceso no autorizado al detalle de un usuario",
        target_id=user_id,
    )
    target_user = _get_target_or_404(request, user_id, action=AuditEvent.Action.VIEW_USERS)

    record_success(
        action=AuditEvent.Action.VIEW_USERS,
        module=AuditEvent.Module.ACCOUNTS,
        actor=request.user,
        target_type="user",
        target_id=str(target_user.pk),
        description="Consulta del detalle de un usuario",
    )
    return render(
        request,
        "accounts/user_detail.html",
        {"target_user": target_user, "role": _role_label(target_user)},
    )


@login_required
@require_http_methods(["GET", "POST"])
def user_create(request):
    """Alta de una cuenta con contraseña temporal y cambio obligatorio."""
    _require_manage_users(
        request,
        action=AuditEvent.Action.CREATE_USER,
        description="Acceso no autorizado al alta de usuarios",
    )

    if request.method == "POST":
        form = UserAccountForm(request.POST)
        if form.is_valid():
            try:
                target_user, temporary_password = create_managed_user(
                    actor=request.user,
                    username=form.cleaned_data["username"],
                    role=form.cleaned_data["role"],
                )
            except UserManagementError as exc:
                form.add_error(None, str(exc))
            else:
                return _render_temporary_password(
                    request,
                    target_user,
                    temporary_password,
                    is_creation=True,
                )
        else:
            _record_invalid_form(request, action=AuditEvent.Action.CREATE_USER)
    else:
        form = UserAccountForm(initial={"role": EDITOR})

    return render(
        request,
        "accounts/user_form.html",
        {"form": form, "mode": "create", "target_user": None},
    )


@login_required
@require_http_methods(["GET", "POST"])
def user_edit(request, user_id):
    """Edición del nombre y del rol único de una cuenta."""
    _require_manage_users(
        request,
        action=AuditEvent.Action.UPDATE_USER,
        description="Acceso no autorizado a la edición de usuarios",
        target_id=user_id,
    )
    target_user = _get_target_or_404(request, user_id, action=AuditEvent.Action.UPDATE_USER)

    if request.method == "POST":
        form = UserAccountForm(request.POST, instance=target_user)
        if form.is_valid():
            try:
                update_managed_user(
                    actor=request.user,
                    target_user=target_user,
                    username=form.cleaned_data["username"],
                    role=form.cleaned_data["role"],
                )
            except UserManagementError as exc:
                form.add_error(None, str(exc))
            else:
                messages.success(request, "Cuenta actualizada correctamente.")
                return redirect("accounts:user_detail", user_id=target_user.pk)
        else:
            _record_invalid_form(
                request,
                action=AuditEvent.Action.UPDATE_USER,
                target_id=target_user.pk,
            )
    else:
        form = UserAccountForm(
            instance=target_user,
            initial={"role": _single_role(target_user)},
        )

    return render(
        request,
        "accounts/user_form.html",
        {"form": form, "mode": "edit", "target_user": target_user},
    )


@login_required
@require_POST
def user_deactivate(request, user_id):
    """Desactiva una cuenta; solo acepta POST."""
    _require_manage_users(
        request,
        action=AuditEvent.Action.DEACTIVATE_USER,
        description="Acceso no autorizado a la desactivación de usuarios",
        target_id=user_id,
    )
    target_user = _get_target_or_404(request, user_id, action=AuditEvent.Action.DEACTIVATE_USER)

    try:
        deactivate_user(actor=request.user, target_user=target_user)
    except UserManagementError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Cuenta desactivada correctamente.")

    return redirect("accounts:user_detail", user_id=target_user.pk)


@login_required
@require_POST
def user_reactivate(request, user_id):
    """Reactiva una cuenta; solo acepta POST."""
    _require_manage_users(
        request,
        action=AuditEvent.Action.REACTIVATE_USER,
        description="Acceso no autorizado a la reactivación de usuarios",
        target_id=user_id,
    )
    target_user = _get_target_or_404(request, user_id, action=AuditEvent.Action.REACTIVATE_USER)

    try:
        reactivate_user(actor=request.user, target_user=target_user)
    except UserManagementError as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, "Cuenta reactivada correctamente.")

    return redirect("accounts:user_detail", user_id=target_user.pk)


def _render_temporary_password(request, target_user, temporary_password, *, is_creation=False):
    """Renderiza la temporal una única vez, sin cachear ni almacenarla."""
    response = render(
        request,
        "accounts/password_reset_temporary.html",
        {
            "target_user": target_user,
            "temporary_password": temporary_password,
            "is_creation": is_creation,
        },
    )
    response["Cache-Control"] = "no-store"
    response["Pragma"] = "no-cache"
    return response
