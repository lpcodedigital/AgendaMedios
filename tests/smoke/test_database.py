"""Humo de conexión a PostgreSQL desde el entorno activo."""

import pytest
from django.db import connection


@pytest.mark.django_db
def test_database_connection_works():
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        assert cursor.fetchone() == (1,)


def test_database_uses_postgresql_backend():
    assert connection.vendor == "postgresql"
