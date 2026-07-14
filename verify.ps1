[CmdletBinding()]
param([string]$VaultPath)

$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($VaultPath)) { $VaultPath = $PSScriptRoot }
$python = Get-Command python -ErrorAction SilentlyContinue
$prefix = @()
if (-not $python) {
    $python = Get-Command py -ErrorAction SilentlyContinue
    $prefix = @('-3')
}
if (-not $python) { throw 'Python 3.9 or newer is required.' }

& $python.Source @prefix (Join-Path $PSScriptRoot 'scripts\memory_harbor.py') verify --vault $VaultPath
if ($LASTEXITCODE -ne 0) { throw "Memory Harbor verification failed with exit code $LASTEXITCODE." }
