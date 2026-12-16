# Tareas — Feature 05: Reportes y dashboard

- **Estado del documento:** AUTORIZADO PARA EJECUCIÓN — Product Owner, 2026-12-15.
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

## Tareas pendientes de planificación

Los reportes filtrados por periodo y la exportación a Excel/PDF se definirán en
este archivo después de cerrar T01, conforme a la especificación y al harness.
No se planifican ni ejecutan antes de ese cierre.
