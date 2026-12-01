"""Rebuild the client's progress shape (GET /api/optimization-runs/<id>/progress) for a run whose state is too
large for the API, read-only from the store, cut at a generation. Points: usable candidates of the first
<generation> checkpoint cycles, compacted with MAS's own compact_candidate, in the API order (sorted by
candidate_key, as the API's evaluated_candidates). The per-slot composition is rebuilt from the genome with an
option map learned from readable runs of the same installation (same option identifiers); points whose options
are not in the map keep the composition empty and are listed in replay_gaps.
Usage: python -I progress_replay.py <store> <run_id> <generation> <template progress_final.json> <out.json>
       [<more readable progress_final.json + store run ids as key=path pairs, to learn options>...]"""
import json, sqlite3, sys
from copy import deepcopy

store, run_id, cut, template_path, out = sys.argv[1:6]
learn = sys.argv[6:]
cut = int(cut)
sys.path.insert(0, r'C:\BIM-MAS\Setup_opt\payload\mas')
from unified_assessment_r1.optimization_progress import compact_candidate, convergence  # noqa: E402

c = sqlite3.connect(f'file:{store}?mode=ro&immutable=1', uri=True)


def load(rid):
    rows = sorted(c.execute('select id, payload from records where kind=?',
                            ('material_pipeline_r1_optimization_revision:' + rid,)).fetchall(), key=lambda r: int(r[0]))
    archive, last = {}, None
    for _, payload in rows:
        d = json.loads(payload)
        archive.update(d.get('archive_added') or {})
        last = d.get('checkpoint') or last
    return archive, last


# option map: (slot_instance_id, option) -> composition layer, learned from readable runs
options = {}
for pair in learn:
    rid, path = pair.split('=', 1)
    archive, _ = load(rid)
    for q in json.load(open(path, encoding='utf-8-sig'))['points']:
        genome = (archive.get(q['candidate_key']) or {}).get('genome') or {}
        for layer in q.get('composition_by_functional_slot') or []:
            option = genome.get(layer['slot_instance_id'])
            if option:
                options[(layer['slot_instance_id'], option)] = layer
slot_order = None
template = json.load(open(template_path, encoding='utf-8-sig'))
for q in template['points']:
    if q.get('composition_by_functional_slot'):
        slot_order = [l['slot_instance_id'] for l in q['composition_by_functional_slot']]
        break

archive, last = load(run_id)
by_genome = {json.dumps(v['genome'], sort_keys=True): k for k, v in archive.items()}
keys = set()
for cycle in last['cycles'][:cut]:
    for genome in cycle.get('asked_genomes') or []:
        k = by_genome.get(json.dumps(genome, sort_keys=True))
        if k:
            keys.add(k)
area, scale = template['display_reference_area'], template.get('gwp_section_scale')
points, gaps = [], []
for key in sorted(keys):
    entry = archive[key]
    if not entry.get('objectives') or not entry.get('owner_assessment'):
        continue
    row = dict(entry['owner_assessment'])
    row['candidate_key'], row['objectives'] = key, entry['objectives']
    layers = [options.get((slot, entry['genome'].get(slot))) for slot in slot_order]
    if all(layers):
        row['composition_by_functional_slot'] = deepcopy(layers)
        row['composition'] = {l['slot_instance_id']: deepcopy(l['material_identity']) for l in layers}
        row['registered_total_thickness_mm'] = '%.3f' % sum(float(l['registered_thickness_mm']) for l in layers)
    else:
        gaps.append(key)
    points.append(compact_candidate(row, area, scale))
frontier = []
pts = [(p['objectives'][0], p['objectives'][1], p['candidate_key']) for p in points]
for a in pts:
    if not any(b[0] <= a[0] and b[1] <= a[1] and (b[0], b[1]) != (a[0], a[1]) for b in pts):
        frontier.append(a[2])
cycles = last['cycles'][:cut]
result = {**{k: deepcopy(v) for k, v in template.items() if k not in ('points', 'counts', 'reasons', 'convergence',
                                                                      'frontier_candidate_keys', 'run_id', 'budget')},
          'run_id': run_id, 'status': last['status'], 'budget': deepcopy(last['budget']), 'generations_completed': cut,
          'points': points, 'point_count': len(points), 'offset': 0,
          'counts': {'distinct_in_cut': len(keys), 'usable': len(points)},
          'frontier_candidate_keys': frontier, 'convergence': convergence(cycles, area),
          'replay_source': 'store revisions, cut at generation %d (progress_replay.py)' % cut,
          'replay_gaps': gaps, 'frontier_without_composition': [k for k in frontier if k in gaps]}
json.dump(result, open(out, 'w', encoding='utf-8'), indent=1, default=str)
print(json.dumps({'points': len(points), 'frontier': len(frontier), 'gaps': len(gaps),
                  'frontier_gaps': len(result['frontier_without_composition']), 'options_learned': len(options)}))
