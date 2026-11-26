# Logic tests of build.ps1 (operator-kit spec: Windows build) on PowerShell 7,
# with a fake podman.exe first on PATH that records every call and answers like
# a Podman machine. The certificate export reads the .NET root stores, which
# exist on Linux too, so the temporary PEM file is created and removed for real.
# Windows PowerShell 5.1 and a real Podman machine are checked on Windows
# (tasks 8.2 and 9.1).
#
#   pwsh -NoProfile -File tests/windows/build_ps1_tests.ps1
#
# DOCGEN_TEST_TMPDIR names a directory that allows execution, for the fake
# podman.exe, when the default temporary directory does not.
Set-StrictMode -Version 3
$ErrorActionPreference = 'Stop'

$kit = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$version = ([IO.File]::ReadAllText((Join-Path $kit 'VERSION'))).Trim()
$tempRoot = if ($env:DOCGEN_TEST_TMPDIR) { $env:DOCGEN_TEST_TMPDIR } else { [IO.Path]::GetTempPath() }
$imageId = 'sha256:' + ('ab' * 32)

$fakePodman = @'
#!/bin/sh
# Fake podman.exe: records each call, then answers like a running Podman machine.
printf 'call %s\n' "$*" >> "$FAKE_LOG"
connection=''
if [ "$1" = --connection ]; then connection=$2; shift 2; fi
case "$1" in
    machine)
        if [ "${FAKE_STATE:-running}" = missing ]; then echo 'Error: VM does not exist' >&2; exit 125; fi
        printf '[{"Name":"%s","State":"%s"}]\n' "$3" "${FAKE_STATE:-running}" ;;
    system)
        printf '%s\n' '[{"Name":"podman-machine-default","URI":"ssh://user@127.0.0.1:1/run/user/1000/podman/podman.sock","Default":true},{"Name":"podman-machine-default-root","URI":"ssh://root@127.0.0.1:1/run/podman/podman.sock","Default":false}]' ;;
    info)
        if [ "$connection" = podman-machine-default-root ]; then echo false; else echo "${FAKE_ROOTLESS:-true}"; fi ;;
    build)
        for argument in "$@"; do
            case "$argument" in
                id=build-ca,src=*)
                    pem=${argument#id=build-ca,src=}
                    printf 'pem %s %s\n' "$pem" "$(grep -c 'BEGIN CERTIFICATE' "$pem" 2>/dev/null || echo 0)" >> "$FAKE_LOG" ;;
            esac
        done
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

function Initialize-Case {
    $work = Join-Path $tempRoot ('docgen-build-ps1-' + [guid]::NewGuid().ToString('N'))
    $bin = Join-Path $work 'bin'
    [void](New-Item -ItemType Directory -Path $bin)
    $fake = Join-Path $bin 'podman.exe'
    [IO.File]::WriteAllText($fake, $fakePodman.Replace("`r`n", "`n"))
    & chmod 0755 $fake
    $log = Join-Path $work 'podman.log'
    [IO.File]::WriteAllText($log, '')
    return [pscustomobject]@{ Work = $work; Bin = $bin; Log = $log; Recipes = (Join-Path $work 'recipes') }
}

function Invoke-Build($Case, [string[]]$Arguments, [hashtable]$Environment) {
    $saved = @{}
    $variables = @{ PATH = ($Case.Bin + [IO.Path]::PathSeparator + $env:PATH); FAKE_LOG = $Case.Log; FAKE_IMAGE_ID = $imageId }
    foreach ($key in $Environment.Keys) { $variables[$key] = $Environment[$key] }
    foreach ($key in $variables.Keys) {
        $saved[$key] = [Environment]::GetEnvironmentVariable($key)
        [Environment]::SetEnvironmentVariable($key, $variables[$key])
    }
    try {
        $output = @(& pwsh -NoProfile -File (Join-Path $kit 'build.ps1') @Arguments 2>&1 | ForEach-Object { [string]$_ })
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

function Get-PemLine($Result) {
    $lines = @($Result.Calls | Where-Object { $_ -like 'pem *' })
    Assert-True ($lines.Count -eq 1) ('expected one build with a PEM, got: ' + ($Result.Calls -join ' | '))
    return $lines[0].Split(' ')
}

Test-Case 'builds through the rootless connection and writes the recipe' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{}
    Assert-True ($result.Code -eq 0) ('exit code ' + $result.Code + ': ' + $result.Output)
    $build = @($result.Calls | Where-Object { $_ -like 'call --connection podman-machine-default build *' })
    Assert-True ($build.Count -eq 1) ('no build through the rootless connection: ' + ($result.Calls -join ' | '))
    Assert-True ($build[0].Contains('--build-arg KIT_VERSION=' + $version)) 'KIT_VERSION is not passed'
    Assert-True ($build[0].Contains('--tag localhost/docgen:' + $version)) 'the image tag is wrong'
    $recipe = Join-Path $case.Recipes ('docgen-' + $version + '.json')
    $bytes = [IO.File]::ReadAllBytes($recipe)
    Assert-True ($bytes[0] -eq [byte][char]'{') 'the recipe starts with a byte-order mark or other text'
    $json = [IO.File]::ReadAllText($recipe) | ConvertFrom-Json
    Assert-True ($json.images[0].local -eq $imageId) ('the recipe holds ' + $json.images[0].local)
    Assert-True ($result.Output.Contains("sandbox-container --container-toolchain add '" + $recipe + "'")) `
        'the registration command is not printed'
    Assert-True (@(Get-ChildItem -Force -LiteralPath $case.Recipes).Count -eq 1) 'files other than the recipe were left'
}

Test-Case 'exports the trusted roots to a temporary PEM and removes it' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{}
    Assert-True ($result.Code -eq 0) ('exit code ' + $result.Code + ': ' + $result.Output)
    $pem = Get-PemLine $result
    Assert-True ([int]$pem[2] -gt 0) 'the PEM held no certificate during the build'
    Assert-True (-not (Test-Path -LiteralPath $pem[1])) ('the PEM was not removed: ' + $pem[1])
}

Test-Case 'removes the PEM and writes no recipe when the build fails' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{ FAKE_BUILD_STATUS = '1' }
    Assert-True ($result.Code -ne 0) 'a failed build exits 0'
    Assert-True ($result.Output.Contains('the image build failed')) $result.Output
    $pem = Get-PemLine $result
    Assert-True (-not (Test-Path -LiteralPath $pem[1])) ('the PEM was not removed: ' + $pem[1])
    Assert-True (-not (Test-Path -LiteralPath $case.Recipes)) 'a recipe directory was created'
}

Test-Case 'refuses a stopped machine before building' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{ FAKE_STATE = 'stopped' }
    Assert-True ($result.Code -ne 0) 'a stopped machine is accepted'
    Assert-True ($result.Output.Contains('is stopped; start it with Podman Desktop or podman machine start')) $result.Output
    Assert-True (-not ($result.Calls -match ' build ')) 'build ran'
}

Test-Case 'refuses a missing machine before building' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{ FAKE_STATE = 'missing' }
    Assert-True ($result.Code -ne 0) 'a missing machine is accepted'
    Assert-True ($result.Output.Contains('is missing')) $result.Output
}

Test-Case 'refuses a rootful connection before building' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes, '-Connection', 'podman-machine-default-root') @{}
    Assert-True ($result.Code -ne 0) 'a rootful connection is accepted'
    Assert-True ($result.Output.Contains('is rootful')) $result.Output
    Assert-True (-not ($result.Calls -match ' build ')) 'build ran'
}

Test-Case 'refuses a missing connection before building' {
    param($case)
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes, '-Connection', 'other') @{}
    Assert-True ($result.Code -ne 0) 'a missing connection is accepted'
    Assert-True ($result.Output.Contains('the Podman connection other does not exist')) $result.Output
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
