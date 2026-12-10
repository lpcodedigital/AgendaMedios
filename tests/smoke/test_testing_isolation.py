"""Aislamiento del entorno testing respecto de development."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_testing_uses_isolated_project_name():
    assert "agendamedios-test" in _read("compose.test.yaml")


def test_development_uses_isolated_project_name():
    assert "agendamedios-dev" in _read("compose.dev.yaml")


def test_testing_and_development_use_different_postgres_volumes():
    test = _read("compose.test.yaml")
    dev = _read("compose.dev.yaml")

    assert "agendamedios_test_postgres" in test
    assert "agendamedios_dev_postgres" in dev
    assert "agendamedios_test_postgres" not in dev
    assert "agendamedios_dev_postgres" not in test


def test_testing_does_not_publish_ports():
    assert "ports:" not in _read("compose.test.yaml")


def test_testing_uses_testing_settings_and_secret():
    content = _read("compose.test.yaml")

    assert "config.settings.testing" in content
    assert "insecure-development" not in content
