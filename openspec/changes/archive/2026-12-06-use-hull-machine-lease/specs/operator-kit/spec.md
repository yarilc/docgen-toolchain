## ADDED Requirements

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

## MODIFIED Requirements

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

### Requirement: Operator documentation
The kit's README SHALL describe workflows for native Linux (`x86_64` and `aarch64`), standalone WSL2, Windows Podman machines, and Apple Silicon macOS Podman machines (Model B native terminal workflow, `hull-ref-1+`): prerequisites, the dedicated `hull` machine, corporate CA setup and SELinux-safe CA staging, WSL2 native-filesystem guidance, `--machine`, building, registering with printed commands, managing, machine recreation, keeping the kit outside workspaces, and agent usage.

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
- **THEN** it documents running `./build.sh` and the printed sandbox wrapper commands directly from a native macOS terminal with a `hull-ref-1+` wrapper, without manual `podman machine ssh`, `$HOME` / `--volume` path sharing, host CA trust behind proxies, and Podman Machine recreation

#### Scenario: README explains the dedicated machine
- **WHEN** an operator reads the macOS or Windows section of `README.md`
- **THEN** it states that the build runs in the `hull` machine that the wrappers' setup creates, that the build starts and stops it like a wrapper session, and that it refuses while another machine such as `podman-machine-default` runs
- **AND** it states that an image built in another machine must be built again in `hull` before `--hull-toolchain add`

#### Scenario: README registration commands pass the location check
- **WHEN** an operator copies a registration example from the README's Linux, Windows, macOS, or smoke-test sections
- **THEN** the example does not change to the home directory before `add`, and states that the command printed by the build is the one to run
