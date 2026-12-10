"""Formularios y formsets del Directorio.

El formulario principal y los formsets de contactos y cuentas trabajan juntos:
``save_entry_from_forms`` extrae únicamente las filas con contenido y delega
en los servicios transaccionales, de modo que una validación fallida no deja
registros parciales.
"""

from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.forms import inlineformset_factory

from .models import (
    DirectoryBankAccount,
    DirectoryContact,
    DirectoryEntry,
    Municipality,
)
from .services import (
    ACCOUNT_FIELDS,
    CONTACT_FIELDS,
    ENTRY_FIELDS,
    create_entry,
    update_entry,
)


class DirectoryEntryForm(forms.ModelForm):
    """Datos generales editables de un registro del Directorio."""

    class Meta:
        model = DirectoryEntry
        fields = (
            "kind",
            "name",
            "medium",
            "medium_type",
            "responsible",
            "municipality",
            "locality",
            "agreed_amount",
        )
        widgets = {
            "kind": forms.Select(attrs={"class": "form-select"}),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "medium": forms.TextInput(attrs={"class": "form-control"}),
            "medium_type": forms.TextInput(attrs={"class": "form-control"}),
            "responsible": forms.TextInput(attrs={"class": "form-control"}),
            "municipality": forms.Select(attrs={"class": "form-select"}),
            "locality": forms.TextInput(attrs={"class": "form-control"}),
            "agreed_amount": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["municipality"].queryset = Municipality.objects.all()
        self.fields["municipality"].empty_label = "Sin municipio"

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not name:
            raise forms.ValidationError("El nombre es obligatorio.")
        return name

    def clean_agreed_amount(self):
        amount = self.cleaned_data.get("agreed_amount")
        if amount is not None and amount < 0:
            raise forms.ValidationError("La cantidad no puede ser negativa.")
        return amount


class DirectoryContactForm(forms.ModelForm):
    """Teléfono o correo de una fila del formset de contactos."""

    class Meta:
        model = DirectoryContact
        fields = CONTACT_FIELDS
        widgets = {
            "kind": forms.Select(attrs={"class": "form-select"}),
            "value": forms.TextInput(attrs={"class": "form-control"}),
        }

    def clean(self):
        cleaned_data = super().clean()
        kind = cleaned_data.get("kind")
        value = cleaned_data.get("value")
        if kind == DirectoryContact.Kind.EMAIL and value:
            try:
                validate_email(value)
            except ValidationError:
                self.add_error("value", "Ingrese un correo electrónico válido.")
        return cleaned_data


class DirectoryBankAccountForm(forms.ModelForm):
    """Cuenta bancaria de una fila del formset de cuentas."""

    class Meta:
        model = DirectoryBankAccount
        fields = ACCOUNT_FIELDS
        widgets = {
            field: forms.TextInput(attrs={"class": "form-control"}) for field in ACCOUNT_FIELDS
        }


DirectoryContactFormSet = inlineformset_factory(
    DirectoryEntry,
    DirectoryContact,
    form=DirectoryContactForm,
    fields=CONTACT_FIELDS,
    extra=2,
    can_delete=True,
)

DirectoryBankAccountFormSet = inlineformset_factory(
    DirectoryEntry,
    DirectoryBankAccount,
    form=DirectoryBankAccountForm,
    fields=ACCOUNT_FIELDS,
    extra=2,
    can_delete=True,
)


def _form_rows(formset):
    """Devuelve solo las filas válidas con algún contenido y sin borrar."""
    rows = []
    for form in formset.forms:
        cleaned_data = getattr(form, "cleaned_data", None)
        if not cleaned_data:
            continue
        if formset.can_delete and cleaned_data.get("DELETE"):
            continue
        row = {field: cleaned_data.get(field) for field in form._meta.fields}
        if any(value not in (None, "") for value in row.values()):
            rows.append(row)
    return rows


def save_entry_from_forms(*, actor, form, contact_formset, bank_account_formset):
    """Valida el conjunto completo y persiste registro y relaciones.

    Debe invocarse con formularios ya enlazados. Si cualquiera es inválido se
    lanza ``ValidationError`` y no se escribe nada.
    """
    if not (form.is_valid() and contact_formset.is_valid() and bank_account_formset.is_valid()):
        raise ValidationError("Los formularios del Directorio contienen errores.")

    data = {field: form.cleaned_data.get(field) for field in ENTRY_FIELDS}
    contacts = _form_rows(contact_formset)
    bank_accounts = _form_rows(bank_account_formset)

    if form.instance.pk is None:
        entry = create_entry(
            actor=actor,
            data=data,
            contacts=contacts,
            bank_accounts=bank_accounts,
        )
    else:
        entry = update_entry(
            actor=actor,
            entry=form.instance,
            data=data,
            contacts=contacts,
            bank_accounts=bank_accounts,
        )

    form.instance = entry
    return entry
