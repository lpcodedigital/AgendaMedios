"""Pruebas de búsqueda, filtros, orden y paginación del listado de Pagos."""

from datetime import date

import pytest
from django.urls import reverse

from apps.payments.models import Payment

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
LIST_URL = reverse("payments:list")


def _login(client, user, password=PASSWORD):
    assert client.login(username=user.username, password=password)


def _results(response):
    return list(response.context["page_obj"].object_list)


def _names(response):
    return {payment.recipient_name for payment in _results(response)}


@pytest.fixture
def dataset(make_user, make_payment):
    first_creator = make_user(username="creador-alfa")
    second_creator = make_user(username="creador-beta")
    first = make_payment(
        recipient_folio="DIR-000901",
        recipient_name="Alfa Local",
        recipient_medium="Radio Alfa",
        period_year=2024,
        period_month=1,
        deposit_date=date(2024, 1, 15),
        notes="Nota especial",
        created_by=first_creator,
        updated_by=first_creator,
    )
    second = make_payment(
        recipient_folio="DIR-000902",
        recipient_name="Beta Local",
        recipient_medium="Diario Beta",
        period_year=2025,
        period_month=2,
        deposit_date=date(2025, 2, 20),
        notes="Sin nota",
        created_by=second_creator,
        updated_by=second_creator,
    )
    third = make_payment(
        recipient_folio="DIR-000903",
        recipient_name="Alfa Regional",
        recipient_medium="Diario Gamma",
        period_year=2025,
        period_month=2,
        deposit_date=date(2025, 2, 20),
        notes="Otra nota",
        created_by=first_creator,
        updated_by=first_creator,
    )
    return first, second, third


def test_filters_by_historical_name_and_medium_are_case_insensitive(
    client,
    visor_user,
    dataset,
):
    first, _, third = dataset
    _login(client, visor_user)

    assert _names(client.get(LIST_URL, {"name": "alfa"})) == {
        first.recipient_name,
        third.recipient_name,
    }
    assert _names(client.get(LIST_URL, {"medium": "DIARIO"})) == {"Beta Local", "Alfa Regional"}


def test_filters_by_period_date_and_creator_are_combinable(client, visor_user, dataset):
    first, second, third = dataset
    _login(client, visor_user)

    assert _names(client.get(LIST_URL, {"period_year": "2024"})) == {first.recipient_name}
    assert _names(client.get(LIST_URL, {"period_month": "2"})) == {
        second.recipient_name,
        third.recipient_name,
    }
    assert _names(client.get(LIST_URL, {"deposit_date": "2025-02-20"})) == {
        second.recipient_name,
        third.recipient_name,
    }
    assert _names(client.get(LIST_URL, {"created_by": first.created_by.username})) == {
        first.recipient_name,
        third.recipient_name,
    }
    assert _names(
        client.get(
            LIST_URL,
            {
                "name": "alfa",
                "medium": "gamma",
                "period_year": "2025",
                "period_month": "2",
                "deposit_date": "2025-02-20",
            },
        )
    ) == {third.recipient_name}


def test_general_search_matches_snapshot_and_notes(client, visor_user, dataset):
    first, _, _ = dataset
    _login(client, visor_user)

    assert _names(client.get(LIST_URL, {"q": "DIR-000901"})) == {first.recipient_name}
    assert _names(client.get(LIST_URL, {"q": "nota especial"})) == {first.recipient_name}
    assert _names(client.get(LIST_URL, {"q": "beta local"})) == {"Beta Local"}


def test_invalid_filters_are_ignored(client, visor_user, dataset):
    _login(client, visor_user)

    response = client.get(
        LIST_URL,
        {
            "period_year": "no-es-un-año",
            "period_month": "no-es-un-mes",
            "deposit_date": "no-es-una-fecha",
        },
    )

    assert response.status_code == 200
    assert _names(response) == {
        "Alfa Local",
        "Beta Local",
        "Alfa Regional",
    }


def test_filters_use_historical_snapshot_after_directory_changes(
    client,
    visor_user,
    make_entry,
    make_payment,
):
    entry = make_entry(name="Nombre Original", medium="Medio Original")
    payment = make_payment(directory_entry=entry)
    entry.name = "Nombre Nuevo"
    entry.medium = "Medio Nuevo"
    entry.save()

    _login(client, visor_user)

    assert _names(client.get(LIST_URL, {"name": "original"})) == {payment.recipient_name}
    assert _names(client.get(LIST_URL, {"name": "nuevo"})) == set()
    assert _names(client.get(LIST_URL, {"medium": "original"})) == {payment.recipient_name}
    assert _names(client.get(LIST_URL, {"medium": "nuevo"})) == set()


def test_pagination_uses_25_rows_keeps_filters_and_handles_invalid_page(
    client,
    visor_user,
    make_payment,
):
    for index in range(30):
        make_payment(
            recipient_name=f"Paginado {index:02d}",
            period_year=2024,
            period_month=1,
            deposit_date=date(2024, 1, 10),
        )
    _login(client, visor_user)

    first_page = client.get(LIST_URL, {"name": "Paginado", "period_year": "2024"})
    second_page = client.get(
        LIST_URL,
        {"name": "Paginado", "period_year": "2024", "page": 2},
    )
    invalid_page = client.get(LIST_URL, {"name": "Paginado", "page": "invalida"})

    assert first_page.context["page_obj"].paginator.count == 30
    assert first_page.context["page_obj"].paginator.num_pages == 2
    assert len(_results(first_page)) == 25
    assert first_page.context["page_obj"].number == 1
    assert len(_results(second_page)) == 5
    assert second_page.context["page_obj"].number == 2

    content = first_page.content.decode()
    assert "name=Paginado" in content
    assert "period_year=2024" in content
    assert "page=2" in content

    assert invalid_page.status_code == 200
    assert invalid_page.context["page_obj"].number == 1


def test_list_orders_by_deposit_date_descending_then_id(client, visor_user, make_payment):
    oldest = make_payment(deposit_date=date(2024, 1, 1))
    same_day_first = make_payment(deposit_date=date(2025, 1, 1))
    same_day_second = make_payment(deposit_date=date(2025, 1, 1))

    _login(client, visor_user)
    results = _results(client.get(LIST_URL))

    assert [payment.pk for payment in results] == [
        same_day_second.pk,
        same_day_first.pk,
        oldest.pk,
    ]
    assert Payment.objects.count() == 3
