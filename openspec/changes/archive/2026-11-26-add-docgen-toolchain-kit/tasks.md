# Tasks

## 1. Feasibility check

- [x] 1.3 On Linux, build a digest-pinned `ubuntu:24.04` image that installs `python3-uno` and `libreoffice-writer-nogui` from `snapshot.ubuntu.com` at a fixed timestamp, with the CA passed as a secret. Build it twice on different days. Verify that the `dpkg-query -W` output of both images is identical. Record the mechanism that worked and the installed size in design.md D3/D4. (Done on one day: three builds without cache at the same snapshot gave identical package lists, and a control build from the current archive differed in 20 packages; see design.md D4.)

## 2. Repository scaffolding

- [x] 2.1 Add `.gitattributes` (`* text=auto eol=lf`, binary `.docx`, `.pdf` and `.png`), `VERSION` and the directory layout of design.md D15. Verify with `git ls-files --eol` that every text file is `i/lf`.
- [x] 2.2 Add a `README.md` skeleton with sections for operators (Linux, Windows), agents and maintainers, and a maintainer `Makefile` with `image`, `test`, `lint` and `lock` targets. Verify that `make -n image test lint lock` prints the expected commands.

## 3. Image contents and pinning (toolchain-image)

- [x] 3.1 Add `image/requirements.in` and `tools/lock.sh`, which writes `image/requirements.lock` with hashes for CPython 3.12 on x86_64 manylinux. Verify that every requirement line carries `--hash`, and that rerunning `tools/lock.sh` without changes produces no diff.
- [x] 3.2 Write the `Containerfile`:
  - base by digest argument, and Ubuntu packages from `image/apt-packages.txt` at the snapshot timestamp argument (task 1.3);
  - the `build-ca` secret used only inside single `RUN` steps for apt and pip;
  - a first `RUN` step that fails, naming the file, on any carriage return in the copied files;
  - the venv installed with `--require-hashes --only-binary=:all: --no-deps` and first on `PATH`;
  - `LANG=C.UTF-8` and no `USER`.

  Verify that `podman build` succeeds and that `podman run --network=none` prints the versions of `python3` (3.12), `pytest`, `ruff`, `soffice`, `pdftotext`, `pdftoppm`, `pdffonts` and `make`.
- [x] 3.3 Write `/opt/docgen/manifest.json` (kit version, base digest, snapshot timestamp, `dpkg-query` and `pip list` output) and the three OCI labels. Verify them with `podman image inspect` and by reading the manifest in a container.
- [x] 3.4 Add in-image pytest suites for the library imports, the tool commands, offline operation and the five font matches (Arial, Times New Roman, Courier New, Calibri, Cambria). Verify that `make test` passes with `--network=none`.
- [x] 3.5 Add host-level build tests (`tests/host/`) that need Podman. Verify that:
  - a CRLF script fails the build, naming the file;
  - an altered lock hash fails the build, naming the distribution, and no tag is created;
  - the CA bundle passed as a secret is absent from `podman save` output;
  - two builds of one version have identical package and distribution lists in their manifests.
- [x] 3.6 Document in the README's maintainer section how to regenerate the lock and how to bump the base digest or snapshot timestamp. Verify by running once the documented lock, digest and snapshot commands, and the procedure's test and lint commands; `make image` needs a local rootless engine and is covered by the build.sh tests (7.1).

## 4. Rendering command (document-rendering)

- [x] 4.1 Implement `image/lib/uno_worker.py`, run by `/usr/bin/python3`:
  - start `soffice` with a private profile under `/tmp` and a unique pipe;
  - load the document hidden, update the indexes, refresh the fields and update the indexes again;
  - export the PDF to a temporary file;
  - write a JSON file with the TOC paragraphs (level, text, page) and the `PAGEREF` results in document order.

  Verify with a test document whose stale TOC grows past one page: every TOC page number in the PDF (via `pdftotext`) matches its heading's page.
- [x] 4.2 Implement the `docgen-pdf` CLI in the venv:
  - `IN --pdf OUT [--docx OUT] [--timeout S]`, with a 120-second default timeout;
  - the input is never modified;
  - outputs are written to a temporary file and renamed;
  - errors name their cause;
  - on timeout, the worker's process group is killed.

  Verify with tests for: PDF only; both outputs; corrupt input (no output); an existing output unchanged after a failure; a forced timeout leaving no `soffice` process; no files left in the workspace other than the outputs; two parallel runs.
- [x] 4.3 Implement the DOCX output (design.md D7):
  - field classification and the supported TOC switches `\o`, `\h`, `\z`, `\u`;
  - heading matching;
  - `_Toc` bookmarks;
  - a TOC field result in the template's TOC styles, with hyperlinks and cached `PAGEREF` pages;
  - `PAGEREF` and `DOCPROPERTY` results.

  Verify with tests that:
  - the DOCX's TOC equals the PDF's;
  - a footer `PAGE` field is kept;
  - a `SEQ` field fails with `--docx`, naming it, but renders with a PDF only;
  - an unsupported TOC switch fails, naming it;
  - styles, section page setup, headers and footers, core and custom properties, and content controls equal the input's.
- [x] 4.5 Document `docgen-pdf` in the README: usage, the fields supported with `--docx`, and the LibreOffice/Word pagination limit. Verify that the documented examples run as written in the image.

## 5. Self-test (toolchain-image)

- [x] 5.1 Add `image/selftest/make_reference.py`, which generates the reference DOCX described in design.md D8. Verify that two runs produce documents with identical text, styles and fields.
- [x] 5.2 Implement `selftest` with the checks of design.md D8. Each failed check is named, including the AES-256 encryption round trip read with pypdf and `pdftotext`. Verify that:
  - a healthy image passes offline in under 300 seconds;
  - an edited `expected.json` fails, naming the heading and the expected and actual pages;
  - a fontconfig configuration without Carlito fails, naming Calibri and the font it got.
- [x] 5.3 Add `tools/record-expected.sh`, which records `image/selftest/expected.json` from a reference build, and commit the recorded values. Verify that recording again on the same image produces no diff, and document both scripts in the README's maintainer section.

## 6. Recipe generation (operator-kit)

- [x] 6.1 Implement `docgen-recipe --image-id <ID>` in the image. It prints the image-only recipe: name `docgen`, the kit version, the local ID with `localhost/docgen:<version>`, the offline `selftest` check, `default: false`, and the notes of design.md D9. Verify with tests that:
  - the output is valid JSON with only the keys the sandbox accepts;
  - there are at most 10 notes of at most 300 characters, and the check has at most 32 arguments;
  - when `SANDBOX_CHECKOUT` names a sandbox checkout, its `validate_recipe` accepts the output.
- [x] 6.2 Document in the README's agent section how agents use the toolchain: the `podman run` form, the `make` targets and `docgen-pdf`. Verify that it matches the generated notes.

## 7. Linux build (operator-kit)

- [x] 7.1 Implement `build.sh`:
  - engine checks: rootless, and no remote `CONTAINER_HOST` or `CONTAINER_CONNECTION`;
  - CA bundle selection, or `--ca-bundle`, passed as the `build-ca` secret;
  - the build, then the image ID, then `docgen-recipe`;
  - the recipe written to `${XDG_CONFIG_HOME:-$HOME/.config}/docgen-toolchain/docgen-<version>.json`, or to `--recipe-dir`, which is refused inside the kit;
  - the printed `add` command.

  Verify that ShellCheck is clean and that tests with a fake `podman` cover a rootful engine, a remote engine, a recipe directory inside the kit, and a recipe ID equal to the built image's ID.
- [x] 7.3 Write the README's Linux operator section: prerequisites, building, registering, `verify`, upgrading (close sessions that have an engine), removing, cleaning old host images, and keeping the kit and recipes outside every workspace. Verify that the section's commands and paths match build.sh's options, defaults and printed registration command, and the `add`, `list`, `verify` and `remove` subcommands of `--container-toolchain`.

## 8. Windows build (operator-kit)

- [x] 8.1 Implement `build.ps1`, ASCII-only for Windows PowerShell 5.1 and PowerShell 7:
  - `-Connection` (default `podman-machine-default`) and `-RecipeDir`;
  - preflight checks: machine running, rootless connection;
  - Windows root certificates exported to a temporary PEM that a `finally` block deletes, passed as the `build-ca` secret;
  - the build, then the image ID, then `docgen-recipe`;
  - the recipe written to `%LOCALAPPDATA%\docgen-toolchain\`, refused inside the kit;
  - the printed `add` command with the Windows path.

  Verify that PSScriptAnalyzer is clean at warning level, and that tests with a fake `podman.exe` cover a stopped machine, a rootful connection, a recipe directory inside the kit, and removal of the temporary PEM.
- [x] 8.3 Write the README's Windows operator section:
  - prerequisites: a rootless WSL machine created with Podman Desktop, and `podman machine set --import-native-ca` behind TLS interception;
  - building and registering from PowerShell;
  - rebuilding after the machine is recreated.

  Verify that the section's commands and paths match build.ps1's parameters, defaults and printed registration command.

## 9. Release (operator-kit)

- [x] 9.1 Add the README's release section for the kit version. It lists the target environments the kit's tests do not reproduce, the risk in each, and the smoke tests that check it, with commands and expected results:
  - Linux with a sandbox installation: `./build.sh`, then `add`; in an offline session, `selftest` and a `docgen-pdf` rendering. Expected: `add` succeeds, `toolchains.md` lists `docgen`, and the outputs belong to the session user.
  - Windows Podman machine: `.\build.ps1`, then `add` from PowerShell. Expected: `add` succeeds, and no `docgen-build-ca-*.pem` file remains in `%TEMP%`.
  - Microsoft Word: open the reference DOCX rendered with `docgen-pdf`. Expected: no repair prompt, Ctrl+click on an entry jumps to its heading, and the header and styles are the template's.

  Verify that the commands that run in the image, rendering the reference document to a PDF and a DOCX, work as written.

## Workflow follow-up

- Archive the change after review, once every task is done.
- Verify the archived specs under `openspec/specs/`.
