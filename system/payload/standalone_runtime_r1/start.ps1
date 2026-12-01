[CmdletBinding()]
param()
& (Join-Path $PSScriptRoot 'mas.ps1') -Command start
exit $LASTEXITCODE
