# NSGA-II robustness series (supervisor feedback 2026-11-26): External wall 01, 500-600 mm, 150 distinct combinations,
# several seeds plus uniform random sampling with the same budget. Time + screenshot every 10 usable candidates
# (opt_watch.ps1), final results and non-dominated set screenshots, progress_final.json per run.
param([string[]]$Runs = @('nsga2:42', 'nsga2:1', 'nsga2:7', 'nsga2:123', 'nsga2:2024', 'random:1', 'random:7'),
      [string]$Instance = '6e9f970a-87f6-4207-81bf-a8ce4a7d8b02-001c8bb3', [int]$Min = 500, [int]$Max = 600, [int]$Limit = 150,
      [string]$Root = 'C:\BIM-MAS\thesis_evidence\robustness_500-600_limit150')
$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory $Root -Force | Out-Null
Push-Location C:\BIM-MAS\_tools
function Get-Runs { ((Invoke-WebRequest http://127.0.0.1:43808/api/optimization-runs -TimeoutSec 60).Content | ConvertFrom-Json).runs }
function Wait-Idle { do { Start-Sleep 10; $busy = @(Get-Runs | Where-Object { $_.status -in 'queued', 'running', 'pause_requested', 'cancel_requested' }).Count } while ($busy) }
foreach ($spec in $Runs) {
  $algorithm, $seed, $umax = $spec -split ':'; $seed = [int]$seed
  # Optional third part: maximum U (W/m2K, custom value, conservative end) for the thermal series.
  $name = '{0}_seed{1}' -f $algorithm, $seed; if ($umax) { $name = 'umax_' + $umax + '_' + $name }; $out = Join-Path $Root $name
  if (Test-Path (Join-Path $out 'progress_final.json')) { "skip $spec (saved)"; continue }
  New-Item -ItemType Directory $out -Force | Out-Null
  Wait-Idle
  $before = @(Get-Runs | ForEach-Object run_id)
  node masctl.mjs eval "location.hash='#assess'; await new Promise(r=>setTimeout(r,10000)); location.hash='#opt'; await new Promise(r=>setTimeout(r,3000)); const rb=[...document.querySelectorAll('#opt-setup-host button')].find(x=>x.textContent.trim()==='Refresh'); rb?.click(); await new Promise(r=>setTimeout(r,6000)); document.querySelector('#opt .stepper [data-step=setup]').click(); await new Promise(r=>setTimeout(r,1500)); const t0=Date.now(); while(Date.now()-t0<60000 && document.getElementById('opt-cat').options.length<2) await new Promise(r=>setTimeout(r,2000)); const c=document.getElementById('opt-cat'); if(c && c.value!=='external_wall'){ c.value='external_wall'; c.dispatchEvent(new Event('change',{bubbles:true})); await new Promise(r=>setTimeout(r,3000)); } const i=document.getElementById('opt-inst'); if(i.value!=='$Instance'){ i.value='$Instance'; i.dispatchEvent(new Event('change',{bubbles:true})); await new Promise(r=>setTimeout(r,2500)); } const set=(id,v)=>{const e=document.getElementById(id); e.value=v; e.dispatchEvent(new Event('input',{bubbles:true})); e.dispatchEvent(new Event('change',{bubbles:true}));}; set('thk-min','$Min'); set('thk-max','$Max'); set('opt-limit','$Limit'); window.__masOptSeed=$seed; window.__masOptAlgorithm='$algorithm'; const pre=document.getElementById('opt-umax-preset'); if(pre){ if('$umax'){ pre.value='custom'; pre.dispatchEvent(new Event('change',{bubbles:true})); await new Promise(r=>setTimeout(r,800)); set('opt-umax-value','$umax'); const sc=document.getElementById('opt-umax-scenario'); if(sc){ sc.value='conservative'; sc.dispatchEvent(new Event('change',{bubbles:true})); } } else { pre.value='none'; pre.dispatchEvent(new Event('change',{bubbles:true})); } } await new Promise(r=>setTimeout(r,2000)); return 1" | Out-Null
  node masctl.mjs shot (Join-Path $out '00_setup.png') | Out-Null
  $started = Get-Date
  $r = node masctl.mjs eval "const l=document.getElementById('opt-limit'); l.dispatchEvent(new Event('input',{bubbles:true})); await new Promise(r=>setTimeout(r,1500)); const b=document.getElementById('opt-start'); if(b.disabled) return 'disabled: '+document.getElementById('setup-invalid').textContent; b.click(); return 'started'"
  $run = $null; $t = 0
  while (-not $run -and $t -lt 180) { Start-Sleep 5; $t += 5; $run = Get-Runs | Where-Object { $_.run_id -notin $before } | Select-Object -First 1 }
  if (-not $run) { Add-Content (Join-Path $out 'timeline.txt') "search did not start: $r" -Encoding utf8; continue }
  $label = if ($algorithm -eq 'random') { 'uniform random sampling (no selection, crossover or mutation), population 64 per ask' } else { 'NSGA-II population 64, crossover 0.9' }
  Set-Content (Join-Path $out 'timeline.txt') ('{0:HH:mm:ss}  search started (Start pressed; External wall 01, total thickness {1}-{2} mm, every sub-component varies, evaluation limit {3} distinct candidates, {4}, seed {5}{7}; run {6})' -f $started, $Min, $Max, $Limit, $label, $seed, $run.run_id, $(if ($umax) { ", maximum U $umax W/m2K (custom, conservative end)" } else { '' })) -Encoding utf8
  # The Results list only reads the runs when the page loads: reload so the new search is shown.
  node masctl.mjs eval "location.reload(); return 1" | Out-Null; Start-Sleep 15
  pwsh -NoProfile -File C:\BIM-MAS\_tools\opt_watch.ps1 -RunId $run.run_id -Out $out -Max 1000
  # Final views: Results step (cards + Pareto front) and the non-dominated set table.
  node masctl.mjs eval "location.hash='#opt'; document.querySelector('#opt .stepper [data-step=results]')?.click(); const s=document.getElementById('prev-runs'); if(s && s.selectedIndex!==0){ s.selectedIndex=0; s.dispatchEvent(new Event('change',{bubbles:true})); } await new Promise(r=>setTimeout(r,6000)); return 1" | Out-Null
  node masctl.mjs shot (Join-Path $out 'results.png') "window.scrollTo(0,0);" | Out-Null
  node masctl.mjs shot (Join-Path $out 'pareto_set.png') "const h=[...document.querySelectorAll('*')].filter(e=>e.offsetParent && /^(Pareto set|Non-dominated)/i.test((e.textContent||'').trim())).pop(); if(h){ h.scrollIntoView({block:'start'}); window.scrollBy(0,-120); }" | Out-Null
  "$spec done: run $($run.run_id)"
}
Pop-Location
