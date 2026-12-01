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


LINUX = section("### Linux and WSL\n", "### Windows\n")
WINDOWS = section("### Windows\n", "### macOS (Apple Silicon Podman Machine)\n")
MACOS = section("### macOS (Apple Silicon Podman Machine)\n", "## Release risks and smoke tests")
RELEASE = section("## Release risks and smoke tests", "## Agents")


def test_linux_section_names_every_build_sh_operator_option():
    options = set(re.findall(r"^\s+(--[a-z-]+)\)", BUILD_SH, re.MULTILINE))
    assert options == {"--machine", "--recipe-dir", "--ca-bundle", "--no-register-hint"}
    for option in ("--recipe-dir", "--ca-bundle"):
        assert option in LINUX, option
    assert "--machine" in MACOS
    assert "container_file_t:s0" in LINUX
    # build.ps1 prints the registration command itself, with Windows paths.
    assert "' --no-register-hint'" in BUILD_PS1


def test_macos_section_covers_model_b_workflow():
    for expected in (
        "sandbox-ref-47+",
        "sandbox-ref-48+",
        "--machine",
        "SANDBOX_CONTAINER_MACOS_MACHINE",
        "podman machine ssh",
        "~/.config/docgen-toolchain",
        "--container-toolchain add",
    ):
        assert expected in MACOS, expected


def test_linux_section_gives_build_sh_default_and_registration():
    assert "recipe_dir=${XDG_CONFIG_HOME:-$HOME/.config}/docgen-toolchain" in BUILD_SH
    assert "recipe=$recipe_dir/docgen-$version.json" in BUILD_SH
    assert "`${XDG_CONFIG_HOME:-~/.config}/docgen-toolchain/docgen-<version>.json`" in LINUX
    assert "cd %q && sandbox-container --container-toolchain add %q" in BUILD_SH
    printed = f"cd /home/me/kits/docgen-toolchain && sandbox-container --container-toolchain add /home/me/.config/docgen-toolchain/docgen-{VERSION}.json"
    assert printed in LINUX
    assert "Do not run it from `~`" in LINUX


def test_no_registration_example_starts_from_the_home_directory():
    # The wrappers refuse a recipe inside the directory that add runs from, and
    # the default recipe directories are inside the home directory.
    from_home = re.compile(
        r"\bcd ~(?=[\s;&]|$)|Set-Location[^\n]*(?:~|\$env:USERPROFILE|\$HOME)(?=[\s;'\"]|$)", re.MULTILINE
    )
    assert not from_home.search(README), from_home.search(README)
    assert "--container-toolchain add" in RELEASE


@pytest.mark.parametrize("command", ["add", "list", "verify docgen", "remove docgen"])
def test_linux_section_uses_the_sandbox_toolchain_subcommands(command):
    assert f"--container-toolchain {command}" in LINUX


def test_linux_and_windows_sections_cover_standalone_wsl2_guidance():
    assert "standalone WSL2 Linux" in LINUX
    assert "[Windows](#windows)" in LINUX
    assert "native WSL2 Linux filesystem" in LINUX
    assert "/mnt/c" in LINUX
    assert "standalone WSL2 Linux" in WINDOWS
    assert "[Linux and WSL](#linux-and-wsl)" in WINDOWS


def test_windows_section_names_every_build_ps1_parameter():
    block = BUILD_PS1[BUILD_PS1.index("param(") : BUILD_PS1.index(")", BUILD_PS1.index("param("))]
    parameters = re.findall(r"\$([A-Za-z]+)", block)
    assert parameters == ["Machine", "RecipeDir"]
    for parameter in parameters:
        assert f"-{parameter}" in WINDOWS, parameter


def test_windows_section_gives_build_ps1_defaults_and_registration():
    assert "[string]$Machine = 'podman-machine-default'" in BUILD_PS1
    assert "`podman-machine-default`" in WINDOWS
    assert "Join-Path $env:LOCALAPPDATA 'docgen-toolchain'" in BUILD_PS1
    assert "`%LOCALAPPDATA%\\docgen-toolchain\\`" in WINDOWS
    assert "'  sandbox-container --container-toolchain add ''' + $recipe.Replace(\"'\", \"''\") + ''''" in BUILD_PS1
    printed = r"sandbox-container --container-toolchain add '[^']*\\docgen-toolchain\\docgen-"
    assert re.search(printed + re.escape(VERSION) + r"\.json'", WINDOWS)
    assert """'  Set-Location -LiteralPath ''' + $registerDir.Replace("'", "''") + ''''""" in BUILD_PS1
    assert "Set-Location -LiteralPath 'C:\\Kits\\docgen-toolchain'" in WINDOWS
    assert "Do not run them from your home folder" in WINDOWS


def test_windows_section_describes_the_build_in_the_machine():
    assert "& podman.exe machine ssh $Machine $command" in BUILD_PS1
    assert "`podman machine ssh`" in WINDOWS
    assert "podman machine set --import-native-ca" in WINDOWS
    assert "Export-TrustedRoot" not in BUILD_PS1


def test_release_section_covers_each_target_environment():
    assert f"Kit version {VERSION}." in RELEASE
    parts = {part.split("\n", 1)[0]: part for part in RELEASE.split("\n### ")[1:]}
    assert sorted(parts) == [
        "Linux or WSL host with a sandbox installation",
        "Microsoft Word",
        "Windows Podman machine",
        "macOS Apple Silicon Podman machine",
    ]
    for heading, part in parts.items():
        assert "**Risk:**" in part, heading
        assert "**Expected:**" in part, heading
    linux_wsl = parts["Linux or WSL host with a sandbox installation"]
    assert "standalone WSL2 Linux distribution" in linux_wsl
    windows = parts["Windows Podman machine"]
    assert "podman machine ssh podman-machine-default false; $LASTEXITCODE" in windows
    assert re.search(r"\.\\build\.ps1 -RecipeDir \"[^\"]* [^\"]*'[^\"]*\"", windows), (
        "no recipe directory with a space and an apostrophe"
    )
    assert "docgen-build-ca" not in windows
    assert f"localhost/docgen:{VERSION} selftest" in RELEASE
    assert f"docgen-{VERSION}.json" in RELEASE
