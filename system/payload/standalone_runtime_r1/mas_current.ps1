[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('check', 'start', 'status', 'stop')][string]$Command)
$ErrorActionPreference = 'Stop'
# The installed versioned entry owns runtime checks, custody and normal lifecycle.
& (Join-Path $PSScriptRoot 'mas_web_context_assets_r1.ps1') -Command ($Command.ToLowerInvariant())
exit $LASTEXITCODE
