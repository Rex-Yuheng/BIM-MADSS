"""Project only fresh accepted original-owner results, using existing display math."""
from __future__ import annotations

import copy

from component_display_ranges import aggregate_component_display_range
from component_heatmap import GREY
from env_candidate_ranges_r1.builder import _range
from .inputs import ROLES, need, pin, canonical


def project_owner_return(*, prepared, requests, owner_return):
    need(owner_return["current_design_id"] == prepared["current_design_id"] and
         owner_return["preparation_sha256"] == prepared["preparation_sha256"] and
         owner_return["capture_pin"] == prepared["capture_pin"] and
         owner_return["snapshot_id"] == prepared["snapshot_id"], "OWNER_RETURN_NEW_CAPTURE_JOIN_REQUIRED")
    expected = {row["member_record_id"]: row["normalized_candidate"] for row in requests["requests"]}
    accepted = {}
    for row in owner_return["results"]:
        ident = row["member_record_id"]
        need(ident in expected and ident not in accepted, "DUPLICATE_OR_UNEXPECTED_NEW_MODEL_RESULT")
        candidate = expected[ident]
        obj = candidate["input_object"]
        need(row["object_id"] == obj["object_id"] and row["object_sha256"] == obj["object_sha256"] and
             row["context_sha256"] == candidate["context"]["context_sha256"] and
             row["capture_pin"] == prepared["capture_pin"] and row["snapshot_id"] == prepared["snapshot_id"] and
             row["slot_instance_id"] == candidate["instance_identity"]["slot_instance_id"] and
             row["read_admission"]["status"] == "current_accepted" and row["owner_issued"] is True,
             "OLD_OR_UNQUALIFIED_RESULT_CANNOT_BE_NEW_MODEL_RESULT")
        need(row["quantity_basis"] == obj["quantity_basis"] and
             row["module_D"].get("included_in_cumulative") is False, "OWNER_RESULT_QUANTITY_OR_D_SCOPE_DRIFT")
        accepted[ident] = row
    rows, public = [], []
    for role in ROLES:
        members = [row for row in prepared["candidates"] if row["slot"] == role]
        current = next(row for row in members if row["is_current_member"])
        current_result = accepted.get(current["member_record_id"])
        complete = all(row["member_record_id"] in accepted and
                       accepted[row["member_record_id"]]["status"] == "available" for row in members)
        current_available = current_result is not None and current_result["status"] == "available"
        value = current_result["value_lexeme"] if current_available else None
        reference = copy.deepcopy(current_result["reference"]) if current_available else None
        candidate_range = {"status": "unavailable", "range": {"status": "unavailable", "low_lexeme": None,
            "high_lexeme": None, "midpoint_lexeme": None}, "reason": "COMPLETE_NEW_MODEL_SLOT_OWNER_RESULTS_REQUIRED"}
        if complete:
            range_value = _range(value, [accepted[row["member_record_id"]] for row in members])
            candidate_range = {"status": range_value["status"], "range": range_value, "reason": None}
        bounds = candidate_range["range"]
        row = {"role": role, "slot_instance_id": current["instance_identity"]["slot_instance_id"],
            "status": "accepted_original_result" if current_available else "unavailable",
            "value_lexeme": value, "unit": "kgCO2eq", "reference": reference,
            "context": copy.deepcopy(current["context"]), "module_scope": ["A1-A3", "B4", *current["input_object"]["selected_C_modules"]],
            "candidate_range": candidate_range}
        rows.append(row)
        member_refs = {item["member_record_id"]: copy.deepcopy(accepted[item["member_record_id"]]["reference"])
                       for item in members if item["member_record_id"] in accepted}
        public.append({**copy.deepcopy(row), "status": "eligible_complete" if complete else "unavailable",
            "V": value, "L": bounds.get("low_lexeme"), "H": bounds.get("high_lexeme"),
            "color": bounds.get("color", GREY), "range": copy.deepcopy(bounds), "marker": copy.deepcopy(bounds.get("marker")),
            "study_period_years": 50, "additive_scope": {"status": "complete" if complete else "unavailable",
                "basis": "same_new_capture_slot_native_volume_A1A3_B4_selected_C_excluding_D",
                "required_member_record_ids": [item["member_record_id"] for item in members],
                "snapshot_id": prepared["snapshot_id"], "Module_D_netted": False},
            "result_references": {"current": reference,
                "lower": [member_refs[key] for key in bounds.get("minimum_member_record_ids", [])],
                "upper": [member_refs[key] for key in bounds.get("maximum_member_record_ids", [])],
                "members": list(member_refs.values())}, "partial_sum_performed": False})
    component = aggregate_component_display_range(component_id="external_wall",
        component_instance_id=prepared["native_binding"]["wall"]["unique_id"],
        required_slot_ids=[row["slot_instance_id"] for row in rows], slot_rows=rows)
    component.update(value_lexeme=component["V"], study_period_years=50,
        additive_scope={"status": "complete" if component["status"] == "complete" else "unavailable",
            "basis": "complete_four_slot_new_capture_display_aggregate_A1A3_B4_selected_C_excluding_D",
            "required_slot_roles": list(ROLES), "snapshot_id": prepared["snapshot_id"], "Module_D_netted": False},
        result_references={key: {row["role"]: copy.deepcopy(row["result_references"][key]) for row in public}
                           for key in ("current", "lower", "upper")},
        feasible_optimum_claim=False, functional_comparability_admission=False,
        common_LCIA_equivalence_claim=False, snapshot_id=prepared["snapshot_id"])
    if component["status"] == "complete":
        mapped = _range(component["V"], [{"member_record_id": "DISPLAY_LOWER", "value_lexeme": component["L"]},
                                        {"member_record_id": "DISPLAY_UPPER", "value_lexeme": component["H"]}])
        component.update(range=mapped, marker=mapped["marker"])
        component["status"] = "eligible_complete"
    else:
        component.update(range={"status": "unavailable", "low_lexeme": component["L"], "high_lexeme": component["H"]}, marker=None)
    result = {**copy.deepcopy(owner_return), "candidate_ranges": {"slots": public, "component": component},
              "selected_slots": copy.deepcopy(prepared["selected_slots"])}
    comparison = result["comparison"]
    if all(comparison["checks"].values()) and component["status"] == "eligible_complete":
        from decimal import Decimal
        # Historical values are comparison targets only, after fresh acceptance.
        original = {"V": "994.385584163659", "L": "994.385584163659", "H": "1965.554429404658"}
        comparison.update(status="fresh_owner_results_compared_without_rounding",
            original_reference_values=original,
            fresh_owner_values={key: component[key] for key in ("V", "L", "H")},
            equal_without_rounding={key: Decimal(component[key]) == Decimal(original[key]) for key in original})
    return result
