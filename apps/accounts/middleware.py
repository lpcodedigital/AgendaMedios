"""Middleware de estado de cuenta y versión de sesión."""

from django.contrib.auth import SESSION_KEY, logout
from django.shortcuts import redirect
from django.urls import NoReverseMatch, reverse

from .services import get_profile, session_is_current

# Rutas permitidas incluso cuando se exige cambiar la contraseña.
_EXEMPT_URL_NAMES = (
    "accounts:login",
    "accounts:logout",
    "accounts:password_change",
    "health",
)


class AccountStateMiddleware:
    """Expulsa sesiones inválidas y exige el cambio de contraseña pendiente."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)

        if user is None or not user.is_authenticated:
            # Una sesión que ya no autentica (cuenta inactiva o eliminada)
            # conserva datos obsoletos; se descartan de forma explícita.
            if request.session.get(SESSION_KEY):
                logout(request)
            return self.get_response(request)

        profile = get_profile(user)
        if not user.is_active or not session_is_current(request, user, profile):
            logout(request)
            return redirect("accounts:login")

        if profile.must_change_password and not self._is_exempt(request.path_info):
            return redirect(reverse("accounts:password_change"))

        return self.get_response(request)

    @staticmethod
    def _is_exempt(path):
        """Comprueba si la ruta está exenta del cambio obligatorio."""
        for name in _EXEMPT_URL_NAMES:
            try:
                if path == reverse(name):
                    return True
            except NoReverseMatch:
                continue
        return False
