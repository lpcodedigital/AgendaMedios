"""Pruebas de acceso, autorización y auditoría de las vistas del Directorio."""

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditEvent
from apps.directory.models import (
    DirectoryBankAccount,
    DirectoryContact,
    DirectoryEntry,
    Municipality,
)

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
LIST_URL = reverse("directory:list")
LOGIN_URL = reverse("accounts:login")
HOME_URL = reverse("accounts:home")
VIEW = AuditEvent.Action.VIEW_DIRECTORY


def _detail_url(entry):
    return reverse("directory:detail", args=[entry.pk])


def _login(client, user, password=PASSWORD):
    assert client.login(username=user.username, password=password)


def _view_events():
    return AuditEvent.objects.filter(action=VIEW, module=AuditEvent.Module.DIRECTORY)


def test_list_and_detail_require_authentication(client, make_entry):
    entry = make_entry()

    listing = client.get(LIST_URL)
    detail = client.get(_detail_url(entry))

    assert listing.status_code == 302
    assert listing["Location"].startswith(LOGIN_URL)
    assert detail.status_code == 302
    assert detail["Location"].startswith(LOGIN_URL)
    assert not _view_events().exists()


@pytest.mark.parametrize("role_fixture", ["admin_user", "editor_user", "visor_user"])
def test_all_roles_with_view_permission_can_consult(request, client, make_entry, role_fixture):
    user = request.getfixturevalue(role_fixture)
    entry = make_entry()
    _login(client, user)

    listing = client.get(LIST_URL)
    detail = client.get(_detail_url(entry))

    assert listing.status_code == 200
    assert detail.status_code == 200
    assert entry.folio in detail.content.decode()


def test_authenticated_without_role_is_denied_and_audited(client, make_user, make_entry):
    user = make_user()
    entry = make_entry()
    _login(client, user)

    assert client.get(LIST_URL).status_code == 403
    assert client.get(_detail_url(entry)).status_code == 403

    events = _view_events()
    assert events.count() == 2
    assert set(events.values_list("result", flat=True)) == {AuditEvent.Result.FAILURE}
    assert set(events.values_list("actor_id", flat=True)) == {user.pk}


def test_list_and_detail_record_exactly_one_event_each(client, visor_user, make_entry):
    entry = make_entry()
    _login(client, visor_user)

    assert client.get(LIST_URL).status_code == 200
    assert client.get(_detail_url(entry)).status_code == 200

    events = list(_view_events().order_by("id"))
    assert len(events) == 2
    assert all(event.result == AuditEvent.Result.SUCCESS for event in events)
    assert all(event.target_type == "directory_entry" for event in events)
    assert events[0].target_id == ""
    assert events[1].target_id == entry.folio


def test_missing_entry_returns_404_and_is_audited(client, visor_user):
    _login(client, visor_user)

    response = client.get(reverse("directory:detail", args=[999_999]))

    assert response.status_code == 404
    event = _view_events().get()
    assert event.result == AuditEvent.Result.FAILURE
    assert event.target_id == "999999"
    assert event.description == "Registro de Directorio no encontrado"


def test_detail_shows_contacts_accounts_and_traceability(client, admin_user, make_entry):
    municipality, _ = Municipality.objects.get_or_create(
        code="31050",
        defaults={"name": "Mérida"},
    )
    entry = make_entry(
        name="Reportera de prueba",
        municipality=municipality,
        locality="Centro",
        updated_by=admin_user,
        created_by=admin_user,
    )
    DirectoryContact.objects.create(
        entry=entry,
        kind=DirectoryContact.Kind.PHONE,
        value="999-111-2233",
    )
    DirectoryContact.objects.create(
        entry=entry,
        kind=DirectoryContact.Kind.EMAIL,
        value="reportera@example.com",
    )
    DirectoryBankAccount.objects.create(
        entry=entry,
        card_number="0000123456789012",
        account_number="000999888777",
        key_number="0007",
        bank_name="Banco de prueba",
        holder="Titular de prueba",
    )
    _login(client, admin_user)

    response = client.get(_detail_url(entry))
    content = response.content.decode()

    assert response.status_code == 200
    assert entry.folio in content
    assert "Reportera de prueba" in content
    assert "Mérida" in content
    assert "Centro" in content
    assert "999-111-2233" in content
    assert "reportera@example.com" in content
    assert "0000123456789012" in content
    assert "000999888777" in content
    assert "0007" in content
    assert "Banco de prueba" in content
    assert "Titular de prueba" in content
    assert admin_user.username in content
    assert timezone.localtime(entry.created_at).strftime("%Y-%m-%d %H:%M") in content


def test_navigation_link_depends_on_view_permission(client, visor_user, make_user):
    _login(client, visor_user)
    assert LIST_URL in client.get(HOME_URL).content.decode()

    client.logout()
    user_without_role = make_user()
    _login(client, user_without_role)
    assert LIST_URL not in client.get(HOME_URL).content.decode()


def test_detail_query_does_not_duplicate_events(client, visor_user, make_entry):
    entry = make_entry()
    _login(client, visor_user)

    client.get(_detail_url(entry))
    client.get(_detail_url(entry))

    assert _view_events().filter(target_id=entry.folio).count() == 2
    assert DirectoryEntry.objects.count() == 1
