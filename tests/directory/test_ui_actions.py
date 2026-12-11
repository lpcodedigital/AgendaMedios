"""Pruebas de las acciones visibles por rol y del evento único de fallo.

Cubren H-01 (puntos de entrada de alta/edición condicionados por permisos) y
H-02 (una sola capa audita el fallo de validación de escritura).
"""

from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.audit.models import AuditEvent
from apps.directory.models import DirectoryEntry

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
CREATE_URL = reverse("directory:create")
LIST_URL = reverse("directory:list")
CREATE = AuditEvent.Action.CREATE_DIRECTORY
UPDATE = AuditEvent.Action.UPDATE_DIRECTORY
FAILURE = AuditEvent.Result.FAILURE


def _login(client, user):
    assert client.login(username=user.username, password=PASSWORD)


def _edit_url(entry):
    return reverse("directory:edit", args=[entry.pk])


def _detail_url(entry):
    return reverse("directory:detail", args=[entry.pk])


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


def _failure_events(action):
    return AuditEvent.objects.filter(
        action=action,
        module=AuditEvent.Module.DIRECTORY,
        result=FAILURE,
    )


@pytest.mark.parametrize("role_fixture", ["admin_user", "editor_user"])
def test_list_shows_create_and_edit_actions_for_writer_roles(
    request,
    client,
    make_entry,
    role_fixture,
):
    user = request.getfixturevalue(role_fixture)
    entry = make_entry()
    _login(client, user)

    response = client.get(LIST_URL)
    content = response.content.decode()

    assert response.status_code == 200
    assert "Nuevo registro" in content
    assert CREATE_URL in content
    assert "Editar" in content
    assert _edit_url(entry) in content


def test_list_hides_write_actions_from_viewer(client, visor_user, make_entry):
    entry = make_entry()
    _login(client, visor_user)

    response = client.get(LIST_URL)
    content = response.content.decode()

    assert response.status_code == 200
    assert "Nuevo registro" not in content
    assert CREATE_URL not in content
    assert "Editar" not in content
    assert _edit_url(entry) not in content
    assert "Ver" in content


@pytest.mark.parametrize("role_fixture", ["admin_user", "editor_user"])
def test_detail_shows_edit_action_for_writer_roles(
    request,
    client,
    make_entry,
    role_fixture,
):
    user = request.getfixturevalue(role_fixture)
    entry = make_entry()
    _login(client, user)

    response = client.get(_detail_url(entry))
    content = response.content.decode()

    assert response.status_code == 200
    assert "Editar" in content
    assert _edit_url(entry) in content


def test_detail_hides_edit_action_from_viewer(client, visor_user, make_entry):
    entry = make_entry()
    _login(client, visor_user)

    response = client.get(_detail_url(entry))
    content = response.content.decode()

    assert response.status_code == 200
    assert "Editar" not in content
    assert _edit_url(entry) not in content
    assert "Volver al listado" in content


def test_viewer_denied_on_server_for_create_and_edit(client, visor_user, make_entry):
    entry = make_entry()
    _login(client, visor_user)

    create_response = client.post(CREATE_URL, _create_payload())
    edit_response = client.post(_edit_url(entry), _create_payload(name="No autorizado"))

    assert create_response.status_code == 403
    assert edit_response.status_code == 403
    assert DirectoryEntry.objects.count() == 1
    failures = AuditEvent.objects.filter(
        module=AuditEvent.Module.DIRECTORY,
        result=FAILURE,
    )
    assert set(failures.values_list("action", flat=True)) == {CREATE, UPDATE}
    assert set(failures.values_list("actor_id", flat=True)) == {visor_user.pk}


def test_service_validation_failure_on_create_audits_single_event(client, admin_user):
    _login(client, admin_user)
    forced_error = ValidationError("Fallo forzado de validación")
    # El primer ``full_clean`` corresponde a la validación del ModelForm; el
    # segundo, ya dentro del servicio, fuerza el fallo de la ruta real.
    with patch.object(DirectoryEntry, "full_clean", side_effect=[None, forced_error]):
        response = client.post(CREATE_URL, _create_payload(name="No debe persistir"))

    content = response.content.decode()

    assert response.status_code == 200
    assert "No debe persistir" in content
    assert "Fallo forzado de validación" in content
    assert DirectoryEntry.objects.count() == 0
    assert _failure_events(CREATE).count() == 1


def test_service_validation_failure_on_edit_audits_single_event(
    client,
    editor_user,
    make_entry,
):
    entry = make_entry(name="Sin cambios")
    _login(client, editor_user)
    forced_error = ValidationError("Fallo forzado de validación")
    with patch.object(DirectoryEntry, "full_clean", side_effect=[None, forced_error]):
        response = client.post(
            _edit_url(entry),
            _create_payload(name="Cambio rechazado"),
        )

    content = response.content.decode()
    entry.refresh_from_db()

    assert response.status_code == 200
    assert "Cambio rechazado" in content
    assert "Fallo forzado de validación" in content
    assert entry.name == "Sin cambios"
    assert _failure_events(UPDATE).count() == 1
