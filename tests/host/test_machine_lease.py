"""tools/machine_lease.py, the macOS machine lease of build.sh (operator-kit spec: machine lease).

Run with `make test-host`. The helper runs with a stateful fake podman on PATH and a private HOME, and takes
real flock locks. Set DOCGEN_TEST_TMPDIR, or else HULL_TEST_TMPDIR, to a private directory that allows
execution when the default temporary directory is noexec or shared. With HULL_REFERENCE_CHECKOUT naming a
hull checkout, the cross-check runs the helper against the wrappers' own launcher/macos/machine.py.
"""

import atexit
import contextlib
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
HELPER = KIT / "tools" / "machine_lease.py"

FAKE_PODMAN = r"""#!/usr/bin/env python3
import json, os, sys
state_path = os.environ["FAKE_PODMAN_STATE"]
with open(state_path) as f:
    state = json.load(f)
record = {"args": sys.argv[1:],
          "connection": [n for n in ("CONTAINER_HOST", "CONTAINER_CONNECTION", "DOCKER_HOST") if n in os.environ],
          "stdin_devnull": os.fstat(0).st_rdev == os.stat("/dev/null").st_rdev and not os.isatty(0)}
with open(os.environ["FAKE_PODMAN_LOG"], "a") as f:
    f.write(json.dumps(record) + "\n")
args = sys.argv[1:]
machines = state["machines"]
def save():
    with open(state_path, "w") as f:
        json.dump(state, f)
if args[:2] == ["machine", "list"]:
    print(json.dumps([{"Name": m["Name"] + ("*" if m.get("Default") else ""), "Running": m["Running"],
                       "Starting": m.get("Starting", False)} for m in machines]))
    sys.exit(0)
name = args[2] if len(args) > 2 else ""
match = [m for m in machines if m["Name"] == name]
if args[:2] == ["machine", "inspect"]:
    if not match:
        print("Error: " + name + ": VM does not exist", file=sys.stderr)
        sys.exit(125)
    print(json.dumps([{"Name": name, "Rootful": match[0].get("Rootful", False)}]))
    sys.exit(0)
if args[:2] == ["machine", "start"]:
    if state.get("start_fail"):
        print("Error: cannot boot", file=sys.stderr)
        sys.exit(125)
    match[0]["Running"] = True
    save()
    sys.exit(0)
if args[:2] == ["machine", "stop"]:
    if state.get("stop_fail"):
        print("Error: boom", file=sys.stderr)
        sys.exit(125)
    match[0]["Running"] = False
    save()
    sys.exit(0)
print("unexpected podman call: " + " ".join(args), file=sys.stderr)
sys.exit(99)
"""

# Holds an exclusive flock on argv[1] until it is killed; prints "locked" once held.
LOCK_HOLDER = (
    "import fcntl, os, sys, time\n"
    "fd = os.open(sys.argv[1], os.O_CREAT | os.O_RDWR, 0o600)\n"
    "fcntl.flock(fd, fcntl.LOCK_EX)\n"
    'print("locked", flush=True)\n'
    "time.sleep(600)\n"
)

# Signals readiness through argv[1], then waits until argv[2] exists; exits 0 on SIGTERM.
WAITER = (
    "import os, signal, sys, time\n"
    "signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))\n"
    'open(sys.argv[1], "w").close()\n'
    "while not os.path.exists(sys.argv[2]):\n"
    "    time.sleep(0.05)\n"
)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


lease = load_module("machine_lease", HELPER)


def trusted_temp_root():
    """A private writable directory whose ancestors the helper accepts, or None."""
    candidates = [Path(os.environ[name]) for name in ("DOCGEN_TEST_TMPDIR", "HULL_TEST_TMPDIR") if os.environ.get(name)]
    candidates += [Path.home() / ".cache", Path(tempfile.gettempdir())]
    for candidate in candidates:
        try:
            candidate.mkdir(mode=0o700, parents=True, exist_ok=True)
            lease.checked_path(candidate)
        except (OSError, lease.LeaseError):
            continue
        if os.access(candidate, os.W_OK | os.X_OK):
            return candidate
    return None


class LeaseCase(unittest.TestCase):
    def setUp(self):
        root = trusted_temp_root()
        if root is None:
            self.skipTest("no private temporary directory; set DOCGEN_TEST_TMPDIR or HULL_TEST_TMPDIR")
        self.work = Path(tempfile.mkdtemp(prefix="docgen-lease-", dir=str(root)))
        self.addCleanup(shutil.rmtree, self.work, True)
        self.home = self.work / "home"
        self.home.mkdir(mode=0o700)
        self.bin = self.work / "bin"
        self.bin.mkdir(mode=0o700)
        fake = self.bin / "podman"
        fake.write_text(FAKE_PODMAN)
        fake.chmod(0o700)
        self.state_path = self.work / "state.json"
        self.log_path = self.work / "podman.log"
        self.log_path.write_text("")
        self.set_state([{"Name": "hull", "Running": False}])
        self.env = {
            "HOME": str(self.home),
            "PATH": str(self.bin) + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"),
            "FAKE_PODMAN_STATE": str(self.state_path),
            "FAKE_PODMAN_LOG": str(self.log_path),
            "LANG": "C.UTF-8",
        }
        self.sessions = lease.lease_root(self.home, "hull") / "sessions"

    def set_state(self, machines, **flags):
        self.state_path.write_text(json.dumps({"machines": machines, **flags}))

    def machine(self, name="hull"):
        return [m for m in json.loads(self.state_path.read_text())["machines"] if m["Name"] == name][0]

    def calls(self):
        return [json.loads(line) for line in self.log_path.read_text().splitlines() if line.strip()]

    def verbs(self):
        return [" ".join(call["args"][:2]) for call in self.calls()]

    def helper(self, *command, machine="hull", env=None, timeout=60):
        argv = [sys.executable, "-I", str(HELPER), "--machine", machine, "--", *command]
        return subprocess.run(
            argv, env=env or self.env, capture_output=True, text=True, timeout=timeout, stdin=subprocess.PIPE
        )

    def start_helper(self, ready, release):
        argv = [sys.executable, "-I", str(HELPER), "--machine", "hull", "--", sys.executable, "-c", WAITER]
        process = subprocess.Popen(
            [*argv, str(ready), str(release)], env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        deadline = time.monotonic() + 30
        while not ready.exists():
            if process.poll() is not None or time.monotonic() > deadline:
                process.kill()
                _, err = process.communicate()
                self.fail("the command never started: " + err)
            time.sleep(0.05)
        return process

    def private_sessions(self):
        old = os.umask(0o077)
        try:
            self.sessions.mkdir(mode=0o700, parents=True, exist_ok=True)
        finally:
            os.umask(old)

    @contextlib.contextmanager
    def foreign_lock(self, name="other.lock"):
        """A lease file locked by another process, as a wrapper session holds it."""
        self.private_sessions()
        argv = [sys.executable, "-c", LOCK_HOLDER, str(self.sessions / name)]
        holder = subprocess.Popen(argv, stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(holder.stdout.readline().strip(), "locked")
            yield self.sessions / name
        finally:
            holder.kill()
            holder.wait()
            holder.stdout.close()


class MachineLease(LeaseCase):
    def test_stopped_machine_is_started_for_the_command_and_stopped_after(self):
        marker = self.work / "ran"
        result = self.helper("sh", "-c", 'touch "$1"', "sh", str(marker))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(marker.exists())
        self.assertEqual(self.verbs(), ["machine list", "machine inspect", "machine start", "machine stop"])
        self.assertFalse(self.machine()["Running"])
        self.assertEqual(list(self.sessions.glob("*.lock")), [])
        for directory in (self.sessions.parent, self.sessions):
            self.assertEqual(directory.stat().st_mode & 0o777, 0o700)

    def test_podman_calls_close_stdin_and_drop_connection_variables(self):
        env = dict(self.env, CONTAINER_HOST="tcp://127.0.0.1:9999", CONTAINER_CONNECTION="x", DOCKER_HOST="y")
        result = self.helper("true", env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        for call in self.calls():
            self.assertEqual(call["connection"], [], call)
            self.assertTrue(call["stdin_devnull"], call)

    def test_command_reads_end_of_input_at_once(self):
        result = self.helper("sh", "-c", "cat >/dev/null; echo done", timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("done", result.stdout)

    def test_foreign_lease_keeps_the_machine_running(self):
        self.set_state([{"Name": "hull", "Running": True}])
        with self.foreign_lock() as held:
            result = self.helper("true")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(held.exists())
        self.assertNotIn("machine start", self.verbs())
        self.assertNotIn("machine stop", self.verbs())
        self.assertTrue(self.machine()["Running"])

    def test_stale_lease_is_removed_and_the_machine_stops(self):
        self.set_state([{"Name": "hull", "Running": True}])
        self.private_sessions()
        stale = self.sessions / "crashed.lock"
        stale.write_text("")
        stale.chmod(0o600)
        result = self.helper("true")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(stale.exists())
        self.assertIn("machine stop", self.verbs())
        self.assertFalse(self.machine()["Running"])

    def test_another_running_or_starting_machine_is_refused(self):
        others = (
            {"Name": "podman-machine-default", "Running": True, "Default": True},
            {"Name": "podman-machine-default", "Running": False, "Starting": True},
        )
        for other in others:
            with self.subTest(other=other):
                self.log_path.write_text("")
                self.set_state([{"Name": "hull", "Running": False}, other])
                marker = self.work / "ran"
                result = self.helper("touch", str(marker))
                self.assertEqual(result.returncode, 1)
                self.assertIn("another Podman Machine (podman-machine-default) is running", result.stderr)
                self.assertIn("podman machine stop podman-machine-default", result.stderr)
                self.assertFalse(marker.exists())
                self.assertEqual(self.verbs(), ["machine list"])

    def test_missing_machine_is_refused(self):
        self.set_state([])
        result = self.helper("true")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Podman Machine hull does not exist", result.stderr)
        self.assertIn("--hull-setup", result.stderr)
        self.assertEqual(self.verbs(), ["machine list"])

    def test_rootful_machine_is_refused_before_it_starts(self):
        self.set_state([{"Name": "hull", "Running": False, "Rootful": True}])
        result = self.helper("true")
        self.assertEqual(result.returncode, 1)
        self.assertIn("must use rootless Podman", result.stderr)
        self.assertNotIn("machine start", self.verbs())

    def test_failing_command_keeps_its_status_and_leaves(self):
        result = self.helper("sh", "-c", "exit 7")
        self.assertEqual(result.returncode, 7)
        self.assertEqual(self.verbs()[-1], "machine stop")
        self.assertEqual(list(self.sessions.glob("*.lock")), [])

    def test_start_failure_leaves_the_lease(self):
        self.set_state([{"Name": "hull", "Running": False}], start_fail=True)
        marker = self.work / "ran"
        result = self.helper("touch", str(marker))
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot start Podman Machine hull: Error: cannot boot", result.stderr)
        self.assertFalse(marker.exists())
        self.assertEqual(list(self.sessions.glob("*.lock")), [])

    def test_sigterm_is_forwarded_and_the_lease_left(self):
        process = self.start_helper(self.work / "ready", self.work / "release")
        try:
            process.send_signal(signal.SIGTERM)
            process.communicate(timeout=30)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
        self.assertEqual(process.returncode, 128 + signal.SIGTERM)
        self.assertEqual(self.verbs()[-1], "machine stop")
        self.assertFalse(self.machine()["Running"])
        self.assertEqual(list(self.sessions.glob("*.lock")), [])

    def test_stop_failure_is_a_warning(self):
        self.set_state([{"Name": "hull", "Running": False}], stop_fail=True)
        result = self.helper("true")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("build.sh: warning: cannot stop Podman Machine hull: Error: boom", result.stderr)

    def test_unsafe_lease_directory_is_refused(self):
        root = lease.lease_root(self.home, "hull")
        root.mkdir(parents=True)
        root.chmod(0o755)
        result = self.helper("true")
        self.assertEqual(result.returncode, 1)
        self.assertIn("must be a private directory", result.stderr)
        self.assertEqual(self.calls(), [])

    def test_symlinked_lease_directory_is_refused(self):
        target = self.work / "elsewhere"
        target.mkdir(mode=0o700)
        root = lease.lease_root(self.home, "hull")
        root.parent.mkdir(parents=True, mode=0o700)
        root.symlink_to(target)
        result = self.helper("true")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.calls(), [])

    def test_usage_and_machine_name_are_checked(self):
        for argv in ([], ["--machine", "hull", "true"], ["--machine", "hull", "--"]):
            with self.subTest(argv=argv):
                command = [sys.executable, "-I", str(HELPER), *argv]
                result = subprocess.run(command, env=self.env, capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, 1)
                self.assertIn("usage: machine_lease.py", result.stderr)
        result = self.helper("true", machine="-bad")
        self.assertEqual(result.returncode, 1)
        self.assertIn("invalid Podman Machine name: -bad", result.stderr)
        self.assertEqual(self.calls(), [])

    def test_other_machine_name_uses_its_own_lease(self):
        self.set_state([{"Name": "dev", "Running": False}])
        result = self.helper("true", machine="dev")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(lease.lease_root(self.home, "dev").is_dir())
        self.assertFalse(lease.lease_root(self.home, "hull").exists())


_ASSEMBLED_REFERENCES = {}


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


@unittest.skipUnless(os.environ.get("HULL_REFERENCE_CHECKOUT"), "HULL_REFERENCE_CHECKOUT names no hull checkout")
class ReferenceCrossCheck(LeaseCase):
    """The helper and hull's launcher/macos/machine.py see the same lease."""

    def setUp(self):
        super().setUp()
        machine_py = (
            _resolve_reference_tree(Path(os.environ["HULL_REFERENCE_CHECKOUT"])) / "launcher" / "macos" / "machine.py"
        )
        self.hull = load_module("hull_macos_machine", machine_py)

    def test_lease_directory_matches_the_wrappers(self):
        for name in ("hull", "dev"):
            self.assertEqual(lease.lease_root(self.home, name), self.hull.lock_root(self.home, name))

    def test_wrappers_see_the_helper_lease_as_live(self):
        release = self.work / "release"
        process = self.start_helper(self.work / "ready", release)
        try:
            self.assertTrue(self.hull.has_other_live_sessions(self.sessions))
            release.touch()
            _, err = process.communicate(timeout=30)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
        self.assertEqual(process.returncode, 0, err)
        self.assertFalse(self.hull.has_other_live_sessions(self.sessions))

    def test_helper_keeps_the_machine_for_an_open_wrapper_session(self):
        with self.hull.machine_session("hull", self.home, dict(self.env)):
            self.assertTrue(self.machine()["Running"])
            result = self.helper("true")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(self.machine()["Running"])
        self.assertFalse(self.machine()["Running"])
        self.assertEqual(self.verbs().count("machine start"), 1)
        self.assertEqual(self.verbs().count("machine stop"), 1)

    def test_wrapper_keeps_the_machine_for_the_helper(self):
        release = self.work / "release"
        process = self.start_helper(self.work / "ready", release)
        try:
            with self.hull.machine_session("hull", self.home, dict(self.env)):
                pass
            self.assertTrue(self.machine()["Running"])
            release.touch()
            _, err = process.communicate(timeout=30)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()
        self.assertEqual(process.returncode, 0, err)
        self.assertFalse(self.machine()["Running"])


if __name__ == "__main__":
    unittest.main()
