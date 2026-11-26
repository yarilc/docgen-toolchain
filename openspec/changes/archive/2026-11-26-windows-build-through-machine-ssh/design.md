# Design

## Context

See proposal.md (Why) for the failure and the manual run that replaces it.
This change supersedes decision D12 (W1) of the archived change
`2026-11-26-add-docgen-toolchain-kit`, and adopts the fallback that D12
named (W3).

Current state:
- `build.ps1` checks the machine state, the connection list and the
  connection's rootless flag through `podman.exe`. It exports the Windows
  root stores to a PEM file in `%TEMP%`, then runs
  `podman.exe --connection <name> build --secret id=build-ca,src=<pem> ... <kit>`.
  With Podman 6.1.4 the preflight passes and the build stops at once.
- `build.sh` already does everything the Windows build needs inside the
  machine:
  - it refuses root, rootful engines and remote connections;
  - it finds the system CA bundle (`/etc/pki/tls/certs/ca-bundle.crt` on
    the machine's Fedora image) and passes it as the `build-ca` secret;
  - it refuses a recipe directory inside the kit;
  - it writes the recipe atomically;
  - it prints the image ID, the recipe path and a registration command
    quoted for bash.
- Podman machines on Windows use the WSL provider, as the sandbox does.
  The machine sees `C:\` as `/mnt/c`. Mapped network drives and UNC paths
  are not mounted. `podman machine ssh` logs in as the machine's user,
  `user`.
- The operator's manual run used
  `podman machine ssh podman-machine-default "bash /mnt/c/.../build.sh --recipe-dir '<dir>'"`
  on a network with TLS inspection. `add` then found image `d48a3d0d…` by
  its ID.

## Goals / Non-Goals

**Goals:**
- One build script, `build.sh`, for both platforms. `build.ps1` only
  translates Windows paths, runs `build.sh` in the machine, and prints the
  Windows registration command.
- Keep each check that the Linux tests cannot exercise small and
  documented, and cover it with the Windows smoke test.

**Non-Goals:**
- Reporting the `podman.exe` defect upstream. The operator decides whether
  to report it; the kit does not depend on a fix.
- Supporting Hyper-V machines, mapped network drives or a custom WSL
  automount root.
- Any change to the image, the `Containerfile` or the Linux flow beyond one
  `build.sh` option.

## Decisions

### D1. `build.ps1` runs `build.sh` through `podman machine ssh`

The command is
`podman.exe machine ssh <machine> "bash '<kit>/build.sh' --recipe-dir '<dir>' --no-register-hint"`,
with the machine paths of D3.
- `bash <path>` does not depend on the file's execute bit, which zip copies
  of the kit can lose.
- The build is local to the machine's rootless engine:
  - no remote client takes part, so the secret works as on Linux;
  - the CA bundle is not copied into the kit directory, which a remote
    client does (see the archived D12 finding).
- The `.containerignore` deny list stays. Maintainers still build through a
  remote client in a sandbox session.

Alternatives:
- **Keep `podman.exe build` and pass the CA another way**, for example a file
  in the context bind-mounted by `RUN`. This changes the `Containerfile` on
  both platforms, still depends on how the client converts the context path,
  and puts the CA file in the kit.
- **Run only `podman build` through ssh.** This duplicates the checks, the
  recipe generation and the atomic write of `build.sh`.
- **`wsl.exe --exec`.** It runs outside the machine's systemd namespaces;
  the archived D12 rejected it.

### D2. The machine's CA bundle

`build.ps1` passes no `--ca-bundle`, so `build.sh` uses the machine's system
bundle.
- The machine has to trust the corporate CA anyway, to pull the base image.
  The README already asks for `podman machine set --import-native-ca`.
- The trust is then configured in one place. `build.ps1` loses the
  certificate export, the temporary file and its cleanup.
- The manual run proved this path on a network with TLS inspection.

Alternative: keep exporting the Windows root stores to `%TEMP%` and pass
`--ca-bundle /mnt/c/.../x.pem`. It keeps the old requirement, but adds a
third path to translate and quote, and nobody has tried it on a machine.

### D3. Path translation

`build.ps1` resolves the kit and the recipe directory with `GetFullPath`.
It still refuses a recipe directory inside the kit, comparing Windows
paths, before translating. Then:
- `X:` or `X:\rest` becomes `/mnt/x/rest`: lower-case drive letter, and `\`
  replaced by `/`;
- a path that starts with `/` is used as is. `GetFullPath` never returns one
  on Windows; PowerShell 7 on Linux does, and the tests run there;
- anything else, such as `\\server\share\...` or `\\?\...`, stops the build:
  the machine reaches Windows files only through drive letters.

A mapped network drive passes this check but is not mounted in the machine.
`build.sh` then fails with "No such file or directory" naming the machine
path. On a failure, `build.ps1` prints the machine paths it used, so the
cause is visible. The README asks for local drives.

### D4. Quoting for the machine's shell

The remote command is one string. Each path is wrapped in single quotes,
with each `'` written as `'\''`.
- After D3 the string holds no backslash. Windows paths cannot contain
  `"`, so the string holds no double quote either.
- Windows PowerShell 5.1 and PowerShell 7 wrap an argument with spaces in
  double quotes on podman.exe's command line, and the Go runtime splits it
  back unchanged.
- `podman machine ssh` hands the string to the login shell of the machine's
  user, which removes the single quotes. The manual run used the same form.

### D5. Messages and the end of the build

- `build.sh --no-register-hint` leaves out the `Recipe:` line, the
  registration command and the line about closing sessions. It still prints
  `Built <image> (image ID ...)`. Its usage text says that `build.ps1` uses
  it. The README's Linux section does not list it.
- After `build.sh` succeeds, `build.ps1` prints the recipe's Windows path,
  the wrappers, the registration command quoted for PowerShell, and the
  line about closing sessions.
- `build.ps1` reports a failure when either:
  - `podman machine ssh` exits non-zero;
  - the recipe file was not rewritten during the run. `build.ps1` compares
    the recipe's write time before and after the build. This guards against
    a `podman machine ssh` that does not return the remote exit status.

  In both cases it names the exit code and the machine paths it used, and
  prints no registration command.

Alternative: capture and filter the output of `build.sh`. This hides the
build's live progress until the end, or needs line-by-line matching of
another script's text.

### D6. Preflight and parameters

- `build.ps1` keeps three checks, all made before building:
  - `podman.exe` is installed;
  - `podman.exe machine inspect <machine>` reports `running`;
  - the recipe directory is outside the kit.
- The connection list, the `info` call and `-Connection` go away: the build
  no longer uses a connection.
- The rootless and non-root checks are those of `build.sh`, in the machine.
- The parameters are `-Machine`, default `podman-machine-default`, and
  `-RecipeDir`, default `%LOCALAPPDATA%\docgen-toolchain`.

### D7. Kit version

`VERSION` stays `1.0.0`:
- the image contents do not change, and the image built through D1 is the
  one the manual run registered;
- `origin/main` still holds only the initial commit, so no 1.0.0 release
  has reached `main`;
- a bump would make Linux operators rebuild an identical image.

### D8. Tests

- **`tests/windows/build_ps1_tests.ps1`** (PowerShell 7 on Linux).
  - A fake `podman.exe` answers `machine inspect` and logs
    `machine ssh <name> <command>`. It then runs the command with
    `bash -c`, adding `--ca-bundle <test bundle>` in place of the machine's
    bundle.
  - A fake `podman` on `PATH` answers `build.sh`: `info`, `build`,
    `image inspect`, and `run ... docgen-recipe`.
  - The real `build.sh` therefore receives the quoted command, as in the
    machine. Cases:
    - success, with a single Windows registration command in the output;
    - a kit copy and a recipe directory with spaces and apostrophes;
    - a failing build;
    - an ssh that returns 0 without writing the recipe;
    - a stopped or missing machine;
    - `-Machine`;
    - a recipe directory inside the kit;
    - the `LOCALAPPDATA` default.
- **The two functions of D3 and D4** are tested directly. The test parses
  `build.ps1` with the PowerShell parser and defines just those functions.
  On Linux, `GetFullPath` never returns a drive path, so this is the only
  way to test the Windows branch:
  - drive letters with spaces and apostrophes;
  - the drive root;
  - POSIX paths kept as they are;
  - UNC and device paths refused;
  - the quoting checked by running the quoted text through bash.
- **`tests/host/test_build_sh.py`:** `--no-register-hint` leaves the
  three lines out and keeps `Built ...`.
- **`tests/test_readme.py`:**
  - the parameters of `build.ps1` are `Machine` and `RecipeDir`;
  - `build.sh`'s operator options are still named in the Linux section;
  - the Windows section names `podman machine ssh` and
    `--import-native-ca`.

## Risks / Trade-offs

- [Risk] With another Podman version or machine setup, the shell of
  `podman machine ssh` runs outside the namespaces of the sandbox's engine,
  and `add` does not find the image. → Mitigation: verified once with
  Podman 6.1.4. The Windows smoke test in the README checks it for each
  kit version.
- [Risk] `podman machine ssh` does not return the remote exit status. →
  Mitigation: `build.ps1` also requires a rewritten recipe (D5), and the
  smoke test checks that `podman machine ssh <machine> false` returns
  non-zero.
- [Risk] Windows PowerShell 5.1 and PowerShell 7 build podman.exe's command
  line on Windows, and the tests on Linux pass arguments without one. →
  Mitigation: the command holds no double quote or backslash (D4). The smoke
  test builds once with a recipe directory whose name holds a space and an
  apostrophe.
- [Risk] A mapped network drive, a custom automount root or a Hyper-V
  machine gives paths that the machine does not see. → Mitigation:
  `build.sh` fails naming the path, and `build.ps1` prints the machine paths
  (D3). The README asks for the WSL provider and local drives.
- [Trade-off] Windows operators no longer get the Windows root stores
  automatically: they import them into the machine once. The base image
  pull already required that.
- [Trade-off] The build reads the kit through the machine's drive mount,
  which is slower than a local disk. The context is a few hundred
  kilobytes, and the manual run showed no problem.

## Migration Plan

- Windows operators update the kit. On a network that re-signs TLS, they
  run `podman machine set --import-native-ca` once if they have not already.
  Then they run `.\build.ps1` and the printed `add` command.
- An image registered from the manual run is the same 1.0.0 image and can
  stay.
- Linux operators have nothing to do.
- Rollback: there is no working previous Windows build to return to.
  Reverting the change restores a `build.ps1` that fails with Podman 6.1.4.
