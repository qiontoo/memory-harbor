[CmdletBinding()]
param(
    [ValidateSet('all', 'codex', 'claude', 'gemini', 'opencode')]
    [string[]]$Agent = @('all'),
    [string]$VaultPath,
    [switch]$DryRun,
    [switch]$Uninstall
)

$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($VaultPath)) { $VaultPath = $PSScriptRoot }
$python = Get-Command python -ErrorAction SilentlyContinue
$prefix = @()
if (-not $python) {
    $python = Get-Command py -ErrorAction SilentlyContinue
    $prefix = @('-3')
}
if (-not $python) { throw 'Python 3.9 or newer is required.' }

$command = if ($Uninstall) { 'uninstall' } else { 'install' }
$arguments = @($prefix) + @(
    (Join-Path $PSScriptRoot 'scripts\memory_harbor.py'),
    $command,
    '--vault', $VaultPath,
    '--agent'
) + @($Agent)
if ($DryRun) { $arguments += '--dry-run' }

& $python.Source @arguments
if ($LASTEXITCODE -ne 0) { throw "Memory Harbor $command failed with exit code $LASTEXITCODE." }
