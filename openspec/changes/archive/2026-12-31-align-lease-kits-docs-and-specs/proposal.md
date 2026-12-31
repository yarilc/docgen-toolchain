# Proposal

## Why

This kit, `al2023-systemd-toolchain` and `powershell-toolchain` carry the same `tools/machine_lease.py`. Its docstring points at `hull-core`'s `docs/macos.md`, but that monorepo was renamed and the guide is now the `hull` template `docs/templates/macos.md.tmpl`. It also names two kits instead of three. The rest of the kit lags behind `hull` and its own scripts too:

- `README.md` names the Windows-only `--hull-install` for macOS, describes "Podman Desktop" where the `hull` guides use Homebrew `podman` and `podman.exe` with WSL, and repeats a CA step that setup performs.
- `README.md` says that the lock pins wheels for three platform sets but that `tools/lock.sh` resolves for one, without saying how both hold. It also leaves out `--no-register-hint` and `HULL_REFERENCE_CHECKOUT`.
- The release archive ships the maintainer-only `Makefile` and `ruff.toml`, whose targets need files that the archive leaves out.
- The host tests honor only `DOCGEN_TEST_TMPDIR`, not the family's `HULL_TEST_TMPDIR`.
- The main spec and two build comments still name `hull-core`.
- `docs/validation.md` still calls the published `v1.1.0` a candidate, and leaves out the `kit-ref-9` adoption.

## What Changes

- **`tools/machine_lease.py`:** the docstring names `hull` and `docs/templates/macos.md.tmpl`, and the three kits that carry the file. The file stays byte-identical in the three kits, and its code does not change.
- **Main spec "Build in the hull machine under the machine lease":** it says that `hull` documents the lease.
- **Comments:** the comments of `build.sh` and `build.ps1` name `hull`'s guide templates.
- **`README.md`:**
  - The macOS prerequisites and the macOS recreation note keep `--hull-setup` only.
  - The platform leads follow the `hull` guides.
  - The macOS CA advice says that host CA trust in `--hull-setup` imports the macOS CAs into `hull`.
  - The lock section explains how `tools/lock.sh` resolves for `x86_64` and still records hashes that the `aarch64` build uses.
  - The README documents `--no-register-hint`, `HULL_REFERENCE_CHECKOUT`, `HULL_TEST_TMPDIR`, and why `tests/test_readme.py` runs with `make test` instead of CI's `unit` list.
  - The release lead says that the maintainer files stay in the repository.
- **`release.json`:** excludes `Makefile` and `ruff.toml` from the release archive.
- **Host tests:** `tests/host/test_build_sh.py` and `tests/host/test_machine_lease.py` fall back to `HULL_TEST_TMPDIR` when `DOCGEN_TEST_TMPDIR` is unset.
- **`CHANGELOG.md`:** `## [Unreleased]` records `kit-ref-9`, the archive exclusion and these fixes.
- **`docs/validation.md`:**
  - The `v1.1.0` section records the publication, and the earlier follow-ups are closed.
  - A section records the `kit-ref-9` adoption, and another this change's checks.
  - The sections run newest first.
- **Not changed:** `VERSION` (`1.1.0`), the `kit-ref-9` copies (`.github/scripts/package_kit.py`, `.github/scripts/privacy.py`, `.github/workflows/ci.yml`, `.github/workflows/release.yml`, `tests/test_reference_copy.py`), `AGENTS.md`, `CLAUDE.md`, the image, its lock and its pins.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `operator-kit`: "Build in the hull machine under the machine lease" names `hull`, not `hull-core`, as the documenter of the host-tool lease.

## Impact

- Code: comments in `build.sh` and `build.ps1`; the docstring of `tools/machine_lease.py`; the temporary directory lookup of two host test modules. Build behavior, the recipe and the image do not change.
- Release archive: the next release leaves out `Makefile` and `ruff.toml`. A packaging dry run on the branch lists two files fewer than one on `main`.
- Docs: `README.md`, `CHANGELOG.md`, `docs/validation.md`, and the main spec through the delta.
- The two sibling kits change `tools/machine_lease.py` in the same way, in their own change of the same name.
- No new dependency, no release, no pin change: `hull`'s `tools/update-check.py inventory` must still report no gap.
