# Tasks

## 1. Containerfile & Build Script
- [x] 1.1 Update `Containerfile` `ARG BASE_DIGEST` to multi-arch Ubuntu 24.04 OCI index `sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b`.
- [x] 1.2 Update `build.sh` to replace GNU `realpath -m` with `python3 -I`, add SELinux-safe build CA staging (`SELinuxEnabled`, `container_accessible`, `chcon`, `0400` `build-ca.pem`, trap cleanup), and add native macOS (`Darwin`) Podman Machine delegation (`--machine`).

## 2. Documentation & Tests
- [x] 2.1 Update `README.md` with architecture status table, SELinux CA staging, `--machine`, `### macOS (Apple Silicon Podman Machine)` (Model B, `sandbox-ref-47+` / `sandbox-ref-48+`), multi-arch pinning note, and `### macOS Apple Silicon Podman machine` release risk/smoke test.
- [x] 2.2 Update `tests/host/test_build_sh.py`, `tests/test_readme.py`, and `tests/windows/build_ps1_tests.ps1` for staged build CA, SELinux labeling/cleanup, macOS `Darwin` delegation, `--machine`, and updated `README.md` sections.

## 3. Verification
- [x] 3.1 Validate OpenSpec change strictly (`openspec validate add-aarch64-selinux-and-macos-support --strict`).
- [x] 3.2 Run `tests/host/test_build_sh.py` (with `SANDBOX_CHECKOUT=/sandbox`), `pytest tests/test_readme.py`, `ruff check image tests`, `ruff format --check image tests` in `localhost/docgen:1.0.0`, ShellCheck 0.11.0 on `build.sh tools/*.sh`, and `git diff --check`.
- [x] 3.3 Follow-up after closure: run `tests/windows/build_ps1_tests.ps1` with `pwsh` and run live `./build.sh` + `selftest` on a real Apple Silicon macOS Podman Machine (`Enforcing` SELinux) to confirm LibreOffice `aarch64` pagination matches `image/selftest/expected.json`. (closed 2026-12-13: superseded by the v1.0.0 release smoke runs on macOS Apple Silicon and Windows 11 x86_64)
