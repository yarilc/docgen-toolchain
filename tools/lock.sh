#!/usr/bin/env bash
# Resolve image/requirements.in into image/requirements.lock: every transitive
# dependency pinned, with hashes, as wheels for CPython 3.12 on x86_64 Linux
# with glibc 2.39 (Ubuntu 24.04). uv keeps the versions already pinned in the
# lock, so a rerun without changes rewrites the same file; pass --upgrade to
# move to the newest versions.
#
# Usage: tools/lock.sh [--upgrade] [--ca-bundle FILE]
#
# Needs Podman and access to PyPI. uv runs in a digest-pinned image, so the
# maintainer installs nothing else.
set -Eeuo pipefail

# uv 0.13.10 with Python 3.12 (multi-platform index digest).
UV_IMAGE=ghcr.io/astral-sh/uv@sha256:a3fdff607889036fef414975e3701d14a2b6734ffec10cbdd5ce60d2b6c8853a
PLATFORM=x86_64-manylinux_2_39
CA_CANDIDATES=(/etc/ssl/certs/ca-certificates.crt /etc/pki/tls/certs/ca-bundle.crt)

die() { printf 'lock.sh: %s\n' "$*" >&2; exit 1; }

kit=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
upgrade=()
ca_bundle=''
while (($#)); do
    case "$1" in
        --upgrade) upgrade=(--upgrade); shift ;;
        --ca-bundle) (($# >= 2)) || die '--ca-bundle needs a file'; ca_bundle=$2; shift 2 ;;
        *) die "unknown argument: $1 (usage: tools/lock.sh [--upgrade] [--ca-bundle FILE])" ;;
    esac
done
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
ca_bundle=$(cd -- "$(dirname -- "$ca_bundle")" && pwd -P)/$(basename -- "$ca_bundle")

podman run --rm --pull=missing \
    --volume "$kit/image:/work:rw" \
    --volume "$ca_bundle:/etc/docgen-lock-ca.pem:ro" \
    --env SSL_CERT_FILE=/etc/docgen-lock-ca.pem \
    --env UV_CACHE_DIR=/tmp/uv-cache \
    --env UV_NO_PROGRESS=1 \
    --workdir /work \
    "$UV_IMAGE" \
    uv pip compile requirements.in \
        --output-file requirements.lock \
        --generate-hashes \
        --only-binary :all: \
        --python-version 3.12 \
        --python-platform "$PLATFORM" \
        --custom-compile-command 'tools/lock.sh' \
        "${upgrade[@]}"
