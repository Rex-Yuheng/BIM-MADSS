"""Exact-instance presentation bounds over already verified owner observations.

No owner, Store, Host, assessment, admission, LLM or search is invoked. The
owner bridge authenticates source/read qualification before calling this pure
projection. A matching qualification dict is a dependency description, never
an authentication mechanism. Fixture entry points remain explicitly separate.
"""
from __future__ import annotations

import copy
from material_dimension_identity_r1 import require_current_dimension
import hashlib
import json
from decimal import Decimal, InvalidOperation, localcontext
from fractions import Fraction
from pathlib import Path
import re

try:
    from .retained.thickness_applicability import evaluate_thickness_applicability
except ImportError:
    from retained.thickness_applicability import evaluate_thickness_applicability

OBSERVATION_SCHEMA = "mas-seven-role-owner-observation/0.1-source-candidate"
SCHEMA = "mas-assessment-bounds-view/0.1-source-candidate"
GREY = "#8a8a8a"
PALETTE = ("#8fbd51", "#f2e529", "#c95750")
OWNERS = {"ENV": "environmental_performance_screening_agent",
          "ECO": "economic_performance_screening_agent"}
OBJECTIVES = {"ENV": "embodied_gwp_kgco2e_m2", "ECO": "life_cycle_cost_eur_m2"}
CONTEXT_KEYS = ("project_id", "case_id", "project_snapshot_sha256", "bim_snapshot_sha256",
                "scenario_id", "assessment_context_sha256")
IDENTITY_KEYS = ("document_id", "element_unique_id", "element_type_id", "design_option_id",
                 "design_variant_id", "version_id")
CATALOGUE_PINS = {
    "material_mode_catalog.json": (6928, "d4eb9af1dbfd9ca6427f799b51fe2ffdf7d60a28b5f52969deee26d3afc13a1b"),
    "component_mode_catalog.json": (2960, "7e3214e64218907e64842559ec0cdd07934f6e53985907168ee258bc2ba16198"),
}
CATALOGUE_OWNER_PIN = (11620, "d24727789821b3085598f562c2377e921aef9b13f4eb9e2d704fe013a9e148ed")
NO_EFFECTS = {"ENV_called": False, "ECO_called": False, "SOC_called": False,
              "Store_opened": False, "Store_written": False, "Host_called": False,
              "Agent_called": False, "LLM_called": False, "Start_B_started": False,
              "formal_search_enabled": False, "scientific_result_issued": False}
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z")


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def _need(value, reason):
    if not value:
        raise ValueError(reason)


def _number(value):
    _need(type(value) is str and _NUMBER.fullmatch(value), "EXACT_DECIMAL_LEXEME_REQUIRED")
    try:
        n = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("EXACT_DECIMAL_LEXEME_REQUIRED") from error
    _need(n.is_finite() and len(n.as_tuple().digits) <= 10000 and
          abs(n.as_tuple().exponent) <= 10000, "DECIMAL_BOUND_EXCEEDED")
    return n


def _text(value):
    return format(value, "f")


def _sum(values):
    values = [_number(value) for value in values]
    with localcontext() as ctx:
        ctx.prec = max(40, sum(len(n.as_tuple().digits) + abs(n.as_tuple().exponent)
                              for n in values) + 20)
        return _text(sum(values, Decimal(0)))


def retained_catalogue():
    """Read exact taxonomy and its Root G29 Source projection; create no activation.

    The historical function name is kept for consumers. Embedded preparation
    labels do not override the exact current owning receipt.
    """
    docs, pins = {}, {}
    for name, (size, digest) in CATALOGUE_PINS.items():
        raw = Path(__file__).with_name("catalogue").joinpath(name).read_bytes()
        _need(len(raw) == size and hashlib.sha256(raw).hexdigest() == digest,
              "RETAINED_CATALOGUE_EXACT_BYTES_REQUIRED")
        docs[name] = json.loads(raw)
        pins[name] = {"path": "catalogue/" + name, "bytes": size, "sha256": digest}
    material, component = docs.values()
    owner_name = "ROOT_G29_CATALOGUE_AND_SOURCE_OWNER_ROUTE_R2.json"
    owner_raw = Path(__file__).with_name("catalogue").joinpath(owner_name).read_bytes()
    _need(len(owner_raw) == CATALOGUE_OWNER_PIN[0] and
          hashlib.sha256(owner_raw).hexdigest() == CATALOGUE_OWNER_PIN[1], "EXACT_CURRENT_CATALOGUE_OWNER_BINDING_REQUIRED")
    owner = json.loads(owner_raw)
    slots = material["ordered_material_slots"]
    options = component["ordered_complete_options"]
    _need(len(slots) == len({r["slot_id"] for r in slots}) == 20 and
          len(options) == len({r["option_type_id"] for r in options}) == 6,
          "RETAINED_CATALOGUE_CARDINALITY")
    _need(owner["canonical_material_slots"] == slots and owner["complete_Component_Mode_types"] == options,
          "CATALOGUE_CURRENT_OWNER_IDENTITY_MISMATCH")
    return {"schema_version": "mas-retained-assessment-catalogue/0.1-source-candidate",
            "main_components": copy.deepcopy(material["main_components"]),
            "material_slots": copy.deepcopy(slots), "complete_options": copy.deepcopy(options),
            "source_pins": pins, "authority_state": "exact_G29_source_projection_requires_activation_and_owner_runtime_acceptance",
            "current_owner_binding_ref": {"path": "catalogue/" + owner_name, "bytes": CATALOGUE_OWNER_PIN[0],
                                          "sha256": CATALOGUE_OWNER_PIN[1]},
            "source_state_id": owner["source_state_id"],
            "current_activation_created": False, "calculation_qualification_created": False}


def _context(value, require_assessment=True):
    keys = CONTEXT_KEYS if require_assessment else tuple(k for k in CONTEXT_KEYS if k != "assessment_context_sha256")
    return (type(value) is dict and all(type(value.get(k)) is str and value[k]
            for k in keys) and all(_SHA.fullmatch(value[k]) for k in keys
                                           if k.endswith("sha256")))


def _same_project_boundary(left, right):
    """Different source-input hashes do not manufacture a common input hash."""
    return (_context(left, require_assessment=False) and _context(right, require_assessment=False)
            and all(left.get(k) == right.get(k) for k in CONTEXT_KEYS
                    if k != "assessment_context_sha256"))


def _ref(ref):
    return (type(ref) is dict and type(ref.get("result_id")) is str and ref["result_id"]
            and type(ref.get("result_sha256")) is str and _SHA.fullmatch(ref["result_sha256"]))


def _known_ref(ref, qualification, key="result_refs"):
    return type(ref) is dict and any(ref == row for row in qualification.get(key, []))


def _option_key(option):
    _need(type(option) is dict and all(type(option.get(k)) is str and option[k]
          for k in ("authority_namespace_id", "permanent_object_id", "option_version")),
          "EXACT_VERSIONED_OPTION_IDENTITY_REQUIRED")
    return canonical(option).decode("utf-8")


def _unavailable(reasons, unit=None, context=None):
    return {"status": "unavailable", "actual_status": "unavailable", "range_status": "unavailable",
            "actual_lexeme": None, "lower_lexeme": None,
            "upper_lexeme": None, "midpoint_lexeme": None, "color": GREY, "marker": None,
            "unit": unit, "reason_codes": list(dict.fromkeys(reasons)), "result_refs": [],
            "context_binding": copy.deepcopy(context), "module_D": None,
            "scientific_result_issued": False}


def _position(actual, lower, upper):
    v, lo, hi = (_number(n) for n in (actual, lower, upper))
    _need(lo <= hi, "RANGE_REVERSED")
    with localcontext() as ctx:
        ctx.prec = max(40, sum(len(n.as_tuple().digits) + abs(n.as_tuple().exponent)
                              for n in (v, lo, hi)) + 20)
        middle = _text((lo + hi) / 2)
    if lo == hi:
        _need(v == lo, "ACTUAL_OUTSIDE_CANDIDATE_POOL")
        return {"midpoint_lexeme": middle, "color": PALETTE[0],
                "marker": {"shape": "solid_triangle", "position_ratio": None,
                           "layout_anchor": "degenerate_point_center"},
                "range_kind": "single_value_no_difference_claim"}
    ratio = (Fraction(v) - Fraction(lo)) / (Fraction(hi) - Fraction(lo))
    _need(0 <= ratio <= 1, "ACTUAL_OUTSIDE_CANDIDATE_POOL")
    first = ratio <= Fraction(1, 2)
    local = ratio * 2 if first else ratio * 2 - 1
    a, b = PALETTE[0 if first else 1], PALETTE[1 if first else 2]
    channels = []
    for i in (1, 3, 5):
        left, right = int(a[i:i+2], 16), int(b[i:i+2], 16)
        n, d = local.numerator, local.denominator
        channels.append((2 * (left * d + (right-left) * n) + d) // (2*d))
    return {"midpoint_lexeme": middle, "color": "#"+"".join(f"{c:02x}" for c in channels),
            "marker": {"shape": "solid_triangle", "position_ratio": {
                "numerator": str(ratio.numerator), "denominator": str(ratio.denominator)}},
            "range_kind": "complete_applicable_pool_linear_unrounded"}


def _valid_result(row, *, domain, mode, context, qualification):
    _need(mode in ("material_mode", "component_mode"), "EXACT_MODE_REQUIRED")
    _need(type(row) is dict and row.get("status") == "available", "OWNER_RESULT_UNAVAILABLE")
    _need(row.get("owner_id") == OWNERS[domain], "RESULT_SEMANTIC_OWNER_MISMATCH")
    _need(row.get("mode_id") == mode, "CROSS_MODE_RESULT_REFUSED")
    initial_cost = domain == "ECO" and row.get("cost_scope") == "initial_installed_slot_service_only_not_scoped_lcc"
    _need(_context(context, require_assessment=not initial_cost) and row.get("context_binding") == context,
          "EXACT_ASSESSMENT_CONTEXT_AND_SNAPSHOT_REQUIRED")
    _need(_ref(row.get("result_ref")) and _known_ref(row["result_ref"], qualification),
          "EXACT_VERIFIED_OWNER_RESULT_REF_REQUIRED")
    _number(row.get("value_lexeme"))
    _need(type(row.get("unit")) is str and row["unit"], "RESULT_UNIT_REQUIRED")
    _need(type(row.get("study_period_years")) is str and
          _number(row["study_period_years"]) > 0, "DECLARED_STUDY_PERIOD_REQUIRED")
    _need(type(row.get("module_scope")) in (dict, list) and row["module_scope"],
          "DECLARED_MODULE_OR_COST_SCOPE_REQUIRED")
    _need(row.get("fixture_only", False) is qualification.get("fixture_only", False),
          "FIXTURE_RESULT_MODE_MISMATCH")
    return row


def _thickness(slot):
    existing = slot.get("thickness_applicability")
    native = (slot.get("quantity_binding") or {}).get("thickness_m_lexeme")
    if (isinstance(existing, dict) and existing.get("schema_version") == "mas-thickness-applicability/0.1-source"
            and existing.get("current_thickness", {}).get("value_lexeme") == native):
        return copy.deepcopy(existing)
    source = slot.get("thickness_source_binding") or {}
    return evaluate_thickness_applicability(
        current_thickness_m_lexeme=(slot.get("quantity_binding") or {}).get("thickness_m_lexeme"),
        material_specification=source.get("material_specification"),
        environmental_applicability=source.get("environmental_applicability"),
        installed_cost_applicability=source.get("installed_cost_applicability"))


def _slot_metric(slot, domain, *, mode, context, qualification, thickness):
    owner = (slot.get("owner_results") or {}).get(domain) or {}
    unit = owner.get("unit")
    actual = None
    try:
        initial_cost = domain == "ECO" and owner.get("cost_scope") == "initial_installed_slot_service_only_not_scoped_lcc"
        if initial_cost:
            own_context = owner.get("context_binding")
            _need(_context(own_context, require_assessment=False) and type(context) is dict and all(
                  own_context.get(k) == context.get(k) for k in CONTEXT_KEYS if k != "assessment_context_sha256"),
                  "INITIAL_COST_EXACT_NATIVE_SNAPSHOT_AND_SCENARIO_REQUIRED")
            context = own_context
        require_current_dimension(slot.get("material_dimension_identity"), option_identity=slot.get("option_identity"),
            slot_instance_id=slot.get("slot_instance_id"), actual_thickness_m=(slot.get("quantity_binding") or {}).get("thickness_m_lexeme"))
        current = _valid_result(owner, domain=domain, mode=mode, context=context, qualification=qualification)
        _need(type(slot.get("slot_instance_id")) is str and slot["slot_instance_id"], "EXACT_SLOT_INSTANCE_IDENTITY_REQUIRED")
        current_key = _option_key(slot.get("option_identity"))
        _need(current.get("option_identity") == slot.get("option_identity"), "CURRENT_MATERIAL_RESULT_MISMATCH")
        relevant = "environmental" if domain == "ENV" else "installed_cost"
        _need(thickness.get("material_specification", {}).get("status") != "mismatch" and
              thickness.get(relevant, {}).get("status") != "mismatch", "SOURCE_THICKNESS_USE_NOT_ELIGIBLE")
        eligible = thickness.get("eligibility", {}).get(
              "independent_env_eligible" if domain == "ENV" else "installed_cost_eligible") is True
        accepted_existing_use = current.get("owner_read_admission", {}).get("status") == "current_accepted" or (
            initial_cost and current.get("source_amount_field") == "Mittel")
        _need(eligible or accepted_existing_use, "SOURCE_THICKNESS_USE_NOT_ELIGIBLE")
        if initial_cost:
            actual = current
            raise ValueError("INITIAL_INSTALLED_SERVICE_COST_ONLY_NO_LCC_OR_CANDIDATE_RANGE")
        if domain == "ECO":
            _need(current.get("cost_scope") == "slot_only_excludes_shared_services" and
                  current.get("shared_service_event_ids") == [], "SHARED_COST_INSIDE_SLOT_REFUSED")
            _need(type(current.get("service_boundary_binding")) is dict and
                  _known_ref(current["service_boundary_binding"], qualification, "service_boundary_refs"),
                  "QUALIFIED_IDENTICAL_COST_SERVICE_BOUNDARY_REQUIRED")
        actual = current
        _need(eligible, "NEW_CANDIDATE_THICKNESS_USE_EVIDENCE_UNAVAILABLE_EXISTING_ACTUAL_REUSED")
        pool = current.get("candidate_pool") or {}
        _need(pool.get("status") == "complete_verified_pool" and
              _known_ref(pool.get("pool_ref"), qualification, "pool_refs"), "COMPLETE_APPLICABLE_POOL_REQUIRED")
        candidates = current.get("candidate_values")
        _need(type(candidates) is list and candidates, "APPLICABLE_CANDIDATE_VALUES_REQUIRED")
        keyed = {}
        for candidate in candidates:
            candidate_context = candidate.get("context_binding")
            _need(_same_project_boundary(candidate_context, context), "CANDIDATE_PROJECT_BOUNDARY_MISMATCH")
            item = _valid_result(candidate, domain=domain, mode=mode, context=candidate_context,
                                 qualification=qualification)
            key = _option_key(item.get("option_identity"))
            _need(key not in keyed, "DUPLICATE_CANDIDATE_OPTION_VERSION")
            _need(all(item.get(k) == current.get(k) for k in
                      ("unit", "study_period_years", "module_scope", "method_binding",
                       "service_boundary_binding")), "CANDIDATE_SCOPE_OR_SERVICE_BOUNDARY_MISMATCH")
            _need(item.get("thickness_eligible") is True, "CANDIDATE_THICKNESS_USE_NOT_ELIGIBLE")
            if domain == "ECO":
                _need(item.get("cost_scope") == "slot_only_excludes_shared_services" and
                      item.get("shared_service_event_ids") == [], "SHARED_COST_INSIDE_SLOT_REFUSED")
            keyed[key] = item
        _need(set(keyed) == set(pool.get("option_keys", [])) and len(pool.get("option_keys", [])) == len(keyed),
              "COMPLETE_POOL_EXACT_OPTION_MEMBERSHIP_REQUIRED")
        _need(current_key in keyed and keyed[current_key]["result_ref"] == current["result_ref"] and
              keyed[current_key]["value_lexeme"] == current["value_lexeme"], "ACTUAL_NOT_EXACT_POOL_MEMBER")
        if domain == "ECO":
            _need(type(current.get("service_boundary_binding")) is dict and
                  _known_ref(current["service_boundary_binding"], qualification, "service_boundary_refs"),
                  "QUALIFIED_IDENTICAL_COST_SERVICE_BOUNDARY_REQUIRED")
        low = min(keyed, key=lambda k: _number(keyed[k]["value_lexeme"]))
        high = max(keyed, key=lambda k: _number(keyed[k]["value_lexeme"]))
        lo, hi, value = keyed[low]["value_lexeme"], keyed[high]["value_lexeme"], current["value_lexeme"]
        return {"status": "available", "actual_status": "available", "range_status": "available",
                "actual_lexeme": value, "lower_lexeme": lo, "upper_lexeme": hi,
                **_position(value, lo, hi), "unit": unit, "reason_codes": [],
                "context_binding": copy.deepcopy(context), "module_scope": copy.deepcopy(current["module_scope"]),
                "method_binding": copy.deepcopy(current.get("method_binding")),
                "study_period_years": current["study_period_years"],
                "replacement_schedule_ref": copy.deepcopy(current.get("replacement_schedule_ref")),
                "option_schedule_refs": {k: copy.deepcopy(v.get("replacement_schedule_ref")) for k, v in keyed.items()},
                "service_boundary_binding": copy.deepcopy(current.get("service_boundary_binding")),
                "result_refs": [copy.deepcopy(c["result_ref"]) for c in keyed.values()],
                "current_result_ref": copy.deepcopy(current["result_ref"]),
                "module_D": copy.deepcopy(current.get("module_D")) or {"status": "unknown"}, "module_D_netted": False,
                "current_option_key": current_key, "candidate_values": {
                    k: v["value_lexeme"] for k, v in keyed.items()},
                "candidate_assessment_contexts": {k: copy.deepcopy(v["context_binding"]) for k, v in keyed.items()},
                "comparison_ceiling": "Exact qualified source-value display envelope; no new LCIA equivalence or functional comparability approval.",
                "pool_ref": copy.deepcopy(pool["pool_ref"]), "scientific_result_issued": False}
    except (ValueError, TypeError) as error:
        reasons = [str(error)] + list(thickness.get("constraint_decision", {}).get("reason_codes", []))
        result = _unavailable(reasons, unit, context)
        if owner.get("historical_result_refs"):
            result["historical_result_refs"] = copy.deepcopy(owner["historical_result_refs"])
        if owner.get("reason") is not None:
            result["owner_reason"] = copy.deepcopy(owner["reason"])
        if actual is not None:
            result.update(status="actual_only", actual_status="available", range_status="unavailable",
                actual_lexeme=actual["value_lexeme"], result_refs=[copy.deepcopy(actual["result_ref"])],
                current_result_ref=copy.deepcopy(actual["result_ref"]),
                module_scope=copy.deepcopy(actual["module_scope"]), study_period_years=actual["study_period_years"],
                cost_scope=actual.get("cost_scope"), method_binding=copy.deepcopy(actual.get("method_binding")),
                module_D=copy.deepcopy(actual.get("module_D")) or {"status": "unknown"}, module_D_netted=False)
        elif owner.get("value_lexeme") is not None:
            result.update(historical_actual_lexeme=owner["value_lexeme"],
                          historical_result_ref=copy.deepcopy(owner.get("result_ref")))
        return result


def _current_hard_failure(instance, qualification):
    constraint = instance.get("constraint_result") or {}
    return (constraint.get("owner_id") == "constraint_agent" and constraint.get("status") == "fail" and
            constraint.get("blocking") is True and
            _known_ref(constraint.get("result_ref"), qualification, "constraint_refs"))


def _legal_extrema(instance, metrics, qualification, domain):
    """Report actual feasibility separately from mathematical slot envelopes.

    The human sum rule never claims the extrema can be assembled into one
    buildable option. Missing combinability evidence is therefore diagnostic.
    """
    binding = instance.get("combination_binding") or {}
    binding = binding.get(domain, binding)
    required = set(metrics)
    actual = {sid: row["current_option_key"] for sid, row in metrics.items()}
    targets = {name: {sid: {k for k, v in row["candidate_values"].items()
                if _number(v) == _number(row[name + "_lexeme"])} for sid, row in metrics.items()}
                for name in ("lower", "upper")}
    qualified = (binding.get("status") == "complete_verified_legal_set" and
                 _known_ref(binding.get("combination_ref"), qualification, "combination_refs"))
    diagnostic = {"status": "unknown", "current_constraint_status": "unknown",
                  "extrema_attainability": "not_claimed", "bound_kind": "sum_of_per_slot_extrema_envelope"}
    if qualified and binding.get("kind") == "cartesian_product_verified" and binding.get("slot_pool_refs") == {
            sid: row["pool_ref"] for sid, row in metrics.items()}:
        diagnostic.update(status="owner_combination_evidence_observed", current_constraint_status="pass",
                          combination_ref=copy.deepcopy(binding["combination_ref"]))
    if qualified and binding.get("kind") == "explicit_allowed_assignments":
        assignments = binding.get("allowed_assignments")
        valid = type(assignments) is list and bool(assignments) and all(type(row) is dict and
            set(row) == required and all(option in metrics[sid]["candidate_values"] for sid, option in row.items())
            for row in assignments)
        if valid:
            diagnostic.update(status="owner_combination_evidence_observed",
                current_constraint_status="pass" if actual in assignments else "fail",
                combination_ref=copy.deepcopy(binding["combination_ref"]),
                extreme_assignments_within_declared_set=all(any(all(row[sid] in slots[sid] for sid in required)
                    for row in assignments) for slots in targets.values()))
    constraint = instance.get("constraint_result") or {}
    if _current_hard_failure(instance, qualification):
        diagnostic.update(current_constraint_status="fail", constraint_result_ref=copy.deepcopy(constraint["result_ref"]))
    return diagnostic


def _shared_costs(instance, *, mode, context, qualification):
    policy = instance.get("shared_services_binding") or {}
    _need(policy.get("status") in ("complete_qualified", "not_applicable_qualified") and
          _known_ref(policy.get("scope_ref"), qualification, "shared_service_scope_refs"),
          "WHOLE_COMPONENT_SHARED_SERVICE_SCOPE_REQUIRED")
    events = instance.get("shared_events")
    _need(type(events) is list, "SHARED_SERVICE_EVENT_LEDGER_REQUIRED")
    _need(policy["status"] != "not_applicable_qualified" or not events,
          "SHARED_SERVICE_NOT_APPLICABLE_CONFLICT")
    unique = {}
    for event in events:
        _need(event.get("service_type") in ("scaffolding", "whole_wall_demolition", "disposal"),
              "SEPARATE_OWNED_SHARED_SERVICE_REQUIRED")
        _need(event.get("assessment_grain") == "whole_component_service" and
              event.get("group_id") == instance["group_id"] and
              event.get("instance_id") == instance["instance_id"] and event.get("slot_id") is None,
              "SHARED_SERVICE_MUST_NOT_BE_MATERIAL_SLOT")
        key = (event.get("event_scope_id"), event.get("event_id"))
        _need(all(type(k) is str and k for k in key), "EXACT_SHARED_EVENT_IDENTITY_REQUIRED")
        _need(key not in unique or unique[key] == event, "CONFLICTING_SHARED_SERVICE_EVENT")
        unique[key] = event
        for name in ("actual", "lower", "upper"):
            _valid_result(event[name], domain="ECO", mode=mode, context=context, qualification=qualification)
    return list(unique.values())


def _component_metric(instance, slots, domain, required, *, mode, context, qualification):
    rows = {row["slot_id"]: row["metrics"][domain] for row in slots}
    unit = next((row["unit"] for row in rows.values() if row.get("unit")), None)
    try:
        _need(set(rows) == set(required) and all(r["status"] == "available" for r in rows.values()),
              "REQUIRED_USED_SLOT_OR_QUALIFIED_RANGE_MISSING")
        first = next(iter(rows.values()))
        common_context_keys = [k for k in CONTEXT_KEYS if k != "assessment_context_sha256"]
        _need(_context(context, require_assessment=False) and all(all(r["context_binding"].get(k) == context.get(k)
              for k in common_context_keys) for r in rows.values()), "COMPONENT_COMMON_SNAPSHOT_AND_SCENARIO_REQUIRED")
        _need(all(all(r.get(k) == first.get(k) for k in
              ("unit", "study_period_years", "module_scope", "method_binding",
               "service_boundary_binding")) for r in rows.values()), "COMPONENT_ADDITIVE_CONTEXT_OR_SCOPE_MISMATCH")
        # Explicit human sum rule + checked source boundaries; no new signature.
        legal = _legal_extrema(instance, rows, qualification, domain)
        events = _shared_costs(instance, mode=mode, context=context, qualification=qualification) if domain == "ECO" else []
        for event in events:
            _need(all(event[name].get("unit") == first["unit"] and
                      event[name].get("study_period_years") == first["study_period_years"] and
                      event[name].get("service_boundary_binding") == first["service_boundary_binding"]
                      for name in ("actual", "lower", "upper")), "SHARED_SERVICE_COST_BOUNDARY_MISMATCH")
        totals = {name + "_lexeme": _sum([r[name + "_lexeme"] for r in rows.values()] +
                  [e[name]["value_lexeme"] for e in events]) for name in ("actual", "lower", "upper")}
        _need(_number(totals["lower_lexeme"]) <= _number(totals["actual_lexeme"]) <=
              _number(totals["upper_lexeme"]), "COMPONENT_ACTUAL_OUTSIDE_LEGAL_BOUNDS")
        result = {"status": "available", "actual_status": "available", "range_status": "available", **totals,
                **_position(totals["actual_lexeme"], totals["lower_lexeme"], totals["upper_lexeme"]),
                "unit": unit, "study_period_years": first["study_period_years"],
                "module_scope": copy.deepcopy(first["module_scope"]), "context_binding": copy.deepcopy(context),
                "result_refs": [ref for r in rows.values() for ref in r["result_refs"]] +
                    [e[n]["result_ref"] for e in events for n in ("actual", "lower", "upper")],
                "reason_codes": [], "combination_binding": legal,
                "bound_kind": "sum_of_per_slot_extrema_envelope", "attainability_not_claimed": True,
                "comparison_ceiling": "Mathematical display envelope only; no new LCIA equivalence, functional comparability or buildability approval.",
                "input_assessment_contexts": {sid: copy.deepcopy(r["context_binding"]) for sid, r in rows.items()},
                "replacement_schedule_refs": {sid: copy.deepcopy(r.get("replacement_schedule_ref")) for sid, r in rows.items()},
                "shared_event_count": len(events), "shared_event_refs": [
                    {"event_scope_id": e["event_scope_id"], "event_id": e["event_id"],
                     "service_type": e["service_type"]} for e in events],
                "module_D": {"status": "reported_separately_at_source_grain",
                    "slot_modules": {sid: r.get("module_D") for sid, r in rows.items()}},
                "module_D_netted": False, "partial_sum_performed": False,
                "scope": "display_sum_of_original_owner_values_not_new_component_assessment",
                "scientific_result_issued": False}
        if legal["current_constraint_status"] == "fail":
            result.update(status="invalid_current", actual_status="invalid", actual_lexeme=None,
                          color=GREY, marker=None, reason_codes=["CURRENT_COMBINATION_KNOWN_HARD_CONSTRAINT_FAIL"])
        return result
    except (ValueError, TypeError, KeyError) as error:
        result = _unavailable([str(error)], unit, context)
        result.update(partial_sum_performed=False, shared_event_count=None)
        return result


def _social(slot, *, mode, qualification):
    source = slot.get("social_source_binding") or {}
    fields = source.get("fields")
    reason = "SAME_MODE_RELEVANT_SOC_SOURCE_FIELDS_UNAVAILABLE"
    if source.get("mode_id") != mode:
        reason = "CROSS_MODE_SOC_SOURCE_REFUSED"
    elif source.get("status") == "available" and type(fields) is list and fields:
        valid = all(type(row) is dict and row.get("facet") in ("social", "physical") and
                    row.get("field_id") and row.get("relevance_ref") and
                    row.get("permitted_use_refs") and
                    _known_ref(row.get("source_ref"), qualification, "source_refs") and
                    "ENV_result" not in row and "social_score" not in row for row in fields)
        if valid:
            return {"status": "source_fields_observed", "fields": copy.deepcopy(fields),
                    "diagnostics": None, "diagnostics_status": "not_assessed_by_projection",
                    "aggregate_score": None, "objective_created": False, "reason_codes": []}
        reason = "SOC_FIELD_PROVENANCE_RELEVANCE_OR_PERMITTED_USE_MISSING"
    return {"status": "unavailable", "fields": [], "diagnostics": None,
            "aggregate_score": None, "objective_created": False, "reason_codes": [reason]}


def _complete_metric(instance, domain, *, option_type, context, qualification):
    """Component Mode uses whole-option owner values, never material slot sums."""
    current = (instance.get("complete_option_results") or {}).get(domain) or {}
    actual = None
    try:
        _valid_result(current, domain=domain, mode="component_mode", context=context, qualification=qualification)
        _need(instance.get("option_type_id") == current.get("option_type_id") == option_type,
              "EXACT_COMPLETE_COMPONENT_OPTION_TYPE_REQUIRED")
        selected = _option_key(instance.get("option_identity"))
        _need(current.get("option_identity") == instance.get("option_identity"), "CURRENT_COMPLETE_OPTION_RESULT_MISMATCH")
        _need(_known_ref(current.get("complete_option_applicability_ref"), qualification,
                         "complete_option_applicability_refs"), "QUALIFIED_COMPLETE_OPTION_USE_REQUIRED")
        actual = current
        pool = current.get("candidate_pool") or {}
        _need(pool.get("status") == "complete_verified_pool" and
              _known_ref(pool.get("pool_ref"), qualification, "pool_refs"), "COMPLETE_APPLICABLE_POOL_REQUIRED")
        candidates = current.get("candidate_values")
        _need(type(candidates) is list and candidates, "COMPLETE_OPTION_CANDIDATE_VALUES_REQUIRED")
        keyed = {}
        for row in candidates:
            candidate_context = row.get("context_binding")
            _need(_same_project_boundary(candidate_context, context), "CANDIDATE_PROJECT_BOUNDARY_MISMATCH")
            _valid_result(row, domain=domain, mode="component_mode", context=candidate_context,
                          qualification=qualification)
            _need(row.get("option_type_id") == option_type and
                  _known_ref(row.get("complete_option_applicability_ref"), qualification,
                             "complete_option_applicability_refs"), "QUALIFIED_COMPLETE_OPTION_USE_REQUIRED")
            _need(all(row.get(k) == current.get(k) for k in
                ("unit", "study_period_years", "module_scope", "method_binding", "service_boundary_binding")),
                "COMPLETE_OPTION_SCOPE_MISMATCH")
            if domain == "ECO":
                _need(row.get("cost_scope") == "complete_option_includes_shared_services_once" and
                      _known_ref(row.get("service_boundary_binding"), qualification, "service_boundary_refs"),
                      "COMPLETE_OPTION_SHARED_COST_BOUNDARY_REQUIRED")
            key = _option_key(row.get("option_identity"))
            _need(key not in keyed, "DUPLICATE_COMPLETE_OPTION_VERSION")
            keyed[key] = row
        _need(set(keyed) == set(pool.get("option_keys", [])) and len(keyed) == len(pool.get("option_keys", [])),
              "COMPLETE_POOL_EXACT_OPTION_MEMBERSHIP_REQUIRED")
        _need(selected in keyed and keyed[selected]["result_ref"] == current["result_ref"] and
              keyed[selected]["value_lexeme"] == current["value_lexeme"], "ACTUAL_NOT_EXACT_POOL_MEMBER")
        lower = min((row["value_lexeme"] for row in keyed.values()), key=_number)
        upper = max((row["value_lexeme"] for row in keyed.values()), key=_number)
        return {"status": "available", "actual_status": "available", "range_status": "available",
            "actual_lexeme": current["value_lexeme"], "lower_lexeme": lower, "upper_lexeme": upper,
            **_position(current["value_lexeme"], lower, upper), "unit": current["unit"],
            "context_binding": copy.deepcopy(context), "module_scope": copy.deepcopy(current["module_scope"]),
            "study_period_years": current["study_period_years"], "result_refs": [r["result_ref"] for r in keyed.values()],
            "current_result_ref": copy.deepcopy(current["result_ref"]), "reason_codes": [],
            "candidate_assessment_contexts": {k: copy.deepcopy(v["context_binding"]) for k, v in keyed.items()},
            "comparison_ceiling": "Exact qualified whole-option source-value display pool; no new method or functional comparability approval.",
            "bound_kind": "whole_complete_option_owner_pool", "material_slot_sum_performed": False,
            "module_D": copy.deepcopy(current.get("module_D")) or {"status": "unknown"},
            "module_D_netted": False, "scientific_result_issued": False}
    except (ValueError, TypeError, KeyError) as error:
        result = _unavailable([str(error)], current.get("unit"), context)
        if actual is not None:
            result.update(status="actual_only", actual_status="available", actual_lexeme=actual["value_lexeme"],
                result_refs=[copy.deepcopy(actual["result_ref"])], current_result_ref=copy.deepcopy(actual["result_ref"]))
        return result


def _project(*, observation, catalogue, qualification, fixture):
    _need(type(observation) is dict and observation.get("schema_version") == OBSERVATION_SCHEMA,
          "EXACT_OWNER_OBSERVATION_SCHEMA_REQUIRED")
    mode, context = observation.get("mode_id"), observation.get("context_binding")
    _need(mode in ("material_mode", "component_mode"), "EXACT_MODE_REQUIRED")
    _need(type(qualification) is dict and qualification.get("fixture_only", False) is fixture,
          "SEPARATE_FIXTURE_ENTRY_REQUIRED")
    _need(observation.get("fixture_only", False) is fixture, "FIXTURE_OBSERVATION_MODE_MISMATCH")
    _need(catalogue == retained_catalogue(), "EXACT_RETAINED_TAXONOMY_REQUIRED")
    instances = observation.get("component_instances")
    _need(type(instances) is list, "EXPLICIT_COMPONENT_INSTANCES_REQUIRED")
    seen, out = set(), []
    by_component = {c: [r["slot_id"] for r in catalogue["material_slots"]
                       if r["main_component_id"] == c] for c in catalogue["main_components"]}
    for instance in instances:
        kind = instance.get("component_id")
        _need(kind in by_component, "UNREGISTERED_COMPONENT_CLASS")
        identity = instance.get("identity_binding") or {}
        instance_context = instance.get("context_binding") or context
        key = (instance.get("group_id"), instance.get("instance_id"), identity.get("document_id"),
               identity.get("element_unique_id"), identity.get("design_option_id"),
               identity.get("design_variant_id"), identity.get("version_id"))
        _need(key not in seen, "DUPLICATE_COMPONENT_INSTANCE_IDENTITY")
        seen.add(key)
        native_identity = all(type(value) is str and value for value in key[1:4])
        group_or_observed_scope = (type(key[0]) is str and bool(key[0])) or (
            observation.get("workflow_path") in ("Path_A", "path_a", "path_a_quick_feedback") and
            any(type(instance.get(k)) is str and instance[k] for k in
                ("observed_component_scope_id", "component_instance_scope_id")))
        identity_ok = native_identity and group_or_observed_scope
        rows = instance.get("slot_results") or []
        _need(type(rows) is list, "SLOT_RESULTS_LIST_REQUIRED")
        ids = [r.get("slot_id") for r in rows]
        _need(len(ids) == len(set(ids)), "DUPLICATE_CANONICAL_SLOT_WITHIN_INSTANCE")
        if mode == "material_mode":
            _need(all(sid in by_component[kind] for sid in ids), "SLOT_COMPONENT_CATALOGUE_MISMATCH")
        else:
            _need(not rows, "COMPONENT_MODE_MATERIAL_SLOT_RESULTS_REFUSED")
        projected = []
        for row in rows:
            thickness = _thickness(row)
            slot_context = row.get("context_binding") or instance_context
            metrics = {domain: (_slot_metric(row, domain, mode=mode, context=slot_context,
                qualification=qualification, thickness=thickness) if identity_ok and mode == "material_mode"
                else _unavailable(["EXACT_INSTANCE_IDENTITY_OR_MATERIAL_MODE_REQUIRED"], context=slot_context))
                for domain in OWNERS}
            projected.append({"slot_id": row.get("slot_id"), "slot_instance_id": row.get("slot_instance_id"),
                "option_identity": copy.deepcopy(row.get("option_identity")),
                "quantity_binding": copy.deepcopy(row.get("quantity_binding")),
                "source_refs": copy.deepcopy(row.get("source_refs", [])), "metrics": metrics,
                "SOC": _social(row, mode=mode, qualification=qualification),
                "shared_schedule_status": "matching_owner_schedule_refs" if
                    metrics["ENV"].get("replacement_schedule_ref") and metrics["ENV"].get("replacement_schedule_ref") ==
                    metrics["ECO"].get("replacement_schedule_ref") else "unavailable_or_mismatched",
                "constraint_inputs": copy.deepcopy(thickness.get("constraint_decision")),
                "data_quality_inputs": copy.deepcopy(thickness.get("data_quality"))})
        declared = instance.get("slot_declarations") or []
        declaration_ids = [r.get("slot_id") for r in declared]
        closure = (mode == "material_mode" and set(declaration_ids) == set(by_component[kind]) and
                   len(declaration_ids) == len(by_component[kind]) and all(
                   r.get("state") in ("used", "explicitly_absent") for r in declared) and
                   _known_ref(instance.get("slot_declaration_ref"), qualification, "slot_declaration_refs"))
        required = [r["slot_id"] for r in declared if r.get("state") == "used"]
        totals = {domain: (_component_metric(instance, projected, domain, required, mode=mode,
                    context=instance_context, qualification=qualification) if identity_ok and closure and required else
                    _unavailable(["EXACT_SLOT_USAGE_DECLARATION_OR_IDENTITY_MISSING"], context=instance_context))
                  for domain in OWNERS}
        if mode == "component_mode":
            # Complete options are their own owners; no material-slot reconstruction.
            option_type = next(r["option_type_id"] for r in catalogue["complete_options"] if r["main_component_id"] == kind)
            totals = {domain: (_complete_metric(instance, domain, option_type=option_type, context=instance_context,
                      qualification=qualification) if identity_ok else
                      _unavailable(["EXACT_INSTANCE_IDENTITY_REQUIRED"], context=instance_context)) for domain in OWNERS}
        if _current_hard_failure(instance, qualification):
            for metric in totals.values():
                metric.update(status="invalid_current", actual_status="invalid", actual_lexeme=None,
                              color=GREY, marker=None)
                metric["reason_codes"] = list(dict.fromkeys(metric["reason_codes"] +
                    ["CURRENT_COMBINATION_KNOWN_HARD_CONSTRAINT_FAIL"]))
        out.append({"component_id": kind, "group_id": instance.get("group_id"),
                    "instance_id": instance.get("instance_id"),
                    "identity_binding": {k: copy.deepcopy(identity.get(k)) for k in IDENTITY_KEYS},
                    "observed_component_scope_id": instance.get("observed_component_scope_id"),
                    "component_instance_scope_id": instance.get("component_instance_scope_id"),
                    "geometry": copy.deepcopy(instance.get("geometry")),
                    "context_binding": copy.deepcopy(instance_context),
                    "group_status": instance.get("group_status"),
                    "canonical_slot_count": len(by_component[kind]) if mode == "material_mode" else None,
                    "observed_slot_count": len(rows), "slots": projected, "component_metrics": totals,
                    "constraint_inputs": {"owner_constraint_result": copy.deepcopy(instance.get("constraint_result")),
                        "known_qualified_current_hard_failure": _current_hard_failure(instance, qualification),
                        "combination_binding": copy.deepcopy(instance.get("combination_binding"))},
                    "data_quality_inputs": copy.deepcopy(instance.get("data_quality_inputs")),
                    "identity_status": "bound" if identity_ok else "unavailable",
                    "slot_usage_status": "declared" if closure else "unavailable"})
    return {"schema_version": SCHEMA, "mode_id": mode, "workflow_path": observation.get("workflow_path"),
            "context_binding": copy.deepcopy(context), "catalogue": copy.deepcopy(catalogue),
            "component_instances": out, "fixture_only": fixture, "scientific_ready": False,
            "current_activation_created": False, "qualification_created": False,
            "qualification_source": "verified_bridge_read_dependencies_not_self_authenticating_DTO",
            "coverage": {c: {"observed_instance_count": sum(i["component_id"] == c for i in out),
                         "canonical_slot_ids": by_component[c]} for c in by_component},
            "effects": copy.deepcopy(NO_EFFECTS), "claim_ceiling":
            "Read-only exact-instance display arithmetic only; no new assessment, admission, search, ranking or selection."}


def project_assessment_bounds(*, observation, catalogue=None, qualification=None):
    return _project(observation=observation, catalogue=catalogue or retained_catalogue(),
                    qualification=qualification or {}, fixture=False)


def project_assessment_bounds_fixture(*, observation, catalogue=None, qualification=None):
    _need((qualification or {}).get("fixture_only") is True, "EXPLICIT_SYNTHETIC_QUALIFICATION_REQUIRED")
    return _project(observation=observation, catalogue=catalogue or retained_catalogue(),
                    qualification=qualification, fixture=True)


def prepare_optimization_interface(*, observation, qualification=None):
    """Expose existing two objective refs; never normalize or execute search."""
    qualification = qualification or {}
    context, mode = observation.get("context_binding"), observation.get("mode_id")
    objectives, reasons = {}, []
    for domain, name in OBJECTIVES.items():
        row = (observation.get("candidate_objectives") or {}).get(domain) or {}
        try:
            _valid_result(row, domain=domain, mode=mode, context=context, qualification=qualification)
            _need(row.get("objective_name") == name and row.get("unit") ==
                  ("kgCO2eq/m2" if domain == "ENV" else "EUR/m2"), "EXACT_OWNING_OBJECTIVE_REQUIRED")
            _need(row.get("assessment_grain") == "candidate_total", "CANDIDATE_TOTAL_OBJECTIVE_ONLY")
            if domain == "ECO":
                _need(row.get("cost_scope") == "scoped_lcc_without_repair",
                      "DECLARED_SCOPED_LIFECYCLE_COST_REQUIRED_INITIAL_COST_IS_NOT_LCC")
            else:
                _need(row.get("module_D_netted") is False, "MODULE_D_MUST_REMAIN_SEPARATE_FROM_OBJECTIVE")
            denominator = row.get("denominator_binding")
            _need(type(denominator) is dict and _known_ref(denominator, qualification, "denominator_refs"),
                  "EXACT_REVIEWED_DENOMINATOR_REQUIRED")
            objectives[domain] = copy.deepcopy(row)
        except (ValueError, TypeError) as error:
            reasons.append(domain + ":" + str(error))
    if len(objectives) == 2:
        if _number(objectives["ENV"]["study_period_years"]) != _number(objectives["ECO"]["study_period_years"]):
            reasons.append("SHARED_DECLARED_STUDY_PERIOD_REQUIRED")
        if objectives["ENV"].get("replacement_schedule_ref") != objectives["ECO"].get("replacement_schedule_ref") or not objectives["ENV"].get("replacement_schedule_ref"):
            reasons.append("SHARED_ENV_ECO_REPLACEMENT_SCHEDULE_REQUIRED")
        if objectives["ENV"]["denominator_binding"] != objectives["ECO"]["denominator_binding"]:
            reasons.append("SHARED_REVIEWED_DENOMINATOR_REQUIRED")
    if qualification.get("fixture_only"):
        reasons.append("SYNTHETIC_OBJECTIVES_NONADMISSIBLE")
    return {"schema_version": "mas-two-objective-input-view/0.1-source-candidate",
            "status": "ready_for_owning_admission_check" if len(objectives) == 2 and not reasons else "unavailable",
            "targets": [{"owner_id": OWNERS[d], "objective_name": n, "direction": "minimize"}
                        for d, n in OBJECTIVES.items()],
            "owner_objectives": objectives if not reasons else {}, "reason_codes": reasons,
            "SOC_is_objective": False, "formal_search_enabled": False, "population": [], "pareto": [],
            "admission_created": False, "selection_created": False, "effects": copy.deepcopy(NO_EFFECTS)}


def quantity_chain_fixture(*, fixture_class, native_quantity, source_factor, reference_flow,
                           route, thickness_m=None, reference_thickness_m=None, density_kg_m3=None):
    """Synthetic dimensional arithmetic only; real quantities stay with owners."""
    _need(fixture_class == "VERIFY_SYNTHETIC", "FIXTURE_ONLY_QUANTITY_CHAIN")
    q, factor, ref = _number(native_quantity["value"]), _number(source_factor["value"]), _number(reference_flow["value"])
    _need(q >= 0 and ref > 0 and native_quantity.get("basis") == "source_native" and
          source_factor.get("basis") == "source_native", "NATIVE_QUANTITY_AND_RAW_FACTOR_REQUIRED")
    steps = ["native_quantity"]
    unit = native_quantity["unit"]
    if route == "area_reference_thickness_to_volume":
        _need(unit == "m2" and reference_flow["unit"] == "m2", "AREA_NATIVE_ROUTE_REQUIRED")
        t, source_t = _number(thickness_m), _number(reference_thickness_m)
        _need(t > 0 and source_t > 0 and density_kg_m3 is None, "REFERENCE_THICKNESS_REQUIRED")
        declared = q * t / source_t
        steps += ["current_thickness_once", "source_reference_thickness_divisor_once"]
    elif route == "native_to_reference_flow":
        declared = q
        if unit == "m2" and reference_flow["unit"] in ("m3", "kg"):
            t = _number(thickness_m)
            _need(t > 0, "REVIEWED_THICKNESS_REQUIRED")
            declared *= t
            unit = "m3"
            steps.append("current_thickness_once")
        else:
            _need(thickness_m is None, "THICKNESS_WOULD_BE_APPLIED_TWICE")
        if unit == "m3" and reference_flow["unit"] == "kg":
            density = _number(density_kg_m3)
            _need(density > 0, "REVIEWED_DENSITY_REQUIRED")
            declared *= density
            unit = "kg"
            steps.append("density_once")
        else:
            _need(density_kg_m3 is None, "DENSITY_WOULD_BE_APPLIED_TWICE")
        _need(unit == reference_flow["unit"], "REFERENCE_FLOW_UNIT_MISMATCH")
    else:
        raise ValueError("EXPLICIT_REVIEWED_ROUTE_REQUIRED")
    impact = declared / ref * factor
    return {"fixture_class": fixture_class, "declared_quantity_lexeme": _text(declared),
            "impact_lexeme": _text(impact), "steps": steps + ["divide_reference_flow_once", "multiply_raw_factor_once"],
            "formal_consumption_allowed": False, "scientific_result_issued": False}
