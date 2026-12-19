# Tasks

## 1. Upstream admission

- [ ] 1.1 Recheck the docgen pypdf lock entry under the family admission policy and record the result in `docs/validation.md`. Check both releases, PyPI yanks and their publication times. 7.4.1 reaches 36 hours at about 02:23 UTC on December 19. The vendor notes memory-use hardening in PDF parsing. Assess the relevance to the kit's PDF input and any emergency criteria against 7.3.1. Verify that the entry contains the sources, timestamps, version or digest, and the decision. When the input is held, defer the pin change until a candidate is admitted.

## 2. Pin update and session verification

- [ ] 2.1 Regenerate and review the pypdf entry and its verified hashes in `image/requirements.lock`. Record the exact resolved package version. Inspect the input diff and confirm that each changed source, version and digest matches the evidence from task 1.1.
- [ ] 2.2 Run the docgen image self-test and PDF rendering/text extraction tests, including the existing encrypted PDF checks, and verify offline load and the reported pypdf version. Inspect the lock diff and record evidence in the kit validation notes and changelog. Verify the kit's current docs and changelog reflect the selected input. Apply the existing kit release and smoke procedure at release time. Verify `git diff --check` and that the dated validation entry records the decision, previous and selected pin, supported checks, and reasons for any unavailable checks.

## Follow-up after closure

- Repeat the existing release smoke from the packaged kit on both architectures at release time.
