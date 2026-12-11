# Tareas — Feature 03: Directorio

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

## - [x] T01 — Modelos, municipios, permisos y auditoría

- **Estado:** COMPLETED — veredicto `APPROVED` del Reviewer independiente y aprobación del gate humano (esquema, catálogo municipal, permisos y migraciones) por el Product Owner (2026-12-10). `make check-prod && make verify` verdes: 260 pruebas, cobertura 96 %; catálogo validado contra INEGI.
- **Gate:** HUMANO — esquema, catálogo municipal, permisos y migraciones.
- **Dependencias:** especificación y plan autorizados.
- **allowed_files:**
  - `apps/directory/__init__.py`
  - `apps/directory/apps.py`
  - `apps/directory/models.py`
  - `apps/directory/geography.py`
  - `apps/directory/migrations/**`
  - `apps/audit/models.py`
  - `apps/audit/migrations/0002_*.py`
  - `apps/accounts/roles.py`
  - `config/settings/base.py`
  - `tests/directory/__init__.py`
  - `tests/directory/conftest.py`
  - `tests/directory/test_models.py`
  - `tests/directory/test_geography.py`
  - `tests/directory/test_roles.py`
  - `tests/directory/test_audit_actions.py`
  - `tests/accounts/test_roles.py`
  - `tests/audit/test_models.py`
  - `tests/audit/test_events.py`
- **Entregable:** aplicación `directory`; modelos de entrada, contactos, cuentas y municipio; exactamente 106 municipios de Yucatán cargados de forma idempotente; permisos CRUD; nuevas acciones/módulo de auditoría; migraciones; pruebas de esquema, catálogo, permisos y folio.
- **Verify:** `make check-prod && make verify`.
- **Condición adicional:** el Product Owner o Lead Planner valida previamente el total, códigos y nombres del catálogo contra una fuente oficial. Si no puede verificarse, la tarea no se cierra.
- **Cierre esperado:** migraciones limpias, 106 municipios, permisos correctos y pruebas verdes; `READY_FOR_REVIEW`.

## - [x] T02 — Servicios, formularios y formsets

- **Estado:** COMPLETED — veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner (2026-12-10); `make check-prod && make verify` verdes: 297 pruebas, cobertura 96 %, sin migraciones pendientes ni hallazgos de Ruff.
- **Gate:** AUTO si todas las verificaciones están verdes.
- **Dependencias:** T01 `COMPLETED`.
- **allowed_files:**
  - `apps/directory/services.py`
  - `apps/directory/forms.py`
  - `tests/directory/conftest.py`
  - `tests/directory/test_services.py`
  - `tests/directory/test_forms.py`
  - `tests/directory/test_formset_services.py`
  - `tests/directory/test_audit.py`
- **Entregable:** servicios transaccionales de alta/edición, asignación de folio, validación de permiso de escritura, formulario principal, formsets de contactos/cuentas, ignorado de filas vacías y auditoría de éxito/fallo sin datos sensibles.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** servicios y formularios probados sin persistencia parcial; cualquier fallo eleva a revisión humana.

## - [x] T03 — Listado, búsqueda, filtros y detalle

- **Estado:** COMPLETED — gate AUTO con veredicto `APPROVED` confirmatorio del Reviewer independiente y aprobación del Product Owner (2026-12-10); `make check-prod && make verify` verdes (313 pruebas, cobertura 96 %).
- **Gate:** AUTO si todas las verificaciones están verdes.
- **Dependencias:** T02 `COMPLETED`.
- **allowed_files:**
  - `apps/directory/selectors.py`
  - `apps/directory/views.py`
  - `apps/directory/urls.py`
  - `config/urls.py`
  - `templates/base.html`
  - `templates/directory/list.html`
  - `templates/directory/detail.html`
  - `tests/directory/test_views_access.py`
  - `tests/directory/test_search_filters.py`
- **Entregable:** namespace `directory`, listado y detalle autenticados, búsqueda general, filtros combinables, paginación de 25, enlace de navegación condicionado por permisos y auditoría de consultas/denegaciones.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** rutas protegidas, filtros/paginación correctos y consultas auditadas sin bucles.

## - [x] T04 — Alta y edición con contactos y cuentas

- **Estado:** COMPLETED — veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner (2026-12-10). Corrección de H-01 y H-02 implementada y verificada: `make check-prod && make verify` verdes (342 pruebas, cobertura 96 %). Validación manual del Product Owner: «Nuevo registro» y «Editar» visibles en el Directorio; la eliminación corresponde a T05.
- **Gate:** HUMANO — operaciones de escritura y permisos.
- **Dependencias:** T03 `COMPLETED`.
- **allowed_files:**
  - `apps/directory/forms.py`
  - `apps/directory/views.py`
  - `apps/directory/urls.py`
  - `templates/directory/form.html`
  - `templates/directory/list.html`
  - `templates/directory/detail.html`
  - `templates/directory/_contact_formset.html`
  - `templates/directory/_bank_account_formset.html`
  - `static/directory/formset.js`
  - `tests/directory/test_views_create_edit.py`
  - `tests/directory/test_formsets.py`
  - `tests/directory/test_ui_actions.py`
- **Entregable:** formularios GET/POST de alta y edición con secciones responsivas, formsets de contactos/cuentas, agregar/quitar filas, validación completa, escritura atómica, trazabilidad de actor y auditoría. Incluye la corrección de los hallazgos del Reviewer:
  - **H-01 — Puntos de entrada y acciones visibles:** añadir en `templates/directory/list.html` el botón «Nuevo registro» hacia `directory:create` condicionado por `{% if perms.directory.add_directoryentry %}` y la acción «Editar» por fila hacia `directory:edit` condicionada por `{% if perms.directory.change_directoryentry %}`; añadir en `templates/directory/detail.html` el botón «Editar» condicionado por `{% if perms.directory.change_directoryentry %}`. La acción «Eliminar» no se añade aquí: pertenece a T05 y requiere `delete_directoryentry`.
  - **H-02 — Evento único de auditoría de fallo:** elegir una sola capa para auditar el fallo de validación de escritura. Decisión: el servicio (`apps/directory/services.py`) es la única capa que audita `ValidationError`; la vista deja de llamar a `_record_invalid_form(...)` dentro del `except ValidationError` de `entry_create` y `entry_edit`, conservando ese registro solo en la rama de formularios inválidos (donde el servicio no se invoca). Añadir una prueba que fuerce un `ValidationError` desde la ruta del servicio y verifique que existe exactamente un evento `FAILURE`.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** alta mínima y completa, edición y gestion de filas relacionadas verdes; acciones de alta y edición visibles según rol (Administrador/Editor las ven, Visor no) y denegaciones de servidor que siguen respondiendo 403 y auditándose; exactamente un evento de fallo por operación; `READY_FOR_REVIEW`.

## - [x] T05 — Eliminación y protección de integridad

- **Estado:** COMPLETED — veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner (2026-12-10). `make check-prod && make verify` verdes: 359 pruebas, cobertura 96 %; eliminación solo POST exclusiva de Administrador, cascada de contactos/cuentas, captura preparada de `PROTECT` y auditoría persistente.
- **Gate:** HUMANO — eliminación de datos.
- **Dependencias:** T04 `COMPLETED`.
- **allowed_files:**
  - `apps/directory/services.py`
  - `apps/directory/views.py`
  - `apps/directory/urls.py`
  - `templates/directory/list.html`
  - `templates/directory/detail.html`
  - `templates/directory/delete_confirm.html`
  - `tests/directory/test_delete_service.py`
  - `tests/directory/test_views_delete.py`
- **Entregable:** confirmación GET y eliminación solo POST, permiso exclusivo de Administrador, borrado en cascada de contactos/cuentas, auditoría persistente y captura preparada de relaciones `PROTECT` para Pagos.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** Editor/Visor denegados, errores auditados y eventos de eliminación conservados; `READY_FOR_REVIEW`.

## - [x] T06 — Integración, humo y documentación

- **Estado:** COMPLETED — veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner (2026-12-10). `make smoke && make verify && make check-prod` verdes: 369 pruebas, cobertura 96 %, humo de Directorio con 6 pruebas verdes; sin residuos ni secretos.
- **Gate:** HUMANO — integración, migraciones y datos.
- **Dependencias:** T05 `COMPLETED`.
- **allowed_files:**
  - `scripts/smoke.sh`
  - `Makefile`
  - `README.md`
  - `tests/smoke/test_directory.py`
  - `tests/smoke/test_verify_controls.py`
- **Entregable:** humo aislado de Directorio para catálogo, permisos, alta, búsqueda, edición, contactos/cuentas, eliminación y auditoría; documentación actualizada; verificación integral.
- **Verify:** `make smoke && make verify && make check-prod`.
- **Cierre esperado:** todas las verificaciones verdes, sin datos residuales ni secretos; `READY_FOR_REVIEW`.

## - [x] T07 — Auditoría independiente de cierre

- **Estado:** COMPLETED — veredicto `APPROVED` del Reviewer independiente, sin modificar archivos durante la revisión, y aprobación explícita del Product Owner el 2026-12-10. Evidencia de cierre: CA-01 a CA-14 auditados; `make smoke && make verify && make check-prod` verdes (369 pruebas, cobertura 96 %, humo de Directorio con 6 pruebas verdes); sin secretos, residuos ni archivos fuera de `allowed_files`.
- **Gate:** HUMANO — revisión y cierre de feature.
- **Dependencias:** T06 `COMPLETED`.
- **Responsable:** Reviewer, en contexto independiente y sin permisos de escritura.
- **allowed_files:** `[]`.
- **Entregable:** auditoría de CA-01 a CA-14, matriz de permisos, folio, catálogo, búsqueda, formularios relacionados, eliminación, auditoría, migraciones, secretos y `allowed_files`; veredicto `APPROVED` o `REJECTED`.
- **Verify:** `make verify && make check-prod`, además de inspección estática y de la evidencia de `make smoke` registrada en T06.
- **Cierre esperado:** veredicto `APPROVED` y aprobación explícita del Product Owner; solo entonces T07 y la feature quedan `COMPLETED`.

## Autorización de arranque

La primera llamada a `/start-task` solo podrá ocurrir después de que el Product Owner autorice este documento y `plan.md`. Al arrancar, `progress/current-task.json` apuntará a T01 y sus `allowed_files`.

Cada tarea se implementa en una sesión Worker independiente. Los gates humanos se revisan en una sesión independiente de Reviewer y el Lead Planner ejecuta el segundo cierre. T07 será abierta por el Lead Planner y auditada por el Reviewer sin modificar archivos.
