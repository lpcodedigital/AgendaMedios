"""Humo de integración del Directorio en el entorno testing aislado.

Cubre el catálogo municipal, la matriz de permisos, el alta con contactos y
cuentas, la búsqueda con filtros y paginación, la edición de relaciones, la
eliminación en cascada y la auditoría sin datos sensibles. Las credenciales se
generan en tiempo de ejecución; no se leen `.env` ni secretos reales.
"""

import secrets
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from apps.accounts import roles
from apps.audit.models import AuditEvent
from apps.directory.models import (
    DirectoryBankAccount,
    DirectoryContact,
    DirectoryEntry,
    Municipality,
)

pytestmark = pytest.mark.django_db

USER_MODEL = get_user_model()

LOGIN_URL = reverse("accounts:login")
LIST_URL = reverse("directory:list")
CREATE_URL = reverse("directory:create")

CARD_NUMBER = "0000123456789012"
ACCOUNT_NUMBER = "000999888777"
KEY_NUMBER = "0007"
PHONE = "999-111-2233"
EMAIL = "smoke-contacto@example.com"
NEW_PHONE = "888-000-1111"

CREATE = AuditEvent.Action.CREATE_DIRECTORY
UPDATE = AuditEvent.Action.UPDATE_DIRECTORY
DELETE = AuditEvent.Action.DELETE_DIRECTORY
VIEW = AuditEvent.Action.VIEW_DIRECTORY
SUCCESS = AuditEvent.Result.SUCCESS
FAILURE = AuditEvent.Result.FAILURE
DIRECTORY = AuditEvent.Module.DIRECTORY


def _password():
    """Genera una contraseña desechable que cumple los validadores activos."""
    return f"Clave-{secrets.token_urlsafe(18)}-2026"


def _make_user(role):
    """Crea un usuario con rol y contraseña desechable conocida."""
    password = _password()
    user = USER_MODEL.objects.create_user(
        username=f"smoke-directorio-{secrets.token_hex(4)}",
        password=password,
    )
    roles.set_user_role(user, role)
    user.smoke_password = password
    return user


def _login(client, user):
    assert client.login(username=user.username, password=user.smoke_password)


def _make_entry(*, actor, folio, **overrides):
    data = {
        "kind": DirectoryEntry.Kind.REPORTERO,
        "name": "Registro de humo",
        "created_by": actor,
        "updated_by": actor,
    }
    data.update(overrides)
    return DirectoryEntry.objects.create(folio=folio, **data)


def _management(prefix, total, initial=0):
    return {
        f"{prefix}-TOTAL_FORMS": str(total),
        f"{prefix}-INITIAL_FORMS": str(initial),
        f"{prefix}-MIN_NUM_FORMS": "0",
        f"{prefix}-MAX_NUM_FORMS": "1000",
    }


def _entry_data(**overrides):
    data = {
        "kind": DirectoryEntry.Kind.REPORTERO,
        "name": "Registro de humo",
        "medium": "",
        "medium_type": "",
        "responsible": "",
        "municipality": "",
        "locality": "",
        "agreed_amount": "",
    }
    data.update(overrides)
    return data


def _entry_payload(**overrides):
    return {
        **_entry_data(**overrides),
        **_management("contacts", 0),
        **_management("accounts", 0),
    }


def _events(action, result=None):
    events = AuditEvent.objects.filter(action=action, module=DIRECTORY)
    if result is not None:
        events = events.filter(result=result)
    return events


def _audit_text():
    fields = (
        "actor_id",
        "action",
        "module",
        "result",
        "target_type",
        "target_id",
        "description",
    )
    return [
        " ".join("" if value is None else str(value) for value in row)
        for row in AuditEvent.objects.values_list(*fields)
    ]


def _assert_not_recorded(*values):
    """Comprueba que los datos sensibles no aparecen en ningún evento."""
    texts = _audit_text()
    for value in values:
        assert all(value not in text for text in texts), f"Dato sensible en auditoría: {value}"


def test_catalog_has_the_106_yucatan_municipalities():
    assert Municipality.objects.count() == 106
    assert set(Municipality.objects.values_list("code", flat=True)) == {
        f"31{number:03d}" for number in range(1, 107)
    }
    assert Municipality.objects.get(code="31050").name == "Mérida"
    assert Municipality.objects.get(code="31102").name == "Valladolid"
    assert Municipality.objects.get(code="31106").name == "Yobaín"


def test_roles_and_anonymous_access_are_enforced_and_audited(client):
    admin = _make_user(roles.ADMINISTRADOR)
    editor = _make_user(roles.EDITOR)
    visor = _make_user(roles.VISOR)
    entry = _make_entry(actor=admin, folio="DIR-900001", name="Permisos de humo")
    routes = {
        "list": LIST_URL,
        "create": CREATE_URL,
        "detail": reverse("directory:detail", args=[entry.pk]),
        "edit": reverse("directory:edit", args=[entry.pk]),
        "delete": reverse("directory:delete", args=[entry.pk]),
    }

    anonymous = Client()
    for url in routes.values():
        response = anonymous.get(url)
        assert response.status_code == 302
        assert response["Location"].startswith(LOGIN_URL)
    assert not AuditEvent.objects.filter(module=DIRECTORY).exists()

    _login(client, admin)
    for url in routes.values():
        assert client.get(url).status_code == 200

    editor_client = Client()
    _login(editor_client, editor)
    for name in ("list", "detail", "create", "edit"):
        assert editor_client.get(routes[name]).status_code == 200
    assert editor_client.get(routes["delete"]).status_code == 403
    assert editor_client.post(routes["delete"]).status_code == 403

    visor_client = Client()
    _login(visor_client, visor)
    assert visor_client.get(routes["list"]).status_code == 200
    assert visor_client.get(routes["detail"]).status_code == 200
    for name in ("create", "edit", "delete"):
        assert visor_client.get(routes[name]).status_code == 403
    assert (
        visor_client.post(routes["create"], _entry_payload(name="No autorizado")).status_code == 403
    )
    assert visor_client.post(routes["delete"]).status_code == 403

    failures = AuditEvent.objects.filter(module=DIRECTORY, result=FAILURE)
    assert failures.filter(actor=editor, action=DELETE).count() == 2
    assert failures.filter(actor=visor, action=CREATE).count() == 2
    assert failures.filter(actor=visor, action=UPDATE).count() == 1
    assert failures.filter(actor=visor, action=DELETE).count() == 2
    assert not _events(CREATE, SUCCESS).exists()
    assert not _events(UPDATE, SUCCESS).exists()
    assert not _events(DELETE, SUCCESS).exists()


def test_create_persists_entry_contacts_and_accounts_and_audits_once(client):
    editor = _make_user(roles.EDITOR)
    merida = Municipality.objects.get(code="31050")
    _login(client, editor)
    payload = _entry_payload(
        kind=DirectoryEntry.Kind.MEDIO,
        name="  Reportero de humo  ",
        medium="Medio de humo",
        medium_type="Digital",
        responsible="Responsable de humo",
        municipality=str(merida.pk),
        locality="Centro",
        agreed_amount="1500.50",
    )
    payload.update(_management("contacts", 2))
    payload.update(
        {
            "contacts-0-kind": DirectoryContact.Kind.PHONE,
            "contacts-0-value": PHONE,
            "contacts-1-kind": DirectoryContact.Kind.EMAIL,
            "contacts-1-value": EMAIL,
        }
    )
    payload.update(_management("accounts", 1))
    payload.update(
        {
            "accounts-0-card_number": CARD_NUMBER,
            "accounts-0-account_number": ACCOUNT_NUMBER,
            "accounts-0-key_number": KEY_NUMBER,
            "accounts-0-bank_name": "Banco de humo",
            "accounts-0-holder": "Titular de humo",
        }
    )

    response = client.post(CREATE_URL, payload)

    entry = DirectoryEntry.objects.get()
    assert response.status_code == 302
    assert response["Location"] == reverse("directory:detail", args=[entry.pk])
    assert entry.folio == f"DIR-{entry.pk:06d}"
    assert entry.name == "Reportero de humo"
    assert entry.kind == DirectoryEntry.Kind.MEDIO
    assert entry.medium == "Medio de humo"
    assert entry.medium_type == "Digital"
    assert entry.responsible == "Responsable de humo"
    assert entry.municipality == merida
    assert entry.locality == "Centro"
    assert entry.agreed_amount == Decimal("1500.50")
    assert entry.created_by == editor
    assert entry.updated_by == editor
    assert list(entry.contacts.values_list("kind", "value")) == [
        (DirectoryContact.Kind.PHONE, PHONE),
        (DirectoryContact.Kind.EMAIL, EMAIL),
    ]
    account = entry.bank_accounts.get()
    assert account.card_number == CARD_NUMBER
    assert account.account_number == ACCOUNT_NUMBER
    assert account.key_number == KEY_NUMBER
    assert account.bank_name == "Banco de humo"
    assert account.holder == "Titular de humo"
    assert _events(CREATE, SUCCESS).count() == 1
    assert not _events(CREATE, FAILURE).exists()

    detail = client.get(response["Location"])
    content = detail.content.decode()
    assert detail.status_code == 200
    assert entry.folio in content
    assert "Mérida" in content
    assert PHONE in content
    assert EMAIL in content

    _assert_not_recorded(
        PHONE,
        EMAIL,
        CARD_NUMBER,
        ACCOUNT_NUMBER,
        KEY_NUMBER,
        editor.smoke_password,
    )


def test_search_filters_and_pagination_are_audited_once_per_request(client):
    visor = _make_user(roles.VISOR)
    merida = Municipality.objects.get(code="31050")
    for index in range(27):
        _make_entry(
            actor=visor,
            folio=f"DIR-91{index:05d}",
            name=f"Smoke Nota {index:02d}",
            responsible="Filtro Humo",
            municipality=merida,
        )
    _make_entry(actor=visor, folio="DIR-919999", name="Otro Registro", responsible="Ajeno")
    _login(client, visor)

    before = _events(VIEW, SUCCESS).count()
    first = client.get(
        LIST_URL,
        {"q": "SMOKE", "responsible": "Filtro Humo", "municipality": merida.pk},
    )
    second = client.get(
        LIST_URL,
        {
            "q": "SMOKE",
            "responsible": "Filtro Humo",
            "municipality": merida.pk,
            "page": 2,
        },
    )

    assert first.status_code == 200
    assert first.context["page_obj"].paginator.count == 27
    assert len(first.context["page_obj"].object_list) == 25
    assert first.context["page_obj"].number == 1
    assert second.context["page_obj"].number == 2
    assert len(second.context["page_obj"].object_list) == 2
    assert all(
        entry.name.startswith("Smoke Nota") for entry in first.context["page_obj"].object_list
    )
    query_string = first.context["query_string"]
    assert "q=SMOKE" in query_string
    assert "responsible=Filtro+Humo" in query_string
    assert f"municipality={merida.pk}" in query_string
    assert "page=" not in query_string
    assert _events(VIEW, SUCCESS).count() - before == 2


def test_edit_updates_relations_and_preserves_folio_and_creator(client):
    admin = _make_user(roles.ADMINISTRADOR)
    editor = _make_user(roles.EDITOR)
    entry = _make_entry(actor=admin, folio="DIR-920001", name="Antes de editar")
    phone = DirectoryContact.objects.create(
        entry=entry,
        kind=DirectoryContact.Kind.PHONE,
        value="111-222-3333",
    )
    email = DirectoryContact.objects.create(
        entry=entry,
        kind=DirectoryContact.Kind.EMAIL,
        value="anterior@example.com",
    )
    kept_account = DirectoryBankAccount.objects.create(
        entry=entry,
        card_number=CARD_NUMBER,
        account_number=ACCOUNT_NUMBER,
        key_number=KEY_NUMBER,
        bank_name="Banco anterior",
        holder="Titular anterior",
    )
    removed_account = DirectoryBankAccount.objects.create(
        entry=entry,
        account_number="000111222333",
        holder="Titular eliminado",
    )
    _login(client, editor)
    payload = _entry_payload(name="Después de editar", kind=DirectoryEntry.Kind.MEDIO)
    payload.update(_management("contacts", 3, initial=2))
    payload.update(
        {
            "contacts-0-id": str(phone.pk),
            "contacts-0-kind": DirectoryContact.Kind.PHONE,
            "contacts-0-value": "111-222-3333",
            "contacts-0-DELETE": "on",
            "contacts-1-id": str(email.pk),
            "contacts-1-kind": DirectoryContact.Kind.EMAIL,
            "contacts-1-value": "anterior@example.com",
            "contacts-2-kind": DirectoryContact.Kind.PHONE,
            "contacts-2-value": NEW_PHONE,
        }
    )
    payload.update(_management("accounts", 2, initial=2))
    payload.update(
        {
            "accounts-0-id": str(kept_account.pk),
            "accounts-0-card_number": CARD_NUMBER,
            "accounts-0-account_number": ACCOUNT_NUMBER,
            "accounts-0-key_number": KEY_NUMBER,
            "accounts-0-bank_name": "Banco actualizado",
            "accounts-0-holder": "Titular actualizado",
            "accounts-1-id": str(removed_account.pk),
            "accounts-1-account_number": "000111222333",
            "accounts-1-holder": "Titular eliminado",
            "accounts-1-DELETE": "on",
        }
    )

    response = client.post(reverse("directory:edit", args=[entry.pk]), payload)

    entry.refresh_from_db()
    assert response.status_code == 302
    assert entry.name == "Después de editar"
    assert entry.kind == DirectoryEntry.Kind.MEDIO
    assert entry.folio == "DIR-920001"
    assert entry.created_by == admin
    assert entry.updated_by == editor
    assert list(entry.contacts.values_list("kind", "value")) == [
        (DirectoryContact.Kind.EMAIL, "anterior@example.com"),
        (DirectoryContact.Kind.PHONE, NEW_PHONE),
    ]
    assert entry.bank_accounts.count() == 1
    account = entry.bank_accounts.get()
    assert account.card_number == CARD_NUMBER
    assert account.bank_name == "Banco actualizado"
    assert account.holder == "Titular actualizado"
    assert _events(UPDATE, SUCCESS).count() == 1
    assert not _events(UPDATE, FAILURE).exists()

    _assert_not_recorded(
        "111-222-3333",
        "anterior@example.com",
        NEW_PHONE,
        CARD_NUMBER,
        ACCOUNT_NUMBER,
        KEY_NUMBER,
        editor.smoke_password,
    )


def test_admin_delete_is_post_only_cascades_and_keeps_audit(client):
    admin = _make_user(roles.ADMINISTRADOR)
    entry = _make_entry(actor=admin, folio="DIR-930001", name="Eliminar de humo")
    DirectoryContact.objects.create(
        entry=entry,
        kind=DirectoryContact.Kind.PHONE,
        value=PHONE,
    )
    DirectoryBankAccount.objects.create(
        entry=entry,
        card_number=CARD_NUMBER,
        account_number=ACCOUNT_NUMBER,
        key_number=KEY_NUMBER,
        holder="Titular de humo",
    )
    entry_pk = entry.pk
    delete_url = reverse("directory:delete", args=[entry_pk])
    _login(client, admin)

    confirmation = client.get(delete_url)
    content = confirmation.content.decode()
    assert confirmation.status_code == 200
    assert entry.folio in content
    assert "Eliminar definitivamente" in content
    assert 'method="post"' in content
    assert DirectoryEntry.objects.filter(pk=entry_pk).exists()
    assert not _events(DELETE).exists()

    response = client.post(delete_url)

    assert response.status_code == 302
    assert response["Location"] == LIST_URL
    assert not DirectoryEntry.objects.filter(pk=entry_pk).exists()
    assert not DirectoryContact.objects.filter(entry_id=entry_pk).exists()
    assert not DirectoryBankAccount.objects.filter(entry_id=entry_pk).exists()
    assert _events(DELETE).count() == 1
    event = _events(DELETE, SUCCESS).get()
    assert event.actor == admin
    assert event.target_id == "DIR-930001"

    _assert_not_recorded(PHONE, CARD_NUMBER, ACCOUNT_NUMBER, KEY_NUMBER, admin.smoke_password)
