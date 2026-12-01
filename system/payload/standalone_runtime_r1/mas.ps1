[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('check', 'start', 'status', 'stop')][string]$Command)
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSEdition -ne 'Core' -or $PSVersionTable.PSVersion.Major -ne 7 -or $PSVersionTable.PSVersion.PreReleaseLabel) { throw 'STABLE_POWERSHELL_7_REQUIRED' }
$env:MAS_PWSH_EXE = Join-Path $PSHOME 'pwsh.exe'
# The selected current entry owns runtime checks, custody and normal lifecycle.
& (Join-Path $PSScriptRoot 'mas_current.ps1') -Command $Command
exit $LASTEXITCODE
