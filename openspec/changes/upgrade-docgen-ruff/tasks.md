# Tasks

## 1. Upstream admission

- [ ] 1.1 Recheck the docgen Ruff lock entry under the family admission policy and record the result in `docs/validation.md`. Use the later of GitHub release time and PyPI upload from December 17. The release reaches 36 hours at about 05:09 UTC on December 19. Review changes in rule categories, lint behavior and available wheels. Verify that the entry contains the sources, timestamps, version or digest, and the decision. When the input is held, defer the pin change until a candidate is admitted.

## 2. Pin update and session verification

- [ ] 2.1 Regenerate and review the Ruff entry and its verified hashes in `image/requirements.lock`. Record the exact resolved package version. Inspect the input diff and confirm that each changed source, version and digest matches the evidence from task 1.1.
- [ ] 2.2 Verify `ruff --version`, the existing lint/format expectations, the docgen image self-test and wheel coverage for both target architectures. Inspect the lock diff and record evidence in the kit validation notes and changelog. Verify the kit's current docs and changelog reflect the selected input. Apply the existing kit release and smoke procedure at release time. Verify `git diff --check` and that the dated validation entry records the decision, previous and selected pin, supported checks, and reasons for any unavailable checks.

## Follow-up after closure

- Repeat the existing release smoke from the packaged kit on both architectures at release time.
