"""Thickness-only prerequisite at the owning ENV preparation/dispatch seam.

The original admission alone supplies member inputs. No resolver, new delivery
field, source scan, arbitrary file or public caller parameter is introduced.
Missing owner semantics stay pending. A quote never limits independent ENV.
"""
from __future__ import annotations

import copy

from thickness_applicability import evaluate_thickness_applicability
from eco_functional_quantities import _validate_native_quantity
from new_model_eco_execution_r1.applicability import THICKNESS_SCOPE_MEMBERS

from .inputs import need


def evaluate_candidate_thickness(*, candidate, owner_inputs_by_member):
    need(type(owner_inputs_by_member) is dict, "THICKNESS_HELD_OWNER_INPUT_MAP_REQUIRED")
    if candidate["member_record_id"] not in THICKNESS_SCOPE_MEMBERS:
        # This Root supplement names INSL only. Existing owner gates continue
        # for other members; no unlimited-thickness statement is manufactured.
        return None
    width = candidate["native_layer_width"]
    _validate_native_quantity(width, "m")
    inputs = owner_inputs_by_member.get(candidate["member_record_id"], {})
    need(type(inputs) is dict and set(inputs) <= {
        "material_specification", "environmental_applicability", "installed_cost_applicability"},
        "THICKNESS_CLOSED_OWNER_INPUT_DOMAINS_REQUIRED")
    return evaluate_thickness_applicability(current_thickness_m_lexeme=width["si"]["lexeme"],
        material_specification=inputs.get("material_specification"),
        environmental_applicability=inputs.get("environmental_applicability"),
        installed_cost_applicability=inputs.get("installed_cost_applicability"))


def env_thickness_refusal(decision):
    if decision is None:
        return None  # Outside this supplement; existing owning gates remain.
    if decision["eligibility"]["independent_env_eligible"] is True:
        return None
    material, environmental = decision["material_specification"], decision["environmental"]
    if material["status"] == "mismatch":
        reason = "CURRENT_DESIGN_ENV_MATERIAL_SPECIFICATION_THICKNESS_MISMATCH"
    elif environmental["status"] == "mismatch":
        reason = "CURRENT_DESIGN_ENV_SOURCE_APPLICATION_THICKNESS_MISMATCH"
    else:
        reason = "CURRENT_DESIGN_ENV_THICKNESS_APPLICABILITY_PENDING"
    return {"reason": reason, "thickness_applicability": copy.deepcopy(decision),
        "owning_start_invoked": False, "ENV_called": False, "ECO_called": False,
        "Store_called": False, "Store_written": False, "Host_called": False,
        "candidate_admission_created": False, "scientific_qualification_created": False}


def apply_preparation_thickness(*, request_row, candidate, owner_inputs_by_member):
    decision = evaluate_candidate_thickness(candidate=candidate, owner_inputs_by_member=owner_inputs_by_member)
    request_row["thickness_assessment_status"] = "assessed" if decision is not None else "not_assessed_here"
    request_row["material_thickness_applicability"] = decision
    request_row["thickness_refusal"] = env_thickness_refusal(decision)
    request_row["executable_after_exact_owner_admission"] = (
        request_row["Source62_preparation_passed"] is True and request_row["thickness_refusal"] is None)
    return request_row


def current_design_thickness_refusal(*, prepared, requests, owner_inputs_by_member, dimension_inputs_by_member=None):
    """Reject this wall before any member admission, archive or ENV dispatch."""
    if dimension_inputs_by_member is not None:
        from .dimension_binding import current_dimension_refusal
        physical = current_dimension_refusal(prepared, requests, dimension_inputs_by_member)
        if physical is not None:
            return physical
    selected = [row for row in prepared["selected_slots"] if row["role"] == "INSL"]
    need(len(selected) == 1, "THICKNESS_EXACT_REQUIRED_CURRENT_INSL_SLOT_REQUIRED")
    slot = selected[0]
    current = [row for row in requests["requests"] if row["member_record_id"] == slot["member_record_id"]
        and row["normalized_candidate"].get("is_current_member") is True
        and row["normalized_candidate"].get("slot") == "INSL"]
    if len(current) != 1:
        refusal = {"reason": "CURRENT_DESIGN_ENV_REQUIRED_CURRENT_INSL_BINDING_MISSING",
            "owning_start_invoked": False, "ENV_called": False, "ECO_called": False,
            "Store_called": False, "Store_written": False, "Host_called": False,
            "candidate_admission_created": False, "scientific_qualification_created": False}
    else:
        candidate = current[0]["normalized_candidate"]
        need(candidate["instance_identity"]["slot_instance_id"] == slot["slot_instance_id"],
             "THICKNESS_REQUIRED_CURRENT_INSL_INSTANCE_JOIN_CHANGED")
        refusal = env_thickness_refusal(evaluate_candidate_thickness(candidate=candidate,
            owner_inputs_by_member=owner_inputs_by_member))
        if refusal is None:
            return None
    return {**refusal, "wall_unique_id": prepared["native_binding"]["wall"]["unique_id"],
        "member_record_id": slot["member_record_id"], "role": "INSL", "dependent_scope": "current_wall",
        "capture_pin": copy.deepcopy(prepared["capture_pin"]),
        "preparation_sha256": prepared["preparation_sha256"], "ordinary_archive_file_writes": 0}
