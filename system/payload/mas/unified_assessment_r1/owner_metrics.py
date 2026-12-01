"""Existing exact Owner/native/result/range guards with the retired selector removed.

The original bridge still owns authentication. These pure guards do not accept
or issue source Use, a scientific result, admission or a Store operation.
"""
import copy
from material_dimension_identity_r1 import _metres, SCHEMA as DIMENSION_SCHEMA
from assessment_bounds_r1.assessment_bounds import (
    _need, _context, _ref, _known_ref, _number, _option_key, _same_project_boundary,
    _unavailable, _position, CONTEXT_KEYS, OWNERS, GREY,
)

def require_current_dimension(value, *, option_identity, slot_instance_id, actual_thickness_m):
    """Read projection guard. Existing result admission cannot override it."""
    if (type(value) is not dict or value.get("schema_version") != DIMENSION_SCHEMA
            or value.get("library_identity") != option_identity
            or value.get("slot_instance_id") != slot_instance_id
            or value.get("actual_thickness") != _metres({"value_lexeme": actual_thickness_m, "unit": "m"})
            or value.get("status") != "match" or value.get("dimension_eligible") is not True
            or value.get("result_binding_current") is not True):
        raise ValueError((value.get("reason_code") if type(value) is dict else None) or "CURRENT_MATERIAL_DIMENSION_BINDING_UNAVAILABLE")


def _valid_owner_result(row, *, domain, context, qualification):
    _need(type(row) is dict and row.get("status") == "available", "OWNER_RESULT_UNAVAILABLE")
    _need(row.get("owner_id") == OWNERS[domain], "RESULT_SEMANTIC_OWNER_MISMATCH")
    _need(_context(context, require_assessment=True) and row.get("context_binding") == context,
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


def slot_metric(slot, domain, *, context, qualification, thickness):
    owner = (slot.get("owner_results") or {}).get(domain) or {}
    unit = owner.get("unit")
    actual = None
    try:
        require_current_dimension(slot.get("material_dimension_identity"), option_identity=slot.get("option_identity"),
            slot_instance_id=slot.get("slot_instance_id"), actual_thickness_m=(slot.get("quantity_binding") or {}).get("thickness_m_lexeme"))
        current = _valid_owner_result(owner, domain=domain, context=context, qualification=qualification)
        _need(type(slot.get("slot_instance_id")) is str and slot["slot_instance_id"], "EXACT_SLOT_INSTANCE_IDENTITY_REQUIRED")
        current_key = _option_key(slot.get("option_identity"))
        _need(current.get("option_identity") == slot.get("option_identity"), "CURRENT_MATERIAL_RESULT_MISMATCH")
        relevant = "environmental" if domain == "ENV" else "installed_cost"
        _need(thickness.get("material_specification", {}).get("status") != "mismatch" and
              thickness.get(relevant, {}).get("status") != "mismatch", "SOURCE_THICKNESS_USE_NOT_ELIGIBLE")
        eligible = thickness.get("eligibility", {}).get(
              "independent_env_eligible" if domain == "ENV" else "installed_cost_eligible") is True
        accepted_existing_use = current.get("owner_read_admission", {}).get("status") == "current_accepted"
        _need(eligible or accepted_existing_use, "SOURCE_THICKNESS_USE_NOT_ELIGIBLE")
        if domain == "ECO":
            _need(current.get("cost_scope") == "scoped_lcc_without_repair" and
                  current.get("value_basis") == "present_value" and current.get("study_period_years") == "50" and
                  current.get("lifecycle_coverage_status") == "complete_exact_attributed_lifecycle" and
                  current.get("shared_service_event_ids") == [], "SHARED_COST_INSIDE_SLOT_REFUSED")
            _need(type(current.get("service_boundary_binding")) is dict and
                  _known_ref(current["service_boundary_binding"], qualification, "service_boundary_refs"),
                  "QUALIFIED_IDENTICAL_COST_SERVICE_BOUNDARY_REQUIRED")
        actual = current
        if domain == "ECO":
            return {"status":"available", "actual_status":"available", "actual_lexeme":current["value_lexeme"],
                "unit":unit, "reason_codes":[], "context_binding":copy.deepcopy(context),
                "module_scope":copy.deepcopy(current["module_scope"]), "method_binding":copy.deepcopy(current.get("method_binding")),
                "study_period_years":current["study_period_years"], "cost_scope":current["cost_scope"],
                "service_boundary_binding":copy.deepcopy(current["service_boundary_binding"]),
                "result_refs":[copy.deepcopy(current["result_ref"])], "current_result_ref":copy.deepcopy(current["result_ref"])}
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
            item = _valid_owner_result(candidate, domain=domain, context=candidate_context,
                                 qualification=qualification)
            key = _option_key(item.get("option_identity"))
            _need(key not in keyed, "DUPLICATE_CANDIDATE_OPTION_VERSION")
            _need(all(item.get(k) == current.get(k) for k in
                      ("unit", "study_period_years", "module_scope", "method_binding",
                       "service_boundary_binding")), "CANDIDATE_SCOPE_OR_SERVICE_BOUNDARY_MISMATCH")
            _need(item.get("thickness_eligible") is True, "CANDIDATE_THICKNESS_USE_NOT_ELIGIBLE")
            keyed[key] = item
        _need(set(keyed) == set(pool.get("option_keys", [])) and len(pool.get("option_keys", [])) == len(keyed),
              "COMPLETE_POOL_EXACT_OPTION_MEMBERSHIP_REQUIRED")
        _need(current_key in keyed and keyed[current_key]["result_ref"] == current["result_ref"] and
              keyed[current_key]["value_lexeme"] == current["value_lexeme"], "ACTUAL_NOT_EXACT_POOL_MEMBER")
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
