"""Formularios de autenticación con mensajes que no revelan cuentas."""

from django.contrib.auth.forms import AuthenticationForm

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
