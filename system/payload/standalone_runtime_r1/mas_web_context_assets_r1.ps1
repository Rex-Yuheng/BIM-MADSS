[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('check', 'start', 'status', 'stop')][string]$Command)
$ErrorActionPreference = 'Stop'
if ($PSVersionTable.PSEdition -ne 'Core' -or $PSVersionTable.PSVersion.Major -ne 7 -or $PSVersionTable.PSVersion.PreReleaseLabel) { throw 'STABLE_POWERSHELL_7_REQUIRED' }
$env:MAS_PWSH_EXE = Join-Path $PSHOME 'pwsh.exe'
$localPython = Join-Path $PSScriptRoot 'venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $localPython -PathType Leaf)) { throw 'PREPARE_PRODUCT_LOCAL_RUNTIME_FIRST' }
& $localPython -I -B -X utf8 (Join-Path $PSScriptRoot 'mas_independent_web_context_assets_r1.py') $Command
exit $LASTEXITCODE
