"""Data export only (no calculation): per-slot ENV inputs of a full-building assessment from a COPY of a
BIM-MAS run store, for the MATLAB GWP recompute (check_gwp_residential.m).
For every completed ENV job of the session that covers the most components it writes, per slot:
component instance, category, material permanent id, the native (Revit) quantity and the converted quantity
with its unit and conversion route, the declared reference flow, the replacement events the system scheduled,
the service life it read, and the system's own slot total (cumulative excluding D) and module values,
so MATLAB can recompute from the material library and compare.
Usage: python -I export_env_slots.py <copy of application.sqlite3> <out.json> [session id]"""
import json, sqlite3, sys, collections

store, out = sys.argv[1:3]
want = sys.argv[3] if len(sys.argv) > 3 else None
c = sqlite3.connect(f"file:{store}?mode=ro", uri=True)
jobs = collections.defaultdict(list)
for jid, payload in c.execute("select id, payload from reviewed_material_jobs where state='COMPLETED'"):
    s = payload if isinstance(payload, str) else payload.decode("utf8", "replace")
    d = json.loads(s)
    f = d.get("facts") or {}
    if f.get("domain") != "ENV":
        continue
    sc = f.get("scope") or {}
    jobs[sc.get("assessment_session_id")].append((jid, f))
sid = want or max(jobs, key=lambda k: len({f["scope"].get("component_instance_id") for _, f in jobs[k]}))


def num(x):
    return None if x is None else float(x)


rows = []
for jid, f in jobs[sid]:
    sc = f["scope"]
    obj = f.get("component_objective") or {}
    for k, sl in enumerate(f.get("slots") or []):
        e = sl.get("ENV") or {}
        io = e.get("input_object") or {}
        qr = io.get("quantity_reconciliation") or {}
        rs = io.get("replacement_schedule") or {}
        life = rs.get("service_life") or {}
        mods = {}
        for led in e.get("ledger") or []:
            m = led.get("building_module_owner")
            if led.get("value") is not None and led.get("included_in_cumulative", True):
                mods[m] = mods.get(m, 0.0) + float(led["value"])
        pid = None
        for fac in (io.get("factors") or {}).values():
            rr = ((fac or {}).get("source_ref") or {}).get("record_ref") or {}
            if rr.get("permanent_id"):
                pid = rr["permanent_id"]; break
        rows.append({
            "job": jid, "component": sc.get("component_instance_id"), "category": sc.get("component_category"),
            "component_total": obj.get("value_lexeme"), "slot_index": k, "object_id": io.get("object_id"),
            "permanent_id": pid,
            "source_qty": num((qr.get("source_quantity") or {}).get("value")),
            "source_unit": (qr.get("source_quantity") or {}).get("unit"),
            "converted_qty": num((qr.get("converted_quantity") or {}).get("value")),
            "converted_unit": (qr.get("converted_quantity") or {}).get("unit"),
            "conversion_route": qr.get("conversion_route"), "conversion_parameters": qr.get("parameters"),
            "declared_flow": num((qr.get("declared_reference_flow") or {}).get("value")),
            "declared_unit": (qr.get("declared_reference_flow") or {}).get("unit"),
            "selected_C": io.get("selected_C_modules"),
            "life_exact": life.get("exact_years"), "life_min": life.get("minimum_years"),
            "events": [ev.get("year") for ev in (rs.get("events") or [])],
            "slot_total": (e.get("cumulative_excluding_D") or {}).get("value"),
            "slot_status": (e.get("cumulative_excluding_D") or {}).get("status"),
            "modules": mods})
json.dump({"store": store, "session": sid, "rows": rows}, open(out, "w", encoding="utf-8"))
print("session", sid, "jobs", len(jobs[sid]), "slot rows", len(rows),
      "components", len({r["component"] for r in rows}))
