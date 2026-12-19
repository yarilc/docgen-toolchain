# Tasks

## 1. Upstream admission

- [ ] 1.1 Recheck the docgen lock generator uv image under the family admission policy and record the result in `docs/validation.md`. Verify the GHCR index for `0.13.17-python3.12-trixie-slim` and compare every patch note after 0.13.10. Review 0.14.0 beginning at its December 19 10:59 UTC window if a line change is planned. Verify that the entry contains the sources, timestamps, version or digest, and the decision. When the input is held, defer the pin change until a candidate is admitted.

## 2. Pin update and session verification

- [ ] 2.1 Update the digest and source comment in `tools/lock.sh`. Check the reproducibility of the existing `image/requirements.lock`. Inspect the input diff and confirm that each changed source, version and digest matches the evidence from task 1.1.
- [ ] 2.2 Run `tools/lock.sh` with the candidate image in a disposable copy and compare wheel/hashes and repeated output. Verify the kit still installs its locked dependencies and record any necessary lock diff. Verify the kit's current docs and changelog reflect the selected input. Apply the existing kit release and smoke procedure at release time. Verify `git diff --check` and that the dated validation entry records the decision, previous and selected pin, supported checks, and reasons for any unavailable checks.

## Follow-up after closure

- The proposed pypdf and Ruff changes can use the refreshed helper if it has landed, with their own package-specific lock diffs.
