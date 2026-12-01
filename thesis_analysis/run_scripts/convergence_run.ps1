# Convergence run for one seed on External wall 01, 500-600 mm.
# 1) NSGA-II with a large evaluation limit. After every generation the hypervolume is computed from the store
#    (run_extract.py, read-only; the API cannot return run states over 16 MB). The search is ended (same command as
#    the End button, sent until the run shows cancel_requested) at MaxGen generations, or earlier when the
#    hypervolume changed by less than Tol over Window generations (unless -NoEarlyStop). All reported numbers are
#    cut at the stop generation. 2) Optional random sampling with the same number of distinct combinations.
param([string]$Root = 'C:\BIM-MAS\thesis_evidence\convergence_seed42', [int]$MaxGen = 10, [double]$Tol = 0.01, [int]$Window = 5,
      [int]$Seed = 42, [switch]$NoEarlyStop, [switch]$NoRandom)
$store = $(if ($env:MAS_STORE) { $env:MAS_STORE } else { 'C:/BIM-MAS/runs/t36/Data/store/application.sqlite3' })
New-Item -ItemType Directory $Root -Force | Out-Null
$log = Join-Path $Root 'run_log.txt'
function Log($t) { Add-Content $log ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + '  ' + $t) -Encoding utf8; $t }
function Get-Runs { ((Invoke-WebRequest http://127.0.0.1:43808/api/optimization-runs -TimeoutSec 60).Content | ConvertFrom-Json).runs }
function Extract($id, $g, $out) { python -I C:\BIM-MAS\_tools\run_extract.py $store $id $out $g | Out-Null; Get-Content $out -Raw | ConvertFrom-Json }
function Cancel($id) {
  node C:\BIM-MAS\_tools\masctl.mjs eval "const cmd={schema_version:'mas-component-optimization-command/1.0',execution_scope:'component',component_category:'external_wall',thickness_policy:'component_total_thickness_interval_qualified_slot_choices',request_id:crypto.randomUUID(),action:'cancel',run_id:'$id'}; const r=await fetch('/api/optimization-runs/component',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(cmd)}); return r.status"
}
$nsgaDir = Join-Path $Root "nsga2_seed$Seed"; New-Item -ItemType Directory $nsgaDir -Force | Out-Null
$before = @(Get-Runs | ForEach-Object run_id)
$job = Start-Job -ScriptBlock { param($r, $sd) pwsh -NoProfile -Command "& C:\BIM-MAS\_tools\robust_series.ps1 -Root '$r' -Limit 5000 -Runs @('nsga2:$sd')" } -ArgumentList $Root, $Seed
$run = $null; while (-not $run) { Start-Sleep 10; $run = Get-Runs | Where-Object { $_.run_id -notin $before } | Select-Object -First 1 }
$id = $run.run_id
Log "NSGA-II started: $id (seed $Seed; stop at $MaxGen generations$(if (-not $NoEarlyStop) { " or HV change < $($Tol*100) % over $Window generations" }))"
$lastGen = 0; $stopGen = $null; $tmp = Join-Path $nsgaDir 'store_extract_live.json'
while ($true) {
  Start-Sleep 30
  try { $r = Get-Runs | Where-Object run_id -eq $id } catch { continue }
  $g = [int]$r.generations_completed
  if (-not $stopGen -and $g -gt $lastGen) {
    $x = Extract $id $g $tmp; $curve = @($x.hv_by_generation)
    $c = $curve[-1]; Log ("gen {0}: distinct {1}, usable {2}, HV {3:N1}" -f $c.generation, $c.distinct, $c.usable, $c.hv); $lastGen = $g
    $reason = $null
    if ($g -ge $MaxGen) { $reason = "reached $MaxGen generations" }
    elseif (-not $NoEarlyStop -and $curve.Count -gt $Window) {
      $a = $curve[-1 - $Window].hv; $b = $c.hv
      if ($a -gt 0 -and [math]::Abs($b - $a) / $a -lt $Tol) { $reason = ("HV changed by {0:N2} % over the last {1} generations (< {2} %)" -f (100 * [math]::Abs($b - $a) / $a), $Window, $Tol * 100) }
    }
    if ($reason) { $stopGen = $g; Log "stopping NSGA-II after generation ${g}: $reason" }
  }
  if ($stopGen -and $r.status -in 'queued', 'running', 'pause_requested') { Log "end command: HTTP $(Cancel $id)" }
  if ($r.status -notin 'queued', 'running', 'pause_requested', 'cancel_requested') { break }
}
Wait-Job $job -Timeout 900 | Out-Null; Stop-Job $job -EA SilentlyContinue; Remove-Job $job -Force -EA SilentlyContinue
Get-CimInstance Win32_Process -Filter "Name='pwsh.exe'" | Where-Object { $_.CommandLine -match [regex]::Escape($id.Substring($id.Length - 16)) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -EA SilentlyContinue }
$cut = if ($stopGen) { $stopGen } else { [int]$r.generations_completed }
$final = Extract $id $cut (Join-Path $nsgaDir 'store_extract.json')
$final.hv_by_generation | ConvertTo-Json | Set-Content (Join-Path $Root 'nsga2_hv_by_generation.json') -Encoding utf8
Log "NSGA-II finished: status $($r.status), generations $cut, distinct $($final.distinct), usable $($final.usable), HV $($final.hv_by_generation[-1].hv) (cut at generation $cut from the store)"
if ($NoRandom) { Set-Content (Join-Path $Root 'chain.done') 'done'; return }
pwsh -NoProfile -Command "& C:\BIM-MAS\_tools\robust_series.ps1 -Root '$Root' -Limit $($final.distinct) -Runs @('random:$Seed')" | Out-Null
Log "random sampling finished (limit $($final.distinct))"
Set-Content (Join-Path $Root 'chain.done') 'done'
