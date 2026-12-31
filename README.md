# docgen-toolchain

A kit that builds `localhost/docgen:<version>`, a container image for
generating customer documents from Word templates, and registers it as a
toolchain in the offline sandbox (`hull-core` and its sibling
wrappers).

The image provides Python 3.12 with python-docx, ruamel.yaml, jsonschema,
Jinja2, pypdf, openpyxl, pytest and ruff; headless LibreOffice Writer;
poppler-utils; make; and fonts metric-compatible with Arial, Times New Roman,
Courier New, Calibri and Cambria. Agents run it through the sandbox session's
container engine, without network.

There is no image registry: each operator builds the image from this kit, and
the build writes the sandbox recipe for that image.

## Architecture status

| Target Linux architecture | Base OCI index | APT snapshot | Python lock | Status |
| --- | --- | --- | --- | --- |
| `x86_64` (`amd64`) | `ubuntu@sha256:b70dd3c4...` (`linux/amd64`) | `20261220T000000Z` (`binary-amd64`) | `image/requirements.lock` | Reviewed and pinned (`1.1.0`) |
| `aarch64` (`arm64`) | `ubuntu@sha256:b70dd3c4...` (`linux/arm64/v8`) | `20261220T000000Z` (`binary-arm64`) | `image/requirements.lock` | Reviewed and pinned (`1.1.0`) |

> Before relying on a new kit version, run the smoke tests in
> [Release risks and smoke tests](#release-risks-and-smoke-tests): the kit's
> own tests cannot reproduce every target environment.

## Operators

An operator builds the image once per kit version and registers it in the
sandbox toolchain library. Every sandbox wrapper shares that library.

```
 kit (this repository)        build.sh / build.ps1             sandbox
 +------------------+   +-----------------------------+   +-------------------------+
 | Containerfile    |-->| podman build                |   | --hull-toolchain   |
 | locks, scripts   |   |   localhost/docgen:<version>|-->|   add <recipe>          |
 +------------------+   | recipe with the image ID,   |   | copies the image, runs  |
                        |   written outside the kit   |   | selftest offline        |
                        +-----------------------------+   +-------------------------+
```

**Keep the kit and the recipes outside every sandbox workspace.**
- The build runs on the host with network access. If an agent could edit the
  kit, a session could change what the host downloads and runs.
- The sandbox refuses a recipe file inside a session's writable mounts. Keep
  the kit in a kit directory next to your projects, not inside one.
- The build writes the recipe to your configuration directory, never inside
  the kit.

**On macOS and Windows the image must be built in the wrappers' `hull`
machine.** The wrappers run in a dedicated rootless Podman machine named
`hull`, and `--hull-toolchain add` looks for the local image in that machine's
engine. An image built in another machine, such as `podman-machine-default`,
is not visible there, and `add` stops with `The host engine has no local image
sha256:...`: stop the other machine, build again, which builds in `hull` and
rewrites the recipe with the new image ID, then run the printed `add` again.

The wrappers start `hull` for a session and stop it when the last session ends.
The build joins the same machine lease, as hull describes it for host tools
in [docs/templates/macos.md.tmpl](https://github.com/yarilc/hull/blob/main/docs/templates/macos.md.tmpl)
and [docs/templates/windows.md.tmpl](https://github.com/yarilc/hull/blob/main/docs/templates/windows.md.tmpl)
(section "Machine lease for host tools"):
- it refuses while another Podman machine runs, and never stops that machine;
- it refuses a missing or rootful `hull`;
- it starts `hull` when it is stopped, and stops it again when the build ends and no wrapper session or other tool uses it;
- a wrapper session open during the build shares the machine, and keeps it running if the build ends first.

The printed `--hull-toolchain add` then starts and stops `hull` again on its
own. If you close the terminal or console during a build, `hull` may stay
running until the next wrapper session or build ends.

### Releases

Install the kit from its [GitHub Releases](https://github.com/yarilc/docgen-toolchain/releases), not from a clone: `main` can hold changes that no release has smoke-tested yet. Each release publishes the kit in two formats, `docgen-toolchain-vX.Y.Z.tar.gz` and `docgen-toolchain-vX.Y.Z.zip`, with `SHA256SUMS` and a build provenance attestation for each archive. The archive holds everything the operator steps below use; tests, planning files, CI configuration and the maintainer files `Makefile` and `ruff.toml` stay in the repository.

The steps below install version `1.1.0`, the version of this README. Before you run the archive's files, verify both:
- **Checksum:** detects a damaged or incomplete download.
- **Attestation:** `gh attestation verify` checks, with the [GitHub CLI](https://cli.github.com/), that the archive was built by this repository's release workflow. If you cannot install the GitHub CLI, the checksum alone still detects a damaged download, but it does not prove where the archive came from.

Each archive extracts into its own versioned directory, such as `docgen-toolchain-v1.1.0/`. Extract it under a kit directory such as `~/kits/` or `C:\Kits\`, never directly in your home directory: `build.sh` and `build.ps1` stop there and ask you to move the kit into a subdirectory.

### Linux and WSL

Use this workflow on a native Linux host (`x86_64` or `aarch64`) or inside a
standalone WSL2 Linux distribution (for example Ubuntu in WSL2) that runs its
own rootless Podman engine and Linux sandbox wrapper. On Apple Silicon macOS,
where the sandbox runs in the `hull` Podman Machine of Homebrew `podman`, follow
[macOS (Apple Silicon Podman Machine)](#macos-apple-silicon-podman-machine).
If you run the sandbox from Windows PowerShell, with `podman.exe` and its
WSL-backed `hull` Podman machine, follow [Windows](#windows).

Prerequisites:
- rootless Podman, the engine the sandbox uses: run the build as your own
  user, not root;
- Python 3 on the host (also required by the sandbox wrappers);
- network access to `snapshot.ubuntu.com`, `pypi.org`, `files.pythonhosted.org`
  and Docker Hub, during the build only;
- about 1 GB of disk for each image version;
- a sandbox wrapper installed with `--hull-setup`;
- on standalone WSL2, keep the kit, the recipe directory and your test
  workspaces on the native WSL2 Linux filesystem (`~/...`, `~/.config/...`)
  rather than under `/mnt/c` (`drvfs`): `drvfs` is slower, ignores Unix
  permission bits, and risks CRLF line-ending conversion from Windows tools.

On a network that re-signs TLS, the build trusts the system CA bundle, or the
one you pass with `--ca-bundle`. For every Linux build, `build.sh` stages a
`0400` copy of the CA bundle inside a newly created private `0700` temporary
directory (labeled `container_file_t:s0` on SELinux-enforcing hosts) and
removes it immediately after `podman build`, so custom CA bundles under `$HOME`
work on SELinux-enforcing hosts without modifying or relabeling your file.

#### Install from a release

Download the release into `~/kits`, verify it and extract it:

```bash
mkdir -p ~/kits && cd ~/kits
curl -fLO https://github.com/yarilc/docgen-toolchain/releases/download/v1.1.0/docgen-toolchain-v1.1.0.tar.gz
curl -fLO https://github.com/yarilc/docgen-toolchain/releases/download/v1.1.0/SHA256SUMS
grep ' docgen-toolchain-v1.1.0.tar.gz$' SHA256SUMS | sha256sum -c -
gh attestation verify docgen-toolchain-v1.1.0.tar.gz --repo yarilc/docgen-toolchain \
  --signer-workflow yarilc/docgen-toolchain/.github/workflows/release.yml
tar -xzf docgen-toolchain-v1.1.0.tar.gz
```

Then build from the extracted directory:

```bash
cd ~/kits/docgen-toolchain-v1.1.0
./build.sh                                  # or: ./build.sh --ca-bundle /path/to/corporate-ca.pem
```

`build.sh` refuses a rootful engine, an unverifiable SELinux state, `--machine`
on Linux, and a remote engine (`CONTAINER_CONNECTION`, or a `CONTAINER_HOST`
that is not a local `unix://` socket): the image must land in the storage where
the sandbox looks for it. When it finishes, it prints
the recipe path, by default
`${XDG_CONFIG_HOME:-~/.config}/docgen-toolchain/docgen-<version>.json` (choose
another directory outside the kit with `--recipe-dir DIR`), and the
registration command. Run that command as printed. For the kit above it
reads:

```bash
cd /home/me/kits/docgen-toolchain-v1.1.0 && hull-core --hull-toolchain add /home/me/.config/docgen-toolchain/docgen-1.1.0.json
```

Do not run it from `~`: `--hull-toolchain add` refuses a recipe inside the
directory it runs from (or inside that directory's parent, when setup saved the
worktree scope), and the recipe directory is inside your home directory. The
printed command enters the kit directory instead.

`--no-register-hint` leaves the recipe path and the registration command out of
the final message. `build.ps1` and the macOS build pass it inside the machine.

Any wrapper works: `hull-core`, `hull-amber`, `hull-cobalt`,
`hull-jade`, `hull-opal`, `hull-quartz` or `hull-slate`. They share
the library. `add` copies the image into the library's image store, runs
`selftest` in it without network, and lists `docgen` in
`/toolchains/toolchains.md` for agents. Sessions started afterwards get a
container engine that can run the image.

Managing the toolchain:

```bash
hull-core --hull-toolchain list            # installed toolchains
hull-core --hull-toolchain verify docgen   # run selftest again
hull-core --hull-toolchain remove docgen   # remove it and its image
```

- **Upgrading.** Install the new release next to the current one, as above,
  for example into `~/kits/docgen-toolchain-vX.Y.Z/` or `C:\Kits\docgen-toolchain-vX.Y.Z\`, run its
  `./build.sh` or `.\build.ps1`, and register the new recipe,
  `docgen-<new version>.json`. Keep the previous directory until you no
  longer need to roll back, then delete it with its archive. The toolchain keeps
  its name, so the new version replaces the old one. Replacing or removing it
  deletes the old image from the library. The sandbox refuses that while any
  session with a container engine is running, so close those sessions first.
- **Rolling back.** Register the previous version's recipe again. If you
  removed its image from Podman, run the build again in the previous
  version's directory, then its printed command.
- **Cleaning up old images.** The library keeps its own copy of each image.
  After registering a new version, you can remove the old one from your
  Podman storage with `podman rmi localhost/docgen:<old version>`.

### Windows

Use this workflow from Windows PowerShell when the sandbox runs in the
WSL-backed `hull` Podman machine of `podman.exe`. If you run rootless Podman
and a Linux sandbox wrapper natively inside a standalone WSL2 Linux
distribution instead, follow [Linux and WSL](#linux-and-wsl).

Prerequisites:
- the dedicated rootless `hull` Podman machine (WSL provider) that a hull
  wrapper's `--hull-install` or `--hull-setup` creates; it may be stopped,
  but `podman-machine-default` and any other machine must be stopped;
- Windows PowerShell 5.1 or PowerShell 7, with a policy that allows local
  scripts, for example `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`;
- the kit and the recipe directory on a local drive: the machine sees `C:\`
  as `/mnt/c`, and does not see network drives or UNC paths;
- the same network access and disk space as on Linux.

On a network that re-signs TLS, the build trusts the machine's CA bundle,
both to pull the base image and for the downloads inside the build. Enable
host CA trust in `--hull-install` / `--hull-setup`, which imports the Windows
certificates into the `hull` machine with Podman 6.0+, or let Podman import
them once by hand while no sandbox session is running:

```powershell
podman machine stop hull
podman machine set hull --import-native-ca
podman machine start hull
```

#### Install from a release

From PowerShell, download the release into `C:\Kits`, outside every project, compare the archive with its `SHA256SUMS` line, verify its attestation and extract it. The archive holds the kit's files with LF line endings, and `Expand-Archive` keeps them:

```powershell
New-Item -ItemType Directory -Force -Path C:\Kits | Out-Null
Set-Location -LiteralPath C:\Kits
Invoke-WebRequest -UseBasicParsing -OutFile docgen-toolchain-v1.1.0.zip -Uri https://github.com/yarilc/docgen-toolchain/releases/download/v1.1.0/docgen-toolchain-v1.1.0.zip
Invoke-WebRequest -UseBasicParsing -OutFile SHA256SUMS -Uri https://github.com/yarilc/docgen-toolchain/releases/download/v1.1.0/SHA256SUMS
$hash = (Get-FileHash -Algorithm SHA256 -LiteralPath docgen-toolchain-v1.1.0.zip).Hash.ToLowerInvariant()
if (-not (Get-Content -LiteralPath SHA256SUMS | Where-Object { $_ -eq "$hash  docgen-toolchain-v1.1.0.zip" })) { throw 'docgen-toolchain-v1.1.0.zip does not match SHA256SUMS' }
gh attestation verify docgen-toolchain-v1.1.0.zip --repo yarilc/docgen-toolchain --signer-workflow yarilc/docgen-toolchain/.github/workflows/release.yml
Expand-Archive -LiteralPath docgen-toolchain-v1.1.0.zip -DestinationPath C:\Kits
```

If you downloaded the archive with a browser instead, Windows marks the extracted scripts as downloaded from the internet and `RemoteSigned` refuses to run them. After verifying the archive, unblock them once:

```powershell
Get-ChildItem -LiteralPath C:\Kits\docgen-toolchain-v1.1.0 -Recurse | Unblock-File
```

Then build from PowerShell in the extracted directory:

```powershell
Set-Location -LiteralPath C:\Kits\docgen-toolchain-v1.1.0
.\build.ps1
```

`build.ps1` runs the kit's `build.sh` inside the machine with
`podman machine ssh`, as the machine's user. The build is therefore the Linux
one, in the machine's rootless engine where the sandbox runs, and `build.sh`
refuses root and a rootful engine. The machine is `hull`, or the one that
`$env:HULL_CORE_WINDOWS_MACHINE` names; choose another with `-Machine`.
`build.ps1` joins the machine lease: it starts a stopped machine for the build
and stops it again afterwards when nothing else uses it. Before building it
refuses another running machine, a missing or rootful one, and a kit or recipe
directory that is not on a drive letter.

The build writes the recipe to `%LOCALAPPDATA%\docgen-toolchain\`, or to
`-RecipeDir`, and prints the registration commands with Windows paths. Run both
lines as printed. For the kit above they read:

```powershell
Set-Location -LiteralPath 'C:\Kits\docgen-toolchain-v1.1.0'
hull-core --hull-toolchain add 'C:\Users\me\AppData\Local\docgen-toolchain\docgen-1.1.0.json'
```

On Windows the build sets the read-only attribute on each toolchain recipe it publishes, because the sandbox sees DrvFS files without it as group- and world-writable and refuses them; run the printed `--hull-toolchain add` command as is, without changing attributes or permissions. A rebuild replaces a read-only recipe and leaves the new one read-only; if the build fails, an existing recipe keeps its attribute.

Do not run them from your home folder, which contains `%LOCALAPPDATA%`: the
wrappers refuse a recipe inside the directory they run from. The printed
commands enter the kit folder instead.

Listing, verifying, upgrading, rolling back and removing work as on Linux,
from PowerShell.

**After the Podman machine is recreated**, the sandbox's toolchain library and
the machine's images are gone. Run `--hull-setup` again for the sandbox,
then `.\build.ps1` and the printed `add` command.

A kit file converted to CRLF fails the build and names the file. Restore the
LF line endings, for example by extracting the release archive again.

### macOS (Apple Silicon Podman Machine)

Use this workflow from a native macOS terminal (`zsh` or `bash`) on Apple
Silicon (`arm64` / `aarch64`) with a managed sandbox command.

Prerequisites:
- the dedicated rootless `hull` Podman Machine that a hull wrapper's
  `--hull-setup` creates; `hull` may be stopped, but
  `podman-machine-default` and any other machine must be stopped;
- Python 3 on macOS (also required by the sandbox wrapper);
- keep the kit and `--recipe-dir` under a host path shared with the
  Podman Machine at the same absolute path (such as
  `~/kits/docgen-toolchain-v1.1.0` and the default `~/.config/docgen-toolchain`, or an
  explicitly shared `--volume`), outside every sandbox workspace;
- network access to `snapshot.ubuntu.com`, `pypi.org`, `files.pythonhosted.org`,
  and Docker Hub from the Podman Machine during the build (behind a
  TLS-intercepting proxy, enable host CA trust in `--hull-setup`, which
  imports the macOS CAs into `hull`, or pass `--ca-bundle` on a shared path).

#### Install from a release

From a native macOS terminal, download the release into `~/kits`, verify it and extract it (macOS uses `shasum -a 256` for the checksum):

```bash
mkdir -p ~/kits && cd ~/kits
curl -fLO https://github.com/yarilc/docgen-toolchain/releases/download/v1.1.0/docgen-toolchain-v1.1.0.tar.gz
curl -fLO https://github.com/yarilc/docgen-toolchain/releases/download/v1.1.0/SHA256SUMS
grep ' docgen-toolchain-v1.1.0.tar.gz$' SHA256SUMS | shasum -a 256 -c -
gh attestation verify docgen-toolchain-v1.1.0.tar.gz --repo yarilc/docgen-toolchain \
  --signer-workflow yarilc/docgen-toolchain/.github/workflows/release.yml
tar -xzf docgen-toolchain-v1.1.0.tar.gz
```

Then build from the extracted directory:

```bash
cd ~/kits/docgen-toolchain-v1.1.0
./build.sh
```

`build.sh` automatically detects `Darwin`, joins the machine lease of the
selected rootless Podman Machine (`--machine`, defaulting to
`$HULL_CORE_MACOS_MACHINE` or `hull`) with `tools/machine_lease.py`, starting
it when it is stopped, delegates the native `aarch64` build inside the machine
automatically (with SELinux-safe CA staging), stops the machine again when no
wrapper session uses it, writes
`docgen-1.1.0.json` under `~/.config/docgen-toolchain`, and prints the exact
command to run directly from your macOS terminal — no manual
`podman machine ssh` is required. Run the printed `--hull-toolchain add`
command with any configured sandbox wrapper (`hull-core`,
`hull-amber`, `hull-jade`, etc.), never from `~`.

**After the Podman Machine is recreated**, the sandbox's toolchain library and
the machine's images are gone. Rerun `--hull-setup`,
then rerun `./build.sh` and the printed `--hull-toolchain add` command.

## Release risks and smoke tests

Kit version 1.1.0. The kit's own tests run the image, `docgen-pdf`,
`selftest`, the recipe and both build scripts: the scripts against a fake
`podman`, the image in a sandbox session's container engine. Four target
environments cannot be reproduced there. Run the smoke tests below in each
before relying on a new kit version. A failure is fixed by a new change of
the kit; report it with the command's output.

### Linux or WSL host with a sandbox installation

**Risk:** the sandbox's `add` does not find the local image, or its offline
check fails in the real engine, for example because of the session's budgets
or security policy.

On a native Linux host or inside a standalone WSL2 Linux distribution (with the
kit, recipe directory and test project directory on the native Linux
filesystem, for example under `~/`), run on the host and then in a new offline
session started from that test project directory:

```bash
./build.sh
# the registration command that build.sh printed, for a kit extracted in ~/kits:
cd ~/kits/docgen-toolchain-v1.1.0 && hull-core --hull-toolchain add ~/.config/docgen-toolchain/docgen-1.1.0.json

# in the session
grep -A4 '^## docgen' /toolchains/toolchains.md
podman run --rm --network=none localhost/docgen:1.1.0 selftest
podman run --rm --network=none -v "$PWD:$PWD" -w "$PWD" localhost/docgen:1.1.0 sh -c \
    'python /opt/docgen/selftest/make_reference.py smoke.docx && docgen-pdf smoke.docx --pdf smoke.pdf --docx smoke-out.docx'
ls -l smoke.pdf smoke-out.docx
```

**Expected:**
- `add` ends without an error, after its check;
- `toolchains.md` lists `docgen 1.1.0` with the image `localhost/docgen:1.1.0`
  and its notes;
- `selftest` prints `selftest passed`;
- `smoke.pdf` and `smoke-out.docx` exist and belong to the session user
  (`id -un`).

### Windows Podman machine

**Risk:**
- with a Podman version or machine setup other than the verified one (Podman
  6.1.4), the shell of `podman machine ssh` runs outside the namespaces of
  the sandbox's engine: `add` then reports that the host engine has no local
  image with that ID;
- `podman machine ssh` does not return the exit status of the command it
  runs: `build.ps1` then detects a failed build only because the recipe was
  not rewritten;
- Windows PowerShell 5.1 or PowerShell 7 passes the build command to
  `podman.exe` differently from the kit's tests, which run on Linux: a path
  with a space or an apostrophe then breaks the build.

From PowerShell, in each PowerShell version that operators use, then the
session checks of the Linux or WSL smoke test in a new offline session started
from a project on a Windows drive:

```powershell
.\build.ps1
.\build.ps1 -RecipeDir "$env:TEMP\docgen smoke's recipes"
Get-ChildItem "$env:TEMP\docgen smoke's recipes"; Remove-Item -Recurse "$env:TEMP\docgen smoke's recipes"
podman machine start hull; podman machine ssh hull false; $LASTEXITCODE; podman machine stop hull
# the two lines that the first .\build.ps1 printed, for a kit extracted in C:\Kits:
Set-Location -LiteralPath 'C:\Kits\docgen-toolchain-v1.1.0'
hull-core --hull-toolchain add "$env:LOCALAPPDATA\docgen-toolchain\docgen-1.1.0.json"
```

**Expected:**
- with no wrapper session open, each `build.ps1` run starts `hull` and stops it
  again when it ends;
- each `build.ps1` run prints one `Set-Location -LiteralPath` line, with the
  kit's path, and a single registration command, with the recipe's Windows
  path; the second run takes seconds, from the build cache;
- `Get-ChildItem` lists `docgen-1.1.0.json`;
- `$LASTEXITCODE` is not `0`;
- `add` ends without an error;
- the session checks give the results of the Linux or WSL smoke test.

### macOS Apple Silicon Podman machine

**Risk:**
- LibreOffice `aarch64` layout or font rasterization can differ slightly from
  the `x86_64` reference page breaks recorded in `image/selftest/expected.json`,
  or SELinux `Enforcing` on Fedora CoreOS can interfere with host-mounted CA
  staging or toolchain verification.

From a native macOS terminal in the shared kit directory (`~/kits/docgen-toolchain-v1.1.0`),
then in a new offline session started from a shared test project directory:

```bash
./build.sh
# the registration command that build.sh printed, for a kit extracted in ~/kits:
cd ~/kits/docgen-toolchain-v1.1.0 && hull-core --hull-toolchain add ~/.config/docgen-toolchain/docgen-1.1.0.json

# in the session
grep -A4 '^## docgen' /toolchains/toolchains.md
podman run --rm --network=none localhost/docgen:1.1.0 selftest
```

**Expected:**
- with no wrapper session open, `./build.sh` starts `hull` and stops it again
  when it ends;
- `./build.sh` builds a native `aarch64` `localhost/docgen:1.1.0` inside the
  Podman Machine without manual `podman machine ssh` and prints one macOS
  registration command;
- `add` ends without an error after running `selftest` offline;
- `selftest` prints `selftest passed` inside an offline session.

### Microsoft Word

**Risk:** Word rejects or repairs the DOCX deliverable, or its table of
contents links do not work. LibreOffice reads the kit's DOCX output in the
tests; Word does not.

Open `smoke-out.docx`, written by either smoke test above, in Word.

**Expected:**
- Word opens it without reporting unreadable content or offering a repair;
- the table of contents lists 60 entries with page numbers;
- Ctrl+click on `3 Incident management` jumps to that heading;
- the header reads `Self-test: docgen reference document for Reference
  Customer`, and the footer shows page numbers.

Page numbers that differ from Word's own pagination are the documented limit
of [docgen-pdf](#docgen-pdf), not a failure.

## Agents

Once the operator has registered the toolchain, `/toolchains/toolchains.md`
in a sandbox session lists `docgen` with its image and these instructions.
The session has a private container engine; run every project command in the
image, with the workspace mounted at the same path and no network:

```bash
podman run --rm --network=none -v "$PWD:$PWD" -w "$PWD" localhost/docgen:<version> make <target>
```

For example `make validate` or `make build CUSTOMER=<name>`, as the docgen
project's Makefile defines them. `<version>` is the version that
`toolchains.md` shows.

- **Contents:**
  - Python 3.12 with python-docx, ruamel.yaml, jsonschema, Jinja2, pypdf,
    openpyxl, pytest and ruff;
  - headless LibreOffice Writer;
  - poppler-utils: `pdftotext`, `pdftoppm`, `pdffonts`;
  - make;
  - fonts metric-compatible with Arial, Times New Roman, Courier New, Calibri
    and Cambria.

  `/opt/docgen/manifest.json` lists every package and library version.
- **Nothing can be installed:** the image has no network and pip downloads
  nothing. Ask the operator for a new docgen version when a library or tool is
  missing.
- **Files:** what the image writes in the workspace belongs to the session
  user. Each `podman run` starts from a clean container.

### docgen-pdf

python-docx writes the document body, but cannot compute a table of contents
or field results. `docgen-pdf` does it with LibreOffice and writes the
deliverables:

```bash
docgen-pdf build/report.docx --pdf out/report.pdf                       # the PDF only
docgen-pdf build/report.docx --pdf out/report.pdf --docx out/report.docx # PDF and DOCX
docgen-pdf build/report.docx --pdf out/report.pdf --timeout 300         # allow a long document more time
```

- **The input is never modified.**
- **What gets updated:** every table of contents and every field. With
  `--docx`, the DOCX is the input with only these parts replaced by the
  values in the PDF:
  - the table of contents entries;
  - `PAGEREF` results;
  - `DOCPROPERTY` results.

  The template's styles, page setup, headers, footers, document properties
  and content controls stay as they are.
- **Fields with `--docx`:**
  - supported: `TOC` (switches `\o`, `\h`, `\z`, `\u`), `PAGEREF` and
    `DOCPROPERTY`;
  - left for Word to compute: `PAGE`, `NUMPAGES`, `SECTIONPAGES`, `DATE` and
    `TIME`;
  - any other field (for example `SEQ` figure numbers), or another TOC switch,
    fails the run and names it. Without `--docx`, the PDF accepts every
    field.
- **`DOCPROPERTY`** values come from the document's core and custom
  properties. A property that the document lacks fails the run.
- **All or nothing:** outputs appear only when every requested output is
  complete; a failed run leaves earlier files untouched. LibreOffice runs with
  a private profile outside the workspace, so parallel runs (`make -j`) do not
  interfere.
- **Timeout:** the default is 120 seconds. When it expires, LibreOffice is
  stopped and nothing is written.

**Pagination in Word.** The page numbers come from LibreOffice's layout. The
metric-compatible fonts keep it close to Word's, but the two programs can
still break pages differently, for example around tables or widow control.
The PDF and the DOCX always agree with each other. If someone updates the
table of contents in Word, Word recomputes it with its own layout, and a
number can change.

## Maintainers: working from a clone

Kit maintainers work from a clone of `main`, which can hold unreleased changes:

```bash
git clone https://github.com/yarilc/docgen-toolchain.git ~/kits/docgen-toolchain
cd ~/kits/docgen-toolchain
```

Update the clone with `git pull`. The repository's `.gitattributes` keeps the
kit's files LF even with `core.autocrlf=true`. The build prints a registration
command that enters the kit's `tests` directory when a clone sits directly in
your home directory.

Make targets, run from the clone's root on a native Linux host or inside a
standalone WSL2 Linux distribution with rootless Podman (keep the clone on
the native WSL2 Linux filesystem rather than `/mnt/c`):

| Target | Purpose |
| --- | --- |
| `make image` | Build the image and write its recipe, as an operator would |
| `make test` | Run the in-image test suites without network |
| `make test-host` | Run the build checks that need Podman on the host: CRLF and altered-hash refusals, no CA in the image, identical contents of two builds (several minutes) |
| `make test-windows` | Run the logic tests of `build.ps1` with a fake `podman.exe`, whose `machine ssh` runs the real `build.sh` against a fake `podman`; needs PowerShell 7 (`pwsh`) and a non-root user |
| `make lint` | Lint the shell scripts and the Python code |
| `make lock` | Regenerate `image/requirements.lock` from `image/requirements.in` (needs network) |

The tests of `build.sh`, `tools/machine_lease.py` and `build.ps1` run a fake
`podman` from a temporary directory. Where that directory is mounted `noexec`,
as in a sandbox session, point a variable to a directory that allows execution:
the Python host tests of `build.sh` and `tools/machine_lease.py`
(`tests/host/test_build_sh.py` and `tests/host/test_machine_lease.py`) read
`DOCGEN_TEST_TMPDIR`, or else `HULL_TEST_TMPDIR`; the `build.ps1` tests
(`tests/windows/build_ps1_tests.ps1`) read `DOCGEN_TEST_TMPDIR` only.
`HULL_REFERENCE_CHECKOUT`, set for `make test` or for `tests/host`, names a
`hull` checkout: its `validate_recipe` checks the generated recipe, its
wrapper's location check runs on the printed command, and the lease tests
compare the helper with its macOS machine code.
`tests/test_readme.py` uses pytest, so it runs with `make test` in the image. It
is therefore not in the `unit` list of `release.json`, which CI runs with
`unittest` on the host.

Check `build.ps1` with PSScriptAnalyzer at warning level, for example in the
PowerShell image of `hull`'s `tools/powershell.sh`. Run the
`build.ps1` tests in that image as your own user
(`--user "$(id -u):$(id -g)"`): `build.sh` refuses root.

### What pins the image

Every build of one kit version installs the same contents because three
inputs are pinned:

| Input | Where | Pinned by |
| --- | --- | --- |
| Ubuntu 24.04 base image | `Containerfile`, `ARG BASE_DIGEST` | multi-arch OCI index digest (`linux/amd64`, `linux/arm64/v8`) |
| Ubuntu packages | `Containerfile`, `ARG SNAPSHOT`; the list in `image/apt-packages.txt` | a `snapshot.ubuntu.com` timestamp (`binary-amd64` and `binary-arm64`) |
| Python distributions | `image/requirements.lock`, generated from `image/requirements.in` | version and SHA-256 of every wheel (`x86_64`, `aarch64`, and pure-Python); see [Regenerating the lock](#regenerating-the-lock) |

The build reads the packages only from the snapshot, and installs only the
wheels in the lock, each checked against its hash. `/opt/docgen/manifest.json`
in the image records the result.

### Regenerating the lock

Edit `image/requirements.in`, then:

```bash
make lock                    # resolve new requirements; keep the versions already pinned
tools/lock.sh --upgrade      # move every distribution to its newest version
tools/lock.sh --ca-bundle /path/to/corporate-ca.pem   # behind a TLS-intercepting proxy
```

`tools/lock.sh` runs `uv` from a digest-pinned image and resolves the versions
for CPython 3.12 on x86_64 Linux with glibc 2.39 (Ubuntu 24.04). A rerun without
changes rewrites the same file.

With `--generate-hashes`, `uv` records the hash of every published file of each
resolved version, so the lock also covers the `aarch64` and pure-Python wheels
that the `aarch64` build installs. The `Containerfile` installs with
`pip install --require-hashes --only-binary=:all: --no-deps`. A distribution
whose resolved version has no `aarch64` wheel therefore makes the `aarch64`
build fail at the install step: it can never fall back to an unhashed file or
to a source build.

### Moving to a newer base image or package snapshot

1. Find the current base image digest and write it to `ARG BASE_DIGEST` in
   the `Containerfile`:

   ```bash
   podman pull docker.io/library/ubuntu:24.04
   podman image inspect --format '{{.Digest}}' docker.io/library/ubuntu:24.04
   ```

2. Choose a snapshot timestamp (`YYYYMMDDTHHMMSSZ`, UTC), check that the
   snapshot exists, and write it to `ARG SNAPSHOT`:

   ```bash
   curl -fsSI https://snapshot.ubuntu.com/ubuntu/20261220T000000Z/dists/noble-updates/InRelease
   ```

3. Bump `VERSION`, then rebuild and check:

   ```bash
   make image test lint test-host
   ```

4. Record the self-test's expected values again, because a new LibreOffice or
   new fonts can move page breaks (see [Self-test](#self-test)).

### Self-test

`selftest` in the image is the toolchain's acceptance check: the sandbox runs
it, without network, when an operator registers the recipe, and maintainers
run it after every change. It prints one line per check and exits 0 only when
all of them pass:

- the Python libraries, with pypdf using cryptography, and UNO for the system
  Python;
- the document tools;
- the font matching: Arial, Times New Roman, Courier New, Calibri and Cambria
  to Liberation Sans, Liberation Serif, Liberation Mono, Carlito and Caladea;
- rendering the reference document, built by `image/selftest/make_reference.py`,
  to a PDF and a DOCX with `docgen-pdf`;
- the number of pages and the table of contents of both outputs against
  `image/selftest/expected.json`; a difference names the heading and the
  expected and actual pages;
- the document properties in the header, and the fonts embedded in the PDF;
- reading the PDF back after encrypting it with AES-128 and AES-256 and an
  empty user password, with pypdf and `pdftotext`.

```bash
podman run --rm --network=none localhost/docgen:$(cat VERSION) selftest
```

`expected.json` holds the pages that this kit version's LibreOffice and fonts
produce. Record it again after changing the reference document, the packages
or the fonts:

```bash
make image                    # build the image with the changed inputs
tools/record-expected.sh      # write image/selftest/expected.json from that image
make image test               # the image contains expected.json: rebuild, then test
```

Recording twice from the same image writes the same file. Review the diff of
`expected.json` before committing: it shows each heading that moved.

### Releasing

A release bumps `VERSION` and updates this README's release names, download
paths and printed examples to the new version in the same commit: the release
packaging refuses a README that names another version.

Before a version is tagged, an operator runs the offline smoke tests
(the session smoke test in [Release risks and smoke tests](#release-risks-and-smoke-tests)) in Hull sessions on x86_64 and on aarch64 and records both runs in
`release-smoke.json`, committing only that file on the tested commit. The
release workflow publishes nothing unless that record confirms the tagged
version on both architectures with no other change since the tested commit.
The shared release files come from hull; see its `docs/propagation.md`,
section "Toolchain kits".

## License

MIT; see [LICENSE](LICENSE).
