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
        info)
            case "$*" in
                *SELinuxEnabled*) printf '%s\\n' "${FAKE_SELINUX:-false}" ;;
                *) printf '%s\\n' "${FAKE_ROOTLESS:-true}" ;;
            esac
            ;;
        build)
            if [[ -n "${FAKE_SECRET_LOG:-}" ]]; then
                for arg in "$@"; do
                    case "$arg" in
                        id=build-ca,src=*)
                            src=${arg#id=build-ca,src=}
                            python3 -c 'import json, os, stat, sys
p = sys.argv[1]
d = os.path.dirname(p)
open(sys.argv[2], "w", encoding="utf-8").write(json.dumps({
    "src": p, "dir": d,
    "file_mode": stat.S_IMODE(os.stat(p).st_mode),
    "dir_mode": stat.S_IMODE(os.stat(d).st_mode),
    "bytes": open(p, "rb").read().decode("utf-8"),
}))' "$src" "$FAKE_SECRET_LOG"
                            ;;
                    esac
                done
            fi
            exit "${FAKE_BUILD_STATUS:-0}"
            ;;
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
        secret_log = self.directory / "secret.json"
        result = self.run_build(FAKE_SECRET_LOG=str(secret_log))
        self.assertEqual(result.returncode, 0, result.stderr)
        recipe_path = self.directory / f"home/.config/docgen-toolchain/docgen-{VERSION}.json"
        recipe = json.loads(recipe_path.read_text())
        self.assertEqual(recipe["images"][0]["local"], "sha256:" + IMAGE_ID)
        self.assertEqual(recipe["images"][0]["name"], f"localhost/docgen:{VERSION}")
        build = next(call for call in self.calls() if call.startswith("build "))
        self.assertNotIn(f"--secret id=build-ca,src={self.ca}", build)
        self.assertIn("--secret id=build-ca,src=", build)
        self.assertIn("/build-ca.pem", build)
        self.assertIn(f"--build-arg KIT_VERSION={VERSION}", build)
        self.assertIn(f"--tag localhost/docgen:{VERSION}", build)
        secret_info = json.loads(secret_log.read_text())
        self.assertEqual(secret_info["bytes"], self.ca.read_text())
        if modes_supported(self.directory):
            self.assertEqual(secret_info["file_mode"], 0o400)
            self.assertEqual(secret_info["dir_mode"], 0o700)
        self.assertFalse(Path(secret_info["dir"]).exists(), "CA stage dir was not cleaned up")
        directory, printed = registration(result.stdout)
        self.assertEqual(printed, recipe_path)
        self.assertEqual(directory, KIT / "tests" if recipe_path.is_relative_to(KIT.parent) else KIT)
        self.assertIn("not from ~", result.stdout)
        if modes_supported(self.directory):
            self.assertEqual(oct(recipe_path.stat().st_mode & 0o777), "0o644")
        self.assertEqual(sorted(p.name for p in recipe_path.parent.iterdir()), [recipe_path.name])

    def test_containerfile_pins_multiarch_ubuntu_index(self):
        containerfile = (KIT / "Containerfile").read_text()
        self.assertIn(
            "ARG BASE_DIGEST=sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b",
            containerfile,
        )

    def test_selinux_enforcing_labels_build_ca_stage_and_cleans_up(self):
        bin_dir = self.directory / "bin"
        chcon_log = self.directory / "chcon.log"
        secret_log = self.directory / "selinux-secret.json"

        (bin_dir / "stat").write_text('#!/bin/sh\necho "unconfined_u:object_r:user_tmp_t:s0"\n')
        (bin_dir / "findmnt").write_text('#!/bin/sh\necho "rw,relatime"\n')
        (bin_dir / "chcon").write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> {str(chcon_log)!r}\nexit 0\n')
        for tool in ("stat", "findmnt", "chcon"):
            (bin_dir / tool).chmod(0o755)

        result = self.run_build("--no-register-hint", FAKE_SELINUX="true", FAKE_SECRET_LOG=str(secret_log))
        self.assertEqual(result.returncode, 0, result.stderr)
        secret_info = json.loads(secret_log.read_text())
        self.assertIn(f"-t container_file_t -l s0 -- {secret_info['dir']}", chcon_log.read_text())
        self.assertFalse(Path(secret_info["dir"]).exists())

        # Fixed context= mount skips chcon.
        chcon_log.unlink()
        (bin_dir / "findmnt").write_text('#!/bin/sh\necho "rw,context=system_u:object_r:container_file_t:s0"\n')
        result_ctx = self.run_build("--no-register-hint", FAKE_SELINUX="true")
        self.assertEqual(result_ctx.returncode, 0, result_ctx.stderr)
        self.assertFalse(chcon_log.exists())

        # Failing chcon aborts before podman build and removes stage dir.
        self.log.write_text("")
        (bin_dir / "findmnt").write_text('#!/bin/sh\necho "rw,relatime"\n')
        (bin_dir / "chcon").write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> {str(chcon_log)!r}\nexit 1\n')
        result_fail = self.run_build("--recipe-dir", str(self.directory / "selinux-fail"), FAKE_SELINUX="true")
        self.assertNotEqual(result_fail.returncode, 0)
        self.assertIn("container label", result_fail.stderr)
        self.assertFalse(any(call.startswith("build ") for call in self.calls()))
        failed_stage = chcon_log.read_text().strip().split()[-1]
        self.assertFalse(Path(failed_stage).exists())

        # Unverifiable SELinux state fails before building.
        self.log.write_text("")
        result_bad = self.run_build("--recipe-dir", str(self.directory / "selinux-bad"), FAKE_SELINUX="bogus")
        self.assertNotEqual(result_bad.returncode, 0)
        self.assertIn("SELinux", result_bad.stderr)
        self.assertFalse(any(call.startswith("build ") for call in self.calls()))

    def test_machine_flag_is_refused_on_linux(self):
        result = self.run_build("--machine", "dev-vm")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("macOS", result.stderr)
        self.assertEqual(self.calls(), [])

    def test_macos_darwin_delegates_build_via_podman_machine_ssh(self):
        mac_bin = self.directory / "mac-bin"
        mac_bin.mkdir()
        out_dir = self.directory / "mac-recipes"
        ssh_log = self.directory / "mac-podman.log"
        ssh_log.touch()

        fake_uname = mac_bin / "uname"
        fake_uname.write_text('#!/bin/sh\nif [ "${1:-}" = "-s" ]; then echo Darwin; else echo arm64; fi\n')
        fake_uname.chmod(0o755)

        fake_podman = mac_bin / "podman"
        recipe_file = out_dir / f"docgen-{VERSION}.json"
        fake_podman.write_text(
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            f'printf "%s\\n" "$*" >> {str(ssh_log)!r}\n'
            'if [ "${1:-}" = "machine" ] && [ "${2:-}" = "inspect" ]; then\n'
            '  [ -z "${CONTAINER_HOST:-}" ] && [ -z "${CONTAINER_CONNECTION:-}" ] || exit 9\n'
            '  printf \'[{"Name":"%s","State":"running","Rootful":false}]\\n\' "$3"\n'
            "  exit 0\n"
            "fi\n"
            'if [ "${1:-}" = "machine" ] && [ "${2:-}" = "ssh" ]; then\n'
            f"  mkdir -p {str(out_dir)!r}\n"
            f'  printf \'{{"schema":2,"name":"docgen","version":"{VERSION}","default":false,'
            f'"images":[{{"local":"sha256:{IMAGE_ID}","name":"localhost/docgen:{VERSION}"}}],'
            f'"check":["true"],"notes":["n"]}}\\n\' > {str(recipe_file)!r}\n'
            "  exit 0\n"
            "fi\n"
            "exit 1\n"
        )
        fake_podman.chmod(0o755)

        mac_env = {
            "PATH": f"{mac_bin}:{os.environ['PATH']}",
            "HOME": str(self.directory / "mac-home"),
            "CONTAINER_HOST": "tcp://127.0.0.1:9999",
            "SANDBOX_CONTAINER_MACOS_MACHINE": "dev-vm",
        }
        result = subprocess.run(
            ["bash", str(KIT / "build.sh"), "--recipe-dir", str(out_dir)],
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
            env=mac_env,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = ssh_log.read_text()
        self.assertIn("machine inspect dev-vm", calls)
        self.assertIn("machine ssh dev-vm bash ", calls)
        self.assertIn("--no-register-hint", calls)
        _, printed = registration(result.stdout)
        self.assertEqual(printed, recipe_file)

        # Stopped machine fails cleanly.
        fake_podman.write_text(
            '#!/usr/bin/env bash\nprintf \'[{"Name":"%s","State":"stopped","Rootful":false}]\\n\' "$3"\n'
        )
        stopped = subprocess.run(
            ["bash", str(KIT / "build.sh"), "--recipe-dir", str(self.directory / "mac-stopped")],
            check=False,
            capture_output=True,
            text=True,
            timeout=120,
            env=mac_env,
        )
        self.assertNotEqual(stopped.returncode, 0)
        self.assertIn("stopped", stopped.stderr)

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
