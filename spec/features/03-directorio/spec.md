# Feature 03 — Directorio

- **Estado:** APROBADO.
- **Fecha:** 2026-12-10.
- **Aprobada por:** Product Owner, 2026-12-10.
- **Dependencia:** `02-usuarios-seguridad` — `COMPLETED`.
- **Constitución:** `spec/constitution/mission.md`, `roadmap.md` y `tech-stack.md`.

## 1. Objetivo

Implementar un directorio privado de reporteros y medios que permita registrar, localizar, consultar, editar y eliminar registros autorizados con sus datos de contacto, cuentas bancarias, ubicación y metadatos de trazabilidad, preservando la auditoría de todas las operaciones.

## 2. Por qué

El Directorio será la fuente central de destinatarios para el futuro módulo de Pagos. Necesita reemplazar el control disperso en Excel con una captura estructurada, búsqueda eficiente y permisos consistentes, sin introducir por ahora reportes o exportaciones que pertenecen a una fase posterior.

## 3. Alcance

### Dentro

- Catálogo único de registros con tipo **Reportero** o **Medio**.
- Folio único autogenerado e inmutable.
- Datos generales, ubicación y monto acordado de referencia.
- Múltiples teléfonos y correos por registro.
- Múltiples cuentas bancarias por registro.
- Catálogo estático de los **106 municipios de Yucatán**.
- Localidad como texto libre.
- Búsqueda general, filtros combinables y paginación.
- Alta, detalle, edición y eliminación física autorizada.
- Metadatos automáticos de creación y última actualización.
- Auditoría de consultas, altas, cambios, eliminaciones y denegaciones.
- Migraciones, pruebas, humo, verificación y auditoría independiente de cierre.

### Fuera

- Pagos y evidencias de pago.
- Exportación a Excel o PDF.
- Reportes y dashboard.
- Importación del Excel existente.
- Catálogo de localidades o dependencia geográfica localidad→municipio.
- Desactivación de registros del Directorio.
- Eliminación masiva o acciones en lote.
- Cifrado de campos bancarios a nivel de aplicación.
- Integraciones externas o nuevas dependencias.
- Modificación del modelo de usuarios, roles o autenticación.

## 4. Datos considerados

| Dato | Regla funcional |
|---|---|
| Folio | Único, automático, formato `DIR-000001`, no editable, no reutilizado. |
| Nombre | Texto obligatorio. |
| Tipo de registro | Obligatorio: Reportero o Medio. Editable; no modifica el folio. |
| Medio | Texto opcional; admite nombre de medio o referencia libre. |
| Tipo de medio | Texto opcional abierto. |
| Responsable | Texto opcional abierto. |
| Municipio | Opcional; si se captura debe provenir del catálogo de Yucatán. |
| Localidad | Texto libre opcional. |
| Cantidad | Monto acordado de referencia, opcional, decimal en MXN, no negativo. |
| Contactos | Cero o más teléfonos o correos electrónicos. |
| Cuentas | Cero o más cuentas con tarjeta, cuenta, clave, institución y titular. |
| Fecha de alta | Automática, no editable. |
| Última actualización | Automática, no editable. |
| Creado por | Usuario autenticado que dio el alta; automático, no editable. |
| Actualizado por | Último usuario que editó; automático, no editable. |

## 5. Reglas de negocio

### RN-01 — Registro único de Directorio

Cada registro representa un reportero o un medio completo dentro de un mismo catálogo. No se crea una relación obligatoria reportero→medio; el campo Medio permanece como texto abierto.

### RN-02 — Folio

El folio se genera automáticamente con secuencia global única, sin prefijo por tipo. Se muestra con el patrón `DIR-000001`, no es editable, no se reutiliza después de una eliminación y no cambia si el tipo de registro se modifica.

### RN-03 — Obligatoriedad

Solo Nombre y Tipo de registro son obligatorios. Medio, Tipo de medio, Responsable, Municipio, Localidad, Cantidad, Contactos y Cuentas son opcionales.

### RN-04 — Ubicación

- Municipio se selecciona del catálogo preconfigurado de los 106 municipios de Yucatán.
- Localidad se captura como texto libre y no depende de una tabla de localidades.
- Municipio y Localidad pueden quedar vacíos.

### RN-05 — Contactos

Un registro puede tener múltiples teléfonos y correos. Los correos deberán tener formato válido; los teléfonos se conservarán como texto para respetar formatos y ladas. No se guardarán filas completamente vacías.

### RN-06 — Cuentas bancarias

Un registro puede tener múltiples cuentas. Cada cuenta admite número de tarjeta, número de cuenta, número de clave, institución bancaria y titular. Los números se conservarán como texto para no perder ceros iniciales. No se exige una combinación mínima de campos ni cifrado en la aplicación; se aplican permisos y auditoría. Los datos bancarios completos no se copiarán a los eventos de auditoría.

### RN-07 — Cantidad

La cantidad es un monto de referencia en pesos mexicanos, sin conversión de moneda. Si se captura, deberá ser mayor o igual a cero, con dos decimales y sin alterar automáticamente los pagos futuros. El Directorio no calcula ni ejecuta pagos.

### RN-08 — Trazabilidad

El sistema registrará automáticamente fecha/hora y usuario de creación, así como fecha/hora y usuario de última actualización. Estos datos no serán editables por ningún rol.

### RN-09 — Roles y permisos

- **Administrador:** consultar, crear, editar y eliminar.
- **Editor:** consultar, crear y editar; no eliminar.
- **Visor:** únicamente consultar.
- Las denegaciones se aplican en servidor y no solo mediante la interfaz.

### RN-10 — Eliminación

La eliminación física es exclusiva de administradores, requiere confirmación y solo acepta POST. Al eliminar un registro se eliminan sus contactos y cuentas asociados; el evento de auditoría y el folio afectado permanecen.

Cuando en la fase 4 existan pagos asociados, la relación deberá proteger la integridad: un registro con pagos no podrá eliminarse. Esta prohibición se hará efectiva en la implementación de Pagos y será criterio obligatorio de esa feature.

### RN-11 — Búsqueda y filtros

- La búsqueda general se aplicará, como mínimo, sobre Nombre, Medio, Responsable y Folio.
- Los filtros serán combinables por Nombre, Medio, Municipio, Responsable, Tipo de medio y Folio.
- Las búsquedas de texto no distinguirán mayúsculas ni minúsculas.
- El resultado estará paginado y conservará los filtros al cambiar de página.

### RN-12 — Auditoría

Se registrarán en el módulo de auditoría existente:

- Consultas, búsquedas y filtros del Directorio.
- Consulta del detalle.
- Altas.
- Ediciones.
- Eliminaciones.
- Intentos denegados por permisos.
- Fallos de validación relevantes.

Cada evento conservará actor, fecha/hora, acción, resultado y folio u objetivo seguro. Nunca se duplicarán números de tarjeta, cuentas, claves, teléfonos, correos ni secretos en la descripción de auditoría.

## 6. Experiencia de uso

- Listado responsivo con búsqueda y filtros.
- Acciones visibles según permisos, sin confiar únicamente en su ocultamiento.
- Detalle con datos generales, ubicación, contactos, cuentas y trazabilidad.
- Formulario de alta y edición organizado en secciones.
- Sección de contactos con múltiples filas de tipo teléfono/correo.
- Sección de cuentas con múltiples filas bancarias.
- Confirmación explícita antes de eliminar.
- Mensajes claros de éxito o error; las denegaciones de permisos responderán 403.

## 7. Criterios de aceptación

### CA-01 — Catálogo de municipios

El sistema inicia con exactamente **106 municipios de Yucatán**, identificables y seleccionables sin consultas a servicios externos. Las pruebas comprueban el total y nombres representativos.

### CA-02 — Folio y alta mínima

Un administrador o editor puede crear un registro con Nombre y Tipo de registro. El sistema asigna automáticamente un folio único con formato `DIR-000001`. El folio no puede editarse.

### CA-03 — Datos opcionales

El alta funciona sin Medio, Tipo de medio, Responsable, Municipio, Localidad, Cantidad, contactos o cuentas. Si se captura una cantidad inválida o negativa, la operación se rechaza y queda auditada.

### CA-04 — Ubicación

El Municipio seleccionado proviene del catálogo estático. La Localidad se guarda como texto libre. Ambos pueden quedar vacíos.

### CA-05 — Contactos múltiples

Se pueden guardar varios teléfonos y correos para un mismo registro. Un correo inválido impide guardar con un error de validación; las filas vacías no se persisten.

### CA-06 — Cuentas múltiples

Se pueden guardar varias cuentas para un mismo registro. Los números se conservan con sus ceros y formato original. Guardar, editar o eliminar contactos/cuentas dentro de un registro produce un único evento de actualización del Directorio.

### CA-07 — Edición y trazabilidad

Un usuario autorizado puede editar los campos permitidos y cambiar el tipo de registro sin modificar el folio. El sistema conserva el creador original y actualiza el actor y la fecha de última modificación.

### CA-08 — Permisos

Administrador, Editor y Visor reciben únicamente las acciones de RN-09. Las pruebas invocan directamente las rutas para confirmar que la denegación ocurre en servidor y que genera auditoría.

### CA-09 — Búsqueda, filtros y paginación

La búsqueda y todos los filtros se combinan correctamente, no distinguen mayúsculas de minúsculas y paginan sin perder los parámetros. El Visor puede utilizarlos, pero no modificar datos.

### CA-10 — Detalle

El detalle muestra datos generales, contactos, cuentas y trazabilidad a los roles con permiso de consulta. Un identificador inexistente responde 404 y queda auditado.

### CA-11 — Eliminación

Solo un administrador puede eliminar, mediante POST y confirmación. Se eliminan contactos y cuentas asociados, pero el evento de auditoría permanece. Editor y Visor reciben denegación y el intento queda auditado.

### CA-12 — Auditoría de consultas y cambios

Cada búsqueda, consulta de detalle, alta, edición, eliminación, fallo relevante y acceso denegado genera exactamente un evento útil sin bucles. La auditoría no contiene números completos de cuentas, claves, tarjetas, teléfonos, correos ni secretos.

### CA-13 — Migraciones y calidad

Las migraciones se aplican en una base vacía y en testing. `make verify`, `make smoke` y `make check-prod` terminan correctamente con las pruebas nuevas.

### CA-14 — Cierre controlado

El Reviewer independiente emite `APPROVED` después de revisar criterios, permisos, migraciones, catálogo, auditoría y evidencias; el Product Owner aprueba el cierre.

## 8. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Catálogo municipal incompleto o con nombres incorrectos | Cargar un archivo versionado y validado con exactamente 106 municipios y claves INEGI. |
| Folios duplicados por concurrencia | Generación transaccional y restricción única en base de datos. |
| Pérdida de ceros en cuentas o teléfonos | Almacenar números como texto. |
| Exposición de datos bancarios en auditoría o logs | Registrar solo folio/tipo de objetivo; prohibir payloads sensibles. |
| Eliminación futura de registros con pagos | Añadir relación protegida y prueba de bloqueo en `04-pagos`. |
| Guardado parcial del formulario y sus contactos/cuentas | Validación completa y guardado transaccional; auditoría del fallo. |
| Duplicados de nombre o medio | Permitidos; el folio es el identificador único. |
| Exceso de registros de auditoría por búsquedas | Un evento por operación, no uno por fila consultada. |
| Alcance desplazado a exportaciones | Mantener Excel/PDF fuera de esta feature. |

## 9. Gates humanos

- Aprobación de este `spec.md` antes de generar `plan.md` y `task.md`.
- Aprobación del modelo, catálogo municipal, permisos y migraciones.
- Aprobación de las operaciones de escritura y eliminación.
- Aprobación del Reviewer independiente y del Product Owner para cerrar la feature.

## 10. Evidencia requerida al cierre

- Resultados de `make verify`, `make smoke` y `make check-prod`.
- Prueba del total de 106 municipios.
- Folios únicos y no editables.
- Matriz de permisos Administrador/Editor/Visor.
- Pruebas de contactos y cuentas múltiples.
- Búsqueda, filtros y paginación verificados.
- Eliminación y conservación de auditoría.
- Ausencia de datos sensibles en auditoría y logs.
- Veredicto del Reviewer y aprobación del Product Owner.
