# Design

## Context

The build records the index, apt snapshot and installed package versions in the image manifest. Python distributions, fonts and document-rendering capabilities reproduce against that base. See `proposal.md` for the affected input.

## Goals / Non-Goals

**Goals**

- Select and verify an admitted release of the docgen Ubuntu image and package snapshot.
- Preserve the existing acceptance contracts that the updated input serves.

**Non-Goals**

- Unrelated pin changes or publication outside the existing release procedure.

## Decisions

1. **Admission and evidence.** Use the family update admission policy in `hull-core/docs/propagation.md` before editing the pin. The December 19 availability check is a baseline for review. Record the check time, source publication times, any exclusions, package and advisory findings, and the decision in the owning repository's `docs/validation.md`. Review both platform manifests and Noble, Noble updates and Noble security snapshot metadata. Confirm the snapshot for all configured pockets and inspect the distro package and security delta, including glibc.
2. **Update scope.** Move base and snapshot as a paired pin to preserve one package resolution per architecture. Preserve signed HTTPS apt metadata, Python locks and the existing CA secret path.
3. **Integration and rollout.** Keep the kit version and release-smoke files within the existing release procedure. Verify the changed inputs with the kit's Bash/PowerShell entry points as applicable.

## Risks / Trade-offs

- Distro library or font changes can alter output → compare package manifests and run both document and self-test fixtures before recording the new image.

## Migration Plan

1. Verify the source and artifact identity before selecting the candidate.
2. Stage the scoped changes and run the applicable session checks before treating the candidate as usable.
3. If validation finds a regression, retain the previous pin and record the failure. If a candidate image or kit was already installed for a smoke run, revert to the last verified installation through its existing rollback or registration procedure.

## Upstream Sources

- [Ubuntu image tags](https://hub.docker.com/_/ubuntu/tags?name=24.04), [Ubuntu Snapshot](https://snapshot.ubuntu.com/), and [Ubuntu security notices](https://ubuntu.com/security/notices)
