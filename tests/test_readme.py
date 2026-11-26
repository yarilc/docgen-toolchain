"""The README's operator and release sections match the build scripts (operator-kit spec).

Runs with `make test`; it reads files only.
"""

import re
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[1]
VERSION = (KIT / "VERSION").read_text().strip()
README = (KIT / "README.md").read_text()
BUILD_SH = (KIT / "build.sh").read_text()
BUILD_PS1 = (KIT / "build.ps1").read_text()


def section(start, end):
    return README[README.index(start) : README.index(end, README.index(start))]


LINUX = section("### Linux\n", "### Windows\n")
WINDOWS = section("### Windows\n", "## Release risks and smoke tests")
RELEASE = section("## Release risks and smoke tests", "## Agents")


def test_linux_section_names_every_build_sh_option():
    options = set(re.findall(r"^\s+(--[a-z-]+)\)", BUILD_SH, re.MULTILINE))
    assert options == {"--recipe-dir", "--ca-bundle"}
    for option in options:
        assert option in LINUX, option


def test_linux_section_gives_build_sh_default_and_registration():
    assert "recipe_dir=${XDG_CONFIG_HOME:-$HOME/.config}/docgen-toolchain" in BUILD_SH
    assert "recipe=$recipe_dir/docgen-$version.json" in BUILD_SH
    assert "`${XDG_CONFIG_HOME:-~/.config}/docgen-toolchain/docgen-<version>.json`" in LINUX
    assert "sandbox-container --container-toolchain add %q" in BUILD_SH
    assert f"sandbox-container --container-toolchain add ~/.config/docgen-toolchain/docgen-{VERSION}.json" in LINUX


@pytest.mark.parametrize("command", ["add", "list", "verify docgen", "remove docgen"])
def test_linux_section_uses_the_sandbox_toolchain_subcommands(command):
    assert f"--container-toolchain {command}" in LINUX


def test_windows_section_names_every_build_ps1_parameter():
    block = BUILD_PS1[BUILD_PS1.index("param(") : BUILD_PS1.index(")", BUILD_PS1.index("param("))]
    parameters = re.findall(r"\$([A-Za-z]+)", block)
    assert parameters == ["Connection", "Machine", "RecipeDir"]
    for parameter in parameters:
        assert f"-{parameter}" in WINDOWS, parameter


def test_windows_section_gives_build_ps1_defaults_and_registration():
    assert "[string]$Connection = 'podman-machine-default'" in BUILD_PS1
    assert "`podman-machine-default`" in WINDOWS
    assert "Join-Path $env:LOCALAPPDATA 'docgen-toolchain'" in BUILD_PS1
    assert "`%LOCALAPPDATA%\\docgen-toolchain\\`" in WINDOWS
    assert "'  sandbox-container --container-toolchain add ''' + $recipe + ''''" in BUILD_PS1
    printed = r"sandbox-container --container-toolchain add '[^']*\\docgen-toolchain\\docgen-"
    assert re.search(printed + re.escape(VERSION) + r"\.json'", WINDOWS)


def test_release_section_covers_each_target_environment():
    assert f"Kit version {VERSION}." in RELEASE
    parts = {part.split("\n", 1)[0]: part for part in RELEASE.split("\n### ")[1:]}
    assert sorted(parts) == ["Linux host with a sandbox installation", "Microsoft Word", "Windows Podman machine"]
    for heading, part in parts.items():
        assert "**Risk:**" in part, heading
        assert "**Expected:**" in part, heading
    assert f"localhost/docgen:{VERSION} selftest" in RELEASE
    assert f"docgen-{VERSION}.json" in RELEASE
