## MODIFIED Requirements

### Requirement: Same contents for every build of a kit version
Every build of one kit version for a given architecture (`x86_64` or `aarch64`) SHALL install the same OS package versions and Python distributions from the pinned multi-arch Ubuntu 24.04 OCI index, Noble snapshot, and hash-locked `requirements.lock`. A build SHALL fail when an input cannot be verified against the kit (digest or wheel hash mismatch).

#### Scenario: Builds on different dates
- **WHEN** two operators build the same kit version months apart on the same architecture
- **THEN** both images list identical package and Python distribution versions in their build manifests

#### Scenario: Multi-arch base digest supports x86_64 and aarch64
- **WHEN** a maintainer or operator inspects `Containerfile`
- **THEN** `ARG BASE_DIGEST` pins the multi-arch Ubuntu 24.04 OCI index `sha256:562111b88caa79c71391c0c4d3c2114a7d5c35915c20561fd893cb1e07929e6b` covering both `linux/amd64` and `linux/arm64/v8`

#### Scenario: Altered wheel
- **WHEN** a downloaded Python distribution does not match its hash in the lock file
- **THEN** the build fails naming the distribution, and no image is tagged
