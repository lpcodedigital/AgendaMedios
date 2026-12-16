# AgendaMedios

Sistema web privado para centralizar el directorio de reporteros y medios, registrar pagos realizados y conservar evidencias digitales, con usuarios, permisos, auditoría, reportes y dashboard.

## Estado actual

Las features `01-base-proyecto`, `02-usuarios-seguridad`, `03-directorio` y `04-pagos` están completadas y auditadas; la feature `05-reportes-dashboard` quedó completada el 2026-12-15 con el dashboard inicial y la navegación con sidebar (T01), y con reportes filtrados y exportación Excel/PDF diferidos a una feature futura. La base incluye Django, PostgreSQL, Docker Compose multientorno, dependencias bloqueadas, estáticos locales y verificación integral.

La fase 2 incorpora perfil y roles, auditoría append-only, autenticación y sesiones, contraseñas y administración de usuarios, consulta de auditoría y cuentas iniciales, integración y humo de seguridad. T01 a T08 están completadas y la feature fue cerrada con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner el 2026-12-10.

La feature `03-directorio` está completada y auditada; su especificación, plan y tareas están aprobados y autorizados. T01 (modelos, catálogo de 106 municipios, permisos y auditoría) está completada y verificada. T02 (servicios, formularios y formsets) está completada y verificada, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner. T03 (listado, búsqueda, filtros y detalle) está completada y verificada, con veredicto `APPROVED` confirmatorio del Reviewer independiente y aprobación del Product Owner. T04 (alta y edición con contactos y cuentas) está completada y verificada, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner el 2026-12-10; incluye acciones visibles de alta y edición según permisos y evento único de auditoría de fallo. T05 (eliminación y protección de integridad) está completada y verificada, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner el 2026-12-10; incluye eliminación solo POST exclusiva de Administrador, cascada de contactos/cuentas y protección preparada para Pagos. T06 (integración, humo y documentación) está completada y verificada, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner el 2026-12-10; añade un humo de Directorio aislado en el entorno testing, actualiza esta documentación y refuerza las comprobaciones de la puerta. T07 (auditoría independiente de cierre) está completada, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner el 2026-12-10. La feature `04-pagos` está completada y auditada; su especificación, plan y tareas están aprobados y autorizados. T01 (modelos, snapshot, evidencias, permisos y auditoría) está completada y verificada, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner el 2026-12-10; incorpora el modelo de pago con snapshot inmutable y protección del Directorio, evidencias, permisos CRUD, acciones y módulo de auditoría, y migraciones. T02 (servicios, formularios y duplicidad) está completada y verificada, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner el 2026-12-10; incluye servicios transaccionales con snapshot desde el Directorio, formularios de alta/edición y advertencia de duplicidad. T03 (validación y ciclo de vida de evidencias) está completada y verificada, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate humano de validación de archivos, almacenamiento y seguridad el 2026-12-11; incluye validación por contenido de JPG/PNG/PDF, límites de cantidad y tamaño, nombres UUID por año/mes, carga múltiple, limpieza tras rollback y eliminación física tras commit. T04 (listado, detalle, filtros y descarga autenticada) está completada y verificada el 2026-12-11 mediante gate AUTO, con `make check-prod && make verify` verdes (545 pruebas, cobertura 97 %); incluye namespace `payments`, listado con snapshot, filtros y paginación, detalle con trazabilidad, descarga autenticada de evidencias con encabezados seguros y auditoría de consultas, descargas y denegaciones. T05 (alta y edición con evidencias) está completada y verificada el 2026-12-11, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate humano de operaciones de pago y archivos; incluye puntos de entrada de alta/edición condicionados por permisos, búsqueda funcional de destinatario y la corrección de la infraestructura de medios. T06 (eliminación de pagos y protección del Directorio) está completada y verificada el 2026-12-11, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate humano de eliminación e integridad de datos; incluye eliminación física exclusiva de Administrador, confirmación, borrado de archivos, auditoría histórica del snapshot y bloqueo del Directorio con pagos. T07 (integración, humo y documentación) está completada y verificada el 2026-12-11, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate humano de integración, archivos y datos; añade el humo aislado de Pagos, actualiza esta documentación y refuerza los controles de la puerta. T08 (auditoría independiente de cierre) está completada, con veredicto `APPROVED` del Reviewer independiente, y la feature `04-pagos` quedó cerrada el 2026-12-11 con la aprobación del Product Owner. No hay feature activa; la siguiente fase es `06-produccion`, pendiente de especificación y aprobación.

La feature `05-reportes-dashboard` (fase 5) quedó completada el 2026-12-15: `spec.md` aprobado y `plan.md` y `task.md` autorizados; T01 (dashboard inicial y navegación con sidebar) se cerró con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO, tras regularizar una implementación auxiliar de emergencia autorizada y verificar `make check-prod && make verify` (607 pruebas, cobertura 96 %). Por decisión del Product Owner, los reportes filtrados y la exportación Excel/PDF quedaron diferidos a una feature futura. El avance de configuración `CSRF_TRUSTED_ORIGINS` (túnel ngrok de demostración) quedó documentado como cambio auxiliar para la fase `06-produccion`, que es la siguiente fase pendiente de especificación y aprobación.

La documentación funcional y técnica se encuentra en:

- `PROJECT-INITIALIZATION.md`: reglas iniciales de ingeniería.
- `AGENTS.md`: contrato operativo y flujo de agentes.
- `spec/constitution/`: misión, roadmap y stack aprobados.
- `spec/features/01-base-proyecto/`: especificación, plan y tareas de la base completada.
- `spec/features/02-usuarios-seguridad/`: especificación, plan y tareas de la feature completada.
- `spec/features/03-directorio/`: especificación, plan y tareas de la feature completada y auditada.
- `spec/features/04-pagos/`: especificación, plan y tareas de la feature completada y auditada.
- `spec/features/05-reportes-dashboard/`: especificación, plan y tareas de la feature completada (reportes y exportaciones diferidos).
- `progress/`: puntero de estado e historial de evidencias.

## Stack aprobado

- Python 3.14.11.
- Django 5.2.20 LTS y Django Templates.
- PostgreSQL 18.7.
- Docker y Docker Compose.
- Bootstrap y Chart.js como estáticos locales.
- pytest, Ruff y pip-audit para calidad.

Las versiones exactas y las decisiones tecnológicas están en `spec/constitution/tech-stack.md`.

## Estructura del proyecto

```text
.opencode/          Agentes, comandos y skill Context7
apps/core/          Aplicación técnica y endpoint de salud
config/             URLs, WSGI/ASGI y settings multientorno
progress/           Estado operativo e historial append-only
requirements/       Manifiestos directos y locks de dependencias
scripts/            Verificación y pruebas de humo
spec/
  constitution/     Alcance, fases y stack autorizados
  features/         Especificaciones por feature
static/css/         Estilos propios de la interfaz
static/js/          JavaScript propio (navegación y dashboard)
static/vendor/      Bootstrap y Chart.js locales
templates/          Plantillas Django
tests/              Pruebas de configuración, integración y humo
AGENTS.md           Reglas de trabajo
compose*.yaml       Configuración Docker Compose por entorno
Dockerfile          Imágenes development y production
Makefile            Comandos operativos
PROJECT-INITIALIZATION.md
README.md
opencode.json       Configuración local de OpenCode, sin secretos
```

`.gitignore` excluye secretos, entornos locales, caches, datos persistentes y artefactos generados. La configuración de agentes y especificaciones sí debe conservarse bajo control de versiones.

## OpenCode y Context7

El proyecto define tres agentes:

- **Lead Planner:** Kimi K3.1 Pro; planificación y documentación.
- **Worker:** DeepSeek V4.1 Flash 1017; implementación por tareas.
- **Reviewer:** DeepSeek V4.1 Flash 1017 en `high`; revisión independiente de solo lectura.

Las credenciales se toman del entorno mediante estas variables, cuyos valores nunca deben escribirse en el proyecto:

- `KIMI_API_KEY_AGENDA_MEDIOS`
- `DEEPSEEK_API_KEY`
- `CONTEXT7_API_KEY`

OpenCode debe iniciarse desde `zsh` en la raíz del proyecto para heredar el entorno. Después de cambiar su configuración es necesario reiniciarlo.

## Flujo de trabajo

Cada tarea se implementa en una sesión nueva de Worker:

1. Selecciona el agente Worker.
2. Ejecuta `/start-task`.
3. El harness abre o reanuda la tarea registrada en `progress/current-task.json`.
4. Al terminar, ejecuta `/close-task`.
5. Si existe gate humano, abre una sesión independiente de Reviewer.
6. Con veredicto favorable y aprobación del Product Owner, el Lead Planner realiza el cierre final.

No se invocan subagentes salvo solicitud expresa. No se realizan commits ni otras mutaciones de git sin autorización.

## Arranque de la aplicación

Requiere Docker y Docker Compose. La preparación crea configuración local sin sobrescribir archivos existentes:

```sh
make prepare
make up
make migrate
make provision
```

El endpoint técnico está disponible en `GET /health/`. Para detener los contenedores sin eliminar volúmenes:

```sh
make down
```

## Aprovisionamiento y auditoría

`make provision` crea las cuentas iniciales con `INITIAL_*_USERNAME` e `INITIAL_*_PASSWORD` definidas en `.env` (por defecto `admin`, `editor` y `visor`). Es idempotente: no sobrescribe contraseñas existentes, no imprime secretos y falla de forma explícita si una cuenta nueva carece de una contraseña válida. Requiere haber ejecutado `make up` y `make migrate`.

Los administradores pueden consultar el historial de solo lectura en `/audit/`; el listado admite filtros simples y cada consulta queda auditada sin generar bucles.

## Directorio

El Directorio privado está disponible en `/directory/` para los usuarios autenticados con permiso de consulta. Permite alta, búsqueda, filtros combinables, paginación de 25 registros, detalle con contactos, cuentas y trazabilidad, edición y eliminación física confirmada.

- **Administrador:** consultar, crear, editar y eliminar.
- **Editor:** consultar, crear y editar.
- **Visor:** únicamente consultar.

Las denegaciones se aplican en servidor, responden 403 y quedan auditadas. Cada consulta genera un evento `VIEW_DIRECTORY`; las escrituras registran `CREATE_DIRECTORY`, `UPDATE_DIRECTORY` o `DELETE_DIRECTORY` con el folio como objetivo seguro, sin números de tarjeta, cuentas, claves, teléfonos, correos ni contraseñas. El catálogo inicial contiene los 106 municipios de Yucatán y se carga de forma idempotente. La eliminación solo acepta POST, es exclusiva de administradores y conserva el evento de auditoría y el folio.

## Pagos

El módulo privado de Pagos está disponible en `/payments/` para los usuarios autenticados con permiso de consulta. Registra pagos ya realizados con snapshot inmutable de folio, nombre, medio y tipo del destinatario, monto en MXN, periodo, fecha de depósito, notas y evidencias JPG/PNG/PDF. Incluye listado con filtros y paginación, detalle, alta, edición, descarga autenticada de evidencias y eliminación física confirmada.

- **Administrador:** consultar, crear, editar y eliminar pagos y evidencias.
- **Editor:** consultar, crear y editar; no eliminar pagos.
- **Visor:** consultar pagos y descargar evidencias.

La advertencia de duplicidad no bloquea: exige confirmación explícita antes de guardar un segundo pago del mismo destinatario y periodo. Las evidencias se validan por contenido, se guardan con nombres UUID en rutas privadas por año/mes y solo se sirven mediante una vista autenticada; las imágenes se muestran en línea, los PDF se descargan como adjunto y cada descarga, éxito o fallo, queda auditada. Un registro del Directorio con pagos asociados no puede eliminarse. Las operaciones registran `CREATE_PAYMENT`, `UPDATE_PAYMENT`, `DELETE_PAYMENT`, `VIEW_PAYMENT` y `DOWNLOAD_PAYMENT_EVIDENCE` sin contenido de archivos, rutas internas, notas ni secretos.

## Dashboard y navegación

Tras iniciar sesión, `accounts:home` muestra el dashboard en `/accounts/` con indicadores de reporteros y medios registrados, total de pagos, monto pagado en el año y en el mes actual, gráficas mensuales de monto y cantidad de pagos del año actual y el resumen del mes. Los cálculos usan `period_year` y `period_month`. El rol Visor puede ver los montos.

La navegación usa un sidebar responsivo (fijo en escritorio y desplegable con hamburguesa en móvil) con los grupos Dashboard, Mi perfil (nombre de usuario, cambiar contraseña y cerrar sesión), Bitácora (Directorio y Pagos) y Configuración (Usuarios y Auditoría). Las opciones respetan los permisos del rol.

Verificaciones disponibles:

```sh
make test
make verify
make smoke
make check-prod
```

`make help` muestra los comandos operativos. La puerta obligatoria de calidad es `scripts/verify.sh`.

`make smoke` ejecuta el humo integral de la aplicación y de la configuración Docker. Incluye un humo de seguridad en el entorno testing aislado que comprueba la protección de rutas, login y logout, cuentas iniciales, matriz de roles, cambio obligatorio de contraseña y consulta de auditoría. Incluye además un humo de Directorio en el mismo entorno aislado que comprueba el catálogo de 106 municipios, la matriz de permisos, el alta con contactos y cuentas, la búsqueda con filtros y paginación, la edición de relaciones, la eliminación con cascada y la auditoría sin datos sensibles. El humo de Pagos verifica el snapshot inmutable, la advertencia de duplicidad con confirmación, la matriz de permisos, la validación temporal, las evidencias privadas con descarga autenticada, la eliminación física de archivos y la protección del Directorio. Los tres humos generan credenciales desechables en tiempo de ejecución, no leen `.env` y no usan secretos reales. `make verify` ejecuta el humo de seguridad antes de la suite completa.
