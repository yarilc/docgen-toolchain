# Tasks

Work on the branch `align-lease-kits-docs-and-specs`. The same unit changes `al2023-systemd-toolchain` and `powershell-toolchain` through their own changes of this name. Leave these alone:

- `VERSION` (`1.1.0`);
- the `kit-ref-9` copies (`.github/scripts/package_kit.py`, `.github/scripts/privacy.py`, `.github/workflows/ci.yml`, `.github/workflows/release.yml`, `tests/test_reference_copy.py`);
- `AGENTS.md`, `CLAUDE.md`, `Containerfile`, `image/` and `release-smoke.json`.

Run tests with the environment of design D7. Line numbers name passages on `main` at `9144947`; find each passage by its text.

## 1. Baseline

- [x] 1.1 On `main`, with the environment of design D7, run:
  - `python3 -m unittest discover -s tests/host -v`;
  - the CI `unit` list;
  - `make test` and the Ruff checks of `make lint`, where the image is present;
  - `tests/windows/build_ps1_tests.ps1`.

  Record each result. Run the packaging dry run into a private directory, and record its file list. Verify that `python3 -I ../hull/tools/update-check.py inventory` exits 0 with empty "Inventory gaps" and "Copies that differ".

## 2. Shared helper, spec wording and comments

- [x] 2.1 Replace lines 7-9 and 20-22 of `tools/machine_lease.py` with the text of design D1, and nothing else. Verify:
  - `git diff main -- tools/machine_lease.py` changes only docstring lines;
  - `ruff check` and `ruff format --check` on `tools/` report nothing;
  - `python3 -B -m unittest discover -s tests/host -p test_machine_lease.py -v` passes.
- [x] 2.2 Change the comments at `build.sh:174` and `build.ps1:117` as design D2 says. Verify that `bash -n build.sh` exits 0, that PSScriptAnalyzer at warning level reports nothing for `build.ps1`, and that `grep -n "hull-core docs" build.sh build.ps1` prints nothing.

## 3. Host test temporary directory

- [x] 3.1 Make the edits of design D5 in `tests/host/test_build_sh.py` and `tests/host/test_machine_lease.py`. Verify that, with only `HULL_TEST_TMPDIR` set to a private directory, both modules pass and create their temporary directories below it. Verify that `DOCGEN_TEST_TMPDIR` still takes precedence when both are set, and that `ruff check` and `ruff format --check` on `tests/` report nothing.

## 4. README and release payload

- [x] 4.1 Make the `README.md` edits of design D3. Verify:
  - `tests/test_readme.py` passes in the image (`make test`, or pytest on that file in the image);
  - `grep -n "Desktop" README.md` prints nothing (the phrase can wrap across lines);
  - the macOS section names no `--hull-install`;
  - the README names `--no-register-hint`, `HULL_REFERENCE_CHECKOUT` and `HULL_TEST_TMPDIR`;
  - the maintainer note on temporary directories gives `DOCGEN_TEST_TMPDIR`, or else `HULL_TEST_TMPDIR`, for the Python host tests of `build.sh` and `tools/machine_lease.py`. It gives `DOCGEN_TEST_TMPDIR` alone for `tests/windows/build_ps1_tests.ps1`. This matches line 23 of that script and the `CHANGELOG.md` bullet of design D6, which names only the two Python modules;
  - `git diff --check main` reports nothing;
  - a Markdown check of `README.md` (relative links, anchors, GFM table rows) reports no problem.
- [x] 4.2 Add `"exclude": ["Makefile", "ruff.toml"]` to `release.json` (design D4). Verify that `python3 -I -B .github/scripts/package_kit.py --check-version` passes. Verify that the packaging dry run lists exactly the baseline files of task 1.1 without `Makefile` and `ruff.toml`, still holds `tools/machine_lease.py`, and that `sha256sum -c SHA256SUMS` reports `OK`.

## 5. Records

- [x] 5.1 Add the `### Changed` and `### Fixed` bullets of design D6 under `## [Unreleased]` in `CHANGELOG.md`. Verify that `package_kit.py --check-version` prints `docgen-toolchain 1.1.0`, that `--extract-notes 1.1.0` prints the unchanged `1.1.0` notes, and that `git diff main -- CHANGELOG.md` touches only `## [Unreleased]`.
- [x] 5.2 Restructure `docs/validation.md` as design D6 says: sections 2 to 5 now, and section 1 in task 6.4. Take the publication facts from `hull`'s `docs/validation/archive/hull-core.md`, section "Kit release v1.1.0 (2026-12-21)". Take the `kit-ref-9` facts from `git show --stat 556bb08` and the merge `9144947`. Verify that the `## ` headings run newest first, that no history line of the older sections is lost, and that the Markdown check passes.

## 6. Integration

- [x] 6.1 Run every suite of task 1.1 again. Verify the same results as the baseline, plus the passing tests of group 3, and that the temporary directory is empty afterwards.
- [x] 6.2 Run `bash ../hull/tools/shellcheck.sh .` and `bash ../hull/tools/powershell.sh .` where their pinned images are present. Verify 0 findings, or record the check as unavailable with the reason and run `bash -n build.sh tools/*.sh` instead.
- [x] 6.3 Run these checks, and verify that each exits 0:
  - `python3 -I -B .github/scripts/package_kit.py --check-tag "v$(cat VERSION)"`;
  - `python3 -I ../hull/tools/legacy-names.py .`, which prints nothing;
  - `python3 -I ../hull/tools/parity.py check block` (from `hull`), which reports this kit aligned;
  - `python3 -I ../hull/tools/update-check.py inventory`, with empty "Inventory gaps" and "Copies that differ";
  - `git diff --check main`;
  - `openspec validate align-lease-kits-docs-and-specs --strict` and `openspec validate --all --strict`, with 0 errors and 0 warnings;
  - `git diff --exit-code main -- VERSION .github/ tests/test_reference_copy.py AGENTS.md CLAUDE.md Containerfile image/ release-smoke.json`.
- [x] 6.4 Run `cmp` and `sha256sum` on `tools/machine_lease.py` of this kit, `../al2023-systemd-toolchain` and `../powershell-toolchain`, each on its unit branch. Verify that the three files are identical. Then write section 1 of `docs/validation.md` (design D6): every check of groups 1 to 6 with its result, the packaging file lists before and after, the helper digest, and each unavailable check with its reason. Write no workstation path, personal detail or model name. When a later fix reopens an earlier task, as the README note of task 4.1 did, update section 1 so that it records the fix and the checks run again for it. Run the privacy checks of task 6.5 for the new commit.
- [x] 6.5 Before each commit, run `python3 -I -B .github/scripts/privacy.py staged`. After the last commit, run `python3 -I .github/scripts/privacy.py check --ref HEAD`. Verify that both exit 0, and record the results.

## Workflow follow-up

- The verifier checks the branch. The archiver syncs the delta into `openspec/specs/`, archives the change and merges with `--no-ff` locally. Nothing is pushed until the user asks; hosted CI then runs the `x86_64` cases.
- Checks that need a Windows host with Windows PowerShell 5.1, a live build in a Podman Machine on macOS or Windows, or Microsoft Word run after closure. The next release's smoke tests also confirm the archive without `Makefile` and `ruff.toml`.
