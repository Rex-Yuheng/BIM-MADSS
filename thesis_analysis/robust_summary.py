# Independent summary of the NSGA-II robustness runs (limit 150, current code) from the saved progress_final.json files.
import json, sys, statistics as st
sys.stdout.reconfigure(encoding="utf-8")
EV = r"evidence\robustness_500-600_limit150"
G0, C0 = 99.596697553620459, 278.7
def hv(pts, ref=(G0, C0)):
    """2D hypervolume (minimisation) of points dominating ref."""
    P = sorted({(g, c) for g, c in pts if g < ref[0] and c < ref[1]}, key=lambda t: (t[1], t[0]))
    area, best_g = 0.0, ref[0]
    for i, (g, c) in enumerate(P):
        nxt = P[i + 1][1] if i + 1 < len(P) else ref[1]
        best_g = min(best_g, g)
        area += (ref[0] - best_g) * (nxt - c)
    return area
rows = []
for seed in (42, 1, 7, 123, 2024):
    d = json.load(open(fr"{EV}\nsga2_seed{seed}\progress_final.json", encoding="utf-8"))
    c = d["counts"]; P = d["points"]
    obj = [tuple(p["objectives_per_m2_be"]) for p in P]
    nd = [i + 1 for i, (g, k) in enumerate(obj) if not any((g2 <= g and k2 <= k and (g2 < g or k2 < k)) for g2, k2 in obj)]
    fk = set(d["frontier_candidate_keys"]); saved = sorted(i + 1 for i, p in enumerate(P) if p["candidate_key"] in fk)
    ndo = sorted(nd, key=lambda n: obj[n - 1][0])
    both_better = sum(1 for g, k in obj if g < G0 and k < C0)
    r = dict(seed=seed, budget=d["budget"]["distinct_evaluations"], pop=d["budget"]["population"], pc=d["budget"]["crossover_probability"], s=d["budget"]["seed"],
             gens=d["generations_completed"], status=d["status"], proposals=c["proposals"], dup=c["duplicate_proposals"], thick=c["structural_rejected"],
             inrej=c["input_rejected"], usable=c["usable"], ming=min(g for g, _ in obj), minc=min(k for _, k in obj), nd=len(nd), nd_match=sorted(nd) == saved,
             ndset=[(n, round(obj[n - 1][0], 2), round(obj[n - 1][1], 2)) for n in ndo], hv=hv(obj), better=both_better,
             conv=[(x["generation"], [round(v, 2) for v in x["best_per_m2_be"]]) for x in d["convergence"]])
    assert r["s"] == seed and r["budget"] == 150 and r["thick"] + c["submitted"] == 150
    rows.append(r)
for r in rows:
    print(f"seed {r['seed']:>4}: gens {r['gens']} {r['status']} | proposals {r['proposals']} dup {r['dup']} | thick {r['thick']} input_rej {r['inrej']} usable {r['usable']} | "
          f"minGWP {r['ming']:.2f} minCost {r['minc']:.2f} | ND {r['nd']} (saved frontier identical: {r['nd_match']}) | HV {r['hv']:.1f} | both-better {r['better']}")
    print("     ND:", r["ndset"]); print("     conv:", r["conv"])
for k in ("usable", "ming", "minc", "nd", "hv"):
    v = [r[k] for r in rows]
    print(f"{k}: min {min(v):.2f} max {max(v):.2f} mean {st.mean(v):.2f} sd {st.stdev(v):.2f} cv {st.stdev(v)/st.mean(v)*100:.1f}%")
print("red. minGWP vs existing:", [f"{(G0 - r['ming'])/G0*100:.2f}%" for r in rows])
print("red. minCost vs existing:", [f"{(C0 - r['minc'])/C0*100:.2f}%" for r in rows])
json.dump(rows, open(r"robust_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
