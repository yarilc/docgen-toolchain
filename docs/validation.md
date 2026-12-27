# Validation record

## align-image-and-openspec-kits-scripts-docs-and-specs (2026-12-27)

### Environment

- Linux `aarch64`, Python 3.11.2, OpenSpec 2.4.1, rootless Podman without network for the test containers.
- Host unit tests ran in a fresh private `0700` directory under the workspace `.scratch/<topic>/`, with `TMPDIR`, `HULL_TEST_TMPDIR`, `DOCGEN_TEST_TMPDIR`, `HULL_REFERENCE_DIR=<workspace>/hull-core` and `HULL_REFERENCE_CHECKOUT=<workspace>/hull-core`.
- PowerShell tests ran offline in `localhost/docgen:1.1.0` as a non-root user, with PowerShell 7.6.11 copied from `localhost/powershell:1.1.0` into a private scratch directory mounted read-only, and `HOME` and `TMPDIR` on a private tmpfs. Image tests and Ruff ran offline in `localhost/docgen:1.1.0`; PSScriptAnalyzer 1.25.0 ran through `hull-core/tools/powershell.sh`.

### Changes

- `build.sh` and `build.ps1`: the wrapper list names the seven wrappers in README order.
- `README.md`: the Windows CA lead-in offers host CA trust first and names `hull` in the manual commands; the mirror-smoke sentence was removed.
- `build.ps1`: comment-based help offers host CA trust in `--hull-setup` and names `podman machine set hull --import-native-ca`.
- Tracked skill links: removed the six tracked `openspec-*` skill symlinks from the index only with `git rm --cached`; `.gitignore` is unchanged and the maintainer checkout keeps the ignored links.
- `tests/host/test_build_sh.py`, `tests/windows/build_ps1_tests.ps1` and `tests/test_readme.py`: wrapper-list, README and help assertions.
- `CHANGELOG.md`: four `### Fixed` entries under `## [Unreleased]`.
- `docs/validation.md`: this record.

### Verification

| Check | Result |
| --- | --- |
| Task 1.1 baseline on `main` | Live checkout (workspace `.agents` resolves the links): `tests/host/test_build_sh.py` `Ran 19 tests`, `OK`; `test_machine_lease.py` `20` OK; `test_release.py` `1` OK; `test_reference_copy.py` `2` OK; PowerShell `17` cases ok, `all build.ps1 tests passed`; image pytest `75 passed, 2 skipped`; Ruff check `8` findings, Ruff format `3` files. Fresh clone of `main` without `.agents`: `Ran 19 tests`, `FAILED (errors=5)` in the five known dangling-link cases (`test_kit_in_the_home_directory_without_tests_is_refused`, both subtests of `test_printed_command_passes_the_wrappers_location_check`, `test_registration_enters_tests_for_a_kit_cloned_in_the_home_directory`, `test_registration_enters_the_kit`). |
| Task 2.1 red: wrapper-list Python assertions | `tests/host/test_build_sh.py`: `Ran 19 tests`, `FAILED (failures=1)`; `test_builds_and_writes_the_recipe_with_the_built_id` failed on the old list. |
| Task 2.2 red: wrapper-list PowerShell assertions | Docgen PowerShell suite: `1` failure, `runs build.sh in the machine and prints one Windows registration command` failed with `registration hint does not name all seven Hull wrappers`. |
| Task 2.3 green: wrapper list in both scripts | `tests/host/test_build_sh.py`: `Ran 19 tests`, `OK`; PowerShell `17` cases ok, `all build.ps1 tests passed`; `grep -c hull-opal` reported 1 in each script; `bash -n build.sh` exit 0; PSScriptAnalyzer 1.25.0 exit 0 with 0 findings. |
| Task 3.1 red: README and help assertions | `tests/test_readme.py`: `2 failed, 14 passed`; `test_windows_section_describes_the_build_in_the_machine` and the new `test_release_section_names_no_mirror_smoke_tests` failed. |
| Task 3.2 green: README edits | `tests/test_readme.py`: `1 failed, 15 passed`; only the `build.ps1` help assertion of `test_windows_section_describes_the_build_in_the_machine` failed; Markdown check on `README.md`: `checked 1 files; problems 0`. |
| Task 3.3 green: `build.ps1` help | `tests/test_readme.py`: `16 passed`; PSScriptAnalyzer 1.25.0 exit 0 with 0 findings. |
| Task 4.1: index-only removal and fresh clone | `git rm --cached` removed the six tracked `openspec-*` skill symlinks; listing the tracked skill directory printed nothing; `git check-ignore` matched the repository ignore rule for the skill directory; `git diff -- .gitignore` exit 0. Fresh clone of implementation commit `eb9242ebf3be1c229f4cf792c53765a7bb2c0384` (no skill links and no local agents directory): `tests/host/test_build_sh.py` `Ran 19 tests`, `OK`, no `copytree` error; temp directory empty. |
| Task 5.1: changelog and release metadata | `package_kit.py --check-version` printed `docgen-toolchain 1.1.0`; `--extract-notes 1.1.0` matched the unchanged `1.1.0` notes; `test_release.py`: `Ran 1 test`, `OK`; `git diff main -- CHANGELOG.md` adds only the `### Fixed` entries between `## [Unreleased]` and `## [1.1.0]`. |
| Task 6.1: full checks on the branch | Host suite: `tests/host/test_build_sh.py` `Ran 19 tests`, `OK`; `test_machine_lease.py` `20` OK; `test_release.py` `1` OK; `test_reference_copy.py` `2` OK; temp directory empty. Image pytest: `76 passed, 2 skipped`; PowerShell: `17` cases ok, `all build.ps1 tests passed`; PSScriptAnalyzer 0 findings; `bash -n build.sh` exit 0. |
| Task 6.2: `package_kit.py` checks and dry run | `--check-version` printed `docgen-toolchain 1.1.0`; `--check-tag v1.1.0` printed `docgen-toolchain v1.1.0`; `--extract-notes 1.1.0` matched the unchanged notes; dry run printed `Packaged docgen-toolchain-v1.1.0.tar.gz and docgen-toolchain-v1.1.0.zip (27 files)`; `sha256sum -c SHA256SUMS` reported both `OK`. Dry-run digests: tar `9ceebfff6e14ba0ae276eeb2171724c17d0cc0b906e3159a40af659e5633027c`, zip `a6f016690025d1d245b6bae5f45459126c43f71aef866bef9b7e129ff4d8a2c6`. |
| Task 6.3: Ruff check and format | `ruff check --no-cache image tests tools`: the same 8 findings as `main` (EXE001 `image/lib/uno_worker.py`; RUF015 `tests/host/test_build_sh.py` and `tests/host/test_machine_lease.py`; PLW1510 `tests/host/test_machine_lease.py` twice and `tests/test_reference_copy.py`; I001 `tests/test_reference_copy.py` and `tools/machine_lease.py`). `ruff format --check --no-cache image tests tools`: the same 3 files as `main` (`tests/host/test_build_sh.py`, `tests/host/test_release.py`, `tests/image/test_recipe.py`). |
| Task 6.4: scope | `git diff --exit-code main -- VERSION Containerfile tools/machine_lease.py .github/ release.json release-smoke.json` exited 0; `git diff --stat main` lists only `build.sh`, `build.ps1`, `README.md`, `CHANGELOG.md`, `docs/validation.md`, `tests/host/test_build_sh.py`, `tests/test_readme.py`, `tests/windows/build_ps1_tests.ps1`, the six tracked skill-symlink index deletions and the change directory. |
| Task 6.5: text and inventory checks | `git diff --check main` exit 0; CRLF/BOM scan on changed files reported 0 problems; Markdown check on `README.md`, `CHANGELOG.md`, `AGENTS.md` and `docs/validation.md`: `checked 4 files; problems 0`; `legacy-names.py` exit 0 with no output; `update-check.py inventory --repo docgen-toolchain` exit 0 with empty `Inventory gaps` and `Copies that differ`. |
| Task 6.6: OpenSpec validation and archive simulation | `openspec validate align-image-and-openspec-kits-scripts-docs-and-specs --strict`: valid, exit 0; `openspec validate --all --strict`: `Totals: 4 passed, 0 failed (4 items)`, 0 errors and 0 warnings; scratch archive applied `+ 5 added, ~ 2 modified`; post-archive `openspec validate --all --strict`: `Totals: 3 passed, 0 failed (3 items)`, 0 errors and 0 warnings. |
| Record privacy check | The new validation record contains no workstation path, personal detail or model name; the Markdown check passed on it. |
| Task 6.8: privacy checks | `python3 -I .github/scripts/privacy.py staged` exit 0 before each commit; `python3 -I .github/scripts/privacy.py check --ref refs/heads/align-image-and-openspec-kits-scripts-docs-and-specs` exit 0 on implementation commit `eb9242ebf3be1c229f4cf792c53765a7bb2c0384` and on the final record commit. |

### Unavailable in this session

- **ShellCheck image:** the pinned image `docker.io/koalaman/shellcheck@sha256:f619045892a01fc24fca1f0e496db18fc4f8db6f71bd691d3042ad33bfac6514` is not present in the session engine (`podman image exists` exited 1); `bash -n build.sh` passed instead.
- **markdownlint:** markdownlint is not installed in this session; the relative-link, anchor and GFM table-cell check replaced it and found no problem.
- **Live image builds and Hull session smoke tests:** no live image build or live Hull session with a registered kit is available in this session; the image definition, recipes and smoke scripts were not changed.
- **Windows PowerShell 5.1, the Windows read-only attribute and a Podman Machine recreation:** these checks need a Windows host, Windows PowerShell 5.1 and a recreated Podman Machine on Windows or macOS; the Linux run covers only the non-Windows paths.

### Follow-up

- Merge the branch locally into `main`; push only when the user asks, then confirm hosted CI `verify` on `x86_64`.
- Archive the change after review, and verify `openspec validate --all --strict` on the archived result.
- The pre-existing Ruff check findings (8) and format-check files (3) stay as follow-up work; this change leaves both counts unchanged.

## Kit pin refresh (2026-12-21)

Maintenance update on branch `refresh-kit-pins` (edit commit `cd646da`),
applying the admitted upstream pin refreshes from the family-wide
"Kit update check (2026-12-21)" in `hull-core` `docs/validation.md`.
Removed the four superseded OpenSpec plans
(`openspec/changes/refresh-docgen-ubuntu-base`, `upgrade-docgen-pypdf`,
`upgrade-docgen-ruff`, and `upgrade-docgen-uv`) per `define-two-cycle-process`.

### Environment

- Hull session on Linux `aarch64` (Debian 12 runtime image), Python 3.11.2,
  OpenSpec 2.3.0, and a TCP Podman service with live egress enabled for the
  lockfile regeneration, image build, and self-test.
- PowerShell lint ran offline in `localhost/powershell:1.0.0` (PowerShell
  7.6.11 LTS, PSScriptAnalyzer 1.25.0).
- ShellCheck 0.12.0 ran offline via `hull-core/tools/shellcheck.sh`
  (`docker.io/koalaman/shellcheck@sha256:f619045892a01fc24fca1f0e496db18fc4f8db6f71bd691d3042ad33bfac6514`,
  `linux/amd64` under emulation).

### Admission

Check time: `2026-12-21T16:19Z` (36-hour threshold: `2026-12-20T04:19Z`).

| Input | Previous pin | Releases after the pin (publication time, source) | Excluded (condition, source read) | Decision | Pending (candidate at) |
| --- | --- | --- | --- | --- | --- |
| `docker.io/library/ubuntu:24.04` | `sha256:168a88cc61bd` | `b70dd3c4c010` (12-16T07:04Z, Docker Hub; amd64 `2cdbdced2e49` / arm64 `90aa95dc2dc1`), `541f4bc68ba6` (12-20T19:04Z, Docker Hub) | `541f4bc68ba6`: under 36 hours (resolves to the exact same amd64 `2cdbdced2e49` and arm64 `90aa95dc2dc1` manifests; Ubuntu Noble USNs read through `USN-9888-1`) | admit `sha256:b70dd3c4c01054b2d52f59986b17a9b070612a0a8eee1bc8a8dde885bd120e18` | `541f4bc68ba6` at `2026-12-22T07:04Z` |
| Ubuntu Noble archive snapshot (`snapshot.ubuntu.com`) | `20261211T000000Z` | daily snapshots through `20261221T000000Z` | `20261221T000000Z`: under 36 hours. `20261220T000000Z` verified complete across `noble`, `noble-updates`, `noble-security` on `amd64` and `arm64`, covering USNs through 12-18 (`USN-9887-1` Kerberos, `USN-9886-1` curl, `USN-9884-1` Perl, `USN-9867-1` shadow, `USN-9730-1` glibc, `USN-9755-1` tar, `USN-9793-1` GCC) | admit `20261220T000000Z` | none |
| `ghcr.io/astral-sh/uv` (`tools/lock.sh`) | `0.13.10-python3.12-trixie-slim` (`sha256:a3fdff607889`) | `0.13.11` (12-01T18:57Z) through `0.13.17` (12-16T21:39Z), `0.14.0` (12-17T22:59Z, GitHub `published_at`) | none; full `0.14.0` release notes read — none of the breaking changes affect `tools/lock.sh` (`uv pip compile --generate-hashes`), confirmed by byte-identical lockfile reproduction without `--upgrade` | admit `0.14.0-python3.12-trixie-slim` (`sha256:fd279291e8bc9a27f105c097ecb4827625ef874b142a214bad13304dbeaaab91`) | none |
| `image/requirements.lock` (23 packages) | `pypdf 7.3.1`, `ruff 0.17.7`, 21 others | `pypdf` `7.4.0` (12-14T15:14Z), `7.4.1` (12-17T14:23Z), `7.4.2` (12-19T09:24Z); `ruff` `0.17.8` (12-17T17:08Z); PyPI and GitHub `published_at`. No other locked package has a newer release | none; release notes read (`pypdf` 7.4.0–7.4.2 security/memory limits and ASCII85 fix; `ruff` 0.17.8 bug fixes and preview category changes); OSV reports 0 vulnerabilities across all 23 locked packages | admit `pypdf 7.4.2` and `ruff 0.17.8`; keep the other 21 packages | none |

### Main spec lines updated in place

`openspec/specs/toolchain-image/spec.md`:

- Line 57: `ARG BASE_DIGEST` Ubuntu 24.04 OCI index digest `sha256:168a88cc61bd…` -> `sha256:b70dd3c4c01054b2d52f59986b17a9b070612a0a8eee1bc8a8dde885bd120e18`.

### Verification

Unit tests ran in a `Gemini Hydrogen` subagent from a prepared script with its
own scratch directory and log; the report was verified directly against the
log.

| Check | Result |
| --- | --- |
| `tools/lock.sh` with `uv 0.14.0` (`--upgrade` then without `--upgrade`) | Pass: upgraded only `pypdf` (`7.3.1` -> `7.4.2`) and `ruff` (`0.17.7` -> `0.17.8`); second run without `--upgrade` produced a byte-identical `image/requirements.lock` |
| OSV query across all 23 locked Python packages | Pass: 0 advisories |
| `HULL_REFERENCE_CHECKOUT=<workspace>/hull-core python3 -B -m unittest discover -v -s tests/host -p 'test_*.py'` | Pass: 42 tests, OK (0 skipped) |
| `podman build` (`aarch64`) + `selftest` + manifest/version checks | Pass: 165 Ubuntu packages from `20261220T000000Z`, 23 wheels with `--require-hashes`; `selftest passed (2 s)` (all 10 checks OK); `ruff 0.17.8`, `pypdf 7.4.2`; `/opt/docgen/manifest.json` reports `1.0.0`, `sha256:b70dd3c4c01054b2d52f59986b17a9b070612a0a8eee1bc8a8dde885bd120e18`, `20261220T000000Z` |
| `pytest -v tests/test_readme.py` inside the newly built `docgen` image (`--network=none`) | Pass: 15 passed, 0 failed |
| `hull-core/tools/shellcheck.sh` (ShellCheck 0.12.0, warning level) | Pass: 0 findings |
| PSScriptAnalyzer 1.25.0 (warning/error) on `build.ps1` and `tests/windows/build_ps1_tests.ps1` | Pass: 0 findings |
| `openspec validate --all --strict` | Pass: 3 passed, 0 failed |
| Reproducible packaging dry-run (`package_kit.py` twice + `sha256sum -c` + `cmp SHA256SUMS`), `--check-version`, `--check-tag` | Pass |
| `legacy-names.py`, CRLF check, `git diff --cached --check`, `privacy.py identity`, `privacy.py staged` | Pass |

### Unavailable in this session

- **`tests/windows/build_ps1_tests.ps1` execution:** requires `pwsh` and
  `python3` in the same environment (`localhost/powershell:1.0.0` intentionally
  omits Python); `build.ps1` was unchanged and passed PSScriptAnalyzer 1.25.0.
  Hosted GitHub Actions `verify` runs it on `ubuntu-24.04`.
- **`x86_64` image build/selftest, Windows PowerShell 5.1, and host `--hull-toolchain add`:**
  session is `aarch64` without a Windows host or host wrapper CLI.

### Follow-up

- Merged locally into `main`, awaiting push by the user and confirmation of
  hosted CI `verify` on the pushed commit.
- Pending candidate `ubuntu:24.04` index `541f4bc68ba6` reaches 36 hours at
  `2026-12-22T07:04Z` (its `amd64` and `arm64` manifests are identical to
  `b70dd3c4c010`).
- Candidate `v1.1.0` packaging and operator smokes on `x86_64` and `aarch64`
  when the user starts the next kit release.

## Release v1.1.0 candidate (2026-12-21)

Release candidate preparation on branch `prepare-v1.1.0` (edit commit
`584bd7e`). The previous pin refresh on `main` (`2027bb1ebaa4`) passed hosted
GitHub Actions `ci.yml` (`verify`, run `50848490657`, attempt 1), including
`tests/windows/build_ps1_tests.ps1`.

### Changes

- Bumped `VERSION` from `1.0.0` to `1.1.0`, promoted `## [Unreleased]` in
  `CHANGELOG.md` to `## [1.1.0] - 2026-12-21` with pinned components, and
  updated `README.md` and `tests/windows/build_ps1_tests.ps1` (`docgen-toolchain-v1.1.0`).
- Left `release-smoke.json` unchanged pending operator smoke runs on `x86_64`
  and `aarch64` against the merged candidate commit.

### Verification

Host unit tests and metadata/packaging checks ran in `Gemini Hydrogen`
subagents from prepared scripts with separate scratch directories and logs;
every result was verified directly against its log.

| Check | Result |
| --- | --- |
| `package_kit.py --check-version`, `--check-tag v1.1.0`, `--extract-notes 1.1.0`, `--report-smoke` | Pass (`docgen-toolchain 1.1.0`, `v1.1.0`; `--report-smoke` notes `release-smoke.json` does not yet record `1.1.0`) |
| Reproducible packaging dry-run (`v1.1.0` x2 + `sha256sum -c` + `cmp SHA256SUMS`, 27 files) | Pass |
| Host unit tests (`test_build_sh.py` 19 with `DOCGEN_TEST_TMPDIR`, `test_machine_lease.py` 20, `test_release.py` 1, `test_reference_copy.py` 2) | Pass: 42 tests, OK (0 skipped) |
| `pytest -v tests/test_readme.py` (offline in `localhost/docgen:1.0.0`) | Pass: 15 passed, 0 failed |
| PSScriptAnalyzer 1.25.0 (warning/error) on `build.ps1` and `tests/windows/build_ps1_tests.ps1` | Pass: 0 findings |
| `openspec validate --all --strict`, `legacy-names.py`, CRLF check, `git diff --check`, `privacy.py` | Pass |

### Follow-up

- Merged locally into `main`, awaiting push and hosted CI `verify` (including
  `tests/windows/build_ps1_tests.ps1`) on the candidate commit.
- Operator smoke runs on `x86_64` and `aarch64`
  (`README.md#linux-or-wsl-host-with-a-sandbox-installation` with
  `localhost/docgen:1.1.0` under Hull `v1.2.0`), then record only
  `release-smoke.json`, push, verify CI, and tag `v1.1.0`.
