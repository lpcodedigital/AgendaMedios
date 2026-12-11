"""Pruebas de acceso, permisos y persistencia de las vistas de alta y edición."""

import pytest
from django.urls import reverse

from apps.audit.models import AuditEvent
from apps.directory.models import DirectoryContact, DirectoryEntry
from apps.directory.services import create_entry

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
CREATE_URL = reverse("directory:create")
LOGIN_URL = reverse("accounts:login")
CREATE = AuditEvent.Action.CREATE_DIRECTORY
UPDATE = AuditEvent.Action.UPDATE_DIRECTORY


def _edit_url(entry):
    return reverse("directory:edit", args=[entry.pk])


def _login(client, user):
    assert client.login(username=user.username, password=PASSWORD)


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
        "name": "Registro de prueba",
        "medium": "",
        "medium_type": "",
        "responsible": "",
        "municipality": "",
        "locality": "",
        "agreed_amount": "",
    }
    data.update(overrides)
    return data


def _create_payload(**overrides):
    return {
        **_entry_data(**overrides),
        **_management("contacts", 0),
        **_management("accounts", 0),
    }


def _directory_events(action, result=None):
    events = AuditEvent.objects.filter(action=action, module=AuditEvent.Module.DIRECTORY)
    if result is not None:
        events = events.filter(result=result)
    return events


def test_create_and_edit_require_authentication(client, make_entry):
    entry = make_entry()

    create_response = client.get(CREATE_URL)
    edit_response = client.get(_edit_url(entry))

    assert create_response.status_code == 302
    assert create_response["Location"].startswith(LOGIN_URL)
    assert edit_response.status_code == 302
    assert edit_response["Location"].startswith(LOGIN_URL)
    assert not _directory_events(CREATE).exists()
    assert not _directory_events(UPDATE).exists()


@pytest.mark.parametrize("role_fixture", ["admin_user", "editor_user"])
def test_authorized_roles_open_create_and_edit_forms(request, client, make_entry, role_fixture):
    user = request.getfixturevalue(role_fixture)
    entry = make_entry(name="Registro existente")
    _login(client, user)

    create_response = client.get(CREATE_URL)
    edit_response = client.get(_edit_url(entry))

    assert create_response.status_code == 200
    assert edit_response.status_code == 200
    create_content = create_response.content.decode()
    edit_content = edit_response.content.decode()
    assert "Nuevo registro" in create_content
    assert entry.folio in edit_content
    assert "Registro existente" in edit_content
    assert 'name="contacts-TOTAL_FORMS"' in edit_content
    assert 'name="accounts-TOTAL_FORMS"' in edit_content


def test_visor_is_denied_and_audited_on_create_and_edit(client, visor_user, make_entry):
    entry = make_entry()
    _login(client, visor_user)

    create_response = client.get(CREATE_URL)
    edit_response = client.get(_edit_url(entry))

    assert create_response.status_code == 403
    assert edit_response.status_code == 403
    failures = AuditEvent.objects.filter(
        module=AuditEvent.Module.DIRECTORY,
        result=AuditEvent.Result.FAILURE,
    )
    assert set(failures.values_list("action", flat=True)) == {CREATE, UPDATE}
    assert set(failures.values_list("actor_id", flat=True)) == {visor_user.pk}
    assert failures.get(action=UPDATE).target_id == str(entry.pk)


def test_authenticated_user_without_role_is_denied(client, make_user):
    user = make_user()
    _login(client, user)

    assert client.get(CREATE_URL).status_code == 403
    assert client.post(CREATE_URL, _create_payload()).status_code == 403
    failures = AuditEvent.objects.filter(
        action=CREATE,
        module=AuditEvent.Module.DIRECTORY,
        result=AuditEvent.Result.FAILURE,
    )
    assert failures.count() == 2
    assert set(failures.values_list("actor_id", flat=True)) == {user.pk}


def test_create_minimal_entry_assigns_folio_and_audits(client, admin_user):
    _login(client, admin_user)

    response = client.post(CREATE_URL, _create_payload(name="  Nuevo reportero  "))

    entry = DirectoryEntry.objects.get()
    assert response.status_code == 302
    assert response["Location"] == reverse("directory:detail", args=[entry.pk])
    assert entry.name == "Nuevo reportero"
    assert entry.folio == f"DIR-{entry.pk:06d}"
    assert entry.created_by == admin_user
    assert entry.updated_by == admin_user
    event = _directory_events(CREATE, AuditEvent.Result.SUCCESS).get()
    assert event.target_id == entry.folio
    assert event.actor == admin_user


def test_editor_can_create_with_contacts_and_accounts(client, editor_user):
    _login(client, editor_user)
    payload = {
        **_entry_data(name="Registro completo"),
        **_management("contacts", 3),
        "contacts-0-kind": DirectoryContact.Kind.PHONE,
        "contacts-0-value": "999-111-2233",
        "contacts-1-kind": DirectoryContact.Kind.EMAIL,
        "contacts-1-value": "contacto@example.com",
        "contacts-2-kind": "",
        "contacts-2-value": "",
        **_management("accounts", 2),
        "accounts-0-card_number": "0000123456789012",
        "accounts-0-account_number": "000999888777",
        "accounts-0-key_number": "0007",
        "accounts-0-bank_name": "Banco de prueba",
        "accounts-0-holder": "Titular de prueba",
        "accounts-1-holder": "",
    }

    response = client.post(CREATE_URL, payload)

    entry = DirectoryEntry.objects.get()
    assert response.status_code == 302
    assert response["Location"] == reverse("directory:detail", args=[entry.pk])
    assert list(entry.contacts.values_list("kind", "value")) == [
        (DirectoryContact.Kind.PHONE, "999-111-2233"),
        (DirectoryContact.Kind.EMAIL, "contacto@example.com"),
    ]
    account = entry.bank_accounts.get()
    assert account.card_number == "0000123456789012"
    assert account.account_number == "000999888777"
    assert account.key_number == "0007"
    assert account.bank_name == "Banco de prueba"
    assert account.holder == "Titular de prueba"
    assert entry.created_by == editor_user
    assert _directory_events(CREATE, AuditEvent.Result.SUCCESS).count() == 1
    assert not _directory_events(CREATE, AuditEvent.Result.FAILURE).exists()


def test_create_invalid_email_does_not_persist_and_audits_failure(client, admin_user):
    _login(client, admin_user)
    payload = {
        **_entry_data(name="No persistir"),
        **_management("contacts", 1),
        "contacts-0-kind": DirectoryContact.Kind.EMAIL,
        "contacts-0-value": "no-es-correo",
        **_management("accounts", 0),
    }

    response = client.post(CREATE_URL, payload)
    content = response.content.decode()

    assert response.status_code == 200
    assert "No persistir" in content
    assert "no-es-correo" in content
    assert DirectoryEntry.objects.count() == 0
    assert DirectoryContact.objects.count() == 0
    assert _directory_events(CREATE, AuditEvent.Result.SUCCESS).count() == 0
    assert _directory_events(CREATE, AuditEvent.Result.FAILURE).count() == 1


def test_create_invalid_primary_form_audits_failure(client, admin_user):
    _login(client, admin_user)

    response = client.post(CREATE_URL, _create_payload(name="   "))

    assert response.status_code == 200
    assert DirectoryEntry.objects.count() == 0
    assert _directory_events(CREATE, AuditEvent.Result.FAILURE).count() == 1


def test_edit_updates_fields_and_preserves_folio_and_creator(client, editor_user, make_entry):
    creator = editor_user
    entry = make_entry(name="Original", created_by=creator)
    _login(client, editor_user)

    response = client.post(
        _edit_url(entry),
        _create_payload(name="Actualizado", kind=DirectoryEntry.Kind.MEDIO),
    )

    entry.refresh_from_db()
    assert response.status_code == 302
    assert response["Location"] == reverse("directory:detail", args=[entry.pk])
    assert entry.name == "Actualizado"
    assert entry.kind == DirectoryEntry.Kind.MEDIO
    assert entry.folio.startswith("DIR-")
    assert entry.created_by == creator
    assert entry.updated_by == editor_user
    event = _directory_events(UPDATE, AuditEvent.Result.SUCCESS).get()
    assert event.target_id == entry.folio


def test_edit_replaces_related_rows_and_audits_once(client, editor_user, admin_user):
    entry = create_entry(
        actor=admin_user,
        data={"kind": DirectoryEntry.Kind.REPORTERO, "name": "Con relaciones"},
        contacts=[
            {"kind": DirectoryContact.Kind.PHONE, "value": "111"},
            {"kind": DirectoryContact.Kind.EMAIL, "value": "anterior@example.com"},
        ],
        bank_accounts=[{"account_number": "0001", "holder": "Titular anterior"}],
    )
    phone = entry.contacts.get(kind=DirectoryContact.Kind.PHONE)
    email = entry.contacts.get(kind=DirectoryContact.Kind.EMAIL)
    account = entry.bank_accounts.get()
    _login(client, editor_user)

    edit_page = client.get(_edit_url(entry))
    edit_content = edit_page.content.decode()
    assert edit_page.status_code == 200
    assert "111" in edit_content
    assert "anterior@example.com" in edit_content
    assert "0001" in edit_content
    assert 'name="contacts-INITIAL_FORMS" value="2"' in edit_content
    assert 'name="accounts-INITIAL_FORMS" value="1"' in edit_content

    payload = {
        **_entry_data(name="Con relaciones actualizadas"),
        **_management("contacts", 3, initial=2),
        "contacts-0-id": str(phone.pk),
        "contacts-0-kind": DirectoryContact.Kind.PHONE,
        "contacts-0-value": "111",
        "contacts-0-DELETE": "on",
        "contacts-1-id": str(email.pk),
        "contacts-1-kind": DirectoryContact.Kind.EMAIL,
        "contacts-1-value": "anterior@example.com",
        "contacts-2-kind": DirectoryContact.Kind.PHONE,
        "contacts-2-value": "222",
        **_management("accounts", 1, initial=1),
        "accounts-0-id": str(account.pk),
        "accounts-0-account_number": "0001",
        "accounts-0-holder": "Titular actualizado",
    }
    response = client.post(_edit_url(entry), payload)

    entry.refresh_from_db()
    assert response.status_code == 302
    assert entry.name == "Con relaciones actualizadas"
    assert list(entry.contacts.values_list("kind", "value")) == [
        (DirectoryContact.Kind.EMAIL, "anterior@example.com"),
        (DirectoryContact.Kind.PHONE, "222"),
    ]
    assert entry.bank_accounts.get().holder == "Titular actualizado"
    assert _directory_events(UPDATE, AuditEvent.Result.SUCCESS).count() == 1


def test_edit_invalid_related_row_does_not_change_entry(client, editor_user, make_entry):
    entry = make_entry(name="Sin cambios")
    _login(client, editor_user)
    payload = {
        **_entry_data(name="Cambio rechazado"),
        **_management("contacts", 1),
        "contacts-0-kind": DirectoryContact.Kind.EMAIL,
        "contacts-0-value": "correo-invalido",
        **_management("accounts", 0),
    }

    response = client.post(_edit_url(entry), payload)

    entry.refresh_from_db()
    assert response.status_code == 200
    assert entry.name == "Sin cambios"
    assert _directory_events(UPDATE, AuditEvent.Result.SUCCESS).count() == 0
    assert _directory_events(UPDATE, AuditEvent.Result.FAILURE).count() == 1


def test_edit_missing_entry_returns_404_and_is_audited(client, admin_user):
    _login(client, admin_user)

    response = client.get(reverse("directory:edit", args=[999_999]))

    assert response.status_code == 404
    event = _directory_events(UPDATE, AuditEvent.Result.FAILURE).get()
    assert event.target_id == "999999"
    assert event.description == "Registro de Directorio no encontrado"


def test_edit_post_requires_change_permission(client, visor_user, make_entry):
    entry = make_entry()
    _login(client, visor_user)

    response = client.post(
        _edit_url(entry),
        _create_payload(name="No autorizado"),
    )

    entry.refresh_from_db()
    assert response.status_code == 403
    assert entry.name != "No autorizado"
    failure = _directory_events(UPDATE, AuditEvent.Result.FAILURE).get()
    assert failure.actor == visor_user
    assert failure.target_id == str(entry.pk)


def test_create_template_hides_folio_and_traceability_fields(client, admin_user):
    _login(client, admin_user)

    response = client.get(CREATE_URL)
    content = response.content.decode()

    assert response.status_code == 200
    assert 'name="folio"' not in content
    assert 'name="created_by"' not in content
    assert 'name="updated_by"' not in content
    assert 'data-formset-add="contacts"' in content
    assert 'data-formset-add="accounts"' in content
    assert "directory/formset.js" in content
