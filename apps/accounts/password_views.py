"""Vistas de contraseñas: cambio propio y restablecimiento administrativo."""

from django.contrib import messages
from django.contrib.auth import get_user_model, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST

from apps.audit.models import AuditEvent
from apps.audit.services import record_failure, record_success

from .password_forms import StyledPasswordChangeForm
from .password_services import PasswordResetError, reset_user_password
from .services import get_profile


def _record_password_change_failure(user):
    """Audita un cambio rechazado sin incluir valores de contraseña."""
    record_failure(
        action=AuditEvent.Action.CHANGE_PASSWORD,
        module=AuditEvent.Module.ACCOUNTS,
        actor=user,
        target_type="user",
        target_id=str(user.pk),
        description="Cambio de contraseña rechazado",
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def password_change(request):
    """Permite al usuario autenticado cambiar su propia contraseña."""
    profile = get_profile(request.user)

    if request.method == "POST":
        form = StyledPasswordChangeForm(user=request.user, data=request.POST)
        if form.is_valid():
            form.save()
            update_session_auth_hash(request, form.user)

            profile.must_change_password = False
            profile.updated_by = request.user
            profile.save(update_fields=["must_change_password", "updated_by", "updated_at"])

            record_success(
                action=AuditEvent.Action.CHANGE_PASSWORD,
                module=AuditEvent.Module.ACCOUNTS,
                actor=request.user,
                target_type="user",
                target_id=str(request.user.pk),
                description="Cambio de contraseña propio",
            )
            messages.success(request, "Contraseña actualizada correctamente.")
            return redirect("accounts:home")

        _record_password_change_failure(request.user)
    else:
        form = StyledPasswordChangeForm(user=request.user)

    return render(
        request,
        "accounts/password_change.html",
        {"form": form, "force_password_change": profile.must_change_password},
    )


@never_cache
@login_required
@require_POST
def password_reset(request, user_id):
    """Restablece una contraseña y muestra la temporal una única vez."""
    target_id = str(user_id)

    if not request.user.has_perm("accounts.manage_users"):
        record_failure(
            action=AuditEvent.Action.RESET_PASSWORD,
            module=AuditEvent.Module.ACCOUNTS,
            actor=request.user,
            target_type="user",
            target_id=target_id,
            description="Intento no autorizado de restablecer contraseña",
        )
        raise PermissionDenied

    target_user = get_user_model().objects.filter(pk=user_id).first()
    if target_user is None:
        record_failure(
            action=AuditEvent.Action.RESET_PASSWORD,
            module=AuditEvent.Module.ACCOUNTS,
            actor=request.user,
            target_type="user",
            target_id=target_id,
            description="Restablecimiento sobre una cuenta inexistente",
        )
        raise Http404("Cuenta no encontrada.")

    try:
        temporary_password = reset_user_password(target_user=target_user, actor=request.user)
    except PasswordResetError as exc:
        record_failure(
            action=AuditEvent.Action.RESET_PASSWORD,
            module=AuditEvent.Module.ACCOUNTS,
            actor=request.user,
            target_type="user",
            target_id=target_id,
            description="Restablecimiento de contraseña rechazado",
        )
        messages.error(request, str(exc))
        return redirect("accounts:home")

    response = render(
        request,
        "accounts/password_reset_temporary.html",
        {
            "target_user": target_user,
            "temporary_password": temporary_password,
        },
    )
    response["Cache-Control"] = "no-store"
    response["Pragma"] = "no-cache"
    return response
