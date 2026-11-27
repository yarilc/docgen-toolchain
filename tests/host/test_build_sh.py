"""build.sh with a fake podman (operator-kit spec: Linux build).

Run with `make test-host`; these tests need no container engine. The fake podman
is an executable in a temporary directory: set DOCGEN_TEST_TMPDIR to a directory
that allows execution when the default temporary directory is mounted noexec.
"""

import json
import os
import shlex
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
VERSION = (KIT / "VERSION").read_text().strip()
IMAGE_ID = "fedcba9876543210" * 4
FAKE_PODMAN = textwrap.dedent(
    """\
    #!/usr/bin/env bash
    # Fake podman: logs its arguments and answers like a rootless engine.
    printf '%s\\n' "$*" >> "$FAKE_LOG"
    case "$1" in
        info) printf '%s\\n' "${FAKE_ROOTLESS:-true}" ;;
        build) exit "${FAKE_BUILD_STATUS:-0}" ;;
        image) printf '%s\\n' "$FAKE_IMAGE_ID" ;;
        run)
            shift
            while [[ "$1" != docgen-recipe ]]; do shift; done
            shift
            PYTHONPATH="$FAKE_KIT/image/lib" exec python3 -m docgen_toolchain.recipe "$@"
            ;;
        *) exit 1 ;;
    esac
    """
)


# Calls the wrappers' recipe-location check from the printed directory, with and
# without the saved worktree scope; argv: sandbox checkout, home, directory, recipe.
LOCATION_CHECK = textwrap.dedent(
    """\
    import os, sys
    from unittest.mock import patch
    checkout, home, directory, recipe = sys.argv[1:]
    sys.path.insert(0, os.path.join(checkout, "setup"))
    import toolchains
    env = dict(os.environ, HOME=home)
    os.chdir(directory)
    for scope in (False, True):
        with patch.object(toolchains, "saved_worktree_scope", return_value=scope):
            toolchains.check_recipe_location(recipe, env)
    os.chdir(home)
    try:
        toolchains.check_recipe_location(recipe, env)
    except toolchains.SetupError:
        print("refused from home")
    """
)


def registration(stdout):
    """The directory and the recipe of the one printed registration command."""
    lines = [line for line in stdout.splitlines() if "--container-toolchain add" in line]
    assert len(lines) == 1, lines
    words = shlex.split(lines[0])
    assert words[0] == "cd" and words[2] == "&&", words
    assert words[3:6] == ["sandbox-container", "--container-toolchain", "add"] and len(words) == 7, words
    return Path(words[1]), Path(words[6])


def modes_supported(directory):
    """Whether the file system keeps permission bits (drvfs, a Windows drive in WSL, reports 0777)."""
    probe = directory / "mode-probe"
    probe.touch(mode=0o600)
    probe.chmod(0o600)
    supported = probe.stat().st_mode & 0o777 == 0o600
    probe.unlink()
    return supported


class BuildScript(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp(prefix="docgen-build-sh-", dir=os.environ.get("DOCGEN_TEST_TMPDIR")))
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        bin_dir = self.directory / "bin"
        bin_dir.mkdir()
        podman = bin_dir / "podman"
        podman.write_text(FAKE_PODMAN)
        podman.chmod(0o755)
        self.log = self.directory / "podman.log"
        self.log.touch()
        self.ca = self.directory / "ca.pem"
        self.ca.write_text("-----BEGIN CERTIFICATE-----\n-----END CERTIFICATE-----\n")
        self.env = {
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "HOME": str(self.directory / "home"),
            "FAKE_LOG": str(self.log),
            "FAKE_IMAGE_ID": "sha256:" + IMAGE_ID,
            "FAKE_KIT": str(KIT),
        }

    def run_build(self, *args, kit=KIT, **env):
        return subprocess.run(
            ["bash", str(kit / "build.sh"), "--ca-bundle", str(self.ca), *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
            env={**self.env, **env},
        )

    def calls(self):
        return self.log.read_text().splitlines()

    def copy_kit(self, relative):
        """A copy of the kit at a path relative to the temporary home directory."""
        copy = self.directory / "home" / relative
        shutil.copytree(KIT, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
        return copy

    def test_builds_and_writes_the_recipe_with_the_built_id(self):
        result = self.run_build()
        self.assertEqual(result.returncode, 0, result.stderr)
        recipe_path = self.directory / f"home/.config/docgen-toolchain/docgen-{VERSION}.json"
        recipe = json.loads(recipe_path.read_text())
        self.assertEqual(recipe["images"][0]["local"], "sha256:" + IMAGE_ID)
        self.assertEqual(recipe["images"][0]["name"], f"localhost/docgen:{VERSION}")
        build = next(call for call in self.calls() if call.startswith("build "))
        self.assertIn(f"--secret id=build-ca,src={self.ca}", build)
        self.assertIn(f"--build-arg KIT_VERSION={VERSION}", build)
        self.assertIn(f"--tag localhost/docgen:{VERSION}", build)
        directory, printed = registration(result.stdout)
        self.assertEqual(printed, recipe_path)
        self.assertEqual(directory, KIT / "tests" if recipe_path.is_relative_to(KIT.parent) else KIT)
        self.assertIn("not from ~", result.stdout)
        if modes_supported(self.directory):
            self.assertEqual(oct(recipe_path.stat().st_mode & 0o777), "0o644")
        self.assertEqual(sorted(p.name for p in recipe_path.parent.iterdir()), [recipe_path.name])

    def test_registration_enters_the_kit(self):
        kit = self.copy_kit("kits/docgen-toolchain")
        result = self.run_build(kit=kit)
        self.assertEqual(result.returncode, 0, result.stderr)
        directory, recipe = registration(result.stdout)
        self.assertEqual(directory, kit)
        self.assertEqual(recipe, self.directory / f"home/.config/docgen-toolchain/docgen-{VERSION}.json")

    def test_registration_enters_tests_for_a_kit_cloned_in_the_home_directory(self):
        # With the worktree scope, the wrappers check the kit's parent: here the home directory.
        kit = self.copy_kit("docgen-toolchain")
        result = self.run_build(kit=kit)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(registration(result.stdout)[0], kit / "tests")

    @unittest.skipUnless(os.environ.get("SANDBOX_CHECKOUT"), "SANDBOX_CHECKOUT names no sandbox-container checkout")
    def test_printed_command_passes_the_wrappers_location_check(self):
        for relative in ("kits/docgen-toolchain", "docgen-toolchain"):
            with self.subTest(kit=relative):
                result = self.run_build(kit=self.copy_kit(relative))
                self.assertEqual(result.returncode, 0, result.stderr)
                directory, recipe = registration(result.stdout)
                check = subprocess.run(
                    [
                        "python3",
                        "-I",
                        "-c",
                        LOCATION_CHECK,
                        os.environ["SANDBOX_CHECKOUT"],
                        str(self.directory / "home"),
                        str(directory),
                        str(recipe),
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                self.assertEqual(check.returncode, 0, check.stderr)
                self.assertEqual(check.stdout.strip(), "refused from home")

    def test_no_register_hint_leaves_the_registration_out(self):
        result = self.run_build("--no-register-hint")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"Built localhost/docgen:{VERSION} (image ID {IMAGE_ID}).", result.stdout)
        for text in ("Recipe:", "--container-toolchain add", "Close the sessions"):
            self.assertNotIn(text, result.stdout)
        self.assertTrue((self.directory / f"home/.config/docgen-toolchain/docgen-{VERSION}.json").is_file())

    def test_xdg_config_home_and_recipe_dir(self):
        result = self.run_build(XDG_CONFIG_HOME=str(self.directory / "xdg"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.directory / f"xdg/docgen-toolchain/docgen-{VERSION}.json").is_file())
        result = self.run_build("--recipe-dir", str(self.directory / "recipes"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.directory / f"recipes/docgen-{VERSION}.json").is_file())

    def test_rebuild_overwrites_the_recipe(self):
        self.assertEqual(self.run_build().returncode, 0)
        other = "0123456789abcdef" * 4
        result = self.run_build(FAKE_IMAGE_ID=other)
        self.assertEqual(result.returncode, 0, result.stderr)
        recipe = json.loads((self.directory / f"home/.config/docgen-toolchain/docgen-{VERSION}.json").read_text())
        self.assertEqual(recipe["images"][0]["local"], "sha256:" + other)

    def test_rootful_engine_is_refused_before_building(self):
        result = self.run_build(FAKE_ROOTLESS="false")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("rootful", result.stderr)
        self.assertFalse(any(call.startswith("build") for call in self.calls()))

    def test_remote_engine_is_refused_before_building(self):
        for variable, value in (("CONTAINER_HOST", "tcp://127.0.0.1:2375"), ("CONTAINER_CONNECTION", "machine")):
            with self.subTest(variable=variable):
                result = self.run_build(**{variable: value})
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(variable, result.stderr)
                self.assertEqual(self.calls(), [])

    def test_unix_socket_is_accepted(self):
        result = self.run_build(CONTAINER_HOST="unix:///run/user/1000/podman/podman.sock")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_recipe_dir_inside_the_kit_is_refused_before_building(self):
        for inside in (KIT, KIT / "recipes", KIT / "image" / ".." / "out"):
            with self.subTest(directory=inside):
                result = self.run_build("--recipe-dir", str(inside))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("inside the kit", result.stderr)
                self.assertEqual(self.calls(), [])
        self.assertFalse((KIT / "recipes").exists())

    def test_failed_build_writes_no_recipe(self):
        result = self.run_build(FAKE_BUILD_STATUS="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.directory / "home/.config/docgen-toolchain").exists())


if __name__ == "__main__":
    unittest.main()
