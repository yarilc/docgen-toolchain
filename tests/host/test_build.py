"""Image build checks that need Podman on the host (toolchain-image, operator-kit).

Run with `make test-host`. The tests build copies of the kit with the build
arguments that build.sh passes, under throw-away tags, and remove the images
they create. The CA test and the reproducibility test each need a build
without cache; the two builds run in parallel and take several minutes.

The CA bundle for the downloads is DOCGEN_CA_BUNDLE, or the first system bundle
found, as in build.sh.
"""

import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import uuid
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
CA_CANDIDATES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt")
BUILD_TIMEOUT = 1800
VERSION = (KIT / "VERSION").read_text().strip()


def ca_bundle():
    configured = os.environ.get("DOCGEN_CA_BUNDLE")
    if configured:
        return configured
    for candidate in CA_CANDIDATES:
        if Path(candidate).is_file():
            return candidate
    raise unittest.SkipTest("no CA bundle found; set DOCGEN_CA_BUNDLE")


def podman(*args, timeout=600, **kwargs):
    return subprocess.run(["podman", *args], check=False, capture_output=True, text=True, timeout=timeout, **kwargs)


def kit_copy(directory):
    """Copy the build inputs of the kit into directory, as a build context."""
    context = Path(directory) / "kit"
    context.mkdir()
    for name in ("Containerfile", ".containerignore", "VERSION"):
        shutil.copy2(KIT / name, context / name)
    shutil.copytree(KIT / "image", context / "image", ignore=shutil.ignore_patterns("__pycache__"))
    return context


def build(context, tag, ca, *, no_cache=False):
    args = ["build", "--secret", f"id=build-ca,src={ca}", "--build-arg", f"KIT_VERSION={VERSION}", "--tag", tag]
    if no_cache:
        args.append("--no-cache")
    result = podman(*args, str(context), timeout=BUILD_TIMEOUT)
    return result.returncode, result.stdout + result.stderr


def exists(tag):
    return podman("image", "exists", tag).returncode == 0


def remove(*tags):
    for tag in tags:
        podman("rmi", "--force", tag)


def manifest(tag):
    result = podman("run", "--rm", "--network=none", tag, "cat", "/opt/docgen/manifest.json")
    if result.returncode != 0:
        raise AssertionError("cannot read the manifest of " + tag + ": " + result.stderr)
    return json.loads(result.stdout)


def saved_image_contains(tag, needle):
    """Whether the uncompressed archive of the image contains needle anywhere."""
    process = subprocess.Popen(
        ["podman", "save", "--format", "docker-archive", tag], stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )
    found = False
    tail = b""
    try:
        while chunk := process.stdout.read(1 << 20):
            if needle in tail + chunk:
                found = True
            tail = chunk[-len(needle) :]
    finally:
        process.stdout.close()
        error = process.stderr.read().decode(errors="replace")
        process.stderr.close()
        status = process.wait()
    if status != 0:
        raise AssertionError("podman save failed: " + error)
    return found


def tag(label):
    return f"localhost/docgen-test-{label}-{uuid.uuid4().hex[:8]}:{VERSION}"


@unittest.skipUnless(shutil.which("podman"), "needs Podman")
class RejectedInputs(unittest.TestCase):
    """Inputs that must stop the build before an image is tagged."""

    def setUp(self):
        self.directory = tempfile.mkdtemp(prefix="docgen-test-")
        self.addCleanup(shutil.rmtree, self.directory, ignore_errors=True)
        self.context = kit_copy(self.directory)
        self.tag = tag("rejected")
        self.addCleanup(remove, self.tag)

    def test_crlf_script_is_named(self):
        script = self.context / "image/bin/crlf-probe"
        script.write_bytes(b"#!/bin/sh\r\necho probe\r\n")
        status, output = build(self.context, self.tag, ca_bundle())
        self.assertNotEqual(status, 0, output[-2000:])
        self.assertIn("image/bin/crlf-probe has CRLF line endings", output)
        self.assertFalse(exists(self.tag))

    def test_crlf_version_is_named(self):
        (self.context / "VERSION").write_bytes(VERSION.encode() + b"\r\n")
        status, output = build(self.context, self.tag, ca_bundle())
        self.assertNotEqual(status, 0, output[-2000:])
        self.assertIn("VERSION has CRLF line endings", output)
        self.assertFalse(exists(self.tag))

    def test_altered_wheel_hash_is_named(self):
        lock = self.context / "image/requirements.lock"
        text = lock.read_text()
        match = re.search(r"^jinja2==(\S+) \\\n((?:    --hash=sha256:[0-9a-f]{64}.*\n)+)", text, re.MULTILINE)
        self.assertIsNotNone(match, "jinja2 is not pinned in the lock")
        altered = re.sub(r"sha256:[0-9a-f]{64}", "sha256:" + "0" * 64, match.group(2))
        lock.write_text(text.replace(match.group(2), altered))
        status, output = build(self.context, self.tag, ca_bundle())
        self.assertNotEqual(status, 0, output[-2000:])
        self.assertIn("jinja2==" + match.group(1), output)
        self.assertIn("DO NOT MATCH THE HASHES", output)
        self.assertFalse(exists(self.tag))


@unittest.skipUnless(shutil.which("podman"), "needs Podman")
class FreshBuilds(unittest.TestCase):
    """Two builds without cache: one with a marked CA bundle, one with the plain bundle."""

    @classmethod
    def setUpClass(cls):
        cls.directory = tempfile.mkdtemp(prefix="docgen-test-")
        cls.marker = ("docgen-ca-marker-" + uuid.uuid4().hex).encode()
        bundle = Path(cls.directory) / "marked-ca.pem"
        bundle.write_bytes(Path(ca_bundle()).read_bytes() + b"\n# " + cls.marker + b"\n")
        cls.marked, cls.plain = tag("marked"), tag("plain")
        cls.contexts = []
        for name in ("a", "b"):
            parent = Path(cls.directory) / name
            parent.mkdir()
            cls.contexts.append(kit_copy(parent))
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [
                pool.submit(build, cls.contexts[0], cls.marked, str(bundle), no_cache=True),
                pool.submit(build, cls.contexts[1], cls.plain, ca_bundle(), no_cache=True),
            ]
            cls.results = [job.result() for job in jobs]

    @classmethod
    def tearDownClass(cls):
        remove(cls.marked, cls.plain)
        shutil.rmtree(cls.directory, ignore_errors=True)

    def setUp(self):
        for status, output in self.results:
            self.assertEqual(status, 0, output[-4000:])

    def test_ca_bundle_is_not_in_the_image(self):
        self.assertFalse(saved_image_contains(self.marked, self.marker))

    def test_builds_install_the_same_versions(self):
        first, second = manifest(self.marked), manifest(self.plain)
        self.assertEqual(first["debian_packages"], second["debian_packages"])
        self.assertEqual(first["python_distributions"], second["python_distributions"])
        self.assertEqual(first["kit_version"], VERSION)


if __name__ == "__main__":
    unittest.main()
