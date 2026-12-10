"""Configuración de la aplicación ``audit``."""

from django.apps import AppConfig


class AuditConfig(AppConfig):
    """Conecta las señales de auditoría al arrancar la aplicación."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.audit"
    verbose_name = "Auditoría"

    def ready(self):
        from apps.audit import signals  # noqa: F401
