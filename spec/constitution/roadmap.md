# Roadmap y fases de AgendaMedios

- **Estado:** aprobado por el Product Owner.
- **Fecha:** 2026-12-09.
- **Responsable de mantenimiento:** Lead Planner.

## 1. Naturaleza del roadmap

Este documento define una cadena de dependencias y compuertas, no un cronograma. Solo se trabajará en la feature activa. No se generarán el plan ni las tareas de una feature antes de aprobar su `spec.md`, ni se planificará la siguiente hasta cerrar formalmente la anterior.

## 2. Definición global de listo

Una fase está lista cuando:

1. Su especificación fue aprobada por el Product Owner.
2. Sus tareas permanecieron dentro de `allowed_files`.
3. Todos sus criterios de aceptación tienen evidencia verificable.
4. `scripts/verify.sh` terminó correctamente.
5. El Reviewer independiente emitió `APPROVED`.
6. El Product Owner aprobó el cierre y los gates de riesgo.
7. `progress/history.md` contiene las evidencias y aprobaciones.

## 3. Cadena de fases

| Fase | Feature | Propósito y dependencia | Estado |
|---|---|---|---|
| 0 | Gobierno y harness | OpenCode, Context7, agentes, contrato operativo y constitución. No depende de código de producto. | **COMPLETADA** |
| 1 | `01-base-proyecto` | Base Django/PostgreSQL, Docker Compose multientorno, configuración segura y verificación central. Depende de la fase 0. | **COMPLETADA** |
| 2 | `02-usuarios-seguridad` | Autenticación, roles, cuentas iniciales, usuarios, restablecimientos y base de auditoría. Depende de la base verificada. | **COMPLETADA — T01 a T08 completadas; veredicto `APPROVED` y aprobación del Product Owner (2026-12-10)** |
| 3 | `03-directorio` | Gestión, búsqueda y consulta del Directorio. Depende de usuarios, permisos y auditoría. | **COMPLETADA — T01 a T07 completadas; veredicto `APPROVED` y aprobación del Product Owner (2026-12-10)** |
| 4 | `04-pagos` | Pagos, periodos, evidencias, carga móvil y advertencias. Depende del Directorio. | **COMPLETADA — T01 a T08 completadas; veredicto `APPROVED` y aprobación del Product Owner (2026-12-11)** |
| 5 | `05-reportes-dashboard` | Reportes filtrados, Excel/PDF e indicadores por periodo. Depende de Directorio y Pagos. | **COMPLETADA — T01 (dashboard inicial y navegación con sidebar) completada con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner (2026-12-15); reportes filtrados y exportación Excel/PDF diferidos a una feature futura por decisión del Product Owner (2026-12-15)** |
| 6 | `06-produccion` | Endurecimiento, despliegue en VPS, reverse proxy, HTTPS y validación de producción. Depende de todas las funciones aprobadas. | PENDIENTE |

Los nombres de las features futuras podrán precisarse antes de su especificación, pero no su orden ni dependencias sin aprobación.

## 4. Criterios de cierre por fase

### Fase 0 — Gobierno y harness

- Agentes reconocidos con sus modelos y permisos.
- Context7 conectado y skill disponible.
- Constitución aprobada y punteros de progreso inicializados.
- Sin código de producto ni secretos en archivos.

### Fase 1 — Base del proyecto

- Los entornos development y testing arrancan y se verifican localmente.
- PostgreSQL persiste datos y presenta healthcheck funcional.
- La configuración production es validable sin desplegarla.
- Dependencias autorizadas y bloqueadas.
- `scripts/verify.sh` ejecuta calidad, pruebas, migraciones, configuración y seguridad.

### Fase 2 — Usuarios y seguridad

- Acceso privado y permisos por rol comprobados.
- Cuentas iniciales provisionadas sin contraseñas en el repositorio.
- Restablecimiento temporal y cambio obligatorio verificados.
- Auditoría base disponible para las features posteriores.

### Fase 3 — Directorio

- CRUD autorizado, búsqueda, filtros, contactos, cuentas y catálogos geográficos aprobados.
- Trazabilidad y auditoría comprobadas.
- Exportaciones de este módulo se cierran en la fase 5, salvo cambio aprobado.

### Fase 4 — Pagos

- Registro de pagos realizados, periodos y advertencias verificados.
- Evidencias opcionales JPG/PNG/PDF protegidas.
- Flujo responsivo de cámara, vista previa, retoma y archivos validado.

### Fase 5 — Reportes y dashboard

- Filtros y cálculos por periodo contrastados con datos de prueba.
- Excel y PDF se abren correctamente y respetan permisos.
- Indicadores y gráficas coinciden con los registros fuente.

### Fase 6 — Producción

- Configuración de producción y secretos aprobados.
- HTTPS, hosts, archivos estáticos y evidencias protegidas verificados.
- Despliegue y prueba de humo en VPS aprobados.
- Se confirma que los respaldos existentes del VPS cubren base de datos y volúmenes, sin implementar otro sistema.

## 5. Puertas de liberación

No se desplegará producción hasta cerrar las fases 1–5. Los cambios posteriores al roadmap requieren una nueva aprobación y un registro fechado que identifique la decisión reemplazada.

## Registro de cambios

- **2026-12-09:** documento inicial derivado del alcance y la secuencia aprobados. No reemplaza un roadmap anterior.
- **2026-12-10:** se actualiza el estado de la fase 2 de «EN EJECUCIÓN — T01 y T02 completadas; T03 pendiente» a «EN EJECUCIÓN — T01 a T05 completadas; T06 pendiente», tras el cierre aprobado de T03, T04 y T05. Reemplaza solo el estado de la fase 2; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 2 de «EN EJECUCIÓN — T01 a T05 completadas; T06 pendiente» a «EN EJECUCIÓN — T01 a T06 completadas; T07 pendiente», tras el cierre aprobado de T06. Reemplaza solo el estado de la fase 2; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 2 de «EN EJECUCIÓN — T01 a T06 completadas; T07 pendiente» a «EN EJECUCIÓN — T01 a T07 completadas; T08 (auditoría independiente de cierre) en curso», tras el cierre aprobado de T07. Reemplaza solo el estado de la fase 2; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 2 de «EN EJECUCIÓN — T01 a T07 completadas; T08 (auditoría independiente de cierre) en curso» a «COMPLETADA — T01 a T08 completadas; veredicto `APPROVED` y aprobación del Product Owner (2026-12-10)», tras el cierre aprobado de T08 y de la feature `02-usuarios-seguridad`. Reemplaza solo el estado de la fase 2; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 3 de «LISTA PARA EJECUCIÓN — T01 autorizada» a «EN EJECUCIÓN — T01 completada; T02 pendiente», tras el cierre aprobado de T01 y la autorización de apertura de T02. Reemplaza solo el estado de la fase 3; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 3 de «EN EJECUCIÓN — T01 completada; T02 pendiente» a «EN EJECUCIÓN — T01 y T02 completadas; T03 pendiente», tras el cierre aprobado de T02 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner. Reemplaza solo el estado de la fase 3; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 3 de «EN EJECUCIÓN — T01 y T02 completadas; T03 pendiente» a «EN EJECUCIÓN — T01 a T03 completadas; T04 pendiente», tras el cierre aprobado de T03 con veredicto `APPROVED` confirmatorio del Reviewer independiente y aprobación del Product Owner. Reemplaza solo el estado de la fase 3; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 3 de «EN EJECUCIÓN — T01 a T03 completadas; T04 pendiente» a «EN EJECUCIÓN — T01 a T04 completadas; T05 pendiente», tras el cierre aprobado de T04 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner. Reemplaza solo el estado de la fase 3; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 3 de «EN EJECUCIÓN — T01 a T04 completadas; T05 pendiente» a «EN EJECUCIÓN — T01 a T05 completadas; T06 pendiente», tras el cierre aprobado de T05 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner. Reemplaza solo el estado de la fase 3; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 3 de «EN EJECUCIÓN — T01 a T05 completadas; T06 pendiente» a «EN EJECUCIÓN — T01 a T06 completadas; T07 pendiente», tras el cierre aprobado de T06 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner. Reemplaza solo el estado de la fase 3; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 3 de «EN EJECUCIÓN — T01 a T06 completadas; T07 pendiente» a «COMPLETADA — T01 a T07 completadas; veredicto `APPROVED` y aprobación del Product Owner (2026-12-10)», tras el cierre aprobado de T07 (auditoría independiente de cierre) y de la feature `03-directorio`. Reemplaza solo el estado de la fase 3; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 4 de «LISTA PARA EJECUCIÓN — T01 autorizada» a «EN EJECUCIÓN — T01 completada; T02 pendiente», tras el cierre aprobado de T01 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner. Reemplaza solo el estado de la fase 4; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-10:** se actualiza el estado de la fase 4 de «EN EJECUCIÓN — T01 completada; T02 pendiente» a «EN EJECUCIÓN — T01 y T02 completadas; T03 pendiente», tras el cierre aprobado de T02 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner. Reemplaza solo el estado de la fase 4; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-11:** se actualiza el estado de la fase 4 de «EN EJECUCIÓN — T01 y T02 completadas; T03 pendiente» a «EN EJECUCIÓN — T01 a T03 completadas; T04 pendiente», tras el cierre aprobado de T03 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO de validación de archivos, almacenamiento y seguridad. Reemplaza solo el estado de la fase 4; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-11:** se actualiza el estado de la fase 4 de «EN EJECUCIÓN — T01 a T03 completadas; T04 pendiente» a «EN EJECUCIÓN — T01 a T04 completadas; T05 pendiente», tras el cierre de T04 por gate AUTO con `make check-prod && make verify` verdes (545 pruebas, cobertura 97 %) y la aprobación del Product Owner. Reemplaza solo el estado de la fase 4; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-11:** se actualiza el estado de la fase 4 de «EN EJECUCIÓN — T01 a T04 completadas; T05 pendiente» a «EN EJECUCIÓN — T01 a T04 completadas; T05 en ejecución (reabierta)», tras la validación del Product Owner y la autorización de reapertura y corrección de T05 (puntos de entrada, búsqueda de destinatario y almacenamiento de evidencias). Reemplaza solo el estado de la fase 4; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-11:** se actualiza el estado de la fase 4 de «EN EJECUCIÓN — T01 a T04 completadas; T05 en ejecución (reabierta)» a «EN EJECUCIÓN — T01 a T05 completadas; T06 pendiente», tras el cierre aprobado de T05 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO de operaciones de pago y archivos. Reemplaza solo el estado de la fase 4; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-11:** se actualiza el estado de la fase 4 de «EN EJECUCIÓN — T01 a T05 completadas; T06 pendiente» a «EN EJECUCIÓN — T01 a T06 completadas; T07 pendiente», tras el cierre aprobado de T06 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO de eliminación e integridad de datos. Reemplaza solo el estado de la fase 4; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-11:** se actualiza el estado de la fase 4 de «EN EJECUCIÓN — T01 a T06 completadas; T07 pendiente» a «EN EJECUCIÓN — T01 a T07 completadas; T08 (auditoría independiente de cierre) pendiente», tras el cierre aprobado de T07 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO de integración, archivos y datos. Reemplaza solo el estado de la fase 4; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-11:** se actualiza el estado de la fase 4 de «EN EJECUCIÓN — T01 a T07 completadas; T08 (auditoría independiente de cierre) pendiente» a «COMPLETADA — T01 a T08 completadas; veredicto `APPROVED` y aprobación del Product Owner (2026-12-11)», tras el cierre aprobado de T08 (auditoría independiente de cierre) y de la feature `04-pagos`. Reemplaza solo el estado de la fase 4; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-15:** se actualiza el estado de la fase 5 de «PENDIENTE» a «EN EJECUCIÓN — T01 (dashboard inicial y navegación con sidebar) `READY_FOR_REVIEW`; reportes y exportaciones pendientes de planificación», tras aprobar `spec.md`, `plan.md` y `task.md` de la feature `05-reportes-dashboard` y regularizar T01 como implementación anticipada autorizada por el Product Owner. El avance `CSRF_TRUSTED_ORIGINS` (túnel ngrok) quedó documentado para la fase 6. Reemplaza solo el estado de la fase 5; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-15:** se actualiza el estado de la fase 5 de «EN EJECUCIÓN — T01 (dashboard inicial y navegación con sidebar) `READY_FOR_REVIEW`; reportes y exportaciones pendientes de planificación» a «EN EJECUCIÓN — T01 (dashboard inicial y navegación con sidebar) `COMPLETED` con veredicto `APPROVED` y aprobación del Product Owner (2026-12-15); reportes y exportaciones pendientes de planificación», tras el cierre aprobado de T01. Reemplaza solo el estado de la fase 5; no cambia alcance, orden ni dependencias. Aprobado por el Product Owner.
- **2026-12-15:** se actualiza el estado de la fase 5 de «EN EJECUCIÓN — T01 (dashboard inicial y navegación con sidebar) `COMPLETED` con veredicto `APPROVED` y aprobación del Product Owner (2026-12-15); reportes y exportaciones pendientes de planificación» a «COMPLETADA — T01 (dashboard inicial y navegación con sidebar) completada con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner (2026-12-15); reportes filtrados y exportación Excel/PDF diferidos a una feature futura por decisión del Product Owner (2026-12-15)». Reemplaza el alcance original de la fase 5 respecto a reportes/exportaciones, que quedan diferidos; no cambia el orden ni las dependencias de las fases. Aprobado por el Product Owner.
