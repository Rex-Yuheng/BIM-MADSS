# Watch one optimization run: at every 10 evaluated candidates record the time and take a screenshot of the Results step.
param([Parameter(Mandatory)][string]$RunId, [string]$Out = 'C:\BIM-MAS\thesis_evidence\opt50', [int]$Step = 10, [int]$Max = 50)
$ErrorActionPreference = 'Continue'
New-Item -ItemType Directory $Out -Force | Out-Null
$log = Join-Path $Out 'timeline.txt'
$enc = [uri]::EscapeDataString($RunId)
$next = 0; $t0 = Get-Date
Push-Location C:\BIM-MAS\_tools
while ($true) {
  try { $p = (Invoke-WebRequest "http://127.0.0.1:43808/api/optimization-runs/$enc/progress/0/0" -TimeoutSec 60).Content | ConvertFrom-Json } catch { Start-Sleep 5; continue }
  $n = @($p.points | Where-Object { $_.objectives_per_m2_be }).Count
  $done = $p.status -notin @('queued', 'running', 'pause_requested', 'cancel_requested')
  while ($n -ge $next -and $next -le $Max) {
    $stamp = Get-Date
    node masctl.mjs eval "location.hash='#opt'; document.querySelector('#opt .stepper [data-step=results]')?.click(); const s=document.getElementById('prev-runs'); if(s && s.selectedIndex!==0){ s.selectedIndex=0; s.dispatchEvent(new Event('change',{bubbles:true})); } await new Promise(r=>setTimeout(r,6000)); document.getElementById('opt')?.scrollIntoView(); return 1" | Out-Null
    node masctl.mjs shot (Join-Path $Out ('candidates_{0:D2}.png' -f $next)) | Out-Null
    $line = '{0:HH:mm:ss}  {1,2} candidates (counted {2})  status {3}  generation {4}  elapsed {5:N0} s' -f $stamp, $next, $n, $p.status, $p.generations_completed, ($stamp - $t0).TotalSeconds
    Add-Content $log $line -Encoding utf8; $line
    $next += $Step
  }
  if ($done -or $next -gt $Max) { Add-Content $log ('{0:HH:mm:ss}  finished: status {1}, {2} candidates, generation {3}' -f (Get-Date), $p.status, $n, $p.generations_completed) -Encoding utf8; $p | ConvertTo-Json -Depth 30 | Set-Content (Join-Path $Out 'progress_final.json') -Encoding utf8; break }
  Start-Sleep 5
}
Pop-Location
