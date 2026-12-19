# Proposal

## Why

The later Ubuntu 24.04 base and archive snapshot include Ubuntu security updates while keeping the kit on Noble.

## What Changes

- Move the docgen Ubuntu image and package snapshot from Ubuntu 24.04 digest `168a88cc61bd` and snapshot `20261211T000000Z` to digest `b70dd3c4c010` with the admitted Noble snapshot, initially `20261217T000000Z`, subject to the update admission policy.
- Refresh `BASE_DIGEST` and `SNAPSHOT` in `Containerfile` and the recorded expectation in `toolchain-image`. Document the package manifest change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `toolchain-image` — Update the documented multi-architecture Ubuntu base index for reproducible builds.

## Impact

- Affected repository — `docgen-toolchain`. The build records the index, apt snapshot and installed package versions in the image manifest. Python distributions, fonts and document-rendering capabilities reproduce against that base.
- Verify the release-candidate archive with docgen builds and the offline smoke on x86_64 and aarch64.
