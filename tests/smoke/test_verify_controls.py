"""Controles estructurales de la puerta central de calidad (`scripts/verify.sh`)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "scripts" / "verify.sh"

REQUIRED_CONTROLS = (
    "ruff check .",
    "ruff format --check .",
    "python manage.py check",
    "python manage.py makemigrations --check --dry-run",
    "python manage.py migrate --check",
    "pytest",
    "pip check",
    "pip-audit --strict --no-deps -r requirements/testing.lock",
)


def _verify_content():
    return VERIFY.read_text(encoding="utf-8")


def test_verify_script_fails_fast():
    assert "set -euo pipefail" in _verify_content()


def test_verify_runs_every_required_control():
    content = _verify_content()
    for control in REQUIRED_CONTROLS:
        assert control in content, f"Falta el control: {control}"


def test_verify_selects_testing_settings():
    assert "config.settings.testing" in _verify_content()


def test_verify_does_not_silence_failures():
    content = _verify_content()
    for token in ("|| true", "|| exit 0", "set +e"):
        assert token not in content, f"La puerta silencia fallos con: {token}"


def test_verify_does_not_autocorrect():
    content = _verify_content()
    for token in ("--fix", "--unsafe-fixes"):
        assert token not in content, f"La puerta autocorrige con: {token}"


def test_verify_audits_the_complete_lock():
    assert "-r requirements/testing.lock" in _verify_content()
