"""Modelos de pagos y sus evidencias digitales."""

import uuid
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.directory.models import DirectoryEntry

ALLOWED_EVIDENCE_EXTENSIONS = {"jpg", "jpeg", "png", "pdf"}


def payment_evidence_path(instance, filename):
    """Genera una ruta privada por año/mes con UUID y extensión controlada.

    El nombre original nunca se usa como ruta para evitar colisiones y rutas
    peligrosas. La extensión se deriva de una lista permitida; la validación
    del contenido real se realiza en la capa de servicios de evidencias.
    """
    suffix = Path(filename).suffix.lower().lstrip(".")
    extension = suffix if suffix in ALLOWED_EVIDENCE_EXTENSIONS else "bin"
    today = timezone.localdate()
    return f"payments/{today.year:04d}/{today.month:02d}/{uuid.uuid4().hex}.{extension}"


class Payment(models.Model):
    """Pago ya realizado con snapshot histórico del destinatario."""

    directory_entry = models.ForeignKey(
        DirectoryEntry,
        on_delete=models.PROTECT,
        related_name="payments",
        verbose_name="registro de directorio",
    )
    recipient_folio = models.CharField(max_length=16, verbose_name="folio histórico")
    recipient_name = models.CharField(max_length=200, verbose_name="nombre histórico")
    recipient_medium = models.CharField(
        max_length=200,
        blank=True,
        verbose_name="medio histórico",
    )
    recipient_kind = models.CharField(
        max_length=16,
        choices=DirectoryEntry.Kind.choices,
        verbose_name="tipo histórico",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
        verbose_name="monto",
    )
    period_year = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name="año del periodo",
    )
    period_month = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(12)],
        verbose_name="mes del periodo",
    )
    deposit_date = models.DateField(verbose_name="fecha de depósito")
    notes = models.TextField(blank=True, verbose_name="notas")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="fecha de alta")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="última actualización")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_payments",
        editable=False,
        verbose_name="creado por",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="updated_payments",
        editable=False,
        verbose_name="actualizado por",
    )

    class Meta:
        verbose_name = "pago"
        verbose_name_plural = "pagos"
        ordering = ["-deposit_date", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="payment_amount_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(period_month__gte=1) & models.Q(period_month__lte=12),
                name="payment_period_month_range",
            ),
        ]
        indexes = [
            models.Index(
                fields=["directory_entry", "period_year", "period_month"],
                name="payment_entry_period_idx",
            ),
            models.Index(
                fields=["period_year", "period_month"],
                name="payment_period_idx",
            ),
            models.Index(fields=["deposit_date"], name="payment_deposit_date_idx"),
            models.Index(fields=["recipient_name"], name="payment_recipient_name_idx"),
            models.Index(fields=["recipient_medium"], name="payment_recipient_medium_idx"),
        ]

    def clean(self):
        """Valida monto, periodo y fecha de depósito no futura."""
        super().clean()
        errors = {}

        if self.amount is not None and self.amount <= 0:
            errors["amount"] = "El monto debe ser mayor que cero."

        today = timezone.localdate()
        if (
            self.period_year is not None
            and self.period_month is not None
            and (self.period_year, self.period_month) > (today.year, today.month)
        ):
            errors["period_month"] = "El periodo no puede ser futuro."

        if self.deposit_date is not None and self.deposit_date > today:
            errors["deposit_date"] = "La fecha de depósito no puede ser futura."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """Impide modificar el destinatario, su snapshot y la creación."""
        if not self._state.adding:
            current = (
                type(self)
                .objects.filter(pk=self.pk)
                .values(
                    "directory_entry_id",
                    "recipient_folio",
                    "recipient_name",
                    "recipient_medium",
                    "recipient_kind",
                    "created_at",
                    "created_by_id",
                )
                .first()
            )
            if current is not None and (
                current["directory_entry_id"] != self.directory_entry_id
                or current["recipient_folio"] != self.recipient_folio
                or current["recipient_name"] != self.recipient_name
                or current["recipient_medium"] != self.recipient_medium
                or current["recipient_kind"] != self.recipient_kind
                or current["created_at"] != self.created_at
                or current["created_by_id"] != self.created_by_id
            ):
                raise ValidationError(
                    "El destinatario, su snapshot y los datos de creación son inmutables."
                )
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.recipient_folio} — {self.recipient_name} "
            f"({self.period_month:02d}/{self.period_year})"
        )


class PaymentEvidence(models.Model):
    """Archivo de evidencia asociado a un pago."""

    class ContentType(models.TextChoices):
        JPEG = "image/jpeg", "JPEG"
        PNG = "image/png", "PNG"
        PDF = "application/pdf", "PDF"

    payment = models.ForeignKey(
        Payment,
        on_delete=models.CASCADE,
        related_name="evidence_files",
        verbose_name="pago",
    )
    file = models.FileField(upload_to=payment_evidence_path, verbose_name="archivo")
    original_name = models.CharField(max_length=255, verbose_name="nombre original")
    content_type = models.CharField(
        max_length=64,
        choices=ContentType.choices,
        verbose_name="tipo de contenido",
    )
    size = models.PositiveIntegerField(verbose_name="tamaño en bytes")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="fecha de alta")

    class Meta:
        verbose_name = "evidencia de pago"
        verbose_name_plural = "evidencias de pago"
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(size__gt=0),
                name="payment_evidence_size_positive",
            ),
        ]

    def __str__(self):
        return f"Evidencia de pago {self.payment_id}: {self.original_name}"
