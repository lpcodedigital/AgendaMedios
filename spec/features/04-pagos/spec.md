# Feature 04 — Pagos

- **Estado:** APROBADO.
- **Fecha:** 2026-12-10.
- **Aprobada por:** Product Owner, 2026-12-10.
- **Dependencia:** `03-directorio` — `COMPLETED`.
- **Constitución:** `spec/constitution/mission.md`, `roadmap.md` y `tech-stack.md`.

## 1. Objetivo

Registrar pagos ya realizados a reporteros y medios, conservando la identidad histórica del destinatario, el monto, el periodo, la fecha de depósito, notas y evidencias digitales, con permisos y auditoría.

## 2. Por qué

El Directorio identifica a los destinatarios, pero todavía no registra los pagos mensuales ni sus comprobantes. Esta feature digitaliza ese proceso sin implementar todavía reportes, exportaciones o dashboard, y establece la integridad necesaria para que un registro con pagos no pueda eliminarse desde el Directorio.

## 3. Alcance

### Dentro

- Registro de pagos ya realizados, sin estados.
- Selección de un reportero o medio existente en el Directorio.
- Snapshot inmutable de folio, nombre, medio y tipo del destinatario.
- Monto obligatorio en MXN.
- Periodo compuesto por mes y año.
- Fecha de depósito.
- Notas de texto libre.
- Cero o más evidencias JPG, PNG o PDF.
- Carga múltiple desde archivos o galería móvil y captura desde cámara.
- Vista previa de fotos y opción de repetir la captura antes de guardar.
- Advertencia no bloqueante por pagos existentes del mismo destinatario y periodo.
- Listado, detalle, filtros y paginación.
- Alta y edición.
- Eliminación física exclusiva de administradores, incluidos los archivos.
- Protección del Directorio cuando existan pagos asociados.
- Auditoría de consultas, descargas, altas, ediciones, eliminaciones y denegaciones.
- Migraciones, pruebas, humo y auditoría independiente de cierre.

### Fuera

- Ejecución de pagos o integración bancaria.
- Lectura automática u OCR de comprobantes.
- Comparación automática entre el monto capturado y la imagen.
- Estados, aprobaciones o cancelaciones de pago.
- Reportes, dashboard y exportaciones Excel/PDF.
- Importación del Excel existente.
- Eliminación masiva.
- Antivirus o análisis profundo de PDF.
- Modificación del modelo de usuarios o roles.
- Nuevas dependencias no aprobadas.

## 4. Datos considerados

| Dato | Regla funcional |
|---|---|
| Destinatario | Obligatorio en el alta; debe existir en el Directorio. |
| Snapshot de folio | Copia inmutable del folio del destinatario. |
| Snapshot de nombre | Copia inmutable del nombre mostrado al registrar. |
| Snapshot de medio | Copia inmutable del medio mostrado al registrar; puede quedar vacío. |
| Snapshot de tipo | Reportero o Medio, copiado al registrar. |
| Monto | Obligatorio, mayor que cero, MXN, dos decimales. |
| Periodo | Mes y año obligatorios; no puede ser futuro. |
| Fecha de depósito | Obligatoria; no puede ser futura. |
| Notas | Texto libre opcional. |
| Evidencias | Cero o más archivos JPG/PNG/PDF, máximo 10, máximo 15 MB cada uno. |
| Fecha de alta | Automática y no editable. |
| Última actualización | Automática y no editable. |
| Creado por | Usuario autenticado que registra el pago; automático. |
| Actualizado por | Último usuario que edita; automático. |

## 5. Reglas de negocio

### RN-01 — Pago ya realizado

Cada registro representa un pago efectuado. No existirán estados pendiente, pagado, cancelado ni equivalentes.

### RN-02 — Snapshot del destinatario

Al crear el pago se copiarán folio, nombre, medio y tipo del registro del Directorio. Estos valores no cambiarán aunque el Directorio se edite posteriormente. El destinatario y su snapshot serán inmutables después del alta.

La referencia al registro del Directorio se conservará para trazabilidad y quedará protegida contra eliminación mientras existan pagos.

### RN-03 — Obligatoriedad

Serán obligatorios:

- Destinatario.
- Monto.
- Mes y año del periodo.
- Fecha de depósito.

Notas y evidencias serán opcionales.

### RN-04 — Monto

El monto se capturará manualmente, sin OCR ni comparación con la evidencia. Deberá ser mayor que cero, con máximo dos decimales y moneda MXN. No se admitirán montos negativos ni cero.

### RN-05 — Periodo

- Tomará por defecto el mes y año actuales.
- Permitirá seleccionar periodos anteriores.
- No permitirá periodos posteriores al mes actual.
- La validación usará la fecha actual en `America/Merida`.
- El periodo es independiente de la fecha de depósito.

### RN-06 — Fecha de depósito

- Tomará por defecto la fecha actual.
- Podrá modificarse hacia fechas anteriores.
- No podrá ser futura.
- La validación usará la fecha actual en `America/Merida`.

### RN-07 — Notas

Se permitirá texto libre para aclaraciones. Las notas no modificarán la identidad histórica ni el monto y no sustituirán la evidencia.

### RN-08 — Pagos duplicados

Se permitirán varios pagos para el mismo destinatario y periodo. Antes de guardar, el sistema consultará si ya existe otro pago con el mismo destinatario y periodo y mostrará una advertencia no bloqueante similar a:

> “Este destinatario ya tiene un pago registrado en este periodo. ¿Deseas continuar?”

- El usuario podrá cancelar o confirmar.
- Al editar, la comprobación excluirá el propio pago.
- La advertencia no impide guardar si se confirma.
- No existirá restricción única de destinatario/periodo.

### RN-09 — Evidencias

- Evidencias opcionales: cero, una o varias.
- Máximo 10 archivos por pago, incluyendo existentes y nuevos al editar.
- Máximo 15 MB por archivo.
- Formatos permitidos: JPG, PNG y PDF.
- Se validará el contenido real y no solamente extensión o tipo declarado.
- Los nombres internos se generarán automáticamente para evitar colisiones y rutas peligrosas.
- En edición se podrán agregar evidencias y eliminar individualmente las existentes.
- No se mostrarán ni descargarán archivos públicamente.

### RN-10 — Captura móvil y vista previa

- El campo de evidencias admitirá selección múltiple desde computadora, archivos o galería.
- En dispositivos móviles se ofrecerá abrir la cámara para fotografiar la evidencia.
- Las fotos podrán previsualizarse antes de enviar.
- El usuario podrá retirar o repetir una foto antes de guardar.
- Los PDF podrán seleccionarse desde archivos; no serán capturados con la cámara.

### RN-11 — Edición

Se podrán editar:

- Monto.
- Periodo.
- Fecha de depósito.
- Notas.
- Evidencias existentes y nuevas.

No se podrán editar:

- Destinatario.
- Snapshot de folio, nombre, medio y tipo.
- Fecha original de creación.
- Usuario creador.

Toda edición conservará y actualizará la trazabilidad del usuario que modifica.

### RN-12 — Roles y permisos

- **Administrador:** consultar, crear, editar y eliminar pagos y evidencias.
- **Editor:** consultar, crear y editar; no eliminar pagos.
- **Visor:** consultar pagos y descargar evidencias.

La descarga de evidencias requiere permiso de consulta del pago. Las reglas se verificarán en servidor y no solo ocultando controles.

### RN-13 — Consulta y filtros

- Búsqueda y filtros por nombre histórico del destinatario, medio histórico, periodo, fecha de depósito y usuario creador.
- El nombre y medio filtrados serán los del snapshot, no los valores actuales del Directorio.
- Los filtros serán combinables.
- El listado estará paginado y ordenado por fecha de depósito descendente y, como desempate, por identificador.
- El detalle mostrará snapshot, datos del pago, notas, evidencias y trazabilidad.

### RN-14 — Descarga de evidencias

- Toda descarga exigirá autenticación y permiso de consulta.
- Las imágenes podrán visualizarse de forma autenticada.
- Los PDF se entregarán como descarga adjunta.
- No se publicará una URL de medios abierta.
- Cada descarga, éxito o fallo, quedará auditada.

### RN-15 — Eliminación

- Solo Administrador podrá eliminar un pago.
- Requerirá confirmación explícita.
- La acción solo se ejecutará por POST.
- Se eliminarán el pago y todos sus archivos de evidencia.
- El evento de auditoría y el snapshot permanecerán como evidencia histórica.
- Un fallo al eliminar archivos no dejará el pago parcialmente eliminado sin diagnóstico.

### RN-16 — Integridad con Directorio

Mientras un registro del Directorio tenga pagos asociados:

- Su eliminación quedará bloqueada.
- El intento quedará auditado.
- El usuario verá un error de negocio sin perder datos.

### RN-17 — Auditoría

Se auditarán:

- Consultas del listado, filtros y detalle.
- Altas.
- Ediciones.
- Eliminaciones.
- Descargas de evidencias, exitosas y fallidas.
- Intentos denegados.
- Fallos relevantes de validación.

Cada evento conservará actor, fecha/hora, acción, resultado y objetivo seguro. No almacenará contenido de archivos, rutas internas, datos personales completos ni secretos.

## 6. Experiencia de uso

- Listado responsivo con filtros y paginación.
- Detalle con snapshot histórico, monto, periodo, fecha, notas, evidencias y trazabilidad.
- Formulario de alta con valores actuales por defecto.
- Formulario de edición con destinatario y snapshot no editables.
- Selector de destinatario con búsqueda sobre los registros del Directorio.
- Selector de mes y año con límite superior en el periodo actual.
- Fecha de depósito con límite máximo en hoy.
- Zona de evidencias con selección múltiple, cámara, vista previa y retiro antes de guardar.
- Lista de evidencias existentes con enlaces de consulta y opción de eliminación durante la edición.
- Confirmación antes de eliminar el pago.
- Mensajes claros de éxito, error y duplicidad.

## 7. Criterios de aceptación

### CA-01 — Alta mínima

Un usuario autorizado puede crear un pago seleccionando un destinatario y capturando monto, periodo y fecha de depósito, sin notas ni evidencias.

### CA-02 — Valores iniciales y validación temporal

El formulario propone el mes/año actual y la fecha actual. Acepta periodos y fechas anteriores, rechaza periodos y fechas futuras y guarda correctamente un pago válido.

### CA-03 — Monto

Se rechazan cero, valores negativos, más de dos decimales y montos vacíos. Un monto positivo válido se conserva y muestra con dos decimales.

### CA-04 — Snapshot inmutable

Al crear un pago se copian folio, nombre, medio y tipo del Directorio. Si se edita el Directorio, el pago conserva y muestra sus valores históricos. El formulario de edición no permite cambiar de destinatario.

### CA-05 — Duplicidad

Al guardar un pago para el mismo destinatario y periodo de otro existente, el sistema muestra la advertencia y no guarda hasta que el usuario confirme. Al cancelar no se crea nada. Al confirmar se guarda un segundo pago. En edición, el propio pago no se considera duplicado.

### CA-06 — Permisos

Administrador, Editor y Visor reciben únicamente las acciones de RN-12. Las pruebas invocan directamente las rutas para comprobar la denegación en servidor y el evento de auditoría.

### CA-07 — Evidencias opcionales y múltiples

Un pago funciona con cero, una o varias evidencias. Se aceptan JPG, PNG y PDF válidos y se rechazan archivos corruptos, formatos no permitidos, más de 10 archivos o archivos mayores de 15 MB, sin crear un pago parcial.

### CA-08 — Carga móvil y vista previa

La interfaz permite seleccionar archivos o galería, abrir la cámara para fotos, previsualizar imágenes y retirarlas o repetirlas antes de guardar. El flujo es utilizable en pantallas móviles.

### CA-09 — Edición de evidencias

Durante una edición autorizada se pueden agregar archivos y eliminar evidencias existentes, respetando el máximo total de 10. Al eliminar una evidencia se elimina su archivo físico y el cambio se audita.

### CA-10 — Descarga protegida

Usuarios autorizados pueden visualizar imágenes y descargar PDF sin acceso público. Las descargas exitosas y los intentos denegados quedan auditados. Un archivo inexistente responde de forma controlada y se registra el fallo.

### CA-11 — Eliminación de pago

Solo Administrador puede eliminar, mediante POST y confirmación. Se eliminan el pago y sus archivos. Un fallo de borrado de archivos se informa y no se presenta como éxito. El evento de auditoría y el snapshot permanecen.

### CA-12 — Protección del Directorio

Con un pago asociado, intentar eliminar su registro del Directorio queda bloqueado, no elimina el pago ni el registro y genera un evento de fallo. Sin pagos, el Directorio conserva su comportamiento aprobado.

### CA-13 — Búsqueda y filtros

Los filtros por nombre histórico, medio histórico, periodo, fecha de depósito y usuario creador funcionan y se combinan. La paginación conserva filtros y el orden es estable.

### CA-14 — Auditoría sin datos sensibles

Las operaciones de RN-17 generan eventos con actor, fecha, acción, resultado y objetivo seguro. No se almacenan archivos, imágenes, rutas internas, contenido de notas ni secretos en el evento.

### CA-15 — Migraciones y calidad

Las migraciones se aplican en una base vacía y en testing. `make verify`, `make smoke` y `make check-prod` terminan correctamente con las pruebas nuevas.

### CA-16 — Cierre controlado

El Reviewer independiente emite `APPROVED` después de revisar criterios, permisos, archivos, migraciones, protección del Directorio y auditoría. El Product Owner aprueba el cierre.

## 8. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Archivos huérfanos si falla la transacción | Registrar rutas temporales, limpiar en fallo y eliminar archivos definitivamente solo tras el commit. |
| Archivos maliciosos o tipos falseados | Límite de tamaño, allowlist real de formatos y validación de imágenes; PDF con firma mínima y descarga adjunta. |
| Bombas de descompresión | Mantener límites de Pillow, tratar advertencias como error y no desactivar `MAX_IMAGE_PIXELS`. |
| PDFs no validados profundamente | Aceptar solo firma/estructura básica, descargar como adjunto y documentar ausencia de antivirus. |
| Acceso público a evidencias | Servir únicamente por vista autenticada y auditada, sin rutas públicas de `MEDIA_URL`. |
| Eliminación irreversible accidental | Permiso exclusivo, confirmación explícita y auditoría del snapshot. |
| Duplicados no deseados | Advertencia previa y confirmación; la duplicidad legítima sigue permitida. |
| Snapshot desactualizado | Es intencional: preserva la identidad histórica. |
| Directorio con pagos eliminado | FK `PROTECT`, captura del error de negocio y prueba de integración. |
| Fechas futuras por zona horaria | Validación con fecha local `America/Merida`. |
| Alcance desplazado a reportes u OCR | Mantenerlos fuera de esta feature. |

## 9. Gates humanos

- Aprobación de este `spec.md` antes de generar `plan.md` y `task.md`.
- Aprobación de modelos de pago y evidencia, almacenamiento privado, permisos y migraciones.
- Aprobación del flujo de archivos y seguridad de descargas.
- Aprobación de eliminación de pagos y evidencias.
- Aprobación del Reviewer independiente y del Product Owner para cerrar la feature.

## 10. Evidencia requerida al cierre

- Resultados de `make verify`, `make smoke` y `make check-prod`.
- Pruebas de snapshot inmutable y edición restringida.
- Validación de montos, periodos y fechas no futuras.
- Advertencia de duplicidad y confirmación.
- Pruebas de archivos válidos, inválidos, límites y eliminación física.
- Captura/preview/retoma móvil verificada en pruebas de interfaz cuando sea viable.
- Descargas autenticadas y auditoría de accesos.
- Eliminación de pago y archivos con auditoría persistente.
- Bloqueo real de eliminación del Directorio con pagos.
- Matriz de permisos Administrador/Editor/Visor.
- Veredicto del Reviewer y aprobación del Product Owner.
