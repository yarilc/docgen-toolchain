# Proposal

## Why

The audit of the image and OpenSpec kits against hull-core found operator-facing drift in this kit. The registration hint of `build.sh` and `build.ps1` omits `hull-opal` and lists the wrappers in another order than `README.md`. The Windows host CA commands in `README.md` (lines 204-206) and in the help of `build.ps1` (lines 10-12) act on the default Podman machine instead of `hull`. `README.md` line 672 mentions mirror smoke tests, which this kit does not have. The repository tracks six `.claude/skills/openspec-*` links into an untracked `.agents/` directory; they dangle in every other checkout. The spec still names a `hull-ref-1+` wrapper and lacks requirements that hull-core sets for every kit. Fixing this before the next patch release keeps the kit's text in line with the wrappers that `1.1.0` operators run.

## What Changes

- `build.sh` (`WRAPPERS`, line 28) and `build.ps1` (`$Wrappers`, line 35) name `hull-core, hull-amber, hull-cobalt, hull-jade, hull-opal, hull-quartz or hull-slate`, the order of `README.md`, instead of `hull-core, hull-amber, hull-jade, hull-slate, hull-quartz or hull-cobalt`. Python and PowerShell host tests check the printed hint of each script.
- `README.md`:
  - the Windows host CA lead-in (lines 199-207) offers host CA trust in `--hull-install` / `--hull-setup` first and names `hull` in the three manual commands;
  - the "Mirror smoke tests are manual checks outside this gate." sentence (line 672) is removed, and the rest of its paragraph stays.
- The help of `build.ps1` offers host CA trust in `--hull-setup` first and names `hull` in `podman machine set hull --import-native-ca`.
- The six tracked `.claude/skills/openspec-*` links leave the index, so `git ls-files .claude/` is empty; `.gitignore` keeps ignoring `.claude` and `.agents`.
- `CHANGELOG.md`: a `### Fixed` list under `## [Unreleased]`.
- `docs/validation.md`: a new record of this change.
- Spec: "Registration hint names every Hull wrapper", "Operators install the kit from verified releases", "A kit outside a subdirectory stops with relocation guidance", "Windows recipes are published read-only", "Windows host CA commands name the hull machine" are added; "Operator documentation", "Release risks and smoke tests" are modified.
- Nothing changes in `VERSION` (`1.1.0`), the `## [1.1.0]` and earlier sections of `CHANGELOG.md`, `Containerfile`, `tools/machine_lease.py`, `.github/`, `release.json` and `release-smoke.json`. The image, recipe and archive contents stay the same apart from the corrected text.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `operator-kit`: adds "Registration hint names every Hull wrapper", "Operators install the kit from verified releases", "A kit outside a subdirectory stops with relocation guidance", "Windows recipes are published read-only", "Windows host CA commands name the hull machine". "Operator documentation" drops `hull-ref-1+` from the text and from the macOS scenario. "Release risks and smoke tests" states that these smoke tests use only the extracted release archive, the registered image and the wrappers, run from `~/kits/` or `C:\Kits\` or in a session.

## Impact

- Files: `build.sh`, `build.ps1`, `README.md`, `CHANGELOG.md`, `docs/validation.md`, `tests/host/test_build_sh.py`, `tests/test_readme.py`, `tests/windows/build_ps1_tests.ps1`, and the removal of the six `.claude/skills/openspec-*` links from the index.
- Operators: the printed hint and `README.md` name every wrapper and the `hull` machine, and the recovery after a Podman Machine recreation matches what hull-core does. Registered toolchains need no action.
- Maintainers: the host tests fail when a script's wrapper list or the corrected README text drifts.
- No change to dependencies, pinned inputs, the release workflow or the kit version.
