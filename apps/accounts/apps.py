"""Configuración de la aplicación ``accounts``."""

from django.apps import AppConfig
from django.db.models.signals import post_migrate


class AccountsConfig(AppConfig):
    """Registra la sincronización de roles tras aplicar migraciones."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    verbose_name = "Cuentas"

    def ready(self):
        from apps.accounts import signals  # noqa: F401
        from apps.accounts.roles import sync_role_groups

        post_migrate.connect(
            sync_role_groups,
            sender=self,
            dispatch_uid="accounts.sync_role_groups",
        )
