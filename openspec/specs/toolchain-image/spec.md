# toolchain-image Specification

## Purpose

Provide a self-contained, offline container image with everything needed to
generate customer documents from Word templates. Every operator's build of a
kit version has the same contents, and the image runs unchanged in sandbox
session engines.

## Requirements

### Requirement: Python runtime and libraries
The image SHALL provide Python 3.12 with python-docx, ruamel.yaml, jsonschema,
Jinja2, pypdf with its cryptography support, openpyxl, pytest and ruff, at the
versions recorded in the kit's lock file. `python`, `python3`, `pytest` and
`ruff` SHALL resolve to this environment on the image's default `PATH`.

#### Scenario: Libraries importable offline
- **WHEN** a container of the image runs without network and imports `docx`, `ruamel.yaml`, `jsonschema`, `jinja2`, `pypdf`, `cryptography` and `openpyxl`
- **THEN** every import succeeds and `python3 --version` reports 3.12

#### Scenario: Test and lint commands
- **WHEN** a container of the image runs `pytest --version` and `ruff --version`
- **THEN** both commands succeed and report the locked versions

### Requirement: Document tools
The image SHALL provide headless LibreOffice Writer, the poppler command-line
tools `pdftotext`, `pdftoppm` and `pdffonts`, and GNU `make`.

#### Scenario: Tools available offline
- **WHEN** a container of the image runs without network and asks each tool for its version
- **THEN** every command succeeds

### Requirement: Metric-compatible fonts
The image SHALL resolve the Office font families used by the templates to
metric-compatible fonts: Arial to Liberation Sans, Times New Roman to
Liberation Serif, Courier New to Liberation Mono, Calibri to Carlito and
Cambria to Caladea.

#### Scenario: Font matching
- **WHEN** a container of the image asks fontconfig for Arial, Times New Roman, Courier New, Calibri and Cambria
- **THEN** it gets Liberation Sans, Liberation Serif, Liberation Mono, Carlito and Caladea respectively

#### Scenario: No unexpected fallback font
- **WHEN** a document that uses only these five families is rendered to PDF in the image
- **THEN** the PDF embeds only their metric-compatible substitutes and the symbol font used for list bullets

### Requirement: Same contents for every build of a kit version
Every build of one kit version for a given architecture (`x86_64` or `aarch64`) SHALL install the same OS package versions and Python distributions from the pinned multi-arch Ubuntu 24.04 OCI index, Noble snapshot, and hash-locked `requirements.lock`. A build SHALL fail when an input cannot be verified against the kit (digest or wheel hash mismatch).

#### Scenario: Builds on different dates
- **WHEN** two operators build the same kit version months apart on the same architecture
- **THEN** both images list identical package and Python distribution versions in their build manifests

#### Scenario: Multi-arch base digest supports x86_64 and aarch64
- **WHEN** a maintainer or operator inspects `Containerfile`
- **THEN** `ARG BASE_DIGEST` pins the multi-arch Ubuntu 24.04 OCI index `sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b` covering both `linux/amd64` and `linux/arm64/v8`

#### Scenario: Altered wheel
- **WHEN** a downloaded Python distribution does not match its hash in the lock file
- **THEN** the build fails naming the distribution, and no image is tagged

### Requirement: Build manifest
The image SHALL record the kit version, the base image digest, the package
snapshot timestamp, and the installed package and Python distribution versions.
It SHALL record them in a file inside the image, and the first three also as
OCI labels.

#### Scenario: Operator inspects an image
- **WHEN** an operator inspects the labels of a built image
- **THEN** they see the kit version, base digest and snapshot timestamp

#### Scenario: Audit of library versions
- **WHEN** an agent or auditor reads the manifest file in a container of the image
- **THEN** it lists every installed package and Python distribution with its version

### Requirement: Offline operation
Every command of the image SHALL work without network access. None SHALL wait
on a network request, such as an update or extension check, before doing its
work.

#### Scenario: Network-less container
- **WHEN** a container of the image runs `selftest` with `--network=none`
- **THEN** it passes without network-related errors or delays

### Requirement: Workspace files belong to the caller
The image SHALL run its commands as the container's root user by default.
In a rootless engine, such as a sandbox session engine, files that these
commands create in a bind-mounted workspace therefore belong to the calling
user.

#### Scenario: Output in a sandbox session
- **WHEN** an agent in a sandbox session runs the image with the workspace bind-mounted, and a command writes a PDF there
- **THEN** the PDF belongs to the session user, who can modify and delete it

### Requirement: No build secrets in the image
The image SHALL NOT contain the CA bundle supplied for the build, in any layer.

#### Scenario: Layers inspected after a build with a corporate CA
- **WHEN** an image built with a corporate CA bundle is exported and its layers are searched for that bundle
- **THEN** the bundle is not found

### Requirement: Text extraction from encrypted signed PDFs
The image SHALL extract text from PDFs encrypted with AES-128 or AES-256 and an
empty user password, as e-signature services produce them. It SHALL do so with
both pypdf and `pdftotext`, without asking for a password.

#### Scenario: Signed contract
- **WHEN** a contract PDF encrypted with AES-256, an owner password and an empty user password is read with pypdf and with `pdftotext`
- **THEN** both return the contract text

### Requirement: Self-test
The image SHALL provide `selftest`. It SHALL check the Python libraries, the
document tools, the font matching and encrypted-PDF extraction, and render a
reference document with `docgen-pdf`. It SHALL then compare the table of
contents page numbers in the PDF and DOCX with the kit's expected values. It
SHALL exit 0 only when every check passes, and otherwise name each failed
check.

#### Scenario: Healthy image
- **WHEN** `selftest` runs offline in a correctly built image
- **THEN** it exits 0 within 300 seconds

#### Scenario: Pagination drift
- **WHEN** the reference document paginates differently from the expected values, for example because a font is missing
- **THEN** `selftest` exits non-zero, naming the heading and the expected and actual page numbers

#### Scenario: Missing font mapping
- **WHEN** fontconfig resolves Calibri to a font other than Carlito
- **THEN** `selftest` exits non-zero, naming Calibri and the font it got
