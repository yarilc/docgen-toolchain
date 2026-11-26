"""Write the image's build manifest, /opt/docgen/manifest.json.

Run once at the end of the image build with the venv's interpreter, so the
Python distributions listed are those of the venv:

    python -m docgen_toolchain.manifest OUTPUT

The kit version, base image digest and package snapshot come from the
environment variables KIT_VERSION, BASE_DIGEST and SNAPSHOT.
"""

import importlib.metadata
import json
import os
import platform
import re
import subprocess
import sys

MANIFEST = "/opt/docgen/manifest.json"


def debian_packages():
    """Installed Debian packages by name, with their versions."""
    output = subprocess.run(
        ["dpkg-query", "-W", "-f", "${Package}\t${Version}\t${db:Status-Abbrev}\n"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    packages = {}
    for line in output.splitlines():
        name, version, status = line.split("\t")
        if status.startswith("ii"):
            packages[name] = version
    return dict(sorted(packages.items()))


def python_distributions():
    """Python distributions of this interpreter's environment, by normalized name (PEP 503)."""
    found = {}
    for distribution in importlib.metadata.distributions():
        name = distribution.metadata["Name"]
        if name:
            found[re.sub(r"[-_.]+", "-", name).lower()] = distribution.version
    return dict(sorted(found.items()))


def build(environ):
    missing = [name for name in ("KIT_VERSION", "BASE_DIGEST", "SNAPSHOT") if not environ.get(name)]
    if missing:
        raise SystemExit("manifest: missing " + ", ".join(missing))
    return {
        "kit_version": environ["KIT_VERSION"],
        "base_digest": environ["BASE_DIGEST"],
        "ubuntu_snapshot": environ["SNAPSHOT"],
        "python_version": platform.python_version(),
        "debian_packages": debian_packages(),
        "python_distributions": python_distributions(),
    }


def main(argv):
    output = argv[1] if len(argv) > 1 else MANIFEST
    with open(output, "w", encoding="utf-8") as stream:
        json.dump(build(os.environ), stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main(sys.argv)
