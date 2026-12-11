"""Pruebas de los formsets de contactos y cuentas dentro de las vistas."""

from pathlib import Path

import pytest
from django.conf import settings
from django.urls import reverse

from apps.audit.models import AuditEvent
from apps.directory.models import DirectoryContact, DirectoryEntry
from apps.directory.services import create_entry

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
CREATE_URL = reverse("directory:create")
CREATE = AuditEvent.Action.CREATE_DIRECTORY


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
        "name": "Registro de formset",
        "medium": "",
        "medium_type": "",
        "responsible": "",
        "municipality": "",
        "locality": "",
        "agreed_amount": "",
    }
    data.update(overrides)
    return data


def test_create_page_renders_both_formset_contracts(client, admin_user):
    _login(client, admin_user)

    response = client.get(CREATE_URL)
    content = response.content.decode()

    assert response.status_code == 200
    for prefix in ("contacts", "accounts"):
        assert f'name="{prefix}-TOTAL_FORMS"' in content
        assert f'name="{prefix}-INITIAL_FORMS"' in content
        assert f'data-formset-body="{prefix}"' in content
        assert f'data-formset-template="{prefix}"' in content
        assert f'data-formset-add="{prefix}"' in content
    assert 'name="contacts-0-kind"' in content
    assert 'name="contacts-0-value"' in content
    assert 'name="accounts-0-card_number"' in content
    assert 'name="accounts-0-holder"' in content
    assert "data-formset-remove" in content
    assert "directory/formset.js" in content


def test_formset_script_exposes_the_expected_prefix_contract():
    script = Path(settings.BASE_DIR) / "static" / "directory" / "formset.js"
    content = script.read_text(encoding="utf-8")

    assert "__prefix__" in content
    assert "-TOTAL_FORMS" in content
    assert "data-formset-remove" in content
    assert "cloneNode" in content
    assert "replace(/__prefix__/g" in content


def test_empty_extra_rows_are_ignored_when_creating(client, admin_user):
    _login(client, admin_user)
    payload = {
        **_entry_data(name="Sin relaciones"),
        **_management("contacts", 2),
        "contacts-0-kind": "",
        "contacts-0-value": "",
        "contacts-1-kind": "",
        "contacts-1-value": "   ",
        **_management("accounts", 2),
        "accounts-0-holder": "",
        "accounts-0-bank_name": "",
        "accounts-1-account_number": "   ",
    }

    response = client.post(CREATE_URL, payload)

    entry = DirectoryEntry.objects.get()
    assert response.status_code == 302
    assert entry.contacts.count() == 0
    assert entry.bank_accounts.count() == 0
    assert (
        AuditEvent.objects.filter(
            action=CREATE,
            module=AuditEvent.Module.DIRECTORY,
            result=AuditEvent.Result.SUCCESS,
        ).count()
        == 1
    )


def test_partial_contact_row_is_rejected_and_values_are_preserved(client, admin_user):
    _login(client, admin_user)
    payload = {
        **_entry_data(name="No persistir"),
        **_management("contacts", 1),
        "contacts-0-kind": "",
        "contacts-0-value": "999-000-1111",
        **_management("accounts", 0),
    }

    response = client.post(CREATE_URL, payload)
    content = response.content.decode()

    assert response.status_code == 200
    assert "No persistir" in content
    assert "999-000-1111" in content
    assert DirectoryEntry.objects.count() == 0
    assert (
        AuditEvent.objects.filter(
            action=CREATE,
            module=AuditEvent.Module.DIRECTORY,
            result=AuditEvent.Result.FAILURE,
        ).count()
        == 1
    )


def test_edit_page_uses_initial_counts_and_renders_related_values(
    client,
    editor_user,
    admin_user,
):
    entry = create_entry(
        actor=admin_user,
        data={"kind": DirectoryEntry.Kind.REPORTERO, "name": "Con filas"},
        contacts=[{"kind": DirectoryContact.Kind.EMAIL, "value": "fila@example.com"}],
        bank_accounts=[{"account_number": "000123", "holder": "Titular"}],
    )
    _login(client, editor_user)

    response = client.get(reverse("directory:edit", args=[entry.pk]))
    content = response.content.decode()

    assert response.status_code == 200
    assert 'name="contacts-INITIAL_FORMS" value="1"' in content
    assert 'name="accounts-INITIAL_FORMS" value="1"' in content
    assert "fila@example.com" in content
    assert "000123" in content
    assert "Titular" in content
    assert 'name="contacts-0-DELETE"' in content
    assert 'name="accounts-0-DELETE"' in content
