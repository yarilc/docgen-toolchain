# docgen toolchain image. Operators build it with build.sh or build.ps1, which
# pass KIT_VERSION and the build-ca secret (README.md). Every input is pinned:
# the base image by digest, the Ubuntu packages by archive snapshot, and the
# Python distributions by hash. Change BASE_DIGEST or SNAPSHOT only through the
# maintainer procedure in the README.

ARG BASE_DIGEST=sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
FROM docker.io/library/ubuntu@${BASE_DIGEST}

ARG BASE_DIGEST
ARG SNAPSHOT=20261211T000000Z
ARG KIT_VERSION

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8

# Package inputs first, so that a change to the tools reuses the package layers.
COPY VERSION image/apt-packages.txt image/requirements.lock /opt/docgen/

# Refuse files converted to CRLF (for example by a Windows checkout without the
# kit's .gitattributes), naming them by their path in the kit.
RUN set -eu; \
    cr=$(printf '\r'); \
    bad=$(grep -lI -- "$cr" /opt/docgen/VERSION /opt/docgen/apt-packages.txt /opt/docgen/requirements.lock | head -n 1); \
    case "$bad" in \
        '') ;; \
        /opt/docgen/VERSION) echo "error: VERSION has CRLF line endings; restore LF line endings (README.md)" >&2; exit 1 ;; \
        *) echo "error: image/${bad#/opt/docgen/} has CRLF line endings; restore LF line endings (README.md)" >&2; exit 1 ;; \
    esac; \
    test -n "${KIT_VERSION}" || { echo 'error: KIT_VERSION is not set; build with build.sh or build.ps1' >&2; exit 1; }; \
    test "$(cat /opt/docgen/VERSION)" = "${KIT_VERSION}" \
        || { echo "error: KIT_VERSION ${KIT_VERSION} differs from VERSION $(cat /opt/docgen/VERSION)" >&2; exit 1; }

# Ubuntu packages, only from the snapshot. The CA bundle of the build-ca secret
# verifies HTTPS; the copy readable by apt's _apt user lives only in this step.
RUN --mount=type=secret,id=build-ca,required=true \
    set -eu; \
    install -m 0644 /run/secrets/build-ca /tmp/build-ca.pem; \
    printf '%s\n' \
        'Types: deb' \
        "URIs: https://snapshot.ubuntu.com/ubuntu/${SNAPSHOT}/" \
        'Suites: noble noble-updates noble-security' \
        'Components: main universe restricted multiverse' \
        'Signed-By: /usr/share/keyrings/ubuntu-archive-keyring.gpg' \
        > /etc/apt/sources.list.d/ubuntu.sources; \
    packages=$(grep -v -e '^#' -e '^[[:space:]]*$' /opt/docgen/apt-packages.txt); \
    apt-get -o Acquire::https::CAInfo=/tmp/build-ca.pem update; \
    apt-get -o Acquire::https::CAInfo=/tmp/build-ca.pem install -y --no-install-recommends $packages; \
    rm -f /tmp/build-ca.pem; \
    apt-get clean; \
    rm -rf /var/lib/apt/lists/*

# Python distributions, only those of the lock, each verified by its hash.
RUN --mount=type=secret,id=build-ca,required=true \
    set -eu; \
    python3 -m venv /opt/docgen/venv; \
    PIP_CERT=/run/secrets/build-ca /opt/docgen/venv/bin/pip install \
        --no-cache-dir --disable-pip-version-check \
        --require-hashes --only-binary=:all: --no-deps \
        -r /opt/docgen/requirements.lock

ENV PATH=/opt/docgen/venv/bin:/opt/docgen/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

COPY image/bin/ /opt/docgen/bin/
COPY image/lib/ /opt/docgen/lib/
COPY image/selftest/ /opt/docgen/selftest/

# The image's own tools, then the build manifest.
RUN set -eu; \
    find /opt/docgen/bin /opt/docgen/lib /opt/docgen/selftest -name .gitkeep -delete; \
    cr=$(printf '\r'); \
    bad=$(grep -rlI -- "$cr" /opt/docgen/bin /opt/docgen/lib /opt/docgen/selftest | head -n 1); \
    if [ -n "$bad" ]; then \
        echo "error: image/${bad#/opt/docgen/} has CRLF line endings; restore LF line endings (README.md)" >&2; exit 1; \
    fi; \
    find /opt/docgen/bin -type f -exec chmod 0755 {} +; \
    /opt/docgen/venv/bin/python -m compileall -q /opt/docgen/lib; \
    cd /; \
    PYTHONPATH=/opt/docgen/lib /opt/docgen/venv/bin/python -m docgen_toolchain.manifest /opt/docgen/manifest.json

LABEL org.opencontainers.image.title="docgen" \
      org.opencontainers.image.version="${KIT_VERSION}" \
      org.opencontainers.image.base.name="docker.io/library/ubuntu:24.04" \
      org.opencontainers.image.base.digest="${BASE_DIGEST}" \
      io.github.yarilc.docgen-toolchain.ubuntu-snapshot="${SNAPSHOT}"
