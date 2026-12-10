"""Modelos del Directorio: municipios, registros, contactos y cuentas."""

from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models


class Municipality(models.Model):
    """Municipio de Yucatán con su clave INEGI de cinco dígitos."""

    code = models.CharField(
        max_length=5,
        unique=True,
        validators=[
            RegexValidator(
                r"^\d{5}$",
                "La clave municipal debe tener exactamente cinco dígitos.",
            )
        ],
        verbose_name="clave INEGI",
    )
    name = models.CharField(max_length=120, unique=True, verbose_name="nombre")

    class Meta:
        verbose_name = "municipio"
        verbose_name_plural = "municipios"
        ordering = ["name"]

    def __str__(self):
        return f"{self.code} — {self.name}"


class DirectoryEntry(models.Model):
    """Registro de un reportero o medio dentro del Directorio."""

    class Kind(models.TextChoices):
        REPORTERO = "REPORTERO", "Reportero"
        MEDIO = "MEDIO", "Medio"

    folio = models.CharField(
        max_length=16,
        unique=True,
        null=True,
        blank=True,
        editable=False,
        verbose_name="folio",
    )
    kind = models.CharField(max_length=16, choices=Kind.choices, verbose_name="tipo de registro")
    name = models.CharField(max_length=200, verbose_name="nombre")
    medium = models.CharField(max_length=200, blank=True, verbose_name="medio")
    medium_type = models.CharField(max_length=100, blank=True, verbose_name="tipo de medio")
    responsible = models.CharField(max_length=200, blank=True, verbose_name="responsable")
    municipality = models.ForeignKey(
        Municipality,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="entries",
        verbose_name="municipio",
    )
    locality = models.CharField(max_length=120, blank=True, verbose_name="localidad")
    agreed_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0"))],
        verbose_name="cantidad acordada",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="fecha de alta")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="última actualización")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_directory_entries",
        editable=False,
        verbose_name="creado por",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_directory_entries",
        editable=False,
        verbose_name="actualizado por",
    )

    class Meta:
        verbose_name = "registro de directorio"
        verbose_name_plural = "registros de directorio"
        ordering = ["name", "folio"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(agreed_amount__gte=0) | models.Q(agreed_amount__isnull=True),
                name="directory_amount_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["kind"], name="directory_entry_kind_idx"),
            models.Index(fields=["name"], name="directory_entry_name_idx"),
        ]

    def save(self, *args, **kwargs):
        """Impide modificar un folio ya asignado."""
        if not self._state.adding:
            current = type(self).objects.filter(pk=self.pk).values_list("folio", flat=True).first()
            if current is not None and self.folio != current:
                raise ValidationError({"folio": "El folio no puede modificarse."})
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.folio or 'sin folio'} — {self.name}"


class DirectoryContact(models.Model):
    """Teléfono o correo asociado a un registro del Directorio."""

    class Kind(models.TextChoices):
        PHONE = "PHONE", "Teléfono"
        EMAIL = "EMAIL", "Correo"

    entry = models.ForeignKey(
        DirectoryEntry,
        on_delete=models.CASCADE,
        related_name="contacts",
        verbose_name="registro",
    )
    kind = models.CharField(max_length=8, choices=Kind.choices, verbose_name="tipo")
    value = models.CharField(max_length=254, verbose_name="valor")

    class Meta:
        verbose_name = "contacto"
        verbose_name_plural = "contactos"
        ordering = ["id"]

    def __str__(self):
        return f"{self.get_kind_display()}: {self.value}"


class DirectoryBankAccount(models.Model):
    """Cuenta bancaria asociada a un registro del Directorio."""

    entry = models.ForeignKey(
        DirectoryEntry,
        on_delete=models.CASCADE,
        related_name="bank_accounts",
        verbose_name="registro",
    )
    card_number = models.CharField(max_length=32, blank=True, verbose_name="número de tarjeta")
    account_number = models.CharField(
        max_length=32,
        blank=True,
        verbose_name="número de cuenta",
    )
    key_number = models.CharField(max_length=32, blank=True, verbose_name="número de clave")
    bank_name = models.CharField(max_length=120, blank=True, verbose_name="institución bancaria")
    holder = models.CharField(max_length=120, blank=True, verbose_name="titular")

    class Meta:
        verbose_name = "cuenta bancaria"
        verbose_name_plural = "cuentas bancarias"
        ordering = ["id"]

    def __str__(self):
        return f"Cuenta de {self.holder or 'titular sin capturar'}"
