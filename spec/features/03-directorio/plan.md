# Plan técnico — Feature 03: Directorio

- **Estado:** AUTORIZADO PARA EJECUCIÓN — Product Owner, 2026-12-10.
- **Fecha:** 2026-12-10.
- **Especificación aprobada:** `spec.md`.
- **Feature previa:** `02-usuarios-seguridad` — `COMPLETED`.
- **Stack autorizado:** `spec/constitution/tech-stack.md`.

## 1. Resultado técnico

Incorporar una aplicación `apps.directory` con catálogo municipal estático, registros de reporteros/medios, contactos y cuentas múltiples, búsqueda y filtros paginados, CRUD con permisos y auditoría, reutilizando la autenticación, los roles, la auditoría append-only y Bootstrap ya existentes.

No se agregarán dependencias.

## 2. Investigación y restricciones

La investigación utilizó Context7 `/websites/djangoproject_en`. No existe índice específico para Django 5.2.20; se sirvió documentación de Django 5.2 estable, por lo que la versión exacta de cada API se comprobará durante la implementación. Fuentes principales:

- ORM y relaciones: https://docs.djangoproject.com/en/5.2/ref/models/querysets/
- Formularios y formsets: https://docs.djangoproject.com/en/5.2/topics/forms/modelforms/
- Migraciones y `RunPython`: https://docs.djangoproject.com/en/5.2/howto/writing-migrations/
- Permisos y grupos: https://docs.djangoproject.com/en/5.2/topics/auth/customizing/
- Paginación: https://docs.djangoproject.com/en/5.2/topics/pagination/

Hechos comprobados que sustentan el diseño:

- `select_related`/`prefetch_related` reducen consultas N+1.
- `Q`, `icontains` y filtros sobre relaciones permiten búsqueda combinada.
- `inlineformset_factory` permite editar contactos/cuentas relacionados y `delete=True` permite retirarlos.
- Los formularios inline requieren el management form y validación completa antes de guardar.
- Los permisos de modelo pueden comprobarse con mixins/decoradores en servidor.
- Las migraciones `RunPython` pueden ejecutar carga de datos; para datos pequeños e idempotentes se preferirá una función conectada a `post_migrate`.
- No se modifica el ORM de auditoría ni se añaden dependencias.

## 3. Modelo de datos

### `directory.Municipality`

| Campo | Contrato |
|---|---|
| `code` | Texto de cinco dígitos, único, clave INEGI de Yucatán. |
| `name` | Texto único, nombre oficial del municipio. |

- Orden por nombre.
- Exactamente 106 registros iniciales.
- Sin UI de edición/eliminación en esta feature.
- Usado como FK opcional desde el Directorio.

### `directory.DirectoryEntry`

| Campo | Contrato |
|---|---|
| `folio` | Único, autogenerado, formato `DIR-000001`, inmutable. |
| `kind` | Opciones `Reportero` / `Medio`, obligatorio. |
| `name` | Texto obligatorio, máximo 200. |
| `medium` | Texto opcional, máximo 200. |
| `medium_type` | Texto opcional, máximo 100. |
| `responsible` | Texto opcional, máximo 200. |
| `municipality` | FK opcional a `Municipality`, `PROTECT`. |
| `locality` | Texto libre opcional, máximo 120. |
| `agreed_amount` | Decimal opcional, máximo 12 dígitos, 2 decimales, mayor o igual a 0. |
| `created_at` | Fecha/hora automática, no editable. |
| `updated_at` | Fecha/hora automática, no editable. |
| `created_by` | FK de usuario, `PROTECT`, no editable. |
| `updated_by` | FK de usuario, `PROTECT`, no editable. |

- Orden estable por nombre y folio.
- Índices en folio, tipo, municipio y campos usados por filtros cuando aporten valor.
- Folio generado después de obtener la PK dentro de una transacción: prefijo `DIR-` y número mínimo de seis dígitos.
- La PK garantiza que el folio no se reutilice tras una eliminación.
- Ningún formulario permitirá editar `folio`, fechas ni actores.

### `directory.DirectoryContact`

| Campo | Contrato |
|---|---|
| `entry` | FK a `DirectoryEntry`, `CASCADE`, `related_name="contacts"`. |
| `kind` | Opciones `Teléfono` / `Correo`. |
| `value` | Texto obligatorio; correo validado con `EmailField` en el formulario. |

- Múltiples filas por entrada.
- Filas totalmente vacías no se persisten.

### `directory.DirectoryBankAccount`

| Campo | Contrato |
|---|---|
| `entry` | FK a `DirectoryEntry`, `CASCADE`, `related_name="bank_accounts"`. |
| `card_number` | Texto opcional. |
| `account_number` | Texto opcional. |
| `key_number` | Texto opcional; conserva el concepto “número de clave”. |
| `bank_name` | Texto opcional. |
| `holder` | Texto opcional. |

- Números almacenados como texto para preservar ceros.
- Múltiples cuentas por entrada.
- Filas vacías no se persisten.
- No se añade cifrado a nivel de aplicación; se usan permisos, auditoría y protección del volumen.

## 4. Permisos

Permisos por defecto del modelo `DirectoryEntry`:

- `directory.view_directoryentry`
- `directory.add_directoryentry`
- `directory.change_directoryentry`
- `directory.delete_directoryentry`

Actualización de `apps.accounts.roles.ROLE_PERMISSIONS`:

- **Administrador:** los cuatro permisos.
- **Editor:** view, add y change.
- **Visor:** view.

Los permisos de contactos y cuentas no se exponen de forma independiente: se administran dentro del registro y bajo el permiso correspondiente del Directorio.

La sincronización se mantiene con `post_migrate`. `apps.directory` se registrará antes de `apps.accounts` para que los permisos existan al sincronizar los grupos, conservando el orden ya corregido para auditoría.

## 5. Catálogo municipal

- Fuente conceptual: catálogo oficial de municipios de Yucatán con claves INEGI.
- Los datos se versionarán en `apps/directory/geography.py` con exactamente 106 pares código/nombre.
- La carga será idempotente mediante una función conectada a `post_migrate`, que crea o actualiza sin eliminar filas ni duplicar.
- El catálogo no depende de red en tiempo de ejecución.
- La lista no se aceptará por memoria del agente: antes de cerrar T01, el Product Owner o Lead Planner validará total y nombres contra una fuente oficial descargada; si no puede verificarse, T01 queda bloqueada.
- No se cargan localidades.

## 6. Folio

- La creación se realizará mediante un servicio transaccional.
- Se inserta la entrada y, usando su PK, se asigna `DIR-{pk:06d}`.
- La restricción `unique` impide duplicados.
- La transacción revierte por completo si falla la asignación o la validación.
- El valor es inmutable en formularios y UI.
- Si el tipo de registro cambia, el folio conserva su valor.

## 7. Servicios y validación

`apps.directory.services` concentrará:

- Crear entrada.
- Actualizar entrada.
- Eliminar entrada.
- Validar permisos y reglas de negocio que no pertenezcan al formulario.
- Registros de auditoría de éxito/fallo.

Reglas:

- Crear/editar exige actor autenticado.
- Eliminar exige Administrador y solo por POST.
- Toda escritura de entrada + contactos + cuentas ocurre en una transacción.
- Una validación fallida no deja registros parciales.
- La eliminación captura relaciones protegidas futuras y devuelve un error de negocio si existen pagos; la prueba efectiva se incorpora en `04-pagos`.
- Los números completos de cuentas/teléfonos/correos no se copian a auditoría.

## 8. Formularios y formularios relacionados

- `DirectoryEntryForm` con campos generales y `agreed_amount` no negativo.
- Formularios inline para contactos y cuentas con `inlineformset_factory`.
- Contactos y cuentas usan prefijos distintos y `can_delete=True`.
- Se permiten cero contactos y cero cuentas.
- El correo se valida con el campo nativo de email.
- Las filas vacías se ignoran.
- Alta y edición comparten validación y guardado transaccional.
- La UI permitirá agregar/quitar filas con JavaScript local simple; sin build frontend.

## 9. Búsqueda, filtros y listado

### Búsqueda general `q`

Aplicada sobre:

- Nombre.
- Medio.
- Responsable.
- Folio.

Mediante coincidencia parcial sin distinguir mayúsculas.

### Filtros específicos

- Nombre.
- Medio.
- Municipio exacto.
- Responsable.
- Tipo de medio.
- Folio.

Todos los filtros son opcionales y combinables. Los valores vacíos no filtran. Se conservarán los parámetros al paginar.

- Paginación propuesta: 25 registros por página.
- Orden por defecto: nombre y folio.
- Consultas con `select_related("municipality", "created_by", "updated_by")` y `prefetch_related` en detalle cuando corresponda.
- La búsqueda no carga contactos ni cuentas en el listado.

## 10. Rutas y vistas

Namespace `directory`:

- `directory:list` — listado, búsqueda, filtros y paginación.
- `directory:detail` — detalle.
- `directory:create` — alta.
- `directory:edit` — edición.
- `directory:delete` — confirmación GET y eliminación POST.

Reglas:

- Todas requieren autenticación.
- Listado/detalle: `view_directoryentry`.
- Alta: `add_directoryentry`.
- Edición: `change_directoryentry`.
- Eliminación: `delete_directoryentry`.
- Las denegaciones responden 403 y quedan auditadas.
- `config/urls.py` incluirá el namespace.
- El home/base mostrará el enlace Directorio con permiso de consulta.

## 11. Auditoría

Se ampliará `AuditEvent.Action` con:

- `CREATE_DIRECTORY`
- `UPDATE_DIRECTORY`
- `DELETE_DIRECTORY`
- `VIEW_DIRECTORY`

Se ampliará `AuditEvent.Module` con:

- `DIRECTORY`

Eventos:

- Cada consulta de listado/búsqueda: un único `VIEW_DIRECTORY`.
- Cada consulta de detalle: un único `VIEW_DIRECTORY` con folio.
- Alta, edición y eliminación: evento con folio como `target_id`.
- Accesos denegados y fallos relevantes: `FAILURE`.
- La escritura de un evento no genera otro evento.
- La auditoría no contendrá contactos, cuentas, claves, correos ni teléfonos completos.

La consulta de auditoría existente mostrará el nuevo módulo y acciones automáticamente.

## 12. UI y plantillas

- `templates/directory/list.html`
- `templates/directory/detail.html`
- `templates/directory/form.html`
- `templates/directory/delete_confirm.html`
- Parciales para contactos y cuentas si reducen duplicación.
- `static/directory/formset.js` para agregar/quitar filas.
- Bootstrap local existente, filas responsivas y errores por campo.
- Botones de alta/edición/eliminación condicionados por permisos, manteniendo autorización del servidor.

## 13. Pruebas mínimas

### Catálogo y modelos

- Exactamente 106 municipios y códigos/nombres únicos.
- Folio inicial, secuencia, unicidad e inmutabilidad.
- Cantidad no negativa y decimal.
- Relaciones contacto/cuenta y borrado en cascada.
- Orden estable e índices relevantes.

### Servicios y formularios

- Alta mínima.
- Alta completa.
- Edición de campos y tipo sin cambiar folio.
- Formularios inválidos sin persistencia parcial.
- Múltiples contactos y cuentas, edición y eliminación dentro del formulario.
- Correo inválido.
- Filas vacías ignoradas.
- Auditoría de éxito/fallo sin datos sensibles.

### Vistas y permisos

- Anónimos redirigidos a login.
- Matriz Administrador/Editor/Visor por ruta y método.
- Listado/búsqueda/filtros/paginación.
- Detalle y 404 auditado.
- Alta/edición autorizadas.
- Eliminación exclusiva de Administrador, solo POST, confirmación y auditoría persistente.
- Denegaciones 403 auditadas.

### Integración

- Migraciones en base limpia y testing.
- `make verify`, `make smoke` y `make check-prod`.
- Humo de Directorio en testing sin afectar development.
- Auditoría independiente de cierre.

## 14. Trazabilidad

| Criterios | Evidencia |
|---|---|
| CA-01 | Prueba de 106 municipios y muestra de códigos/nombres. |
| CA-02–CA-04 | Pruebas de folio, obligatoriedad y ubicación. |
| CA-05–CA-07 | Formularios relacionados, edición y trazabilidad. |
| CA-08–CA-10 | Matriz de permisos, búsqueda y detalle. |
| CA-11–CA-12 | Eliminación, conservación de auditoría y ausencia de datos sensibles. |
| CA-13 | Migraciones y verificaciones completas. |
| CA-14 | Reviewer independiente y aprobación del Product Owner. |

## 15. Gates y límites

- Este plan y `task.md` deben autorizarse antes de `/start-task`.
- Gates humanos: esquema/catálogo/permisos, escrituras, eliminación, integración y cierre.
- No se implementan Pagos, exportaciones ni reportes.
- No se agregan dependencias ni se modifica la constitución.
- Si el catálogo municipal no puede validarse, T01 se detiene.
