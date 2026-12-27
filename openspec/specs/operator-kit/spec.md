# operator-kit Specification

## Purpose

Let any sandbox operator, on Linux, WSL2, Windows, or Apple Silicon macOS and without an image registry,
turn the kit into a verified docgen image and a sandbox toolchain recipe that
registers it in the shared toolchain library.

## Requirements

### Requirement: One build command per platform
The kit SHALL provide `build.sh` (Linux, WSL2, and macOS) and `build.ps1` (Windows PowerShell 5.1 and 7). Each SHALL build `localhost/docgen:<kit version>` natively (delegating via `podman machine ssh` on macOS and Windows) and write the sandbox recipe after a successful build. Neither SHALL change the sandbox toolchain library.

#### Scenario: Linux build
- **WHEN** an operator runs `./build.sh` from the kit on a Linux host (`x86_64` or `aarch64`) with rootless Podman and network access
- **THEN** the image `localhost/docgen:<kit version>` exists in their Podman storage and a recipe file is written

#### Scenario: Windows build
- **WHEN** an operator runs `.\build.ps1` from the kit in PowerShell with the dedicated rootless machine that a wrapper's setup created
- **THEN** the image `localhost/docgen:<kit version>` exists in that machine's rootless storage and a recipe file is written

#### Scenario: macOS Apple Silicon build
- **WHEN** an operator runs `./build.sh` from a native macOS terminal (`Darwin`, `arm64`) with the dedicated rootless machine that a wrapper's setup created and shared checkout/recipe paths
- **THEN** `build.sh` runs `build.sh --recipe-dir ... --no-register-hint` inside the selected machine (default `hull`) via `podman machine ssh` under the machine lease, verifies `docgen-<version>.json`, and prints the native macOS terminal registration command

### Requirement: Linux engine checks
On Linux, `build.sh` SHALL build with the operator's local rootless Podman. It SHALL refuse to build, with a message naming the problem, when running as root, when the engine is rootful or remote, when `SELinuxEnabled` is unverifiable, or when `--machine` is passed on Linux.

#### Scenario: Rootful engine
- **WHEN** `build.sh` runs as root or against a rootful engine
- **THEN** it exits non-zero before building, stating that the sandbox needs a rootless engine

#### Scenario: Unverifiable SELinux state or --machine on Linux
- **WHEN** `build.sh` runs on Linux with `--machine` or with `podman info` reporting an unverifiable `SELinuxEnabled` value
- **THEN** it exits non-zero before building and reports an actionable diagnostic

### Requirement: Windows build in the sandbox's engine
`build.ps1` SHALL build by running the kit's `build.sh` in the Podman
machine through `podman machine ssh`: the dedicated `hull` machine by default,
or a machine named by `-Machine` or `HULL_CORE_WINDOWS_MACHINE`. The build
SHALL run as the machine's user, in the rootless engine whose storage the
sandbox toolchain command reads, with the engine checks of `build.sh`. Before
building, `build.ps1` SHALL refuse a missing machine, and a kit or recipe
directory that is not on a drive letter.

#### Scenario: Image visible to the sandbox
- **WHEN** `build.ps1` has built the image and the operator registers the written recipe with the sandbox toolchain command from PowerShell
- **THEN** the sandbox finds the image by the ID in the recipe and copies it into the toolchain library

#### Scenario: Rootful machine
- **WHEN** the machine's engine is rootful, or its shell runs as root
- **THEN** the build stops before building and states that the sandbox needs a rootless engine

#### Scenario: Machine stopped
- **WHEN** the selected Podman machine exists and is stopped, and no other machine runs
- **THEN** `build.ps1` starts it under the machine lease, builds, and stops it on exit when no other session lock is held

#### Scenario: Machine missing
- **WHEN** the selected Podman machine does not exist
- **THEN** `build.ps1` stops before building and asks to run a wrapper's `--hull-install` or `--hull-setup` first

#### Scenario: Paths with spaces and apostrophes
- **WHEN** the paths of the kit and of the recipe directory contain spaces and apostrophes
- **THEN** the build in the machine receives both paths unchanged, and the recipe is written in the chosen directory

#### Scenario: Path not on a drive letter
- **WHEN** the kit or the recipe directory is a UNC path such as `\\server\share\kits`
- **THEN** `build.ps1` stops before building, stating that the machine reaches Windows files only through drive letters

#### Scenario: Build failure in the machine
- **WHEN** `build.sh` fails in the machine
- **THEN** `build.ps1` exits non-zero, states that the build failed, and prints no registration command

### Requirement: Generated sandbox recipe
After a build, the kit SHALL write an image-only recipe that the sandbox's
`--hull-toolchain add` accepts. It names toolchain `docgen` at the kit
version and lists the image by its local ID and name
`localhost/docgen:<kit version>`. Its check runs `selftest` in the image
without network, and its default flag is false.

#### Scenario: Recipe matches the build
- **WHEN** a build finishes
- **THEN** the recipe's image ID equals the ID of the image just built

#### Scenario: Registration
- **WHEN** the operator registers the recipe with any sandbox wrapper's `--hull-toolchain add`
- **THEN** the command accepts it, the check passes offline, and `/toolchains/toolchains.md` lists `docgen` at the kit version with its image

### Requirement: Agent guidance in the recipe
The recipe's notes SHALL tell the agent:
- the exact command form that runs a `make` target in the image, with the
  current workspace bind-mounted at the same path and no network;
- what the image contains;
- how to use `docgen-pdf`;
- that nothing can be installed in the image.

The notes SHALL stay within the sandbox recipe limits: at most 10 notes of
at most 300 characters each.

#### Scenario: Agent reads the toolchain guide
- **WHEN** an agent in a session reads `/toolchains/toolchains.md` after the operator registered the recipe
- **THEN** the `docgen` entry shows a `podman run` command with `-v "$PWD:$PWD" -w "$PWD"` and `--network=none` that runs `make <target>` in `localhost/docgen:<kit version>`

### Requirement: Recipe kept outside the kit
The kit SHALL write the recipe outside the kit directory: by default to
`${XDG_CONFIG_HOME:-$HOME/.config}/docgen-toolchain/` on Linux and
`%LOCALAPPDATA%\docgen-toolchain\` on Windows. The operator can choose
another directory with an option. The build SHALL refuse a recipe directory
inside the kit, and SHALL print the registration command with the recipe's
absolute path.

#### Scenario: Recipe directory inside the kit
- **WHEN** the operator asks for a recipe directory inside the kit
- **THEN** the build stops before building, explaining that the sandbox refuses recipes inside a session's writable mounts

#### Scenario: Registration command printed
- **WHEN** a build finishes on Windows
- **THEN** it prints `Set-Location -LiteralPath '<registration directory>'` and a command of the form `<wrapper> --hull-toolchain add '<absolute Windows path of the recipe>'` on two lines, with apostrophes doubled, naming the sandbox wrappers that can run it, and no registration command with the machine's path of the recipe

### Requirement: Print a registration command that the wrappers accept
The registration command printed by `build.sh` and `build.ps1` SHALL change to a registration directory and then run `hull-core --hull-toolchain add <absolute recipe path>`. The directory SHALL be the kit directory, or the kit's `tests` directory when the kit's parent directory contains the recipe. Paths SHALL be quoted for the target shell.

#### Scenario: Registration command printed on Linux or WSL
- **WHEN** a build finishes on Linux or WSL with the kit at `~/kits/docgen-toolchain` and the default recipe directory
- **THEN** it prints `cd <kit> && hull-core --hull-toolchain add <recipe>` with both paths absolute and quoted for the shell

#### Scenario: Printed command passes the location check
- **WHEN** the operator runs the printed command, whether or not the wrapper's setup saved the worktree scope
- **THEN** the wrapper's recipe-location check accepts the recipe

#### Scenario: Kit cloned directly in the home directory
- **WHEN** the kit's parent directory contains the recipe, for example the kit at `~/docgen-toolchain` or `C:\Users\me\docgen-toolchain` with the default recipe directory
- **THEN** the printed command enters the kit's `tests` directory

### Requirement: CA bundle for build downloads
Every build SHALL trust a CA bundle and pass it as `--secret id=build-ca`. On Linux, `build.sh` SHALL stage the selected bundle (system or `--ca-bundle`) as a `0400` copy inside a newly created private `0700` temporary directory (labeled `container_file_t:s0` on SELinux engines unless already accessible or on a fixed-context mount) and remove the temporary directory on exit or failure. On macOS and Windows, builds SHALL default to the Podman machine's system bundle.

#### Scenario: Network that re-signs TLS
- **WHEN** the operator's network re-signs TLS with a corporate CA that the Linux host, or the Podman machine on Windows or macOS, trusts
- **THEN** the package and Python downloads of the build succeed

#### Scenario: SELinux-enforcing host stages build CA safely
- **WHEN** `build.sh` builds on a Linux host reporting `SELinuxEnabled=true` with a system or custom `--ca-bundle`
- **THEN** it labels the new private stage directory `container_file_t:s0` via `chcon` (skipping fixed `context=` mounts), passes only the `0400` staged copy to `podman build --secret`, never modifies the operator's file, and removes the temporary directory on exit or failure

#### Scenario: Windows build uses the machine's bundle
- **WHEN** `build.ps1` runs
- **THEN** the build in the machine uses the machine's system bundle, and `build.ps1` writes no certificate file on Windows

### Requirement: Line endings
The kit SHALL keep its text files with LF line endings in the repository,
whatever the checkout settings. A build SHALL fail, naming the file, when a
file it copies into the image contains a carriage return line ending.

#### Scenario: Kit extracted with CRLF
- **WHEN** an operator builds from a copy of the kit whose scripts were converted to CRLF
- **THEN** the build fails naming the first converted file, and no image is tagged

### Requirement: Upgrades replace the toolchain
Each kit version SHALL produce its own image tag and recipe file, with the
same toolchain name `docgen`. Registering a newer recipe therefore replaces
the previous version in the sandbox library. Rebuilding one version SHALL
overwrite that version's recipe file.

#### Scenario: Upgrade
- **WHEN** `docgen` 1.0.0 is registered, and the operator builds 1.1.0 and registers its recipe
- **THEN** the library lists only `docgen` 1.1.0, and sessions use `localhost/docgen:1.1.0`

### Requirement: Operator documentation
The kit's README SHALL describe workflows for native Linux (`x86_64` and `aarch64`), standalone WSL2, Windows Podman machines, and Apple Silicon macOS Podman machines (Model B native terminal workflow): prerequisites, the dedicated `hull` machine, corporate CA setup and SELinux-safe CA staging, WSL2 native-filesystem guidance, `--machine`, building, registering with printed commands, managing, machine recreation, keeping the kit outside workspaces, and agent usage.

#### Scenario: First installation from the README
- **WHEN** an operator follows the README on a native Linux host, standalone WSL2 distribution, Windows host, or Apple Silicon macOS host with a Podman machine that meets its prerequisites
- **THEN** `docgen` is registered in the sandbox library and its check passes

#### Scenario: Upgrade while sessions run
- **WHEN** an operator reads the README's upgrade section
- **THEN** it states that registering a new version fails while a session with a container engine is running, and that those sessions must be closed first

#### Scenario: Standalone WSL2 operator chooses the right workflow
- **WHEN** an operator using a standalone WSL2 Linux distribution reads the README
- **THEN** the Linux section explicitly states that it applies to standalone WSL2 Linux distributions, distinguishes that flow (`build.sh`) from Windows PowerShell with Podman machine (`build.ps1`), and instructs keeping the kit, recipes, and test workspace on the native WSL2 Linux filesystem (`~/...`, `~/.config/...`) rather than `/mnt/c` (`drvfs`)

#### Scenario: Apple Silicon macOS operator follows Model B workflow
- **WHEN** an operator reads the macOS section of `README.md`
- **THEN** it documents running `./build.sh` and the printed sandbox wrapper commands directly from a native macOS terminal with any configured sandbox wrapper, without manual `podman machine ssh`, `$HOME` / `--volume` path sharing, host CA trust behind proxies, and Podman Machine recreation

#### Scenario: README explains the dedicated machine
- **WHEN** an operator reads the macOS or Windows section of `README.md`
- **THEN** it states that the build runs in the `hull` machine that the wrappers' setup creates, that the build starts and stops it like a wrapper session, and that it refuses while another machine such as `podman-machine-default` runs
- **AND** it states that an image built in another machine must be built again in `hull` before `--hull-toolchain add`

#### Scenario: README registration commands pass the location check
- **WHEN** an operator copies a registration example from the README's Linux, Windows, macOS, or smoke-test sections
- **THEN** the example does not change to the home directory before `add`, and states that the command printed by the build is the one to run

### Requirement: Release risks and smoke tests
The README SHALL list, for the current kit version, each target environment that the kit's own tests do not reproduce, the risk there, and the smoke tests that check it, each with its commands and expected result. These smoke tests SHALL use only the extracted release archive, the registered image and the wrappers, never a clone. This SHALL cover native Linux and standalone WSL2, Windows Podman machine, macOS Apple Silicon Podman machine, and Microsoft Word.

#### Scenario: Operator before the first installation
- **WHEN** an operator reads the README's release section
- **THEN** it names the sandbox registration on Linux and standalone WSL2, the Windows Podman machine, the macOS Apple Silicon Podman machine, and Microsoft Word, with a smoke test for each, its commands and its expected result
- **AND** every command runs from the kit extracted under `~/kits/` or `C:\Kits\`, or in a session

### Requirement: Build in the hull machine under the machine lease
On macOS and Windows the build SHALL run in the dedicated `hull` machine unless `--machine`/`-Machine` or `HULL_CORE_MACOS_MACHINE`/`HULL_CORE_WINDOWS_MACHINE` names another. It SHALL join that machine's lease as hull-core documents it for host tools: start the machine when stopped, hold a session lock for the whole build, and on exit stop the machine when no other session lock is held.

#### Scenario: Stopped machine started and stopped around the build
- **WHEN** an operator runs `./build.sh` on macOS or `.\build.ps1` on Windows while `hull` exists and is stopped, no other Podman machine runs, and no wrapper session is open
- **THEN** the script starts `hull`, builds in it, writes the recipe, stops `hull` before it exits, and prints the registration command

#### Scenario: Open wrapper session shares the machine
- **WHEN** a wrapper session holds the lease of `hull` while the build runs
- **THEN** the script does not start `hull` again and does not stop it on exit, and the session keeps running

#### Scenario: Last wrapper session ends during the build
- **WHEN** the last wrapper session exits while the build runs in `hull`
- **THEN** `hull` keeps running until the build ends, and the script stops it on exit

#### Scenario: Build fails or is interrupted
- **WHEN** the build in the machine fails, or the operator interrupts the script after it joined the lease
- **THEN** the script releases its session lock, stops `hull` when no other session lock is held, exits nonzero and prints no registration command

#### Scenario: Another Podman machine is running
- **WHEN** another Podman machine such as `podman-machine-default` is running or starting
- **THEN** the script exits nonzero before starting `hull` or building, names the running machine, asks to stop it, and leaves it running

#### Scenario: Dedicated machine missing or rootful
- **WHEN** the selected machine does not exist, or its engine is rootful
- **THEN** the script exits nonzero before starting it or building, asking to run a wrapper's setup for a missing machine, or stating that the sandbox needs a rootless engine

#### Scenario: Machine named by option or variable
- **WHEN** an operator passes `--machine dev` or sets `HULL_CORE_MACOS_MACHINE=dev` on macOS, or passes `-Machine dev` or sets `HULL_CORE_WINDOWS_MACHINE=dev` on Windows
- **THEN** the build runs in `dev` under the lease of `dev`, and the option takes precedence over the variable

#### Scenario: Stopping the machine fails
- **WHEN** the build succeeded and stopping the machine on exit fails
- **THEN** the script reports a warning naming the machine and keeps the build's exit status and registration command

### Requirement: Registration hint names every Hull wrapper
The registration hint that `build.sh` and `build.ps1` print SHALL name every Hull wrapper in the order of `README.md`: `hull-core`, `hull-amber`, `hull-cobalt`, `hull-jade`, `hull-opal`, `hull-quartz` or `hull-slate`. The host unit tests of both scripts SHALL check the printed list.

#### Scenario: Printed wrapper list
- **WHEN** `./build.sh` or `.\build.ps1` succeeds and prints its registration commands
- **THEN** the text before the commands names the seven wrappers in that order, `hull-opal` included

#### Scenario: Wrapper missing from a script
- **WHEN** the list in either script omits or reorders a wrapper
- **THEN** a host unit test of that script fails

### Requirement: Operators install the kit from verified releases
`README.md` SHALL install the kit on every platform from its GitHub Release: download, checksum, `gh attestation verify`, extraction under `~/kits/` or `C:\Kits\`, then the build script and its printed commands. Upgrades and rollback SHALL use releases. Operator sections SHALL check an installation with `--hull-toolchain verify docgen`; release-risk smoke tests SHALL use only the extracted kit, the image and the wrappers, and checks that need a clone SHALL appear only in the maintainer section.

#### Scenario: First installation on Linux, WSL2 or macOS
- **WHEN** an operator follows the Linux and WSL2 or the macOS section for kit version `X.Y.Z`
- **THEN** the steps download `docgen-toolchain-vX.Y.Z.tar.gz` and `SHA256SUMS` from the kit's GitHub Release, verify the archive's checksum and its attestation, extract it under `~/kits/`, and run `./build.sh` and the printed commands from `~/kits/docgen-toolchain-vX.Y.Z/`

#### Scenario: First installation on Windows
- **WHEN** an operator follows the Windows section for kit version `X.Y.Z`
- **THEN** the steps download `docgen-toolchain-vX.Y.Z.zip` and `SHA256SUMS`, compare the archive's SHA-256 in PowerShell, verify its attestation, extract it under `C:\Kits\`, unblock the extracted scripts, and run `.\build.ps1` and the printed commands from `C:\Kits\docgen-toolchain-vX.Y.Z\`

#### Scenario: Upgrade and rollback
- **WHEN** an operator reads the README's upgrade instructions
- **THEN** they install the new release next to the previous one, build it and register its printed recipe, and keep the previous directory until rollback is no longer needed
- **AND** rollback registers the previous version's recipe again

#### Scenario: Operator steps use only archive files
- **WHEN** an operator follows any operator section of the README from an extracted archive
- **THEN** every file and command it uses is in the archive or installed by the wrappers, and the installation is checked with `hull-core --hull-toolchain verify docgen`
- **AND** `git clone`, `git pull`, `tests/` and the host unit tests appear only in the maintainer section

### Requirement: A kit outside a subdirectory stops with relocation guidance
When `build.sh` or `build.ps1` would register from the kit's `tests/` directory and that directory is missing, as in a release archive extracted directly in the home directory, the script SHALL stop before writing any file. Its message SHALL name the missing directory and tell the operator to move the kit into a subdirectory such as `~/kits/` (`build.sh`) or `C:\Kits\` (`build.ps1`).

#### Scenario: Archive extracted in the home directory
- **WHEN** an operator runs `./build.sh` from `~/docgen-toolchain-v1.1.0`, extracted from the release archive, with the default recipe directory
- **THEN** the script exits non-zero, writes no file, and tells the operator to move the kit into a subdirectory such as `~/kits/`

#### Scenario: Archive extracted in the Windows user profile
- **WHEN** an operator runs `.\build.ps1` from `C:\Users\me\docgen-toolchain-v1.1.0` with the default recipe directory under `%LOCALAPPDATA%`
- **THEN** the script exits non-zero, writes no file, and tells the operator to move the kit into a subdirectory such as `C:\Kits\`

#### Scenario: Archive extracted under a kit directory
- **WHEN** the operator extracts the same archive under `~/kits/` or `C:\Kits\` and runs the build script
- **THEN** the script writes its files and prints registration commands that enter the kit directory

### Requirement: Windows recipes are published read-only
On Windows, `build.ps1` SHALL leave the toolchain recipe that it publishes with the Windows read-only attribute before it reports success, so that `--hull-toolchain add` accepts the recipe under default DrvFS permissions without manual changes.

#### Scenario: First build
- **WHEN** an operator runs `.\build.ps1` on Windows and no recipe exists
- **THEN** the build succeeds and the published recipe has the read-only attribute
- **AND** the printed `--hull-toolchain add` command registers it without a permission error

#### Scenario: Rebuild over a read-only recipe
- **WHEN** the operator reruns `.\build.ps1` and the recipe from an earlier build is read-only
- **THEN** the build replaces the recipe and the new recipe has the read-only attribute

#### Scenario: Failed rebuild
- **WHEN** the build cannot replace an existing read-only recipe, or the build fails
- **THEN** the build exits nonzero, prints no registration command, and the existing recipe keeps its read-only attribute

#### Scenario: Attribute cannot be set
- **WHEN** the build cannot set the read-only attribute on the published recipe
- **THEN** the build exits nonzero with a diagnostic that names the recipe and prints no registration command

### Requirement: Windows host CA commands name the hull machine
For a network that re-signs TLS, the Windows section of `README.md` and the help of `build.ps1` SHALL offer host CA trust in `--hull-setup`, and their manual commands SHALL name the dedicated `hull` machine, to be run while no sandbox session is running.

#### Scenario: Host CA import on Windows
- **WHEN** an operator on a network that re-signs TLS reads the Windows section of `README.md`
- **THEN** it offers host CA trust in `--hull-install` / `--hull-setup`, or `podman machine stop hull`, `podman machine set hull --import-native-ca` and `podman machine start hull` while no sandbox session runs
- **AND** no `podman machine stop`, `set` or `start` command in the README omits the machine name

#### Scenario: Build script help
- **WHEN** an operator reads the description that `Get-Help .\build.ps1` prints
- **THEN** it offers host CA trust in `--hull-setup`, or `podman machine set hull --import-native-ca` while `hull` is stopped
- **AND** it contains no `podman machine set --import-native-ca` without the machine name
