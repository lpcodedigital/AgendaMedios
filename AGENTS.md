# AgendaMedios — Contrato operativo

## Autoridad y estado actual

- El Product Owner tiene la autoridad final sobre alcance, arquitectura, tecnología y aprobaciones.
- `PROJECT-INITIALIZATION.md` contiene las reglas iniciales de ingeniería.
- El alcance funcional, la asignación de agentes y el stack tecnológico fueron aprobados por el Product Owner.
- La constitución vigente se encuentra en `spec/constitution/mission.md`, `roadmap.md` y `tech-stack.md`.
- `01-base-proyecto`, `02-usuarios-seguridad`, `03-directorio`, `04-pagos` y `05-reportes-dashboard` están `COMPLETED`. Las fases 1 a 3 quedaron cerradas con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner (2026-12-10); la fase 4 cerró el 2026-12-11. La feature `04-pagos` tuvo `spec.md`, `plan.md` y `task.md` aprobados y autorizados. T01 a T07 están `COMPLETED`. T05 quedó cerrada el 2026-12-11, tras corregir H-01/H-02 y la infraestructura de medios (`/data/media`) mediante el servicio `media-init` de Compose, con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner. T06 quedó cerrada el 2026-12-11 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner, tras validar la eliminación de pagos y la protección del Directorio. T07 quedó cerrada el 2026-12-11 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO de integración, archivos y datos, tras validar `make smoke && make verify && make check-prod` (604 pruebas, cobertura 96 %; humo de Pagos con 7 pruebas verdes). T08 (auditoría independiente de cierre) quedó cerrada el 2026-12-11 con veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner, cerrando la fase 4 y la feature `04-pagos`. La fase 5 (`05-reportes-dashboard`) quedó `COMPLETED` el 2026-12-15 con el cierre aprobado de T01 (veredicto `APPROVED` del Reviewer independiente y aprobación del Product Owner del gate HUMANO), tras regularizar una implementación auxiliar de emergencia autorizada y verificar `make check-prod && make verify` (607 pruebas, cobertura 96 %). Por decisión del Product Owner (2026-12-15), los reportes filtrados y la exportación Excel/PDF quedaron diferidos a una feature futura y no forman parte de la fase 5. No hay feature activa ni tarea abierta; la siguiente fase es `06-produccion`, pendiente de especificación y aprobación del Product Owner. El avance de configuración `CSRF_TRUSTED_ORIGINS` (usado para el túnel ngrok de demostración) queda documentado como cambio auxiliar para la fase `06-produccion`.
- No se implementará código de producto hasta que una nueva feature tenga `spec.md`, `plan.md` y `task.md` aprobados y autorizados por el Product Owner, que además deberá autorizar su inicio.

Las fuentes de autoridad son:
1. `AGENTS.md`: contrato operativo.
2. `spec/constitution/`: alcance durable, orden de fases y stack autorizado.
3. `spec/features/NN-nombre/`: contratos ejecutables por feature.
4. `progress/`: punteros y evidencia operativa, nunca una fuente alternativa de reglas de negocio.

## Roles

- **Lead Planner — `moonshotai/kimi-k3.1-pro`:** descubrimiento, investigación, arquitectura, documentos, configuración del harness y planificación. No implementa código de producto.
- **Worker — `deepseek/deepseek-flash`:** implementa únicamente tareas activas dentro de `allowed_files`.
- **Reviewer — `deepseek/deepseek-flash`, variante `high`:** auditoría independiente y de solo lectura, con veredicto sustentado en evidencias.
- **Product Owner:** aprueba especificaciones, gates y cierre de features.

## Ciclo de trabajo

La máquina de estados es:

`TODO → IN_PROGRESS → READY_FOR_REVIEW → COMPLETED`

- Cada feature contiene `spec.md`, `plan.md` y `task.md`.
- No generar plan ni tareas antes de aprobar la especificación.
- No planificar una feature nueva hasta implementar, revisar, validar y aprobar la anterior.
- Toda tarea define estado, gate, `allowed_files`, entregable y verificación.
- El Worker no puede salirse de `allowed_files` ni editar especificaciones o constitución.
- `/start-task` abre o reanuda trabajo, `/close-task` cierra primero la implementación y después la revisión cuando hay gate humano, y `/log-issue` registra hallazgos sin cambiar la tarea activa.
- `scripts/verify.sh` será la puerta obligatoria de calidad cuando se cree la base del proyecto.
- Después de tres ciclos fallidos de autocorrección, el trabajo se detiene y se escala al Product Owner.

## Sesiones independientes

- El flujo ordinario utiliza una sesión nueva de Worker por tarea. No se invocan subagentes salvo solicitud explícita del Product Owner.
- Antes de abrir otra tarea se comprueba `progress/current-task.json`. Una tarea `IN_PROGRESS` se reanuda; una `READY_FOR_REVIEW` se revisa o cierra; solo una en `IDLE` permite abrir la siguiente.
- En un gate humano, el Worker deja la tarea `READY_FOR_REVIEW`. El Product Owner abre una sesión independiente de Reviewer y, con el veredicto y su aprobación, el Lead Planner realiza el segundo cierre a `COMPLETED`.
- El Reviewer solo audita y emite veredicto. No ejecuta `/start-task` ni `/close-task`, no edita progreso y no repite operaciones mutantes.
- Las tareas asignadas al Reviewer son abiertas por el Lead Planner, que también registra el veredicto y ejecuta el cierre final.
- Si el veredicto es `REJECTED`, el Lead Planner registra hallazgos y devuelve la tarea a `IN_PROGRESS` para una nueva sesión Worker de corrección, dentro del máximo de tres ciclos.
- Si una sesión se interrumpe, la siguiente revisa el puntero, los archivos y el historial antes de continuar. Nunca se reinicia una tarea ni se selecciona otra para evitar una recuperación.

## Gates humanos obligatorios

Se requiere aprobación para autenticación, autorización, modelo de usuarios, roles y permisos, migraciones, datos existentes, dependencias, infraestructura, producción, credenciales y secretos. También para aprobar especificaciones y cerrar features.

## Investigación y dependencias

La skill `context7` es obligatoria para Django, autenticación, Groups y Permissions, Templates, Forms, ORM, migraciones, configuración multientorno, Docker, PostgreSQL, Ruff, pytest y cualquier dependencia propuesta. Priorizar documentación oficial, comprobar compatibilidad y no inventar APIs ni parámetros.

## Secretos y entorno

- Las claves de OpenCode permanecen en el entorno del usuario; la configuración del proyecto solo utiliza referencias `{env:NOMBRE_VARIABLE}`.
- Variables autorizadas para herramientas de IA: `KIMI_API_KEY_AGENDA_MEDIOS`, `DEEPSEEK_API_KEY` y `CONTEXT7_API_KEY`.
- No solicitar, imprimir, copiar ni registrar sus valores.
- No mezclar esas claves con las variables de la aplicación Django.
- `.env.example` solo podrá contener nombres y valores no secretos de ejemplo.
- No modificar `.zshrc`, configuración global de OpenCode ni el entorno global del usuario sin autorización expresa.

## Progreso y auditoría

- `progress/current-task.json` contiene únicamente punteros volátiles.
- `progress/history.md` es append-only: las entradas nuevas se agregan al final y nunca se reescribe el historial.
- El Reviewer no modifica archivos de producto, especificaciones ni progreso.

## Git

No realizar commits, push, reset, rebase ni otras mutaciones de git salvo solicitud explícita y confirmación del Product Owner.
