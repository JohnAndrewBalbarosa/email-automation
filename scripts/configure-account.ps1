[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('gmail', 'outlook')][string]$Provider,
    [string]$OAuthClientFile,
    [string]$Account,
    [string]$BrowserProfile,
    [switch]$AuthorizeOnly,
    [switch]$ConfigureOnly
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
foreach ($tool in @('ortie', 'himalaya')) {
    if (-not (Test-Path -LiteralPath (Join-Path $projectRoot ".tools\bin\$tool.exe"))) {
        throw 'Run scripts/install-tools.ps1 first.'
    }
}
if ($AuthorizeOnly -and $ConfigureOnly) { throw 'Choose one setup mode.' }
$python = Get-Command python -ErrorAction Stop
if (-not $Account) { $Account = $Provider }
if ($AuthorizeOnly) {
    $setupArgs = @('sign-in', '--account', $Account)
} else {
    $setupArgs = @('add-account', '--account', $Account, '--provider', $Provider)
    if ($OAuthClientFile) { $setupArgs += @('--oauth-client-file', $OAuthClientFile) }
    if ($ConfigureOnly) { $setupArgs += '--configure-only' }
}
if ($BrowserProfile) { $setupArgs += @('--browser-profile', $BrowserProfile) }
& $python.Source (Join-Path $projectRoot 'src\main.py') @setupArgs
exit $LASTEXITCODE
