# Design

## Context

`docgen-toolchain` already supports building on Linux (`build.sh`) and on Windows via a Podman machine (`build.ps1`), and `tests/test_readme.py` enforces exact structural alignment between `README.md` and both build scripts. See [proposal.md](proposal.md) for motivation and [specs/operator-kit/spec.md](specs/operator-kit/spec.md) for the updated documentation requirements.

Operators running tests on WSL2 fall into two distinct topologies that `sandbox-container` supports:
1. A **standalone WSL2 Linux distribution** (for example Ubuntu in WSL2) with its own rootless Podman engine and Linux sandbox wrapper.
2. **Windows PowerShell with Podman Desktop's WSL-backed Podman machine** (`podman-machine-default`), which uses `build.ps1` and the Windows sandbox wrapper.

Today `README.md` uses the heading `### Linux` and mentions WSL only inside `### Windows`, making it unclear which path a standalone WSL2 operator should follow and leaving WSL2 filesystem caveats undocumented.

## Goals / Non-Goals

**Goals:**
- Make standalone WSL2 Linux distribution instructions explicit in the operator and smoke-test sections of `README.md`.
- Clearly separate the standalone WSL2 Linux workflow (`build.sh` inside the WSL2 distro) from the Windows PowerShell + Podman machine workflow (`build.ps1`).
- Document WSL2 filesystem guidance (`~/` native Linux storage vs `/mnt/c` `drvfs`) for cloning the kit, storing recipes, and running smoke/maintainer tests.
- Keep `tests/test_readme.py` passing and aligned with the updated headings and wording.

**Non-Goals:**
- Changing `build.sh`, `build.ps1`, `Containerfile`, `Makefile`, or any runtime behavior in the image.
- Supporting invoking a Windows Podman Desktop engine remotely from inside a standalone WSL2 Linux distribution (already refused by `build.sh` via its remote-engine checks).

## Decisions

1. **Heading structure: rename `### Linux` to `### Linux and WSL` and the smoke-test subsection to `### Linux or WSL host with a sandbox installation`.**
   - *Rationale*: Putting WSL directly in the headings makes the standalone WSL2 path immediately discoverable without duplicating the entire Linux section.
   - *Alternative considered*: Adding a third top-level operator section `### WSL`. Rejected because the commands (`./build.sh`, `--container-toolchain add`, `make test`, `make test-host`, `make lint`) are identical to native Linux; duplicating them would create drift.
   - *Coupling*: `tests/test_readme.py` slices `README.md` by exact heading strings (`"### Linux\n"`, `"Linux host with a sandbox installation"`), so updating `tests/test_readme.py` is part of the same change. Also update the header comment in `build.sh` if needed only if it references the heading; keeping `build.sh` untouched is fine unless the comment would mislead.

2. **Explicit WSL2 guidance inside `### Linux and WSL` and `## Maintainers`.**
   - State upfront that `### Linux and WSL` applies to native Linux hosts and standalone WSL2 Linux distributions with rootless Podman and a Linux sandbox wrapper installed, whereas Windows PowerShell + Podman Desktop's WSL provider uses `### Windows`.
   - Advise WSL2 operators to clone the kit, keep recipes (`~/.config/docgen-toolchain`), and run test workspaces on the native WSL2 Linux filesystem (`~/...`) rather than under `/mnt/c` (`drvfs`), explaining why: `drvfs` is slow, ignores Unix permission bits, and risks CRLF conversion from Windows editors/Git.
   - Clarify under `## Maintainers` that `make image`, `make test`, `make test-host`, and `make lint` run the same way on native Linux and standalone WSL2 (noting `DOCGEN_TEST_TMPDIR` when the temporary directory is mounted `noexec`, as in sandbox sessions).

3. **Smoke-test coverage in `## Release risks and smoke tests`.**
   - Update the Linux smoke-test subsection so it explicitly covers native Linux and standalone WSL2 Linux distributions, keeping the exact risk, command sequence, and expected results verified by `tests/test_readme.py`.

## Risks / Trade-offs

- **Anchor drift in external links to `#linux`** -> Keep the heading concise (`### Linux and WSL`) and check all internal links inside `docgen-toolchain` (including `tests/test_readme.py` and `build.sh` comments) so no broken internal reference remains.
- **Confusion between standalone WSL2 and Podman Machine's WSL distribution** -> Add an explicit one-line disambiguation at the start of both `### Linux and WSL` and `### Windows`.
