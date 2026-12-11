"""Modelo append-only de auditoría."""

from django.conf import settings
from django.db import models


class AuditEventImmutableError(Exception):
    """Se lanza al intentar modificar o eliminar un evento de auditoría."""


class AuditEventQuerySet(models.QuerySet):
    """Bloquea mutaciones masivas sobre eventos de auditoría."""

    def update(self, **kwargs):
        raise AuditEventImmutableError("Los eventos de auditoría son inmutables.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise AuditEventImmutableError("Los eventos de auditoría son inmutables.")

    def delete(self):
        raise AuditEventImmutableError("Los eventos de auditoría no se eliminan.")


class AuditEvent(models.Model):
    """Registro inmutable de una acción relevante para la seguridad."""

    class Action(models.TextChoices):
        LOGIN = "LOGIN", "Inicio de sesión"
        LOGOUT = "LOGOUT", "Cierre de sesión"
        CREATE_USER = "CREATE_USER", "Creación de usuario"
        UPDATE_USER = "UPDATE_USER", "Edición de usuario"
        CHANGE_ROLE = "CHANGE_ROLE", "Cambio de rol"
        DEACTIVATE_USER = "DEACTIVATE_USER", "Desactivación de usuario"
        REACTIVATE_USER = "REACTIVATE_USER", "Reactivación de usuario"
        CHANGE_PASSWORD = "CHANGE_PASSWORD", "Cambio de contraseña"
        RESET_PASSWORD = "RESET_PASSWORD", "Restablecimiento de contraseña"
        VIEW_USERS = "VIEW_USERS", "Consulta de usuarios"
        VIEW_AUDIT = "VIEW_AUDIT", "Consulta de auditoría"
        CREATE_DIRECTORY = "CREATE_DIRECTORY", "Alta en Directorio"
        UPDATE_DIRECTORY = "UPDATE_DIRECTORY", "Edición en Directorio"
        DELETE_DIRECTORY = "DELETE_DIRECTORY", "Eliminación en Directorio"
        VIEW_DIRECTORY = "VIEW_DIRECTORY", "Consulta de Directorio"
        CREATE_PAYMENT = "CREATE_PAYMENT", "Alta de pago"
        UPDATE_PAYMENT = "UPDATE_PAYMENT", "Edición de pago"
        DELETE_PAYMENT = "DELETE_PAYMENT", "Eliminación de pago"
        VIEW_PAYMENT = "VIEW_PAYMENT", "Consulta de pago"
        DOWNLOAD_PAYMENT_EVIDENCE = (
            "DOWNLOAD_PAYMENT_EVIDENCE",
            "Descarga de evidencia de pago",
        )

    class Module(models.TextChoices):
        AUTHENTICATION = "AUTHENTICATION", "Autenticación"
        ACCOUNTS = "ACCOUNTS", "Usuarios"
        AUDIT = "AUDIT", "Auditoría"
        DIRECTORY = "DIRECTORY", "Directorio"
        PAYMENTS = "PAYMENTS", "Pagos"

    class Result(models.TextChoices):
        SUCCESS = "SUCCESS", "Éxito"
        FAILURE = "FAILURE", "Fallo"

    occurred_at = models.DateTimeField(auto_now_add=True, verbose_name="ocurrido el")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="audit_events",
        verbose_name="actor",
    )
    action = models.CharField(max_length=32, choices=Action.choices, verbose_name="acción")
    module = models.CharField(max_length=32, choices=Module.choices, verbose_name="módulo")
    result = models.CharField(max_length=16, choices=Result.choices, verbose_name="resultado")
    target_type = models.CharField(max_length=64, blank=True, verbose_name="tipo de objetivo")
    target_id = models.CharField(max_length=64, blank=True, verbose_name="identificador")
    description = models.CharField(max_length=255, blank=True, verbose_name="descripción")

    objects = AuditEventQuerySet.as_manager()

    class Meta:
        verbose_name = "evento de auditoría"
        verbose_name_plural = "eventos de auditoría"
        ordering = ["-occurred_at", "-id"]
        permissions = [("view_audit", "Puede consultar la auditoría")]
        indexes = [
            models.Index(fields=["-occurred_at"], name="audit_event_occurred_idx"),
            models.Index(fields=["actor"], name="audit_event_actor_idx"),
            models.Index(fields=["action"], name="audit_event_action_idx"),
            models.Index(fields=["module"], name="audit_event_module_idx"),
        ]

    def save(self, *args, **kwargs):
        """Solo permite la inserción inicial; nunca actualizaciones."""
        if not self._state.adding or self.pk is not None:
            raise AuditEventImmutableError("Los eventos de auditoría son inmutables.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        """Impide eliminar eventos desde la aplicación."""
        raise AuditEventImmutableError("Los eventos de auditoría no se eliminan.")

    def __str__(self):
        return f"{self.action} {self.module} ({self.result})"
