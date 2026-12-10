"""Validación estructural de los archivos Docker Compose.

No requiere el cliente de Docker: comprueba las propiedades acordadas en los
archivos que forman el modelo fusionado.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_compose_base_declares_services():
    content = _read("compose.yaml")

    assert "db:" in content
    assert "web:" in content
    assert "postgres:18.7-trixie" in content


def test_compose_base_has_healthcheck_and_dependency():
    content = _read("compose.yaml")

    assert "pg_isready" in content
    assert "condition: service_healthy" in content


def test_compose_base_uses_postgresql_18_paths():
    content = _read("compose.yaml")

    assert "PGDATA: /var/lib/postgresql/18/docker" in content
    assert "postgres_data:/var/lib/postgresql" in content
    assert "media_data:/data/media" in content


def test_compose_dev_publishes_only_loopback():
    content = _read("compose.dev.yaml")

    assert "agendamedios-dev" in content
    assert "127.0.0.1:8000:8000" in content
    # El entorno development toma sus variables de .env (creado por make prepare).
    assert "env_file:" in content
    assert "- .env" in content


def test_compose_test_has_no_published_ports():
    content = _read("compose.test.yaml")

    assert "agendamedios-test" in content
    assert "ports:" not in content
    assert "config.settings.testing" in content


def test_compose_prod_uses_production_target_and_gunicorn():
    content = _read("compose.prod.yaml")

    assert "agendamedios-prod" in content
    assert "target: production" in content
    assert "config.settings.production" in content
    assert "gunicorn" in content


def test_compose_prod_has_no_published_ports_or_code_mount():
    content = _read("compose.prod.yaml")

    assert "ports:" not in content
    assert ".:/app" not in content
    assert "env_file:" in content
    assert "- .env.prod" in content


def test_compose_prod_uses_isolated_volumes():
    content = _read("compose.prod.yaml")

    assert "agendamedios_prod_postgres" in content
    assert "agendamedios_prod_media" in content
    assert "postgres_data:/var/lib/postgresql" in content
    assert "media_data:/data/media" in content
