"""Controles estructurales de la puerta central de calidad (`scripts/verify.sh`)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "scripts" / "verify.sh"
SMOKE = ROOT / "scripts" / "smoke.sh"
AUTH_SMOKE = ROOT / "tests" / "smoke" / "test_authentication.py"
DIRECTORY_SMOKE = ROOT / "tests" / "smoke" / "test_directory.py"
PAYMENTS_SMOKE = ROOT / "tests" / "smoke" / "test_payments.py"

REQUIRED_CONTROLS = (
    "ruff check .",
    "ruff format --check .",
    "python manage.py check",
    "python manage.py makemigrations --check --dry-run",
    "python manage.py migrate --check",
    "pytest -q --no-cov tests/smoke/test_authentication.py",
    "pytest",
    "pip check",
    "pip-audit --strict --no-deps -r requirements/testing.lock",
)


def _verify_content():
    return VERIFY.read_text(encoding="utf-8")


def _smoke_content():
    return SMOKE.read_text(encoding="utf-8")


def _auth_smoke_content():
    return AUTH_SMOKE.read_text(encoding="utf-8")


def _directory_smoke_content():
    return DIRECTORY_SMOKE.read_text(encoding="utf-8")


def _payments_smoke_content():
    return PAYMENTS_SMOKE.read_text(encoding="utf-8")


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


def test_verify_runs_the_security_smoke_before_the_full_suite():
    content = _verify_content()

    assert content.index("tests/smoke/test_authentication.py") < content.index("\npytest\n")


def test_smoke_runs_the_security_smoke_in_the_isolated_testing_stack():
    content = _smoke_content()

    assert "tests/smoke/test_authentication.py" in content
    assert "COMPOSE_TEST" in content
    assert "down -v" not in content


def test_security_smoke_uses_only_disposable_credentials():
    content = _auth_smoke_content()

    assert "secrets." in content
    assert "os.environ" not in content
    assert "INITIAL_ADMIN_PASSWORD=" not in content
    assert "INITIAL_EDITOR_PASSWORD=" not in content
    assert "INITIAL_VISOR_PASSWORD=" not in content


def test_smoke_runs_the_directory_smoke_in_the_isolated_testing_stack():
    content = _smoke_content()

    assert "tests/smoke/test_directory.py" in content
    assert "COMPOSE_TEST" in content
    assert "down -v" not in content


def test_smoke_prepares_migrations_before_the_directory_smoke():
    content = _smoke_content()
    marker = content.index("tests/smoke/test_directory.py")
    block = content[max(0, marker - 300) : marker]

    assert "migrate --noinput" in block


def test_directory_smoke_uses_only_disposable_credentials():
    content = _directory_smoke_content()

    assert "secrets." in content
    assert "os.environ" not in content
    assert "INITIAL_ADMIN_PASSWORD=" not in content
    assert "INITIAL_EDITOR_PASSWORD=" not in content
    assert "INITIAL_VISOR_PASSWORD=" not in content


def test_directory_smoke_covers_the_required_flows():
    content = _directory_smoke_content()

    for token in (
        "Municipality",
        "directory:list",
        "directory:create",
        "directory:edit",
        "directory:delete",
        "CREATE_DIRECTORY",
        "UPDATE_DIRECTORY",
        "DELETE_DIRECTORY",
        "VIEW_DIRECTORY",
        "DirectoryContact",
        "DirectoryBankAccount",
    ):
        assert token in content, f"El humo de Directorio no cubre: {token}"


def test_smoke_runs_the_payments_smoke_in_the_isolated_testing_stack():
    content = _smoke_content()

    assert "tests/smoke/test_payments.py" in content
    assert "COMPOSE_TEST" in content
    assert "down -v" not in content


def test_smoke_prepares_migrations_before_the_payments_smoke():
    content = _smoke_content()
    marker = content.index("tests/smoke/test_payments.py")
    block = content[max(0, marker - 300) : marker]

    assert "migrate --noinput" in block


def test_payments_smoke_uses_only_disposable_credentials():
    content = _payments_smoke_content()

    assert "secrets." in content
    assert "os.environ" not in content
    assert "INITIAL_ADMIN_PASSWORD=" not in content
    assert "INITIAL_EDITOR_PASSWORD=" not in content
    assert "INITIAL_VISOR_PASSWORD=" not in content


def test_payments_smoke_covers_the_required_flows():
    content = _payments_smoke_content()

    for token in (
        "Payment",
        "PaymentEvidence",
        "payments:list",
        "payments:create",
        "payments:edit",
        "payments:delete",
        "payments:evidence",
        "CREATE_PAYMENT",
        "UPDATE_PAYMENT",
        "DELETE_PAYMENT",
        "VIEW_PAYMENT",
        "DOWNLOAD_PAYMENT_EVIDENCE",
        "directory:delete",
    ):
        assert token in content, f"El humo de Pagos no cubre: {token}"
