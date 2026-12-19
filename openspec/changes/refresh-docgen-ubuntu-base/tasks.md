# Tasks

## 1. Upstream admission

- [ ] 1.1 Recheck the docgen Ubuntu image and package snapshot under the family admission policy and record the result in `docs/validation.md`. Review both platform manifests and Noble, Noble updates and Noble security snapshot metadata. Confirm the snapshot for all configured pockets and inspect the distro package and security delta, including glibc. Verify that the entry contains the sources, timestamps, version or digest, and the decision. When the input is held, defer the pin change until a candidate is admitted.

## 2. Pin update and session verification

- [ ] 2.1 Refresh `BASE_DIGEST` and `SNAPSHOT` in `Containerfile` and the recorded expectation in `toolchain-image`. Document the package manifest change. Inspect the input diff and confirm that each changed source, version and digest matches the evidence from task 1.1. Compare the resulting code and records with the delta spec scenarios.
- [ ] 2.2 Run docgen host and image tests, manifest inspection and offline self-test, and rebuild in the available architecture with the chosen snapshot. Verify the paired digest and snapshot are emitted in the manifest. Verify the kit's current docs and changelog reflect the selected input. Apply the existing kit release and smoke procedure at release time. Verify `git diff --check` and that the dated validation entry records the decision, previous and selected pin, supported checks, and reasons for any unavailable checks.

## Follow-up after closure

- Verify the release-candidate archive with docgen builds and the offline smoke on x86_64 and aarch64.
