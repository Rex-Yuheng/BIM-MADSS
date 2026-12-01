"""Private calls made by a fixed original owner after its own exact qualification.

These are not public normal-entry qualification APIs. Passing an object cannot
issue acceptance: the genuine loader and coordinator replay their current
owning contracts. No Store, connection, worker, or source authority is created.
"""
from __future__ import annotations

import copy

from .inputs import NO_EFFECTS, canonical, need, pin
from env_candidate_execution_seam.owner_source_successor_r2.adapter import api as original_api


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
    for row in requests["requests"]:
        if row["Source62_preparation_passed"] is not True:
            states.append({"member_record_id": row["member_record_id"], "status": "unavailable",
                           "reason": row["Source62_refusal"], "owning_start_invoked": False})
            continue
        candidate = row["normalized_candidate"]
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
        "owner_scope": copy.deepcopy(prepared["owner_scope"]), "results": output, "member_states": states,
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


def explicit_b_request_source(*, request_id, prepared, current_result):
    """Construct an explicit B input command from this A result, without saving it."""
    need(type(request_id) is str and bool(request_id.strip()), "EXPLICIT_FREEZE_REQUEST_ID_REQUIRED")
    need(current_result["current_design_id"] == prepared["current_design_id"] and
         current_result["preparation_sha256"] == prepared["preparation_sha256"] and
         current_result["capture_pin"] == prepared["capture_pin"], "CURRENT_DESIGN_RESULT_INPUT_DRIFT")
    selected = {row["role"]: row for row in current_result["results"] if row.get("is_current_member") is True}
    need(set(selected) == {"CORE", "EXTF", "INSL", "INTF"} and all(
         row["status"] == "available" and row["read_admission"]["status"] == "current_accepted" for row in selected.values()),
         "EXACT_CURRENT_SELECTED_OWNER_RESULTS_REQUIRED_FOR_B_FREEZE")
    inputs = {**copy.deepcopy(prepared["owner_scope"]), "path_id": "Path_B",
        "schema_version": "mas-current-design-explicit-b-inputs/0.1-source",
        "current_design_id": prepared["current_design_id"], "preparation_sha256": prepared["preparation_sha256"],
        "snapshot": {"snapshot_id": prepared["snapshot_id"], "capture_pin": copy.deepcopy(prepared["capture_pin"])},
        "project_context_id": prepared["project_context_id"],
        "slots": [{**copy.deepcopy(binding), "original_current_result_reference": copy.deepcopy(selected[binding["role"]]["reference"]),
            "effective_parameters": {"native_area": copy.deepcopy(next(row["native_area"] for row in prepared["candidates"] if row["slot"] == binding["role"] and row["is_current_member"])),
                "native_volume": copy.deepcopy(next(row["native_quantity"] for row in prepared["candidates"] if row["slot"] == binding["role"] and row["is_current_member"])),
                "native_layer_width": copy.deepcopy(next(row["native_layer_width"] for row in prepared["candidates"] if row["slot"] == binding["role"] and row["is_current_member"]))},
            "selected_package": [{"member_record_id": row["member_record_id"], "source_ref": copy.deepcopy(row["source_ref"]),
                "context_sha256": row["context"]["context_sha256"], "object_sha256": row["input_object"]["object_sha256"]}
                for row in prepared["candidates"] if row["slot"] == binding["role"]]}
                  for binding in prepared["selected_slots"]],
        "shared_replacement_schedule": copy.deepcopy(prepared["shared_replacement_schedule"]),
        "scenario": {"study_period_years": 50, "project_context_id": prepared["project_context_id"]},
        "base_binding": copy.deepcopy(prepared.get("base_binding")), "base_use_refs": copy.deepcopy(prepared.get("base_use_refs", [])),
        "formal_search_runtime_enabled": False}
    return canonical({"schema_version": "mas-path-b-actual-input-freeze/1.0", "request_id": request_id, "actual_inputs": inputs})


def _freeze_on_original_owner(*, freeze_entry, request_id, prepared, current_result):
    """Call only the already-open original freeze extension, after fixed owner gates."""
    from path_b_start_freeze_r1.owner_store import LocalProjectPathBFreezeEntry
    need(type(freeze_entry) is LocalProjectPathBFreezeEntry, "GENUINE_ORIGINAL_PATH_B_EXTENSION_REQUIRED")
    need(prepared.get("fixture_only") is False, "NEW_MODEL_FIXTURE_FREEZE_FORBIDDEN")
    raw = explicit_b_request_source(request_id=request_id, prepared=prepared, current_result=current_result)
    saved = freeze_entry.accept_start(request_raw=raw)
    references = [row["reference"] for row in current_result["results"]]
    unique = {canonical(ref): ref for ref in references}
    attach = canonical({"schema_version": "mas-path-b-result-references/1.0", "request_id": request_id + ":references",
        "freeze_id": saved["freeze_id"], "input_sha256": saved["freeze_id"], "result_references": list(unique.values())})
    linked = freeze_entry.attach_result_references(request_raw=attach)
    reread = freeze_entry.read_freeze(freeze_id=saved["freeze_id"])
    def raw_view(value):
        return {key + "_utf8" if type(item) is bytes else key:
                item.decode("utf-8") if type(item) is bytes else copy.deepcopy(item)
                for key, item in value.items()}
    return {"status": "explicit_B_frozen", "freeze": raw_view(reread),
            "result_reference_attachment": raw_view(linked),
            "current_design_id": prepared["current_design_id"], "old_B_freeze_unchanged": True,
            "effects": {**NO_EFFECTS, "Store_called": True,
                "Store_written": saved["effects"]["Store_written"] or linked["effects"]["Store_written"],
                "Start_B_started": True}}
