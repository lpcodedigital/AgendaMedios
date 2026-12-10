# Stack y dependencias autorizadas de AgendaMedios

- **Estado:** aprobado por el Product Owner.
- **Fecha de investigación y aprobación:** 2026-12-09.
- **Responsable de mantenimiento:** Lead Planner.

## 1. Regla de versiones

Este documento es la única fuente de verdad para versiones directas. No se utilizarán rangos abiertos, `latest` ni dependencias nuevas sin investigación con Context7, justificación y aprobación. Las dependencias transitivas se fijarán en el lock generado durante `01-base-proyecto`; no podrán elevar ni sustituir versiones directas autorizadas.

La compatibilidad indicada es documental. La base deberá superar pruebas de humo antes de considerar validada la combinación operativa.

## 2. Runtime y base de datos

| Componente | Versión autorizada | Uso y compatibilidad |
|---|---:|---|
| Python | **3.14.11** | Runtime. Soportado por Django 5.2 desde 5.2.8; soporte de Python previsto hasta octubre de 2030. |
| Django | **5.2.20 LTS** | MVT, Templates, ORM, Authentication/Authorization, Groups, Permissions, Forms y Admin. Admite Python 3.14 y PostgreSQL 14+. Soporte extendido hasta abril de 2028. |
| PostgreSQL | **18.7** | Base de datos. Compatible con Django 5.2 y psycopg 3.3.10; soporte de la rama hasta noviembre de 2030. |
| psycopg | **3.3.10**, extra **`binary`** | Driver PostgreSQL. Admite Python 3.10–3.15 y PostgreSQL 10–19. Se usa `psycopg[binary]==3.3.10` para simplificar la imagen. |
| Gunicorn | **27.0.1** | Servidor WSGI POSIX para producción. Su política admite Python 3.10+; la combinación con 3.14 se validará en la prueba de humo. |
| Pillow | **13.0.0** | Validación y procesamiento de JPG/PNG. Declara soporte para Python 3.14. |
| openpyxl | **3.1.5** | Exportación Excel. Su rango admite Python 3.14; no declara soporte individualizado, por lo que se probará en la base. |
| WeasyPrint | **70.0** | Exportación de reportes HTML/CSS a PDF. Declara soporte para Python 3.14. Requiere bibliotecas Pango/HarfBuzz y fuentes en la imagen. No ejecuta JavaScript. |

No se añaden bibliotecas para filtros, auditoría, almacenamiento o frontend reactivo: se utilizarán capacidades de Django y código de aplicación cuando baste.

## 3. Calidad y pruebas

| Herramienta | Versión autorizada | Uso |
|---|---:|---|
| Ruff | **0.17.6** | `ruff check` y `ruff format --check`, con `target-version = "py314"`. |
| pytest | **9.2.0** | Ejecución de pruebas. |
| pytest-django | **4.14.0** | Integración pytest/Django; declara soporte para Django 5.2 y Python 3.14. |
| pytest-cov | **7.1.0** | Cobertura durante pytest. |
| pip-audit | **2.10.1** | Auditoría de vulnerabilidades conocidas, sin `--fix`; requiere lock completo para auditoría reproducible. |

No existe una matriz oficial que certifique toda la combinación exacta de herramientas. Los requisitos no presentan conflictos declarados; la ejecución de `verify.sh` será la validación operativa.

## 4. Frontend server-rendered

| Componente | Versión autorizada | Uso |
|---|---:|---|
| Bootstrap | **5.3.9** | UI responsiva mediante artefactos `dist` locales; `bootstrap.bundle.min.js` incluye Popper. |
| Chart.js | **4.6.3** | Gráficas del dashboard mediante `chart.umd.min.js` local. |

Los archivos compilados se conservarán como estáticos locales con licencia, procedencia y checksum. No se utilizarán CDN, npm, bundlers, React, Vue ni un proceso de build frontend. Las gráficas del dashboard no forman parte automática de los PDF; WeasyPrint no ejecuta Chart.js.

## 5. Contenedores y host

| Componente | Versión/etiqueta autorizada | Uso |
|---|---|---|
| Imagen Python | **`python:3.14.11-slim-trixie`** | Base de la aplicación. |
| Imagen PostgreSQL | **`postgres:18.7-trixie`** | Base de datos en contenedor. |
| Nginx | **`nginx:1.30.8-trixie`** | Reverse proxy en producción. Etiqueta disponible comprobada; no se usa `stable` ni `latest`. |
| Docker Engine local | **28.4.0** | Baseline existente comprobado; no se modifica la instalación global. |
| Docker Compose local | **2.39.4-desktop.1** | Baseline existente comprobado; compatible conceptualmente con base + overrides. |

Compose utilizará `compose.yaml` y overrides development/testing/production. PostgreSQL 18 montará el volumen en `/var/lib/postgresql`, con `PGDATA=/var/lib/postgresql/18/docker`. Las evidencias utilizarán un volumen independiente. Las versiones de Docker del VPS se comprobarán en la fase de producción.

## 6. Harness de agentes — fuera del runtime del producto

| Elemento | Identificador aprobado |
|---|---|
| OpenCode instalado | **1.18.35** |
| Lead Planner | `moonshotai/kimi-k3.1-pro` |
| Worker | `deepseek/deepseek-flash` — DeepSeek-V4.1-Flash-1017 |
| Reviewer | `deepseek/deepseek-flash`, variante `high`, agente independiente y de solo lectura |
| Context7 | MCP remoto `https://mcp.context7.com/mcp` y skill local `context7` |

Las claves se resuelven mediante referencias de entorno en `opencode.json`; nunca forman parte del stack documentado ni de los archivos de la aplicación.

## 7. Decisiones y alternativas descartadas

- **Django 6.1.4:** descartado por no ser LTS y terminar su soporte extendido antes que Django 5.2 LTS.
- **Python 3.15.3:** descartado porque Django 5.2 no declara soporte para Python 3.15.
- **PostgreSQL 19.0:** descartado inicialmente por ser una major muy reciente sin minors correctivas; no por incompatibilidad.
- **psycopg[c]:** no seleccionado inicialmente; `binary` reduce complejidad de construcción. Un cambio requerirá aprobación.
- **ReportLab 5.1.3:** descartado para los reportes actuales porque exigiría construir la presentación programáticamente; WeasyPrint reutiliza HTML/CSS.
- **Nginx 1.30.9:** no fijado porque su disponibilidad en Docker Hub no quedó confirmada; se verificó la etiqueta 1.30.8.
- **CDN para Bootstrap/Chart.js:** descartado para mejorar reproducibilidad y reducir dependencia de terceros.
- **SPA, microservicios, SQLite y servicios externos de archivos:** fuera de la arquitectura aprobada.

## 8. Fuentes oficiales principales

La investigación utilizó Context7 y contrastó, entre otras, estas fuentes:

- Django: https://www.djangoproject.com/download/ y https://docs.djangoproject.com/en/5.2/faq/install/
- Python: https://devguide.python.org/versions/ y https://www.python.org/downloads/release/python-31411/
- PostgreSQL: https://www.postgresql.org/support/versioning/
- psycopg: https://www.psycopg.org/psycopg3/docs/basic/install.html
- Docker Compose: https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/
- Imagen PostgreSQL: https://hub.docker.com/_/postgres
- Ruff: https://docs.astral.sh/ruff/
- pytest-django: https://pytest-django.readthedocs.io/
- pip-audit: https://github.com/pypa/pip-audit
- Pillow: https://pillow.readthedocs.io/en/stable/installation/python-support.html
- WeasyPrint: https://doc.courtbouillon.org/weasyprint/v70.0/first_steps.html
- Bootstrap: https://getbootstrap.com/docs/5.3/getting-started/download/
- Chart.js: https://www.chartjs.org/docs/4.6.3/getting-started/integration.html
- Gunicorn: https://gunicorn.org/

## Registro de cambios

- **2026-12-09:** inventario inicial investigado con Context7 y aprobado por el Product Owner. No reemplaza un stack anterior.
- **2026-12-09:** se reemplaza la asignación del Reviewer `moonshotai/kimi-k3.1-pro` por `deepseek/deepseek-flash`, variante `high`, aprobada por el Product Owner. Se conservan la independencia y la restricción de solo lectura; las versiones de producto no cambian.
