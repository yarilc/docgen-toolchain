#!/usr/bin/env bash
# Record the self-test's expected values, image/selftest/expected.json, from
# the built image localhost/docgen:<VERSION>: the pages of the reference PDF
# and its table of contents entries with their pages.
#
# Usage: tools/record-expected.sh
#
# Build the image first (make image). The image contains expected.json, so
# rebuild it after recording, then run make test.
set -Eeuo pipefail

die() { printf 'record-expected.sh: %s\n' "$*" >&2; exit 1; }

kit=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
version=$(<"$kit/VERSION")
image=localhost/docgen:$version
podman image exists "$image" || die "$image does not exist; build it with make image first"

podman run --rm --network=none \
    --volume "$kit/image/selftest:/record:rw" \
    "$image" selftest --record /record/expected.json
