# Plan técnico — Feature 01: Base del proyecto

- **Estado:** AUTORIZADO PARA EJECUCIÓN — Product Owner, 2026-12-09.
- **Fecha:** 2026-12-09.
- **Especificación aprobada:** `spec.md`.
- **Stack autorizado:** `spec/constitution/tech-stack.md`.

## 1. Resultado técnico

Construir una base Django ejecutable mediante Docker Compose, con PostgreSQL 18, configuración development/testing/production, volúmenes separados, estáticos locales, pruebas de humo y una verificación central reproducible. No se crearán modelos ni interfaces de los módulos funcionales.

## 2. Restricciones y decisiones

- Monolito Django MVT, sin aplicaciones de negocio prematuras.
- Versiones directas exclusivamente desde `tech-stack.md`.
- Sin django-environ, pip-tools, uv, WhiteNoise, django-filter ni dependencias adicionales.
- Configuración mediante biblioteca estándar `os.environ` y funciones pequeñas de conversión/validación.
- Locks generados con `pip freeze` en entornos limpios; los manifiestos directos permanecen separados de los locks.
- Sin SQLite: development, testing y production utilizarán PostgreSQL.
- Sin Nginx ni despliegue en esta feature; la configuración production solo se validará.
- Sin CDN ni build frontend.
- Zona horaria: `America/Merida`.
- Ningún comando ordinario de arranque, prueba o limpieza eliminará volúmenes.

## 3. Estructura prevista

### Proyecto Django

- `manage.py`.
- `config/`: URLs, WSGI/ASGI y paquete de settings.
- `config/settings/base.py`: configuración común, PostgreSQL, estáticos, media y validaciones compartidas.
- `development.py`, `testing.py`, `production.py`: únicamente diferencias de entorno.
- `apps/core/`: aplicación técnica sin modelos; endpoint de salud y pruebas asociadas.
- `tests/`: pruebas de configuración, dependencias, base de datos y humo.
- `static/vendor/`: artefactos compilados, licencias y checksums de Bootstrap/Chart.js.

No se crearán aplicaciones de usuarios, directorio, pagos, auditoría o reportes.

### Infraestructura y operación

- `Dockerfile` con objetivos `development` y `production`.
- `.dockerignore` y `.gitignore`.
- `README.md` básico con estado, estructura, requisitos y flujo del proyecto.
- `compose.yaml`, `compose.dev.yaml`, `compose.test.yaml`, `compose.prod.yaml`.
- `requirements/base.txt`, `requirements/testing.txt`.
- `requirements/base.lock`, `requirements/testing.lock`.
- `Makefile`.
- `.env.example` y archivos locales `.env.*` excluidos.
- `pyproject.toml` para Ruff, pytest y cobertura.
- `scripts/verify.sh` y scripts acotados de humo.

## 4. Contratos de configuración

| Variable | Development | Testing | Production |
|---|---|---|---|
| `DJANGO_SETTINGS_MODULE` | Settings development | Settings testing | Settings production |
| `DJANGO_SECRET_KEY` | Valor local explícitamente no secreto | Valor desechable de prueba | Obligatoria, sin valor por defecto |
| `DJANGO_DEBUG` | `True` | `False` | `False`, sin posibilidad de activarse por un valor ausente |
| `DJANGO_ALLOWED_HOSTS` | Localhost/loopback | Solo hosts de prueba | Obligatoria y validada |
| `POSTGRES_DB` | Base development | Base testing | Obligatoria |
| `POSTGRES_USER` | Usuario development | Usuario testing | Obligatorio |
| `POSTGRES_PASSWORD` | Ejemplo local no secreto | Valor desechable | Obligatoria, sin valor por defecto |
| `POSTGRES_HOST` | Servicio `db` | Servicio `db` | Servicio `db` o valor aprobado |
| `POSTGRES_PORT` | `5432` | `5432` | `5432` o valor aprobado |
| `DJANGO_TIME_ZONE` | `America/Merida` | `America/Merida` | `America/Merida` |
| `MEDIA_ROOT` | Ruta del volumen de evidencias | Ruta aislada | Ruta persistente aprobada |
| `STATIC_ROOT` | Ruta local de recolección | Ruta aislada | Ruta de recolección production |

Decisiones de validación:

- Los booleanos se interpretarán con valores explícitos; entradas desconocidas producirán error.
- Production rechazará secretos ausentes, vacíos o marcados como ejemplos de desarrollo.
- `.env.example` documentará los nombres y ejemplos locales no sensibles.
- `make prepare` podrá crear archivos locales solo cuando no existan; nunca los sobrescribirá.
- Compose utilizará `env_file` para el entorno runtime. Los secretos no se interpolarán en el modelo Compose ni en comandos que puedan registrarse.

## 5. Dependencias e imagen

### Manifiestos

- `base.txt`: Django, psycopg[binary], Gunicorn, Pillow, openpyxl y WeasyPrint, todos fijados según constitución.
- `testing.txt`: incluye base y añade Ruff, pytest, pytest-django, pytest-cov y pip-audit.
- `base.lock`: runtime y transitivas exactas para production.
- `testing.lock`: runtime, calidad y transitivas exactas para development/testing.

Los locks se generarán desde instalaciones limpias de los manifiestos directos. Después de validarlos, Dockerfile los utilizará como entrada de instalación. Cualquier actualización posterior requerirá una decisión aprobada y regeneración controlada.

### Dockerfile

- Etapa común basada en `python:3.14.11-slim-trixie`.
- Paquetes del sistema limitados a los requeridos por WeasyPrint, fuentes y operación.
- Sin compiladores en la imagen final salvo necesidad documentada por una dependencia aprobada.
- Usuario no root para ejecutar la aplicación.
- Objetivo `development`: runtime más herramientas de prueba.
- Objetivo `production`: solo runtime, código copiado, estáticos recolectados y Gunicorn.
- Sin archivos `.env`, caches del host, evidencias ni datos de volúmenes dentro de la imagen.

## 6. Docker Compose

### Servicios comunes

- `db`: `postgres:18.7-trixie`.
- `web`: imagen construida desde el Dockerfile.
- Red interna compartida.
- `db` con healthcheck `pg_isready`, utilizando las variables runtime sin mostrar secretos.
- `web` dependiente de `db` en condición `service_healthy`.
- Volumen PostgreSQL en `/var/lib/postgresql` y `PGDATA=/var/lib/postgresql/18/docker`.
- Volumen independiente para `/data/media` o la ruta final equivalente definida en settings.

### Development

- Nombre de proyecto aislado: `agendamedios-dev`.
- Objetivo Docker `development`.
- Código montado para trabajo local.
- Servidor de desarrollo Django en `0.0.0.0`.
- Puerto publicado únicamente en loopback del host.
- Volumen `agendamedios_dev_postgres` y volumen de evidencias development.

### Testing

- Nombre de proyecto aislado: `agendamedios-test`.
- Sin puertos publicados.
- Código copiado o montaje de solo lectura; no modificará el volumen de development.
- Base y volumen PostgreSQL testing separados.
- Ejecución mediante `docker compose run` para pruebas y verificación, con limpieza de contenedores sin `-v`.
- El runner de Django/pytest creará y destruirá su base de pruebas dentro del servicio PostgreSQL testing.

### Production

- Nombre de proyecto separado: `agendamedios-prod`.
- Objetivo Docker `production`, sin código montado ni herramientas de desarrollo.
- Gunicorn como comando de aplicación.
- Sin publicación directa del puerto web al host; Nginx se incorporará en `06-produccion`.
- Validación de settings y Compose con valores controlados de prueba, sin credenciales reales.
- Los ajustes de dominio, TLS, proxy y HSTS se documentarán como pendientes; no se afirmará preparación final de producción.

## 7. Endpoint y estáticos

### Salud

- Contrato: `GET /health/`.
- Respuesta exitosa: HTTP 200 con un cuerpo mínimo `{"status":"ok"}`.
- Sin consulta de base de datos ni información de versión, entorno, usuarios, hosts o configuración.
- Las pruebas de PostgreSQL serán independientes del endpoint para no filtrar detalles operativos.

### Bootstrap y Chart.js

- Bootstrap CSS y bundle JS desde artefactos oficiales compilados.
- Chart.js UMD desde el paquete oficial compilado.
- Licencias y procedencia dentro de `static/vendor/`.
- `checksums.sha256` para comprobar integridad.
- Pruebas de existencia, checksum y referencia desde staticfiles, sin construir interfaz de negocio.

## 8. Pruebas

- **Salud:** método, estado y cuerpo mínimo.
- **Settings:** selección de entorno, DEBUG, hosts, zona horaria y rechazo de configuración production inválida.
- **Dependencias:** importación de Django, psycopg, Pillow, openpyxl, WeasyPrint y Gunicorn; comprobación de versiones directas contra `tech-stack.md` y de consistencia entre constitución, manifiestos y locks.
- **PostgreSQL:** conexión y consulta trivial dentro del entorno correspondiente.
- **Aislamiento:** project names, bases y volúmenes testing distintos de development; ausencia de puertos testing.
- **Compose:** modelo fusionado válido para los tres entornos.
- **Estáticos:** existencia e integridad de artefactos locales.
- **Persistencia:** creación de una tabla técnica temporal y un dato, recreación de contenedores, comprobación y eliminación explícita de la tabla al terminar.
- **Production:** DEBUG desactivado, secretos obligatorios y ejecución de checks aplicables con configuración controlada.

La tabla técnica de persistencia no será un modelo de negocio ni una migración; se eliminará al final de la prueba. Las migraciones iniciales de Django se ejecutarán solo dentro de los entornos autorizados y se comprobará su integridad.

## 9. Verificación central

En T01, `scripts/verify.sh` se ejecutará dentro de la imagen development aislada, sin PostgreSQL y solo con los controles disponibles. Desde T02 se ejecutará dentro del entorno testing. Su versión final comprobará:

1. Ruff lint.
2. Ruff format en modo comprobación.
3. Django system checks.
4. Ausencia de cambios de modelos sin migraciones.
5. Ausencia de migraciones iniciales sin aplicar en el entorno de verificación.
6. pytest con cobertura.
7. `pip check`.
8. `pip-audit` usando el lock completo y sin resolución/corrección automática.

El script usará fallo inmediato y salida distinta de cero. No omitirá controles silenciosamente. Si una comprobación todavía no existe durante una tarea inicial, su `Verify` documentará el subconjunto real disponible; ninguna tarea se cerrará como si ya cumpliera toda la feature.

`make verify` añadirá la validación de los modelos Compose antes de invocar la puerta dentro del contenedor. La validación production y los humos de persistencia tendrán objetivos separados y también serán obligatorios al cierre.

## 10. Makefile y evidencias

Objetivos previstos:

- `help`: lista de comandos.
- `prepare`: preparación no destructiva de archivos locales.
- `up`, `down`: development, sin eliminación de volúmenes.
- `migrate`: migraciones iniciales explícitas en el entorno autorizado.
- `test`: suite aislada.
- `verify`: Compose y puerta completa.
- `check-prod`: validación production controlada.
- `smoke`: salud, dependencias, persistencia, aislamiento y autoprueba de la puerta.

Para CA-06, el Worker introducirá una infracción temporal controlada en un archivo permitido, comprobará que la puerta falla y la revertirá inmediatamente. El resultado y la ausencia de cambios residuales quedarán registrados.

## 11. Trazabilidad de criterios

| Criterios | Validación principal |
|---|---|
| CA-01 | Arranque development, salud de PostgreSQL y contrato `/health/`. |
| CA-02 | Humo de persistencia con dato técnico temporal. |
| CA-03 | Aislamiento de proyecto, base y volúmenes testing. |
| CA-04 | `check-prod` y pruebas de settings production. |
| CA-05 | Locks, versiones e importaciones de dependencias. |
| CA-06 | `make verify` y fallo deliberado revertido. |
| CA-07 | Inspección de volúmenes/PGDATA y prueba de persistencia. |
| CA-08 | Revisión de `.env.example`, exclusiones y búsqueda de secretos. |
| CA-09 | Ejecución de los objetivos del Makefile. |
| CA-10 | Auditoría del Reviewer y aprobación del Product Owner. |

## 12. Gates y límites de ejecución

- Este plan y `task.md` deben quedar validados antes de `/start-task`.
- Las tareas 01, 02, 03 y 06 terminan en gate humano por dependencias, infraestructura o migraciones.
- Cualquier vulnerabilidad, actualización o dependencia nueva se registra con `/log-issue` y detiene el avance.
- No se desplegará VPS ni se modificará configuración global.
- Cada tarea de Worker se implementa en una sesión nueva. Los gates humanos se revisan en una sesión independiente de Reviewer y el Lead Planner realiza el segundo cierre; no se invocan subagentes salvo autorización expresa.
- El Reviewer ejecuta la última tarea en solo lectura; audita la evidencia del humo y la autoprueba realizada por el Worker en T06, pero no repite la infracción temporal ni otras operaciones mutantes. T07 es abierta y cerrada por el Lead Planner, y el Product Owner conserva el cierre final.
