# Feature 02 — Usuarios y seguridad

- **Estado:** APROBADO.
- **Fecha:** 2026-12-10.
- **Aprobada por:** Product Owner, 2026-12-10.
- **Dependencia:** `01-base-proyecto` — `COMPLETED`.
- **Constitución:** `spec/constitution/mission.md`, `roadmap.md` y `tech-stack.md`.

## 1. Objetivo

Incorporar autenticación, administración privada de usuarios, roles y permisos, desactivación de cuentas, restablecimiento seguro de contraseñas y una base de auditoría que permita controlar quién accede y qué operaciones realiza cada usuario.

## 2. Por qué

AgendaMedios contiene información confidencial. Antes de incorporar Directorio y Pagos es necesario asegurar que solo las personas autorizadas puedan entrar, que cada perfil tenga los privilegios correctos y que las acciones queden asociadas a un usuario sin perder trazabilidad cuando una cuenta deje de estar activa.

## 3. Alcance

### Dentro

- Inicio y cierre de sesión con nombre de usuario único y contraseña.
- Protección de todas las áreas operativas actuales y futuras, salvo el endpoint técnico de salud.
- Roles **Administrador**, **Editor** y **Visor**, con permisos verificados en el servidor.
- Administración de usuarios exclusiva de administradores.
- Creación, consulta y edición de cuentas, asignación y cambio de roles.
- Desactivación y reactivación de cuentas, sin eliminación física de usuarios.
- Protección contra autodesactivación y contra pérdida del último administrador activo.
- Tres cuentas iniciales: un administrador, un editor y un visor.
- Cambio de contraseña por el propio usuario autenticado.
- Restablecimiento por administrador con contraseña temporal aleatoria, visible una sola vez.
- Cambio obligatorio de contraseña después de un restablecimiento administrativo.
- Historial de auditoría independiente, de solo lectura y exclusivo para administradores.
- Auditoría de autenticación, administración de usuarios y consultas de los módulos habilitados en esta feature.
- Migraciones, pruebas, verificación integral y auditoría independiente de cierre.

### Fuera

- Directorio, Pagos, Reportes y Dashboard.
- Eliminación física de usuarios o de eventos de auditoría.
- Registro público de cuentas.
- Recuperación de contraseña por correo electrónico.
- Autenticación multifactor, SSO, OAuth o integración con proveedores externos.
- Edición libre de la matriz de permisos por parte de usuarios no autorizados.
- Despliegue en VPS o cambios de infraestructura de producción.
- Nuevas dependencias no aprobadas en la constitución.
- Importación de usuarios o datos existentes.

## 4. Reglas de negocio

### RN-01 — Acceso privado

Toda funcionalidad operativa exigirá una sesión válida. Las credenciales inválidas producirán un mensaje genérico que no revele si el usuario existe. El endpoint técnico `/health/` seguirá siendo la única excepción pública por no exponer información sensible.

### RN-02 — Roles y permisos

- **Administrador:** acceso completo, incluidos usuarios y auditoría. En módulos futuros podrá realizar las acciones de eliminación permitidas por sus especificaciones.
- **Editor:** consultar, crear y editar información operativa; no eliminar ni acceder a usuarios o auditoría.
- **Visor:** consultar información operativa; no crear, editar, eliminar ni acceder a usuarios o auditoría.

Los permisos se comprobarán en el servidor, no solamente ocultando opciones visuales. Los administradores podrán reasignar roles a los usuarios. Cualquier cambio futuro de la matriz de permisos requerirá una modificación controlada y aprobada, no una edición libre fuera del flujo SDD.

### RN-03 — Cuentas iniciales

El sistema dispondrá de una cuenta inicial por rol. Sus contraseñas se establecerán durante el aprovisionamiento mediante un mecanismo local seguro, sin escribirlas en código, documentación, historial o repositorio. Estas tres cuentas no estarán obligadas a cambiar su contraseña en el primer acceso.

### RN-04 — Administración de usuarios

Solo los administradores podrán crear, consultar y editar cuentas, cambiar roles, desactivarlas o reactivarlas. Los usuarios no se eliminarán físicamente. La información mínima será nombre de usuario único, rol, estado activo y datos automáticos de trazabilidad; no se exigirá correo electrónico para la autenticación o recuperación.

### RN-05 — Desactivación y reactivación

- Una cuenta desactivada no podrá autenticarse y sus sesiones existentes dejarán de ser válidas.
- La desactivación conservará la cuenta, su historial y sus referencias como actor.
- Solo un administrador podrá reactivar una cuenta.
- Un administrador no podrá desactivarse a sí mismo.
- Ninguna acción podrá dejar el sistema sin al menos un administrador activo, incluida desactivación o reducción de privilegios.

### RN-06 — Contraseñas propias y restablecidas

Todo usuario activo podrá cambiar su propia contraseña. Cuando un administrador restablezca la de otra cuenta activa:

1. El sistema generará una contraseña temporal aleatoria.
2. La mostrará una sola vez al administrador para entregarla por un canal seguro.
3. No permitirá consultarla nuevamente ni la almacenará en texto legible, logs o auditoría.
4. Obligará al usuario a cambiarla antes de acceder a cualquier funcionalidad operativa.
5. Invalidará la contraseña anterior y las demás sesiones cuando corresponda al cambio de credenciales.

La obligación de cambio no se aplicará a las tres contraseñas iniciales salvo que sean restablecidas posteriormente.

### RN-07 — Auditoría

La auditoría será independiente de los registros operativos y conservará, como mínimo:

- Fecha y hora del evento.
- Usuario actor cuando exista; identificación de eventos anónimos o del sistema cuando corresponda.
- Acción y módulo.
- Resultado: éxito o fallo.
- Identificación segura del objeto o cuenta afectada, cuando aplique.

Se auditarán:

- Inicios de sesión exitosos y fallidos, y cierres de sesión.
- Creación y edición de usuarios.
- Cambios de rol.
- Desactivaciones y reactivaciones.
- Cambios y restablecimientos de contraseña, sin registrar sus valores.
- Consultas de listados y detalles de usuarios y auditoría.

La auditoría no contendrá contraseñas, contraseñas temporales, tokens de sesión ni secretos. Los eventos serán de solo lectura: ningún rol podrá editarlos o eliminarlos desde la aplicación.

### RN-08 — Trazabilidad temporal

Los eventos se almacenarán con una referencia temporal consistente y se presentarán usando la zona horaria del proyecto, `America/Merida`, sin alterar el instante original.

## 5. Criterios de aceptación

### CA-01 — Acceso y autenticación

Una persona sin sesión no puede acceder a las áreas protegidas. Un usuario activo con credenciales válidas puede iniciar y cerrar sesión. Las credenciales inválidas muestran un error genérico y no revelan la existencia de la cuenta.

### CA-02 — Roles en el servidor

Las pruebas demuestran que administrador, editor y visor reciben únicamente los privilegios de RN-02. Ocultar controles visuales no sustituye la denegación directa de rutas y acciones prohibidas.

### CA-03 — Cuentas iniciales

El aprovisionamiento crea exactamente una cuenta inicial por rol, sin contraseñas en archivos o logs. Las tres cuentas pueden autenticarse y no se les exige cambio en su primer acceso.

### CA-04 — Administración exclusiva

Un administrador puede crear, consultar y editar usuarios y asignar roles. Editores y visores no pueden acceder a esas acciones, incluso invocando directamente sus rutas.

### CA-05 — Desactivación y conservación

Al desactivar una cuenta, esta no puede iniciar nuevas sesiones y sus sesiones existentes pierden acceso. La cuenta y sus referencias de auditoría permanecen. Al reactivarla, puede autenticarse nuevamente con las credenciales vigentes.

### CA-06 — Protección de administración

El sistema impide la autodesactivación y cualquier desactivación o cambio de rol que deje el sistema sin un administrador activo. Ambos intentos quedan auditados como acciones rechazadas o fallidas sin aplicar el cambio.

### CA-07 — Cambio propio de contraseña

Un usuario activo puede cambiar su contraseña actual por una válida. La anterior deja de funcionar y la nueva permite autenticarse. El cambio queda auditado sin registrar los valores.

### CA-08 — Restablecimiento administrativo

El restablecimiento genera una contraseña temporal impredecible, la muestra una sola vez y no permite recuperarla posteriormente. El usuario debe cambiarla antes de operar; hasta hacerlo no accede a las áreas protegidas. Después del cambio, la temporal deja de ser válida.

### CA-09 — Excepción de cuentas iniciales

Las cuentas iniciales no reciben la obligación de cambio de primer acceso descrita en RN-03. Si una se restablece después, aplica completamente RN-06.

### CA-10 — Eventos de autenticación y usuarios

Los eventos enumerados en RN-07 se registran con fecha/hora, actor o identificación anónima, acción, módulo y resultado. Los fallos no registran contraseñas, tokens ni secretos.

### CA-11 — Auditoría privada e inmutable

Solo administradores pueden consultar el historial. Ningún rol puede editar o eliminar eventos desde la aplicación. Las consultas de usuarios y auditoría también generan eventos sin crear bucles infinitos de auditoría.

### CA-12 — Migraciones y calidad

Las migraciones necesarias se aplican limpiamente en una base vacía y en el entorno de pruebas. `make verify`, `make smoke` y `make check-prod` terminan correctamente con las nuevas pruebas de autenticación, permisos, sesiones, contraseñas y auditoría.

### CA-13 — Cierre controlado

El Reviewer independiente emite `APPROVED` después de revisar criterios, evidencias, migraciones y seguridad; el Product Owner aprueba el cierre y los gates de autenticación, usuarios, roles, permisos y credenciales.

## 6. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Una cuenta desactivada conserva acceso por una sesión existente | Invalidar sus sesiones y probar explícitamente nuevos y antiguos accesos. |
| El sistema queda sin administradores | Impedir autodesactivación y pérdida del último administrador activo, con pruebas de desactivación y cambio de rol. |
| Exposición de contraseñas temporales | Generación segura, una sola visualización, almacenamiento hash y exclusión de logs/auditoría. |
| Revelación de cuentas existentes | Mensajes de autenticación genéricos y auditoría sin secretos. |
| Permisos aplicados solo en la interfaz | Denegación en servidor y pruebas directas de rutas/acciones para cada rol. |
| Pérdida del actor al desactivar usuarios | Conservar cuentas y referencias; prohibir eliminación física de usuarios y auditoría. |
| Auditoría excesiva o bucles por consultar auditoría | Registrar eventos mínimos sin datos sensibles y evitar que escribir un evento genere otro evento. |
| Cambios de permisos afectan sesiones existentes | Reevaluar autorización en cada petición y probar cambios de rol durante una sesión activa. |
| Alcance desplazado hacia módulos de negocio | Mantener Directorio, Pagos, Reportes y Dashboard fuera de esta feature. |

## 7. Gates humanos

- Aprobación de este `spec.md` antes de generar `plan.md` y `task.md`.
- Aprobación del modelo de usuarios, autenticación, roles, permisos, migraciones y aprovisionamiento de credenciales en el plan y el cierre.
- Aprobación del Reviewer independiente y del Product Owner para completar la feature.

## 8. Evidencia requerida al cierre

- Resultados de `make verify`, `make smoke` y `make check-prod`.
- Matriz de permisos comprobada por rol.
- Evidencia de cuentas iniciales sin secretos registrados.
- Pruebas de desactivación/reactivación y protección del último administrador.
- Pruebas de restablecimiento, una sola visualización y cambio obligatorio.
- Eventos de auditoría con actores y resultados, sin credenciales ni tokens.
- Migraciones verificadas en base vacía y entorno de pruebas.
- Veredicto del Reviewer y aprobación del Product Owner.
