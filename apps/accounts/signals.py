"""Señales de cuenta: fijan la versión de sesión al autenticarse."""

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .services import bind_session_to_user


@receiver(user_logged_in, dispatch_uid="accounts.bind_session_version")
def bind_session_version(sender, request, user, **kwargs):
    """Sincroniza la sesión con la versión vigente del perfil.

    Las señales pueden emitirse sin una petición con sesión (por ejemplo, en
    pruebas de bajo nivel); en ese caso no hay nada que fijar.
    """
    session = getattr(request, "session", None)
    if session is None:
        return
    bind_session_to_user(request, user)
