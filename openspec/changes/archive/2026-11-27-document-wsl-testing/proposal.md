# Proposal

## Why

Operators running tests on native Linux and inside a standalone WSL2 Linux distribution need clear, explicit instructions for building, registering, and running the `docgen-toolchain` smoke and maintainer tests in both environments. Currently `README.md` covers Linux and Windows Podman Machine, mentions WSL only as Podman Desktop's Windows provider, and leaves standalone WSL2 prerequisites and filesystem caveats implicit.

## What Changes

- Clarify in `README.md` that the Linux operator workflow (`./build.sh`, `--container-toolchain add`, and `make` targets) also covers standalone WSL2 Linux distributions running rootless Podman and a Linux sandbox wrapper, and distinguish it explicitly from the Windows PowerShell + Podman Machine workflow.
- Document WSL2-specific prerequisites and caveats in `README.md`, including keeping the kit clone, recipe directory, and test project on the native WSL2 Linux filesystem (`~/...`, `~/.config/...`) rather than `/mnt/c` (`drvfs`) for Unix permissions, performance, and LF line-ending safety.
- Extend the release smoke-test section in `README.md` so Linux and standalone WSL2 test execution is explicit, and update `tests/test_readme.py` to keep the README contract verified.

## Capabilities

### New Capabilities

### Modified Capabilities

- `operator-kit`: Extend the `Operator documentation` and `Release risks and smoke tests` requirements so operator guidance and smoke tests explicitly cover standalone WSL2 Linux distributions alongside native Linux and Windows Podman Machine.

## Impact

- `README.md`: operator prerequisites, Linux/WSL2 instructions, and release smoke-test documentation.
- `tests/test_readme.py`: alignment of README section assertions with the updated Linux/WSL2 wording.
- No changes to the container image contents, `build.sh`, `build.ps1`, or document rendering behavior.
