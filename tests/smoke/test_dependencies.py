"""Humo de importación y versión de las dependencias directas aprobadas."""

import django
import gunicorn
import openpyxl
import PIL
import psycopg
import weasyprint


def test_critical_dependencies_import():
    assert django.VERSION[:3] == (5, 2, 20)
    assert psycopg.__version__ == "3.3.10"
    assert gunicorn.__version__ == "27.0.1"
    assert PIL.__version__ == "13.0.0"
    assert openpyxl.__version__ == "3.1.5"
    assert weasyprint.__version__ == "70.0"
