#!/usr/bin/env bash
# Build the docgen image with the operator's local rootless Podman, then write
# its sandbox toolchain recipe outside the kit (README.md, Operators: Linux).
#
# Usage: ./build.sh [--recipe-dir DIR] [--ca-bundle FILE] [--no-register-hint]
#
#   --recipe-dir DIR     where to write docgen-<version>.json
#                        (default: ${XDG_CONFIG_HOME:-$HOME/.config}/docgen-toolchain)
#   --ca-bundle FILE     CA bundle that verifies the build's downloads
#                        (default: the system bundle)
#   --no-register-hint   leave the recipe path and the registration command out
#                        of the final message; build.ps1 uses it, and prints
#                        them with Windows paths
#
# The build needs network access to snapshot.ubuntu.com, PyPI and Docker Hub.
# The script never changes the sandbox toolchain library: it prints the command
# that registers the recipe.
set -Eeuo pipefail

CA_CANDIDATES=(/etc/ssl/certs/ca-certificates.crt /etc/pki/tls/certs/ca-bundle.crt)
WRAPPERS='sandbox-container, claude-container, codex-container, opencode-container, pi-container or antigravity-container'

die() { printf 'build.sh: %s\n' "$*" >&2; exit 1; }

usage() {
    sed -n '2,/^[^#]/s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"
}

kit=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
recipe_dir=${XDG_CONFIG_HOME:-$HOME/.config}/docgen-toolchain
ca_bundle=''
register_hint=true
while (($#)); do
    case "$1" in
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

# The recipe must stay outside the kit: the sandbox refuses a recipe inside a
# session's writable mounts, and the kit must not become a workspace.
recipe_dir=$(realpath -m -- "$recipe_dir")
if [[ "$recipe_dir" == "$kit" || "$recipe_dir" == "$kit"/* ]]; then
    die "the recipe directory $recipe_dir is inside the kit; the sandbox refuses recipes inside a session's" \
        "writable mounts, so choose a directory outside it (--recipe-dir)"
fi
recipe=$recipe_dir/docgen-$version.json

# The wrappers' --container-toolchain add refuses a recipe inside the directory
# it runs from, or inside that directory's parent when setup saved the worktree
# scope. The recipe is never inside the kit, so the kit is accepted unless its
# parent contains the recipe, as with a kit cloned directly in the home
# directory; the kit's tests directory, whose parent is the kit, is accepted
# in every case.
register_dir=$kit
kit_parent=$(dirname -- "$kit")
if [[ "$kit_parent" == / || "$recipe" == "$kit_parent"/* ]]; then
    register_dir=$kit/tests
    [[ -d "$register_dir" ]] || die "the kit has no tests directory ($register_dir); clone the kit again"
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
if [[ "$(id -u)" == 0 ]]; then
    die 'run build.sh as your own user: the sandbox needs a rootless engine, and root builds into the rootful one'
fi
rootless=$(podman info --format '{{.Host.Security.Rootless}}' 2>/dev/null) \
    || die 'podman info failed; check that rootless Podman works (podman info)'
[[ "$rootless" == true ]] || die 'the Podman engine is rootful; the sandbox needs a rootless engine'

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

printf 'Building %s (this takes several minutes)\n' "$image"
podman build \
    --secret "id=build-ca,src=$ca_bundle" \
    --build-arg "KIT_VERSION=$version" \
    --tag "$image" \
    --file "$kit/Containerfile" \
    "$kit"

image_id=$(podman image inspect --format '{{.Id}}' "$image") || die "cannot inspect $image after the build"

mkdir -p -- "$recipe_dir"
staged=$(mktemp -- "$recipe_dir/.docgen-$version.XXXXXX")
trap 'rm -f -- "$staged"' EXIT
podman run --rm --network=none "$image" docgen-recipe --image-id "$image_id" > "$staged" \
    || die "cannot generate the recipe with $image"
chmod 0644 -- "$staged"
mv -f -- "$staged" "$recipe"
trap - EXIT

printf '\nBuilt %s (image ID %s).\n' "$image" "${image_id#sha256:}"
if [[ "$register_hint" == true ]]; then
    printf 'Recipe: %s\n\n' "$recipe"
    printf 'Register the toolchain with any sandbox wrapper (%s), for example:\n\n' "$WRAPPERS"
    printf '  cd %q && sandbox-container --container-toolchain add %q\n\n' "$register_dir" "$recipe"
    printf 'Run it as printed, not from ~: the wrappers refuse a recipe inside the directory they run from.\n'
    printf 'Close the sessions that have a container engine before registering a new version.\n'
fi
