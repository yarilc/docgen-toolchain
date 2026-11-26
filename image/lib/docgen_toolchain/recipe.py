"""docgen-recipe: print the sandbox toolchain recipe for a built docgen image (operator-kit spec).

    docgen-recipe --image-id ID

build.sh and build.ps1 pass the ID of the image they just built and save the
output outside the kit. The recipe is image-only: the sandbox's
`--container-toolchain add` copies the local image by this ID into its image
store, runs selftest in it without network, and lists the notes for agents in
/toolchains/toolchains.md.
"""

import argparse
import json
import re
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parents[2]
NAME = "docgen"
IMAGE_ID = re.compile(r"(?:sha256:)?([a-f0-9]{64})")
# The sandbox's limits for recipe notes (sandbox-container setup/toolchains.py).
MAX_NOTES = 10
MAX_NOTE_LENGTH = 300


def kit_version():
    """The kit version: /opt/docgen/VERSION in the image, VERSION at the kit's root in a checkout."""
    for candidate in (HOME / "VERSION", HOME.parent / "VERSION"):
        if candidate.is_file():
            return candidate.read_text().strip()
    raise SystemExit("docgen-recipe: cannot find the kit's VERSION file")


def notes(image):
    return [
        (
            "Run project commands in the image with the workspace mounted and no network: podman run --rm "
            f'--network=none -v "$PWD:$PWD" -w "$PWD" {image} make <target>, for example make validate or '
            "make build CUSTOMER=<name>."
        ),
        (
            "The image has Python 3.12 (python-docx, ruamel.yaml, jsonschema, Jinja2, pypdf, openpyxl, pytest, ruff), "
            "headless LibreOffice Writer, poppler-utils (pdftotext, pdftoppm, pdffonts), make, and fonts "
            "metric-compatible with Arial, Times New Roman, Courier New, Calibri and Cambria."
        ),
        (
            "docgen-pdf IN.docx --pdf OUT.pdf [--docx OUT.docx] updates the table of contents and fields with "
            "LibreOffice; python-docx alone leaves them stale. With --docx, only TOC, PAGEREF and DOCPROPERTY fields "
            "are supported besides page and date fields."
        ),
        (
            "Nothing can be installed in the image and pip cannot download; ask the operator for a new docgen "
            "version when a library or tool is missing."
        ),
        (
            "Files the image writes in the workspace belong to you. /opt/docgen/manifest.json lists every package "
            "and library version."
        ),
    ]


def recipe(image_id, version):
    match = IMAGE_ID.fullmatch(image_id.strip())
    if not match:
        raise ValueError(f"not a full image ID: {image_id!r}; expected sha256: and 64 lowercase hex digits")
    image = f"localhost/{NAME}:{version}"
    return {
        "schema": 2,
        "name": NAME,
        "version": version,
        "images": [{"local": "sha256:" + match.group(1), "name": image}],
        "check": ["podman", "run", "--rm", "--network=none", image, "selftest"],
        "default": False,
        "notes": notes(image),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(prog="docgen-recipe", description="Print the sandbox recipe of this image.")
    parser.add_argument("--image-id", required=True, help="the full ID of the built image")
    args = parser.parse_args(argv)
    try:
        value = recipe(args.image_id, kit_version())
    except ValueError as error:
        print(f"docgen-recipe: error: {error}", file=sys.stderr)
        return 2
    print(json.dumps(value, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
