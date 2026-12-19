# Proposal

## Why

The docgen Python lock pins pypdf 7.3.1, and upstream has published a later release for its supported package line.

## What Changes

- Move the docgen pypdf lock entry from 7.3.1 to 7.4.0, or 7.4.1 once admitted, subject to the update admission policy.
- Regenerate and review the pypdf entry and its verified hashes in `image/requirements.lock`. Record the exact resolved package version.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None. Existing requirements cover the maintenance change.

## Impact

- Affected repository — `docgen-toolchain`. `image/requirements.in` supplies direct packages and `tools/lock.sh` writes a hash-locked wheel resolution. Its broad `--upgrade` option moves every input, so separate package changes need a targeted resolution.
- Repeat the existing release smoke from the packaged kit on both architectures at release time.
