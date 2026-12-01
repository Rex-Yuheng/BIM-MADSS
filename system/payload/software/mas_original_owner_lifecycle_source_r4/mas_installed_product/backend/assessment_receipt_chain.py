"""MAS-owned candidate transport checks; no admission or owner decision creation.

Injected bytes only. The binding plan is independently pinned by its caller.
Its JSON pointers map exact owner receipts into the candidate consumer fields;
this mapping is a proposed MAS interface, not a claim COL already supplies it.
No factor calculation, filesystem lookup, Python owner-code import or fallback.
"""
import copy
import hashlib
import json
import re

from ..core.area_fixed_spec import closed, need, number
from .col_adopted_report import pointer

SCHEMA = "mas-assessment-receipt-bindings/1.0-candidate"
OWNERS = {"quantity": "material_epd_mapping_agent", "scenario": "site_climate_agent",
          "schedule": "replacement_schedule_adapter",
          "impact": "environmental_performance_screening_agent"}
FIELDS = {
    "quantity": "identity status specification_sha256 quantity unit source_refs",
    "scenario": "identity status specification_sha256 modules source_refs",
    "schedule": "identity status events source_refs",
    "impact": "identity status specification_sha256 quantity_receipt_sha256 schedule_receipt_sha256 scenario_receipt_sha256 event_id module declaration_status applicability value_kgCO2e evidence_ids",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    need(type(raw) is bytes, "RECEIPT_BYTES_LIMIT")
    def unique(pairs):
        out = {}
        for key, value in pairs:
            need(key not in out, "RECEIPT_DUPLICATE_KEY")
            out[key] = value
        return out
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                      parse_constant=lambda _: need(False, "RECEIPT_NONFINITE"))


def hash_text(value):
    need(type(value) is str and re.fullmatch("[0-9a-f]{64}", value), "RECEIPT_HASH")


def inspect_machine_inputs(plan_raw, expected_plan_sha256, members):
    """Resolve exact field references and enforce cross-receipt consistency.

    Missing whole receipts yield local typed requests. A supplied malformed,
    drifted or cross-identity receipt fails closed. Even complete transport
    consistency is not scientific acceptance, calculation permission or Prepare.
    Path A has no dependency on a replacement schedule or C3/C4 scenario.
    """
    hash_text(expected_plan_sha256)
    need(type(plan_raw) is bytes and sha(plan_raw) == expected_plan_sha256,
         "RECEIPT_PLAN_IDENTITY")
    plan = decode(plan_raw)
    closed(plan, "schema_version path_id identity receipts")
    need(plan["schema_version"] == SCHEMA and plan["path_id"] in ("path_a", "path_b"),
         "RECEIPT_PLAN_VERSION")
    identity = plan["identity"]
    closed(identity, "case_id snapshot_id assessment_scenario_id mode_id position_id boundary_id")
    need(identity["mode_id"] == "material_mode" and all(type(v) is str and v for v in identity.values()),
         "RECEIPT_IDENTITY_SCOPE")
    need(type(members) is dict and
         all(type(k) is str and type(v) is bytes for k, v in members.items()), "RECEIPT_MEMBER_LIMIT")
    need(type(plan["receipts"]) is list, "RECEIPT_COUNT")
    rows, gaps, used, ids = [], [], set(), set()
    for ref in plan["receipts"]:
        closed(ref, "receipt_id role source owner_schema owner_pointer schema_pointer fields")
        role, key = ref["role"], ref["receipt_id"]
        need(role in OWNERS and type(key) is str and key and key not in ids, "RECEIPT_ROLE_OR_ID")
        ids.add(key)
        need(type(ref["owner_schema"]) is str and ref["owner_schema"], "OWNER_SCHEMA_REQUIRED")
        need(type(ref["fields"]) is dict and set(ref["fields"]) == set(FIELDS[role].split()),
             "RECEIPT_FIELD_MAP")
        pin = ref["source"]
        closed(pin, "path bytes sha256")
        hash_text(pin["sha256"])
        need(type(pin["path"]) is str and pin["path"] and type(pin["bytes"]) is int and
             0 < pin["bytes"], "RECEIPT_SOURCE_DESCRIPTOR")
        if pin["path"] not in members:
            gaps.append({"type": "EvidenceRequest", "receipt_id": key, "role": role,
                         "reason": "EXACT_RECEIPT_MISSING", "source": copy.deepcopy(pin)})
            continue
        raw = members[pin["path"]]
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "RECEIPT_MEMBER_DRIFT")
        document = decode(raw)
        need(pointer(document, ref["schema_pointer"]) == ref["owner_schema"] and
             pointer(document, ref["owner_pointer"]) == OWNERS[role], "RECEIPT_OWNER_SCHEMA")
        fields = {name: copy.deepcopy(pointer(document, path)) for name, path in ref["fields"].items()}
        need(fields["identity"] == identity, "RECEIPT_CROSS_SCOPE")
        need(fields["status"] in ("available", "partial", "unknown", "not_assessed", "stale"),
             "RECEIPT_STATUS")
        if fields["status"] != "available":
            gaps.append({"type": "EvidenceRequest", "receipt_id": key, "role": role,
                         "reason": "RECEIPT_NOT_AVAILABLE", "status": fields["status"]})
        if "specification_sha256" in fields:
            hash_text(fields["specification_sha256"])
        if role == "quantity":
            need(fields["unit"] == "m2", "RECEIPT_RUNTIME_M2_ONLY")
            if fields["quantity"] is not None:
                number(fields["quantity"], positive=True)
            need(fields["status"] != "available" or fields["quantity"] is not None,
                 "RECEIPT_AVAILABLE_QUANTITY_MISSING")
        elif role == "impact":
            for name in ("quantity_receipt_sha256", "schedule_receipt_sha256", "scenario_receipt_sha256"):
                if fields[name] is not None:
                    hash_text(fields[name])
            need(fields["module"] in ("A1-A3", "C3", "C4", "D"), "RECEIPT_MODULE")
            if fields["value_kgCO2e"] is not None:
                number(fields["value_kgCO2e"])
        used.add(pin["path"])
        rows.append({"receipt_id": key, "role": role, "source": copy.deepcopy(pin), "fields": fields})
    need(set(members) == used, "RECEIPT_UNREFERENCED_MEMBER")
    required = ("quantity", "impact") if plan["path_id"] == "path_a" else tuple(OWNERS)
    present = {row["role"] for row in rows}
    for role in required:
        if role not in present:
            gaps.append({"type": "EvidenceRequest", "role": role, "reason": "REQUIRED_ROLE_MISSING"})
    by_hash = {}
    for row in rows:
        by_hash.setdefault((row["role"], row["source"]["sha256"]), []).append(row)
    for row in (r for r in rows if r["role"] == "impact"):
        fields = row["fields"]
        for role, field in (("quantity", "quantity_receipt_sha256"),
                            ("schedule", "schedule_receipt_sha256"),
                            ("scenario", "scenario_receipt_sha256")):
            if plan["path_id"] == "path_a" and role != "quantity":
                continue
            matches = by_hash.get((role, fields[field]), [])
            if not matches:
                gaps.append({"type": "EvidenceRequest", "receipt_id": row["receipt_id"],
                             "role": role, "reason": "IMPACT_DEPENDENCY_MISSING"})
                continue
            need(len(matches) == 1, "AMBIGUOUS_RECEIPT_DEPENDENCY")
            dep = matches[0]["fields"]
            if role in ("quantity", "scenario"):
                need(dep["specification_sha256"] == fields["specification_sha256"], "IMPACT_SPEC_DRIFT")
            if role == "schedule":
                need(type(dep["events"]) is list and
                     all(type(e) is dict for e in dep["events"]) and
                     sum(e.get("event_id") == fields["event_id"] for e in dep["events"]) == 1,
                     "IMPACT_EVENT_NOT_IN_SCHEDULE")
        need(plan["path_id"] != "path_a" or fields["module"] == "A1-A3", "PATH_A_MODULE_SCOPE")
    return {"schema_version": "mas-assessment-receipt-inspection/1.0-candidate",
            "path_id": plan["path_id"], "identity": copy.deepcopy(identity),
            "plan_sha256": expected_plan_sha256, "resolved_receipts": rows,
            "requests": gaps, "status": "pending_evidence" if gaps else "EXACT_REFERENCES_RESOLVED_NOT_ADMITTED",
            "owner_semantic_validation": "NOT_ESTABLISHED_BY_TRANSPORT",
            "prepare_packet": None, "calculation_allowed": False, "runtime_eligible": False,
            "claim_ceiling": "MAS candidate pointer/identity checks only; owner schema mapping and semantic acceptance require separate qualification."}

def allocate_bound_path_b(request, plan_raw, expected_plan_sha256, members, method_raw):
    """Bind the candidate allocator's scalars to exact per-event owner receipts.

    Still not admission: independent owner semantic qualification remains needed.
    No filesystem discovery, receipt fabrication, factor conversion or defaults.
    """
    inspection = inspect_machine_inputs(plan_raw, expected_plan_sha256, members)
    need(inspection["path_id"] == "path_b", "PATH_B_BINDING_REQUIRED")
    if inspection["requests"]:
        return {"status": "pending_evidence", "inspection": inspection, "ledger": None,
                "runtime_eligible": False, "calculation_admission": False}
    rows = inspection["resolved_receipts"]
    schedules = [r for r in rows if r["role"] == "schedule"]
    need(len(schedules) == 1, "SINGLE_SHARED_SCHEDULE_REQUIRED")
    schedule = schedules[0]
    identity = inspection["identity"]
    need(request["position_id"] == identity["position_id"] and
         request["boundary_id"] == identity["boundary_id"] and
         request["shared_schedule_sha256"] == schedule["source"]["sha256"] and
         request["events"] == schedule["fields"]["events"] and
         request["schedule_evidence"] == schedule["fields"]["source_refs"], "ALLOCATION_SCHEDULE_BINDING")
    matched = set()
    for row in (r for r in rows if r["role"] == "impact"):
        f = row["fields"]
        event = next(e for e in request["events"] if e["event_id"] == f["event_id"])
        incarnation = event["incoming"] if f["module"] == "A1-A3" else event["outgoing"]
        need(incarnation in request["products"], "IMPACT_EVENT_INCARNATION")
        key = (incarnation, f["module"])
        need(key not in matched, "DUPLICATE_INCARNATION_MODULE_RECEIPT")
        matched.add(key)
        product = request["products"][incarnation]
        need(product["specification_sha256"] == f["specification_sha256"] and
             product["quantity_receipt_sha256"] == f["quantity_receipt_sha256"], "ALLOCATION_PRODUCT_BINDING")
        expected = {k: copy.deepcopy(f[k]) for k in
                    ("declaration_status", "applicability", "value_kgCO2e", "evidence_ids")}
        need(product["source_modules"].get(f["module"]) == expected, "ALLOCATION_IMPACT_BINDING")
    supplied = {(key, module) for key, p in request["products"].items() for module in p["source_modules"]}
    need(supplied == matched, "ALLOCATION_UNBOUND_MODULE")
    from ..core.path_b_event_allocation import allocate
    ledger = allocate(request, method_raw)
    return {"status": "NONCURRENT_REFERENCES_BOUND_NOT_ADMITTED", "inspection": inspection,
            "ledger": ledger, "runtime_eligible": False, "calculation_admission": False}

def inspect_life_lower_bound(binding):
    """Candidate lower-bound interface only; never derives an event schedule.

    Conditional absence of planned replacement before a 50-year study end is
    not an exact lifetime. Final outgoing treatment needs its own scenario.
    """
    closed(binding, "lower_bound_years lower_bound_inclusive upper_bound_years exact_lifetime_years screening_cutoff_years assumption_binding applicability source")
    need(binding["lower_bound_years"] == "50" and binding["lower_bound_inclusive"] is True and
         binding["upper_bound_years"] is None and binding["exact_lifetime_years"] is None,
         "LIFE_LOWER_BOUND_NOT_EXACT_LIFETIME")
    need(binding["applicability"] in ("accepted", "unknown", "not_applicable"), "LIFE_APPLICABILITY")
    source = binding["source"]
    closed(source, "path bytes sha256 sheet cell_range source_text")
    hash_text(source["sha256"])
    need(type(source["bytes"]) is int and source["bytes"] > 0 and
         all(type(source[k]) is str and source[k] for k in ("path", "sheet", "cell_range", "source_text")),
         "LIFE_SOURCE_BINDING")
    if binding["screening_cutoff_years"] is not None:
        need(binding["screening_cutoff_years"] == 50 and type(binding["screening_cutoff_years"]) is int and
             type(binding["assumption_binding"]) is dict, "CUTOFF_ASSUMPTION_REQUIRED")
        pin = binding["assumption_binding"]
        closed(pin, "path bytes sha256 pointer")
        hash_text(pin["sha256"])
        need(type(pin["bytes"]) is int and pin["bytes"] > 0 and
             type(pin["path"]) is str and pin["path"] and
             type(pin["pointer"]) is str and pin["pointer"].startswith("/"), "CUTOFF_ASSUMPTION_DESCRIPTOR")
    else:
        need(binding["assumption_binding"] is None, "UNUSED_CUTOFF_ASSUMPTION")
    return {"binding": copy.deepcopy(binding), "status": "PROPOSAL_REQUIRES_EXACT_EVIDENCE_AND_OWNER_REVIEW",
            "source_bytes_verified": False, "events": None, "schedule_created": False,
            "conditional_interpretation": "Only if applicability is accepted: no planned replacement in years 1-49; t50 outgoing treatment is a separate study scenario, not failure or purchase.",
            "calculation_allowed": False, "runtime_eligible": False}