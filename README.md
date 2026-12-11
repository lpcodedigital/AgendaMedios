# AgendaMedios

Sistema web privado para centralizar el directorio de reporteros y medios, registrar pagos realizados y conservar evidencias digitales, con usuarios, permisos, auditoría, reportes y dashboard.

## Estado actual

Las features `01-base-proyecto` y `02-usuarios-seguridad` están completadas y auditadas. La base incluye Django, PostgreSQL, Docker Compose multientorno, dependencias bloqueadas, estáticos locales y verificación integral.

La fase 2 incorpora perfil y roles, auditoría append-only, autenticación y sesiones, contraseñas y administración de usuarios, consulta de auditoría y cuentas iniciales, integración y humo de seguridad. T01 a T08 están completadas y la feature fue cerrada con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner el 2026-12-10.

La feature activa es `03-directorio`; su especificación, plan y tareas están aprobados y autorizados. T01 (modelos, catálogo de 106 municipios, permisos y auditoría) está completada y verificada. T02 (servicios, formularios y formsets) está completada y verificada, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner. T03 (listado, búsqueda, filtros y detalle) está completada y verificada, con veredicto `APPROVED` confirmatorio del Reviewer independiente y aprobación del Product Owner. T04 (alta y edición con contactos y cuentas) está completada y verificada, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner el 2026-12-10; incluye acciones visibles de alta y edición según permisos y evento único de auditoría de fallo. T05 (eliminación y protección de integridad) está completada y verificada, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner el 2026-12-10; incluye eliminación solo POST exclusiva de Administrador, cascada de contactos/cuentas y protección preparada para Pagos. La siguiente tarea será T06 (integración, humo y documentación), autorizada por el Product Owner el 2026-12-10 y pendiente de apertura en una sesión Worker.

La documentación funcional y técnica se encuentra en:

- `PROJECT-INITIALIZATION.md`: reglas iniciales de ingeniería.
- `AGENTS.md`: contrato operativo y flujo de agentes.
- `spec/constitution/`: misión, roadmap y stack aprobados.
- `spec/features/01-base-proyecto/`: especificación, plan y tareas de la base completada.
- `spec/features/02-usuarios-seguridad/`: especificación, plan y tareas de la feature completada.
- `spec/features/03-directorio/`: especificación, plan y tareas de la feature activa.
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
static/vendor/      Bootstrap y Chart.js locales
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

Verificaciones disponibles:

```sh
make test
make verify
make smoke
make check-prod
```

`make help` muestra los comandos operativos. La puerta obligatoria de calidad es `scripts/verify.sh`.

`make smoke` ejecuta el humo integral de la aplicación y de la configuración Docker. Incluye un humo de seguridad en el entorno testing aislado que comprueba la protección de rutas, login y logout, cuentas iniciales, matriz de roles, cambio obligatorio de contraseña y consulta de auditoría. Ese humo genera credenciales desechables en tiempo de ejecución, no lee `.env` y no usa secretos reales. `make verify` ejecuta ese humo de seguridad antes de la suite completa.
