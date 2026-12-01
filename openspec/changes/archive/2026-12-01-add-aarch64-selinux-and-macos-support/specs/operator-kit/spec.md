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
- **THEN** `build.sh` inspects the selected machine (`--machine` or `SANDBOX_CONTAINER_MACOS_MACHINE`, default `podman-machine-default`), runs `build.sh --recipe-dir ... --no-register-hint` inside the machine via `podman machine ssh`, verifies `docgen-<version>.json`, and prints the native macOS terminal registration command

### Requirement: Linux engine checks
On Linux, `build.sh` SHALL build with the operator's local rootless Podman. It SHALL refuse to build, with a message naming the problem, when running as root, when the engine is rootful or remote, when `SELinuxEnabled` is unverifiable, or when `--machine` is passed on Linux.

#### Scenario: Rootful engine
- **WHEN** `build.sh` runs as root or against a rootful engine
- **THEN** it exits non-zero before building, stating that the sandbox needs a rootless engine

#### Scenario: Unverifiable SELinux state or --machine on Linux
- **WHEN** `build.sh` runs on Linux with `--machine` or with `podman info` reporting an unverifiable `SELinuxEnabled` value
- **THEN** it exits non-zero before building and reports an actionable diagnostic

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

### Requirement: Operator documentation
The kit's README SHALL describe workflows for native Linux (`x86_64` and `aarch64`), standalone WSL2, Windows Podman machines, and Apple Silicon macOS Podman machines (Model B native terminal workflow, `sandbox-ref-47+` / `sandbox-ref-48+`): prerequisites, corporate CA setup and SELinux-safe CA staging, WSL2 native-filesystem guidance, `--machine`, building, registering with printed commands, managing, machine recreation, keeping the kit outside workspaces, and agent usage.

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
- **THEN** it documents running `./build.sh` and the printed sandbox wrapper commands directly from a native macOS terminal (`sandbox-ref-47+` / `sandbox-ref-48+`) without manual `podman machine ssh`, `$HOME` / `--volume` path sharing, host CA trust behind proxies, and Podman Machine recreation

#### Scenario: README registration commands pass the location check
- **WHEN** an operator copies a registration example from the README's Linux, Windows, macOS, or smoke-test sections
- **THEN** the example does not change to the home directory before `add`, and states that the command printed by the build is the one to run

### Requirement: Release risks and smoke tests
The README SHALL list, for the current kit version, each target environment that the kit's own tests do not reproduce, the risk there, and the smoke tests that check it, each with its commands and expected result. This SHALL cover native Linux and standalone WSL2, Windows Podman machine, macOS Apple Silicon Podman machine, and Microsoft Word.

#### Scenario: Operator before the first installation
- **WHEN** an operator reads the README's release section
- **THEN** it names the sandbox registration on Linux and standalone WSL2, the Windows Podman machine, the macOS Apple Silicon Podman machine, and Microsoft Word, with a smoke test for each, its commands and its expected result
