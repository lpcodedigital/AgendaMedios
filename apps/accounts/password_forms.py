"""Formularios de contraseñas con presentación consistente."""

from django.contrib.auth.forms import PasswordChangeForm


class StyledPasswordChangeForm(PasswordChangeForm):
    """Cambio de contraseña propio usando los validadores nativos de Django."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        new_password1 = self.fields["new_password1"]
        self.fields["old_password"].label = "Contraseña actual"
        new_password1.label = "Nueva contraseña"
        self.fields["new_password2"].label = "Confirmar nueva contraseña"
        new_password1.help_text = "Mínimo 12 caracteres; evita claves numéricas o comunes."
        self.fields["new_password2"].help_text = "Repite la nueva contraseña."

        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")

        self.fields["old_password"].widget.attrs["autocomplete"] = "current-password"
        self.fields["new_password1"].widget.attrs["autocomplete"] = "new-password"
        self.fields["new_password2"].widget.attrs["autocomplete"] = "new-password"
