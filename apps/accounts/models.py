"""Modelos de cuentas: perfil técnico asociado al usuario nativo."""

from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class UserProfile(models.Model):
    """Datos técnicos que complementan al usuario nativo de Django.

    El rol no se guarda aquí: se deduce de la pertenencia a uno de los grupos
    definidos en ``apps.accounts.roles``.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    must_change_password = models.BooleanField(
        default=False,
        help_text="Exige cambiar la contraseña antes de operar.",
    )
    session_version = models.PositiveIntegerField(
        default=0,
        help_text="Versión de sesión usada para invalidar sesiones previas.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="created_profiles",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="updated_profiles",
    )
    deactivated_at = models.DateTimeField(null=True, blank=True)
    deactivated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="deactivated_profiles",
    )

    class Meta:
        verbose_name = "perfil de usuario"
        verbose_name_plural = "perfiles de usuario"
        permissions = [("manage_users", "Puede administrar usuarios")]

    def __str__(self):
        return f"Perfil de {self.user.get_username()}"


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_profile(sender, instance, created, **kwargs):
    """Garantiza que todo usuario tenga un perfil asociado."""
    if created:
        UserProfile.objects.get_or_create(user=instance)
