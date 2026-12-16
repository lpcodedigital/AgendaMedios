# Plan técnico — Feature 05: Reportes y dashboard

- **Estado:** AUTORIZADO PARA EJECUCIÓN — Product Owner, 2026-12-15.
- **Fecha:** 2026-12-15.
- **Especificación aprobada:** `spec.md`.
- **Feature previa:** `04-pagos` — `COMPLETED`.
- **Stack autorizado:** `spec/constitution/tech-stack.md`.

## 1. Resultado técnico

Incorporar el dashboard inicial y la navegación con sidebar sobre la aplicación
existente, reutilizando Django Templates, Bootstrap 5.3.9, Chart.js 4.6.3,
permisos nativos y la puerta de verificación. No se añaden dependencias ni
migraciones.

## 2. Origen y alcance de la regularización

El primer corte (T01) ya fue implementado como cambio auxiliar autorizado por el
Product Owner y esta documentación lo regulariza. El plan describe el diseño
resultante para que la tarea pueda auditarse y cerrarse con el flujo ordinario.
Por decisión del Product Owner (2026-12-15), los reportes filtrados y la
exportación Excel/PDF quedaron diferidos a una feature futura y no forman parte
del alcance de esta feature.

## 3. Diseño

### 3.1 Métricas — `apps/core/dashboard.py`

- `build_dashboard_context(user, today=None)` devuelve un diccionario con:
  - `current_year`, `current_month`.
  - `reporters_count`, `media_count`: conteos de `DirectoryEntry` por `kind`.
  - `payments_count`: total general de `Payment`.
  - `year_amount`, `month_amount`, `month_payments_count`.
  - `dashboard_data`: etiquetas de los 12 meses y las series `monthly_amounts`
    y `monthly_counts`, con ceros para meses sin pagos.
- Uso de `Payment.objects.filter(period_year=year).values("period_month")
  .annotate(total=Sum("amount"), count=Count("id"))`, una sola consulta agregada.
- `today` se obtiene con `timezone.localdate()`. El parámetro `today` queda
  disponible para pruebas deterministas.
- Sin auditoría y sin escrituras.

### 3.2 Vista — `apps/accounts/views.py`

- `home` (decorada con `login_required`) construye el contexto con
  `build_dashboard_context`, añade `role` con `get_user_role` y renderiza
  `templates/accounts/dashboard.html`.
- Se conserva la ruta `accounts:home`, que ya es `LOGIN_REDIRECT_URL` y destino
  de la raíz.

### 3.3 Plantilla y navegación — `templates/base.html`

- Layout de aplicación con `sidebar` (`offcanvas-lg offcanvas-start`) y área
  principal.
- En escritorio el sidebar es fijo (`sticky`, 100vh); en móvil se abre mediante
  el botón hamburguesa de la barra superior.
- Grupos del sidebar:
  - **Dashboard** → `accounts:home`.
  - **Mi perfil** → nombre del usuario, `accounts:password_change` y cierre de
    sesión por POST con CSRF.
  - **Bitácora** → `directory:list` y `payments:list`, condicionados por
    `perms.directory.view_directoryentry` y `perms.payments.view_payment`.
  - **Configuración** → `accounts:user_list` y `audit:event_list`,
    condicionados por `perms.accounts.manage_users` y `perms.audit.view_audit`.
- Un grupo se oculta completo si el usuario no tiene ninguna de sus opciones.
- Estado activo con `request.resolver_match.app_name`/`url_name`, clase `active`
  y `aria-current="page"`.
- Las páginas anónimas (login) se renderizan sin sidebar.
- Se añaden bloques `extra_css` y `extra_js` para cargar recursos por página.

### 3.4 Dashboard — `templates/accounts/dashboard.html`

- Tarjetas de indicadores condicionadas por permisos.
- Gráficas de monto y cantidad mensuales cargando Chart.js y `dashboard.js` en
  `extra_js`.
- Resumen del mes actual con cantidad y monto.
- Datos incrustados con `json_script` para evitar scripts inline con datos.

### 3.5 Estáticos

- `static/css/app.css`: estilos del shell, sidebar, perfil, grupos, estado
  activo, topbar móvil, tarjeta de login centrada y contenedor de gráficas.
- `static/js/app.js`: cierra el offcanvas al navegar en móvil.
- `static/js/dashboard.js`: dibuja las gráficas con Chart.js usando los datos
  del `json_script`, formato de moneda `es-MX` y ejes sin leyenda.
- `templates/accounts/dashboard.html` sustituye a la antigua
  `templates/accounts/home.html`, que se elimina por quedar sin uso.

### 3.6 Temática y accesibilidad

- Se respeta la paleta y componentes de Bootstrap con variables CSS propias.
- Se usan `aria-label`, `aria-controls`, `aria-expanded` y `aria-current`.
- Animaciones desactivadas con `prefers-reduced-motion`.

## 4. Pruebas

- `tests/accounts/test_dashboard.py`:
  - Conteos y montos con base en `period_year`/`period_month`.
  - Series mensuales de 12 posiciones.
  - Visibilidad de montos para el rol Visor.
  - Grupos del menú por rol y ausencia de Configuración para el Visor.
  - Usuario sin roles sin enlaces de módulos.
- Se conservan las pruebas existentes de autenticación, sesiones y acceso que
  dependen del contenido de `accounts:home`.

## 5. Verificación

- `make check-prod && make verify`.
- La regularización se respalda con la verificación ejecutada el 2026-12-15:
  Ruff lint/format correctos, `manage.py check` sin hallazgos, sin migraciones
  pendientes, **607 pruebas aprobadas** con cobertura **96 %** y
  `make check-prod` correcto (aviso conocido `security.W004` de HSTS).

## 6. Riesgos y mitigaciones

- Cambio transversal en `base.html`: cubierto por las pruebas de acceso,
  autenticación y el humo de seguridad existentes.
- Permisos del menú: se mantiene el mismo gating por `perms.*` que usaban los
  tests de Directorio y Pagos sobre `accounts:home`.
- Caché del navegador en la interfaz: cambios solo de estáticos; recarga forzada
  si es necesario.
- La configuración `CSRF_TRUSTED_ORIGINS` y el túnel ngrok no pertenecen a esta
  feature y quedan como avance documentado para `06-produccion`.
