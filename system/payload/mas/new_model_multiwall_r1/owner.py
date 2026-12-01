"""Private calls made by a fixed original owner after its own exact qualification.

These are not public normal-entry qualification APIs. Passing an object cannot
issue acceptance: the genuine loader and coordinator replay their current
owning contracts. No Store, connection, worker, or source authority is created.
"""
from __future__ import annotations

import copy

from .inputs import NO_EFFECTS, canonical, need, pin
from env_candidate_execution_seam.owner_source_successor_r2.adapter import api as original_api
from .thickness_binding import evaluate_candidate_thickness, env_thickness_refusal, current_design_thickness_refusal


def _dispatch_on_original_owner(*, existing_original_entry, normal_loader, admission, prepared, requests):
    """The real existing coordinator call point; no fake owner/result fallback."""
    need(prepared.get("fixture_only") is False, "NEW_MODEL_FIXTURE_DISPATCH_FORBIDDEN")
    original_api._borrow_original_entry(existing_original_entry, normal_loader)
    from .admission import NewModelAdmission
    from .coordinator import start_current_design_on_original_entry, read_current_design_on_original_entry
    need(type(admission) is NewModelAdmission, "FIXED_CURRENT_DESIGN_ADMISSION_REQUIRED")
    admission.assert_preparation(prepared, requests)
    need(requests["preparation_sha256"] == prepared["preparation_sha256"] and
         requests["current_design_id"] == prepared["current_design_id"], "OWNER_PREPARATION_IDENTITY_DRIFT")
    output, states = [], []
    whole_refusal = current_design_thickness_refusal(prepared=prepared, requests=requests,
        owner_inputs_by_member=admission.thickness_inputs_by_member, dimension_inputs_by_member=admission.dimension_inputs_by_member)
    # Whole-wall refusal remains typed metadata; every independent
    # member still needs the original per-member gates below. No subtotal is made.
    for row in requests["requests"]:
        candidate = row["normalized_candidate"]
        from .dimension_binding import evaluate_candidate_dimension, dimension_refusal
        physical = dimension_refusal(evaluate_candidate_dimension(candidate, admission.dimension_inputs_by_member))
        if physical is not None:
            states.append({"member_record_id": row["member_record_id"], "status": "unavailable",
                "candidate_excluded": True, **physical, "owning_start_invoked": False})
            continue
        # Re-evaluate on the held owner inputs. A caller cannot bypass the
        # shared gate by constructing a request with a ready-looking boolean.
        thickness = evaluate_candidate_thickness(candidate=candidate,
            owner_inputs_by_member=admission.thickness_inputs_by_member)
        refusal = env_thickness_refusal(thickness)
        if refusal is not None:
            states.append({"member_record_id": row["member_record_id"], "status": "unavailable", **refusal,
                           "owning_start_invoked": False})
            continue
        if row["Source62_preparation_passed"] is not True:
            states.append({"member_record_id": row["member_record_id"], "status": "unavailable",
                           "reason": row["Source62_refusal"], "owning_start_invoked": False})
            continue
        try:
            carrier = start_current_design_on_original_entry(entry=existing_original_entry,
                normal_loader=normal_loader, admission=admission, scientific_inputs=row["scientific_inputs"])
            if "result" not in carrier:
                states.append({"member_record_id": row["member_record_id"], "status": "pending",
                    "owner_state": carrier, "owning_start_invoked": True, "ENV_called": None, "Store_written": None})
                continue
            reference = {"preparation_id": "ENV_PREPARATION_" + row["request_sha256"],
                "input_sha256": row["request_sha256"], "result_id": carrier["result_id"],
                "result_sha256": carrier["result_sha256"],
                "ENV_result_sha256": carrier["result"]["facts"]["ENV_result_sha256"], "mode_id": "material_mode"}
            report = read_current_design_on_original_entry(entry=existing_original_entry,
                normal_loader=normal_loader, admission=admission, reference=reference, candidate=candidate)
            report["effects"].update(owning_start_invoked=True, ENV_called=None, Store_written=None)
        except (ValueError, RuntimeError, TypeError, KeyError) as error:
            # Do not report zero writes/math after invoking the genuine owner.
            states.append({"member_record_id": row["member_record_id"], "status": "unavailable",
                "reason": str(error), "owning_start_invoked": True, "ENV_called": None, "Store_written": None})
            continue
        states.append({"member_record_id": row["member_record_id"], "status": report["status"],
                       "effects": copy.deepcopy(report["effects"])})
        for value in report.get("results", []):
            output.append({**copy.deepcopy(value), "member_record_id": candidate["member_record_id"],
                "role": candidate["slot"], "slot_instance_id": candidate["instance_identity"]["slot_instance_id"],
                "is_current_member": candidate["is_current_member"], "capture_pin": copy.deepcopy(prepared["capture_pin"]),
                "snapshot_id": prepared["snapshot_id"], "project_context_id": prepared["project_context_id"],
                "read_admission": copy.deepcopy(report["read_admission"]),
                "original_result_reference": copy.deepcopy(value["reference"]),
                "original_result_pin": copy.deepcopy(report["original_result_pin"]), "new_result_is_old_result_relabelled": False})
    attempted = any(state.get("owning_start_invoked") is True or "effects" in state for state in states)
    return {"schema_version": "mas-current-design-owner-return/0.1-source", "operation": "calculate_current_design",
        "status": "owner_returned" if output else "unavailable", "mode_id": "material_mode", "path_id": "Path_A",
        "fixture_only": False, "current_design_id": prepared["current_design_id"],
        "preparation_sha256": prepared["preparation_sha256"], "capture_pin": copy.deepcopy(prepared["capture_pin"]),
        "snapshot_id": prepared["snapshot_id"], "project_context_id": prepared["project_context_id"],
        "scientific_component_association": copy.deepcopy(prepared["scientific_component_association"]),
        "owner_scope": copy.deepcopy(prepared["owner_scope"]), "results": output, "member_states": states,
        "current_design_refusal": whole_refusal,
        "selected_slots": copy.deepcopy(prepared["selected_slots"]), "snapshot_identity": copy.deepcopy(prepared["snapshot_identity"]),
        "project_context": copy.deepcopy(prepared["project_context"]),
        "shared_replacement_schedule": copy.deepcopy(prepared["shared_replacement_schedule"]),
        "base_binding": copy.deepcopy(prepared.get("base_binding")), "base_use_refs": copy.deepcopy(prepared.get("base_use_refs", [])),
        "comparison": copy.deepcopy(prepared["comparison"]),
        "scope_status": {"ENV": "owner_returned" if output else "unavailable",
            "ECO": {"status": "unavailable", "reason": "NEW_MODEL_ECO_PROJECT_USE_NOT_BOUND", "value_lexeme": None,
                    "maintenance": {"status": "unavailable", "excluded_from_core_objective": True}}},
        "effects": {**NO_EFFECTS, "ENV_called": None if attempted else False, "Store_called": attempted,
                    "Store_written": None if attempted else False, "original_owner_start_invoked": attempted},
        "Path_B_started": False, "old_B_freeze_unchanged": True, "scientific_qualification_created": False}



# Explicit B input/freezing algorithms are reused unchanged over the per-wall entry view.
from new_model_execution_candidate_r1.owner import explicit_b_request_source, _freeze_on_original_owner
