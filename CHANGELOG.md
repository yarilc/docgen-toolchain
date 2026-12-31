# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- The shared release files (`.github/scripts/`, `.github/workflows/` and
  `tests/test_reference_copy.py`) moved from `kit-ref-6` to `kit-ref-9`, which
  follows the monorepo's rename from `hull-core` to `hull`.
- The release archive no longer holds the maintainer files `Makefile` and
  `ruff.toml`: their targets and rules need `tests/` and `tools/`, which the
  archive leaves out. `./build.sh` and `.\build.ps1` do what `make image` did.

### Fixed

- The registration hint of `build.sh` and `build.ps1` names every Hull
  wrapper, `hull-opal` included, in the order of `README.md`.
- The Windows host CA commands in `README.md` and in the help of `build.ps1`
  name the dedicated `hull` Podman Machine, and the help offers host CA trust
  in `--hull-setup` first.
- `README.md` no longer mentions mirror smoke tests: the kit has none.
- The repository no longer tracks six `.claude/skills/openspec-*` links into
  an untracked `.agents/` directory, which dangled in every other checkout.
- The docstring of `tools/machine_lease.py` and the comments of `build.sh` and
  `build.ps1` name `hull` and its guide template `docs/templates/macos.md.tmpl`
  (section "Machine lease for host tools") instead of `hull-core`'s
  `docs/macos.md`. The helper stays identical in `al2023-systemd-toolchain`,
  `docgen-toolchain` and `powershell-toolchain`.
- `README.md` follows the `hull` platform guides: the macOS prerequisites and
  recreation note name `--hull-setup` only, since `--hull-install` exists only
  in the Windows shim; the platform leads name Homebrew `podman` on macOS and
  `podman.exe` with WSL on Windows instead of Podman Desktop; the macOS CA
  advice says that host CA trust in `--hull-setup` imports the macOS CAs.
- `README.md` explains how `tools/lock.sh` resolves for `x86_64` while the lock
  still holds the hashes that the `aarch64` build installs with
  `--require-hashes`, and documents `--no-register-hint`,
  `HULL_REFERENCE_CHECKOUT`, `HULL_TEST_TMPDIR` and why `tests/test_readme.py`
  runs with `make test` instead of CI's `unit` list.
- The host tests `tests/host/test_build_sh.py` and
  `tests/host/test_machine_lease.py` use `HULL_TEST_TMPDIR` when
  `DOCGEN_TEST_TMPDIR` is unset.

## [1.1.0] - 2026-12-21

### Changed

- Updated the pinned Ubuntu 24.04 base image from `sha256:168a88cc61bd...` to `sha256:b70dd3c4c01054b2d52f59986b17a9b070612a0a8eee1bc8a8dde885bd120e18` and the Ubuntu archive snapshot from `20261211T000000Z` to `20261220T000000Z` (Ubuntu security updates including glibc, tar, GCC, shadow, Perl, curl, Kerberos and OpenEXR).
- Updated locked Python packages in `image/requirements.lock`: `pypdf` from `7.3.1` to `7.4.2`, and `ruff` from `0.17.7` to `0.17.8`.
- Updated the `tools/lock.sh` lock generator image (`ghcr.io/astral-sh/uv`) from `0.13.10-python3.12-trixie-slim` (`sha256:a3fdff607889...`) to `0.14.0-python3.12-trixie-slim` (`sha256:fd279291e8bc9a27f105c097ecb4827625ef874b142a214bad13304dbeaaab91`).
- The README installs, upgrades and rolls back the kit from its verified GitHub Release, extracted under `~/kits/` or `C:\Kits\`, instead of a clone of `main`. Cloning, smoke tests and host unit tests moved to the section "Maintainers: working from a clone".
- When the kit has no `tests/` directory to register from, `build.sh` and `build.ps1` now tell the operator to move the kit into a subdirectory such as `~/kits/` or `C:\Kits\`, instead of cloning it again.
- The release packaging (hull-core `kit-ref-4`) refuses a README whose release archive names or download paths name another version than `VERSION`, or that names no archive of `VERSION`.

### Pinned components

- Ubuntu 24.04 base image (`docker.io/library/ubuntu@sha256:b70dd3c4c01054b2d52f59986b17a9b070612a0a8eee1bc8a8dde885bd120e18`) with packages from snapshot `20261220T000000Z`
- LibreOffice Writer (headless), Poppler and fonts from snapshot `20261220T000000Z`
- Hash-pinned Python packages in `image/requirements.lock` (including `pypdf 7.4.2`, `ruff 0.17.8`, `pytest 9.2.0`, `python-docx 1.2.0`, `openpyxl 3.1.5`, `lxml 6.2.1`, `cryptography 51.0.1`)
- Lockfile generator `ghcr.io/astral-sh/uv:0.14.0-python3.12-trixie-slim` (`sha256:fd279291e8bc9a27f105c097ecb4827625ef874b142a214bad13304dbeaaab91`)

## [1.0.0] - 2026-12-11

### Added

First stable release. Pinned components:

- Ubuntu 24.04 base image (digest-pinned) with packages from snapshot 20261211T000000Z
- LibreOffice Writer (headless), Poppler and fonts
- Python libraries from `image/requirements.lock` (hash-pinned)

### Fixed

- On Windows, `build.ps1` publishes each toolchain recipe with the read-only attribute, so `--hull-toolchain add` accepts it under default DrvFS permissions; a rebuild replaces a read-only recipe.

### Release process

- Published as a GitHub Release with reproducible source archives, `SHA256SUMS` and build provenance attestations, gated by kit CI and the operator smoke record `release-smoke.json` (x86_64 and aarch64).
