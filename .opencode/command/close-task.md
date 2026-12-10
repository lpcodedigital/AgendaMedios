---
description: Cierra implementación o revisión en dos pasos, respetando gates y bitácora append-only.
---

Cierra la etapa correspondiente de la tarea activa. El Reviewer no ejecuta este comando porque no modifica progreso.

1. Lee `AGENTS.md`, `progress/current-task.json` y el `task.md` activo. Solo se admite una tarea `IN_PROGRESS` o `READY_FOR_REVIEW`; en cualquier otro estado, detente.

## A. Tarea IN_PROGRESS del Worker

1. Exige una sesión Worker y comprueba que todos los cambios pertenezcan a `allowed_files`.
2. Ejecuta el `Verify` de la tarea y la versión vigente de `scripts/verify.sh`. Si alguno no existe o falla, no cierres la etapa. Permite como máximo tres ciclos de autocorrección; después registra el bloqueo con `/log-issue` y detente.
3. Añade al final de `progress/history.md` una entrada fechada con tarea, entregable, comandos y resultados, archivos modificados y desviaciones. Nunca edites entradas anteriores.
4. Si el gate es humano, marca la tarea `READY_FOR_REVIEW`, conserva la tarea y sus rutas en el puntero y detente. Indica al Product Owner que abra una sesión independiente de Reviewer.
5. Si el gate es automático, marca la tarea `COMPLETED`, actualiza su checkbox, añade la evidencia al historial y deja `tarea_activa: null`, `estado: IDLE` y `allowed_files: []`. Conserva la feature y sus rutas hasta que el Lead Planner decida el siguiente paso.

## B. Tarea IN_PROGRESS asignada al Reviewer

1. Solo el Lead Planner puede ejecutar este cierre. Exige el veredicto emitido en una sesión independiente de Reviewer y la aprobación explícita del Product Owner.
2. Comprueba que el Reviewer realizó el `Verify` permitido y que la evidencia de la auditoría está disponible. No invoques al Reviewer como subagente ni repitas operaciones mutantes.
3. Registra veredicto, evidencias y aprobación en `history.md`. Si el veredicto es `REJECTED` o falta aprobación, no cierres la feature; registra el bloqueo y detente.
4. Si todo es favorable, marca la tarea y la feature `COMPLETED`, actualiza el checkbox y deja `tarea_activa: null`, `estado: IDLE` y `allowed_files: []`.

## C. Tarea READY_FOR_REVIEW

1. Solo el Lead Planner puede ejecutar este segundo cierre. Exige un veredicto de una sesión independiente de Reviewer y una decisión explícita del Product Owner.
2. Si el veredicto es `REJECTED` o el Product Owner solicita correcciones, registra los hallazgos en `history.md`, devuelve la tarea a `IN_PROGRESS` y conserva sus `allowed_files`. Indica que se abra una sesión Worker de corrección. El ciclo queda limitado a tres autocorrecciones antes de escalar.
3. Si el veredicto es `APPROVED` y el Product Owner aprueba, añade al historial veredicto, evidencias y aprobación, marca la tarea `COMPLETED`, actualiza su checkbox y deja `tarea_activa: null`, `estado: IDLE` y `allowed_files: []`.
4. No selecciones automáticamente otra tarea ni otra feature.

Solo puedes actualizar `progress/current-task.json`, `progress/history.md` y el estado o checkbox de `task.md`. No implementes funcionalidad, no edites especificaciones, no invoques subagentes y no realices mutaciones de git.
