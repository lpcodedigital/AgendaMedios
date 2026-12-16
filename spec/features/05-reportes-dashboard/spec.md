# Feature 05 — Reportes y dashboard

- **Estado:** APROBADO.
- **Cierre de la feature:** COMPLETED — Product Owner, 2026-12-15 (reportes filtrados y exportación Excel/PDF diferidos a una feature futura).
- **Fecha:** 2026-12-15.
- **Aprobada por:** Product Owner, 2026-12-15.
- **Dependencia:** `04-pagos` — `COMPLETED`.
- **Constitución:** `spec/constitution/mission.md`, `roadmap.md` y `tech-stack.md`.

## 0. Origen y regularización

El primer corte de esta feature —dashboard inicial y navegación con sidebar— se
implementó el 2026-12-15 como **cambio auxiliar de emergencia fuera del flujo
SDD**, autorizado expresamente por el Product Owner. Esta especificación lo
formaliza de forma retroactiva y deja constancia transparente de esa origen en
`progress/history.md`. Por decisión del Product Owner (2026-12-15), el resto del
alcance original (reportes filtrados y exportación Excel/PDF) se difiere a una
feature futura y no forma parte de esta feature.

El avance de configuración `CSRF_TRUSTED_ORIGINS` (usado para el túnel ngrok de
demostración) **no forma parte de esta feature**: queda documentado como avance
auxiliar y se formalizará en la fase `06-produccion`.

## 1. Objetivo

Entregar el dashboard inicial que se muestra tras iniciar sesión y una navegación
consistente con sidebar responsivo. Los reportes filtrados y la exportación a
Excel/PDF quedaron diferidos a una feature futura por decisión del Product Owner.

## 2. Por qué

Los módulos de Directorio y Pagos ya están completos, pero el usuario aterriza en
una página mínima y la navegación superior agrupa enlaces sin jerarquía. Esta
feature ofrece una portada con indicadores por periodo y una navegación agrupada
que escala a móvil y escritorio, y deja el antecedente para los reportes
exportables, que se atenderán en una feature futura.

## 3. Alcance

### Dentro

- Dashboard como primera vista tras iniciar sesión (`accounts:home`).
- Indicadores: total de reporteros, total de medios, total general de pagos,
  monto total pagado en el año actual, monto total pagado en el mes actual y
  resumen del mes actual (cantidad de pagos y monto total).
- Gráfica mensual de monto pagado durante el año actual.
- Gráfica mensual de cantidad de pagos durante el año actual.
- Navegación tipo sidebar con botón hamburguesa en móvil y grupos:
  - **Dashboard** (solo).
  - **Mi perfil**: nombre del usuario, cambiar contraseña y cerrar sesión.
  - **Bitácora**: Directorio y Pagos.
  - **Configuración**: Usuarios y Auditoría.
- Visibilidad de opciones condicionada por permisos; el rol Visor ve montos.
- Diseño responsivo para móvil y escritorio.
- Pruebas, verificación y documentación.

### Fuera

- Reportes filtrados por periodo y exportación a Excel/PDF: diferidos por
  decisión del Product Owner (2026-12-15) a una feature futura; no forman parte
  de esta feature ni de su cierre.
- Nuevas dependencias; se reutilizan Bootstrap 5.3.9 y Chart.js 4.6.3 ya
  vendorizados.
- Cambios en modelos, migraciones o reglas de negocio de Directorio o Pagos.
- Cambios en autenticación, roles, permisos o auditoría de operaciones.
- Nuevos campos o importación de datos.
- Despliegue en producción (fase `06-produccion`).
- Configuración de orígenes confiables CSRF y túnel ngrok (avance auxiliar de
  `06-produccion`).

## 4. Datos considerados

| Indicador | Definición |
|---|---|
| Total de reporteros | Registros de Directorio con tipo `REPORTERO`. |
| Total de medios | Registros de Directorio con tipo `MEDIO`. |
| Total general de pagos | Todos los pagos registrados, sin filtro de periodo. |
| Monto del año actual | Suma de `amount` de pagos con `period_year` igual al año en curso. |
| Monto del mes actual | Suma de `amount` de pagos con `period_year` y `period_month` iguales al año y mes en curso. |
| Gráfica de monto mensual | Suma de `amount` por `period_month` del año en curso (12 puntos, ceros incluidos). |
| Gráfica de cantidad mensual | Conteo de pagos por `period_month` del año en curso (12 puntos, ceros incluidos). |
| Resumen del mes actual | Conteo de pagos y suma de `amount` del año y mes en curso. |

## 5. Reglas de negocio

### RN-01 — Base temporal por periodo

Los indicadores anuales y mensuales se calculan sobre `period_year` y
`period_month` del pago, no sobre `deposit_date`. El año y mes en curso se
obtienen con `timezone.localdate()` según `TIME_ZONE`.

### RN-02 — Permisos

Los indicadores de Directorio requieren `directory.view_directoryentry`; los de
Pagos requieren `payments.view_payment`. El rol Visor puede ver los montos. Un
usuario sin módulos asignados ve el dashboard sin enlaces de módulos y con un
aviso.

### RN-03 — Solo lectura

El dashboard no modifica datos ni genera eventos de auditoría; es una consulta
de presentación, igual que la portada anterior.

### RN-04 — Navegación agrupada

El sidebar muestra solo las opciones permitidas por los permisos del usuario y
oculta un grupo completo cuando no tiene ninguna opción visible. La página de
inicio de sesión no muestra sidebar.

### RN-05 — Responsividad

En escritorio el sidebar es fijo y en móvil se abre como panel deslizable desde
el botón hamburguesa. Las gráficas y tarjetas se apilan en pantallas pequeñas.

### RN-06 — Sin dependencias nuevas

Se utilizan Bootstrap 5.3.9 y Chart.js 4.6.3 ya vendorizados. Los datos de las
gráficas se incrustan con `json_script` y se dibujan con JavaScript propio.

## 6. Criterios de aceptación

| ID | Criterio |
|---|---|
| CA-01 | Tras iniciar sesión se muestra el dashboard en `accounts:home`. |
| CA-02 | Los cinco indicadores numéricos coinciden con los registros de prueba. |
| CA-03 | Las dos series mensuales tienen 12 puntos y coinciden con los pagos del año actual. |
| CA-04 | El resumen del mes muestra cantidad y monto correctos. |
| CA-05 | El sidebar presenta los grupos Dashboard, Mi perfil, Bitácora y Configuración con las opciones indicadas. |
| CA-06 | Mi perfil muestra el nombre del usuario y permite cambiar contraseña y cerrar sesión (POST). |
| CA-07 | Las opciones de Bitácora y Configuración respetan los permisos del rol; el Visor ve montos y no ve Configuración. |
| CA-08 | La interfaz es responsiva: sidebar fijo en escritorio y offcanvas con hamburguesa en móvil. |
| CA-09 | El login y las páginas anónimas se muestran sin sidebar. |
| CA-10 | Las pruebas existentes de acceso y navegación siguen en verde y hay pruebas nuevas del dashboard y del layout. |
| CA-11 | `scripts/verify.sh` y `make check-prod` terminan correctamente. |

## 7. Alcance diferido

Por decisión del Product Owner (2026-12-15), los reportes filtrados por periodo
y la exportación a Excel/PDF quedaron diferidos a una feature futura. No forman
parte de esta feature ni de su cierre; se planificarán conforme al harness
cuando el Product Owner los autorice.
