# Tareas — Feature 01: Base del proyecto

- **Estado del documento:** AUTORIZADO PARA EJECUCIÓN — Product Owner, 2026-12-09.
- **Fecha:** 2026-12-09.
- **Especificación:** `spec.md` — aprobada.
- **Plan:** `plan.md`.

## Reglas comunes

- Máquina de estados: `TODO → IN_PROGRESS → READY_FOR_REVIEW → COMPLETED`.
- Las rutas son relativas a la raíz del proyecto.
- `allowed_files` limita los archivos de producto/infraestructura que el Worker puede modificar. Los comandos del harness solo pueden actualizar `progress/` y el estado/checkbox de este archivo.
- No se permiten cambios en `spec.md`, `plan.md`, constitución, `AGENTS.md` ni configuración global.
- Antes de cada cierre se ejecuta el `Verify` y la versión vigente de `scripts/verify.sh`.
- Tres fallos consecutivos de autocorrección detienen el trabajo y generan un `ISSUE`.
- No se harán commits ni otras mutaciones de git.

---

## - [x] T01 — Scaffold Django e imagen inicial

- **Estado:** COMPLETED.
- **Gate:** HUMANO — dependencias e imagen inicial.
- **Dependencias:** especificación y plan autorizados.
- **allowed_files:**
  - `manage.py`
  - `config/__init__.py`
  - `config/settings/__init__.py`
  - `config/settings/base.py`
  - `config/settings/development.py`
  - `config/urls.py`
  - `config/wsgi.py`
  - `config/asgi.py`
  - `apps/core/**`
  - `requirements/base.txt`
  - `requirements/testing.txt`
  - `Dockerfile`
  - `.dockerignore`
  - `.gitignore`
  - `README.md`
  - `pyproject.toml`
  - `tests/core/test_health.py`
  - `tests/config/test_development.py`
  - `tests/smoke/test_dependencies.py`
  - `scripts/verify.sh`
- **Entregable:** proyecto Django mínimo con settings base/development, endpoint `/health/`, aplicación técnica sin modelos, manifiestos directos aprobados, Dockerfile development y una puerta inicial que ejecute los controles disponibles sin base de datos.
- **Verify:** `docker build --target development -t agendamedios-base:dev . && docker run --rm agendamedios-base:dev ./scripts/verify.sh`.
- **Cierre esperado:** imagen construida, imports críticos, Ruff, Django checks y pruebas iniciales verdes; detenerse en `READY_FOR_REVIEW` para aprobación humana.

## - [x] T02 — Development, testing y PostgreSQL

- **Estado:** COMPLETED.
- **Gate:** HUMANO — infraestructura y migraciones iniciales.
- **Dependencias:** T01 `COMPLETED`.
- **allowed_files:**
  - `compose.yaml`
  - `compose.dev.yaml`
  - `compose.test.yaml`
  - `.env.example`
  - `Makefile`
  - `config/settings/testing.py`
  - `scripts/verify.sh`
  - `tests/config/test_testing.py`
  - `tests/smoke/test_database.py`
  - `tests/smoke/test_compose.py`
  - `tests/smoke/test_testing_isolation.py`
- **Entregable:** servicios web/db, healthcheck, PGDATA y volúmenes aprobados, development publicado solo en loopback, testing aislado sin puertos, `.env.example`, comandos help/prepare/up/down/migrate/test/verify y pruebas de conexión/aislamiento.
- **Verify:** `make prepare && make up && make migrate && make test && make verify`.
- **Cierre esperado:** development y testing operativos; migraciones iniciales aplicadas únicamente en los entornos autorizados; `READY_FOR_REVIEW`.

## - [x] T03 — Configuración production sin despliegue

- **Estado:** COMPLETED.
- **Gate:** HUMANO — configuración de producción.
- **Dependencias:** T02 `COMPLETED`.
- **allowed_files:**
  - `compose.prod.yaml`
  - `config/settings/production.py`
  - `Dockerfile`
  - `Makefile`
  - `.env.example`
  - `scripts/check-production.sh`
  - `scripts/verify.sh`
  - `tests/config/test_production.py`
  - `tests/smoke/test_compose.py`
- **Entregable:** settings production estrictos, objetivo Docker production con Gunicorn, override sin código montado ni puerto público y validación controlada sin secretos reales ni Nginx.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** Compose production válido, DEBUG desactivado, secretos obligatorios y checks aplicables documentados; pendientes de dominio/TLS identificados; `READY_FOR_REVIEW`.

## - [x] T04 — Estáticos locales aprobados

- **Estado:** COMPLETED — corrección aprobada por Reviewer independiente y cierre autorizado por el Product Owner el 2026-12-09.
- **Gate:** HUMANO — revisión independiente obligatoria antes de un nuevo cierre.
- **Dependencias:** T03 `COMPLETED`.
- **allowed_files:**
  - `static/vendor/**`
  - `tests/smoke/test_static_assets.py`
  - `config/settings/base.py`
- **Entregable:** Bootstrap 5.3.9 y Chart.js 4.6.3 compilados, licencias, procedencia, checksums y pruebas de integridad, sin npm, CDN ni interfaz de negocio; exposición real de `static/` mediante staticfiles y pruebas de descubrimiento y recolección sin overrides que sustituyan la configuración del proyecto.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** artefactos íntegros, descubribles y recolectables con la configuración real; pruebas verdes y `READY_FOR_REVIEW` para una nueva sesión independiente de Reviewer.

## - [x] T05 — Locks y puerta de calidad definitiva

- **Estado:** COMPLETED.
- **Gate:** AUTO si todas las verificaciones están verdes; cualquier vulnerabilidad o cambio de versión eleva a humano.
- **Dependencias:** T04 `COMPLETED`.
- **allowed_files:**
  - `requirements/base.lock`
  - `requirements/testing.lock`
  - `Dockerfile`
  - `pyproject.toml`
  - `Makefile`
  - `scripts/verify.sh`
  - `tests/smoke/test_dependencies.py`
  - `tests/smoke/test_verify_controls.py`
- **Entregable:** dependencias transitivas bloqueadas, Dockerfile instalando desde locks y puerta completa con Ruff, pruebas/cobertura, Django checks, migraciones, pip check y pip-audit sin autocorrección.
- **Verify:** `make verify`.
- **Cierre esperado:** instalación limpia reproducible y todos los controles verdes; cualquier actualización queda prohibida sin aprobación.

## - [x] T06 — Humo integral y validación de criterios

- **Estado:** COMPLETED — corrección del ciclo 1 aprobada por Reviewer independiente y cierre autorizado por el Product Owner el 2026-12-10.
- **Gate:** HUMANO — evidencia de infraestructura, persistencia y migraciones.
- **Dependencias:** T05 `COMPLETED`.
- **allowed_files:**
  - `scripts/smoke.sh`
  - `Makefile`
  - `tests/smoke/test_testing_isolation.py`
  - `apps/core/_verify_gate_tmp.py` — únicamente temporal; debe quedar eliminado al terminar.
- **Entregable:** humo de salud, persistencia, aislamiento, producción y dependencias; dato técnico temporal eliminado al final; autoprueba de la puerta mediante infracción temporal revertida; matriz de evidencia CA-01 a CA-09 para el cierre.
- **Verify:** `make smoke && make verify && make check-prod`.
- **Cierre esperado:** todos los resultados verdes, sin archivo temporal, dato residual, secretos ni cambios fuera de alcance; `READY_FOR_REVIEW`.

## - [x] T07 — Auditoría independiente de cierre

- **Estado:** COMPLETED — veredicto `APPROVED` del Reviewer independiente y cierre de la feature `01-base-proyecto` aprobados por el Product Owner el 2026-12-10.
- **Gate:** HUMANO — revisión y cierre de feature.
- **Dependencias:** T06 `COMPLETED`.
- **Responsable:** Reviewer, en contexto independiente y sin permisos de escritura.
- **allowed_files:** `[]`.
- **Entregable:** auditoría de CA-01 a CA-10, `allowed_files`, dependencias, migraciones, configuración, secretos y evidencias del historial, incluida la evidencia del humo y la autoprueba de T06 sin repetir operaciones mutantes; veredicto `APPROVED` o `REJECTED` con hallazgos concretos.
- **Verify:** `make verify && make check-prod`, además de inspección estática de archivos y de la evidencia `make smoke` registrada en T06.
- **Cierre esperado:** veredicto `APPROVED` y aprobación explícita del Product Owner. Solo entonces se marca la tarea y la feature como `COMPLETED`.

## Autorización de arranque

La primera llamada a `/start-task` solo podrá ocurrir después de que el Product Owner autorice expresamente este documento y `plan.md`. Al arrancar, `progress/current-task.json` apuntará a T01 y su `allowed_files`; no se seleccionará ninguna otra feature.

Cada tarea de Worker se implementa en una sesión nueva. Los gates humanos se revisan en una sesión independiente de Reviewer y el Lead Planner ejecuta el segundo cierre. T07 será abierta por el Lead Planner; el Reviewer la auditará en una sesión independiente y el Lead Planner registrará el veredicto y realizará el cierre final. No se invocarán subagentes salvo solicitud expresa del Product Owner.
