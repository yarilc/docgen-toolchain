# Design

## Context

- **What the wrappers refuse.** `--container-toolchain add` refuses a recipe file in three places (`setup/toolchains.py`, `check_recipe_location`, in all six wrappers since `sandbox-ref-29`):
  - inside the directory it runs from;
  - inside that directory's parent, when setup saved the worktree scope;
  - inside a wrapper state directory.
- **Windows.** The Windows entry runs `add` from the PowerShell location translated to its drive mount.
- **Measured 2026-11-27.** With the current directory set to the home directory, the check refuses a recipe under `~/.config/`. On Windows, `%LOCALAPPDATA%` is under the home directory.
- **State directories.** None of the six wrappers' state directories contains `~/.config/docgen-toolchain`.
- **Today's hints.** `build.sh` prints `sandbox-container --container-toolchain add %q` with no directory, and `build.ps1` prints the same with a Windows path. The README adds `cd ~` in four places:
  - Linux registration;
  - Windows registration;
  - the Linux smoke test;
  - the Windows smoke test.
- **Tests that assert the printed text:**
  - `tests/test_readme.py` checks the `printf` in `build.sh` and the README lines;
  - `tests/host/test_build_sh.py` checks the hint in the output;
  - `tests/windows/build_ps1_tests.ps1` checks that exactly one line contains `--container-toolchain add` and compares it exactly.

## Goals / Non-Goals

**Goals:**
- The printed command passes the location check in every documented layout, with or without the worktree scope, using the same rule and form as the al2023, rocky9 and ubuntu kits.

**Non-Goals:**
- Changing the image, the recipe, the default directories, `VERSION`, or the wrappers' check.

## Decisions

### D1. Registration directory: the kit, or the kit's `tests`

The rule follows from the check in Context:
- **The kit (K):** the build refuses a recipe directory inside K, so K is accepted without the worktree scope. With the scope, the check looks at K's parent. That is still accepted unless the parent contains the recipe, as with a kit cloned directly in `~` or `C:\Users\me`.
- **The fallback, `K/tests`:** its parent is K, so it is accepted in both cases. `tests` is tracked in the kit.

`build.sh` computes the directory next to the existing kit check, on paths resolved with `realpath -m`, before building. `build.ps1` computes it with `Test-Inside` before the machine build. If the fallback is needed and `tests` is missing, they stop before building.

*Alternatives:*
- `cd ~`: refused with the default directories.
- Always `K/tests`: correct, but odd for the usual layout.
- Relaxing the wrappers: needs a reference change and a release, and installed releases would still refuse.

### D2. Printed form

- **`build.sh`:** `cd %q && sandbox-container --container-toolchain add %q`.
- **`build.ps1`:** `Set-Location -LiteralPath '<dir>'`, then the existing `add` line, with apostrophes doubled. Windows PowerShell 5.1 has no `&&`. The `add` line stays the only line that contains `--container-toolchain add`, so the existing exactness check in `build_ps1_tests.ps1` still applies.

Both scripts add one line: the command runs from the kit because the wrappers refuse a recipe inside the directory they run from.

### D3. Tests

- **`test_build_sh.py`:**
  - asserts the `cd` form for the real kit path;
  - adds a case with the kit copied into the temporary home (`$HOME/docgen-toolchain`), where the hint enters `tests`;
  - adds a case that checks the printed directory and recipe against `check_recipe_location` from a `sandbox-container` checkout, when `SANDBOX_CHECKOUT` is set. The `Makefile` already uses that variable for `validate_recipe`. With and without the worktree scope.
- **`test_readme.py`:** asserts the new `printf` and the README's examples, and asserts that no README example has `cd ~` before `--container-toolchain add`.
- **`build_ps1_tests.ps1`:** asserts the `Set-Location -LiteralPath` line, including the apostrophe case. These tests cannot run in the session.

## Risks / Trade-offs

- [`build.ps1` and its tests cannot run in the working session] → the change touches only the final message and the directory choice, and reuses `Test-Inside`. `make test-windows` is listed under follow-up after closure.
- [A custom `--recipe-dir` inside a project or a wrapper state directory] → the scripts cannot know those. The README keeps saying to keep recipes outside them.
