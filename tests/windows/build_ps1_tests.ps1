# Logic tests of build.ps1 (operator-kit spec: Windows build) on PowerShell 7
# for Linux, run as a non-root user because build.sh refuses root.
#
# A fake podman.exe, first on PATH, records each call and answers like a
# running Podman machine. Its "machine ssh" runs the command it receives with
# bash, as the machine's login shell would, with a test CA bundle in place of
# the machine's system bundle. The real build.sh then runs against a fake
# podman that answers like a rootless engine. Windows PowerShell 5.1 and a real
# Podman machine are covered by the README's Windows smoke test.
#
#   pwsh -NoProfile -File tests/windows/build_ps1_tests.ps1
#
# DOCGEN_TEST_TMPDIR names a directory that allows execution, for the fakes,
# when the default temporary directory does not.
Set-StrictMode -Version 3
$ErrorActionPreference = 'Stop'

$kit = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$version = ([IO.File]::ReadAllText((Join-Path $kit 'VERSION'))).Trim()
$tempRoot = if ($env:DOCGEN_TEST_TMPDIR) { $env:DOCGEN_TEST_TMPDIR } else { [IO.Path]::GetTempPath() }
$imageId = 'sha256:' + ('ab' * 32)

$fakePodmanExe = @'
#!/bin/sh
# Fake podman.exe: records each call, then answers like a running Podman machine.
printf 'call %s\n' "$*" >> "$FAKE_LOG"
case "$1 $2" in
    'machine inspect')
        if [ "${FAKE_STATE:-running}" = missing ]; then echo 'Error: VM does not exist' >&2; exit 125; fi
        printf '[{"Name":"%s","State":"%s"}]\n' "$3" "${FAKE_STATE:-running}" ;;
    'machine ssh')
        printf 'arguments %s\n' "$#" >> "$FAKE_LOG"
        printf 'command %s\n' "$4" >> "$FAKE_LOG"
        if [ -n "${FAKE_SSH_STATUS:-}" ]; then exit "$FAKE_SSH_STATUS"; fi
        # The machine's login shell, with the test bundle as the machine's system bundle.
        exec env -u CONTAINER_HOST -u CONTAINER_CONNECTION bash -c "$4"' --ca-bundle "$FAKE_CA"' ;;
    *)
        exit 1 ;;
esac
'@

$fakePodman = @'
#!/bin/sh
# Fake podman in the machine: records each call, then answers build.sh like a rootless engine.
printf 'podman %s\n' "$*" >> "$FAKE_LOG"
case "$1" in
    info)
        case "$*" in
            *SELinuxEnabled*) echo "${FAKE_SELINUX:-false}" ;;
            *) echo "${FAKE_ROOTLESS:-true}" ;;
        esac ;;
    build)
        exit "${FAKE_BUILD_STATUS:-0}" ;;
    image)
        echo "$FAKE_IMAGE_ID" ;;
    run)
        while [ "$1" != --image-id ]; do shift; done
        printf '{\n  "name": "docgen",\n  "images": [{"local": "%s"}]\n}\n' "$2" ;;
    *)
        exit 1 ;;
esac
'@

$script:Failures = 0

function Write-Executable([string]$Path, [string]$Text) {
    [IO.File]::WriteAllText($Path, $Text.Replace("`r`n", "`n"))
    & chmod 0755 $Path
}

function Initialize-Case {
    $work = Join-Path $tempRoot ('docgen-build-ps1-' + [guid]::NewGuid().ToString('N'))
    $bin = Join-Path $work 'bin'
    [void](New-Item -ItemType Directory -Path $bin)
    Write-Executable (Join-Path $bin 'podman.exe') $fakePodmanExe
    Write-Executable (Join-Path $bin 'podman') $fakePodman
    $log = Join-Path $work 'podman.log'
    [IO.File]::WriteAllText($log, '')
    $ca = Join-Path $work 'machine-ca.pem'
    [IO.File]::WriteAllText($ca, "-----BEGIN CERTIFICATE-----`n-----END CERTIFICATE-----`n")
    return [pscustomobject]@{
        Work = $work; Bin = $bin; Log = $log; Ca = $ca; Recipes = (Join-Path $work 'recipes')
        Script = (Join-Path $kit 'build.ps1')
    }
}

function Invoke-Build($Case, [string[]]$Arguments, [hashtable]$Environment) {
    $saved = @{}
    $variables = @{
        PATH = ($Case.Bin + [IO.Path]::PathSeparator + $env:PATH); FAKE_LOG = $Case.Log; FAKE_IMAGE_ID = $imageId
        FAKE_CA = $Case.Ca
    }
    foreach ($key in $Environment.Keys) { $variables[$key] = $Environment[$key] }
    foreach ($key in $variables.Keys) {
        $saved[$key] = [Environment]::GetEnvironmentVariable($key)
        [Environment]::SetEnvironmentVariable($key, $variables[$key])
    }
    try {
        $output = @(& pwsh -NoProfile -File $Case.Script @Arguments 2>&1 | ForEach-Object { [string]$_ })
        $code = $LASTEXITCODE
    } finally {
        foreach ($key in $saved.Keys) { [Environment]::SetEnvironmentVariable($key, $saved[$key]) }
    }
    return [pscustomobject]@{ Code = $code; Output = ($output -join "`n"); Calls = @(Get-Content -LiteralPath $Case.Log) }
}

function Assert-True([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

function Test-Case([string]$Name, [scriptblock]$Body) {
    $case = Initialize-Case
    try {
        & $Body $case
        Write-Output ('ok   ' + $Name)
    } catch {
        $script:Failures++
        Write-Output ('FAIL ' + $Name + ': ' + $_.Exception.Message)
    } finally {
        Remove-Item -Recurse -Force -LiteralPath $case.Work
    }
}

function Get-Call($Result, [string]$Prefix) {
    # The logged calls that start with the prefix.
    return , @($Result.Calls | Where-Object { $_.StartsWith($Prefix) })
}

function Get-RegistrationLine($Result) {
    return , @($Result.Output.Split("`n") | Where-Object { $_.Contains('--container-toolchain add') })
}

function Get-LocationLine($Result) {
    # The printed lines that enter the registration directory before add.
    return , @($Result.Output.Split("`n") | Where-Object { $_.Contains('Set-Location') })
}

function Copy-Kit([string]$Destination) {
    # The files build.ps1 and build.sh use, and the tests directory that every clone has.
    [void](New-Item -ItemType Directory -Path (Join-Path $Destination 'tests'))
    foreach ($file in @('build.ps1', 'build.sh', 'VERSION')) {
        Copy-Item -LiteralPath (Join-Path $kit $file) -Destination $Destination
    }
}

# The path translation and the quoting, tested directly: on Linux, GetFullPath
# never returns a drive path, so the end-to-end cases cannot reach that branch.
# Only these two functions are defined from build.ps1's syntax tree.
$syntax = [System.Management.Automation.Language.Parser]::ParseFile((Join-Path $kit 'build.ps1'), [ref]$null, [ref]$null)
foreach ($name in @('ConvertTo-MachinePath', 'ConvertTo-ShellWord')) {
    $definition = $syntax.Find({
            param($node)
            $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq $name
        }, $true)
    if (-not $definition) { throw ('build.ps1 defines no function ' + $name) }
    . ([scriptblock]::Create($definition.Extent.Text))
}

Test-Case 'translates drive paths to the machine mounts' {
    $expected = [ordered]@{
        'C:\Kits\docgen-toolchain'           = '/mnt/c/Kits/docgen-toolchain'
        "D:\Users\Mario Rossi\O'Brien's kit" = "/mnt/d/Users/Mario Rossi/O'Brien's kit"
        'e:\AppData\Local\docgen-toolchain'  = '/mnt/e/AppData/Local/docgen-toolchain'
        'C:'                                 = '/mnt/c'
        'C:\'                                = '/mnt/c'
        '/home/user/kits/docgen-toolchain'   = '/home/user/kits/docgen-toolchain'
    }
    foreach ($path in $expected.Keys) {
        $translated = ConvertTo-MachinePath $path
        Assert-True ($translated -ceq $expected[$path]) ($path + ' became ' + $translated)
    }
}

Test-Case 'refuses paths that are not on a drive letter' {
    foreach ($path in @('\\server\share\kits', '\\?\C:\Kits', '\\.\C:\Kits', '//server/share/kits', 'Kits\docgen')) {
        $translated = ConvertTo-MachinePath $path
        Assert-True ($translated -eq '') ($path + ' became ' + $translated)
    }
}

Test-Case 'quotes words that the shell turns back into the original text' {
    foreach ($text in @('/mnt/c/Kits/docgen', "/mnt/c/Users/Mario Rossi/It's a kit", "a'b''c'", 'x  y', '$HOME `id` "q" \n *')) {
        $back = (& bash -c ('printf %s ' + (ConvertTo-ShellWord $text))) -join "`n"
        Assert-True ($back -ceq $text) ($text + ' came back as ' + $back)
    }
}

Test-Case 'runs build.sh in the machine and prints one Windows registration command' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{}
    Assert-True ($result.Code -eq 0) ('exit code ' + $result.Code + ': ' + $result.Output)
    Assert-True ((Get-Call $result 'call machine inspect podman-machine-default').Count -eq 1) 'the machine state was not checked'
    Assert-True ((Get-Call $result 'call machine ssh podman-machine-default ').Count -eq 1) `
        ('no build through machine ssh: ' + ($result.Calls -join ' | '))
    Assert-True ((Get-Call $result 'arguments 4').Count -eq 1) 'the command did not reach machine ssh as one argument'
    $command = "command bash '" + $kit + "/build.sh' --recipe-dir '" + $case.Recipes + "' --no-register-hint"
    Assert-True ((Get-Call $result $command).Count -eq 1) ('unexpected command: ' + ((Get-Call $result 'command ') -join ''))
    $build = Get-Call $result 'podman build '
    Assert-True ($build.Count -eq 1) ('build.sh did not build: ' + ($result.Calls -join ' | '))
    Assert-True ($build[0].Contains('--secret id=build-ca,src=') -and $build[0].Contains('/build-ca.pem')) 'the staged machine bundle is not the build secret'
    Assert-True ($build[0].Contains('--tag localhost/docgen:' + $version)) 'the image tag is wrong'
    $recipe = Join-Path $case.Recipes ('docgen-' + $version + '.json')
    $bytes = [IO.File]::ReadAllBytes($recipe)
    Assert-True ($bytes[0] -eq [byte][char]'{') 'the recipe starts with a byte-order mark or other text'
    $json = [IO.File]::ReadAllText($recipe) | ConvertFrom-Json
    Assert-True ($json.images[0].local -eq $imageId) ('the recipe holds ' + $json.images[0].local)
    Assert-True ($result.Output.Contains('Built localhost/docgen:' + $version + ' (image ID ' + ('ab' * 32) + ').')) `
        'the image ID is not printed'
    Assert-True ($result.Output.Contains('Recipe: ' + $recipe)) 'the recipe path is not printed'
    $registration = Get-RegistrationLine $result
    Assert-True ($registration.Count -eq 1) ('expected one registration command, got: ' + ($registration -join ' | '))
    Assert-True ($registration[0] -ceq ("  sandbox-container --container-toolchain add '" + $recipe + "'")) $registration[0]
    # The kit's parent contains the recipe when DOCGEN_TEST_TMPDIR lies next to the kit.
    $expected = $kit
    if ($recipe.StartsWith((Split-Path -Parent $kit) + [IO.Path]::DirectorySeparatorChar)) { $expected = Join-Path $kit 'tests' }
    $location = Get-LocationLine $result
    Assert-True ($location.Count -eq 1) ('expected one Set-Location line, got: ' + ($location -join ' | '))
    Assert-True ($location[0] -ceq ("  Set-Location -LiteralPath '" + $expected + "'")) $location[0]
    Assert-True ($result.Output.Contains('not from your home directory')) 'the reason for the directory is not printed'
    Assert-True (@(Get-ChildItem -Force -LiteralPath $case.Recipes).Count -eq 1) 'files other than the recipe were left'
    Assert-True (-not (Get-Call $result 'command ')[0].Contains('--ca-bundle')) 'build.ps1 passed a CA bundle'
    $pems = @(Get-ChildItem -LiteralPath ([IO.Path]::GetTempPath()) -Filter 'docgen-build-ca-*' -ErrorAction SilentlyContinue)
    Assert-True ($pems.Count -eq 0) ('certificate files were written: ' + ($pems -join ', '))
}

Test-Case 'passes kit and recipe paths with spaces and apostrophes unchanged' {
    param($case)
    $copy = Join-Path $case.Work "It's a kit"
    Copy-Kit $copy
    $case.Script = Join-Path $copy 'build.ps1'
    $recipes = Join-Path $case.Work "O'Brien's recipes dir"
    $result = Invoke-Build $case @('-RecipeDir', $recipes) @{}
    Assert-True ($result.Code -eq 0) ('exit code ' + $result.Code + ': ' + $result.Output)
    $build = Get-Call $result 'podman build '
    Assert-True ($build.Count -eq 1 -and $build[0].Contains('--file ' + $copy + '/Containerfile')) `
        ('build.sh did not run from the copy: ' + ($result.Calls -join ' | '))
    $recipe = Join-Path $recipes ('docgen-' + $version + '.json')
    Assert-True (Test-Path -LiteralPath $recipe) ('no recipe in ' + $recipes)
    $registration = Get-RegistrationLine $result
    Assert-True ($registration.Count -eq 1) ('expected one registration command, got: ' + ($registration -join ' | '))
    Assert-True ($registration[0] -ceq ("  sandbox-container --container-toolchain add '" + $recipe.Replace("'", "''") + "'")) `
        $registration[0]
    # The kit's parent, $case.Work, contains the recipe: the command enters the kit's tests directory.
    $location = Get-LocationLine $result
    Assert-True ($location.Count -eq 1) ('expected one Set-Location line, got: ' + ($location -join ' | '))
    Assert-True ($location[0] -ceq ("  Set-Location -LiteralPath '" + (Join-Path $copy 'tests').Replace("'", "''") + "'")) `
        $location[0]
}

Test-Case 'enters the kit when its parent does not contain the recipe' {
    param($case)
    $copy = Join-Path (Join-Path $case.Work 'kits') 'docgen-toolchain'
    Copy-Kit $copy
    $case.Script = Join-Path $copy 'build.ps1'
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{}
    Assert-True ($result.Code -eq 0) ('exit code ' + $result.Code + ': ' + $result.Output)
    $location = Get-LocationLine $result
    Assert-True ($location.Count -eq 1) ('expected one Set-Location line, got: ' + ($location -join ' | '))
    Assert-True ($location[0] -ceq ("  Set-Location -LiteralPath '" + $copy + "'")) $location[0]
}

Test-Case 'reports a failed build and prints no registration command' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{ FAKE_BUILD_STATUS = '1' }
    Assert-True ($result.Code -ne 0) 'a failed build exits 0'
    Assert-True ($result.Output.Contains('the build in the Podman machine failed (exit code 1)')) $result.Output
    Assert-True ($result.Output.Contains('the machine saw the kit as ' + $kit + ' and the recipe directory as ' + $case.Recipes)) `
        $result.Output
    Assert-True ((Get-RegistrationLine $result).Count -eq 0) 'a registration command was printed'
    Assert-True (-not (Test-Path -LiteralPath $case.Recipes)) 'a recipe directory was created'
}

Test-Case 'reports an ssh that ends without rewriting the recipe' {
    param($case)
    [void](New-Item -ItemType Directory -Path $case.Recipes)
    $recipe = Join-Path $case.Recipes ('docgen-' + $version + '.json')
    [IO.File]::WriteAllText($recipe, '{}')
    (Get-Item -LiteralPath $recipe).LastWriteTimeUtc = [datetime]::UtcNow.AddDays(-1)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{ FAKE_SSH_STATUS = '0' }
    Assert-True ($result.Code -ne 0) 'a build that wrote no recipe exits 0'
    Assert-True ($result.Output.Contains('(exit code 0, but ' + $recipe + ' was not written)')) $result.Output
    Assert-True ((Get-RegistrationLine $result).Count -eq 0) 'a registration command was printed'
}

Test-Case 'reports a failed ssh' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{ FAKE_SSH_STATUS = '255' }
    Assert-True ($result.Code -ne 0) 'a failed ssh exits 0'
    Assert-True ($result.Output.Contains('the build in the Podman machine failed (exit code 255)')) $result.Output
}

Test-Case 'uses the machine named by -Machine' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes, '-Machine', 'other') @{}
    Assert-True ($result.Code -eq 0) ('exit code ' + $result.Code + ': ' + $result.Output)
    Assert-True ((Get-Call $result 'call machine inspect other').Count -eq 1) 'the named machine was not checked'
    Assert-True ((Get-Call $result 'call machine ssh other ').Count -eq 1) 'the build did not run in the named machine'
}

Test-Case 'refuses a stopped machine before building' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{ FAKE_STATE = 'stopped' }
    Assert-True ($result.Code -ne 0) 'a stopped machine is accepted'
    Assert-True ($result.Output.Contains('is stopped; start it with Podman Desktop or podman machine start')) $result.Output
    Assert-True ((Get-Call $result 'call machine ssh').Count -eq 0) 'build.sh ran'
}

Test-Case 'refuses a missing machine before building' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{ FAKE_STATE = 'missing' }
    Assert-True ($result.Code -ne 0) 'a missing machine is accepted'
    Assert-True ($result.Output.Contains('is missing')) $result.Output
    Assert-True ((Get-Call $result 'call machine ssh').Count -eq 0) 'build.sh ran'
}

Test-Case 'refuses a recipe directory inside the kit before any podman call' {
    param($case)
    foreach ($inside in @($kit, (Join-Path $kit 'recipes'))) {
        $result = Invoke-Build $case @('-RecipeDir', $inside) @{}
        Assert-True ($result.Code -ne 0) ('accepted ' + $inside)
        Assert-True ($result.Output.Contains('is inside the kit')) $result.Output
        Assert-True ($result.Calls.Count -eq 0) ('podman ran: ' + ($result.Calls -join ' | '))
    }
}

Test-Case 'defaults to LOCALAPPDATA' {
    param($case)
    $result = Invoke-Build $case @() @{ LOCALAPPDATA = $case.Work }
    Assert-True ($result.Code -eq 0) ('exit code ' + $result.Code + ': ' + $result.Output)
    Assert-True (Test-Path -LiteralPath (Join-Path $case.Work ('docgen-toolchain/docgen-' + $version + '.json'))) `
        'no recipe under LOCALAPPDATA'
}

if ($script:Failures) {
    Write-Output ([string]$script:Failures + ' build.ps1 test(s) failed')
    exit 1
}
Write-Output 'all build.ps1 tests passed'
