---
description: Registra un hallazgo en la bitácora sin alterar la tarea activa.
---

Registra el siguiente hallazgo sin modificar código ni cambiar la tarea activa:

$ARGUMENTS

Añade al final de `progress/history.md` una entrada fechada con esta estructura:
- `ISSUE`
- Hallazgo
- Impacto
- Propuesta
- Estado: `OPEN` o `BLOCKING`

No edites entradas anteriores ni `progress/current-task.json`. Si el hallazgo bloquea el trabajo, detente y solicita intervención del Product Owner. No registres secretos ni realices mutaciones de git.
