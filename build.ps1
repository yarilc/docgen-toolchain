<#
.SYNOPSIS
Builds the docgen image in the Podman machine's rootless engine and writes its
sandbox toolchain recipe outside the kit (README.md, Operators: Windows).

.DESCRIPTION
Runs podman.exe with the machine's rootless connection, so the image lands in
the storage where the sandbox's toolchain command looks for local images.
The certificates of the Windows trusted root stores verify the build's
downloads: they are exported to a temporary PEM file, passed as the build-ca
build secret, and deleted when the script ends. The script never changes the
sandbox toolchain library: it prints the command that registers the recipe.

.PARAMETER Connection
The rootless Podman connection of the machine (default: podman-machine-default).

.PARAMETER Machine
The Podman machine that serves the connection (default: podman-machine-default).

.PARAMETER RecipeDir
Where to write docgen-<version>.json (default: %LOCALAPPDATA%\docgen-toolchain).
#>
[CmdletBinding()]
param(
    [string]$Connection = 'podman-machine-default',
    [string]$Machine = 'podman-machine-default',
    [string]$RecipeDir = ''
)

Set-StrictMode -Version 3
$ErrorActionPreference = 'Stop'

$Wrappers = 'sandbox-container, claude-container, codex-container, opencode-container, pi-container or antigravity-container'

function Exit-Build([string]$Message) {
    [Console]::Error.WriteLine('build.ps1: ' + $Message)
    exit 1
}

function Invoke-Podman {
    # Runs podman.exe with the arguments; returns its standard output lines and sets $LASTEXITCODE.
    param([string[]]$Arguments)
    $output = @(& podman.exe @Arguments)
    return , $output
}

function Get-FullPath([string]$Path) {
    return [IO.Path]::GetFullPath($Path).TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
}

function Test-Inside([string]$Path, [string]$Directory) {
    $comparison = [StringComparison]::OrdinalIgnoreCase
    if ([IO.Path]::DirectorySeparatorChar -eq '/') { $comparison = [StringComparison]::Ordinal }
    if ([string]::Equals($Path, $Directory, $comparison)) { return $true }
    foreach ($separator in @([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)) {
        if ($Path.StartsWith($Directory + $separator, $comparison)) { return $true }
    }
    return $false
}

function Export-TrustedRoot([string]$Path) {
    # Writes the certificates of the machine's and the user's trusted root stores as PEM.
    $builder = New-Object System.Text.StringBuilder
    $count = 0
    foreach ($location in @('LocalMachine', 'CurrentUser')) {
        $store = New-Object System.Security.Cryptography.X509Certificates.X509Store('Root', $location)
        try {
            $store.Open([System.Security.Cryptography.X509Certificates.OpenFlags]::ReadOnly)
        } catch {
            continue
        }
        try {
            foreach ($certificate in $store.Certificates) {
                $base64 = [Convert]::ToBase64String($certificate.RawData)
                [void]$builder.Append("-----BEGIN CERTIFICATE-----`n")
                for ($offset = 0; $offset -lt $base64.Length; $offset += 64) {
                    [void]$builder.Append($base64.Substring($offset, [Math]::Min(64, $base64.Length - $offset)) + "`n")
                }
                [void]$builder.Append("-----END CERTIFICATE-----`n")
                $count++
            }
        } finally {
            $store.Close()
        }
    }
    if ($count -eq 0) { Exit-Build 'no certificate found in the Windows trusted root stores' }
    [IO.File]::WriteAllText($Path, $builder.ToString(), (New-Object System.Text.ASCIIEncoding))
}

$kit = Get-FullPath $PSScriptRoot
$version = ([IO.File]::ReadAllText((Join-Path $kit 'VERSION'))).Trim()
if ($version -notmatch '^[0-9A-Za-z][0-9A-Za-z._+-]*$') { Exit-Build ('VERSION holds an invalid version: ' + $version) }
$image = 'localhost/docgen:' + $version

# The recipe must stay outside the kit: the sandbox refuses a recipe inside a
# session's writable mounts, and the kit must not become a workspace.
if (-not $RecipeDir) {
    if (-not $env:LOCALAPPDATA) { Exit-Build 'LOCALAPPDATA is not set; pass -RecipeDir' }
    $RecipeDir = Join-Path $env:LOCALAPPDATA 'docgen-toolchain'
}
$RecipeDir = Get-FullPath $RecipeDir
if (Test-Inside $RecipeDir $kit) {
    Exit-Build ('the recipe directory ' + $RecipeDir + ' is inside the kit; the sandbox refuses recipes inside a ' +
        "session's writable mounts, so choose a directory outside it (-RecipeDir)")
}

# The image must land in the machine's rootless storage, where the sandbox runs.
if (-not (Get-Command -Name 'podman.exe' -CommandType Application -ErrorAction SilentlyContinue)) {
    Exit-Build 'podman.exe was not found; install Podman Desktop and create a rootless machine (README.md)'
}
$state = ''
$inspected = Invoke-Podman @('machine', 'inspect', $Machine)
if ($LASTEXITCODE -eq 0) {
    try {
        # Windows PowerShell 5.1 returns a JSON array as one object: unroll it from a variable.
        $parsed = ($inspected -join "`n") | ConvertFrom-Json
        $state = [string](@($parsed)[0].State)
    } catch {
        $state = ''
    }
}
if ($state -ne 'running') {
    if (-not $state) { $state = 'missing' }
    Exit-Build ('the Podman machine ' + $Machine + ' is ' + $state + '; start it with Podman Desktop or ' +
        'podman machine start, then run build.ps1 again')
}
$listed = Invoke-Podman @('system', 'connection', 'list', '--format', 'json')
$names = @()
if ($LASTEXITCODE -eq 0) {
    try {
        $parsed = ($listed -join "`n") | ConvertFrom-Json
        $names = @(foreach ($item in @($parsed)) { [string]$item.Name })
    } catch {
        $names = @()
    }
}
if ($names -notcontains $Connection) {
    Exit-Build ('the Podman connection ' + $Connection + ' does not exist; pass the rootless connection of ' +
        'the machine with -Connection (podman system connection list)')
}
$rootless = Invoke-Podman @('--connection', $Connection, 'info', '--format', '{{.Host.Security.Rootless}}')
if ($LASTEXITCODE -ne 0) { Exit-Build ('podman info failed for the connection ' + $Connection) }
if ((($rootless -join '').Trim()) -ne 'true') {
    Exit-Build ('the connection ' + $Connection + ' is rootful; the sandbox uses the machine''s rootless ' +
        'engine, so pass its rootless connection with -Connection')
}

$pem = Join-Path ([IO.Path]::GetTempPath()) ('docgen-build-ca-' + [guid]::NewGuid().ToString('N') + '.pem')
$staged = ''
try {
    Export-TrustedRoot $pem
    Write-Output ('Building ' + $image + ' (this takes several minutes)')
    & podman.exe --connection $Connection build --secret ('id=build-ca,src=' + $pem) `
        --build-arg ('KIT_VERSION=' + $version) --tag $image --file (Join-Path $kit 'Containerfile') $kit
    if ($LASTEXITCODE -ne 0) { Exit-Build ('the image build failed (exit code ' + $LASTEXITCODE + ')') }

    $id = ((Invoke-Podman @('--connection', $Connection, 'image', 'inspect', '--format', '{{.Id}}', $image)) -join '').Trim()
    if ($LASTEXITCODE -ne 0 -or -not $id) { Exit-Build ('cannot inspect ' + $image + ' after the build') }

    [void](New-Item -ItemType Directory -Force -Path $RecipeDir)
    $recipe = Join-Path $RecipeDir ('docgen-' + $version + '.json')
    $staged = Join-Path $RecipeDir ('.docgen-' + $version + '.' + [guid]::NewGuid().ToString('N') + '.tmp')
    $text = Invoke-Podman @('--connection', $Connection, 'run', '--rm', '--network=none', $image, 'docgen-recipe',
        '--image-id', $id)
    if ($LASTEXITCODE -ne 0) { Exit-Build ('cannot generate the recipe with ' + $image) }
    [IO.File]::WriteAllText($staged, (($text -join "`n") + "`n"), (New-Object System.Text.UTF8Encoding($false)))
    Move-Item -Force -LiteralPath $staged -Destination $recipe
    $staged = ''
} finally {
    if (Test-Path -LiteralPath $pem) { Remove-Item -Force -LiteralPath $pem }
    if ($staged -and (Test-Path -LiteralPath $staged)) { Remove-Item -Force -LiteralPath $staged }
}

Write-Output ''
Write-Output ('Built ' + $image + ' (image ID ' + ($id -replace '^sha256:', '') + ').')
Write-Output ('Recipe: ' + $recipe)
Write-Output ''
Write-Output ('Register the toolchain from PowerShell with any sandbox wrapper (' + $Wrappers + '), for example:')
Write-Output ''
Write-Output ('  sandbox-container --container-toolchain add ''' + $recipe + '''')
Write-Output ''
Write-Output 'Close the sessions that have a container engine before registering a new version.'
