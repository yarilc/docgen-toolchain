# Change Proposal: Add `aarch64`, SELinux Build-CA Staging, and macOS Model B Support

## Why

`docgen-toolchain` currently pins a single-architecture `linux/amd64` Ubuntu 24.04 digest in `Containerfile`, relies on GNU `realpath -m` (absent on macOS), passes `--ca-bundle` directly to `podman build --secret` (denied by confined `container_t` builds on SELinux-enforcing hosts when a custom CA file sits under `$HOME`), and lacks native Apple Silicon macOS Podman Machine delegation (`Darwin`, Model B, `sandbox-ref-47+` / `sandbox-ref-48+`).

## What Changes

- Update `Containerfile` `ARG BASE_DIGEST` to the verified multi-arch Ubuntu 24.04 OCI index `sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b` (`linux/amd64` child matches the previous `sha256:9a04f13b...` pin; `linux/arm64/v8` child is `sha256:cd04f18e...`). Verified on 2026-12-01 that `snapshot.ubuntu.com/ubuntu/20261125T000000Z/` serves all 11 `image/apt-packages.txt` packages for `binary-arm64` and that `image/requirements.lock` already includes matching `cp312` `aarch64` or `py3-none-any` wheel hashes for all 21 locked Python distributions.
- Update `build.sh`:
  - Replace GNU `realpath -m` with `python3 -I` path validation and symlink refusal (portable across Linux, WSL2, and macOS `/bin/bash` 3.2).
  - Add SELinux-safe build CA staging on Linux (`podman info --format '{{.Host.Security.SELinuxEnabled}}'`, private `0700` temporary stage directory labeled `container_file_t:s0` via `chcon` when needed, `0400` `build-ca.pem` copy, `EXIT`/`INT`/`TERM`/`HUP` trap cleanup), never modifying the operator's CA file.
  - Add native macOS (`Darwin`) Podman Machine delegation (`--machine`, defaulting to `$SANDBOX_CONTAINER_MACOS_MACHINE` or `podman-machine-default`), verifying `State == "running"` and `Rootful == False` via `podman machine inspect`, running `build.sh --recipe-dir ... --no-register-hint` inside the machine via `podman machine ssh`, verifying the freshly written `docgen-<version>.json` recipe, and printing native macOS Model B registration commands (rejecting `--machine` on Linux).
- Update `README.md` with an architecture status table, SELinux-safe CA staging notes, `--machine`, a `### macOS (Apple Silicon Podman Machine)` Model B section (`sandbox-ref-47+` / `sandbox-ref-48+`), and an Apple Silicon macOS Podman machine entry under `## Release risks and smoke tests`.
- Update `tests/host/test_build_sh.py`, `tests/test_readme.py`, and `tests/windows/build_ps1_tests.ps1`.

## Impact

- Byte-identical `linux/amd64` base image and wheel set on `x86_64` hosts; unlocks native `aarch64` builds on ARM64 Linux and Apple Silicon macOS Podman Machine.
- Preserves all existing `build.ps1`, `make test`, `make lint` (`ruff check`, `ruff format --check`, `shellcheck`), and `docgen-recipe` / `selftest` contracts.
