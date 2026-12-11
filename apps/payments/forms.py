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

from .files import validate_evidence_files
from .models import Payment
from .services import (
    EDITABLE_FIELDS,
    create_payment,
    update_payment,
)

NOTES_MAX_LENGTH = 2000
EVIDENCE_ACCEPT = ".jpg,.jpeg,.png,.pdf"
DIRECTORY_EMPTY_LABEL = "Seleccione un destinatario"


def _directory_entry_choices():
    """Agrupa los destinatarios por tipo y arma una etiqueta legible.

    El valor de cada opción sigue siendo la clave primaria del registro, por lo
    que la validación del ``ModelChoiceField`` no cambia. La búsqueda local se
    resuelve en el navegador filtrando estas mismas opciones.
    """
    choices = [("", DIRECTORY_EMPTY_LABEL)]
    groups = {}
    entries = DirectoryEntry.objects.order_by("kind", "name", "folio")
    for entry in entries:
        label = f"{entry.folio} · {entry.name}"
        if entry.medium:
            label = f"{label} ({entry.medium})"
        groups.setdefault(entry.get_kind_display(), []).append((entry.pk, label))
    choices.extend((group, options) for group, options in groups.items())
    return choices


class MultipleFileInput(forms.ClearableFileInput):
    """Widget de selección múltiple de archivos."""

    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """Campo que valida una lista de archivos y la devuelve como lista."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault(
            "widget",
            MultipleFileInput(
                attrs={
                    "class": "form-control",
                    "accept": EVIDENCE_ACCEPT,
                    "multiple": True,
                }
            ),
        )
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single_file_clean = super().clean
        if isinstance(data, (list, tuple)):
            files = [single_file_clean(item, initial) for item in data]
        else:
            files = [single_file_clean(data, initial)]
        return [item for item in files if item is not None]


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
            entry_field = self.fields["directory_entry"]
            entry_field.queryset = DirectoryEntry.objects.all()
            # Las opciones se evalúan solo al renderizar, no al construir el
            # formulario. Así un formulario inválido puede validarse sin tocar
            # la base de datos y la búsqueda sigue agrupada por tipo.
            entry_field.choices = _directory_entry_choices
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


class PaymentWithEvidenceForm(PaymentForm):
    """Formulario de alta/edición que agrega la gestión de evidencias.

    Se mantiene separado de ``PaymentForm`` para conservar el contrato del
    formulario base ya probado. La validación de archivos se repite en los
    servicios, que son la frontera de confianza real.
    """

    evidence_files = MultipleFileField(
        required=False,
        label="Evidencias",
        help_text="Hasta 10 archivos JPG, PNG o PDF de máximo 15 MB cada uno.",
    )
    remove_evidence_ids = forms.MultipleChoiceField(
        required=False,
        label="Eliminar evidencias existentes",
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        choices = []
        if self.instance.pk is not None:
            choices = [
                (str(evidence.pk), evidence.original_name)
                for evidence in self.instance.evidence_files.all()
            ]
        self.fields["remove_evidence_ids"].choices = choices

    def clean(self):
        cleaned_data = super().clean()
        uploads = cleaned_data.get("evidence_files") or []
        remove_ids = cleaned_data.get("remove_evidence_ids") or []
        existing_count = self.instance.evidence_files.count() if self.instance.pk else 0
        remaining = max(existing_count - len(remove_ids), 0)

        try:
            validate_evidence_files(uploads, existing_count=remaining)
        except ValidationError as error:
            messages = getattr(error, "message_dict", {}).get("evidence_files") or error.messages
            for message in messages:
                self.add_error("evidence_files", message)
        return cleaned_data


def _editable_data(form):
    return {field: form.cleaned_data.get(field) for field in EDITABLE_FIELDS}


def _evidence_data(form):
    data = {}
    if "evidence_files" in form.cleaned_data:
        data["evidence_files"] = form.cleaned_data.get("evidence_files") or []
    if "remove_evidence_ids" in form.cleaned_data:
        data["remove_evidence_ids"] = form.cleaned_data.get("remove_evidence_ids") or []
    return data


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
            **_evidence_data(form),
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
            data={**_editable_data(form), **_evidence_data(form)},
            confirm_duplicate=confirm_duplicate,
        )

    form.instance = payment
    return payment
