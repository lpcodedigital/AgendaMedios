---
description: Abre o reanuda una tarea autorizada y fija su contexto de ejecución.
---

Abre o reanuda una tarea del harness sin implementar funcionalidad durante este comando.

1. Lee `AGENTS.md`, `progress/current-task.json` y el `task.md` correspondiente.
2. Si el puntero está `IN_PROGRESS`, no selecciones otra tarea. Presenta la tarea activa, sus `allowed_files` y la evidencia existente para reanudarla en la sesión del rol responsable. No cambies estado ni reinicies trabajo ya realizado.
3. Si el puntero está `READY_FOR_REVIEW`, detente e indica que corresponde una sesión de Reviewer o el cierre por el Lead Planner; no vuelvas a implementar ni selecciones otra tarea.
4. Si el puntero está `IDLE`, verifica que exista una feature activa aprobada, que la feature previa esté cerrada y que `spec.md`, `plan.md` y `task.md` estén autorizados para ejecución. Si no hay feature activa o falta una autorización, detente sin cambiar archivos.
5. Selecciona la primera tarea `TODO` cuyas dependencias estén `COMPLETED`. Comprueba que tenga `Gate`, `allowed_files`, `Entregable` y `Verify`. Si no hay ninguna, informa que la feature está terminada o bloqueada y detente.
6. Determina el responsable:
   - Si no se indica otro, la tarea pertenece al Worker y `/start-task` debe ejecutarse en una sesión Worker.
   - Si la tarea pertenece al Reviewer, `/start-task` debe ejecutarlo el Lead Planner. El comando solo abre el contexto; después se indicará al Product Owner que abra una sesión independiente de Reviewer. El Reviewer no ejecuta `/start-task` porque no modifica progreso.
7. Marca la tarea `IN_PROGRESS` en `task.md` y actualiza `progress/current-task.json` con proyecto, feature, tarea, estado, rutas de documentos y los `allowed_files` exactos. Conserva los demás punteros coherentes.
8. Presenta responsable, tarea, estado, entregable, verificación y archivos permitidos. No implementes la tarea durante este comando.

Solo puedes modificar `progress/current-task.json` y el estado de la tarea en `task.md`. No edites `spec.md`, `plan.md`, la constitución ni código de producto. No invoques subagentes ni realices mutaciones de git.
