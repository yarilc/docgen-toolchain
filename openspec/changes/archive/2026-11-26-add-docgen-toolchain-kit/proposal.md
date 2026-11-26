# Proposal

## Why

Agents in the offline sandbox (`sandbox-container` and its sibling wrappers)
need to produce customer documents from Word templates. They validate YAML
customer profiles and catalogs, fill standard texts with placeholders, write
DOCX bodies, produce PDFs with up-to-date tables of contents, extract text from
signed contract PDFs and export audit matrices to Excel. The sandbox runtime
image has none of these tools, and sessions cannot download packages.
LibreOffice, poppler and fonts are not relocatable into a file toolchain.

There is no registry for distributing images. Every operator, on Linux or
Windows, must therefore be able to build the toolchain and register it in the
sandbox toolchain library from a kit they receive.

## What Changes

- A container image `localhost/docgen:<version>` built from:
  - a digest-pinned Ubuntu 24.04 base;
  - Ubuntu packages from a fixed archive snapshot;
  - hash-locked wheels.
- The image contains:
  - Python 3.12 with python-docx, ruamel.yaml, jsonschema, Jinja2, pypdf
    with cryptography, openpyxl, pytest and ruff;
  - headless LibreOffice Writer and poppler-utils;
  - fonts metric-compatible with Arial, Times New Roman, Courier New, Calibri
    and Cambria;
  - make.
- `docgen-pdf`, a command in the image that updates the indexes and fields of
  a DOCX with LibreOffice and writes a PDF and an updated DOCX. Both outputs
  can be delivered to customers.
- `selftest`, a command in the image that proves the toolchain works offline
  and paginates a reference document as expected. It is the recipe's check.
- Operator build entry points: `build.sh` for Linux and `build.ps1` for
  Windows, which uses `podman.exe` with the Podman machine's rootless
  connection. Both build the image and write an image-only sandbox recipe
  with the local image ID, outside the kit.
- Corporate CA support during the build (a `build-ca` secret), enforced LF line
  endings, and operator documentation for installing, updating, removing and
  rebuilding after a Podman machine is recreated.
- Release documentation in the README: the target environments that the
  kit's tests cannot reproduce, the risk in each, and the smoke tests an
  operator runs there.
- No change to the sandbox. The kit uses the existing toolchain library
  contract: an image-only recipe, a local image named by its ID, and an offline
  check.

## Capabilities

### New Capabilities

- `toolchain-image`: contents, pinning and reproducibility of the docgen image,
  its offline and file-ownership behaviour, and its self-test.
- `document-rendering`: updating the indexes and fields of a DOCX and
  producing the PDF and DOCX deliverables with LibreOffice.
- `operator-kit`: building the image on Linux and Windows, generating and
  placing the sandbox recipe, corporate CA handling, line endings and operator
  documentation.

### Modified Capabilities

None.

## Impact

- New repository content: the Containerfile, the package and wheel lock
  files, the image commands, the build scripts, the recipe generator, tests and
  the README.
- Operators need one of:
  - Linux: rootless Podman;
  - Windows: a rootless Podman machine with the WSL provider.

  They need network access only during the build, and roughly 1 GB of disk per
  image version (estimate).
- `sandbox-container` is unchanged. The kit relies on its `toolchain-library`
  and `session-container-engine` contracts: image-only recipes, local images
  by ID, the offline check, and workspace binds in nested containers.
- The docgen project, not yet created, will run its `make` targets in this
  image. Its repository must not contain the kit.
- Out of scope:
  - publishing images to a registry;
  - a catalog entry in the sandbox release;
  - bit-for-bit reproducible image IDs;
  - hosts other than x86_64;
  - the docgen application itself;
  - validation in the operators' environments: a real sandbox installation,
    a Windows Podman machine and Microsoft Word. The change is validated by
    its own tests; the release documents the risk in those environments and
    the smoke tests to run there, and problems found there are fixed by a new
    change.
