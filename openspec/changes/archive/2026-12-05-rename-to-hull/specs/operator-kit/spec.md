# Spec Delta

## MODIFIED Requirements

### Requirement: One build command per platform
The kit SHALL provide `build.sh` (Linux, WSL2, and macOS) and `build.ps1` (Windows PowerShell 5.1 and 7). Each SHALL build `localhost/docgen:<kit version>` natively (delegating via `podman machine ssh` on macOS and Windows) and write the sandbox recipe after a successful build. Neither SHALL change the sandbox toolchain library.

#### Scenario: Linux build
- **WHEN** an operator runs `./build.sh` from the kit on a Linux host (`x86_64` or `aarch64`) with rootless Podman and network access
- **THEN** the image `localhost/docgen:<kit version>` exists in their Podman storage and a recipe file is written

#### Scenario: Windows build
- **WHEN** an operator runs `.\build.ps1` from the kit in PowerShell with a running rootless Podman machine
- **THEN** the image `localhost/docgen:<kit version>` exists in the machine's rootless storage and a recipe file is written

#### Scenario: macOS Apple Silicon build
- **WHEN** an operator runs `./build.sh` from a native macOS terminal (`Darwin`, `arm64`) with a running rootless Podman Machine and shared checkout/recipe paths
- **THEN** `build.sh` inspects the selected machine (`--machine` or `HULL_CORE_MACOS_MACHINE`, default `podman-machine-default`), runs `build.sh --recipe-dir ... --no-register-hint` inside the machine via `podman machine ssh`, verifies `docgen-<version>.json`, and prints the native macOS terminal registration command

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

### Requirement: Operator documentation
The kit's README SHALL describe workflows for native Linux (`x86_64` and `aarch64`), standalone WSL2, Windows Podman machines, and Apple Silicon macOS Podman machines (Model B native terminal workflow, `hull-ref-1+` / `hull-ref-1+`): prerequisites, corporate CA setup and SELinux-safe CA staging, WSL2 native-filesystem guidance, `--machine`, building, registering with printed commands, managing, machine recreation, keeping the kit outside workspaces, and agent usage.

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
- **THEN** it documents running `./build.sh` and the printed sandbox wrapper commands directly from a native macOS terminal (`hull-ref-1+` / `hull-ref-1+`) without manual `podman machine ssh`, `$HOME` / `--volume` path sharing, host CA trust behind proxies, and Podman Machine recreation

#### Scenario: README registration commands pass the location check
- **WHEN** an operator copies a registration example from the README's Linux, Windows, macOS, or smoke-test sections
- **THEN** the example does not change to the home directory before `add`, and states that the command printed by the build is the one to run
