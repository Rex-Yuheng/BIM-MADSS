"""Convergence check report: hypervolume against evaluated (usable) candidates for NSGA-II and random sampling,
final fronts, and EN / ZH figures. Reference point (204.47, 699.93) as in the robustness series.
Usage: python convergence_report.py <root>"""
import json, os, sys
sys.stdout.reconfigure(encoding='utf-8')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root = sys.argv[1]
REF = (204.47, 699.93)


def hv(pts):
    area, best = 0.0, REF[1]
    for x, y in sorted(p for p in pts if p[0] < REF[0] and p[1] < REF[1]):
        if y < best:
            area += (REF[0] - x) * (best - y); best = y
    return area


def front(pts):
    return sorted({a for a in pts if not any(b[0] <= a[0] and b[1] <= a[1] and b != a for b in pts)})


runs = {}
for name, label in (('nsga2_seed42', 'NSGA-II'), ('random_seed42', 'Random')):
    p = json.load(open(os.path.join(root, name, 'progress_final.json'), encoding='utf-8-sig'))
    pts = [(float(q['objectives_per_m2_be'][0]), float(q['objectives_per_m2_be'][1])) for q in p['points'] if q.get('objectives_per_m2_be')]
    curve = [hv(pts[:k]) for k in range(1, len(pts) + 1)]
    runs[name] = {'label': label, 'status': p['status'], 'generations': p['generations_completed'], 'counts': p['counts'],
                  'distinct': p['counts']['proposals'] - p['counts']['duplicate_proposals'], 'usable': len(pts), 'curve': curve,
                  'hv_final': curve[-1], 'min_gwp': min(x[0] for x in pts), 'min_cost': min(x[1] for x in pts), 'front': front(pts)}
gens = json.load(open(os.path.join(root, 'nsga2_hv_by_generation.json'), encoding='utf-8-sig')) if os.path.exists(os.path.join(root, 'nsga2_hv_by_generation.json')) else None

n, r = runs['nsga2_seed42'], runs['random_seed42']
k = min(n['usable'], r['usable'])
summary = {'reference_point': REF, 'runs': {key: {x: v for x, v in val.items() if x != 'curve'} for key, val in runs.items()},
           'hv_at_equal_usable': {'usable': k, 'nsga2': n['curve'][k - 1], 'random': r['curve'][k - 1]}}
json.dump(summary, open(os.path.join(root, 'convergence_summary.json'), 'w', encoding='utf-8'), indent=1)

for lang in ('en', 'zh'):
    if lang == 'zh':
        plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
    t = {'en': ('Distinct combinations proposed', 'Hypervolume', 'GWP (kg CO$_2$e/m² BE)', 'Initial installation (€/m² BE)', 'Hypervolume against evaluations', 'Final non-dominated sets'),
         'zh': ('已提出的不同组合数', '超体积', 'GWP（kg CO$_2$e/m² BE）', '初始安装（€/m² BE）', '超体积随评价数的变化', '最终非支配集')}[lang]
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5), dpi=200)
    for key, c in (('nsga2_seed42', '#1f6f5c'), ('random_seed42', '#c0392b')):
        if key == 'nsga2_seed42' and gens:
            ax[0].plot([g['distinct'] for g in gens], [g['hv'] for g in gens], marker='o', color=c, label=runs[key]['label'] + (' (per generation)' if lang == 'en' else '（逐代）'))
        else:
            ax[0].scatter([runs[key]['distinct']], [runs[key]['hv_final']], marker='D', s=60, color=c, label=runs[key]['label'] + (' (same budget)' if lang == 'en' else '（同预算）'))
        f = runs[key]['front']
        ax[1].plot([x for x, _ in f], [y for _, y in f], marker='o', color=c, label=runs[key]['label'])
    ax[1].scatter([99.60], [278.70], marker='s', color='black', label='Existing' if lang == 'en' else '现有构造')
    ax[0].axvline(150, color='grey', ls='--', lw=1); ax[0].set_xlabel(t[0]); ax[0].set_ylabel(t[1]); ax[0].set_title(t[4]); ax[0].legend(); ax[0].grid(alpha=.3)
    ax[1].set_xlabel(t[2]); ax[1].set_ylabel(t[3]); ax[1].set_title(t[5]); ax[1].legend(); ax[1].grid(alpha=.3)
    fig.tight_layout(); fig.savefig(os.path.join(root, f'fig_convergence_{lang}.png')); fig.savefig(os.path.join(root, f'fig_convergence_{lang}.pdf')); plt.close(fig)

print(json.dumps({key: {x: v for x, v in val.items() if x not in ('curve',)} for key, val in runs.items()}, indent=1, default=str))
print('HV at equal usable count', summary['hv_at_equal_usable'])
if gens:
    print('NSGA-II by generation:', [(g['generation'], g['distinct'], g['usable'], g['hv']) for g in gens])
