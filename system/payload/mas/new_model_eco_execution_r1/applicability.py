"""Read-only thickness projections over already admitted owner operands.

This adapter opens no file, owner, Host or Store. Its inputs come from held
admission metadata and the current immutable native capture. It never reads a
price value, rescales a quote, calculates ENV/ECO, or qualifies a candidate.
"""
from __future__ import annotations

import copy

from thickness_applicability import evaluate_thickness_applicability

from .inputs import ROLES, _hash_preparation, _quantities, document, need, pin

SCHEMA = "mas-current-design-thickness-applicability/0.1-source"
THICKNESS_SCOPE_MEMBERS = tuple("M-EW-INSL-%03d" % number for number in range(1, 5))
THICKNESS_RULE = "col-selected-material-application-thickness/1.0"
ELIGIBILITY = ("independent_env_eligible", "installed_cost_eligible",
               "joint_env_eco_eligible", "optimization_thickness_eligible")
READ_EFFECTS = {"read_only": True, "request_triggers_owner_read": False,
    "ECO_called": False, "ENV_called": False, "Store_called": False,
    "Store_written": False, "Host_called": False, "LLM_called": False,
    "Start_B_started": False}


def source_reference(source_ref, pointer):
    """Change locator grammar only, retaining the original byte identity."""
    need(type(source_ref) is dict and set(source_ref) == {"relative_path", "bytes", "sha256"},
         "THICKNESS_EXACT_ADMITTED_SOURCE_REF_REQUIRED")
    return {"file": {"path": source_ref["relative_path"],
        "bytes": source_ref["bytes"], "sha256": source_ref["sha256"]},
        "json_pointer": pointer}


def installed_scope_input(*, rule, source_ref):
    """Only a previously matched source scope supplies these quote bounds."""
    minimum, maximum = rule["minimum_m_lexeme"], rule["maximum_m_lexeme"]
    refs = [source_reference(source_ref, rule["source_pointer"])]
    result = {"kind": "fixed" if minimum == maximum else "range", "unit": "m",
        "source_refs": refs, "price_rule": {"kind": "use_original_quote",
            "source_refs": copy.deepcopy(refs)}}
    if minimum == maximum:
        result["fixed_m_lexeme"] = minimum
    else:
        result.update(minimum_m_lexeme=minimum, maximum_m_lexeme=maximum)
    return result


def evaluate_member(*, native, owner_inputs=None, installed_cost_input=None):
    """One shared deterministic gate for preparation and both owner entries."""
    inputs = {} if owner_inputs is None else owner_inputs
    need(type(inputs) is dict and set(inputs) <= {
        "material_specification", "environmental_applicability", "installed_cost_applicability"},
        "THICKNESS_CLOSED_OWNER_INPUT_DOMAINS_REQUIRED")
    return evaluate_thickness_applicability(
        current_thickness_m_lexeme=native["thickness"]["value_lexeme"],
        material_specification=inputs.get("material_specification"),
        environmental_applicability=inputs.get("environmental_applicability"),
        installed_cost_applicability=(installed_cost_input if installed_cost_input is not None else
            inputs.get("installed_cost_applicability")))


def source_mismatch(decision, domains):
    """Missing evidence is distinct from an explicit technical contradiction."""
    return any(decision[name]["status"] == "mismatch" for name in domains)


def _reason_codes(slots, field):
    codes = []
    for row in slots:
        if row["assessment_status"] != "assessed":
            continue
        value = row["decision"].get(field, {})
        for code in value.get("reason_codes", []):
            if code not in codes:
                codes.append(code)
    return codes


def project_current_design_thickness_applicability(*, capture_raw, prepared,
        current_design_result_sha256, owner_inputs_by_member, installed_inputs_by_member):
    """No new state is inserted into the hashed preparation or original result."""
    need(type(owner_inputs_by_member) is dict and type(installed_inputs_by_member) is dict,
         "THICKNESS_HELD_OWNER_INPUT_MAP_REQUIRED")
    need(pin(capture_raw) == prepared["capture_pin"], "THICKNESS_CURRENT_CAPTURE_HASH_CHANGED")
    _hash_preparation(prepared)
    rows = _quantities(document(capture_raw), prepared)
    slots = []
    for role in ROLES:
        native = rows[role]
        member = native["member_record_id"]
        assessed = member in THICKNESS_SCOPE_MEMBERS
        decision = (evaluate_member(native=native, owner_inputs=owner_inputs_by_member.get(member),
            installed_cost_input=installed_inputs_by_member.get(member)) if assessed else None)
        slots.append({"role": role, "member_record_id": member,
            "slot_instance_id": native["slot_instance_id"],
            "current_thickness_m_lexeme": native["thickness"]["value_lexeme"],
            "assessment_status": "assessed" if assessed else "not_assessed_here", "decision": decision})
    assessed_slots = [row for row in slots if row["assessment_status"] == "assessed"]
    need(assessed_slots, "THICKNESS_REQUIRED_INSL_SLOT_NOT_SELECTED")
    statuses = [row["decision"]["constraint_decision"]["status"] for row in assessed_slots]
    status = "fail" if "fail" in statuses else "unknown" if "unknown" in statuses else "pass"
    return {"schema_version": SCHEMA,
        "wall_unique_id": prepared["native_binding"]["wall"]["unique_id"],
        "capture_pin": copy.deepcopy(prepared["capture_pin"]),
        "preparation_sha256": prepared["preparation_sha256"],
        "current_design_result_sha256": current_design_result_sha256,
        "snapshot_id": prepared["snapshot_id"], "current_design_id": prepared["current_design_id"],
        "base_binding": copy.deepcopy(prepared["base_binding"]),
        "scope": {"assessed_roles": ["INSL"], "rule_id": THICKNESS_RULE,
            "unassessed_slots_policy": "reuse_existing_owner_qualification"},
        "slots": slots,
        "eligibility": {key: all(row["decision"]["eligibility"][key] is True for row in assessed_slots)
            for key in ELIGIBILITY},
        "constraint_decision": {"status": status, "scope": "technical_source_thickness_binding_only",
            "project_compliance_assessed": False, "reason_codes": _reason_codes(slots, "constraint_decision"),
            "decisions": [copy.deepcopy(row["decision"]["constraint_decision"]) for row in assessed_slots],
            "qualification_created": False},
        "data_quality": {"reason_codes": _reason_codes(slots, "data_quality"),
            "reviews": [copy.deepcopy(row["decision"]["data_quality"]) for row in assessed_slots],
            "risks": [{"role": row["role"], "member_record_id": row["member_record_id"], **copy.deepcopy(risk)}
                for row in assessed_slots for risk in row["decision"]["data_quality"]["risks"]],
            "evidence_requests": [{"role": row["role"], "member_record_id": row["member_record_id"], **copy.deepcopy(request)}
                for row in assessed_slots for request in row["decision"]["data_quality"]["evidence_requests"]],
            "qualification_created": False},
        "fixture_only": prepared["fixture_only"], "scientific_ready": False,
        "existing_ENV_result_bytes_changed": False,
        "existing_ECO_result_bytes_changed": False,
        "candidate_admission_created": False, "formal_search_runtime_enabled": False,
        "read_effects": copy.deepcopy(READ_EFFECTS)}


def current_design_qualification(overlay, original_transport_status):
    """Precompute a necessary-condition overlay; never grants qualification."""
    assessed = [row["decision"] for row in overlay["slots"] if row["assessment_status"] == "assessed"]
    if overlay["eligibility"]["independent_env_eligible"] is True:
        status, reason = "thickness_prerequisites_met", None
    elif any(row["material_specification"]["status"] == "mismatch" for row in assessed):
        status, reason = "blocked", "CURRENT_DESIGN_ENV_MATERIAL_SPECIFICATION_THICKNESS_MISMATCH"
    elif any(row["environmental"]["status"] == "mismatch" for row in assessed):
        status, reason = "blocked", "CURRENT_DESIGN_ENV_SOURCE_APPLICATION_THICKNESS_MISMATCH"
    else:
        status, reason = "pending", "CURRENT_DESIGN_ENV_THICKNESS_APPLICABILITY_PENDING"
    return {"schema_version": "mas-current-design-thickness-qualification-overlay/0.1-source",
        "scope": "technical_source_thickness_binding_only", "status": status, "reason": reason,
        **{key: copy.deepcopy(overlay[key]) for key in ("wall_unique_id", "capture_pin", "preparation_sha256",
            "current_design_result_sha256", "eligibility")},
        "original_transport_status": original_transport_status, "existing_ENV_result_retained": True,
        "qualification_created": False, "scientific_ready": False, "read_effects": copy.deepcopy(READ_EFFECTS)}
