#!/usr/bin/env bash
# Puerta de calidad de AgendaMedios. Se ejecuta en el entorno testing aislado.
set -euo pipefail

cd "$(dirname "$0")/.."

export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.testing}"

echo "== Ruff lint =="
ruff check .

echo "== Ruff format (check) =="
ruff format --check .

echo "== Django system checks =="
python manage.py check

echo "== Modelos sin migraciones =="
python manage.py makemigrations --check --dry-run

echo "== Migraciones aplicadas =="
python manage.py migrate --check

echo "== Humo de seguridad =="
pytest -q --no-cov tests/smoke/test_authentication.py

echo "== pytest =="
pytest

echo "== pip check =="
pip check

echo "== pip-audit (lock completo, sin corrección automática) =="
pip-audit --strict --no-deps -r requirements/testing.lock

echo "== Verificación completada =="
