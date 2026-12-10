# Tareas — Feature 02: Usuarios y seguridad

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

## - [x] T01 — Modelo de perfil y roles

- **Estado:** COMPLETED.
- **Gate:** HUMANO — modelo de usuarios, roles y migraciones.
- **Dependencias:** feature 01 `COMPLETED`; especificación y plan autorizados.
- **allowed_files:**
  - `apps/accounts/__init__.py`
  - `apps/accounts/apps.py`
  - `apps/accounts/models.py`
  - `apps/accounts/roles.py`
  - `apps/accounts/migrations/__init__.py`
  - `apps/accounts/migrations/0001_initial.py`
  - `config/settings/base.py`
  - `tests/accounts/__init__.py`
  - `tests/accounts/conftest.py`
  - `tests/accounts/test_models.py`
  - `tests/accounts/test_roles.py`
- **Entregable:** aplicación `accounts`, `UserProfile` con campos técnicos aprobados, permiso `accounts.manage_users`, grupos Administrador/Editor/Visor y sincronización idempotente de permisos mediante `post_migrate`.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** migración en base limpia, perfiles, permisos de grupo y pruebas verdes; `READY_FOR_REVIEW`.

## - [x] T02 — Base de auditoría append-only

- **Estado:** COMPLETED.
- **Gate:** HUMANO — modelo de auditoría y migraciones.
- **Dependencias:** T01 `COMPLETED`.
- **allowed_files:**
  - `apps/audit/__init__.py`
  - `apps/audit/apps.py`
  - `apps/audit/models.py`
  - `apps/audit/services.py`
  - `apps/audit/signals.py`
  - `apps/audit/migrations/__init__.py`
  - `apps/audit/migrations/0001_initial.py`
  - `apps/accounts/roles.py`
  - `config/settings/base.py`
  - `tests/audit/__init__.py`
  - `tests/audit/conftest.py`
  - `tests/audit/test_models.py`
  - `tests/audit/test_events.py`
  - `tests/audit/test_auth_signals.py`
  - `tests/accounts/test_roles.py`
- **Entregable:** `AuditEvent` con permiso `audit.view_audit`, servicio central sin secretos, señales de login/logout/fallo, índices, eventos de éxito/fallo y pruebas de que escribir eventos no genera bucles.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** migración de auditoría, eventos de autenticación probados y permisos de grupo actualizados; `READY_FOR_REVIEW`.

## - [x] T03 — Autenticación y sesiones

- **Estado:** COMPLETED.
- **Gate:** HUMANO — autenticación y sesiones.
- **Dependencias:** T02 `COMPLETED`.
- **allowed_files:**
  - `apps/accounts/apps.py`
  - `apps/accounts/forms.py`
  - `apps/accounts/middleware.py`
  - `apps/accounts/services.py`
  - `apps/accounts/signals.py`
  - `apps/accounts/views.py`
  - `apps/accounts/urls.py`
  - `apps/core/views.py`
  - `config/settings/base.py`
  - `config/urls.py`
  - `templates/base.html`
  - `templates/accounts/login.html`
  - `templates/accounts/home.html`
  - `tests/accounts/test_auth.py`
  - `tests/accounts/test_sessions.py`
  - `tests/core/test_health.py`
  - `tests/audit/test_auth_signals.py`
- **Entregable:** login/logout, home autenticado, protección global con excepción explícita de salud y login, versión de sesión, expulsión de usuarios inactivos, pantalla de cambio obligatorio coordinada y mensajes genéricos de error.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** autenticación privada, redirecciones, sesiones invalidadas y auditoría de acceso verdes; `READY_FOR_REVIEW`.

## - [x] T04 — Contraseñas y cambio obligatorio

- **Estado:** COMPLETED.
- **Gate:** HUMANO — credenciales y flujo de contraseñas.
- **Dependencias:** T03 `COMPLETED`.
- **allowed_files:**
  - `apps/accounts/password_forms.py`
  - `apps/accounts/password_services.py`
  - `apps/accounts/password_views.py`
  - `apps/accounts/middleware.py`
  - `apps/accounts/urls.py`
  - `config/settings/base.py`
  - `templates/base.html`
  - `templates/accounts/password_change.html`
  - `templates/accounts/password_reset_temporary.html`
  - `tests/accounts/test_passwords.py`
  - `tests/accounts/test_sessions.py`
- **Entregable:** validadores nativos, cambio propio, conservación de sesión actual, restablecimiento administrativo directo, temporal mostrada una sola vez, cambio obligatorio y pruebas de credenciales/URLs/logs sin secretos. Se implementa antes de la administración de usuarios para que una cuenta creada con cambio obligatorio siempre tenga ruta disponible.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** contraseñas temporal/antigua invalidada, cambio forzado efectivo y evidencia sin valores sensibles; `READY_FOR_REVIEW`.

## - [x] T05 — Administración de usuarios y roles

- **Estado:** COMPLETED.
- **Gate:** HUMANO — autorización y modelo de usuarios.
- **Dependencias:** T04 `COMPLETED`.
- **allowed_files:**
  - `apps/accounts/forms.py`
  - `apps/accounts/services.py`
  - `apps/accounts/password_services.py`
  - `apps/accounts/views.py`
  - `apps/accounts/urls.py`
  - `templates/base.html`
  - `templates/accounts/user_list.html`
  - `templates/accounts/user_detail.html`
  - `templates/accounts/user_form.html`
  - `templates/accounts/password_reset_temporary.html`
  - `tests/accounts/test_user_management.py`
  - `tests/accounts/test_roles.py`
  - `tests/accounts/test_user_credentials.py`
- **Entregable:** listado, detalle, alta, edición, asignación de un único rol, desactivación y reactivación por POST; creación mediante temporal mostrada una vez y cambio obligatorio; permisos de servidor; bloqueo de autodesactivación y pérdida del último administrador; auditoría de éxitos/fallos.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** matriz Administrador/Editor/Visor comprobada en rutas y acciones; operaciones transaccionales y protegidas; `READY_FOR_REVIEW`.

## - [x] T06 — Consulta de auditoría y cuentas iniciales

- **Estado:** COMPLETED.
- **Gate:** HUMANO — credenciales, aprovisionamiento y consulta administrativa.
- **Dependencias:** T05 `COMPLETED`.
- **allowed_files:**
  - `apps/audit/views.py`
  - `apps/audit/urls.py`
  - `apps/audit/services.py`
  - `apps/accounts/management/__init__.py`
  - `apps/accounts/management/commands/__init__.py`
  - `apps/accounts/management/commands/provision_initial_users.py`
  - `config/urls.py`
  - `templates/base.html`
  - `templates/audit/event_list.html`
  - `templates/audit/event_detail.html`
  - `.env.example`
  - `Makefile`
  - `README.md`
  - `tests/audit/test_views.py`
  - `tests/accounts/test_provision.py`
- **Entregable:** consulta de auditoría exclusiva de administradores, filtros simples, eventos de consulta sin bucles, comando inicial idempotente sin secretos y objetivo `make provision`.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** auditoría consultable e inmutable, tres cuentas iniciales con roles correctos y sin cambio obligatorio; `READY_FOR_REVIEW`.

## - [x] T07 — Integración y humo de seguridad

- **Estado:** COMPLETED.
- **Gate:** HUMANO — integración, migraciones y seguridad.
- **Dependencias:** T06 `COMPLETED`.
- **allowed_files:**
  - `scripts/smoke.sh`
  - `scripts/verify.sh`
  - `Makefile`
  - `README.md`
  - `tests/smoke/test_authentication.py`
  - `tests/smoke/test_verify_controls.py`
- **Entregable:** humo de protección, login, cuentas iniciales, roles, cambio obligatorio y auditoría; verificación completa sin usar secretos reales; documentación actualizada.
- **Verify:** `make smoke && make verify && make check-prod`.
- **Cierre esperado:** todas las verificaciones verdes, migraciones y pruebas aisladas, sin datos residuales ni secretos; `READY_FOR_REVIEW`.

## - [x] T08 — Auditoría independiente de cierre

- **Estado:** COMPLETED — veredicto `APPROVED` del Reviewer independiente y cierre de la feature `02-usuarios-seguridad` aprobados por el Product Owner el 2026-12-10.
- **Gate:** HUMANO — revisión y cierre de feature.
- **Dependencias:** T07 `COMPLETED`.
- **Responsable:** Reviewer, en contexto independiente y sin permisos de escritura.
- **allowed_files:** `[]`.
- **Entregable:** auditoría de CA-01 a CA-13, matriz de permisos, contraseñas, sesiones, auditoría, migraciones, secretos, `allowed_files` e historial; veredicto `APPROVED` o `REJECTED`.
- **Verify:** `make verify && make check-prod`, además de inspección estática y de la evidencia de `make smoke` registrada en T07.
- **Cierre esperado:** veredicto `APPROVED` y aprobación explícita del Product Owner; solo entonces T08 y la feature quedan `COMPLETED`.

## Autorización de arranque

La primera llamada a `/start-task` solo podrá ocurrir después de que el Product Owner autorice este documento y `plan.md`. Al arrancar, `progress/current-task.json` apuntará a T01 y sus `allowed_files`.

Cada tarea se implementa en una sesión Worker independiente. Los gates humanos se revisan en una sesión independiente de Reviewer y el Lead Planner ejecuta el segundo cierre. T08 será abierta por el Lead Planner y auditada por el Reviewer sin modificar archivos.
