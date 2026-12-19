# Proposal

## Why

The docgen Python lock pins Ruff 0.17.7, and upstream has published a later release for its supported package line.

## What Changes

- Move the docgen Ruff lock entry from 0.17.7 to 0.17.8 once admitted, subject to the update admission policy.
- Regenerate and review the Ruff entry and its verified hashes in `image/requirements.lock`. Record the exact resolved package version.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Existing requirements cover the maintenance change.

## Impact

- Affected repository — `docgen-toolchain`. `image/requirements.in` supplies direct packages and `tools/lock.sh` writes a hash-locked wheel resolution. Its broad `--upgrade` option moves every input, so separate package changes need a targeted resolution.
- Repeat the existing release smoke from the packaged kit on both architectures at release time.
