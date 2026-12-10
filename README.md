# AgendaMedios

Sistema web privado para centralizar el directorio de reporteros y medios, registrar pagos realizados y conservar evidencias digitales, con usuarios, permisos, auditoría, reportes y dashboard.

## Estado actual

La feature `01-base-proyecto` está autorizada para ejecución. La aplicación todavía no es ejecutable: el Worker creará la base Django, Docker Compose y las verificaciones en las tareas T01–T06.

La documentación funcional y técnica se encuentra en:

- `PROJECT-INITIALIZATION.md`: reglas iniciales de ingeniería.
- `AGENTS.md`: contrato operativo y flujo de agentes.
- `spec/constitution/`: misión, roadmap y stack aprobados.
- `spec/features/01-base-proyecto/`: especificación, plan y tareas de la base.
- `progress/`: puntero de la tarea activa e historial de evidencias.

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
progress/           Estado operativo e historial append-only
spec/
  constitution/     Alcance, fases y stack autorizados
  features/         Especificaciones por feature
AGENTS.md           Reglas de trabajo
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

Todavía no están disponibles los comandos de arranque. Cuando la base esté implementada, `Makefile` incluirá los comandos de preparación, desarrollo, pruebas y verificación, y `.env.example` documentará las variables requeridas sin secretos reales.

La puerta obligatoria de calidad será `scripts/verify.sh`.
