# Design

## Context

See `proposal.md` for the motivation. This change is one of three of the same name, in `al2023-systemd-toolchain`, `docgen-toolchain` and `powershell-toolchain`, which together carry out one unit. Every finding was checked against `main` at `9144947`. The line numbers below are those of that commit; the implementer finds each passage by its text.

| Finding | Evidence |
| --- | --- |
| Shared lease helper | `tools/machine_lease.py` is byte-identical in the three kits (`cmp`). Its docstring, lines 7-9, says "which hull-core documents for host tools in docs/macos.md". Lines 20-22 name two kits. The section lives in `hull`'s `docs/templates/macos.md.tmpl`, line 53 |
| Spec | `openspec/specs/operator-kit/spec.md:206`: "as hull-core documents it for host tools" |
| Comments | `build.sh:174` and `build.ps1:117` name `hull-core docs/macos.md` and `docs/windows.md` |
| `--hull-install` on macOS | `README.md:281` (prerequisites) and `327` (recreation note). `--hull-install` exists only in `hull`'s Windows shim |
| Podman Desktop | `README.md:88-89` and `184-185`. `hull`'s macOS guide recommends Homebrew `podman` (`docs/templates/macos.md.tmpl:9-13`); the Windows guide needs `podman.exe` and WSL (`windows.md.tmpl:9`) |
| macOS CA advice | `README.md:289-291`. Setup applies `--import-native-ca` when the operator opts into host CA trust (`macos.md.tmpl:22`, `99`) |
| Lock platforms | `README.md:579` pins "every wheel (`x86_64`, `aarch64`, and pure-Python)". `README.md:595-596` says that `tools/lock.sh` resolves for x86_64 only. `tools/lock.sh:16` sets `PLATFORM=x86_64-manylinux_2_39`, and lines 51-56 run `uv pip compile --generate-hashes --python-version 3.12 --python-platform "$PLATFORM"`, which records the hashes of every published file of each resolved version: the lock holds 657 hashes for 23 distributions. The `aarch64` build of the pin refresh installed all 23 wheels from it with `--require-hashes` (`docs/validation.md:104`) |
| Undocumented options | `--no-register-hint` (`build.sh:17-20`, `47`) is passed inside the machine by `build.ps1` and the macOS delegation (`build.sh:167`). `tests/test_readme.py:30` lists it among the script's options, but the README never names it. `HULL_REFERENCE_CHECKOUT` (`Makefile:7-11`, `tests/host/test_build_sh.py:428`, `tests/host/test_machine_lease.py:5`, `379`) is likewise unnamed |
| Archive payload | `package_kit.py` packages the tracked files minus `tests/`, `openspec/`, `.github/`, `tools/` and `.claude/`, then adds `release.json`'s `include` and drops its `exclude`. `Makefile` and `ruff.toml` therefore ship. The `Makefile` targets `test`, `test-host`, `test-windows`, `lint` and `lock` need `tests/` or `tools/`, and `ruff.toml` configures only those lints. No spec requirement, test or operator step uses either file from an archive. `check_build_references` refuses only files that the build scripts name, and neither script names them |
| `test_readme.py` outside `unit` | `release.json`'s `unit` list is what CI runs with `python3 -m unittest` on the host (`ci.yml:90-103`). `tests/test_readme.py` imports `pytest`, and `make test` runs it in the image, which ships pytest |
| Test temporary directory | `tests/host/test_build_sh.py:193` and `tests/host/test_machine_lease.py:102` read only `DOCGEN_TEST_TMPDIR`. The sibling kits accept `HULL_TEST_TMPDIR` too (`al2023-systemd-toolchain/tests/test_machine_lease.py:108`). `tests/windows/build_ps1_tests.ps1:23` also reads only `DOCGEN_TEST_TMPDIR` |
| Release status | `docs/validation.md:131-168`, "Release v1.1.0 candidate (2026-12-21)", ends awaiting push, smoke runs and tag. `hull`'s `docs/validation/archive/hull-core.md`, section "Kit release v1.1.0 (2026-12-21)", records the publication: candidate `2bd504a7f0c1`, tagged commit `1cb105c077bb`, CI run `50903442178`, release run `50904313328`, 27 files |
| Section order | "Kit pin refresh (2026-12-21)" comes before the later candidate section |
| `kit-ref-9` | `556bb08` (merged in `9144947`, 2026-12-30) adopted `kit-ref-9`. Neither `docs/validation.md` nor `CHANGELOG.md` records it, nor `kit-ref-7` (`e2e329d`) and `kit-ref-8` (`fe5d26c`) |
| Inventory | `python3 -I ../hull/tools/update-check.py inventory` exits 0 with empty "Inventory gaps" and "Copies that differ" |

## Goals / Non-Goals

**Goals:**

- Keep `tools/machine_lease.py` byte-identical across the three kits, with a docstring that names `hull` and all three kits.
- Make the README, comments, spec, release payload and records match `hull` and the kit's own scripts.
- Keep every current check green.

**Non-Goals:**

- Changing build behavior, the image, the lock or any pin.
- Bumping `VERSION`, or editing the `kit-ref-9` copies, `AGENTS.md` or `CLAUDE.md`.
- Moving `tests/test_readme.py` to `unittest` or into the `unit` list.
- Renaming `HULL_CORE_MACOS_MACHINE`, `HULL_CORE_WINDOWS_MACHINE` or the `hull-core` wrapper: they are current names.

## Decisions

### D1. One docstring for the shared helper

Lines 7-9 and 20-22 of `tools/machine_lease.py` become the following, in all three kits:

```text
it when the last session ends. A host tool that needs the machine outside a
session joins the same lease, which hull documents for host tools in the
"Machine lease for host tools" section of docs/templates/macos.md.tmpl, the
docs/macos.md of every product:
```

```text
library. The al2023-systemd-toolchain, docgen-toolchain and powershell-toolchain
kits carry the same file.
```

Every line stays under 120 characters, and the code is untouched, so `ruff check` and `ruff format --check` see no new finding.

### D2. Comments name current files

- **`build.sh:174`:** "(hull docs/templates/macos.md.tmpl, "Machine lease for host tools")".
- **`build.ps1:117`:** "(hull docs/templates/windows.md.tmpl, "Machine lease for host tools")".

### D3. README

- **Platform leads:**
  - Linux: "On Apple Silicon macOS, where the sandbox runs in the `hull` Podman Machine of Homebrew `podman`, follow …"; then "If you run the sandbox from Windows PowerShell, with `podman.exe` and its WSL-backed `hull` Podman machine, follow …".
  - Windows: "when the sandbox runs in the WSL-backed `hull` Podman machine of `podman.exe`".
- **macOS:**
  - The prerequisites read "that a hull wrapper's `--hull-setup` creates".
  - The CA advice reads "enable host CA trust in `--hull-setup`, which imports the macOS CAs into `hull`, or pass `--ca-bundle` on a shared path".
  - The recreation note reads "Rerun `--hull-setup`".
- **Linux build options:** after the `--recipe-dir` sentence, one sentence says that `--no-register-hint` leaves out the recipe path and the registration command, and that `build.ps1` and the macOS build pass it inside the machine.
- **Lock** ("What pins the image" and "Regenerating the lock"): `tools/lock.sh` resolves the versions for CPython 3.12 on `x86_64-manylinux_2_39`. With `--generate-hashes`, uv records the hash of every published file of each resolved version, so the lock also covers the `aarch64` and pure-Python wheels that the `aarch64` build installs. The `Containerfile` installs with `pip install --require-hashes --only-binary=:all: --no-deps` (line 59). A distribution whose resolved version has no `aarch64` wheel would therefore make the `aarch64` build fail at install, and could never fall back to an unhashed file or a source build.
- **Maintainers section:**
  - The Python host tests of `build.sh` and `tools/machine_lease.py` (`tests/host/test_build_sh.py` and `tests/host/test_machine_lease.py`) read `DOCGEN_TEST_TMPDIR`, or else `HULL_TEST_TMPDIR`.
  - The `build.ps1` tests (`tests/windows/build_ps1_tests.ps1`) read `DOCGEN_TEST_TMPDIR` only, as design D5 leaves them.
  - `HULL_REFERENCE_CHECKOUT`, set for `make test` or for `tests/host`, names a `hull` checkout whose `validate_recipe` checks the generated recipe, and whose macOS machine code the lease tests compare with.
  - `tests/test_readme.py` uses pytest and runs with `make test` in the image. It is therefore not in `release.json`'s `unit` list, which CI runs with `unittest` on the host.
- **Releases lead:** "tests, planning files, CI configuration and the maintainer files `Makefile` and `ruff.toml` stay in the repository".

`tests/test_readme.py` checks the sections by heading and by fixed strings. No heading changes, and every string it checks stays.

### D4. The release archive leaves out maintainer files

`release.json` gains `"exclude": ["Makefile", "ruff.toml"]`. This fits the operator-kit spec, whose operator sections use only archive files and never `make`, and the packager, which supports `exclude`. A packaging dry run on the branch must list neither file, and must keep `tools/machine_lease.py` (the `include`).

Alternative, rejected: keep them for `make image`. That target only runs `./build.sh`, which the README tells operators to run directly.

### D5. Host tests accept HULL_TEST_TMPDIR

- **`tests/host/test_build_sh.py`:** `mkdtemp` uses `DOCGEN_TEST_TMPDIR`, else `HULL_TEST_TMPDIR`, else the default.
- **`tests/host/test_machine_lease.py`:** the candidate list starts with the same two variables, in that order.
- **Docstrings and skip messages:** they name both variables.
- **`tests/windows/build_ps1_tests.ps1`:** unchanged. It keeps reading only `DOCGEN_TEST_TMPDIR` (line 23), so the README names that variable alone for it.

### D6. Records and changelog

The record and the changelog are the same in the three kits.

`docs/validation.md` runs newest first:

1. `## align-lease-kits-docs-and-specs (<date>)`: this change's checks.
2. `## kit-ref-9 adoption and hull rename (2026-12-30)`. It names `556bb08` and its merge `9144947`, with the files of `git show --stat`. It notes that `kit-ref-7` and `kit-ref-8` came before it, that `hull`'s shared memory records the kits pushed at `kit-ref-9`, and that this repository holds no check results of that adoption.
3. `## align-image-and-openspec-kits-scripts-docs-and-specs (2026-12-27)`: its follow-up says that the branch was merged, archived and pushed with `kit-ref-9`.
4. `## Release v1.1.0 (2026-12-21)`: the former candidate section, moved above the pin refresh, with a `### Publication` list from the `hull` record and a closed follow-up.
5. `## Kit pin refresh (2026-12-21)`: its follow-up says that the refresh shipped in `v1.1.0`.

No document links to these headings.

`CHANGELOG.md` keeps `## [1.1.0]` as it is. Under `## [Unreleased]` it gets two kinds of bullets:

- `### Changed`: the shared release files moved from `kit-ref-6` to `kit-ref-9`, and the release archive no longer holds `Makefile` and `ruff.toml`.
- `### Fixed`: the bullets of this change.

### D7. Test environment

Run the host suites as follows:

- set `TMPDIR`, `HULL_TEST_TMPDIR` and `DOCGEN_TEST_TMPDIR` to a new private `0700` directory under the workspace `.scratch/<topic>/`;
- set `HULL_REFERENCE_CHECKOUT` to the absolute path of the sibling `hull` checkout;
- run `python3 -m unittest discover -s tests/host -v`;
- run the CI `unit` list from `package_kit.py --unit-tests`, each file from its own directory, as CI does.

Other suites, as the record of 2026-12-27 ran them:

- `make test` and the Ruff checks of `make lint` run offline in the built image `localhost/docgen:1.1.0`. Without the image, record them as unavailable.
- `tests/windows/build_ps1_tests.ps1` runs with PowerShell 7.6.11 from `localhost/powershell:1.1.0`.
- PSScriptAnalyzer runs through `bash ../hull/tools/powershell.sh .`.

## Risks / Trade-offs

- [The helper drifts between the kits] → The three changes use the text of D1. The last task of each runs `cmp` and `sha256sum` across the three copies.
- [An operator relied on `make image` from an archive] → The README never told operators to use `make`; `./build.sh` does the same thing. The changelog names the exclusion.
- [A README edit drops a string that `tests/test_readme.py` needs] → Run it with `make test`, or with pytest in the image, after the edits.
- [The inventory reports a gap] → Run `update-check.py inventory` after the edits. It must exit 0 with empty gap and copy lists.
