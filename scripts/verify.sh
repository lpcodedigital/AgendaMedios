#!/usr/bin/env bash
# Puerta de calidad de T01: controles disponibles sin PostgreSQL.
set -euo pipefail

cd "$(dirname "$0")/.."

export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.development}"

echo "== Ruff lint =="
ruff check .

echo "== Ruff format (check) =="
ruff format --check .

echo "== Django system checks =="
python manage.py check

echo "== pytest =="
pytest

echo "== Verificación completada =="
