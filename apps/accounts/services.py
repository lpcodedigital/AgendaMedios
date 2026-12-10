"""Servicios de cuenta compartidos por autenticación, sesiones y middleware."""

from .models import UserProfile

# Clave de sesión que fija la versión de cuenta al iniciar sesión.
SESSION_VERSION_KEY = "account_session_version"


def get_profile(user):
    """Devuelve el perfil del usuario, creándolo si la invariante faltara."""
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def bind_session_to_user(request, user):
    """Fija en la sesión la versión actual del perfil del usuario."""
    profile = get_profile(user)
    request.session[SESSION_VERSION_KEY] = profile.session_version
    return profile


def session_is_current(request, user, profile=None):
    """Indica si la sesión corresponde a la versión vigente de la cuenta."""
    profile = profile or get_profile(user)
    return request.session.get(SESSION_VERSION_KEY) == profile.session_version


def invalidate_user_sessions(user):
    """Incrementa la versión de sesión para expulsar sesiones anteriores."""
    profile = get_profile(user)
    profile.session_version += 1
    profile.save(update_fields=["session_version", "updated_at"])
    return profile.session_version
