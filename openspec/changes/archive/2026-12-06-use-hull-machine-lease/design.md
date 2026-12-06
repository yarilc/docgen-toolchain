# Design

## Context

See proposal.md for the motivation.

**Today's macOS flow in `build.sh`:**
1. Inspect the machine (`--machine`, then `HULL_CORE_MACOS_MACHINE`, then `podman-machine-default`).
2. Refuse it unless it is running and rootless.
3. Run `build.sh --recipe-dir ... --no-register-hint` in it through `podman machine ssh`.
4. Check the rewritten recipe.

**Today's Windows flow in `build.ps1`:** the same, with `-Machine` (default `podman-machine-default`) and `podman.exe`. It checks the state; the guest `build.sh` refuses root and a rootful engine.

**The lease the kit must join:** `hull-core` change `document-machine-lease-contract`, design D2. Each wrapper:
1. Serializes transitions on `lifecycle.lock` in a per-machine lease directory.
2. Refuses another running or starting machine and a missing machine.
3. Holds its own session lock in `sessions/` while it uses the machine.
4. Starts the machine when it is stopped.
5. On exit, stops the machine when no session lock is live.
6. Runs `podman machine` commands with standard input closed and without `CONTAINER_HOST`, `CONTAINER_CONNECTION` and `DOCKER_HOST`.

**Platform layouts:**
- macOS: `~/.local/state/hull/machines/<machine>/`, held with `flock`.
- Windows: `%LOCALAPPDATA%\hull\machines\<machine>\`, held with `FileStream` and `FileShare.None`; session files are also `DeleteOnClose`.

**Testing baseline:**
- `tests/host` runs with `unittest` on the host, faking `uname` for the macOS flow. With `HULL_REFERENCE_CHECKOUT`, it checks the printed command against a `hull-core` checkout.
- `tests/windows/build_ps1_tests.ps1` already has a fake `podman.exe`, whose `machine ssh` runs the real `build.sh` against a fake `podman`.
- `tests/test_readme.py` and the lint need `pytest` and `ruff`, which only the docgen image provides.
- On the session host, five build cases already fail because the pinned Ubuntu base cannot be pulled (the 2026-12-05 record).

The al2023 kit makes the same change (`al2023-systemd-toolchain`, `use-hull-machine-lease`). Both kits carry the same helper, so their behavior stays identical.

## Goals / Non-Goals

**Goals:**
- The build on macOS and Windows reaches the engine where the wrappers look for local images.
- The build behaves like a wrapper session toward the `hull` machine:
  - it never stops the machine under a session;
  - it is never stopped by a session's exit;
  - it leaves the machine stopped when nothing uses it.

**Non-Goals:**
- No registration from the kit.
- No change to the Linux and standalone WSL2 build.
- No copy of an image built in another machine.

## Decisions

### D1. Machine selection

**macOS:** `--machine`, then `HULL_CORE_MACOS_MACHINE`, then `hull`.

**Windows:** `-Machine`, then `HULL_CORE_WINDOWS_MACHINE`, then `hull`.

**Validation:** names match the wrappers' pattern `^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$`.

**Why the `HULL_CORE_` variables:** all wrappers share one machine per name, and the kit already prints `hull-core` commands. Reading every wrapper's variable would make the result depend on their order.

### D2. macOS lease in `tools/machine_lease.py`

The helper is the same file as in the al2023 kit. It uses only the standard library, runs on Python 3.9 or later, and is called as `python3 -I "$kit/tools/machine_lease.py" --machine <name> -- podman machine ssh <name> <guest command>`.

**Join**, in one process:
1. Create the private `0700` lease directory and `sessions/`. Refuse a symlink, a directory not owned by the user or open to group and others, and an unsafe ancestor; these are the wrappers' checks.
2. Take an exclusive blocking `flock` on `lifecycle.lock`.
3. Read `podman machine list --format json`, stripping a trailing `*` from names. Refuse another machine that is running or starting, and refuse a missing machine.
4. Refuse a machine whose `Rootful` is not `false`.
5. Create and `flock` the own `sessions/<pid>-<uuid4 hex>.lock`.
6. Start the machine when it is not running.
7. Release the lifecycle lock.

**Run:** the command, with standard input from `/dev/null`.

**Leave**, always:
1. Take the lifecycle lock.
2. Remove the own lock.
3. Remove stale locks.
4. Stop the machine when none is live; a failed stop is a warning.
5. Release the lifecycle lock.

**Signals:** `SIGINT` reaches the foreground group. `SIGTERM` and `SIGHUP` are forwarded to the command before leaving.

**Exit status:** the command's status.

`tools` is already in `.containerignore`. The `lint` target adds `tools` to the `ruff` paths.

**Alternatives considered:** an inline heredoc in `build.sh`, which the tests and the cross-check cannot import, and a lock held through a descriptor inherited from `bash`, since macOS has no `flock(1)`.

### D3. Windows lease inside `build.ps1`

`build.ps1` gains `Enter-HullMachineLease` and `Exit-HullMachineLease`, which mirror the shim's `Enter-MachineSession` and `Exit-MachineSession`:

- **Lifecycle lock:** `lifecycle.lock` opened with `FileShare.None`, 100 tries 100 ms apart.
- **Machine checks:** `podman.exe machine list --format json` and `machine inspect` run with standard input closed and without the three connection variables. Another running machine, a missing one and a rootful one are refused.
- **Session lock:** `sessions\<pid>-<guid>.lock` opened with `CreateNew`, `FileShare.None` and `DeleteOnClose`.
- **Start and stop:** start when stopped, and release the lifecycle lock. The existing `machine ssh` build runs in `try`, and `finally` leaves the lease, stopping the machine when no session file is held.
- **Lease folder checks:** the folder is `%LOCALAPPDATA%\hull\machines\<machine>\sessions`. The script refuses reparse points and, on Windows, a folder owned by another account than the user or Administrators.

The code keeps Windows PowerShell 5.1 syntax. The "is stopped" refusal and its test change to the lease behavior.

### D4. Stop when no lease is live, whoever started the machine

The kit stops the machine when the last lease leaves, as the wrappers do, so that `hull` is off whenever nothing uses it.

### D5. Tests

- **`tests/host/test_machine_lease.py`** (new, `unittest`). It runs the helper with a stateful fake `podman` and a private `HOME` under `DOCGEN_TEST_TMPDIR`, using real `flock`. Cases:
  - stopped machine: started, then stopped;
  - foreign lease held by a child process: no stop;
  - stale lease: removed, then stop;
  - another running or starting machine, including a `*` name: refused;
  - missing or rootful machine: refused;
  - failing command: leave, status kept;
  - `SIGTERM`: forwarded, then leave;
  - stop failure: warning;
  - unsafe directory modes: refused.

  With `HULL_REFERENCE_CHECKOUT`, it also imports `hull-core`'s `launcher/macos/machine.py` and checks:
  - `lock_root`;
  - `has_other_live_sessions` during a helper run;
  - that the helper does not stop the machine while a `machine_session` of `hull-core` is open.
- **`tests/host/test_build_sh.py`:** the macOS case covers the default `hull`, the precedence of the variable and the option, and the start and stop of a stopped machine.
- **`tests/windows/build_ps1_tests.ps1`:** the fake `podman.exe` gains `machine list`, `start`, `stop` and a machine state file. Cases:
  - the default `hull`;
  - `HULL_CORE_WINDOWS_MACHINE` against `-Machine`;
  - stopped machine: started and stopped;
  - foreign session file held open: no stop;
  - another machine running: refused;
  - missing or rootful machine: refused;
  - failed ssh: leave.
- **`tests/test_readme.py`:** checks `hull` and no longer expects `podman-machine-default` as the default.

## Risks / Trade-offs

- **[Risk]** The kit copies the protocol, and `hull-core` could change the layout. → **Mitigation:** hull-core's requirements make the layout a contract, and the cross-check fails against a changed reference checkout.
- **[Risk]** The two kits' copies of the helper could drift. → **Mitigation:** both changes add the same file. A later change that touches one copies the other, and the cross-check runs against hull-core in both kits.
- **[Risk]** Closing the terminal or console leaves `hull` running. → **Mitigation:** the operating system releases the lock, and the next wrapper or build to leave stops the machine.
- **[Trade-off]** The PowerShell tests, `pytest` and `ruff` cannot run in a Linux session without PowerShell or the docgen image. They are recorded as unavailable and run on the operator's hosts.

## Migration Plan

Operators who built the image in `podman-machine-default`:
1. Stop that machine.
2. Run the build again; it now uses `hull`.
3. Run the printed `--hull-toolchain add`.

The old image can be removed from `podman-machine-default`.

## Verification record

The checks ran on 2026-12-06 in a Claude Code session on Linux aarch64 `7.2.11-300.fc45.aarch64`, Python 3.11.2, npm absent from `PATH` and private workspace scratch storage. Independent Haiku subagents ran the host suites and the Python 3.9 check, and each report was checked against its log.

| Check | Result |
| --- | --- |
| `python3 -m unittest discover -s tests/host -v` with `DOCGEN_TEST_TMPDIR` and `HULL_REFERENCE_CHECKOUT=<hull-core>`, branch `87b7b44` | 43 tests: 5 failures, no skips. |
| Same suite on `main` (`04f59c8`, exported) | 21 tests: the same 5 failures. They are the build cases that need the pinned Ubuntu base, which the session cannot pull (`lookup registry-1.docker.io: Temporary failure in name resolution`), as in the 2026-12-05 record. The 22 new or rewritten tests all pass: the 20 of `tests/host/test_machine_lease.py`, including the 4 cross-checks against `hull-core`'s `launcher/macos/machine.py`, and the macOS cases of `tests/host/test_build_sh.py`. |
| `tests/test_readme.py` | `pytest` is not installed on the session host, so the 11 tests ran through a minimal stand-in for `pytest.mark.parametrize`; all passed. `make test` with the docgen image remains a follow-up. |
| `python3 -m py_compile` of `tools/machine_lease.py` under Python 3.9.25, Rocky Linux 9 image `21dfb2320b56`, and `--help` there | Passed. The file is identical to al2023-systemd-toolchain's copy (SHA-256 `7d79a13bfd42c0d55ff3f54323ee5274a436f3a560b482e2570ea41abf241da1`). |
| `bash -n build.sh` | Passed. |
| `pwsh -NoProfile -File tests/windows/build_ps1_tests.ps1` | Unavailable in the session: no PowerShell, and `hull-core`'s pinned PowerShell image cannot be built (the PowerShell Gallery answered HTTP 502). |
| `make lint` (ShellCheck, `ruff check` and `ruff format --check` over `image tests tools`) | Unavailable in the session: no `shellcheck`, and `ruff` exists only in the docgen image, which the session cannot build. The new Python files keep `ruff format`'s style by hand (double quotes, lines of at most 120 characters). |
| `python3 -I ../hull-core/tools/legacy-names.py .`, `openspec validate use-hull-machine-lease --strict`, `git diff --check main` | Passed. |
