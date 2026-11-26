# Proposal

## Why

The Windows smoke test of kit 1.0.0 failed. With Podman 6.1.4, `build.ps1`
stops at the start of `podman.exe build`, with exit code 125:

```
Error: creating temp file: open /mnt/c/Work/yarilc-github/docgen-toolchain\podman-build-secret-2786860664: The system cannot find the path specified.
```

The Windows client converts the build context to the machine's path
(`/mnt/c/...`). It then tries to copy the `build-ca` secret into that path
on the Windows side, where the path does not exist. The previous change's
design listed this risk ("`podman.exe` does not forward the build secret to
the machine") and named the fallback: W3, running `build.sh` in the machine
through `podman machine ssh`.

The operator ran W3 by hand on the same machine:
- `build.sh` ran through `podman machine ssh`, on a network with TLS
  inspection, and trusted the machine's CA bundle, imported with
  `podman machine set --import-native-ca`;
- `sandbox-container --container-toolchain add` found the image by its ID and
  registered it.

## What Changes

- `build.ps1` builds by running the kit's `build.sh` in the Podman machine
  through `podman machine ssh`. The build is the same as on Linux, in the
  rootless engine where the sandbox runs. It does not go through a remote
  client, so the CA bundle is never copied into the kit.
- `build.ps1` converts the paths of the kit and the recipe directory from
  drive letters to the machine's mounts (`C:\...` to `/mnt/c/...`). It quotes
  them for the machine's shell and refuses paths that are not on a drive
  letter.
- The build downloads on Windows trust the machine's CA bundle.
  **BREAKING:** `build.ps1` no longer exports the Windows trusted root stores.
  An operator on a network that re-signs TLS runs
  `podman machine set --import-native-ca` once. The README already requires
  that step for pulling the base image.
- **BREAKING:** `build.ps1` loses its `-Connection` parameter. `-Machine`
  chooses the machine, and `build.sh` in the machine refuses root and rootful
  engines.
- `build.sh` gets an option that leaves the recipe path and the registration
  command out of its final message. `build.ps1` prints them with Windows
  paths, so the operator sees one registration command, with the path that
  works from PowerShell.
- README: the Windows section, the Windows smoke test and the maintainer
  notes describe the new build path.
- The kit stays at version 1.0.0: the image contents do not change, and
  1.0.0 has not reached `main`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `operator-kit`:
  - "Windows build in the sandbox's engine": the build runs `build.sh` in
    the machine instead of `podman.exe build` over a connection;
  - "Corporate CA for build downloads" is replaced by "CA bundle for build
    downloads": on Windows, the CA comes from the machine's bundle instead
    of an export of the Windows stores. A modified requirement cannot drop
    its "Temporary export removed" scenario, so the requirement is replaced;
  - "Recipe kept outside the kit": the Windows build prints only the
    command with the Windows path.

## Impact

- Code: `build.ps1` (rewritten build step, no CA export, no connection
  checks); `build.sh` (one option for its final message).
- Tests:
  - `tests/windows/build_ps1_tests.ps1`: a fake `podman.exe` whose
    `machine ssh` runs the command with bash and the real `build.sh`;
  - `tests/host/test_build_sh.py` and `tests/test_readme.py`.
- Docs: `README.md` (Operators: Windows; Release risks and smoke tests:
  Windows Podman machine; Maintainers).
- Unchanged: the image, the `Containerfile`, the recipe, the sandbox, and the
  Linux operator flow.
