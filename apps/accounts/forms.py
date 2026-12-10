"""Formularios de autenticación y administración de usuarios."""

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm

from .roles import ROLE_NAMES

GENERIC_CREDENTIALS_ERROR = "Usuario o contraseña incorrectos."


class LoginForm(AuthenticationForm):
    """Formulario de acceso con un único error genérico de credenciales."""

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": GENERIC_CREDENTIALS_ERROR,
        "inactive": GENERIC_CREDENTIALS_ERROR,
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Usuario"
        self.fields["password"].label = "Contraseña"
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class UserAccountForm(forms.ModelForm):
    """Datos editables de una cuenta: nombre de usuario y rol único."""

    role = forms.ChoiceField(
        choices=[(role, role) for role in ROLE_NAMES],
        label="Rol",
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = get_user_model()
        fields = ("username",)
        labels = {"username": "Nombre de usuario"}
        widgets = {"username": forms.TextInput(attrs={"class": "form-control"})}

    def clean_username(self):
        return self.cleaned_data["username"].strip()

    def clean_role(self):
        role = self.cleaned_data["role"]
        if role not in ROLE_NAMES:
            raise forms.ValidationError("El rol seleccionado no es válido.")
        return role
