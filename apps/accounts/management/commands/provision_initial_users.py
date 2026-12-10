"""Aprovisionamiento idempotente de las cuentas iniciales por rol."""

import os
from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.roles import (
    ADMINISTRADOR,
    EDITOR,
    VISOR,
    get_user_role,
    set_user_role,
    sync_role_groups,
)
from apps.accounts.services import get_profile


@dataclass(frozen=True)
class InitialAccount:
    """Configuración de una cuenta inicial: rol, variables y nombre por defecto."""

    role: str
    username_env: str
    password_env: str
    default_username: str


INITIAL_ACCOUNTS = (
    InitialAccount(
        ADMINISTRADOR,
        "INITIAL_ADMIN_USERNAME",
        "INITIAL_ADMIN_PASSWORD",
        "admin",
    ),
    InitialAccount(
        EDITOR,
        "INITIAL_EDITOR_USERNAME",
        "INITIAL_EDITOR_PASSWORD",
        "editor",
    ),
    InitialAccount(
        VISOR,
        "INITIAL_VISOR_USERNAME",
        "INITIAL_VISOR_PASSWORD",
        "visor",
    ),
)


def _username_from_env(account):
    """Devuelve el nombre configurado o el valor por defecto aprobado."""
    configured = (os.environ.get(account.username_env) or "").strip()
    return configured or account.default_username


class Command(BaseCommand):
    """Crea solo las cuentas iniciales faltantes y no expone contraseñas."""

    help = (
        "Crea las cuentas iniciales por rol de forma idempotente, sin "
        "sobrescribir contraseñas existentes ni imprimir secretos."
    )

    def handle(self, *args, **options):
        sync_role_groups()
        user_model = get_user_model()

        specs = self._collect_specs()
        missing, existing = self._classify(user_model, specs)
        self._ensure_no_role_conflicts(existing)
        self._validate_missing_passwords(missing)

        created = self._create_missing(user_model, missing)
        self._ensure_existing_roles(existing)

        if created:
            self.stdout.write(self.style.SUCCESS(f"Cuentas iniciales creadas: {len(created)}."))
        else:
            self.stdout.write(self.style.SUCCESS("No había cuentas iniciales por crear."))
        self.stdout.write("Aprovisionamiento verificado sin exponer contraseñas.")

    def _collect_specs(self):
        """Recoge las cuentas y rechaza nombres de usuario duplicados."""
        specs = []
        seen_usernames = set()
        for account in INITIAL_ACCOUNTS:
            username = _username_from_env(account)
            if username in seen_usernames:
                raise CommandError("Las cuentas iniciales deben usar nombres de usuario distintos.")
            seen_usernames.add(username)
            specs.append((account, username))
        return specs

    def _classify(self, user_model, specs):
        """Separa cuentas faltantes de cuentas ya existentes."""
        missing = []
        existing = []
        for account, username in specs:
            user = user_model.objects.filter(username=username).first()
            if user is None:
                password = os.environ.get(account.password_env, "")
                missing.append((account, username, password))
            else:
                existing.append((account, username, user))
        return missing, existing

    def _validate_missing_passwords(self, missing):
        """Falla antes de crear nada si una cuenta nueva carece de contraseña válida."""
        for account, username, password in missing:
            if not password:
                raise CommandError(
                    f"Falta {account.password_env} para crear la cuenta {username!r}."
                )
            self._validate_password(username, password)

    def _validate_password(self, username, password):
        """Valida la contraseña con los validadores activos sin revelarla."""
        candidate = get_user_model()(username=username)
        try:
            validate_password(password, user=candidate)
        except ValidationError as exc:
            messages = " ".join(exc.messages)
            raise CommandError(
                f"La contraseña de la cuenta {username!r} no cumple los validadores: {messages}"
            ) from None

    def _ensure_no_role_conflicts(self, existing):
        """Evita sobrescribir el rol de una cuenta existente por accidente."""
        for account, username, user in existing:
            current_role = self._current_role(username, user)
            if current_role is not None and current_role != account.role:
                raise CommandError(
                    f"La cuenta {username!r} ya existe con el rol "
                    f"{current_role!r}; no se modifica automáticamente."
                )

    def _create_missing(self, user_model, missing):
        """Crea las cuentas faltantes dentro de una única transacción."""
        created = []
        with transaction.atomic():
            for account, username, password in missing:
                user = user_model.objects.create_user(
                    username=username,
                    password=password,
                    is_active=True,
                )
                profile = get_profile(user)
                profile.must_change_password = False
                profile.save(update_fields=["must_change_password", "updated_at"])
                set_user_role(user, account.role)
                created.append(username)
        return created

    def _ensure_existing_roles(self, existing):
        """Completa el rol de cuentas existentes que aún no tienen uno."""
        for account, username, user in existing:
            get_profile(user)
            if self._current_role(username, user) is None:
                set_user_role(user, account.role)

    @staticmethod
    def _current_role(username, user):
        """Devuelve el rol único o falla si la cuenta tiene varios."""
        try:
            return get_user_role(user)
        except ValueError as exc:
            raise CommandError(f"La cuenta {username!r} tiene más de un rol asignado.") from exc
