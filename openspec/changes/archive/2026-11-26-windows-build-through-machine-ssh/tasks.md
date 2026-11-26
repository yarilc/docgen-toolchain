# Tasks

## 1. `build.sh` final message (operator-kit)

- [x] 1.1 Add `--no-register-hint` to `build.sh`. It leaves out the `Recipe:` line, the registration command and the line about closing sessions, and keeps `Built <image> (image ID ...)`. Its usage text states that `build.ps1` uses it (design.md D5). Add a test to `tests/host/test_build_sh.py` for the option. Verify:
  - `python3 -m unittest discover -s tests/host -p 'test_build_sh.py' -v` passes;
  - `shellcheck build.sh` reports nothing.

## 2. Windows build through the machine (operator-kit)

- [x] 2.1 Add to `build.ps1` the path translation of design.md D3 and the single-quote quoting of D4, as two functions. Add direct tests of both to `tests/windows/build_ps1_tests.ps1`: the test parses `build.ps1` with the PowerShell parser and defines only those functions. Cover:
  - drive paths with spaces and apostrophes;
  - the drive root;
  - POSIX paths kept as they are;
  - UNC and `\\?\` paths refused;
  - quoted text that bash turns back into the original path.

  Verify that `make test-windows` passes, running `pwsh` from the sandbox PowerShell tools image.
- [x] 2.2 Replace the build step of `build.ps1` (design.md D1, D2, D5, D6):
  - remove the certificate export, the connection checks and `-Connection`;
  - run `bash '<kit>/build.sh' --recipe-dir '<dir>' --no-register-hint` through `podman.exe machine ssh <machine>`;
  - report a failure, with the exit code and the machine paths, when ssh exits non-zero or the recipe was not rewritten;
  - print the recipe's Windows path and the PowerShell registration command;
  - update the comment-based help.

  Rewrite the end-to-end cases of `tests/windows/build_ps1_tests.ps1` with a fake `podman.exe`, whose `machine ssh` runs the command with bash, and a fake `podman` for `build.sh`. Use the cases of design.md D8. Verify that:
  - `make test-windows` passes;
  - PSScriptAnalyzer at warning level reports nothing for `build.ps1` and the test script;
  - `build.ps1` contains only ASCII characters.

## 3. Operator documentation and release (operator-kit)

- [x] 3.1 Update the README:
  - the Windows section:
    - the WSL provider and local drives;
    - one CA bullet: `--import-native-ca` serves both the base image pull and the build downloads;
    - the build through `podman machine ssh` and `-Machine`;
    - the registration command;
  - the Maintainers row and the paragraph on the fake `podman.exe`.

  Update `tests/test_readme.py` (design.md D8). Verify that `make test` passes, including `tests/test_readme.py`.
- [x] 3.2 Rewrite the "Windows Podman machine" part of the README's "Release risks and smoke tests" with the risks of design.md:
  - the ssh shell outside the sandbox's namespaces;
  - the exit status;
  - the command line quoting of Windows PowerShell 5.1 and PowerShell 7.

  Add its smoke test, with commands and expected results:
  - `.\build.ps1` prints a single registration command, with the Windows path;
  - a second `.\build.ps1 -RecipeDir` run, with a directory whose name holds a space and an apostrophe, writes the recipe there;
  - `podman machine ssh podman-machine-default false; $LASTEXITCODE` prints a non-zero code;
  - `add` succeeds;
  - the session checks of the Linux smoke test pass.

  Verify that `make test` passes, including the release-section tests of `tests/test_readme.py`.

## 4. Integration checks

- [x] 4.1 Run the kit's checks. Verify that:
  - `make lint`, `make test`, `make test-windows` and the `test_build_sh.py` suite pass;
  - `openspec validate windows-build-through-machine-ssh --strict` passes;
  - `git diff --stat` shows no change under `image/` or in the `Containerfile`, `VERSION` and `.containerignore`.

## Workflow follow-up

- After the change is merged, a Windows operator runs the README's "Windows Podman machine" smoke test on a real machine. A failure there is fixed by a new change.
- Archive the change after review.
