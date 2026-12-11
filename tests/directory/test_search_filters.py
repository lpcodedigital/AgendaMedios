"""Pruebas de búsqueda, filtros combinables y paginación del Directorio."""

import pytest
from django.urls import reverse

from apps.directory.models import DirectoryEntry, Municipality

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-2026"
LIST_URL = reverse("directory:list")


def _login(client, user, password=PASSWORD):
    assert client.login(username=user.username, password=password)


def _results(response):
    return list(response.context["page_obj"].object_list)


def _names(response):
    return {entry.name for entry in _results(response)}


@pytest.fixture
def merida(db):
    municipality, _ = Municipality.objects.get_or_create(
        code="31050",
        defaults={"name": "Mérida"},
    )
    return municipality


@pytest.fixture
def progreso(db):
    municipality, _ = Municipality.objects.get_or_create(
        code="31059",
        defaults={"name": "Progreso"},
    )
    return municipality


def test_general_search_matches_name_medium_responsible_and_folio_case_insensitive(
    client,
    visor_user,
    make_entry,
):
    alfa = make_entry(
        name="Zeta Uno",
        medium="Radio Alfa",
        responsible="Persona Uno",
        folio="DIR-000101",
    )
    beta = make_entry(
        name="Zeta Dos",
        medium="Radio Beta",
        responsible="Persona Dos",
        folio="DIR-000102",
    )
    gamma = make_entry(
        name="Zeta Tres",
        medium="Radio Gamma",
        responsible="Persona Tres",
        folio="DIR-000103",
    )
    _login(client, visor_user)

    assert _names(client.get(LIST_URL, {"q": "alfa"})) == {alfa.name}
    assert _names(client.get(LIST_URL, {"q": "ZETA"})) == {alfa.name, beta.name, gamma.name}
    assert _names(client.get(LIST_URL, {"q": "persona dos"})) == {beta.name}
    assert _names(client.get(LIST_URL, {"q": "000103"})) == {gamma.name}


def test_specific_filters_are_optional_and_combinable(
    client,
    visor_user,
    make_entry,
    merida,
    progreso,
):
    first = make_entry(
        name="Noticia Local",
        medium="Diario del Golfo",
        responsible="Ana",
        medium_type="Digital",
        municipality=merida,
        folio="DIR-000201",
    )
    second = make_entry(
        name="Deporte Local",
        medium="Radio del Golfo",
        responsible="Luis",
        medium_type="Radio",
        municipality=progreso,
        folio="DIR-000202",
    )
    make_entry(
        name="Cultura",
        medium="Revista",
        responsible="Ana",
        medium_type="Impreso",
        folio="DIR-000203",
    )
    _login(client, visor_user)

    assert _names(client.get(LIST_URL, {"name": "notic"})) == {first.name}
    assert _names(client.get(LIST_URL, {"medium": "diario"})) == {first.name}
    assert _names(client.get(LIST_URL, {"responsible": "ANA"})) == {
        first.name,
        "Cultura",
    }
    assert _names(client.get(LIST_URL, {"medium_type": "radio"})) == {second.name}
    assert _names(client.get(LIST_URL, {"folio": "0203"})) == {"Cultura"}
    assert _names(client.get(LIST_URL, {"municipality": merida.pk})) == {first.name}
    assert _names(
        client.get(
            LIST_URL,
            {
                "name": "local",
                "responsible": "luis",
                "municipality": progreso.pk,
                "medium_type": "radio",
            },
        )
    ) == {second.name}


def test_municipality_filter_ignores_invalid_values(client, visor_user, make_entry):
    entry = make_entry(name="Sin municipio")
    _login(client, visor_user)

    response = client.get(LIST_URL, {"municipality": "no-es-un-id"})

    assert response.status_code == 200
    assert _names(response) == {entry.name}


def test_pagination_uses_25_rows_and_keeps_filters(client, visor_user, make_entry):
    for index in range(30):
        make_entry(name=f"Paginado {index:02d}", responsible="Paginado")
    _login(client, visor_user)

    first_page = client.get(LIST_URL, {"responsible": "Paginado"})
    second_page = client.get(LIST_URL, {"responsible": "Paginado", "page": 2})

    assert first_page.context["page_obj"].paginator.count == 30
    assert first_page.context["page_obj"].paginator.num_pages == 2
    assert len(_results(first_page)) == 25
    assert first_page.context["page_obj"].number == 1
    assert len(_results(second_page)) == 5
    assert second_page.context["page_obj"].number == 2

    content = first_page.content.decode()
    assert "responsible=Paginado" in content
    assert "page=2" in content


def test_pagination_keeps_multiple_filters_and_ignores_invalid_page(
    client,
    visor_user,
    make_entry,
    merida,
):
    for index in range(26):
        make_entry(
            name=f"Combinado {index:02d}",
            responsible="Filtro",
            municipality=merida,
            folio=f"DIR-9{index:05d}",
        )
    _login(client, visor_user)

    response = client.get(
        LIST_URL,
        {
            "q": "Combinado",
            "responsible": "Filtro",
            "municipality": merida.pk,
            "page": 2,
        },
    )
    invalid_page = client.get(LIST_URL, {"responsible": "Filtro", "page": "invalida"})

    assert response.status_code == 200
    assert len(_results(response)) == 1
    assert "q=Combinado" in response.context["query_string"]
    assert "responsible=Filtro" in response.context["query_string"]
    assert f"municipality={merida.pk}" in response.context["query_string"]
    assert "page=" not in response.context["query_string"]

    assert invalid_page.status_code == 200
    assert invalid_page.context["page_obj"].number == 1


def test_list_orders_by_name_then_folio(client, visor_user, make_entry):
    make_entry(name="Zulu", folio="DIR-000301")
    make_entry(name="Alfa", folio="DIR-000302")
    make_entry(name="Alfa", folio="DIR-000303")
    _login(client, visor_user)

    folios = [entry.folio for entry in _results(client.get(LIST_URL))]

    assert folios == ["DIR-000302", "DIR-000303", "DIR-000301"]
    assert DirectoryEntry.objects.count() == 3
