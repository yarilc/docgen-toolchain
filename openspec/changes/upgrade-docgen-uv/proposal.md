# Proposal

## Why

uv 0.13.17 is a published patch on the docgen lock generator's declared line. A new 0.14 line has changes to wheel handling and CA selection.

## What Changes

- Move the docgen lock generator uv image from 0.13.10 with Python 3.12, digest `a3fdff607889` to 0.13.17 with Python 3.12 at `c216d93068ca`, subject to the update admission policy.
- Update the digest and source comment in `tools/lock.sh`. Check the reproducibility of the existing `image/requirements.lock`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Existing requirements cover the maintenance change.

## Impact

- Affected repository — `docgen-toolchain`. The helper pins the uv container, uses wheel-only resolution for CPython 3.12 and supplies a selected CA file. Builds install the checked-in lock.
- The proposed pypdf and Ruff changes can use the refreshed helper if it has landed, with their own package-specific lock diffs.
