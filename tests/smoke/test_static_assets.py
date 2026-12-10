"""Integridad y procedencia de los estáticos locales aprobados."""

import hashlib
import re
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.core.management import call_command

ROOT = Path(__file__).resolve().parents[2]
VENDOR = ROOT / "static" / "vendor"
CHECKSUMS = VENDOR / "checksums.sha256"
PROVENANCE = VENDOR / "PROVENANCE.md"

EXPECTED_ASSETS = {
    "static/vendor/bootstrap/5.3.9/css/bootstrap.min.css",
    "static/vendor/bootstrap/5.3.9/js/bootstrap.bundle.min.js",
    "static/vendor/bootstrap/5.3.9/LICENSE",
    "static/vendor/chartjs/4.6.3/chart.umd.min.js",
    "static/vendor/chartjs/4.6.3/LICENSE.md",
}

CHECKSUM_LINE = re.compile(r"^(?P<digest>[0-9a-f]{64})  (?P<path>\S+)$")


def _read_checksums() -> dict[str, str]:
    entries: dict[str, str] = {}
    for number, line in enumerate(CHECKSUMS.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        match = CHECKSUM_LINE.fullmatch(line)
        assert match, f"Línea de checksum inválida ({number}): {line!r}"
        relative_path = match.group("path")
        assert relative_path not in entries, f"Checksum duplicado: {relative_path}"
        entries[relative_path] = match.group("digest")
    return entries


def _sha256(relative_path: str) -> str:
    return hashlib.sha256((ROOT / relative_path).read_bytes()).hexdigest()


def test_vendor_assets_and_licenses_exist():
    missing = sorted(path for path in EXPECTED_ASSETS if not (ROOT / path).is_file())

    assert not missing, f"Faltan artefactos locales: {missing}"


def test_checksums_cover_every_expected_artifact():
    entries = _read_checksums()

    assert set(entries) == EXPECTED_ASSETS


def test_checksums_match_artifact_contents():
    entries = _read_checksums()
    mismatches = {path: digest for path, digest in entries.items() if _sha256(path) != digest}

    assert not mismatches, f"Checksums alterados: {sorted(mismatches)}"


def test_bootstrap_version_and_license():
    css = (ROOT / "static/vendor/bootstrap/5.3.9/css/bootstrap.min.css").read_text(encoding="utf-8")
    javascript = (ROOT / "static/vendor/bootstrap/5.3.9/js/bootstrap.bundle.min.js").read_text(
        encoding="utf-8"
    )
    license_text = (ROOT / "static/vendor/bootstrap/5.3.9/LICENSE").read_text(encoding="utf-8")

    assert re.search(r"Bootstrap\s+v5\.3\.9", css[:1000])
    assert re.search(r"Bootstrap v5\.3\.9", javascript[:1000])
    assert "The MIT License" in license_text
    assert "Bootstrap Authors" in license_text


def test_chartjs_version_and_license():
    javascript = (ROOT / "static/vendor/chartjs/4.6.3/chart.umd.min.js").read_text(encoding="utf-8")
    license_text = (ROOT / "static/vendor/chartjs/4.6.3/LICENSE.md").read_text(encoding="utf-8")

    assert re.search(r"Chart\.js v4\.6\.3", javascript[:500])
    assert "The MIT License" in license_text
    assert "Chart.js Contributors" in license_text


def test_provenance_records_official_versions_and_sources():
    provenance = PROVENANCE.read_text(encoding="utf-8")

    assert "Bootstrap 5.3.9" in provenance
    assert "Chart.js 4.6.3" in provenance
    assert "https://registry.npmjs.org/bootstrap/-/bootstrap-5.3.9.tgz" in provenance
    assert "https://registry.npmjs.org/chart.js/-/chart.js-4.6.3.tgz" in provenance
    assert "sha512-" in provenance
    assert "MIT" in provenance


def test_project_static_directory_is_registered():
    configured = [Path(directory) for directory in settings.STATICFILES_DIRS]

    assert ROOT / "static" in configured


def test_staticfiles_finders_discover_vendor_assets():
    bootstrap = finders.find("vendor/bootstrap/5.3.9/css/bootstrap.min.css")
    chartjs = finders.find("vendor/chartjs/4.6.3/chart.umd.min.js")

    assert bootstrap is not None and Path(bootstrap).is_file()
    assert chartjs is not None and Path(chartjs).is_file()


def test_collectstatic_includes_vendor_assets():
    output = StringIO()

    call_command("collectstatic", "--dry-run", "--noinput", verbosity=1, stdout=output)

    collected = output.getvalue()
    assert "static/vendor/bootstrap/5.3.9/css/bootstrap.min.css" in collected
    assert "static/vendor/chartjs/4.6.3/chart.umd.min.js" in collected
