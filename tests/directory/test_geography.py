"""Pruebas del catálogo municipal versionado y su carga idempotente."""

import hashlib

import pytest

from apps.directory.geography import MUNICIPALITY_CATALOG, sync_municipalities
from apps.directory.models import Municipality

pytestmark = pytest.mark.django_db

EXPECTED_CATALOG_HASH = "58171a0c2d57303a7df3538963f4fef13e694a299a39c73ee7089e341acb13f8"


def test_catalog_has_exactly_106_municipalities():
    assert len(MUNICIPALITY_CATALOG) == 106


def test_catalog_codes_are_the_full_inegi_sequence():
    codes = [code for code, _ in MUNICIPALITY_CATALOG]

    assert codes == [f"31{number:03d}" for number in range(1, 107)]
    assert all(len(code) == 5 and code.isdigit() for code in codes)


def test_catalog_names_are_unique_and_not_empty():
    names = [name for _, name in MUNICIPALITY_CATALOG]

    assert all(name.strip() for name in names)
    assert len(set(names)) == 106


def test_catalog_matches_the_validated_official_hash():
    payload = "\n".join(f"{code},{name}" for code, name in MUNICIPALITY_CATALOG)

    assert hashlib.sha256(payload.encode("utf-8")).hexdigest() == EXPECTED_CATALOG_HASH


def test_representative_municipalities_are_present():
    catalog = dict(MUNICIPALITY_CATALOG)

    assert catalog["31001"] == "Abalá"
    assert catalog["31050"] == "Mérida"
    assert catalog["31060"] == "Quintana Roo"
    assert catalog["31102"] == "Valladolid"
    assert catalog["31106"] == "Yobaín"


def test_database_is_seeded_with_106_municipalities():
    assert Municipality.objects.count() == 106


def test_sync_is_idempotent():
    sync_municipalities()
    sync_municipalities()

    assert Municipality.objects.count() == 106
    assert Municipality.objects.filter(code="31050").count() == 1


def test_sync_updates_names_without_duplicating():
    Municipality.objects.filter(code="31050").update(name="Nombre alterado")

    sync_municipalities()

    assert Municipality.objects.count() == 106
    assert Municipality.objects.get(code="31050").name == "Mérida"


def test_sync_does_not_delete_unknown_rows():
    Municipality.objects.create(code="99001", name="Municipio externo")

    sync_municipalities()

    assert Municipality.objects.filter(code="99001").exists()
    assert Municipality.objects.count() == 107
