"""Contents of the docgen image (toolchain-image spec).

Run inside the image without network: `make test`.
"""

import importlib
import importlib.metadata
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

MANIFEST = Path("/opt/docgen/manifest.json")
LIBRARIES = ["docx", "ruamel.yaml", "jsonschema", "jinja2", "pypdf", "cryptography", "openpyxl"]
FONTS = {
    "Arial": "Liberation Sans",
    "Times New Roman": "Liberation Serif",
    "Courier New": "Liberation Mono",
    "Calibri": "Carlito",
    "Cambria": "Caladea",
}


def normalized(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def locked(kit):
    """The distributions and versions pinned by image/requirements.lock."""
    pins = {}
    for line in (kit / "image/requirements.lock").read_text().splitlines():
        match = re.match(r"([A-Za-z0-9][A-Za-z0-9._-]*)==([^ \\]+)", line)
        if match:
            pins[normalized(match.group(1))] = match.group(2)
    return pins


def run(*command):
    return subprocess.run(command, check=False, capture_output=True, text=True, timeout=120)


@pytest.mark.parametrize("module", LIBRARIES)
def test_library_imports(module):
    importlib.import_module(module)


def test_python_is_3_12_from_the_venv():
    assert shutil.which("python3") == "/opt/docgen/venv/bin/python3"
    assert shutil.which("python") == "/opt/docgen/venv/bin/python"
    version = run("python3", "--version")
    assert version.returncode == 0
    assert version.stdout.startswith("Python 3.12.")


def test_venv_matches_the_lock(kit):
    pins = locked(kit)
    assert pins, "the lock lists no distribution"
    installed = {normalized(d.metadata["Name"]): d.version for d in importlib.metadata.distributions()}
    installed.pop("pip", None)
    assert installed == pins


def test_pypdf_uses_cryptography():
    from pypdf._crypt_providers import crypt_provider

    assert crypt_provider[0] == "cryptography"


def test_uno_is_importable_by_the_system_python():
    result = run("/usr/bin/python3", "-c", "import uno, sys; print(sys.version_info[:2])")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "(3, 12)"


@pytest.mark.parametrize("command", [["pytest", "--version"], ["ruff", "--version"]])
def test_test_and_lint_commands_report_locked_versions(kit, command):
    result = run(*command)
    assert result.returncode == 0, result.stderr
    assert locked(kit)[command[0]] in result.stdout + result.stderr


@pytest.mark.parametrize(
    "command",
    [
        ["soffice", "--headless", "--version"],
        ["pdftotext", "-v"],
        ["pdftoppm", "-v"],
        ["pdffonts", "-v"],
        ["make", "--version"],
    ],
)
def test_document_tools_run(command):
    result = run(*command)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("requested, expected", sorted(FONTS.items()))
def test_font_matching(requested, expected):
    result = run("fc-match", "-f", "%{family[0]}", requested)
    assert result.returncode == 0, result.stderr
    assert result.stdout == expected


def test_runs_without_network():
    """The tests run with --network=none: only the loopback interface exists."""
    interfaces = [line.split(":")[0].strip() for line in Path("/proc/net/dev").read_text().splitlines()[2:]]
    assert interfaces == ["lo"]


def test_libreoffice_converts_offline_without_delay(tmp_path):
    source = tmp_path / "note.txt"
    source.write_text("offline conversion\n")
    started = time.monotonic()
    result = subprocess.run(
        [
            "soffice",
            "--headless",
            "--norestore",
            "-env:UserInstallation=file://" + str(tmp_path / "profile"),
            "--convert-to",
            "pdf",
            "--outdir",
            str(tmp_path),
            str(source),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert (tmp_path / "note.pdf").stat().st_size > 0
    assert time.monotonic() - started < 60
    text = run("pdftotext", str(tmp_path / "note.pdf"), "-")
    assert "offline conversion" in text.stdout


def test_manifest_describes_the_image(kit):
    manifest = json.loads(MANIFEST.read_text())
    assert manifest["kit_version"] == (kit / "VERSION").read_text().strip()
    assert re.fullmatch(r"sha256:[0-9a-f]{64}", manifest["base_digest"])
    assert re.fullmatch(r"\d{8}T\d{6}Z", manifest["ubuntu_snapshot"])
    assert manifest["python_version"].startswith("3.12.")
    assert manifest["debian_packages"]["libreoffice-writer-nogui"]
    distributions = dict(manifest["python_distributions"])
    distributions.pop("pip", None)
    assert distributions == locked(kit)


def test_runs_as_container_root():
    assert run("id", "-u").stdout.strip() == "0"
