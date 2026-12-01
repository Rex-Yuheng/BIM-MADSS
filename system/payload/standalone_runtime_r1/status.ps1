[CmdletBinding()]
param()
& (Join-Path $PSScriptRoot 'mas.ps1') -Command status
exit $LASTEXITCODE
