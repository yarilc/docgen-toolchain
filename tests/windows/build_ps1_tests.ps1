# Logic tests of build.ps1 (operator-kit spec: Windows build) on PowerShell 7
# for Linux, run as a non-root user because build.sh refuses root.
#
# A fake podman.exe, first on PATH, records each call and answers machine list,
# inspect, start and stop from one state file per machine (FAKE_MACHINES), so
# the machine lease of build.ps1 runs against it. Its "machine ssh" runs the command it receives with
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
# The Hull wrappers that the registration hint names, as in build.sh and README.md.
$expectedWrappers = 'hull-core, hull-amber, hull-cobalt, hull-jade, hull-opal, hull-quartz or hull-slate'
$version = ([IO.File]::ReadAllText((Join-Path $kit 'VERSION'))).Trim()
$tempRoot = if ($env:DOCGEN_TEST_TMPDIR) { $env:DOCGEN_TEST_TMPDIR } else { [IO.Path]::GetTempPath() }
$imageId = 'sha256:' + ('ab' * 32)

$fakePodmanExe = @'
#!/bin/sh
# Fake podman.exe: records each call, then answers like a running Podman machine.
printf 'call %s\n' "$*" >> "$FAKE_LOG"
if [ -n "${CONTAINER_HOST:-}${CONTAINER_CONNECTION:-}${DOCKER_HOST:-}" ]; then
    printf 'connection variables reached podman.exe\n' >> "$FAKE_LOG"
fi
case "$1 $2" in
    'machine list')
        sep=''
        printf '['
        for f in "$FAKE_MACHINES"/*; do
            [ -e "$f" ] || continue
            running=false
            [ "$(cat "$f")" = running ] && running=true
            printf '%s{"Name":"%s","Running":%s,"Starting":false}' "$sep" "$(basename "$f")" "$running"
            sep=','
        done
        printf ']\n' ;;
    'machine inspect')
        if [ ! -e "$FAKE_MACHINES/$3" ]; then echo 'Error: VM does not exist' >&2; exit 125; fi
        printf '[{"Name":"%s","State":"%s","Rootful":%s}]\n' "$3" "$(cat "$FAKE_MACHINES/$3")" "${FAKE_ROOTFUL:-false}" ;;
    'machine start')
        echo running > "$FAKE_MACHINES/$3" ;;
    'machine stop')
        echo stopped > "$FAKE_MACHINES/$3" ;;
    'machine ssh')
        if [ "$(cat "$FAKE_MACHINES/$3")" != running ]; then echo "machine $3 is not running" >&2; exit 125; fi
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
    $machines = Join-Path $work 'machines'
    [void](New-Item -ItemType Directory -Path $machines)
    [IO.File]::WriteAllText((Join-Path $machines 'hull'), "running`n")
    return [pscustomobject]@{
        Work = $work; Bin = $bin; Log = $log; Ca = $ca; Recipes = (Join-Path $work 'recipes')
        Script = (Join-Path $kit 'build.ps1'); Machines = $machines; LocalAppData = (Join-Path $work 'localappdata')
    }
}

function Invoke-Build($Case, [string[]]$Arguments, [hashtable]$Environment) {
    $saved = @{}
    $variables = @{
        PATH = ($Case.Bin + [IO.Path]::PathSeparator + $env:PATH); FAKE_LOG = $Case.Log; FAKE_IMAGE_ID = $imageId
        FAKE_CA = $Case.Ca; FAKE_MACHINES = $Case.Machines; LOCALAPPDATA = $Case.LocalAppData
        HULL_CORE_WINDOWS_MACHINE = $null; CONTAINER_HOST = 'tcp://127.0.0.1:9999'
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

function Write-MachineState($Case, [string]$Name, [string]$State) {
    # A machine of the fake podman.exe: running or stopped; $null removes it.
    $path = Join-Path $Case.Machines $Name
    if ([string]::IsNullOrEmpty($State)) { Remove-Item -LiteralPath $path } else { [IO.File]::WriteAllText($path, $State + "`n") }
}

function Get-MachineState($Case, [string]$Name) {
    return ([IO.File]::ReadAllText((Join-Path $Case.Machines $Name))).Trim()
}

function Get-Call($Result, [string]$Prefix) {
    # The logged calls that start with the prefix.
    return , @($Result.Calls | Where-Object { $_.StartsWith($Prefix) })
}

function Get-RegistrationLine($Result) {
    return , @($Result.Output.Split("`n") | Where-Object { $_.Contains('--hull-toolchain add') })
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
    Assert-True ($result.Output.Contains('any sandbox wrapper (' + $expectedWrappers + ')')) 'registration hint does not name all seven Hull wrappers'
    Assert-True ((Get-Call $result 'call machine list --format json').Count -eq 1) 'the machines were not listed'
    Assert-True ((Get-Call $result 'call machine inspect hull').Count -eq 1) 'the machine was not inspected'
    Assert-True ((Get-Call $result 'connection variables').Count -eq 0) 'connection variables reached podman.exe'
    Assert-True ((Get-Call $result 'call machine ssh hull ').Count -eq 1) `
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
    Assert-True ($registration[0] -ceq ("  hull-core --hull-toolchain add '" + $recipe + "'")) $registration[0]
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
    Assert-True ($registration[0] -ceq ("  hull-core --hull-toolchain add '" + $recipe.Replace("'", "''") + "'")) `
        $registration[0]
    # The kit's parent, $case.Work, contains the recipe: the command enters the kit's tests directory.
    $location = Get-LocationLine $result
    Assert-True ($location.Count -eq 1) ('expected one Set-Location line, got: ' + ($location -join ' | '))
    Assert-True ($location[0] -ceq ("  Set-Location -LiteralPath '" + (Join-Path $copy 'tests').Replace("'", "''") + "'")) `
        $location[0]
}

Test-Case 'refuses a kit whose parent contains the recipe and that has no tests directory' {
    param($case)
    $copy = Join-Path $case.Work 'docgen-toolchain-v1.1.0'
    Copy-Kit $copy
    Remove-Item -LiteralPath (Join-Path $copy 'tests') -Recurse -Force
    $case.Script = Join-Path $copy 'build.ps1'
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{}
    Assert-True ($result.Code -ne 0) 'a kit without tests directory was accepted'
    $expected = 'the kit has no tests directory (' + (Join-Path $copy 'tests') + '); move the kit into a subdirectory such as C:\Kits\ and run the build again'
    Assert-True ($result.Output.Contains($expected)) ('missing relocation guidance: ' + $result.Output)
    Assert-True ((Get-Call $result 'podman build ').Count -eq 0) 'the image was built'
    Assert-True ((Get-RegistrationLine $result).Count -eq 0) 'a registration command was printed'
    Assert-True (-not (Test-Path -LiteralPath $case.Recipes)) 'a recipe directory was created'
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
    Assert-True ((Get-Call $result 'call machine stop hull').Count -eq 1) 'the lease was not left after the failure'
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

Test-Case 'uses the machine named by -Machine over HULL_CORE_WINDOWS_MACHINE' {
    param($case)
    Write-MachineState $case 'hull' 'stopped'
    Write-MachineState $case 'dev' 'stopped'
    Write-MachineState $case 'other' 'stopped'
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{ HULL_CORE_WINDOWS_MACHINE = 'dev' }
    Assert-True ($result.Code -eq 0) ('exit code ' + $result.Code + ': ' + $result.Output)
    Assert-True ((Get-Call $result 'call machine ssh dev ').Count -eq 1) 'the build did not run in the machine of the variable'
    [IO.File]::WriteAllText($case.Log, '')
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes, '-Machine', 'other') @{ HULL_CORE_WINDOWS_MACHINE = 'dev' }
    Assert-True ($result.Code -eq 0) ('exit code ' + $result.Code + ': ' + $result.Output)
    Assert-True ((Get-Call $result 'call machine inspect other').Count -eq 1) 'the named machine was not checked'
    Assert-True ((Get-Call $result 'call machine ssh other ').Count -eq 1) 'the build did not run in the named machine'
    Assert-True ((Get-Call $result 'call machine ssh dev').Count -eq 0) 'the variable won over -Machine'
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes, '-Machine', 'bad name') @{}
    Assert-True ($result.Code -ne 0) 'an invalid machine name is accepted'
}

Test-Case 'starts a stopped machine for the build and stops it after' {
    param($case)
    Write-MachineState $case 'hull' 'stopped'
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{}
    Assert-True ($result.Code -eq 0) ('exit code ' + $result.Code + ': ' + $result.Output)
    $order = @($result.Calls | Where-Object { $_.StartsWith('call machine ') } | ForEach-Object { (@($_ -split ' ') | Select-Object -First 4) -join ' ' })
    $expected = 'call machine list --format|call machine inspect hull|call machine start hull|call machine ssh hull|call machine stop hull'
    Assert-True (($order -join '|') -ceq $expected) ('machine calls: ' + ($order -join '|'))
    Assert-True ((Get-MachineState $case 'hull') -ceq 'stopped') 'the machine was left running'
    $sessions = [IO.Path]::Combine($case.LocalAppData, 'hull', 'machines', 'hull', 'sessions')
    Assert-True (@([IO.Directory]::GetFiles($sessions, '*.lock')).Count -eq 0) 'a session file was left'
}

Test-Case 'keeps the machine running while another session holds the lease' {
    param($case)
    $sessions = [IO.Path]::Combine($case.LocalAppData, 'hull', 'machines', 'hull', 'sessions')
    [void][IO.Directory]::CreateDirectory($sessions)
    $held = New-Object IO.FileStream((Join-Path $sessions 'wrapper.lock'), [IO.FileMode]::CreateNew,
        [IO.FileAccess]::ReadWrite, [IO.FileShare]::None, 1, [IO.FileOptions]::DeleteOnClose)
    try {
        $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{}
    } finally {
        $held.Dispose()
    }
    Assert-True ($result.Code -eq 0) ('exit code ' + $result.Code + ': ' + $result.Output)
    Assert-True ((Get-Call $result 'call machine start').Count -eq 0) 'a running machine was started'
    Assert-True ((Get-Call $result 'call machine stop').Count -eq 0) 'the machine was stopped under a session'
    Assert-True ((Get-MachineState $case 'hull') -ceq 'running') 'the machine was stopped'
}

Test-Case 'refuses while another Podman machine runs' {
    param($case)
    Write-MachineState $case 'hull' 'stopped'
    Write-MachineState $case 'podman-machine-default' 'running'
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{}
    Assert-True ($result.Code -ne 0) 'another running machine is accepted'
    Assert-True ($result.Output.Contains('another Podman machine (podman-machine-default) is running')) $result.Output
    Assert-True ($result.Output.Contains('podman machine stop podman-machine-default')) $result.Output
    Assert-True ((Get-Call $result 'call machine start').Count -eq 0) 'a machine was started'
    Assert-True ((Get-Call $result 'call machine ssh').Count -eq 0) 'build.sh ran'
    Assert-True ((Get-Call $result 'call machine stop').Count -eq 0) 'a machine was stopped'
    Assert-True ((Get-MachineState $case 'podman-machine-default') -ceq 'running') 'the other machine was stopped'
}

Test-Case 'refuses a missing or rootful machine before building' {
    param($case)
    Write-MachineState $case 'hull' $null
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{}
    Assert-True ($result.Code -ne 0) 'a missing machine is accepted'
    Assert-True ($result.Output.Contains('the Podman machine hull does not exist')) $result.Output
    Assert-True ($result.Output.Contains('--hull-install')) $result.Output
    Write-MachineState $case 'hull' 'stopped'
    $result = Invoke-Build $case @('-RecipeDir', $case.Recipes) @{ FAKE_ROOTFUL = 'true' }
    Assert-True ($result.Code -ne 0) 'a rootful machine is accepted'
    Assert-True ($result.Output.Contains('must use rootless Podman')) $result.Output
    Assert-True ((Get-Call $result 'call machine start').Count -eq 0) 'a rootful machine was started'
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
