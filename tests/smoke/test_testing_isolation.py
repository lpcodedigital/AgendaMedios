"""Aislamiento del entorno testing respecto de development."""

import re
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


def test_testing_database_is_isolated_from_development():
    test = _read("compose.test.yaml")
    dev = _read("compose.dev.yaml")

    assert "POSTGRES_DB: agendamedios_test" in test
    assert "agendamedios_test_media" in test
    assert "agendamedios_test_media" not in dev


def test_makefile_exposes_smoke_target():
    makefile = _read("Makefile")
    phony = re.search(r"^\.PHONY:.*$", makefile, re.MULTILINE)

    assert re.search(r"^smoke:.*##", makefile, re.MULTILINE)
    assert phony is not None
    assert "smoke" in phony.group(0).split()


def test_smoke_never_removes_volumes():
    content = _read("scripts/smoke.sh")

    assert "down -v" not in content
    assert "down --volumes" not in content


def test_smoke_cleans_the_temporary_gate_file():
    content = _read("scripts/smoke.sh")

    assert "apps/core/_verify_gate_tmp.py" in content
    assert "rm -f" in content
