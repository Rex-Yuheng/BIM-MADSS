"""Compare two optimization progress_final.json files (reproduction check) and summarise a robustness series.
Usage: python robust_compare.py check <reference.json> <new.json>
       python robust_compare.py summary <root dir> <out.md> [reference.json]"""
import json, sys, os, statistics
from decimal import Decimal


def load(path):
    return json.load(open(path, encoding='utf-8-sig'))


def usable(progress):
    rows = []
    for p in progress.get('points') or []:
        o = p.get('objectives_per_m2_be')
        if o:
            vals = [Decimal(str(v.get('value_lexeme') if isinstance(v, dict) else v)) for v in (o.values() if isinstance(o, dict) else o)]
            rows.append((p.get('candidate_key') or p.get('key') or json.dumps(p.get('composition'), sort_keys=True), tuple(vals), p))
    return rows


def front(rows):
    pts = [r for r in rows]
    nd = [a for a in pts if not any(all(b[1][i] <= a[1][i] for i in range(2)) and any(b[1][i] < a[1][i] for i in range(2)) for b in pts)]
    return sorted({a[1]: a for a in nd}.values(), key=lambda a: a[1])


def hv(points, ref):
    pts = sorted(set(p for p in points if p[0] < ref[0] and p[1] < ref[1]))
    area, prev_y = Decimal(0), ref[1]
    for x, y in pts:
        if y < prev_y:
            area += (ref[0] - x) * (prev_y - y)
            prev_y = y
    return area


if sys.argv[1] == 'check':
    a, b = load(sys.argv[2]), load(sys.argv[3])
    ra, rb = usable(a), usable(b)
    sa = sorted(r[1] for r in ra); sb = sorted(r[1] for r in rb)
    fa = [r[1] for r in front(ra)]; fb = [r[1] for r in front(rb)]
    print('usable', len(ra), len(rb), '| counts', a.get('counts'), b.get('counts'))
    print('objective multiset identical:', sa == sb)
    print('front identical:', fa == fb, fa, fb)
    print('RESULT', 'IDENTICAL' if sa == sb and fa == fb and a.get('counts') == b.get('counts') else 'DIFFERENT')
else:
    root, out = sys.argv[2], sys.argv[3]
    runs = []
    for name in sorted(os.listdir(root)):
        f = os.path.join(root, name, 'progress_final.json')
        if os.path.exists(f):
            p = load(f); r = usable(p)
            runs.append((name, p, r, front(r)))
    allpts = [x[1] for _, _, r, _ in runs for x in r]
    ref = (max(x[0] for x in allpts) * Decimal('1.1'), max(x[1] for x in allpts) * Decimal('1.1'))
    base = None
    if len(sys.argv) > 4:
        b = load(sys.argv[4]).get('baseline') or {}
    lines = [f'Reference point for hypervolume: GWP {ref[0]:.2f}, initial installation {ref[1]:.2f} (1.1 x worst over all runs)', '',
             '| Run | Usable | Generations | Pareto points | Min GWP | Min initial installation | Hypervolume | Pareto set (GWP / €) |', '| --- | --- | --- | --- | --- | --- | --- | --- |']
    stats = {}
    for name, p, r, f in runs:
        h = hv([x[1] for x in f], ref)
        mg = min(x[1][0] for x in r); mc = min(x[1][1] for x in r)
        stats[name] = (len(r), mg, mc, h, len(f))
        lines.append(f"| {name} | {len(r)} | {p.get('generations_completed')} | {len(f)} | {mg:.2f} | {mc:.2f} | {h:.1f} | " + '; '.join(f'{x[1][0]:.2f}/{x[1][1]:.2f}' for x in f) + ' |')
    for algo in ('nsga2', 'random'):
        s = [v for k, v in stats.items() if k.startswith(algo)]
        if len(s) >= 2:
            lines.append('')
            lines.append(f'{algo}: n={len(s)}')
            for i, label in enumerate(['usable', 'min GWP', 'min initial installation', 'hypervolume', 'Pareto points']):
                vals = [float(v[i]) for v in s]
                lines.append(f'- {label}: mean {statistics.mean(vals):.2f}, sd {statistics.stdev(vals):.2f}, range {min(vals):.2f}–{max(vals):.2f}')
    open(out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
