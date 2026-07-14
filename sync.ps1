[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$Message,
    [switch]$NoPush
)

$ErrorActionPreference = 'Stop'
$python = Get-Command python -ErrorAction SilentlyContinue
$prefix = @()
if (-not $python) {
    $python = Get-Command py -ErrorAction SilentlyContinue
    $prefix = @('-3')
}
if (-not $python) { throw 'Python 3.9 or newer is required.' }

$arguments = @($prefix) + @(
    (Join-Path $PSScriptRoot 'scripts\memory_harbor.py'),
    'sync', '--vault', $PSScriptRoot, '--message', $Message
)
if ($NoPush) { $arguments += '--no-push' }
& $python.Source @arguments
if ($LASTEXITCODE -ne 0) { throw "Memory Harbor synchronization failed with exit code $LASTEXITCODE." }
