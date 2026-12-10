# Plan técnico — Feature 02: Usuarios y seguridad

- **Estado:** AUTORIZADO PARA EJECUCIÓN — Product Owner, 2026-12-10.
- **Fecha:** 2026-12-10.
- **Especificación aprobada:** `spec.md`.
- **Feature previa:** `01-base-proyecto` — `COMPLETED`.
- **Stack autorizado:** `spec/constitution/tech-stack.md`.

## 1. Resultado técnico

Incorporar sobre la base existente un módulo privado de autenticación, usuarios, roles, permisos, desactivación, contraseñas y auditoría, manteniendo el monolito Django y sin añadir dependencias.

La implementación se dividirá en dos aplicaciones:

- `apps.accounts`: perfil, roles, sesiones, usuarios y contraseñas.
- `apps.audit`: eventos append-only, servicios de registro y consulta administrativa.

## 2. Investigación y restricciones

La investigación con Context7 utilizó `/websites/djangoproject_en`. No existe índice específico para 5.2.20, por lo que se sirvió documentación Django 5.2 estable; se requiere comprobación final durante la implementación. Fuentes oficiales relevantes:

- Autenticación y autorización: https://docs.djangoproject.com/en/5.2/topics/auth/default/
- API de `django.contrib.auth`: https://docs.djangoproject.com/en/5.2/ref/contrib/auth/
- Personalización y permisos: https://docs.djangoproject.com/en/5.2/topics/auth/customizing/
- Sesiones: https://docs.djangoproject.com/en/5.2/topics/http/sessions/
- Middleware: https://docs.djangoproject.com/en/5.2/ref/middleware/
- Señales de modelos: https://docs.djangoproject.com/en/5.2/ref/signals/

Hechos verificados que sustentan el diseño:

- `PermissionRequiredMixin` y `permission_required` comprueban permisos en servidor.
- `Group` admite permisos y los usuarios heredan los de sus grupos.
- Los permisos personalizados se declaran en `Meta.permissions` y se crean durante `migrate`/`post_migrate`.
- El backend por defecto rechaza usuarios inactivos para autenticarse, pero `login_required` por sí solo no comprueba `is_active`; se requiere control adicional para sesiones existentes.
- Cambiar la contraseña invalida las sesiones existentes; `update_session_auth_hash` conserva únicamente la sesión actual.
- Las señales `user_logged_in`, `user_logged_out` y `user_login_failed` permiten auditar autenticación.
- Las sesiones por base de datos se consultan mediante `Session` y `get_decoded()`.
- La documentación confirma `set_password`, `check_password`, `PasswordChangeForm` y los validadores nativos.

Restricciones:

- Sin `django-axes`, `django-otp`, correo, SSO, OAuth, MFA ni tareas asíncronas.
- Sin reemplazar el modelo `User` después de las migraciones iniciales.
- Sin editar la contraseña directamente; se usará `set_password`.
- Sin almacenar ni registrar contraseñas temporales, tokens o secretos.
- Sin permitir eliminación física de usuarios o eventos de auditoría desde la aplicación.
- No se modificará la matriz de permisos desde una interfaz libre.

## 3. Modelo de datos

### `accounts.UserProfile`

Relación uno-a-uno con `settings.AUTH_USER_MODEL`.

| Campo | Tipo/contrato | Uso |
|---|---|---|
| `user` | OneToOne, `CASCADE`, `related_name="profile"` | Extensión del usuario nativo. |
| `must_change_password` | Booleano, por defecto `False` | Fuerza cambio tras restablecimiento o creación temporal. |
| `session_version` | Entero positivo, por defecto `0` | Invalida sesiones previas al desactivar una cuenta. |
| `created_at` | Fecha/hora automática | Alta del perfil. |
| `updated_at` | Fecha/hora automática | Última actualización. |
| `created_by` | FK al usuario, nullable, `PROTECT` | Actor del alta. |
| `updated_by` | FK al usuario, nullable, `PROTECT` | Actor de la última actualización. |
| `deactivated_at` | Fecha/hora nullable | Última desactivación. |
| `deactivated_by` | FK al usuario, nullable, `PROTECT` | Actor de la desactivación. |

Permisos personalizados:

- `accounts.manage_users`.

Reglas:

- Todo usuario tendrá perfil creado de forma consistente.
- El rol no se duplica en un campo; se deduce de la pertenencia al grupo.
- Cada usuario tendrá exactamente uno de los grupos reconocidos.

### `audit.AuditEvent`

| Campo | Tipo/contrato | Uso |
|---|---|---|
| `occurred_at` | Fecha/hora automática, indexada | Instante del evento, almacenado en UTC. |
| `actor` | FK al usuario, nullable, `PROTECT` | Usuario responsable, nulo para fallos anónimos. |
| `action` | Texto con opciones controladas | Acción realizada. |
| `module` | Texto con opciones controladas | Módulo afectado. |
| `result` | Texto con opciones controladas | `SUCCESS` o `FAILURE`. |
| `target_type` | Texto corto opcional | Tipo de objeto afectado. |
| `target_id` | Texto corto opcional | Identificador seguro del objeto/cuenta. |
| `description` | Texto corto opcional | Detalle sin datos sensibles. |

Características:

- Orden descendente por fecha.
- Índices por fecha, actor, acción y módulo.
- Permiso personalizado `audit.view_audit`.
- Sin `updated_at`, edición o borrado desde la aplicación.
- No almacena contraseñas, tokens, cuerpos completos de peticiones ni datos bancarios.
- Escribir un evento no genera otro evento.

## 4. Roles y permisos

### Grupos

- **Administrador:** `accounts.manage_users`, `audit.view_audit` y los permisos que las features operativas asignen posteriormente.
- **Editor:** sin permisos de usuarios/auditoría; recibirá permisos operativos de las features 03–05.
- **Visor:** sin permisos administrativos; recibirá permisos de consulta en las features 03–05.

### Sincronización

- Nombres y permisos se definen centralmente en `apps/accounts/roles.py`.
- Una función idempotente crea/actualiza los grupos y sus permisos mediante `post_migrate`.
- El comando de aprovisionamiento verifica el resultado.
- Una asignación de rol sustituye el grupo de rol anterior del usuario.
- Los cambios de permisos futuros se harán en migraciones/servicios aprobados, no en formularios libres.

## 5. Autenticación y sesiones

### Rutas

- `accounts:login`: login con `LoginView` y template propio.
- `accounts:logout`: cierre mediante método POST y `logout()`.
- `accounts:home`: página mínima autenticada, sin datos de negocio.
- Logout y cambio de contraseña serán accesibles incluso cuando se exija cambio de contraseña.
- `/health/` seguirá público y sin datos sensibles.

### Protección global

- Activar protección por defecto para vistas que requieran autenticación.
- Marcar explícitamente login y salud como excepciones.
- Mantener los estáticos necesarios para renderizar login fuera de la protección solo si no exponen información privada.
- No publicar ni servir evidencias en esta feature.

### Middleware de estado de cuenta

Después de `AuthenticationMiddleware`, comprobar para usuarios autenticados:

1. `is_active` sea verdadero.
2. La versión de sesión guardada coincida con `UserProfile.session_version`.
3. `must_change_password` sea falso, salvo en rutas permitidas.

Si falla el estado de cuenta o la versión, cerrar la sesión y redirigir al login. Si solo falta el cambio de contraseña, redirigir a la ruta de cambio.

La versión de sesión se fija al iniciar sesión y se incrementa al desactivar/reactivar cuando se requiera invalidar sesiones previas. Los cambios de rol se reevalúan en cada nueva petición mediante la autorización normal.

### Login

- Usar `LoginView`/`AuthenticationForm` con template propio.
- Error genérico para cualquier credencial inválida o cuenta desactivada.
- Respetar `next` solo si es una URL local segura.
- Auditar éxito y fallo sin almacenar la contraseña.
- Al autenticar, fijar la versión de sesión actual.

## 6. Administración de usuarios

### Rutas y permisos

Todas requieren `accounts.manage_users` y comprobación en servidor:

- Listado y detalle.
- Alta.
- Edición de nombre de usuario y rol.
- Desactivación y reactivación por POST.
- Restablecimiento de contraseña por POST.

No existirá ruta de eliminación física.

### Servicio de usuarios

Operaciones transaccionales con auditoría:

- Crear usuario y perfil.
- Editar datos permitidos y rol.
- Desactivar/reactivar.
- Restablecer contraseña.
- Asignar exactamente un rol.
- Registrar éxito o fallo sin dejar cambios parciales.

### Protecciones

- No permitir autodesactivación.
- No permitir desactivar o quitar el rol al último administrador activo.
- Bloquear usuarios inactivos para autenticación y para permisos.
- Incrementar `session_version` al desactivar para expulsar sesiones previas.
- Una reactivación no restaura sesiones antiguas; el usuario deberá iniciar sesión.
- Un fallo de validación genera evento de auditoría con resultado `FAILURE`.

### Alta de usuarios

Decisión técnica propuesta:

- El administrador captura nombre de usuario y rol.
- El sistema genera una contraseña temporal segura y la muestra una sola vez.
- La cuenta nace con cambio obligatorio de contraseña.
- No se muestra ni registra nuevamente.

Esta decisión reutiliza la protección de contraseñas temporales de la especificación y queda sujeta a aprobación junto con este plan.

## 7. Contraseñas

### Validadores

Configurar validadores nativos en `base.py`:

- Longitud mínima de 12 caracteres.
- Comparación con atributos del usuario.
- Lista de contraseñas comunes.
- Rechazo de contraseñas completamente numéricas.

No se añade un validador externo.

### Cambio propio

- Formulario nativo `PasswordChangeForm`.
- Verificación de contraseña actual.
- Guardar con el mecanismo nativo de hashing.
- Conservar únicamente la sesión actual mediante `update_session_auth_hash`.
- Invalidar las demás sesiones mediante el mecanismo nativo derivado del hash de contraseña.
- Registrar evento sin valores.

### Restablecimiento administrativo

Servicio dedicado:

1. Exigir permiso y cuenta activa objetivo.
2. Generar temporal con fuente criptográfica segura.
3. Validarla contra todos los validadores.
4. Aplicarla con `set_password`.
5. Activar `must_change_password`.
6. Guardar y auditar sin valor de contraseña.
7. Renderizar la temporal únicamente en la respuesta POST con `Cache-Control: no-store`.
8. No redirigir con la temporal en URL ni almacenarla en sesión.

La página posterior y cualquier consulta futura no mostrarán la temporal.

### Cuentas iniciales

Comando de gestión idempotente:

- Usuarios configurables: `admin`, `editor` y `visor` por defecto.
- Contraseñas desde variables de entorno no versionadas.
- Crear solo las cuentas faltantes; no sobrescribir contraseñas existentes.
- Asignar el rol esperado y perfil.
- No aplicar cambio obligatorio a las cuentas iniciales.
- No imprimir contraseñas ni secretos.
- Falla de forma explícita si una cuenta nueva carece de contraseña válida.

Variables previstas en `.env.example`, sin valores secretos reales:

- `INITIAL_ADMIN_USERNAME`, `INITIAL_ADMIN_PASSWORD`
- `INITIAL_EDITOR_USERNAME`, `INITIAL_EDITOR_PASSWORD`
- `INITIAL_VISOR_USERNAME`, `INITIAL_VISOR_PASSWORD`

Se añadirá un objetivo `make provision` para ejecutar el comando en development.

## 8. Auditoría

### Registro

Servicio central `record_event` con validaciones de campos controlados. Los orígenes serán:

- Señales de login exitoso, logout y login fallido.
- Servicios de alta, edición, rol, desactivación, reactivación, cambio y restablecimiento de contraseña.
- Vistas de consulta de usuarios y auditoría.

Los eventos de fallo se registrarán fuera de la transacción fallida para que no se reviertan con ella.

### Consulta

- `audit:event_list` y `audit:event_detail`.
- Solo `audit.view_audit`.
- Búsqueda básica por fecha, actor, acción, módulo y resultado, si se implementa como filtros simples sin dependencias.
- Cada consulta de auditoría registra un nuevo evento, sin auditar la escritura del evento para evitar bucles.
- No se ofrecerán vistas de edición ni eliminación.

## 9. Interfaz

- Templates bajo `templates/`.
- Template base con Bootstrap local ya incorporado.
- Login, inicio autenticado, usuarios, contraseñas y auditoría con diseño responsivo simple.
- Formularios con CSRF y errores claros salvo credenciales inválidas, que serán genéricas.
- Navegación basada en permisos, sin sustituir las comprobaciones de servidor.
- Botones de acciones sensibles mediante formularios POST.
- Sin JavaScript complejo ni dependencias frontend nuevas.

## 10. Configuración

Cambios previstos en `config/settings/base.py`:

- Registrar `apps.accounts` y `apps.audit`.
- Añadir middleware de autenticación/protección/estado.
- `LOGIN_URL`, `LOGIN_REDIRECT_URL` y validadores de contraseña.
- Mantener sesiones en base de datos.
- No cambiar secretos ni configuración de producción fuera de lo necesario.

Enlaces previstos:

- `config/urls.py` incluirá login/logout y los namespace `accounts` y `audit`.
- `/health/` conservará su contrato.

## 11. Pruebas mínimas

### Cuentas y permisos

- Creación y perfil.
- Roles exactos y permisos heredados.
- Prohibición de múltiples roles.
- Usuarios inactivos sin permisos ni autenticación.

### Autenticación y sesiones

- Login correcto/incorrecto con mensaje genérico.
- Logout.
- Redirección de anónimos.
- Rechazo de usuarios inactivos.
- Desactivación invalida sesiones previas.
- Reactivación exige nuevo login.
- Cambio de rol aplica en peticiones posteriores.

### Administración

- Permisos de administrador, editor y visor en todas las rutas.
- Alta, edición, desactivación y reactivación.
- Autodesactivación bloqueada.
- Último administrador bloqueado al desactivar o cambiar rol.
- Fallos auditados sin cambios parciales.

### Contraseñas

- Cambio propio conserva la sesión actual e invalida las demás.
- Restablecimiento genera temporal válida y única.
- Temporal visible una sola vez.
- Cambio obligatorio bloquea el resto de rutas.
- Contraseña anterior/temporal deja de funcionar.
- Cuentas iniciales no reciben cambio obligatorio.

### Auditoría

- Eventos de autenticación y administración.
- Resultado de éxito/fallo.
- Ausencia de secretos.
- Consulta exclusiva de administradores.
- Ausencia de rutas de edición/eliminación.
- Consultas auditadas sin bucles.

### Integración

- Comando inicial idempotente y sin secretos impresos.
- Migraciones en base vacía.
- `make verify`, `make smoke` y `make check-prod`.
- Auditoría independiente de cierre.

## 12. Trazabilidad

| Criterios | Evidencia principal |
|---|---|
| CA-01–CA-02 | Pruebas de login, sesión y matriz de permisos. |
| CA-03 | Pruebas del comando inicial y ausencia de secretos. |
| CA-04–CA-06 | Pruebas de rutas administrativas y servicios transaccionales. |
| CA-07–CA-09 | Pruebas de contraseñas y middleware de cambio obligatorio. |
| CA-10–CA-11 | Pruebas de eventos, inmutabilidad y consulta administrativa. |
| CA-12 | Migraciones, suite completa, smoke y check production verdes. |
| CA-13 | Reviewer independiente y aprobación del Product Owner. |

## 13. Gates y límites

- Este plan y `task.md` deben autorizarse antes de `/start-task`.
- Requieren gate humano: modelo de usuarios/perfil, auditoría, autenticación, autorización, contraseñas, credenciales, migraciones e integración.
- No se desplegará en VPS ni se modificarán secretos reales.
- No se implementarán Directorio, Pagos, Reportes ni Dashboard.
- Cualquier hallazgo bloqueante se registra y no se amplía alcance sin aprobación.
