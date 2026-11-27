# Spec Delta

## ADDED Requirements

### Requirement: Print a registration command that the wrappers accept
The registration command printed by `build.sh` and `build.ps1` SHALL change to a registration directory and then run `sandbox-container --container-toolchain add <absolute recipe path>`. The directory SHALL be the kit directory, or the kit's `tests` directory when the kit's parent directory contains the recipe. Paths SHALL be quoted for the target shell.

#### Scenario: Registration command printed on Linux or WSL
- **WHEN** a build finishes on Linux or WSL with the kit at `~/kits/docgen-toolchain` and the default recipe directory
- **THEN** it prints `cd <kit> && sandbox-container --container-toolchain add <recipe>` with both paths absolute and quoted for the shell

#### Scenario: Printed command passes the location check
- **WHEN** the operator runs the printed command, whether or not the wrapper's setup saved the worktree scope
- **THEN** the wrapper's recipe-location check accepts the recipe

#### Scenario: Kit cloned directly in the home directory
- **WHEN** the kit's parent directory contains the recipe, for example the kit at `~/docgen-toolchain` or `C:\Users\me\docgen-toolchain` with the default recipe directory
- **THEN** the printed command enters the kit's `tests` directory

## MODIFIED Requirements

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
- **THEN** it prints `Set-Location -LiteralPath '<registration directory>'` and a command of the form `<wrapper> --container-toolchain add '<absolute Windows path of the recipe>'` on two lines, with apostrophes doubled, naming the sandbox wrappers that can run it, and no registration command with the machine's path of the recipe

### Requirement: Operator documentation
The kit's README SHALL describe, for native Linux, standalone WSL2 distributions, and Windows Podman machines:
- prerequisites, corporate CA setup, and WSL2 native-filesystem guidance;
- distinguishing standalone WSL2 (`build.sh`) from Windows PowerShell (`build.ps1`);
- building, registering with the command that the build prints, verifying, upgrading, removing, image cleanup, machine recreation, and agent usage;
- keeping the kit and recipes outside sandbox workspaces and why.

#### Scenario: First installation from the README
- **WHEN** an operator follows the README on a native Linux host, standalone WSL2 distribution, or Windows host with a Podman machine that meets its prerequisites
- **THEN** `docgen` is registered in the sandbox library and its check passes

#### Scenario: Upgrade while sessions run
- **WHEN** an operator reads the README's upgrade section
- **THEN** it states that registering a new version fails while a session with a container engine is running, and that those sessions must be closed first

#### Scenario: Standalone WSL2 operator chooses the right workflow
- **WHEN** an operator using a standalone WSL2 Linux distribution reads the README
- **THEN** the Linux section explicitly states that it applies to standalone WSL2 Linux distributions, distinguishes that flow (`build.sh`) from Windows PowerShell with Podman machine (`build.ps1`), and instructs keeping the kit, recipes, and test workspace on the native WSL2 Linux filesystem (`~/...`, `~/.config/...`) rather than `/mnt/c` (`drvfs`)

#### Scenario: README registration commands pass the location check
- **WHEN** an operator copies a registration example from the README's Linux, Windows or smoke-test sections
- **THEN** the example does not change to the home directory before `add`, and states that the command printed by the build is the one to run
