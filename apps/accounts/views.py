"""Vistas de cuentas: inicio autenticado y cambio obligatorio coordinado."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .roles import get_user_role


@login_required
def home(request):
    """Página mínima autenticada, sin datos de negocio."""
    return render(request, "accounts/home.html", {"role": get_user_role(request.user)})


@login_required
def password_change_required(request):
    """Pantalla provisional de cambio obligatorio; T04 la sustituye.

    Mantiene disponible el destino al que redirige el middleware para que la
    obligación de cambio sea coherente antes de implementar el flujo real.
    """
    return render(
        request,
        "accounts/home.html",
        {"force_password_change": True, "role": get_user_role(request.user)},
    )
