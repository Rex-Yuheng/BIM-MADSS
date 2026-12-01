# Register the BIM-MADSS Revit 2026 add-in for the current Windows user.
# Run after Setup MAS.cmd. Writes BimMasLiveLink.json next to the add-in DLL and the .addin manifest to
# %APPDATA%\Autodesk\Revit\Addins\2026. Close Revit first.
# Usage: pwsh -File "Install-RevitAddin.ps1" [-AppRoot <MAS App folder>] [-RevitDir <Revit 2026 folder>]
param([string]$AppRoot = (Join-Path $env:LOCALAPPDATA 'MAS\App'),
      [string]$RevitDir = 'C:\Program Files\Autodesk\Revit 2026')
$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
if (-not (Test-Path (Join-Path $AppRoot 'dynamo\MAS Assessment.dyn'))) { throw "MAS App folder not found: $AppRoot (run Setup MAS.cmd first or pass -AppRoot)" }
$dynamo = Join-Path $RevitDir 'AddIns\DynamoForRevit'
if (-not (Test-Path $dynamo)) { throw "Dynamo for Revit not found: $dynamo (pass -RevitDir)" }
$settings = [ordered]@{
  app_root = $AppRoot; dynamo_dir = $dynamo; graph_relative = 'dynamo\MAS Assessment.dyn'; auto_connect = $true
  auto_connect_path_prefixes = @()   # empty: every opened project may connect
  preload_assemblies = @('dynamo\project_client_lifecycle_r1\MasProjectClientLifecycle.dll')
  pipe_name = 'BimMasLiveLink'; log_path = (Join-Path $env:LOCALAPPDATA 'MAS\livelink.log')
}
$settings | ConvertTo-Json | Set-Content (Join-Path $here 'BimMasLiveLink.json') -Encoding utf8
$addins = Join-Path $env:APPDATA 'Autodesk\Revit\Addins\2026'
New-Item -ItemType Directory $addins -Force | Out-Null
@"
<?xml version="1.0" encoding="utf-8"?>
<RevitAddIns>
  <AddIn Type="Application">
    <Name>BIM-MADSS Live Link</Name>
    <Assembly>$(Join-Path $here 'BimMasLiveLink.dll')</Assembly>
    <AddInId>5b0d6f3e-8a51-4a4f-9a51-3d2b6c1e7f42</AddInId>
    <FullClassName>BimMasLiveLink.App</FullClassName>
    <VendorId>BIMMADSS</VendorId>
    <VendorDescription>BIM-MADSS connection between Revit and the local MAS service</VendorDescription>
  </AddIn>
</RevitAddIns>
"@ | Set-Content (Join-Path $addins 'BimMasLiveLink.addin') -Encoding utf8
"Registered: $(Join-Path $addins 'BimMasLiveLink.addin')"
"Settings:   $(Join-Path $here 'BimMasLiveLink.json')"
