# Tasks

## 1. macOS lease helper

- [x] 1.1 Add `tools/machine_lease.py`, byte-identical to the al2023 kit's helper, with the behavior of design D2. If al2023's change has not been applied yet, write it to that design, and make the second kit's copy byte-identical. Verify that `python3 -I tools/machine_lease.py --help` exits 0.
- [x] 1.2 Add `tests/host/test_machine_lease.py` with the cases and the `HULL_REFERENCE_CHECKOUT` cross-check of design D5. Verify that `DOCGEN_TEST_TMPDIR=<private dir> HULL_REFERENCE_CHECKOUT=$PWD/../hull-core python3 -m unittest tests.host.test_machine_lease -v` passes.
- [x] 1.3 Add `tools` to the `ruff` paths of the `lint` target in `Makefile`, and verify that the target text lists `image tests tools`.

## 2. macOS build through the lease

- [x] 2.1 In `build.sh`:
  - default the macOS machine to `${HULL_CORE_MACOS_MACHINE:-hull}`, and update the usage comment;
  - replace the inline `podman machine inspect` stage with the helper around `podman machine ssh`;
  - keep the recipe check after a successful run.

  Verify with `bash -n build.sh`.
- [ ] 2.2 Update `tests/host/test_build_sh.py` for the default `hull`, the variable and option precedence, and the start and stop of a stopped machine. Verify that `python3 -m unittest discover -s tests/host -v` shows no new failures compared with `main` on the same host.

## 3. Windows build through the lease

- [x] 3.1 In `build.ps1`:
  - default `-Machine` to `$env:HULL_CORE_WINDOWS_MACHINE` or `hull`, validating the name pattern, and update the help text;
  - add `Enter-HullMachineLease` and `Exit-HullMachineLease` with the `podman.exe` probes of design D3;
  - run the `machine ssh` build inside `try`/`finally`;
  - replace the "is stopped" refusal.

  Verify by `grep` that it uses no PowerShell 7-only operators.
- [ ] 3.2 Extend `tests/windows/build_ps1_tests.ps1` with the machine state file and the cases of design D5, and replace "refuses a stopped machine before building". Run `pwsh -NoProfile -File tests/windows/build_ps1_tests.ps1` when PowerShell is available; otherwise record it as unavailable in the session.

## 4. README

- [x] 4.1 Update the README:
  - **macOS and Windows sections:** the `hull` machine from a wrapper's setup; `podman-machine-default` stopped; the automatic start and stop with sessions sharing the machine;
  - **Options:** the `--machine`/`-Machine` defaults and the `HULL_CORE_MACOS_MACHINE`/`HULL_CORE_WINDOWS_MACHINE` variables;
  - **Migration:** rebuilding an image built in another machine;
  - **Release smoke tests:** `podman machine ssh hull false; $LASTEXITCODE`, run while `hull` is running;
  - **Rename residue:** the duplicated `hull-ref-1+` texts reduced to one requirement.

  Update `tests/test_readme.py` to match, and verify that `grep -n "podman-machine-default" README.md` shows only the "stop it" guidance.

## 5. Verification

- [ ] 5.1 Run the following in the session, with private workspace scratch and npm absent from `PATH`, and compare each with `main` on the same host:
  - `python3 -m unittest discover -s tests/host -v` with `DOCGEN_TEST_TMPDIR` and `HULL_REFERENCE_CHECKOUT`;
  - `python3 -m py_compile tools/machine_lease.py` under Python 3.9 in the Rocky Linux 9 image;
  - `cmp` of `tools/machine_lease.py` against the al2023 kit's copy;
  - `bash -n build.sh`;
  - `python3 -I ../hull-core/tools/legacy-names.py .`;
  - `openspec validate use-hull-machine-lease --strict`;
  - `git diff --check`.

  Record the results in a "Verification record" section of this change's `design.md`, including the checks that were unavailable in the session (PowerShell tests, `pytest` suites, `ruff`, ShellCheck) with their reasons.

## Follow-up after closure

- On Windows, with `podman-machine-default` stopped:
  1. Run `.\build.ps1`: it starts `hull`, builds and stops it.
  2. Run the printed `add`.
  3. Run the session smoke test of the README.
- `make test-windows` with Windows PowerShell 5.1 and PowerShell 7, and `make test` and `make lint` with the docgen image.
- On Apple Silicon macOS, `./build.sh`, the printed `add` and the README smoke test, including a build while a wrapper session is open.

## Workflow follow-up

- Apply after `hull-core`'s `document-machine-lease-contract` and, preferably, after al2023's `use-hull-machine-lease`, whose helper this change copies.
- Archive the change after review, then commit and merge.
