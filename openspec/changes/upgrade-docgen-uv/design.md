# Design

## Context

The helper pins the uv container, uses wheel-only resolution for CPython 3.12 and supplies a selected CA file. Builds install the checked-in lock. See `proposal.md` for the affected input.

## Goals / Non-Goals

**Goals**

- Select and verify an admitted release of the docgen lock generator uv image.
- Preserve the existing acceptance contracts that the updated input serves.

**Non-Goals**

- Unrelated pin changes or publication outside the existing release procedure.

## Decisions

1. **Admission and evidence.** Use the family update admission policy in `hull-core/docs/propagation.md` before editing the pin. The December 19 availability check is a baseline for review. Record the check time, source publication times, any exclusions, package and advisory findings, and the decision in the owning repository's `docs/validation.md`. Verify the GHCR index for `0.13.17-python3.12-trixie-slim` and compare every patch note after 0.13.10. Review 0.14.0 beginning at its December 19 10:59 UTC window if a line change is planned.
2. **Update scope.** Keep the pinned 0.13 line for this patch. Use a disposable lock regeneration with the existing inputs and package versions to distinguish resolver behavior from independent package updates.
3. **Integration and rollout.** Keep the kit version and release-smoke files within the existing release procedure. Verify the changed inputs with the kit's Bash/PowerShell entry points as applicable.

## Risks / Trade-offs

- The resolver can change selected wheels, hash ordering or CA behavior → compare regenerated locks and test the CA path before accepting any output change.

## Migration Plan

1. Verify the source and artifact identity before selecting the candidate.
2. Stage the scoped changes and run the applicable session checks before treating the candidate as usable.
3. If validation finds a regression, retain the previous pin and record the failure. If a candidate image or kit was already installed for a smoke run, revert to the last verified installation through its existing rollback or registration procedure.

## Upstream Sources

- [uv 0.13.17](https://github.com/astral-sh/uv/releases/tag/0.13.17) and [uv 0.14.0](https://github.com/astral-sh/uv/releases/tag/0.14.0)
