# Tasks

## 1. Document standalone WSL2 alongside Linux

- [x] 1.1 Update `README.md` (`### Linux and WSL`, `### Windows`, and `## Maintainers`) to clarify that the Linux workflow (`./build.sh`, `--container-toolchain add`, and `make` targets) applies to standalone WSL2 Linux distributions, distinguish it explicitly from Windows PowerShell with a Podman machine, and document keeping the kit, recipe directory, and test workspace on the native WSL2 Linux filesystem (`~/...`, `~/.config/...`) instead of `/mnt/c` (`drvfs`). Verify all internal markdown links and option names match `build.sh` and `build.ps1`.
- [x] 1.2 Update `## Release risks and smoke tests` in `README.md` so the Linux host smoke test (`### Linux or WSL host with a sandbox installation`) explicitly covers both native Linux and standalone WSL2 hosts with its commands and expected results. Verify the section matches `VERSION` and the commands in `build.sh`.
- [x] 1.3 Update `tests/test_readme.py` to match the updated Linux/WSL headings and assert the standalone WSL2 guidance (native filesystem note and Windows Podman machine disambiguation), then run `pytest -q tests/test_readme.py` (or `make test`) and verify all README contract tests pass.

## 2. Verify end-to-end documentation and checks

- [x] 2.1 Run the kit's documentation and lint checks (`make test` and `make lint`, plus `make test-host` on a Linux or standalone WSL2 host with rootless Podman when available) and record the results, confirming no regressions to `build.sh`, `build.ps1`, or README contract tests.

Verified on 2026-11-27 in the offline sandbox session using `localhost/docgen:1.0.0`:
- In-image test suite (`pytest -q -p no:cacheprovider --ignore=tests/host tests`): 70 passed, 1 skipped (optional `SANDBOX_CHECKOUT`).
- README and recipe tests with `SANDBOX_CHECKOUT=/mnt/d/Workspace/sandboxes/sandbox-container` (`pytest -q -p no:cacheprovider tests/test_readme.py tests/image/test_recipe.py`): 23 passed.
- Python lint and format (`ruff check --no-cache image tests`, `ruff format --check --no-cache image tests`): all checks passed, 17 files already formatted.
- Host `build.sh` unit tests (`test_build_sh.py` with `DOCGEN_TEST_TMPDIR` outside the kit): 9 passed.
- Shell syntax (`bash -n build.sh tools/*.sh`): passed (`shellcheck` and network-backed `tests/host/test_build.py` rebuild tests are unavailable in this offline sandbox session; `build.sh`, `build.ps1`, and `Containerfile` were not modified).
