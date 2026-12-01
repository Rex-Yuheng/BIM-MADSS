"""Data export only (no calculation): dump every optimization run of a BIM-MAS run store to a compact JSON
that the MATLAB scripts read. Opens a COPY of the store (never the original under C:\\BIM-MAS).
Per run: seed, algorithm, status, the genomes asked in each checkpoint cycle (as indices into the archive),
and for every archive entry its two objectives (kg CO2-eq, EUR; null if not evaluated) and reason codes.
Usage: python -I export_search_store.py <copy of application.sqlite3> <out.json>"""
import json, sqlite3, sys

store, out = sys.argv[1:3]
c = sqlite3.connect(f"file:{store}?mode=ro", uri=True)
kinds = [k for (k,) in c.execute(
    "select distinct kind from records where kind like 'material_pipeline_r1_optimization_revision:%'")]
runs = []
for kind in kinds:
    rows = sorted(c.execute("select id, payload from records where kind=?", (kind,)).fetchall(), key=lambda r: int(r[0]))
    archive, last = {}, None
    for _, payload in rows:
        d = json.loads(payload)
        archive.update(d.get("archive_added") or {})
        if d.get("checkpoint"):
            last = d["checkpoint"]
    if last is None:
        continue
    gk = lambda g: json.dumps(g, sort_keys=True)
    keys = list(archive.keys())
    index = {gk(archive[k]["genome"]): i for i, k in enumerate(keys)}
    entries = [{"candidate_key": k, "objectives": archive[k].get("objectives"),
                "reasons": archive[k].get("reasons") or []} for k in keys]
    cycles = []
    for cy in last["cycles"]:
        cycles.append([index.get(gk(g), -1) for g in (cy.get("asked_genomes") or [])])
    runs.append({"run_id": kind.split(":", 1)[1], "seed": last["budget"].get("seed"),
                 "algorithm": last["budget"].get("algorithm", "nsga2"), "status": last.get("status"),
                 "generations_completed": last.get("generations_completed"), "budget": last["budget"],
                 "frontier_candidate_keys": last.get("frontier_candidate_keys"),
                 "entries": entries, "cycles": cycles})
json.dump({"store": store, "runs": runs}, open(out, "w", encoding="utf-8"))
for r in runs:
    print(r["seed"], r["algorithm"], r["status"], "cycles", len(r["cycles"]), "archive", len(r["entries"]),
          "unmatched asks", sum(1 for cy in r["cycles"] for i in cy if i < 0))
