# Ask the BIM-MADSS Revit add-in (running in an open Revit 2026) to create a new project from a spec written by
# rvt_spec_from_package.py: the materials with their MAS library binding and, for a model spec, four walls.
# The new project is saved to -Out and closed. Revit must be open with the add-in loaded.
# Usage: create_rvt_sample.ps1 -Spec <materials.json|model.json> -Out <new .rvt>
param([Parameter(Mandatory)][string]$Spec, [Parameter(Mandatory)][string]$Out, [int]$RevitPid = 0)
$revit = if ($RevitPid) { Get-Process -Id $RevitPid } else { Get-Process Revit -ErrorAction Stop | Select-Object -First 1 }
$client = New-Object IO.Pipes.NamedPipeClientStream('.', "BimMasLiveLink.$($revit.Id)", [IO.Pipes.PipeDirection]::InOut)
$client.Connect(10000)
$writer = New-Object IO.StreamWriter($client, (New-Object Text.UTF8Encoding($false))); $writer.AutoFlush = $true
$reader = New-Object IO.StreamReader($client, (New-Object Text.UTF8Encoding($false)))
$writer.WriteLine((@{ action = 'create_sample'; path = (Resolve-Path $Spec).Path; out = [IO.Path]::GetFullPath($Out) } | ConvertTo-Json -Compress))
$reader.ReadLine()
$client.Dispose()
