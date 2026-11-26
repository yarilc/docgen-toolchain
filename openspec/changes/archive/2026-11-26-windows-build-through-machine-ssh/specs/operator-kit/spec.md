# Spec Delta

## MODIFIED Requirements

### Requirement: Windows build in the sandbox's engine
`build.ps1` SHALL build by running the kit's `build.sh` in the Podman
machine through `podman machine ssh`: `podman-machine-default` by default,
or a machine named by a parameter. The build SHALL run as the machine's
user, in the rootless engine whose storage the sandbox toolchain command
reads, with the engine checks of `build.sh`. Before building, `build.ps1`
SHALL refuse a machine that is missing or not running, and a kit or recipe
directory that is not on a drive letter.

#### Scenario: Image visible to the sandbox
- **WHEN** `build.ps1` has built the image and the operator registers the written recipe with the sandbox toolchain command from PowerShell
- **THEN** the sandbox finds the image by the ID in the recipe and copies it into the toolchain library

#### Scenario: Rootful machine
- **WHEN** the machine's engine is rootful, or its shell runs as root
- **THEN** the build stops before building and states that the sandbox needs a rootless engine

#### Scenario: Machine stopped
- **WHEN** the Podman machine is not running
- **THEN** `build.ps1` stops before building and tells the operator to start the machine with Podman Desktop or `podman machine start`

#### Scenario: Paths with spaces and apostrophes
- **WHEN** the paths of the kit and of the recipe directory contain spaces and apostrophes
- **THEN** the build in the machine receives both paths unchanged, and the recipe is written in the chosen directory

#### Scenario: Path not on a drive letter
- **WHEN** the kit or the recipe directory is a UNC path such as `\\server\share\kits`
- **THEN** `build.ps1` stops before building, stating that the machine reaches Windows files only through drive letters

#### Scenario: Build failure in the machine
- **WHEN** `build.sh` fails in the machine
- **THEN** `build.ps1` exits non-zero, states that the build failed, and prints no registration command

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
- **THEN** it prints a command of the form `<wrapper> --container-toolchain add <absolute Windows path of the recipe>`, naming the sandbox wrappers that can run it, and no registration command with the machine's path of the recipe

## REMOVED Requirements

### Requirement: Corporate CA for build downloads
**Reason**: On Windows, the build no longer exports the Windows trusted root
stores to a temporary file: `podman.exe build` could not pass that file to the
machine as a build secret, and the build now runs in the machine. Replaced by
"CA bundle for build downloads", which keeps the Linux behaviour.
**Migration**: On a network that re-signs TLS, import the Windows certificates
into the Podman machine once, with the machine stopped:
`podman machine set --import-native-ca`. The README already required this
step for pulling the base image.

## ADDED Requirements

### Requirement: CA bundle for build downloads
Every build SHALL trust a CA bundle for its downloads and pass it to the
image build as a build secret:
- on Linux: the host's system bundle by default, or a file the operator
  names;
- on Windows: the system bundle of the Podman machine, which holds the
  Windows trusted root certificates once the operator imports them with
  `podman machine set --import-native-ca`.

#### Scenario: Network that re-signs TLS
- **WHEN** the operator's network re-signs TLS with a corporate CA that the Linux host, or the Podman machine on Windows, trusts
- **THEN** the package and Python downloads of the build succeed

#### Scenario: Windows build uses the machine's bundle
- **WHEN** `build.ps1` runs
- **THEN** the build in the machine uses the machine's system bundle, and `build.ps1` writes no certificate file on Windows
