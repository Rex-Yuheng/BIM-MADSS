# Rex 2026-11-28: default 10 generations, earlier stop allowed when clearly converged (HV change < 1 % over 5 generations).
# One complete set per seed (NSGA-II 10 generations, then random sampling with the same budget,
# then the Pareto model views of both), so every finished seed is a complete set.
$base = 'C:\BIM-MAS\thesis_evidence\convergence_5seeds_10gen'
function L($t) { Add-Content "$base\series_log.txt" ((Get-Date -Format 'yyyy-MM-dd HH:mm:ss') + "  $t") -Encoding utf8 }
function RunIdOf($sd, $alg) {
  $runs = ((Invoke-WebRequest http://127.0.0.1:43808/api/optimization-runs -TimeoutSec 60).Content | ConvertFrom-Json).runs
  foreach ($r in $runs) {
    $p = (Invoke-WebRequest "http://127.0.0.1:43808/api/optimization-runs/$([uri]::EscapeDataString($r.run_id))/progress/0/0" -TimeoutSec 120).Content | ConvertFrom-Json
    $a = if ($p.budget.algorithm -eq 'random') { 'random' } else { 'nsga2' }
    if ($p.budget.seed -eq $sd -and $a -eq $alg -and $p.budget.generations -eq 100) { return $r.run_id }
  }
}
foreach ($sd in 5, 42, 123, 579, 1025) {
  $root = Join-Path $base "seed$sd"
  if (Test-Path "$root\set.done") { continue }
  # NSGA-II (seed 5 is already running from the earlier series: wait for it instead of starting again).
  if ($sd -eq 5) { while (-not (Test-Path "$root\chain.done")) { Start-Sleep 60 } }
  elseif (-not (Test-Path "$root\chain.done")) {
    L "start NSGA-II seed $sd"
    pwsh -NoProfile -File C:\BIM-MAS\_tools\convergence_run.ps1 -Root $root -Seed $sd -MaxGen 10 -NoRandom | Out-Null
  }
  $m = Select-String -Path "$root\run_log.txt" -Pattern 'NSGA-II finished: .* distinct (\d+)' | Select-Object -Last 1
  if (-not $m) { L "seed ${sd}: no NSGA-II result, set skipped"; continue }
  $used = [int]$m.Matches[0].Groups[1].Value
  L "NSGA-II seed $sd done ($used distinct); start random seed $sd"
  $before = @(((Invoke-WebRequest http://127.0.0.1:43808/api/optimization-runs -TimeoutSec 60).Content | ConvertFrom-Json).runs | ForEach-Object run_id)
  pwsh -NoProfile -Command "& C:\BIM-MAS\_tools\robust_series.ps1 -Root '$root' -Limit $used -Runs @('random:$sd')" | Out-Null
  $rnd = ((Invoke-WebRequest http://127.0.0.1:43808/api/optimization-runs -TimeoutSec 60).Content | ConvertFrom-Json).runs | Where-Object { $_.run_id -notin $before } | Select-Object -First 1
  $nsga = (Select-String -Path "$root\run_log.txt" -Pattern 'NSGA-II started: (\S+)' | Select-Object -Last 1).Matches[0].Groups[1].Value
  L "random seed $sd done; Pareto model views"
  pwsh -NoProfile -File C:\BIM-MAS\_tools\pareto_shots.ps1 -RunId $nsga -Out "$root\nsga2_seed$sd\pareto_sections" | Out-Null
  if ($rnd) { pwsh -NoProfile -File C:\BIM-MAS\_tools\pareto_shots.ps1 -RunId $rnd.run_id -Out "$root\random_seed$sd\pareto_sections" | Out-Null }
  Set-Content "$root\set.done" 'done'; L "set seed $sd complete"
}
Set-Content "$base\series.done" 'done'
