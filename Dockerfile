# Imagen base de AgendaMedios. Las dependencias se instalan desde los locks
# generados en `requirements/`, no desde los manifiestos directos.
FROM python:3.14.11-slim-trixie AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    DJANGO_SETTINGS_MODULE=config.settings.development

# Bibliotecas de sistema requeridas por WeasyPrint y sus fuentes.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libcairo2 \
        libpango-1.0-0 \
        libpangoft2-1.0-0 \
        libharfbuzz0b \
        libharfbuzz-subset0 \
        fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements ./requirements
RUN pip install --no-cache-dir -r requirements/base.lock

RUN useradd --create-home --uid 1000 app \
    && chown -R app:app /app

COPY --chown=app:app . .

USER app

FROM base AS development

USER root
RUN pip install --no-cache-dir -r requirements/testing.lock
USER app

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

FROM base AS production

ENV DJANGO_SETTINGS_MODULE=config.settings.production

# Los estáticos se recolectan sin secretos de producción usando la
# configuración de development solo durante la construcción.
RUN DJANGO_SETTINGS_MODULE=config.settings.development \
    STATIC_ROOT=/app/staticfiles \
    python manage.py collectstatic --noinput

EXPOSE 8000

CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--access-logfile", "-", "--error-logfile", "-"]
