"""build.sh with a fake podman (operator-kit spec: Linux build).

Run with `make test-host`; these tests need no container engine. The fake podman
is an executable in a temporary directory: set DOCGEN_TEST_TMPDIR, or else HULL_TEST_TMPDIR, to a
directory that allows execution when the default temporary directory is mounted noexec.
"""

import atexit
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
_ASSEMBLED_REFERENCES = {}


def configured_tmpdir():
    """DOCGEN_TEST_TMPDIR, else HULL_TEST_TMPDIR, else None for the default temporary directory."""
    for name in ("DOCGEN_TEST_TMPDIR", "HULL_TEST_TMPDIR"):
        if os.environ.get(name):
            return os.environ[name]
    return None


def _resolve_reference_tree(checkout):
    """Return an assembled hull-core tree when checkout is the hull monorepo."""
    if (checkout / "agent" / "profile.json").is_file():
        return checkout
    if not (
        (checkout / "tools" / "assemble.py").is_file()
        and (checkout / "products" / "hull-core" / "agent" / "profile.json").is_file()
    ):
        return checkout
    key = str(checkout.resolve())
    cached = _ASSEMBLED_REFERENCES.get(key)
    if cached is not None and (cached / "agent" / "profile.json").is_file():
        return cached
    dest = Path(tempfile.mkdtemp(prefix="hull-ref-"))
    os.chmod(dest, 0o700)
    atexit.register(shutil.rmtree, dest, True)
    subprocess.run(
        [sys.executable, "-I", str(checkout / "tools" / "assemble.py"), "build", "hull-core", "--output", str(dest)],
        check=True,
        capture_output=True,
        text=True,
    )
    tree = dest / "hull-core"
    _ASSEMBLED_REFERENCES[key] = tree
    return tree


VERSION = (KIT / "VERSION").read_text().strip()
IMAGE_ID = "fedcba9876543210" * 4
WRAPPERS = "hull-core, hull-amber, hull-cobalt, hull-jade, hull-opal, hull-quartz or hull-slate"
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


# Exits nonzero when the machine lease helper (argv[1]) refuses the ancestors of argv[2].
MAC_TRUST_CHECK = (
    "import importlib.util, sys\n"
    'spec = importlib.util.spec_from_file_location("machine_lease", sys.argv[1])\n'
    "module = importlib.util.module_from_spec(spec)\n"
    "spec.loader.exec_module(module)\n"
    "module.checked_path(sys.argv[2])\n"
)

# A stateful fake podman on the Mac: machine list/inspect/start/stop, and an ssh that writes the recipe.
MAC_FAKE_PODMAN = r"""#!/usr/bin/env python3
import json, os, shlex, sys
STATE, LOG, RECIPE = "@STATE@", "@LOG@", @RECIPE@
args = sys.argv[1:]
with open(LOG, "a") as f:
    f.write(" ".join(args) + "\n")
if any(n in os.environ for n in ("CONTAINER_HOST", "CONTAINER_CONNECTION", "DOCKER_HOST")):
    sys.exit(9)
data = json.load(open(STATE))
machines = data["machines"]
def save():
    json.dump(data, open(STATE, "w"))
if args[:2] == ["machine", "list"]:
    print(json.dumps([{"Name": m["Name"], "Running": m["Running"]} for m in machines]))
    sys.exit(0)
match = [m for m in machines if m["Name"] == args[2]]
if not match:
    sys.exit(125)
if args[:2] == ["machine", "inspect"]:
    print(json.dumps([{"Name": args[2], "Rootful": False}]))
elif args[:2] == ["machine", "start"]:
    match[0]["Running"] = True
    save()
elif args[:2] == ["machine", "stop"]:
    match[0]["Running"] = False
    save()
elif args[:2] == ["machine", "ssh"]:
    if not match[0]["Running"]:
        sys.exit(125)
    words = shlex.split(args[3])
    out = words[words.index("--recipe-dir") + 1]
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "docgen-" + RECIPE["version"] + ".json"), "w").write(json.dumps(RECIPE) + "\n")
else:
    sys.exit(99)
"""


def registration(stdout):
    """The directory and the recipe of the one printed registration command."""
    lines = [line for line in stdout.splitlines() if "--hull-toolchain add" in line]
    assert len(lines) == 1, lines
    words = shlex.split(lines[0])
    assert words[0] == "cd" and words[2] == "&&", words
    assert words[3:6] == ["hull-core", "--hull-toolchain", "add"] and len(words) == 7, words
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
        self.directory = Path(tempfile.mkdtemp(prefix="docgen-build-sh-", dir=configured_tmpdir()))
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
        shutil.copytree(KIT, copy, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
        return copy

    def test_builds_and_writes_the_recipe_with_the_built_id(self):
        secret_log = self.directory / "secret.json"
        result = self.run_build(FAKE_SECRET_LOG=str(secret_log))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"Register the toolchain with any sandbox wrapper ({WRAPPERS})", result.stdout)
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
            "ARG BASE_DIGEST=sha256:b70dd3c4c01054b2d52f59986b17a9b070612a0a8eee1bc8a8dde885bd120e18",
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

    def mac_fixture(self, machines):
        """Fake Darwin uname and a stateful fake podman (machine list/inspect/start/stop/ssh) under a trusted HOME."""
        helper = KIT / "tools" / "machine_lease.py"
        check = [sys.executable, "-I", "-c", MAC_TRUST_CHECK, str(helper), str(self.directory)]
        try:
            subprocess.run(check, check=True, capture_output=True)
        except subprocess.CalledProcessError:
            self.skipTest(
                "the machine lease refuses this temporary directory; "
                "set DOCGEN_TEST_TMPDIR or HULL_TEST_TMPDIR to a private one"
            )
        mac_bin = self.directory / "mac-bin"
        mac_bin.mkdir()
        fake_uname = mac_bin / "uname"
        fake_uname.write_text('#!/bin/sh\nif [ "${1:-}" = "-s" ]; then echo Darwin; else echo arm64; fi\n')
        fake_uname.chmod(0o755)
        state = self.directory / "mac-state.json"
        state.write_text(json.dumps({"machines": machines}))
        log = self.directory / "mac-podman.log"
        log.touch()
        recipe = {
            "schema": 2,
            "name": "docgen",
            "version": VERSION,
            "default": False,
            "images": [{"local": f"sha256:{IMAGE_ID}", "name": f"localhost/docgen:{VERSION}"}],
            "check": ["true"],
            "notes": ["n"],
        }
        fake_podman = mac_bin / "podman"
        text = MAC_FAKE_PODMAN.replace("@STATE@", str(state)).replace("@LOG@", str(log))
        fake_podman.write_text(text.replace("@RECIPE@", repr(recipe)))
        fake_podman.chmod(0o755)
        home = self.directory / "mac-home"
        home.mkdir(mode=0o700)
        env = {"PATH": f"{mac_bin}:{os.environ['PATH']}", "HOME": str(home)}
        return env, state, log

    def run_mac_build(self, env, *args):
        command = ["bash", str(KIT / "build.sh"), *args]
        return subprocess.run(command, check=False, capture_output=True, text=True, timeout=120, env=env)

    def test_macos_darwin_delegates_build_via_podman_machine_ssh(self):
        env, state, log = self.mac_fixture([{"Name": "hull", "Running": False}])
        out_dir = self.directory / "mac-recipes"
        env["CONTAINER_HOST"] = "tcp://127.0.0.1:9999"
        result = self.run_mac_build(env, "--recipe-dir", str(out_dir))
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = log.read_text().splitlines()
        verbs = [" ".join(call.split()[:3]) for call in calls]
        expected = ["machine list --format", "machine inspect hull", "machine start hull", "machine ssh hull"]
        self.assertEqual(verbs, [*expected, "machine stop hull"])
        ssh = [call for call in calls if call.startswith("machine ssh hull bash ")][0]
        self.assertIn("--no-register-hint", ssh)
        self.assertFalse(json.loads(state.read_text())["machines"][0]["Running"])
        _, printed = registration(result.stdout)
        self.assertEqual(printed, out_dir / f"docgen-{VERSION}.json")
        sessions = Path(env["HOME"]) / ".local/state/hull/machines/hull/sessions"
        self.assertEqual(list(sessions.glob("*.lock")), [])

    def test_macos_machine_variable_and_option_precedence(self):
        env, _, log = self.mac_fixture([{"Name": "dev", "Running": True}, {"Name": "other", "Running": False}])
        env["HULL_CORE_MACOS_MACHINE"] = "dev"
        result = self.run_mac_build(env, "--recipe-dir", str(self.directory / "out-dev"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("machine ssh dev bash ", log.read_text())
        log.write_text("")
        # The first build left no lease, so it stopped dev; --machine wins over the variable.
        result = self.run_mac_build(env, "--machine", "other", "--recipe-dir", str(self.directory / "out-other"))
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = log.read_text()
        self.assertIn("machine ssh other bash ", calls)
        self.assertNotIn("machine ssh dev", calls)

    def test_macos_refuses_another_running_machine_before_ssh(self):
        machines = [{"Name": "hull", "Running": False}, {"Name": "podman-machine-default", "Running": True}]
        env, state, log = self.mac_fixture(machines)
        refused = self.directory / "mac-refused"
        result = self.run_mac_build(env, "--recipe-dir", str(refused))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("another Podman Machine (podman-machine-default) is running", result.stderr)
        self.assertIn("podman machine stop podman-machine-default", result.stderr)
        calls = log.read_text()
        for verb in ("machine start", "machine ssh", "machine stop"):
            self.assertNotIn(verb, calls)
        self.assertTrue(json.loads(state.read_text())["machines"][1]["Running"])
        self.assertFalse((refused / f"docgen-{VERSION}.json").exists())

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

    def test_kit_in_the_home_directory_without_tests_is_refused(self):
        kit = self.copy_kit(f"docgen-toolchain-v{VERSION}")
        shutil.rmtree(kit / "tests")
        result = self.run_build(kit=kit)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            f"the kit has no tests directory ({kit / 'tests'}); move the kit into a subdirectory such as ~/kits/ "
            "and run the build again",
            result.stderr,
        )
        self.assertEqual(self.calls(), [])
        self.assertEqual(sorted(path.name for path in (self.directory / "home").iterdir()), [kit.name])

    @unittest.skipUnless(os.environ.get("HULL_REFERENCE_CHECKOUT"), "HULL_REFERENCE_CHECKOUT names no hull checkout")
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
                        str(_resolve_reference_tree(Path(os.environ["HULL_REFERENCE_CHECKOUT"]))),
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
        for text in ("Recipe:", "--hull-toolchain add", "Close the sessions"):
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
