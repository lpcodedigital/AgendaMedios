"""Configuración de la aplicación ``payments``."""

from django.apps import AppConfig


class PaymentsConfig(AppConfig):
    """Registra la aplicación de pagos y sus evidencias."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.payments"
    verbose_name = "Pagos"
