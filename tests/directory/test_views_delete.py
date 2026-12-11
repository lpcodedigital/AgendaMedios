"""Pruebas de la confirmación y eliminación del Directorio por ruta."""

import pytest
from django.urls import reverse

from apps.audit.models import AuditEvent
from apps.directory.models import (
    DirectoryBankAccount,
    DirectoryContact,
    DirectoryEntry,
)
from apps.directory.services import DirectoryDeletionBlocked

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
LOGIN_URL = reverse("accounts:login")
LIST_URL = reverse("directory:list")
DELETE = AuditEvent.Action.DELETE_DIRECTORY


def _delete_url(entry):
    return reverse("directory:delete", args=[entry.pk])


def _detail_url(entry):
    return reverse("directory:detail", args=[entry.pk])


def _login(client, user):
    assert client.login(username=user.username, password=PASSWORD)


def _events(result=None):
    events = AuditEvent.objects.filter(action=DELETE, module=AuditEvent.Module.DIRECTORY)
    if result is not None:
        events = events.filter(result=result)
    return events


def test_delete_requires_authentication(client, make_entry):
    entry = make_entry()

    get_response = client.get(_delete_url(entry))
    post_response = client.post(_delete_url(entry))

    assert get_response.status_code == 302
    assert get_response["Location"].startswith(LOGIN_URL)
    assert post_response.status_code == 302
    assert post_response["Location"].startswith(LOGIN_URL)
    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()
    assert not _events().exists()


def test_admin_confirmation_does_not_delete(client, admin_user, make_entry):
    entry = make_entry(name="Registro a eliminar")
    _login(client, admin_user)

    response = client.get(_delete_url(entry))
    content = response.content.decode()

    assert response.status_code == 200
    assert entry.folio in content
    assert "Registro a eliminar" in content
    assert "Eliminar definitivamente" in content
    assert 'method="post"' in content
    assert "csrfmiddlewaretoken" in content
    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()
    assert not _events().exists()


@pytest.mark.parametrize("role_fixture", ["editor_user", "visor_user"])
def test_non_admin_roles_are_denied_and_audited(request, client, make_entry, role_fixture):
    user = request.getfixturevalue(role_fixture)
    entry = make_entry()
    _login(client, user)

    get_response = client.get(_delete_url(entry))
    post_response = client.post(_delete_url(entry))

    assert get_response.status_code == 403
    assert post_response.status_code == 403
    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()
    failures = _events(AuditEvent.Result.FAILURE)
    assert failures.count() == 2
    assert set(failures.values_list("actor_id", flat=True)) == {user.pk}
    assert set(failures.values_list("target_id", flat=True)) == {str(entry.pk)}
    assert not _events(AuditEvent.Result.SUCCESS).exists()


def test_authenticated_without_role_is_denied(client, make_user, make_entry):
    user = make_user()
    entry = make_entry()
    _login(client, user)

    response = client.post(_delete_url(entry))

    assert response.status_code == 403
    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()
    failure = _events(AuditEvent.Result.FAILURE).get()
    assert failure.actor == user
    assert failure.target_id == str(entry.pk)


def test_admin_post_deletes_entry_relations_and_audits(client, admin_user, make_entry):
    entry = make_entry(name="Registro a eliminar")
    DirectoryContact.objects.create(
        entry=entry,
        kind=DirectoryContact.Kind.PHONE,
        value="999-111-2233",
    )
    DirectoryBankAccount.objects.create(
        entry=entry,
        card_number="0000123456789012",
        holder="Titular de prueba",
    )
    folio = entry.folio
    entry_pk = entry.pk
    _login(client, admin_user)

    response = client.post(_delete_url(entry))

    assert response.status_code == 302
    assert response["Location"] == LIST_URL
    assert not DirectoryEntry.objects.filter(pk=entry_pk).exists()
    assert not DirectoryContact.objects.filter(entry_id=entry_pk).exists()
    assert not DirectoryBankAccount.objects.filter(entry_id=entry_pk).exists()
    assert _events().count() == 1
    event = _events(AuditEvent.Result.SUCCESS).get()
    assert event.actor == admin_user
    assert event.target_id == folio


def test_missing_entry_on_confirmation_returns_404_and_is_audited(client, admin_user):
    _login(client, admin_user)

    response = client.get(reverse("directory:delete", args=[999_999]))

    assert response.status_code == 404
    event = _events(AuditEvent.Result.FAILURE).get()
    assert event.target_id == "999999"
    assert event.description == "Registro de Directorio no encontrado"


def test_second_delete_returns_404_and_is_audited(client, admin_user, make_entry):
    entry = make_entry()
    _login(client, admin_user)

    assert client.post(_delete_url(entry)).status_code == 302
    response = client.post(_delete_url(entry))

    assert response.status_code == 404
    assert _events(AuditEvent.Result.SUCCESS).count() == 1
    failure = _events(AuditEvent.Result.FAILURE).get()
    assert failure.target_id == str(entry.pk)


def test_blocked_deletion_keeps_entry_and_shows_message(
    client,
    admin_user,
    make_entry,
    monkeypatch,
):
    entry = make_entry(name="Con pagos")
    _login(client, admin_user)

    def _raise_blocked(*args, **kwargs):
        raise DirectoryDeletionBlocked("El registro tiene pagos asociados.")

    monkeypatch.setattr("apps.directory.views.delete_entry", _raise_blocked)

    response = client.post(_delete_url(entry))
    content = response.content.decode()

    assert response.status_code == 200
    assert "El registro tiene pagos asociados." in content
    assert DirectoryEntry.objects.filter(pk=entry.pk).exists()


def test_delete_actions_are_visible_only_with_delete_permission(
    client,
    admin_user,
    editor_user,
    make_entry,
):
    entry = make_entry()
    delete_url = _delete_url(entry)

    _login(client, admin_user)
    admin_list = client.get(LIST_URL).content.decode()
    admin_detail = client.get(_detail_url(entry)).content.decode()
    assert delete_url in admin_list
    assert delete_url in admin_detail

    client.logout()
    _login(client, editor_user)
    editor_list = client.get(LIST_URL).content.decode()
    editor_detail = client.get(_detail_url(entry)).content.decode()
    assert delete_url not in editor_list
    assert delete_url not in editor_detail
