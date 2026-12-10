#!/usr/bin/env bash
# Valida production sin desplegar ni utilizar secretos reales.
set -euo pipefail

cd "$(dirname "$0")/.."

echo "== Compose production (modelo fusionado) =="
docker compose -f compose.yaml -f compose.prod.yaml config --no-env-resolution --no-interpolate >/dev/null

echo "== Imagen production =="
docker build --target production -t agendamedios-prod:check .

# Valores de prueba controlados y evidentemente no secretos. Se pasan por
# nombre (-e VAR) para no exponer su valor en la línea de comandos.
export DJANGO_SETTINGS_MODULE="config.settings.production"
export DJANGO_SECRET_KEY="check-only-0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
export DJANGO_DEBUG="False"
export DJANGO_ALLOWED_HOSTS="check.agendamedios.invalid"
export DJANGO_TIME_ZONE="America/Merida"
export DJANGO_SECURE_SSL_REDIRECT="True"
export POSTGRES_DB="agendamedios_check"
export POSTGRES_USER="agendamedios_check"
export POSTGRES_PASSWORD="check-only-not-a-real-password-0123456789"
export POSTGRES_HOST="db"
export POSTGRES_PORT="5432"
export MEDIA_ROOT="/data/media"
export STATIC_ROOT="/app/staticfiles"

echo "== Settings production (valores de prueba controlados) =="
docker run --rm \
  -e DJANGO_SETTINGS_MODULE \
  -e DJANGO_SECRET_KEY \
  -e DJANGO_DEBUG \
  -e DJANGO_ALLOWED_HOSTS \
  -e DJANGO_TIME_ZONE \
  -e DJANGO_SECURE_SSL_REDIRECT \
  -e POSTGRES_DB \
  -e POSTGRES_USER \
  -e POSTGRES_PASSWORD \
  -e POSTGRES_HOST \
  -e POSTGRES_PORT \
  -e MEDIA_ROOT \
  -e STATIC_ROOT \
  agendamedios-prod:check \
  python -c '
import django

django.setup()

from django.conf import settings

assert settings.DEBUG is False
assert settings.SECRET_KEY != "django-insecure-development-only-key"
assert settings.ALLOWED_HOSTS
assert settings.SESSION_COOKIE_SECURE is True
assert settings.CSRF_COOKIE_SECURE is True
assert settings.SECURE_SSL_REDIRECT is True
assert settings.SECURE_PROXY_SSL_HEADER == ("HTTP_X_FORWARDED_PROTO", "https")
assert settings.DATABASES["default"]["NAME"] == "agendamedios_check"
'

echo "== Django deploy checks =="
# Los avisos de HSTS y subdominios quedan pendientes de dominio/TLS.
docker run --rm \
  -e DJANGO_SETTINGS_MODULE \
  -e DJANGO_SECRET_KEY \
  -e DJANGO_DEBUG \
  -e DJANGO_ALLOWED_HOSTS \
  -e DJANGO_TIME_ZONE \
  -e DJANGO_SECURE_SSL_REDIRECT \
  -e POSTGRES_DB \
  -e POSTGRES_USER \
  -e POSTGRES_PASSWORD \
  -e POSTGRES_HOST \
  -e POSTGRES_PORT \
  -e MEDIA_ROOT \
  -e STATIC_ROOT \
  agendamedios-prod:check \
  python manage.py check --deploy

echo "== Validación production completada =="
