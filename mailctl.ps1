$ErrorActionPreference = 'Stop'
$projectRoot = $PSScriptRoot
$python = Get-Command python -ErrorAction Stop
& $python.Source (Join-Path $projectRoot 'src\main.py') @args
exit $LASTEXITCODE
