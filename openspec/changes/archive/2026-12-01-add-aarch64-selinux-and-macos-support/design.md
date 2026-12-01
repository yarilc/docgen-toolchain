# Design: Add `aarch64`, SELinux Build-CA Staging, and macOS Model B Support

## Upstream Verification (2026-12-01)

- Multi-arch OCI index for `docker.io/library/ubuntu:24.04`:
  - `docker.io/library/ubuntu@sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b`
  - `linux/amd64` child: `sha256:9a04f13b3f80ef056361e30868593b1cfd2279fe19e4081cb93a90bf56819d6a` (identical to the previous single-arch pin)
  - `linux/arm64/v8` child: `sha256:cd04f18ea6639206fcecf4c148bde909cd08098e1d0569117c2af59242059558`
- Noble snapshot `https://snapshot.ubuntu.com/ubuntu/20261125T000000Z/`:
  - Verified all 11 packages in `image/apt-packages.txt` exist in `binary-arm64/Packages.gz`, with direct HTTP 200 `.deb` checks on `libreoffice-writer-nogui` and `python3-uno`.
- `image/requirements.lock`:
  - Verified against PyPI JSON API that all 21 locked distributions already have matching `cp312` `aarch64` or `py3-none-any` wheel SHA-256 hashes present in `image/requirements.lock` (no lockfile change required).

## Key Design Decisions

1. **Multi-arch `Containerfile`**:
   - Update `ARG BASE_DIGEST=sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b`.
2. **Portable `build.sh` with SELinux CA staging and macOS Model B delegation**:
   - Replace GNU `realpath -m` with `python3 -I` path validation and symlink rejection (compatible with macOS `/bin/bash` 3.2).
   - Keep `build.sh`'s recipe generation via `podman run --rm --network=none "$image" docgen-recipe --image-id "$image_id"` unchanged inside the target Linux engine.
   - Add SELinux-safe build CA staging on Linux (`SELinuxEnabled` check, private `0700` temp dir labeled `container_file_t:s0` via `chcon` when not already accessible or on a fixed `context=` mount, `0400` `build-ca.pem` copy, `EXIT`/`INT`/`TERM`/`HUP` trap cleanup).
   - Add native macOS (`Darwin`) Podman Machine delegation (`--machine`, default `$SANDBOX_CONTAINER_MACOS_MACHINE` or `podman-machine-default`), verifying `State == "running"` and `Rootful == False` via `podman machine inspect`, delegating `build.sh --recipe-dir ... --no-register-hint [--ca-bundle ...]` via `podman machine ssh`, verifying the newly written `docgen-<version>.json` recipe and `image_id`, and printing the native macOS terminal registration command.
3. **Documentation & Tests**:
   - Add `### macOS (Apple Silicon Podman Machine)` (Model B, `sandbox-ref-47+` / `sandbox-ref-48+`) and `### macOS Apple Silicon Podman machine` release risk/smoke test to `README.md` (noting that `selftest` pagination on `aarch64` must be validated on real Apple Silicon hardware).
   - Update `tests/host/test_build_sh.py`, `tests/test_readme.py`, and `tests/windows/build_ps1_tests.ps1`, keeping code formatted to `ruff check` and `ruff format --check` standards.
