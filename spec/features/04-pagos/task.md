# Tareas — Feature 04: Pagos

- **Estado del documento:** AUTORIZADO PARA EJECUCIÓN — Product Owner, 2026-12-10.
- **Fecha:** 2026-12-10.
- **Especificación:** `spec.md` — aprobada.
- **Plan:** `plan.md`.

## Reglas comunes

- Máquina de estados: `TODO → IN_PROGRESS → READY_FOR_REVIEW → COMPLETED`.
- Las rutas son relativas a la raíz del proyecto.
- `allowed_files` limita los archivos de producto/infraestructura que el Worker puede modificar. Los comandos del harness solo pueden actualizar `progress/` y el estado/checkbox de este archivo.
- No se permiten cambios en `spec.md`, `plan.md`, constitución, `AGENTS.md` ni configuración global.
- Cada tarea se implementa en una sesión nueva de Worker.
- Antes de cada cierre se ejecuta su `Verify` y la versión vigente de `scripts/verify.sh`.
- Tres fallos consecutivos de autocorrección detienen el trabajo y generan un `ISSUE`.
- No se harán commits ni otras mutaciones de git.

---

## - [x] T01 — Modelos, snapshot, evidencias, permisos y auditoría

- **Estado:** COMPLETED — implementada y verificada por el Worker el 2026-12-10; `make check-prod && make verify` verdes (405 pruebas, cobertura 96 %). Veredicto `APPROVED` del Reviewer independiente y cierre del gate humano (esquema, snapshot, permisos y migraciones) aprobados por el Product Owner el 2026-12-10.
- **Gate:** HUMANO — esquema de pagos, snapshot, permisos y migraciones.
- **Dependencias:** especificación y plan autorizados.
- **allowed_files:**
  - `apps/payments/__init__.py`
  - `apps/payments/apps.py`
  - `apps/payments/models.py`
  - `apps/payments/migrations/**`
  - `apps/audit/models.py`
  - `apps/audit/migrations/0003_*.py`
  - `apps/accounts/roles.py`
  - `config/settings/base.py`
  - `tests/payments/__init__.py`
  - `tests/payments/conftest.py`
  - `tests/payments/test_models.py`
  - `tests/payments/test_permissions.py`
  - `tests/payments/test_audit_actions.py`
  - `tests/payments/test_directory_integrity.py`
  - `tests/accounts/test_roles.py`
  - `tests/audit/test_models.py`
- **Entregable:** `Payment` con FK `PROTECT`, snapshot inmutable, monto/periodo/fecha validados y trazabilidad; `PaymentEvidence`; permisos CRUD; acciones/módulo de auditoría; migraciones; prueba de bloqueo de eliminación del Directorio con pago.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** esquema limpio, snapshot e integridad protegidos y permisos correctos; `READY_FOR_REVIEW`.

## - [x] T02 — Servicios, formularios y duplicidad

- **Estado:** COMPLETED — veredicto `APPROVED` confirmatorio del Reviewer independiente y aprobación del Product Owner el 2026-12-10; gate AUTO cerrado por el Worker tras `make check-prod && make verify` verdes (465 pruebas, cobertura 96 %; `apps/payments/services.py`, `forms.py` y `models.py` al 100 %).
- **Gate:** AUTO si todas las verificaciones están verdes.
- **Dependencias:** T01 `COMPLETED`.
- **allowed_files:**
  - `apps/payments/services.py`
  - `apps/payments/forms.py`
  - `tests/payments/conftest.py`
  - `tests/payments/test_services.py`
  - `tests/payments/test_forms.py`
  - `tests/payments/test_duplicates.py`
  - `tests/payments/test_audit.py`
- **Entregable:** creación/edición transaccional, snapshot desde Directorio, inmutabilidad del destinatario, defaults actuales, validaciones de monto/periodo/fecha, formularios de alta/edición y advertencia de duplicidad con confirmación no bloqueante.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** reglas del pago y duplicidad probadas sin escritura parcial; cualquier fallo eleva a revisión humana.

## - [x] T03 — Validación y ciclo de vida de evidencias

- **Estado:** COMPLETED — implementada y verificada por el Worker el 2026-12-11; `make check-prod && make verify` verdes (521 pruebas, cobertura 97 %; `apps/payments/files.py` 97 %, `forms.py`, `models.py` y `services.py` 100 %). Veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO (validación de archivos, almacenamiento y seguridad) el 2026-12-11.
- **Gate:** HUMANO — validación de archivos, almacenamiento y seguridad.
- **Dependencias:** T02 `COMPLETED`.
- **allowed_files:**
  - `apps/payments/files.py`
  - `apps/payments/services.py`
  - `apps/payments/forms.py`
  - `tests/payments/conftest.py`
  - `tests/payments/test_files.py`
  - `tests/payments/test_evidence_services.py`
  - `tests/payments/test_evidence_cleanup.py`
- **Entregable:** validación JPG/PNG/PDF por contenido, límites de cantidad/tamaño, nombres UUID por año/mes, carga múltiple, limpieza tras rollback, eliminación de evidencias y eliminación física tras commit.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** evidencias seguras, límites y ciclo de archivos verdes; `READY_FOR_REVIEW`.

## - [x] T04 — Listado, detalle, filtros y descarga autenticada

- **Estado:** COMPLETED — implementada y verificada por el Worker el 2026-12-11; `make check-prod && make verify` verdes (545 pruebas, cobertura 97 %; `apps/payments/selectors.py` 94 %, `views.py` 97 %, `urls.py` 100 %). Gate AUTO cerrado tras la verificación integral.
- **Gate:** AUTO si todas las verificaciones están verdes.
- **Dependencias:** T03 `COMPLETED`.
- **allowed_files:**
  - `apps/payments/selectors.py`
  - `apps/payments/views.py`
  - `apps/payments/urls.py`
  - `config/urls.py`
  - `templates/base.html`
  - `templates/payments/list.html`
  - `templates/payments/detail.html`
  - `tests/payments/test_views_access.py`
  - `tests/payments/test_search_filters.py`
  - `tests/payments/test_evidence_download.py`
- **Entregable:** namespace `payments`; listado con snapshot, filtros, paginación; detalle; descarga/visualización autenticada de evidencias; enlace de navegación y auditoría de consultas, descargas y denegaciones.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** rutas protegidas, filtros y descargas privadas auditadas; `READY_FOR_REVIEW` si hay hallazgos, o cierre AUTO si todo está verde.

## - [x] T05 — Alta y edición con evidencias

- **Estado:** COMPLETED — H-01 y H-02 corregidos por el Worker el 2026-12-11 dentro de los `allowed_files` ampliados; `make check-prod && make verify` verdes (572 pruebas, cobertura 96 %). H-03 resuelta por el Lead Planner en infraestructura. Veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO (operaciones de pago y archivos) el 2026-12-11.
- **Gate:** HUMANO — operaciones de pago y archivos.
- **Dependencias:** T04 `COMPLETED`.
- **allowed_files:**
  - `apps/payments/services.py`
  - `apps/payments/forms.py`
  - `apps/payments/views.py`
  - `apps/payments/urls.py`
  - `templates/payments/form.html`
  - `templates/payments/_evidence_existing.html`
  - `templates/payments/list.html`
  - `templates/payments/detail.html`
  - `static/payments/payment-form.js`
  - `tests/payments/test_views_create_edit.py`
  - `tests/payments/test_evidence_ui.py`
- **Entregable:** formularios GET/POST de alta/edición; defaults; límites de fecha; selector buscable; cámara/galería; vista previa/retoma; carga múltiple; eliminación de evidencias; advertencia de duplicidad y snapshot no editable.
- **Correcciones autorizadas (2026-12-11):** el Worker debe resolver H-01 y H-02 dentro de estos `allowed_files`. (H-01) añadir en `list.html` la acción «Nuevo pago» condicionada por `add_payment` y en `detail.html` la acción «Editar» condicionada por `change_payment`; (H-02) hacer funcional la búsqueda de destinatario sin `option.hidden`, preservando la selección y evitando que `Enter` envíe el formulario. (H-03) quedó resuelto por el Lead Planner en infraestructura (`compose.yaml` y `compose.prod.yaml`: servicio `media-init`, más `chown` verificado); no hay cambios de código de producto pendientes para el almacenamiento.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** alta/edición con archivos y duplicidad conformes; `READY_FOR_REVIEW`.

## - [x] T06 — Eliminación de pagos y protección del Directorio

- **Estado:** COMPLETED — implementada y verificada por el Worker el 2026-12-11; `make check-prod && make verify` verdes (593 pruebas, cobertura 96 %; `apps/payments/services.py` 100 %, `views.py` 88 %). Veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO (eliminación e integridad de datos) el 2026-12-11, tras validar el flujo de eliminación.
- **Gate:** HUMANO — eliminación e integridad de datos.
- **Dependencias:** T05 `COMPLETED`.
- **allowed_files:**
  - `apps/payments/services.py`
  - `apps/payments/views.py`
  - `apps/payments/urls.py`
  - `templates/payments/list.html`
  - `templates/payments/detail.html`
  - `templates/payments/delete_confirm.html`
  - `tests/payments/test_delete_service.py`
  - `tests/payments/test_views_delete.py`
  - `tests/payments/test_directory_integrity.py`
- **Entregable:** eliminación física exclusiva de Administrador; confirmación; borrado de pago y archivos; auditoría histórica; manejo de fallos de archivo; prueba definitiva de que Directorio no puede eliminarse con pagos.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** permisos, eliminación, archivos y protección del Directorio verdes; `READY_FOR_REVIEW`.

## - [x] T07 — Integración, humo y documentación

- **Estado:** COMPLETED — implementada y verificada el 2026-12-11; `make smoke && make verify && make check-prod` verdes (604 pruebas, cobertura 96 %; humo de Pagos con 7 pruebas verdes). Cerrada con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO de integración, archivos y datos (2026-12-11).
- **Gate:** HUMANO — integración, archivos y datos.
- **Dependencias:** T06 `COMPLETED`.
- **allowed_files:**
  - `scripts/smoke.sh`
  - `Makefile`
  - `README.md`
  - `tests/smoke/test_payments.py`
  - `tests/smoke/test_verify_controls.py`
- **Entregable:** humo aislado de Pagos con snapshot, duplicidad, permisos, evidencias, descarga privada, eliminación y bloqueo del Directorio; documentación actualizada; verificación completa.
- **Verify:** `make smoke && make verify && make check-prod`.
- **Cierre esperado:** todas las verificaciones verdes, sin archivos huérfanos, secretos ni datos residuales; `READY_FOR_REVIEW`.

## - [x] T08 — Auditoría independiente de cierre

- **Estado:** COMPLETED — auditoría de CA-01 a CA-16, snapshot, permisos, archivos, descargas, eliminación, integridad del Directorio, migraciones, secretos y `allowed_files` completada; veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO de revisión y cierre de feature el 2026-12-11. La feature `04-pagos` queda cerrada.
- **Gate:** HUMANO — revisión y cierre de feature.
- **Dependencias:** T07 `COMPLETED`.
- **Responsable:** Reviewer, en contexto independiente y sin permisos de escritura.
- **allowed_files:** `[]`.
- **Entregable:** auditoría de CA-01 a CA-16, snapshot, permisos, archivos, descargas, eliminación, integridad del Directorio, migraciones, secretos y `allowed_files`; veredicto `APPROVED` o `REJECTED`.
- **Verify:** `make verify && make check-prod`, además de inspección estática y de la evidencia de `make smoke` registrada en T07.
- **Cierre esperado:** veredicto `APPROVED` y aprobación explícita del Product Owner; solo entonces T08 y la feature quedan `COMPLETED`.

## Autorización de arranque

La primera llamada a `/start-task` solo podrá ocurrir después de que el Product Owner autorice este documento y `plan.md`. Al arrancar, `progress/current-task.json` apuntará a T01 y sus `allowed_files`.

Cada tarea se implementa en una sesión Worker independiente. Los gates humanos se revisan en una sesión independiente de Reviewer y el Lead Planner ejecuta el segundo cierre. T08 será abierta por el Lead Planner y auditada por el Reviewer sin modificar archivos.
