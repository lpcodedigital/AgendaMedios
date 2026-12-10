"""Humo de importación, versiones directas y consistencia de los locks."""

import re
from pathlib import Path

import django
import gunicorn
import openpyxl
import PIL
import psycopg
import weasyprint

ROOT = Path(__file__).resolve().parents[2]
REQUIREMENTS = ROOT / "requirements"
TECH_STACK = ROOT / "spec" / "constitution" / "tech-stack.md"

_REQUIREMENT_RE = re.compile(
    r"^(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]+\])?==(?P<version>[^\s#]+)$"
)
_TECH_STACK_RE = re.compile(r"^\|\s*(?P<name>[^|]+?)\s*\|\s*\*\*(?P<version>[0-9][^*]*)\*\*")


def _normalize(name):
    """Normaliza nombres de paquete según PEP 503 para poder compararlos."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _parse_requirements(path):
    """Devuelve {nombre: versión} exigiendo fijaciones exactas con ``==``."""
    result = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or line.startswith("-r ") or line.startswith("--"):
            continue
        match = _REQUIREMENT_RE.match(line)
        assert match, f"Línea sin fijación exacta en {path.name}: {line}"
        result[_normalize(match["name"])] = match["version"]
    return result


def _parse_tech_stack():
    """Extrae las versiones directas de las tablas de ``tech-stack.md``."""
    versions = {}
    for line in TECH_STACK.read_text(encoding="utf-8").splitlines():
        match = _TECH_STACK_RE.match(line)
        if match:
            versions[_normalize(match["name"].strip())] = match["version"].strip().split()[0]
    return versions


def test_critical_dependencies_import():
    assert django.VERSION[:3] == (5, 2, 20)
    assert psycopg.__version__ == "3.3.10"
    assert gunicorn.__version__ == "27.0.1"
    assert PIL.__version__ == "13.0.0"
    assert openpyxl.__version__ == "3.1.5"
    assert weasyprint.__version__ == "70.0"


def test_direct_versions_match_tech_stack():
    tech_stack = _parse_tech_stack()
    direct = {
        **_parse_requirements(REQUIREMENTS / "base.txt"),
        **_parse_requirements(REQUIREMENTS / "testing.txt"),
    }

    assert direct, "No se encontraron dependencias directas fijadas"
    for name, version in direct.items():
        assert name in tech_stack, f"{name} no está autorizada en tech-stack.md"
        assert version == tech_stack[name], (
            f"{name}: manifiesto={version} tech-stack={tech_stack[name]}"
        )


def test_base_lock_contains_every_runtime_direct_dependency():
    direct = _parse_requirements(REQUIREMENTS / "base.txt")
    lock = _parse_requirements(REQUIREMENTS / "base.lock")

    for name, version in direct.items():
        assert lock.get(name) == version, f"{name} ausente o divergente en base.lock"


def test_testing_lock_contains_every_direct_dependency():
    direct = {
        **_parse_requirements(REQUIREMENTS / "base.txt"),
        **_parse_requirements(REQUIREMENTS / "testing.txt"),
    }
    lock = _parse_requirements(REQUIREMENTS / "testing.lock")

    for name, version in direct.items():
        assert lock.get(name) == version, f"{name} ausente o divergente en testing.lock"


def test_locks_block_transitive_dependencies():
    base_direct = _parse_requirements(REQUIREMENTS / "base.txt")
    testing_direct = _parse_requirements(REQUIREMENTS / "testing.txt")
    base_lock = _parse_requirements(REQUIREMENTS / "base.lock")
    testing_lock = _parse_requirements(REQUIREMENTS / "testing.lock")

    assert len(base_lock) > len(base_direct), "base.lock no bloquea transitivas"
    assert len(testing_lock) > len(base_direct) + len(testing_direct), (
        "testing.lock no bloquea transitivas"
    )


def test_locks_agree_on_shared_runtime_dependencies():
    base_lock = _parse_requirements(REQUIREMENTS / "base.lock")
    testing_lock = _parse_requirements(REQUIREMENTS / "testing.lock")

    for name, version in base_lock.items():
        assert testing_lock.get(name) == version, f"{name} difiere entre locks"
