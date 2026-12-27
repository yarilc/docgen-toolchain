# Tasks

## 1. Baseline

- [ ] 1.1 Create branch `align-image-and-openspec-kits-scripts-docs-and-specs` from `main` at `22deccd`, run the checks of design "Check environment" on it, and verify that the results match the "Base `main`" column of design S1-S3 and the known session failures by name.

## 2. Registration hint names every Hull wrapper

- [ ] 2.1 Add the Python assertions: `tests/host/test_build_sh.py`: a `WRAPPERS` constant after `IMAGE_ID`; the hint in `test_builds_and_writes_the_recipe_with_the_built_id`. Run the file and verify that the new assertions fail on the old list.
- [ ] 2.2 Add the PowerShell assertions: `tests/windows/build_ps1_tests.ps1`: `$expectedWrappers` after `$kit`; the hint in 'runs build.sh in the machine and prints one Windows registration command'. Run `tests/windows/build_ps1_tests.ps1` and verify that they fail with "registration hint does not name all seven Hull wrappers".
- [ ] 2.3 Set `WRAPPERS` in `build.sh` (line 28) and `$Wrappers` in `build.ps1` (line 35) to `hull-core, hull-amber, hull-cobalt, hull-jade, hull-opal, hull-quartz or hull-slate`; verify that 2.1 and 2.2 pass, that `bash -n build.sh` passes and that PSScriptAnalyzer 1.25.0 reports 0 findings on `build.ps1` and `tests/windows/build_ps1_tests.ps1`.

## 3. README matches hull-core

- [ ] 3.1 Add the README test: `tests/test_readme.py` (pytest, in the image): `test_windows_section_describes_the_build_in_the_machine` replaces its `podman machine set --import-native-ca` assertion with the three `hull` commands, no `podman machine stop`, `set` or `start` without `hull` in `README.md`, and a help block of `build.ps1` (the text before `#>`) that holds `podman machine set hull --import-native-ca` and not the unnamed form; the new `test_release_section_names_no_mirror_smoke_tests` checks that "Mirror smoke tests" is gone. Run it and verify that it fails on the current `README.md`.
- [ ] 3.2 Edit `README.md` as in the design appendix: the Windows host CA lead-in (lines 199-207) offers host CA trust in `--hull-install` / `--hull-setup` first and names `hull` in the three manual commands; the "Mirror smoke tests are manual checks outside this gate." sentence (line 672) is removed, and the rest of its paragraph stays. Verify that the README assertions of 3.1 pass, while its `build.ps1` help assertions still fail until 3.3, and that the Markdown check reports no broken link, anchor or table row in `README.md`.
- [ ] 3.3 Edit the help of `build.ps1` as in the design appendix, so that it offers host CA trust in `--hull-setup` and names `podman machine set hull --import-native-ca`; verify that the whole test of 3.1 passes and that PSScriptAnalyzer still reports 0 findings.

## 4. Repository hygiene

- [ ] 4.1 Run `git rm --cached` on the six `.claude/skills/openspec-*` links (`apply-change`, `archive-change`, `explore`, `propose`, `sync-specs`, `update-change`) and keep `.gitignore` unchanged; verify that `git ls-files .claude/` prints nothing, that `git check-ignore .claude/skills/openspec-propose` still matches, and that `tests/host/test_build_sh.py` passes in a fresh clone of the branch (19 tests, no `copytree` error).

## 5. Changelog

- [ ] 5.1 Add `### Fixed` under `## [Unreleased]` in `CHANGELOG.md` with the entries of the design appendix; verify that `package_kit.py --check-version` prints `docgen-toolchain 1.1.0`, that `--extract-notes 1.1.0` prints the unchanged `1.1.0` notes, and that `test_release.py` passes.

## 6. Integration checks and validation record

- [ ] 6.1 Run every check of design "Check environment" on the branch; verify the "Spike (all edits)" column of design S1-S3: the known session failures are the same names as in 1.1, and no other test fails.
- [ ] 6.2 Run `package_kit.py --check-version`, `--check-tag v1.1.0`, `--extract-notes 1.1.0` and `--tag v1.1.0 --output-dir <scratch>`, then `sha256sum -c SHA256SUMS` in the output directory; verify both archives pass and hold 27 files.
- [ ] 6.3 Run `ruff check --no-cache image tests tools` and `ruff format --check --no-cache image tests tools` in `localhost/docgen:1.1.0`; verify the same 8 findings and the same 3 files as on `main` (design S4).
- [ ] 6.4 Verify the scope: `git diff --exit-code main -- VERSION Containerfile tools/machine_lease.py .github/ release.json release-smoke.json` exits 0, and `git diff --stat main` lists only the files of `proposal.md` "Impact" and this change directory.
- [ ] 6.5 Run `git diff --check main`, a CRLF and BOM check on `git diff --name-only main`, the Markdown check on `README.md`, `CHANGELOG.md`, `AGENTS.md` and `docs/validation.md`, `python3 -I <workspace>/hull-core/tools/legacy-names.py <kit>`, and `python3 -I tools/update-check.py inventory --repo docgen-toolchain` from hull-core; verify that each reports no finding.
- [ ] 6.6 Run `openspec validate align-image-and-openspec-kits-scripts-docs-and-specs --strict`, `openspec validate --all --strict`, and on a copy of `openspec/` `openspec archive align-image-and-openspec-kits-scripts-docs-and-specs --yes` followed by `openspec validate --all --strict`; verify 0 errors and 0 warnings each time.
- [ ] 6.7 Add a validation record for this change to `docs/validation.md` (design D8) with the environment, the changes, every check of this group and of groups 1-5 with its result, the unavailable checks of design "Check environment" with their reasons, and the follow-up. Verify that it names no workstation path and no AI model, and that the Markdown check passes.
- [ ] 6.8 Before each commit run `python3 -I .github/scripts/privacy.py staged`, and before handing over run `python3 -I .github/scripts/privacy.py check --ref align-image-and-openspec-kits-scripts-docs-and-specs`; verify that both pass.

## Requirement coverage

- "Registration hint names every Hull wrapper": tasks 2.1-2.3.
- "Operators install the kit from verified releases": existing README sections; 3.2 and the MODIFIED requirements keep smoke tests that need a clone out of the operator steps; 6.1.
- "A kit outside a subdirectory stops with relocation guidance": existing behavior and host tests; 6.1.
- "Windows recipes are published read-only": existing behavior (design D5); Windows run unavailable, recorded in 6.7.
- "Windows host CA commands name the hull machine": tasks 3.1-3.3.
- "Operator documentation" (modified): tasks 3.2 and 6.6.
- "Release risks and smoke tests" (modified): tasks 3.2 and 6.6.

## Workflow follow-up

- Merge the branch locally into `main`; push only when the user asks, then confirm hosted CI `verify` on `x86_64`.
- Archive the change after review, and verify `openspec validate --all --strict` on the archived result.
