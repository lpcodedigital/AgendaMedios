#!/usr/bin/env bash
# Humo integral de AgendaMedios (T07).
#
# Comprueba salud, persistencia, aislamiento, seguridad, Directorio, Pagos,
# production y dependencias sin eliminar volúmenes ni dejar datos residuales.
# Los humos de seguridad, Directorio y Pagos usan credenciales desechables en el
# entorno testing aislado. La autoprueba de la puerta introduce una infracción
# temporal en un archivo permitido, comprueba que scripts/verify.sh falla y la
# revierte inmediatamente.
set -euo pipefail

cd "$(dirname "$0")/.."

COMPOSE_DEV=(docker compose -f compose.yaml -f compose.dev.yaml)
COMPOSE_TEST=(docker compose -f compose.yaml -f compose.test.yaml)
COMPOSE_PROD=(docker compose -f compose.yaml -f compose.prod.yaml)

SMOKE_TABLE="_smoke_persistence"
SMOKE_TOKEN="smoke-$(date +%s)-$$"
TMP_GATE_FILE="apps/core/_verify_gate_tmp.py"
GATE_LOG=""
DEV_PREEXISTING=0

if [ -n "$("${COMPOSE_DEV[@]}" ps -q web 2>/dev/null)" ]; then
    DEV_PREEXISTING=1
fi

cleanup() {
    local status=$?
    set +e

    echo "== Limpieza del humo =="
    # Elimina la tabla técnica temporal si la base de development está viva.
    "${COMPOSE_DEV[@]}" exec -T db sh -c \
        "psql -q -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -c 'DROP TABLE IF EXISTS ${SMOKE_TABLE};'" \
        >/dev/null 2>&1
    rm -f "$TMP_GATE_FILE"
    if [ -n "$GATE_LOG" ]; then
        rm -f "$GATE_LOG"
    fi
    # Detiene contenedores de testing sin eliminar sus volúmenes.
    "${COMPOSE_TEST[@]}" down >/dev/null 2>&1
    if [ "$DEV_PREEXISTING" -eq 0 ]; then
        "${COMPOSE_DEV[@]}" down >/dev/null 2>&1
    fi
    if [ "$status" -eq 0 ]; then
        echo "== Humo completado =="
    fi
    exit "$status"
}
trap cleanup EXIT

wait_for_health() {
    local attempts=60
    local body=""
    until body=$(curl -fsS http://127.0.0.1:8000/health/ 2>/dev/null); do
        attempts=$((attempts - 1))
        if [ "$attempts" -le 0 ]; then
            echo "ERROR: /health/ no respondió a tiempo" >&2
            return 1
        fi
        sleep 2
    done
    case "$body" in
        '{"status": "ok"}' | '{"status":"ok"}') ;;
        *)
            echo "ERROR: cuerpo inesperado en /health/: $body" >&2
            return 1
            ;;
    esac
}

echo "== Arranque de development =="
"${COMPOSE_DEV[@]}" up -d --build --wait
wait_for_health
echo "OK: /health/ responde con el cuerpo mínimo."

echo "== Persistencia de PostgreSQL =="
"${COMPOSE_DEV[@]}" exec -T db sh -c "
    psql -q -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" \
        -c 'CREATE TABLE IF NOT EXISTS ${SMOKE_TABLE} (token text PRIMARY KEY);' \
        -c \"INSERT INTO ${SMOKE_TABLE} (token) VALUES ('${SMOKE_TOKEN}');\"
"
"${COMPOSE_DEV[@]}" down
"${COMPOSE_DEV[@]}" up -d --wait
wait_for_health

PERSISTED=$("${COMPOSE_DEV[@]}" exec -T db sh -c \
    "psql -qAt -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -c 'SELECT token FROM ${SMOKE_TABLE};'" \
    | tr -d '\r')
if [ "$PERSISTED" != "$SMOKE_TOKEN" ]; then
    echo "ERROR: el dato no persistió tras recrear los contenedores" >&2
    exit 1
fi

"${COMPOSE_DEV[@]}" exec -T db sh -c \
    "psql -q -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" -d \"\$POSTGRES_DB\" -c 'DROP TABLE ${SMOKE_TABLE};'"
echo "OK: el dato técnico persistió y la tabla temporal fue eliminada."

echo "== Aislamiento de testing =="
TEST_CFG=$("${COMPOSE_TEST[@]}" config)
DEV_CFG=$("${COMPOSE_DEV[@]}" config)

printf '%s\n' "$TEST_CFG" | grep -q 'agendamedios_test_postgres'
printf '%s\n' "$TEST_CFG" | grep -q 'agendamedios_test_media'
printf '%s\n' "$DEV_CFG" | grep -q 'agendamedios_dev_postgres'
if printf '%s\n' "$TEST_CFG" | grep -Eq 'published:'; then
    echo "ERROR: el entorno testing publica puertos" >&2
    exit 1
fi
if printf '%s\n' "$TEST_CFG" | grep -q 'agendamedios_dev_'; then
    echo "ERROR: el entorno testing referencia recursos de development" >&2
    exit 1
fi

TEST_DB=$("${COMPOSE_TEST[@]}" run --rm --no-deps -T web python -c \
    'import django; django.setup(); from django.conf import settings; print(settings.DATABASES["default"]["NAME"])' \
    | tr -d '\r' | tail -n1)
if [ "$TEST_DB" != "agendamedios_test" ]; then
    echo "ERROR: testing usa una base inesperada: $TEST_DB" >&2
    exit 1
fi
echo "OK: testing usa project name, base y volúmenes aislados sin puertos."

echo "== Configuración production =="
PROD_CFG=$("${COMPOSE_PROD[@]}" config --no-env-resolution --no-interpolate)
printf '%s\n' "$PROD_CFG" | grep -q 'target: production'
printf '%s\n' "$PROD_CFG" | grep -q 'config.settings.production'
printf '%s\n' "$PROD_CFG" | grep -q 'gunicorn'
if printf '%s\n' "$PROD_CFG" | grep -Eq 'published:'; then
    echo "ERROR: production publica puertos al host" >&2
    exit 1
fi
if printf '%s\n' "$PROD_CFG" | grep -q '.:/app'; then
    echo "ERROR: production monta el código del host" >&2
    exit 1
fi
echo "OK: production valida sin puertos ni código montado."

echo "== Dependencias críticas =="
"${COMPOSE_TEST[@]}" run --rm --no-deps -T web sh -c '
    python -c "import django, gunicorn, openpyxl, PIL, psycopg, weasyprint"
    pip check
'
echo "OK: las dependencias críticas importan y pip check no reporta roturas."

echo "== Humo de seguridad (autenticación, roles, cambio obligatorio y auditoría) =="
"${COMPOSE_TEST[@]}" up -d --wait db
"${COMPOSE_TEST[@]}" run --rm --no-deps -T web sh -c \
    "python manage.py migrate --noinput && pytest -q --no-cov tests/smoke/test_authentication.py"
echo "OK: el humo de seguridad usó credenciales desechables y no leyó secretos reales."

echo "== Humo de Directorio (catálogo, permisos, alta, búsqueda, edición, relaciones, eliminación y auditoría) =="
"${COMPOSE_TEST[@]}" up -d --wait db
"${COMPOSE_TEST[@]}" run --rm --no-deps -T web sh -c \
    "python manage.py migrate --noinput && pytest -q --no-cov tests/smoke/test_directory.py"
echo "OK: el humo de Directorio verificó catálogo, permisos, escrituras, búsqueda y auditoría."

echo "== Humo de Pagos (snapshot, duplicidad, permisos, evidencias, descarga privada, eliminación y bloqueo del Directorio) =="
"${COMPOSE_TEST[@]}" up -d --wait db
"${COMPOSE_TEST[@]}" run --rm --no-deps -T web sh -c \
    "python manage.py migrate --noinput && pytest -q --no-cov tests/smoke/test_payments.py"
echo "OK: el humo de Pagos verificó snapshot, permisos, archivos y protección del Directorio."

echo "== Autoprueba de la puerta (CA-06) =="
cat > "$TMP_GATE_FILE" <<'PY'
"""Infracción temporal de la autoprueba de la puerta (CA-06)."""

import os
PY

"${COMPOSE_TEST[@]}" up -d --wait db
GATE_LOG=$(mktemp)
set +e
"${COMPOSE_TEST[@]}" run --rm --no-deps -T web sh -c \
    "python manage.py migrate --noinput && ./scripts/verify.sh" \
    >"$GATE_LOG" 2>&1
GATE_STATUS=$?
set -e

if [ "$GATE_STATUS" -eq 0 ]; then
    echo "ERROR: la puerta no detectó la infracción temporal" >&2
    exit 1
fi
if ! grep -q 'F401' "$GATE_LOG"; then
    echo "ERROR: la puerta falló por una causa distinta a la infracción" >&2
    cat "$GATE_LOG" >&2
    exit 1
fi

rm -f "$TMP_GATE_FILE"
rm -f "$GATE_LOG"
GATE_LOG=""

"${COMPOSE_TEST[@]}" run --rm --no-deps -T web ruff check .
if [ -e "$TMP_GATE_FILE" ]; then
    echo "ERROR: el archivo temporal de la autoprueba no fue eliminado" >&2
    exit 1
fi
echo "OK: la puerta falló ante la infracción y la reversión dejó Ruff limpio."
