## ADDED Requirements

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

## MODIFIED Requirements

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
