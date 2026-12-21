# Validation record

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
