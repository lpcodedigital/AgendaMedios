# Feature 01 — Base del proyecto

- **Estado:** APROBADO.
- **Fecha:** 2026-12-09.
- **Aprobada por:** Product Owner, 2026-12-09.
- **Constitución:** `spec/constitution/mission.md`, `roadmap.md` y `tech-stack.md`.

## 1. Objetivo

Crear la base ejecutable y verificable de AgendaMedios para que las siguientes features puedan desarrollarse sobre Django, PostgreSQL y Docker Compose con configuración multientorno, dependencias controladas, persistencia y una puerta única de calidad.

## 2. Por qué

Los módulos de usuarios, directorio y pagos necesitan una infraestructura común reproducible. Esta feature reduce el riesgo de construir reglas de negocio sobre configuraciones inconsistentes, versiones incompatibles o entornos que no pueden probarse de forma repetible.

## 3. Alcance

### Dentro

- Estructura inicial del proyecto Django conforme al monolito modular aprobado.
- Configuración separada para **development**, **testing** y **production**, sin despliegue a producción.
- Imagen de aplicación y servicios Docker Compose para aplicación y PostgreSQL.
- Overrides de Compose para los tres entornos.
- PostgreSQL con healthcheck, volumen persistente y configuración conforme a PostgreSQL 18.
- Volumen independiente reservado para las futuras evidencias.
- Variables de entorno y `.env.example` sin secretos reales.
- Configuración segura por defecto y errores explícitos cuando falten variables obligatorias.
- Endpoint técnico mínimo de salud, sin información sensible, para comprobar disponibilidad de Django.
- Comandos frecuentes centralizados mediante `Makefile`.
- Dependencias directas fijadas según `tech-stack.md` y bloqueo de transitivas.
- Preparación de estáticos para los artefactos locales aprobados de Bootstrap y Chart.js.
- Pruebas iniciales de configuración, salud, conexión a PostgreSQL e importación de dependencias críticas.
- `scripts/verify.sh` como puerta central de calidad.
- Registro de evidencias en `progress/history.md` y auditoría independiente de cierre.

### Fuera

- Usuarios, autenticación, roles y cuentas iniciales.
- Modelos o lógica de Directorio, Pagos, Auditoría, Reportes o Dashboard.
- Carga real de evidencias.
- Interfaz operativa de los módulos.
- Importación de datos existentes.
- Despliegue en el VPS, dominio, HTTPS o configuración definitiva de producción.
- Respaldos adicionales a los existentes en el VPS.
- Nuevas dependencias o servicios no incluidos en la constitución.

## 4. Requisitos

### RQ-01 — Reproducibilidad

Una persona con Docker y Docker Compose debe poder preparar y arrancar development usando los archivos y comandos del proyecto, sin instalaciones manuales de Python, Django o PostgreSQL en el host.

### RQ-02 — Aislamiento de testing

Testing debe utilizar recursos y bases de prueba aislados, sin borrar ni reutilizar los datos persistentes de development.

### RQ-03 — Configuración multientorno

Cada entorno debe seleccionar explícitamente su configuración. Production debe exigir sus secretos y ajustes obligatorios, impedir `DEBUG=True` y no incorporar valores de desarrollo por defecto.

### RQ-04 — Persistencia y salud

PostgreSQL debe conservar información al recrear su contenedor y anunciar un estado saludable antes de que la aplicación intente utilizarla. Los volúmenes de base de datos y evidencias deben ser independientes.

### RQ-05 — Dependencias autorizadas

Las versiones directas deben coincidir exactamente con `tech-stack.md`. Las transitivas deben quedar bloqueadas. No se permiten dependencias adicionales ni actualizaciones silenciosas.

### RQ-06 — Verificación central

`scripts/verify.sh` debe comprobar, como mínimo:

- Lint y formato con Ruff, sin autocorregir.
- Pruebas con pytest y cobertura.
- Configuración de Django.
- Estado e integridad de migraciones.
- Consistencia de dependencias.
- Auditoría de vulnerabilidades conocidas con pip-audit.

Un fallo debe producir salida distinta de cero. La auditoría no podrá omitirse silenciosamente ni utilizar corrección automática.

### RQ-07 — Secretos y configuración

Los secretos reales y archivos `.env` no podrán quedar versionados ni escritos en logs. `.env.example` solo incluirá nombres y ejemplos no sensibles suficientes para conocer la configuración requerida.

### RQ-08 — Validación de la base

Deben existir pruebas de humo para arranque, salud, conexión a PostgreSQL y carga de las dependencias críticas, incluidas aquellas cuya compatibilidad con Python 3.14 requiere validación operativa.

## 5. Criterios de aceptación

### CA-01 — Arranque de development

Con la configuración de ejemplo preparada por el usuario, los contenedores de development arrancan correctamente; PostgreSQL queda saludable y el endpoint técnico de salud responde correctamente sin exponer información sensible.

### CA-02 — Persistencia

Un dato técnico de prueba creado en PostgreSQL permanece disponible después de detener y recrear los contenedores de development. Las pruebas posteriores eliminan ese dato sin afectar información real.

### CA-03 — Aislamiento de pruebas

La ejecución de testing utiliza recursos aislados y una base de prueba; no modifica el volumen ni los datos de development.

### CA-04 — Validación production

La configuración production puede validarse sin desplegar: exige las variables obligatorias, mantiene `DEBUG=False`, no usa credenciales de ejemplo y ejecuta las comprobaciones de seguridad aplicables. Los elementos específicos de dominio/HTTPS quedan documentados como pendientes de la feature de producción.

### CA-05 — Versiones e importaciones

Las versiones directas coinciden con `tech-stack.md`; Django, psycopg, Pillow, openpyxl, WeasyPrint y Gunicorn se cargan correctamente en la imagen y las pruebas de humo terminan sin errores.

### CA-06 — Puerta de calidad

`scripts/verify.sh` ejecuta todos los controles de RQ-06 y termina correctamente. Un fallo introducido deliberadamente durante la validación de la propia puerta se detecta y se revierte sin conservar cambios de prueba.

### CA-07 — Persistencia diferenciada

La configuración monta PostgreSQL 18 en la ruta aprobada y define un volumen separado para evidencias. Ningún volumen se elimina automáticamente con comandos ordinarios de desarrollo o pruebas.

### CA-08 — Configuración no secreta

`.env.example` es suficiente para identificar las variables requeridas y no contiene credenciales reales. Las reglas de exclusión cubren `.env`, archivos temporales y artefactos sensibles.

### CA-09 — Operación mediante Makefile

Los comandos documentados en el propio `Makefile` permiten preparar, arrancar, detener, probar y verificar los entornos sin depender de comandos ocultos conocidos solo por el desarrollador.

### CA-10 — Cierre controlado

El Reviewer comprueba los criterios y emite `APPROVED`; el Product Owner aprueba el cierre y las migraciones iniciales, dependencias e infraestructura efectivamente creadas.

## 6. Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| Patches recientes o compatibilidad no certificada de toda la combinación | Fijar versiones, probar importaciones, arranque, conexión y suite antes de avanzar. |
| openpyxl o Gunicorn no declaran soporte individualizado para Python 3.14 | Mantenerlos dentro de sus requisitos oficiales y exigir pruebas de humo; escalar cualquier fallo sin cambiar versiones silenciosamente. |
| Cambio de ruta de datos en PostgreSQL 18 | Usar la ruta aprobada en `tech-stack.md` y probar persistencia al recrear contenedores. |
| pip-audit requiere red o encuentra una vulnerabilidad | Mostrar el fallo explícitamente, no omitirlo; registrar el hallazgo y solicitar decisión antes de actualizar dependencias. |
| Secretos incluidos en imágenes, logs o archivos de ejemplo | Separar interpolación de Compose y entorno runtime, revisar archivos y no registrar valores. |
| Configuración de testing daña datos de development | Recursos, nombres de proyecto y volúmenes aislados, con prueba específica de aislamiento. |
| Alcance desplazado hacia módulos funcionales | Mantener usuarios, Directorio, Pagos y despliegue fuera de `allowed_files`. |

## 7. Gates humanos

- Aprobación de este `spec.md` antes de generar `plan.md` y `task.md`.
- Aprobación de dependencias, infraestructura y migraciones iniciales mediante la revisión del plan y el cierre.
- Aprobación del Reviewer y del Product Owner para completar la feature.

## 8. Evidencia requerida al cierre

- Comandos de arranque y verificación con sus resultados.
- Resultado de las pruebas de persistencia y aislamiento.
- Inventario de archivos creados y dependencias bloqueadas.
- Confirmación de que no existen secretos en los archivos revisados.
- Veredicto del Reviewer y aprobación del Product Owner.
