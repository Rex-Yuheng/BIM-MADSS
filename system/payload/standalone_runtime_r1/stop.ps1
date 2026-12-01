[CmdletBinding()]
param()
& (Join-Path $PSScriptRoot 'mas.ps1') -Command stop
exit $LASTEXITCODE
