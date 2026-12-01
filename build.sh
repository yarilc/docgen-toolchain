#!/usr/bin/env bash
# Build the docgen image with the operator's rootless Podman engine (directly on
# Linux/WSL2, or inside the running Podman Machine on macOS), then write its
# sandbox toolchain recipe outside the kit (README.md, Operators).
#
# Usage: ./build.sh [--machine NAME] [--recipe-dir DIR] [--ca-bundle FILE] [--no-register-hint]
#
#   --machine NAME       Podman Machine name on macOS
#                        (default: $SANDBOX_CONTAINER_MACOS_MACHINE or
#                        podman-machine-default; macOS only)
#   --recipe-dir DIR     where to write docgen-<version>.json
#                        (default: ${XDG_CONFIG_HOME:-$HOME/.config}/docgen-toolchain)
#   --ca-bundle FILE     CA bundle that verifies the build's downloads
#                        (default: the system bundle on Linux, or the Podman
#                        Machine's system bundle on macOS)
#   --no-register-hint   leave the recipe path and the registration command out
#                        of the final message; build.ps1 and macOS delegation
#                        use this inside the Podman machine
#
# The build needs network access to snapshot.ubuntu.com, PyPI and Docker Hub.
# The script never changes the sandbox toolchain library: it prints the command
# that registers the recipe.
set -Eeuo pipefail

CA_CANDIDATES=(/etc/ssl/certs/ca-certificates.crt /etc/pki/tls/certs/ca-bundle.crt)
CONTAINER_FILE_TYPE='container_file_t'
WRAPPERS='sandbox-container, claude-container, codex-container, opencode-container, pi-container or antigravity-container'

die() { printf 'build.sh: %s\n' "$*" >&2; exit 1; }

usage() {
    sed -n '2,/^[^#]/s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"
}

kit=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
recipe_dir=${XDG_CONFIG_HOME:-$HOME/.config}/docgen-toolchain
machine=''
machine_set=false
ca_bundle=''
register_hint=true
while (($#)); do
    case "$1" in
        --machine) (($# >= 2)) || die '--machine needs a Podman Machine name'; machine=$2; machine_set=true; shift 2 ;;
        --recipe-dir) (($# >= 2)) || die '--recipe-dir needs a directory'; recipe_dir=$2; shift 2 ;;
        --ca-bundle) (($# >= 2)) || die '--ca-bundle needs a file'; ca_bundle=$2; shift 2 ;;
        --no-register-hint) register_hint=false; shift ;;
        -h|--help) usage; exit 0 ;;
        *) die "unknown argument: $1 (see ./build.sh --help)" ;;
    esac
done

version=$(<"$kit/VERSION")
[[ "$version" =~ ^[0-9A-Za-z][0-9A-Za-z._+-]*$ ]] || die "VERSION holds an invalid version: $version"
image=localhost/docgen:$version

if [[ "$(id -u)" == 0 ]]; then
    die 'run build.sh as your own user: the sandbox needs a rootless engine, and root builds into the rootful one'
fi

command -v python3 >/dev/null || die 'python3 is not installed; the sandbox wrappers need it on this host too'

host_os=$(uname -s)
if [[ "$host_os" != 'Darwin' ]]; then
    if [[ "$machine_set" == true ]]; then
        die '--machine is only supported on macOS (Podman Machine)'
    fi
else
    machine=${machine:-${SANDBOX_CONTAINER_MACOS_MACHINE:-podman-machine-default}}
    if [[ ! "$machine" =~ ^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$ ]]; then
        die "invalid --machine name: $machine"
    fi
fi

# The recipe must stay outside the kit: the sandbox refuses a recipe inside a
# session's writable mounts, and the kit must not become a workspace. Resolve
# with Python 3 rather than GNU realpath -m so Linux, WSL2, and macOS behave
# identically.
path_info=$(python3 -I - "$kit" "$recipe_dir" <<'PY'
import os
from pathlib import Path
import stat
import sys

kit_arg, recipe_dir_arg = sys.argv[1:]


def die(msg):
    print(f'build.sh: {msg}', file=sys.stderr)
    sys.exit(1)


def is_same_or_inside(path, root):
    return path == root or root in path.parents


if '\n' in recipe_dir_arg or '\r' in recipe_dir_arg:
    die('recipe directory path must not contain newlines')

kit = Path(kit_arg).resolve(strict=True)
if not recipe_dir_arg.startswith('/'):
    recipe_dir_abs = Path(os.path.abspath(recipe_dir_arg))
else:
    recipe_dir_abs = Path(os.path.normpath(recipe_dir_arg))
recipe_dir_resolved = recipe_dir_abs.resolve(strict=False)

if is_same_or_inside(recipe_dir_abs, kit) or is_same_or_inside(recipe_dir_resolved, kit):
    die(f'the recipe directory {recipe_dir_abs} is inside the kit; the sandbox refuses recipes inside '
        "a session's writable mounts, so choose a directory outside it (--recipe-dir)")

for candidate in (recipe_dir_abs, recipe_dir_resolved):
    if os.path.lexists(candidate):
        linfo = os.lstat(candidate)
        if stat.S_ISLNK(linfo.st_mode):
            die(f'recipe directory {recipe_dir_abs} must not be a symlink; choose a real directory')
        info = os.stat(candidate)
        if not stat.S_ISDIR(info.st_mode):
            die(f'recipe directory {recipe_dir_abs} exists and is not a directory')

register_dir = kit
kit_parent = kit.parent
if kit_parent == Path('/') or is_same_or_inside(recipe_dir_abs, kit_parent) or is_same_or_inside(recipe_dir_resolved, kit_parent):
    register_dir = kit / 'tests'
    if not register_dir.is_dir():
        die(f'the kit has no tests directory ({register_dir}); clone the kit again')

print(recipe_dir_abs)
print(register_dir)
PY
) || exit 1
recipe_dir=${path_info%%$'\n'*}
register_dir=${path_info#*$'\n'}
recipe=$recipe_dir/docgen-$version.json

print_result() {
    local image_id=$1
    printf '\nBuilt %s (image ID %s).\n' "$image" "${image_id#sha256:}"
    if [[ "$register_hint" == true ]]; then
        printf 'Recipe: %s\n\n' "$recipe"
        printf 'Register the toolchain with any sandbox wrapper (%s), for example:\n\n' "$WRAPPERS"
        printf '  cd %q && sandbox-container --container-toolchain add %q\n\n' "$register_dir" "$recipe"
        printf 'Run it as printed, not from ~: the wrappers refuse a recipe inside the directory they run from.\n'
        printf 'Close the sessions that have a container engine before registering a new version.\n'
    fi
}

if [[ "$host_os" == 'Darwin' ]]; then
    ca_bundle_abs=''
    if [[ -n "$ca_bundle" ]]; then
        [[ -f "$ca_bundle" && -r "$ca_bundle" ]] || die "cannot read the CA bundle $ca_bundle"
        ca_bundle_abs=$(python3 -I -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$ca_bundle")
    fi

    command -v podman >/dev/null || die 'podman is not installed; install Podman Desktop and create a rootless Podman Machine (README.md)'
    machine_json=$(env -u CONTAINER_HOST -u CONTAINER_CONNECTION -u DOCKER_HOST podman machine inspect "$machine" 2>/dev/null) \
        || die "cannot inspect Podman Machine $machine; start a rootless machine with podman machine start and retry"
    python3 -I - "$machine" "$machine_json" <<'PY' || exit 1
import json
import sys

name, raw = sys.argv[1], sys.argv[2]
try:
    data = json.loads(raw)
except ValueError:
    print(f'build.sh: Podman returned invalid metadata for machine {name}', file=sys.stderr)
    sys.exit(1)
if not isinstance(data, list) or not data or not isinstance(data[0], dict):
    print(f'build.sh: Podman returned unexpected metadata for machine {name}', file=sys.stderr)
    sys.exit(1)
entry = data[0]
state = entry.get('State') or 'missing'
if state != 'running':
    print(f'build.sh: Podman Machine {name} is {state}; start it with podman machine start {name}', file=sys.stderr)
    sys.exit(1)
if entry.get('Rootful') is not False:
    print(f'build.sh: Podman Machine {name} must use rootless Podman', file=sys.stderr)
    sys.exit(1)
PY

    before_sig=$(python3 -I - "$recipe" <<'PY'
import os, sys
p = sys.argv[1]
if os.path.isfile(p):
    st = os.stat(p)
    print(f'{st.st_ino}:{st.st_mtime_ns}')
PY
)
    guest_cmd=$(python3 -I - "$kit/build.sh" "$recipe_dir" "$ca_bundle_abs" <<'PY'
import shlex, sys
script_path, out_dir, ca_val = sys.argv[1:]
args = ['bash', script_path, '--recipe-dir', out_dir, '--no-register-hint']
if ca_val:
    args.extend(['--ca-bundle', ca_val])
print(shlex.join(args))
PY
)
    printf 'Running build.sh in the Podman Machine %s...\n' "$machine"
    if ! env -u CONTAINER_HOST -u CONTAINER_CONNECTION -u DOCKER_HOST podman machine ssh "$machine" "$guest_cmd"; then
        die "the build in Podman Machine $machine failed; ensure $kit and $recipe_dir are shared with the machine (see README.md)"
    fi

    image_id=$(python3 -I - "$recipe" "$before_sig" <<'PY'
import json, os, re, sys
p, before = sys.argv[1:]
if not os.path.isfile(p):
    print(f'build.sh: build finished in Podman Machine, but {p} was not written (ensure the path is shared with the machine)', file=sys.stderr)
    sys.exit(1)
st = os.stat(p)
after = f'{st.st_ino}:{st.st_mtime_ns}'
if after == before:
    print(f'build.sh: build finished in Podman Machine, but {p} was not updated', file=sys.stderr)
    sys.exit(1)
try:
    obj = json.loads(open(p, encoding='utf-8').read())
    local_id = obj['images'][0]['local']
except Exception as exc:
    print(f'build.sh: cannot verify generated recipe {p}: {exc}', file=sys.stderr)
    sys.exit(1)
if obj.get('name') != 'docgen' or not isinstance(local_id, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', local_id):
    print(f'build.sh: generated recipe {p} has an invalid image ID', file=sys.stderr)
    sys.exit(1)
print(local_id)
PY
) || exit 1

    print_result "$image_id"
    exit 0
fi

# The image must land in the storage where the sandbox's toolchain command
# looks for local images: the operator's own rootless engine on this host.
command -v podman >/dev/null || die 'podman is not installed; install rootless Podman first (README.md)'
if [[ -n "${CONTAINER_CONNECTION:-}" ]]; then
    die "CONTAINER_CONNECTION selects the remote connection $CONTAINER_CONNECTION; the sandbox uses the local" \
        'rootless engine, so unset it'
fi
if [[ -n "${CONTAINER_HOST:-}" && "${CONTAINER_HOST}" != unix://* ]]; then
    die "CONTAINER_HOST names the remote engine $CONTAINER_HOST; the sandbox uses the local rootless engine," \
        'so unset it or use a unix:// socket on this host'
fi
rootless=$(podman info --format '{{.Host.Security.Rootless}}' 2>/dev/null) \
    || die 'podman info failed; check that rootless Podman works (podman info)'
[[ "$rootless" == true ]] || die 'the Podman engine is rootful; the sandbox needs a rootless engine'

selinux_raw=$(podman info --format '{{.Host.Security.SELinuxEnabled}}' 2>/dev/null) \
    || die 'podman info failed while checking SELinux state'
case "$selinux_raw" in
    true) selinux_enabled=1 ;;
    false) selinux_enabled=0 ;;
    *) die "podman info reported an unverifiable SELinux state: ${selinux_raw:-<empty>}" ;;
esac

if [[ -z "$ca_bundle" ]]; then
    for candidate in "${CA_CANDIDATES[@]}"; do
        if [[ -f "$candidate" ]]; then
            ca_bundle=$candidate
            break
        fi
    done
    [[ -n "$ca_bundle" ]] || die "no CA bundle found in ${CA_CANDIDATES[*]}; pass --ca-bundle FILE"
fi
[[ -f "$ca_bundle" && -r "$ca_bundle" ]] || die "cannot read the CA bundle $ca_bundle"

container_accessible() {
    local context options
    context=$(stat -c '%C' -- "$1" 2>/dev/null) || context=''
    [[ "$context" =~ ^[^:]+:[^:]+:$CONTAINER_FILE_TYPE:s0$ ]] && return 0
    command -v findmnt >/dev/null || return 1
    options=$(findmnt -n -o OPTIONS -T "$1" 2>/dev/null) || return 1
    [[ "$options" != *$'\n'* && ",$options," == *,context=* ]]
}

label_new_directory() {
    container_accessible "$1" && return 0
    chcon -t "$CONTAINER_FILE_TYPE" -l s0 -- "$1" \
        || die "cannot give the new build CA stage directory the container label on this SELinux host: $1"
}

build_ca_stage=''
staged=''
cleanup_temps() {
    if [[ -n "$build_ca_stage" && -d "$build_ca_stage" ]]; then
        rm -rf -- "$build_ca_stage"
    fi
    if [[ -n "$staged" && -e "$staged" ]]; then
        rm -f -- "$staged"
    fi
}
trap cleanup_temps EXIT
trap 'cleanup_temps; exit 130' INT
trap 'cleanup_temps; exit 143' TERM
trap 'cleanup_temps; exit 129' HUP

build_ca_stage=$(umask 077; mktemp -d) \
    || die 'cannot create a private build CA stage directory'
if (( selinux_enabled )); then
    label_new_directory "$build_ca_stage"
fi
staged_ca="$build_ca_stage/build-ca.pem"
(umask 077; cat -- "$ca_bundle" >"$staged_ca" && chmod 0400 -- "$staged_ca") \
    || die "cannot stage the CA bundle: $ca_bundle"

printf 'Building %s (this takes several minutes)\n' "$image"
podman build \
    --secret "id=build-ca,src=$staged_ca" \
    --build-arg "KIT_VERSION=$version" \
    --tag "$image" \
    --file "$kit/Containerfile" \
    "$kit"

rm -rf -- "$build_ca_stage"
build_ca_stage=''

image_id=$(podman image inspect --format '{{.Id}}' "$image") || die "cannot inspect $image after the build"

mkdir -p -- "$recipe_dir"
staged=$(mktemp -- "$recipe_dir/.docgen-$version.XXXXXX")
podman run --rm --network=none "$image" docgen-recipe --image-id "$image_id" > "$staged" \
    || die "cannot generate the recipe with $image"
chmod 0644 -- "$staged"
mv -f -- "$staged" "$recipe"
staged=''

print_result "$image_id"
