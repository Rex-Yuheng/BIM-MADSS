"""Root-selected Flooring rule registration on the original serial Owner.

This prepares a detached rule view only. It borrows the retained admission and
existing entry; no formula, task, material intake or Store write is performed.
The historical R5 formula preparations remain separate and unchanged.
"""
from __future__ import annotations

import json
import threading

from .admission import MaterialPipelineAdmission, need
from .formula_core_r5 import _detached, _retained, _runtime_relative
from .journal import require_hash


POLICY_KEY = "accepted_flooring_rule_preparations"
BINDING_SCHEMA = "mas-flooring-rule-preparation-binding/1.0"
METHOD_ID = "flooring-semantic-register-inspection/1.0"
PUBLIC_KEY = "flooring_rule_registration_v1"
ROW_FIELDS = frozenset({"schema_version", "preparation_id", "allowed", "method_id",
    "input_sha256", "owner_scope", "component_instance_id", "source_state_id",
    "formula_register_ref", "rule_ref", "catalogue_ref", "design_slot_schema_ref",
    "transition_contract_ref", "scientific_execution"})
SEMANTIC_SOURCE = {
    "source_commit": "810c7ae646551e80b961a32a656af1be831f255a",
    "source_tree": "88aee9251d4406ded7f0c2201a7c916ffd612346",
    "rule_ref": {
        "path": "docs/framework/slot_semantic_migrations/flooring_20261015_r1/FLOORING_R03_RULE_SUCCESSOR_R1.json",
        "bytes": 1998, "sha256": "5e6f6320260d9fc52b7d89f469334c73c863101e61dbee9152a9198c8e457273"},
    "catalogue_ref": {
        "path": "docs/framework/material_mode_catalog.json", "bytes": 6928,
        "sha256": "d4eb9af1dbfd9ca6427f799b51fe2ffdf7d60a28b5f52969deee26d3afc13a1b"},
    "design_slot_schema_ref": {
        "path": "docs/framework/material_design_slot.schema.json", "bytes": 5054,
        "sha256": "0fa3ae76e19cd2a4ab8c1ee368213517aba6325ded8c7ee5c3390d30e8923ebd"},
    "transition_contract_ref": {
        "path": "docs/framework/slot_semantic_migrations/flooring_20261015_r1/FLOORING_TRANSITION_CONTRACT_R2.json",
        "bytes": 6453, "sha256": "f10341545d1c1917ae846805febd63e4a1be7e5be82bb8b856ac918cb15462fe"},
}


def _policy_row(authority, preparation_id):
    need(type(authority) is MaterialPipelineAdmission,
         "FLOORING_RULE_EXACT_ORIGINAL_ADMISSION_REQUIRED")
    need(type(preparation_id) is str and bool(preparation_id.strip()),
         "FLOORING_RULE_PREPARATION_ID_REQUIRED")
    rows = authority.policy.get(POLICY_KEY, [])
    need(type(rows) is list, "FLOORING_RULE_BINDING_LIST_REQUIRED")
    selected = [row for row in rows if type(row) is dict and row.get("preparation_id") == preparation_id]
    need(len(selected) == 1, "FLOORING_RULE_EXACT_ROOT_BINDING_REQUIRED")
    row = selected[0]
    need(set(row) == ROW_FIELDS and row["schema_version"] == BINDING_SCHEMA and
         row["method_id"] == METHOD_ID and row["allowed"] is True and
         row["scientific_execution"] is False, "FLOORING_RULE_REGISTRATION_ONLY_REQUIRED")
    require_hash(row["input_sha256"])
    current = authority.policy.get("current_binding")
    need(type(current) is dict and type(current.get("state_id")) is str and current["state_id"] and
         row["source_state_id"] == current["state_id"], "FLOORING_RULE_CURRENT_SOURCE_STATE_REQUIRED")
    return row


def _runtime_ref(source_ref):
    need(type(source_ref) is dict and set(source_ref) == {"path", "bytes", "sha256"},
         "FLOORING_RULE_EXACT_SOURCE_PROVENANCE_REF_REQUIRED")
    return {"relative_path": _runtime_relative() + "/" + source_ref["path"],
            "bytes": source_ref["bytes"], "sha256": source_ref["sha256"]}


def inspect_selected_flooring_rule(*, authority, existing_entry, preparation_id):
    """Replay the exact selected rule and cross-layer catalogue, without calculation."""
    row = _policy_row(authority, preparation_id)
    authority.authorize(existing_entry, "read_lifecycle_diagnostic", authority.capability)
    need(row["owner_scope"] == existing_entry.project["scope"], "FLOORING_RULE_OWNER_SCOPE_CHANGED")
    accepted = [item for item in authority.policy.get("accepted_lifecycle_inputs", [])
                if item.get("input_sha256") == row["input_sha256"] and item.get("owner_scope") == row["owner_scope"]]
    need(len(accepted) == 1 and accepted[0].get("component_instance_id") == row["component_instance_id"],
         "FLOORING_RULE_EXISTING_INPUT_INSTANCE_UNBOUND")
    register_ref = row["formula_register_ref"]
    need(type(register_ref) is dict and register_ref.get("relative_path") ==
         _runtime_relative() + "/mas/lifecycle_rules_r1/FORMULA_REGISTER_R6.json",
         "FLOORING_RULE_EXACT_R6_REGISTER_PATH_REQUIRED")
    register = json.loads(_retained(authority, register_ref))
    need(register.get("source_revision") == "R6_FLOORING_RULE_SUCCESSOR" and
         register.get("flooring_semantic_successor") == SEMANTIC_SOURCE and
         register.get("formula_count") == 51 and register.get("slot_rule_count") == 20 and
         register.get("scientific_ready") is False and register.get("formal_search_runtime_enabled") is False,
         "FLOORING_RULE_EXACT_R6_SEMANTICS_REQUIRED")
    semantic = {}
    for name in ("rule_ref", "catalogue_ref", "design_slot_schema_ref", "transition_contract_ref"):
        ref = row[name]
        source = SEMANTIC_SOURCE[name]
        need(type(ref) is dict and (ref.get("bytes"), ref.get("sha256")) ==
             (source["bytes"], source["sha256"]), "FLOORING_RULE_SOURCE_PIN_CHANGED")
        semantic[name] = json.loads(_retained(authority, ref))
    previous_ref = register.get("previous_formula_register_ref")
    need(type(previous_ref) is dict and previous_ref.get("path") == "FORMULA_REGISTER_R5.json",
         "FLOORING_RULE_EXPLICIT_HISTORICAL_REGISTER_REQUIRED")
    previous = json.loads(_retained(authority, _runtime_ref({**previous_ref,
        "path": "mas/lifecycle_rules_r1/FORMULA_REGISTER_R5.json"})))
    rules = register.get("conditional_slot_rules")
    old_rules = previous.get("conditional_slot_rules")
    need(type(rules) is list and type(old_rules) is list and len(rules) == len(old_rules) == 20 and
         rules[2] == semantic["rule_ref"] and rules[2].get("rule_id") == "R03" and
         rules[2].get("canonical_slot") == "foundation_flooring" and
         all(rules[index] == old_rules[index] for index in range(20) if index != 2) and
         register["formula_register"] == previous["formula_register"],
         "FLOORING_RULE_OTHER_NINETEEN_OR_FORMULA51_CHANGED")
    provenance = register.get("flooring_source_provenance")
    need(type(provenance) is dict and provenance.get("formula51_reused_not_revalidated") is True and
         provenance.get("inherited_trace_scope") == "previous_formula_register_only_not_current_source_custody",
         "FLOORING_RULE_HISTORICAL_TRACE_SCOPE_REQUIRED")
    for name, expected in (("r03_implementation_ref", "mas/lifecycle_rules_r1/flooring_r03.py"),
                           ("current_ui_formatter_ref", "mas/new_model_display_r3/project-assessment-view.mjs")):
        ref = provenance.get(name)
        need(type(ref) is dict and ref.get("path") == expected, "FLOORING_RULE_CURRENT_SOURCE_ORIGIN_REQUIRED")
        _retained(authority, _runtime_ref(ref))
    # This is the installed MAS reader, selected by the same retained Root
    # Source. It reads neither a mutable sibling workspace nor a Store.
    from assessment_bounds_r1.assessment_bounds import retained_catalogue
    current_catalogue = retained_catalogue()
    need(current_catalogue["source_state_id"] == row["source_state_id"] and
         current_catalogue["material_slots"] == semantic["catalogue_ref"]["ordered_material_slots"],
         "FLOORING_RULE_CURRENT_CATALOGUE_ROUTE_MISMATCH")
    authority.replay()
    return _detached({"preparation_id": preparation_id, "status": "registered_not_assessed",
        "input_sha256": row["input_sha256"], "owner_scope": row["owner_scope"],
        "component_instance_id": row["component_instance_id"], "source_state_id": row["source_state_id"],
        "canonical_slot": "foundation_flooring", "rule_id": "R03", "rule": rules[2],
        "formula_register_ref": register_ref,
        "semantic_source_refs": {name: row[name] for name in semantic},
        "material_coverage_status": "not_assessed", "assessment_executed": False,
        "new_material_qualification_created": False, "formula51_reused_not_revalidated": True})


def prepare_flooring_rule_registration(service):
    """Called once on the original Owner thread only with an explicit Root row."""
    authority = service.pipeline_authority
    policy = getattr(authority, "policy", None)
    rows = policy.get(POLICY_KEY) if type(policy) is dict else None
    if rows is None or rows == []:
        return None
    need(threading.current_thread() is threading.main_thread(), "FLOORING_RULE_ORIGINAL_OWNER_THREAD_REQUIRED")
    service._serial()
    results = []
    for selected in rows if type(rows) is list else [None]:
        identity = selected.get("preparation_id") if type(selected) is dict else None
        try:
            row = _policy_row(authority, identity)
            state = service.original._wall_owner._walls.get(row["component_instance_id"])
            journal = service._journals.get(row["input_sha256"])
            need(state is not None and journal is not None and journal.entry is state._entry,
                 "FLOORING_RULE_SAME_EXISTING_ENTRY_REQUIRED")
            results.append(inspect_selected_flooring_rule(authority=authority, existing_entry=state._entry,
                                                         preparation_id=identity))
        except (ValueError, KeyError, OSError, TypeError, AttributeError, RuntimeError) as error:
            results.append({"preparation_id": identity, "status": "typed_unavailable",
                            "reason": str(getattr(error, "code", None) or error)})
    return _detached({"schema_version": "mas-flooring-rule-registration-summary/1.0",
        "status": "registered_not_assessed" if all(row["status"] == "registered_not_assessed" for row in results)
                  else "typed_unavailable_or_partial",
        "registrations": results, "assessment_executed": False,
        "scientific_ready": False, "numeric_calls": 0, "Store_writes": 0,
        "solver_runs": 0, "LLM_calls": 0})


def append_flooring_rule_registration(service, cached):
    """Publish already prepared JSON; page reads perform no inspection or work."""
    if cached is None:
        return False
    need(type(service.public_pipeline_status) is dict, "FLOORING_RULE_EXISTING_PUBLIC_STATUS_REQUIRED")
    service.public_pipeline_status[PUBLIC_KEY] = _detached(cached)
    return True
