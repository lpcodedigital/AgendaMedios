# Tareas — Feature 05: Reportes y dashboard

- **Estado del documento:** COMPLETADA — Product Owner, 2026-12-15 (reportes y exportaciones diferidos a una feature futura).
- **Fecha:** 2026-12-15.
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

## - [x] T01 — Dashboard inicial y navegación con sidebar

- **Estado:** COMPLETED — cerrada el 2026-12-15 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO. Regularizada el 2026-12-15 tras su implementación como cambio auxiliar de emergencia autorizado y verificada con `make check-prod && make verify` (607 pruebas, cobertura 96 %; Ruff y Django checks correctos; único aviso conocido `security.W004`).
- **Gate:** HUMANO — interfaz, permisos y navegación.
- **Dependencias:** especificación y plan autorizados.
- **Origen:** implementación anticipada fuera del flujo SDD, formalizada por `spec.md` y `plan.md`; registrada en `progress/history.md`.
- **allowed_files:**
  - `apps/accounts/views.py`
  - `apps/core/dashboard.py`
  - `templates/base.html`
  - `templates/accounts/dashboard.html`
  - `templates/accounts/home.html` (eliminado por quedar sin uso)
  - `static/css/app.css`
  - `static/js/app.js`
  - `static/js/dashboard.js`
  - `tests/accounts/test_dashboard.py`
- **Entregable:** dashboard como vista inicial tras login con indicadores de Directorio y Pagos, gráficas mensuales del año actual, resumen del mes; navegación con sidebar responsivo (fijo en escritorio, offcanvas con hamburguesa en móvil) y grupos Dashboard, Mi perfil, Bitácora y Configuración condicionados por permisos; pruebas y documentación.
- **Verify:** `make check-prod && make verify`.
- **Cierre esperado:** dashboard y navegación responsivos, permisos correctos y verificación verde; `COMPLETED` tras veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner.

## Alcance diferido

Por decisión del Product Owner (2026-12-15), los reportes filtrados por periodo
y la exportación a Excel/PDF quedaron diferidos a una feature futura. No forman
parte de esta feature; no hay tareas pendientes en la fase 5 y se planificarán
conforme al harness cuando el Product Owner los autorice.
