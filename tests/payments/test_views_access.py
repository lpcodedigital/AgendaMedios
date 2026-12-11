"""Pruebas de acceso, autorización y auditoría de las vistas de Pagos."""

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditEvent

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
LIST_URL = reverse("payments:list")
LOGIN_URL = reverse("accounts:login")
HOME_URL = reverse("accounts:home")
VIEW = AuditEvent.Action.VIEW_PAYMENT
DOWNLOAD = AuditEvent.Action.DOWNLOAD_PAYMENT_EVIDENCE


def _detail_url(payment):
    return reverse("payments:detail", args=[payment.pk])


def _login(client, user, password=PASSWORD):
    assert client.login(username=user.username, password=password)


def _view_events():
    return AuditEvent.objects.filter(action=VIEW, module=AuditEvent.Module.PAYMENTS)


def test_list_detail_and_evidence_require_authentication(client, make_payment):
    payment = make_payment()

    listing = client.get(LIST_URL)
    detail = client.get(_detail_url(payment))
    evidence = client.get(reverse("payments:evidence", args=[1]))

    assert listing.status_code == 302
    assert listing["Location"].startswith(LOGIN_URL)
    assert detail.status_code == 302
    assert detail["Location"].startswith(LOGIN_URL)
    assert evidence.status_code == 302
    assert evidence["Location"].startswith(LOGIN_URL)
    assert not _view_events().exists()


@pytest.mark.parametrize("role_fixture", ["admin_user", "editor_user", "visor_user"])
def test_all_roles_with_view_permission_can_consult(request, client, make_payment, role_fixture):
    user = request.getfixturevalue(role_fixture)
    payment = make_payment()
    _login(client, user)

    listing = client.get(LIST_URL)
    detail = client.get(_detail_url(payment))

    assert listing.status_code == 200
    assert detail.status_code == 200
    assert payment.recipient_folio in detail.content.decode()


def test_authenticated_without_role_is_denied_and_audited(client, make_user, make_payment):
    user = make_user()
    payment = make_payment()
    _login(client, user)

    assert client.get(LIST_URL).status_code == 403
    assert client.get(_detail_url(payment)).status_code == 403
    assert client.get(reverse("payments:evidence", args=[1])).status_code == 403

    view_events = _view_events()
    assert view_events.count() == 2
    assert set(view_events.values_list("result", flat=True)) == {AuditEvent.Result.FAILURE}
    assert set(view_events.values_list("actor_id", flat=True)) == {user.pk}

    download_event = AuditEvent.objects.get(action=DOWNLOAD, module=AuditEvent.Module.PAYMENTS)
    assert download_event.result == AuditEvent.Result.FAILURE
    assert download_event.actor_id == user.pk
    assert download_event.target_type == "payment_evidence"


def test_list_and_detail_record_exactly_one_event_each(client, visor_user, make_payment):
    payment = make_payment()
    _login(client, visor_user)

    assert client.get(LIST_URL).status_code == 200
    assert client.get(_detail_url(payment)).status_code == 200

    events = list(_view_events().order_by("id"))
    assert len(events) == 2
    assert all(event.result == AuditEvent.Result.SUCCESS for event in events)
    assert all(event.target_type == "payment" for event in events)
    assert events[0].target_id == ""
    assert events[0].description == "Consulta del listado de pagos"
    assert events[1].target_id == str(payment.pk)
    assert events[1].description == "Consulta del detalle de pago"


def test_missing_payment_returns_404_and_is_audited(client, visor_user):
    _login(client, visor_user)

    response = client.get(reverse("payments:detail", args=[999_999]))

    assert response.status_code == 404
    event = _view_events().get()
    assert event.result == AuditEvent.Result.FAILURE
    assert event.target_id == "999999"
    assert event.description == "Pago no encontrado"


def test_detail_shows_snapshot_amount_period_date_notes_and_traceability(
    client,
    admin_user,
    make_payment,
):
    payment = make_payment(
        recipient_folio="DIR-000777",
        recipient_name="Reportera Histórica",
        recipient_medium="Radio Histórica",
        recipient_kind="REPORTERO",
        notes="Nota de prueba",
        created_by=admin_user,
        updated_by=admin_user,
    )
    _login(client, admin_user)

    response = client.get(_detail_url(payment))
    content = response.content.decode()

    assert response.status_code == 200
    assert "DIR-000777" in content
    assert "Reportera Histórica" in content
    assert "Radio Histórica" in content
    assert "Reportero" in content
    assert "$1500.00" in content
    assert payment.deposit_date.strftime("%Y-%m-%d") in content
    assert f"{payment.period_month:02d}/{payment.period_year}" in content
    assert "Nota de prueba" in content
    assert admin_user.username in content
    assert timezone.localtime(payment.created_at).strftime("%Y-%m-%d %H:%M") in content


def test_navigation_link_depends_on_view_permission(client, visor_user, make_user):
    _login(client, visor_user)
    assert LIST_URL in client.get(HOME_URL).content.decode()

    client.logout()
    user_without_role = make_user()
    _login(client, user_without_role)
    assert LIST_URL not in client.get(HOME_URL).content.decode()


def test_detail_query_does_not_duplicate_events(client, visor_user, make_payment):
    payment = make_payment()
    _login(client, visor_user)

    client.get(_detail_url(payment))
    client.get(_detail_url(payment))

    assert _view_events().filter(target_id=str(payment.pk)).count() == 2
