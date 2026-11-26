"""The self-test (toolchain-image spec: Self-test), run from the kit's sources inside the image.

Run inside the image without network: `make test`.
"""

import importlib.util
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
EXPECTED = KIT / "image/selftest/expected.json"
WITHOUT_CARLITO = """<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <include ignore_missing="yes">/etc/fonts/fonts.conf</include>
  <selectfont><rejectfont><pattern><patelt name="family"><string>Carlito</string></patelt></pattern></rejectfont>
  </selectfont>
</fontconfig>
"""


def selftest(*args, environment=None):
    env = dict(os.environ, PYTHONPATH=str(KIT / "image/lib"), **(environment or {}))
    return subprocess.run(
        [sys.executable, "-m", "docgen_toolchain.selftest", *map(str, args)],
        check=False,
        capture_output=True,
        text=True,
        timeout=600,
        env=env,
    )


def reference_builder():
    spec = importlib.util.spec_from_file_location("make_reference", KIT / "image/selftest/make_reference.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_reference_document_is_reproducible(tmp_path):
    builder = reference_builder()
    first, second = builder.build(tmp_path / "a.docx"), builder.build(tmp_path / "b.docx")
    with zipfile.ZipFile(first) as one, zipfile.ZipFile(second) as two:
        assert one.namelist() == two.namelist()
        for name in one.namelist():
            assert one.read(name) == two.read(name), name


def test_healthy_image_passes_within_the_check_timeout():
    started = time.monotonic()
    result = selftest()
    assert result.returncode == 0, result.stdout + result.stderr
    assert time.monotonic() - started < 300
    assert "selftest passed" in result.stdout
    assert "FAIL" not in result.stdout


def test_pagination_drift_names_the_heading(tmp_path):
    expected = json.loads(EXPECTED.read_text())
    heading, page = expected["toc"][5]
    expected["toc"][5] = [heading, page + 1]
    edited = tmp_path / "expected.json"
    edited.write_text(json.dumps(expected))
    result = selftest("--expected", edited)
    assert result.returncode != 0
    assert f"FAIL pdf table of contents: the PDF: {heading!r} is on page {page}, expected page {page + 1}" in (
        result.stdout
    )
    assert "FAIL docx table of contents" in result.stdout


def test_missing_font_mapping_names_calibri(tmp_path):
    config = tmp_path / "fonts.conf"
    config.write_text(WITHOUT_CARLITO)
    result = selftest(environment={"FONTCONFIG_FILE": str(config), "XDG_CACHE_HOME": str(tmp_path / "cache")})
    assert result.returncode != 0
    line = next(line for line in result.stdout.splitlines() if line.startswith("FAIL font matching"))
    assert "Calibri resolves to " in line
    assert "instead of Carlito" in line
    assert "Carlito instead" not in line
