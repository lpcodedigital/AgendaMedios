"""Configuración de la aplicación ``directory``."""

from django.apps import AppConfig
from django.db.models.signals import post_migrate


class DirectoryConfig(AppConfig):
    """Carga el catálogo municipal y registra sus señales."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.directory"
    verbose_name = "Directorio"

    def ready(self):
        from apps.directory.geography import sync_municipalities

        post_migrate.connect(
            sync_municipalities,
            sender=self,
            dispatch_uid="directory.sync_municipalities",
        )
