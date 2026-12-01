# Independent summary of the random-sampling control runs (limit 150) from saved progress_final.json, same method as robust_summary.py.
import json, sys, statistics as st
sys.stdout.reconfigure(encoding="utf-8")
EV = r"evidence\robustness_500-600_limit150"
G0, C0 = 99.596697553620459, 278.7
rows = []
for name in ("random_seed42", "random_seed1", "random_seed7", "random_seed123", "random_seed2024"):
    d = json.load(open(fr"{EV}\{name}\progress_final.json", encoding="utf-8"))
    c = d["counts"]; P = d["points"]
    obj = [tuple(p["objectives_per_m2_be"]) for p in P]
    nd = [i + 1 for i, (g, k) in enumerate(obj) if not any((g2 <= g and k2 <= k and (g2 < g or k2 < k)) for g2, k2 in obj)]
    fk = set(d["frontier_candidate_keys"]); saved = sorted(i + 1 for i, p in enumerate(P) if p["candidate_key"] in fk)
    r = dict(run=name, seed=d["budget"].get("seed"), budget=d["budget"]["distinct_evaluations"], gens=d["generations_completed"], status=d["status"],
             proposals=c["proposals"], dup=c["duplicate_proposals"], thick=c["structural_rejected"], inrej=c["input_rejected"], usable=c["usable"],
             submitted=c["submitted"], ming=min(g for g, _ in obj), minc=min(k for _, k in obj), nd=len(nd), nd_match=sorted(nd) == saved,
             ndset=[(n, round(obj[n - 1][0], 2), round(obj[n - 1][1], 2)) for n in sorted(nd, key=lambda n: obj[n - 1][0])],
             better=sum(1 for g, k in obj if g < G0 and k < C0), budget_keys=d["budget"])
    rows.append(r)
    print({k: v for k, v in r.items() if k != "budget_keys"}); print("   budget:", r["budget_keys"])
for k in ("usable", "ming", "minc", "nd", "better"):
    v = [r[k] for r in rows]; print(f"{k}: {v} mean {st.mean(v):.2f} sd {st.stdev(v):.2f}")
print("red. minGWP:", [f"{(G0 - r['ming'])/G0*100:.2f}%" for r in rows], "red. minCost:", [f"{(C0 - r['minc'])/C0*100:.2f}%" for r in rows])
json.dump(rows, open(r"robust_random5.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


