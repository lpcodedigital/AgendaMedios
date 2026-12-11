# Plan técnico — Feature 04: Pagos

- **Estado:** AUTORIZADO PARA EJECUCIÓN — Product Owner, 2026-12-10.
- **Fecha:** 2026-12-10.
- **Especificación aprobada:** `spec.md`.
- **Feature previa:** `03-directorio` — `COMPLETED`.
- **Stack autorizado:** `spec/constitution/tech-stack.md`.

## 1. Resultado técnico

Incorporar una aplicación `apps.payments` para registrar pagos ya realizados con snapshot histórico del destinatario, evidencias privadas y auditoría, reutilizando autenticación, roles, Directorio, auditoría append-only, Bootstrap y la verificación existente.

No se agregarán dependencias.

## 2. Investigación y restricciones

La investigación utilizó Context7. Fuentes principales:

- Uploads y archivos: https://docs.djangoproject.com/en/5.2/topics/http/file-uploads/
- `FileField` y almacenamiento: https://docs.djangoproject.com/en/5.2/ref/models/fields/
- Transacciones y `on_commit`: https://docs.djangoproject.com/en/5.2/topics/db/transactions/
- Formularios múltiples: https://docs.djangoproject.com/en/5.2/topics/http/file-uploads/#uploading-multiple-files
- Pillow 13 y seguridad de imágenes: https://github.com/python-pillow/pillow/blob/13.0.0/docs/handbook/security.rst

Hechos comprobados que sustentan el diseño:

- `FileField.upload_to` puede ser una función y el almacenamiento por defecto usa `MEDIA_ROOT`.
- `request.FILES.getlist` permite recibir múltiples archivos.
- Un formulario múltiple requiere un `MultipleFileField`/widget personalizado.
- Los archivos relacionados no se eliminan automáticamente al borrar el modelo; el ciclo de vida debe gestionarse explícitamente.
- `transaction.on_commit` permite posponer eliminaciones físicas hasta confirmar la transacción.
- `FileResponse` permite servir archivos de forma autenticada y controlada.
- Pillow recomienda limitar formatos, tratar advertencias de descompresión como errores y no cargar imágenes truncadas.
- Django 5.2 documenta `UniqueConstraint` condicional; no se usará aquí porque los duplicados están permitidos.
- Context7 sirvió Django 5.2 estable al no existir índice específico de 5.2.20. La versión exacta se comprobará durante la implementación.

Restricciones:

- Sin `django-storages`, antivirus, OCR, procesamiento asíncrono ni CDN.
- Sin rutas públicas para `MEDIA_URL`.
- Sin modificar `contacts` ni `bank_accounts` del Directorio.
- El destinatario y su snapshot no cambian después del alta.
- No se agregan reportes ni exportaciones.
- No se cambia la política de contraseñas, usuarios o auditoría.

## 3. Modelo de datos

### `payments.Payment`

| Campo | Contrato |
|---|---|
| `directory_entry` | FK a `DirectoryEntry`, `PROTECT`, `related_name="payments"`. |
| `recipient_folio` | Texto inmutable, máximo 16. |
| `recipient_name` | Texto inmutable, máximo 200. |
| `recipient_medium` | Texto inmutable, máximo 200, puede quedar vacío. |
| `recipient_kind` | Reportero o Medio, inmutable. |
| `amount` | Decimal 12,2, mayor que cero. |
| `period_year` | Entero positivo. |
| `period_month` | Entero entre 1 y 12. |
| `deposit_date` | Fecha, no futura. |
| `notes` | Texto opcional, máximo 2000 en formulario. |
| `created_at` | Fecha/hora automática. |
| `updated_at` | Fecha/hora automática. |
| `created_by` | FK de usuario, `PROTECT`, no editable. |
| `updated_by` | FK de usuario, `PROTECT`, no editable. |

Características:

- Orden por `-deposit_date`, `-id`.
- Check constraints para monto mayor que cero y mes entre 1 y 12.
- Validación `clean()` para periodo y fecha no futuros usando `timezone.localdate()`.
- Índices por entrada, año/mes, fecha de depósito, nombre histórico y medio histórico.
- Guard de inmutabilidad para `directory_entry`, snapshot, `created_at` y `created_by`.
- No existe un estado; toda fila representa un pago realizado.

### `payments.PaymentEvidence`

| Campo | Contrato |
|---|---|
| `payment` | FK a `Payment`, `CASCADE`, `related_name="evidence_files"`. |
| `file` | `FileField` con ruta generada por función. |
| `original_name` | Nombre original saneado, máximo 255. |
| `content_type` | Tipo canónico validado (`image/jpeg`, `image/png`, `application/pdf`). |
| `size` | Entero positivo en bytes. |
| `created_at` | Fecha/hora automática. |

Ruta de archivo:

- `payments/<año>/<mes>/<uuid>.<extensión>`.
- Se usa un UUID y una extensión derivada del contenido validado.
- Nunca se usa directamente el nombre original como ruta.
- El almacenamiento es el `MEDIA_ROOT` privado del proyecto.

## 4. Snapshot e inmutabilidad

Al crear un pago:

1. El formulario selecciona un `DirectoryEntry` persistido.
2. El servicio copia folio, nombre, medio y tipo.
3. El pago guarda además la FK protegida para trazabilidad.
4. Los campos de snapshot no se incluyen en el formulario de edición.
5. La edición solo actualiza monto, periodo, fecha, notas y evidencias.
6. Si el Directorio cambia después, los pagos conservan sus valores históricos.

La auditoría de eliminación conservará una identificación segura del pago eliminado —identificador, folio histórico, nombre, medio, periodo y monto— dentro de los límites del campo de descripción, sin archivos, rutas ni datos bancarios. Los archivos y el registro del pago no se pueden recuperar tras una eliminación física.

## 5. Validaciones

- Monto: obligatorio, decimal, mayor que cero, dos posiciones.
- Periodo: año/mes obligatorios, no futuro respecto a `America/Merida`.
- Fecha de depósito: obligatoria y no futura.
- Destinatario: obligatorio y existente al crear.
- Notas: opcionales, máximo 2000 caracteres en el formulario.
- Evidencias: máximo 10 por pago, máximo 15 MB cada una.
- Archivos: JPG, PNG o PDF validados por contenido.
- Formularios y servicios nunca aceptan el snapshot desde datos del cliente.

## 6. Archivos

### Validación

Módulo dedicado de archivos:

- Comprobar tamaño mayor que cero y menor o igual a 15 MB.
- Comprobar extensión permitida.
- Imágenes:
  - Abrir con Pillow indicando formatos permitidos.
  - Aceptar únicamente JPEG o PNG coincidentes.
  - Tratar `DecompressionBombWarning` como error y respetar `MAX_IMAGE_PIXELS`.
  - Detectar imágenes truncadas o ilegibles.
  - Canonizar `content_type`.
- PDF:
  - Exigir extensión `.pdf` y firma `%PDF-`.
  - Canonizar `application/pdf`.
  - No se hará análisis profundo ni antivirus.
- Archivos con MIME declarado diferente al contenido real se rechazan cuando el contenido no corresponde.
- El nombre original se conserva saneado solo para mostrar y descargar; no determina la ruta.

### Ciclo de vida

- Las altas se guardan en la misma transacción que el pago.
- Si falla la transacción, se eliminan los archivos físicos recién guardados.
- Al quitar una evidencia durante edición, la fila se elimina de la base y el archivo se elimina después del commit.
- Los fallos de eliminación física se informan como advertencia; no se presentan como éxito completo.
- Al eliminar un pago se recopilan las rutas, se elimina el pago y sus filas, y después del commit se eliminan los archivos.
- Se probará el ciclo completo con almacenamiento temporal aislado.

### Descarga

- Vista autenticada por ID de evidencia.
- Permiso `payments.view_payment`.
- Imágenes: respuesta inline con tipo canónico seguro.
- PDF: respuesta como adjunto.
- `X-Content-Type-Options: nosniff`.
- No se usan rutas públicas de `MEDIA_URL`.
- Se audita la descarga antes de entregar el archivo y los fallos por archivo inexistente o permisos.

## 7. Duplicidad

Servicio de detección:

- Mismo `directory_entry`, mismo año y mes.
- En edición excluye el propio pago.
- Si existe otro pago y no hay confirmación, devuelve una advertencia controlada sin escribir.
- La vista vuelve a mostrar el formulario con la advertencia y un campo oculto de confirmación.
- El usuario puede cancelar o reenviar con confirmación.
- No se crea una restricción única.

## 8. Servicios transaccionales

`apps.payments.services`:

- Crear pago con evidencias.
- Actualizar pago y evidencias.
- Eliminar pago y archivos.
- Detectar duplicados.
- Validar permisos.
- Validar snapshot, monto, periodo y fecha.
- Registrar auditoría de éxito/fallo sin dobles eventos.
- Limpiar archivos huérfanos ante rollback.

La vista no auditará dos veces el mismo fallo del servicio.

## 9. Permisos e integridad

Permisos del modelo:

- `payments.add_payment`
- `payments.change_payment`
- `payments.delete_payment`
- `payments.view_payment`

Grupos:

- **Administrador:** los cuatro.
- **Editor:** view/add/change.
- **Visor:** view.

`apps.payments` se registrará antes de `apps.accounts` para que los permisos existan cuando se sincronicen los grupos.

La FK a Directorio usa `PROTECT`. El servicio existente de eliminación del Directorio ya captura `ProtectedError`; se añadirá una prueba real de bloqueo con un pago.

## 10. Consulta y UI

Rutas namespace `payments`:

- `payments:list`
- `payments:detail`
- `payments:create`
- `payments:edit`
- `payments:delete`
- `payments:evidence` — descarga/visualización autenticada

Listado:

- Filtros por nombre histórico, medio histórico, mes, año, fecha exacta de depósito y usuario creador.
- Búsqueda general opcional sobre snapshot y notas.
- Paginación de 25.
- Orden por fecha de depósito descendente.
- Enlace condicionado por permisos.

Detalle:

- Snapshot del destinatario.
- Monto, periodo, fecha, notas y trazabilidad.
- Enlaces autenticados a cada evidencia.
- Acciones de edición/eliminación según permisos.

Formulario:

- Selector de destinatario con búsqueda local y agrupación por tipo.
- En edición, destinatario deshabilitado y snapshot visible como solo lectura.
- Valores iniciales de periodo y fecha actuales.
- Fecha máxima de hoy y restricciones equivalentes en servidor.
- Campo múltiple para archivos, además de una opción de cámara en móvil.
- Vista previa/retiro de imágenes antes de guardar.
- Lista de evidencias existentes con opción de eliminar.
- Advertencia de duplicidad.

Plantillas previstas:

- `templates/payments/list.html`
- `templates/payments/detail.html`
- `templates/payments/form.html`
- `templates/payments/delete_confirm.html`
- `templates/payments/_evidence_existing.html`
- `static/payments/payment-form.js`

## 11. Auditoría

Nuevas acciones:

- `CREATE_PAYMENT`
- `UPDATE_PAYMENT`
- `DELETE_PAYMENT`
- `VIEW_PAYMENT`
- `DOWNLOAD_PAYMENT_EVIDENCE`

Nuevo módulo:

- `PAYMENTS`

Se registra:

- Consulta de listado y detalle.
- Alta, edición y eliminación.
- Descarga exitosa y fallida.
- Denegaciones y fallos relevantes.

No se registran:
- Archivos ni contenido.
- Rutas internas.
- Números de cuenta o tarjeta.
- Secretos.
- Cuerpos completos de petición.

La consulta de auditoría existente mostrará el nuevo módulo y acciones.

## 12. Pruebas mínimas

### Modelos y validaciones

- Snapshot correcto y FK `PROTECT`.
- Monto cero/negativo rechazado y decimales válidos.
- Periodo no futuro y mes válido.
- Fecha de depósito futura rechazada.
- Inmutabilidad del snapshot, destinatario y creador.
- Cascada de evidencias al eliminar el pago.
- Bloqueo real de eliminación de Directorio con pago.

### Archivos

- JPG/PNG/PDF válidos.
- Archivo corrupto, tipo falso, extensión inválida, tamaño excedido y exceso de cantidad.
- PDF con firma inválida.
- Nombres seguros y rutas por año/mes con UUID.
- Limpieza tras rollback.
- Eliminación de archivos tras commit.
- Advertencia por fallo de removido físico.

### Duplicidad

- Crear segundo pago mismo destinatario/periodo muestra advertencia y no guarda sin confirmar.
- Confirmación permite guardar.
- Periodo distinto no advierte.
- Edición excluye el propio pago.
- Cancelar la advertencia no persiste cambios.

### Permisos y UI

- Anónimos redirigidos.
- Matriz Administrador/Editor/Visor.
- Visor descarga evidencias pero no crea/edita/elimina.
- Editor crea/edita pero no elimina.
- Formulario con defaults, límites y campos no editables.
- Vista previa/cámara/presentación responsiva según pruebas de plantilla y JS estático.

### Consulta y auditoría

- Filtros combinables y paginación.
- Nombre/medio históricos aunque el Directorio cambie.
- Consultas y descargas auditadas.
- Descarga denegada, archivo inexistente y sin acceso público.
- Eliminación conserva evento de auditoría y elimina archivos.
- Sin datos sensibles en auditoría.

### Integración

- Migraciones en base limpia y testing.
- `make verify`, `make smoke` y `make check-prod`.
- Humo de Pagos en testing aislado sin secretos reales.
- Auditoría independiente de cierre.

## 13. Trazabilidad

| Criterios | Evidencia |
|---|---|
| CA-01–CA-03 | Pruebas de alta, defaults, montos y fechas. |
| CA-04–CA-05 | Snapshot, edición restringida y duplicidad. |
| CA-06 | Matriz de permisos por rol. |
| CA-07–CA-09 | Archivos, límites, móvil y edición de evidencias. |
| CA-10–CA-12 | Descargas, eliminación y protección del Directorio. |
| CA-13–CA-14 | Filtros, auditoría y ausencia de datos sensibles. |
| CA-15 | Migraciones y verificación integral. |
| CA-16 | Reviewer independiente y aprobación del Product Owner. |

## 14. Gates y límites

- Este plan y `task.md` deben autorizarse antes de `/start-task`.
- Gates humanos: modelos/snapshot/migraciones, archivos y descargas, escrituras, eliminación, integridad e integración.
- No se implementan reportes, dashboard, exportaciones ni OCR.
- No se agregan dependencias.
- Si la validación de archivos no puede cumplir los límites sin dependencias adicionales, se detiene y escala.
