# Design

## Context

`image/requirements.in` supplies direct packages and `tools/lock.sh` writes a hash-locked wheel resolution. Its broad `--upgrade` option moves every input, so separate package changes need a targeted resolution. See `proposal.md` for the affected input.

## Goals / Non-Goals

**Goals**

- Select and verify an admitted release of the docgen pypdf lock entry.
- Preserve the existing acceptance contracts that the updated input serves.

**Non-Goals**

- Unrelated pin changes or publication outside the existing release procedure.

## Decisions

1. **Admission and evidence.** Use the family update admission policy in `hull-core/docs/propagation.md` before editing the pin. The December 19 availability check is a baseline for review. Record the check time, source publication times, any exclusions, package and advisory findings, and the decision in the owning repository's `docs/validation.md`. Check both releases, PyPI yanks and their publication times. 7.4.1 reaches 36 hours at about 02:23 UTC on December 19. The vendor notes memory-use hardening in PDF parsing. Assess the relevance to the kit's PDF input and any emergency criteria against 7.3.1.
2. **Update scope.** Keep the `pypdf[crypto]` input and its existing integration with signed/encrypted PDF workflows. Confirm the manifest still records the locked package and related dependency versions. Resolve the selected package with the existing pinned uv options in a disposable copy, constraining the remaining lock entries to their prior versions. Keep any unrelated package refresh in its own change.
3. **Integration and rollout.** Keep the kit version and release-smoke files within the existing release procedure. Verify the changed inputs with the kit's Bash/PowerShell entry points as applicable.

## Risks / Trade-offs

- Another docgen change may update the same lock → re-read the current lock before regenerating and review the output for only the admitted package and required dependency changes.

## Migration Plan

1. Verify the source and artifact identity before selecting the candidate.
2. Stage the scoped changes and run the applicable session checks before treating the candidate as usable.
3. If validation finds a regression, retain the previous pin and record the failure. If a candidate image or kit was already installed for a smoke run, revert to the last verified installation through its existing rollback or registration procedure.

## Upstream Sources

- [pypdf 7.4.1 notes](https://github.com/py-pdf/pypdf/releases/tag/7.4.1) and [PyPI package](https://pypi.org/project/pypdf/)
