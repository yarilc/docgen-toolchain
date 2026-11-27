# Tasks

`make` is not installed in the working session, so the tasks run the Makefile's commands directly:
- `IN_IMAGE` is `podman run --rm --network=none -e PYTHONDONTWRITEBYTECODE=1 -v "$PWD:$PWD:ro" -w "$PWD" localhost/docgen:1.0.0`;
- `S=/mnt/d/Workspace/sandboxes/.scratch/docgen-recipe` is a new scratch directory for `DOCGEN_TEST_TMPDIR`;
- `SANDBOX_CHECKOUT=/mnt/d/Workspace/sandboxes/sandbox-container` is the sibling checkout. The tasks read it and never change it.

## 1. Linux and WSL: build.sh hint

- [x] 1.1 In `build.sh`, compute the registration directory next to the kit check (D1). Replace the hint with the D2 form plus the explanatory line. Verify with `bash -n build.sh`.
- [x] 1.2 Update `tests/host/test_build_sh.py` (D3):
  - assert the `cd <kit> && …` line;
  - add the kit-in-home case, where the hint enters `<kit>/tests`;
  - add the location-check case, which uses `SANDBOX_CHECKOUT` and patches `saved_worktree_scope` to `False` and then `True`, and is skipped when the variable is unset.

  Verify that `DOCGEN_TEST_TMPDIR=$S SANDBOX_CHECKOUT=… python3 -m unittest discover -s tests/host -p 'test_build_sh.py' -v` passes with no test skipped.
- [x] 1.3 Update the README's `### Linux and WSL` registration step and the Linux smoke test in `## Release risks and smoke tests`: use the printed command, drop `cd ~`, and add one sentence on why. Update `tests/test_readme.py` to match, adding the assertion that no README example has `cd ~` before `--container-toolchain add`. Verify with `$IN_IMAGE pytest -q -p no:cacheprovider tests/test_readme.py`.

## 2. Windows: build.ps1 hint

- [x] 2.1 In `build.ps1`, compute the registration directory with `Test-Inside` before the machine build (D1), and print the `Set-Location -LiteralPath` line before the `add` line (D2). `pwsh` is not available in the working session. Verify statically instead:
  - exactly one printed line contains `--container-toolchain add`;
  - apostrophes are doubled in both paths;
  - the D1 rule reads the same as in `build.sh`.
- [x] 2.2 Update `tests/windows/build_ps1_tests.ps1` to assert the `Set-Location -LiteralPath` line in the default case and in the apostrophe case. It cannot run in the session; verify by reading the new assertions against the strings that `build.ps1` prints.
- [x] 2.3 Update the README's `### Windows` registration step and the Windows smoke test to the printed lines, without `cd ~`, and match `tests/test_readme.py`. Verify with `$IN_IMAGE pytest -q -p no:cacheprovider tests/test_readme.py`.

## 3. Integration checks

- [x] 3.1 Run the in-image suites and the linters available in the session. Verify that these pass:
  - `$IN_IMAGE pytest -q -p no:cacheprovider --ignore=tests/host tests`, with `SANDBOX_CHECKOUT` mounted read-only as the `Makefile` does;
  - `$IN_IMAGE ruff check --no-cache image tests`;
  - `$IN_IMAGE ruff format --check --no-cache image tests`.
- [x] 3.2 Record the results, the commands, and what could not run in the session in this file, under a note after the tasks: `make test-windows`, `shellcheck`, PSScriptAnalyzer, `tests/host/test_build.py`, and a real `add`. Then remove `$S`. Verify that `openspec validate align-recipe-registration --strict` passes and `git status` shows only the intended files.

## Verification record

Recorded on 2026-11-27, in the claude-container session started from Windows (Podman machine, WSL2 backend). `S=/mnt/d/Workspace/sandboxes/.scratch/docgen-recipe` and `SANDBOX_CHECKOUT=/mnt/d/Workspace/sandboxes/sandbox-container`, read-only.

**1.1, `build.sh`.** `bash -n build.sh` passed.

**1.2, `tests/host/test_build_sh.py`.** `DOCGEN_TEST_TMPDIR=$S SANDBOX_CHECKOUT=… python3 -m unittest discover -s tests/host -p 'test_build_sh.py' -v`: 12 tests passed, none skipped. The new tests:
- `test_registration_enters_the_kit`: the kit is copied to `home/kits/docgen-toolchain`;
- `test_registration_enters_tests_for_a_kit_cloned_in_the_home_directory`;
- `test_printed_command_passes_the_wrappers_location_check`: from the printed directory, the wrapper check accepts the recipe with the worktree scope `False` and `True`, and refuses it from the home directory.

As a control, `register_dir` was set temporarily to `$HOME` in `build.sh`. The three new tests then failed, with `check_recipe_location` reporting the recipe "is inside … home". `build.sh` was then restored.

**1.3 and 2.3, README and `tests/test_readme.py`.** `$IN_IMAGE pytest -q -p no:cacheprovider tests/test_readme.py`: 12 passed. The new `test_no_registration_example_starts_from_the_home_directory` failed on the README's two Windows `cd ~` lines until 2.3 replaced them.

**2.1 and 2.2, `build.ps1` and `tests/windows/build_ps1_tests.ps1`.** Checked statically:
- `build.ps1` prints exactly one line containing `--container-toolchain add`, preceded by `Set-Location -LiteralPath '<dir>'` with apostrophes doubled;
- the directory rule uses `Test-Inside`, the same rule as `build.sh`;
- both files are ASCII;
- the test assertions compare against the exact strings that `build.ps1` prints.

The "spaces and apostrophes" case copied only three files, so its copy had no `tests` directory. Its kit's parent, `$case.Work`, contains the recipe, so the new rule needs that directory. The test now creates it through `Copy-Kit`, as every clone has it, and asserts that the command enters it. A new case asserts that the command enters the kit when the kit's parent does not contain the recipe.

**3.1, image suites and linters.** With `SANDBOX_CHECKOUT` mounted read-only:
- `$IN_IMAGE pytest -q -p no:cacheprovider --ignore=tests/host tests`: 72 passed;
- `ruff check --no-cache image tests`: passed;
- `ruff format --check --no-cache image tests`: passed after `ruff format` on the two edited test files.

**Not run in the session:**
- `make test-windows`: no `pwsh`, and the engine has no PowerShell image;
- PSScriptAnalyzer and `shellcheck` (`make lint`): not installed;
- `tests/host/test_build.py`: it runs real builds and needs network;
- a real `--container-toolchain add`: it runs on the host;
- `make` itself: not installed. The `Makefile` commands were run directly.

These are listed under the follow-up below.

## Follow-up after closure

- Run `make test-windows` with PowerShell 7, and PSScriptAnalyzer on `build.ps1`.
- Run the README's Windows smoke test in Windows PowerShell 5.1 and in PowerShell 7, with the kit in `C:\Kits\` and in `C:\Users\<me>\`. Check that each printed command is accepted by `add`.
- Run `make lint` (`shellcheck`) and `make test-host` on a Linux host with network.
- Run the README's Linux or WSL smoke test.
- A defect found there opens a new change.
