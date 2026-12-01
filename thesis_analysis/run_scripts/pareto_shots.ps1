# Model views of every Pareto alternative of one run (V32 Compare step): existing construction against the
# alternative, assembled and exploded, plus the Pareto set table. Read-only (UI selection only).
param([Parameter(Mandatory)][string]$RunId, [Parameter(Mandatory)][string]$Out)
New-Item -ItemType Directory $Out -Force | Out-Null
Push-Location C:\BIM-MAS\_tools
$sel = "const s=document.getElementById('prev-runs'); if(![...s.options].some(o=>o.value==='$RunId')) return 'no run'; if(s.value!=='$RunId'){ s.value='$RunId'; s.dispatchEvent(new Event('change',{bubbles:true})); await new Promise(r=>setTimeout(r,8000)); }"
$step = { param($n) "document.querySelector('#opt .stepper [data-step=$n]')?.click(); await new Promise(r=>setTimeout(r,2500));" }
$keys = node masctl.mjs eval "location.hash='#opt'; $sel $(& $step 'results') return [...document.querySelectorAll('#pset tr[data-k]')].map(t=>[t.dataset.k, t.cells[0].textContent.trim()])" | ConvertFrom-Json
if ($keys -isnot [array] -or -not $keys.Count) { "no Pareto rows: $keys"; Pop-Location; exit 1 }
node masctl.mjs shot (Join-Path $Out '00_pareto_set_table.png') "[...document.querySelectorAll('#opt button')].find(b=>b.textContent.trim()==='Pareto set')?.click(); await new Promise(r=>setTimeout(r,1500)); document.getElementById('pset')?.scrollIntoView({block:'center'})" | Out-Null
$i = 0
foreach ($e in $keys) {
  $i++; $name = ($e[1] -replace '[^\w]+', '_').Trim('_')
  foreach ($v in 'Assembled', 'Exploded') {
    node masctl.mjs eval "$sel $(& $step 'results') document.querySelector('#pset tr[data-k=\'$($e[0])\']')?.click(); await new Promise(r=>setTimeout(r,1500)); $(& $step 'compare') [...document.querySelectorAll('#opt .viewmode button')].find(b=>b.textContent.trim()==='$v')?.click(); await new Promise(r=>setTimeout(r,2000)); return 1" | Out-Null
    node masctl.mjs shot (Join-Path $Out ('{0:D2}_{1}_{2}.png' -f $i, $name, $v.ToLower())) "document.getElementById('opt')?.scrollIntoView()" | Out-Null
  }
  "$i $($e[1])"
}
# Back to the newest run on the Results step, as the progress watcher expects.
node masctl.mjs eval "$(& $step 'results') const s=document.getElementById('prev-runs'); if(s.selectedIndex!==0){ s.selectedIndex=0; s.dispatchEvent(new Event('change',{bubbles:true})); } return 1" | Out-Null
Pop-Location
