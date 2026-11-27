# Proposal

## Why

`build.sh` and `build.ps1` already write the recipe to the expected directories, `~/.config/docgen-toolchain/` and `%LOCALAPPDATA%\docgen-toolchain\`. They print only `sandbox-container --container-toolchain add <recipe>`, and the README tells the operator to run it after `cd ~`, in the Linux, Windows and smoke-test sections. Every sandbox wrapper refuses a recipe inside the directory that `add` runs from. Both recipe directories are inside the home directory, so the documented command always fails. The same fix lands in al2023, rocky9 and ubuntu, in changes of the same name.

## What Changes

- **`build.sh`** prints `cd <registration directory> && sandbox-container --container-toolchain add <recipe>`, both paths absolute and quoted.
- **`build.ps1`** prints `Set-Location -LiteralPath '<registration directory>'`, then the existing `add` line.
- **Explanation:** both scripts add one line on why the command does not run from `~`.
- **Registration directory:** the kit directory, or the kit's `tests` directory when the kit's parent directory contains the recipe, for example a kit cloned directly in the home directory. The command then passes the wrappers' check whether or not setup saved the worktree scope.
- **README:** the registration examples in `### Linux and WSL`, `### Windows` and `## Release risks and smoke tests` follow the printed command and drop `cd ~`.
- **Tests:** `tests/test_readme.py`, `tests/host/test_build_sh.py` and `tests/windows/build_ps1_tests.ps1` follow the new form and cover a kit cloned directly in the home directory.
- **Unchanged:** the image, the recipe content and the default directories. `VERSION` stays `1.0.0`, because the image does not change.

## Capabilities

### New Capabilities

### Modified Capabilities

- `operator-kit`: a new requirement makes the printed registration command pass the wrappers' recipe-location check; the Windows registration scenario and the README requirement follow.

## Impact

- `build.sh`, `build.ps1`: the final message, and the registration directory computed before building.
- `README.md`: the three sections above.
- Tests: the three files above.
- No wrapper change: the wrappers' recipe-location check (`setup/toolchains.py`, `check_recipe_location`) stays as it is.
- Verification in the working session:
  - `tests/test_readme.py`, the image suites and ruff run in `localhost/docgen:1.0.0`;
  - `tests/host/test_build_sh.py` runs on the host with its fake `podman`.

  Not available here: `pwsh` (`make test-windows`), `shellcheck`, and the real builds of `tests/host/test_build.py`, which need network. These are follow-ups after closure.
