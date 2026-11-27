# Spec Delta

## MODIFIED Requirements

### Requirement: Operator documentation
The kit's README SHALL describe, for native Linux, standalone WSL2 distributions, and Windows Podman machines:
- prerequisites, corporate CA setup, and WSL2 native-filesystem guidance;
- distinguishing standalone WSL2 (`build.sh`) from Windows PowerShell (`build.ps1`);
- building, registering, verifying, upgrading, removing, image cleanup, machine recreation, and agent usage;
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

### Requirement: Release risks and smoke tests
The README SHALL list, for the current kit version, each target environment that the kit's own tests do not reproduce, the risk there, and the smoke tests that check it, each with its commands and expected result. The Linux host smoke test SHALL explicitly cover both native Linux hosts and standalone WSL2 Linux distributions.

#### Scenario: Operator before the first installation
- **WHEN** an operator reads the README's release section
- **THEN** it names the sandbox registration on Linux and standalone WSL2, the Windows Podman machine, and Microsoft Word, with a smoke test for each, its commands and its expected result
