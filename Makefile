# Comandos frecuentes de AgendaMedios.
COMPOSE_DEV := docker compose -f compose.yaml -f compose.dev.yaml
COMPOSE_TEST := docker compose -f compose.yaml -f compose.test.yaml
COMPOSE_PROD := docker compose -f compose.yaml -f compose.prod.yaml

.PHONY: help prepare up down migrate provision test verify check-prod smoke

help: ## Muestra los comandos disponibles.
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

prepare: ## Crea .env desde .env.example si no existe (sin sobrescribir).
	@if [ ! -f .env ]; then cp .env.example .env && echo "Creado .env desde .env.example"; else echo ".env ya existe; no se sobrescribe"; fi

up: ## Arranca development (solo loopback) sin eliminar volúmenes.
	$(COMPOSE_DEV) up -d --build

down: ## Detiene development sin eliminar volúmenes.
	$(COMPOSE_DEV) down

migrate: ## Aplica migraciones iniciales en development.
	$(COMPOSE_DEV) exec web python manage.py migrate

provision: ## Crea las cuentas iniciales en development sin exponer secretos.
	$(COMPOSE_DEV) exec web python manage.py provision_initial_users

test: ## Ejecuta la suite en el entorno testing aislado.
	$(COMPOSE_TEST) run --rm web pytest

verify: ## Valida Compose, prepara migraciones de testing y ejecuta la puerta.
	$(COMPOSE_DEV) config >/dev/null
	$(COMPOSE_TEST) config >/dev/null
	$(COMPOSE_PROD) config --no-env-resolution --no-interpolate >/dev/null
	$(COMPOSE_TEST) run --rm web sh -c "python manage.py migrate --noinput && ./scripts/verify.sh"

check-prod: ## Valida production sin desplegar ni usar secretos reales.
	./scripts/check-production.sh

smoke: prepare ## Ejecuta el humo integral (salud, persistencia, aislamiento, production, dependencias, seguridad, Directorio y Pagos).
	./scripts/smoke.sh
