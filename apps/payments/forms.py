"""Formularios de alta y edición de Pagos.

El formulario nunca acepta el destinatario ni su snapshot como datos editables
en una edición. Los valores iniciales de periodo y fecha de depósito usan la
fecha local del proyecto. El guardado delega en los servicios transaccionales,
que comprueban permisos, validan, detectan duplicidad y auditan el resultado.
"""

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.directory.models import DirectoryEntry

from .models import Payment
from .services import (
    EDITABLE_FIELDS,
    create_payment,
    update_payment,
)

NOTES_MAX_LENGTH = 2000


class PaymentForm(forms.ModelForm):
    """Alta o edición de un pago según tenga instancia persistida."""

    notes = forms.CharField(
        required=False,
        max_length=NOTES_MAX_LENGTH,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        label="Notas",
    )
    confirm_duplicate = forms.BooleanField(
        required=False,
        widget=forms.HiddenInput,
        label="Confirmar pago duplicado",
    )

    class Meta:
        model = Payment
        fields = (
            "directory_entry",
            "amount",
            "period_year",
            "period_month",
            "deposit_date",
            "notes",
        )
        widgets = {
            "directory_entry": forms.Select(attrs={"class": "form-select"}),
            "amount": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0.01"}
            ),
            "period_year": forms.NumberInput(attrs={"class": "form-control", "min": "1"}),
            "period_month": forms.NumberInput(
                attrs={"class": "form-control", "min": "1", "max": "12"}
            ),
            "deposit_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()

        self.fields["period_year"].widget.attrs["max"] = today.year
        self.fields["deposit_date"].widget.attrs["max"] = today.isoformat()

        if self.instance.pk is None:
            self.fields["directory_entry"].queryset = DirectoryEntry.objects.all()
            self.fields["directory_entry"].empty_label = "Seleccione un destinatario"
            if not self.is_bound:
                self.initial.setdefault("period_year", today.year)
                self.initial.setdefault("period_month", today.month)
                self.initial.setdefault("deposit_date", today)
        else:
            # El destinatario y su snapshot son inmutables después del alta.
            # El campo se muestra deshabilitado y el servicio ignora cualquier
            # intento de sustituirlo desde el cliente.
            self.fields["directory_entry"].queryset = DirectoryEntry.objects.all()
            self.fields["directory_entry"].disabled = True

    def clean_amount(self):
        amount = self.cleaned_data.get("amount")
        if amount is not None and amount <= 0:
            raise forms.ValidationError("El monto debe ser mayor que cero.")
        return amount


def _editable_data(form):
    return {field: form.cleaned_data.get(field) for field in EDITABLE_FIELDS}


def save_payment_from_form(*, actor, form):
    """Valida y persiste el pago delegando en el servicio transaccional.

    Si el formulario no es válido se lanza ``ValidationError`` sin escribir.
    Una advertencia de duplicidad se propaga como ``DuplicatePaymentWarning``
    para que la vista la presente y permita confirmar o cancelar.
    """
    if not form.is_valid():
        raise ValidationError("El formulario de pago contiene errores.")

    confirm_duplicate = bool(form.cleaned_data.get("confirm_duplicate"))

    if form.instance.pk is None:
        data = {
            "directory_entry": form.cleaned_data.get("directory_entry"),
            **_editable_data(form),
        }
        payment = create_payment(
            actor=actor,
            data=data,
            confirm_duplicate=confirm_duplicate,
        )
    else:
        payment = update_payment(
            actor=actor,
            payment=form.instance,
            data=_editable_data(form),
            confirm_duplicate=confirm_duplicate,
        )

    form.instance = payment
    return payment
