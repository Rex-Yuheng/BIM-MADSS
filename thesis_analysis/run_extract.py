"""Read one optimization run straight from the t36 store (read-only), for runs whose state is too large for the
API (MATERIAL_PIPELINE_BOUNDED_RESPONSE_REQUIRED, 16 MB). Rebuilds the archive from the revision deltas and the
generations from the checkpoint cycles: per generation the distinct combinations asked, the usable ones and the
hypervolume (reference point as in the robustness series), plus the final points per m2 BE.
Usage: python -I run_extract.py <store.sqlite3> <run_id> <out.json> [max_generations]"""
import json, sqlite3, sys

store, run_id, out = sys.argv[1:4]
max_gen = int(sys.argv[4]) if len(sys.argv) > 4 else None
AREA = 62.74035000000142          # formal component reference area of External wall 01 (m2 BE)
REF = (204.47, 699.93)


def hv(pts):
    area, best = 0.0, REF[1]
    for x, y in sorted(p for p in pts if p[0] < REF[0] and p[1] < REF[1]):
        if y < best:
            area += (REF[0] - x) * (best - y); best = y
    return area


def gkey(genome):
    return json.dumps(genome, sort_keys=True)


c = sqlite3.connect(f'file:{store}?mode=ro&immutable=1', uri=True, timeout=60)
kind = 'material_pipeline_r1_optimization_revision:' + run_id
rows = sorted(c.execute('select id, payload from records where kind=?', (kind,)).fetchall(), key=lambda r: int(r[0]))
archive, last = {}, None
for _, payload in rows:
    d = json.loads(payload)
    archive.update(d.get('archive_added') or {})
    if d.get('checkpoint'):
        last = d['checkpoint']
by_genome = {gkey(v['genome']): (k, v) for k, v in archive.items()}
cycles = last['cycles']
seen, gens = set(), []
for g, cycle in enumerate(cycles, 1):
    for genome in cycle.get('asked_genomes') or []:
        seen.add(gkey(genome))
    entries = [by_genome[x][1] for x in seen if x in by_genome]
    pts = [(e['objectives'][0] / AREA, e['objectives'][1] / AREA) for e in entries if e.get('objectives')]
    gens.append({'generation': g, 'distinct': len(seen), 'usable': len(pts), 'hv': round(hv(pts), 1)})
    if max_gen and g >= max_gen:
        break
used = set(seen)
final = [(by_genome[x][0], by_genome[x][1]) for x in used if x in by_genome]
points = [{'candidate_key': k, 'objectives': e['objectives'], 'objectives_per_m2_be': [e['objectives'][0] / AREA, e['objectives'][1] / AREA]}
          for k, e in final if e.get('objectives')]
res = {'run_id': run_id, 'status': last['status'], 'stop_reason': last.get('stop_reason'), 'seed': last['budget']['seed'],
       'generations_completed_in_store': last['generations_completed'], 'generations_used': len(gens),
       'archive_size': len(archive), 'distinct': len(used), 'usable': len(points), 'hv_by_generation': gens, 'points': points,
       'note': 'generations_used counts the checkpoint cycles taken (cut at max_generations when given)'}
json.dump(res, open(out, 'w', encoding='utf-8'), indent=1)
print(json.dumps({k: v for k, v in res.items() if k != 'points'}, indent=1))
