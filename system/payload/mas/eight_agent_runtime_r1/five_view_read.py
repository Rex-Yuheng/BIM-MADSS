"""Minimal representation of an already-verified original eight-agent freeze.

Only OriginalAssessmentPort publishes production values after its existing
freeze/authority/Owner projection gates. These pure functions authenticate no
caller, issue no acceptance, calculate no assessment and perform no I/O.
"""
from __future__ import annotations
import copy
import hashlib
import json

SCHEMA = "mas-eight-agent-frozen-five-view-read/1.0-source"
INPUT_SCHEMA = "mas-eight-agent-frozen-inputs/1.0"
ROLES = ("CORE", "EXTF", "INSL", "INTF")
SCOPE_KEYS = ("mode_id", "case_id", "mode_session_id", "component_id", "path_id")
SLOT_FIELDS = ("canonical_slot_id", "current_slot_instance_id", "slot_instance_id", "role",
    "library_identity", "member_record_id", "native_material_unique_id", "native_layer_id",
    "native_layer_index", "material", "project_quantity", "release_binding", "native_stored_release_binding")
VIEW_FIELDS = ("status", "reason_codes", "V", "L", "H", "range", "color", "marker",
    "canonical_slot_id", "slot_instance_id", "option_identity", "current_result_ref", "Module_D_netted")


def need(value, reason):
    if not value:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def unavailable(reason):
    return {"schema_version": SCHEMA, "status": "unavailable", "reason": str(reason),
        "representation_only": True, "scientific_whole_result": False,
        "new_scientific_result_issued": False, "original_freeze_modified": False}


def _project(command, frozen, projected, whole_display_ref, *, fixture):
    need(type(frozen) is dict and frozen.get("fixture_only") is fixture
         and frozen.get("accepted_saved_by_original_owner") is (not fixture), "FIVE_VIEW_ORIGINAL_FREEZE_READ_REQUIRED")
    ref = command["freeze_ref"]
    actual = frozen["actual_inputs"]
    raw = frozen.get("original_saved_raw")
    need(type(raw) is bytes and hashlib.sha256(raw).hexdigest() == ref["record_sha256"] == frozen["saved_record_sha256"]
         and frozen["freeze_id"] == frozen["input_sha256"] == ref["freeze_id"] == ref["sha256"]
         and hashlib.sha256(canonical(actual)).hexdigest() == ref["sha256"], "FIVE_VIEW_ORIGINAL_FREEZE_HASH_MISMATCH")
    saved = json.loads(raw)
    need(saved.get("actual_inputs") == actual and actual.get("schema_version") == INPUT_SCHEMA
         and actual.get("path_id") == "Path_B" and actual.get("mode_id") == "material_mode"
         and actual.get("instance_refs") == command["instance_refs"]
         and all(actual.get(k) == v for k, v in ref["identity"].items()), "FIVE_VIEW_EIGHT_AGENT_FREEZE_SCOPE_MISMATCH")
    instances = command["instance_refs"]
    need(len(instances) == 1 and instances[0]["identity_binding"]["element_unique_id"] == instances[0]["instance_id"],
         "FIVE_VIEW_EXACT_NATIVE_INSTANCE_REQUIRED")
    wall = instances[0]["instance_id"]
    rows = actual["collection"]["walls"]
    need(len(rows) == 1 and rows[0]["wall_unique_id"] == wall, "FIVE_VIEW_FROZEN_COLLECTION_MISMATCH")
    transport = rows[0]["transport"]
    prepared = transport["preparation"]
    need(prepared["selected_slots"] == actual["slots"] and prepared["snapshot_identity"] == actual["snapshot"]
         and prepared["preparation_sha256"] == actual["preparation_sha256"]
         and all(prepared["owner_scope"].get(k) == actual.get(k)
                 for k in ("mode_id", "case_id", "mode_session_id", "component_id"))
         and projected["instance_id"] == wall and projected["preparation_sha256"] == actual["preparation_sha256"]
         and projected["current_design_id"] == prepared["current_design_id"],
         "FIVE_VIEW_ORIGINAL_PREPARATION_MISMATCH")
    slots = actual["slots"]
    need(len(slots) == 4 and {s["role"] for s in slots} == set(ROLES)
         and len({s["current_slot_instance_id"] for s in slots}) == 4, "FIVE_VIEW_EXACT_FOUR_SLOTS_REQUIRED")
    envelope = projected.get("scoped_display_envelope") or {}
    envelope_ok = (envelope.get("status") == "available" and envelope.get("representation_only") is True
        and envelope.get("scientific_comparability_granted") is False and envelope.get("new_result_issued") is False
        and envelope.get("capture_pin") == prepared["capture_pin"]
        and envelope.get("preparation_sha256") == actual["preparation_sha256"]
        and envelope.get("owner_result_pin") == projected.get("owner_result_pin")
        and envelope.get("snapshot_id") == actual["snapshot"]["snapshot_id"]
        and envelope.get("wall_unique_id") == wall)
    views = {}
    for slot in slots:
        role = slot["role"]
        source = envelope.get("slots", {}).get(role) if envelope_ok else None
        if type(source) is not dict:
            views[role] = {"status": "unavailable", "reason_codes": ["ORIGINAL_SCOPED_OWNER_RANGE_NOT_PUBLISHED"]}
            continue
        need(source.get("slot_instance_id") == slot["current_slot_instance_id"]
             and source.get("canonical_slot_id") == slot["canonical_slot_id"]
             and source.get("option_identity") == slot["library_identity"], "FIVE_VIEW_OWNER_SLOT_IDENTITY_MISMATCH")
        if source.get("V") is not None:
            accepted = [s["owner_results"]["ENV"] for s in projected["slot_results"]
                if s["slot_instance_id"] == slot["current_slot_instance_id"]]
            need(len(accepted) == 1 and accepted[0].get("status") == "available"
                 and accepted[0].get("result_ref") == source.get("current_result_ref"), "FIVE_VIEW_ORIGINAL_SLOT_RESULT_REF_MISMATCH")
        views[role] = {k: copy.deepcopy(source[k]) for k in VIEW_FIELDS if k in source}
        views[role]["source_reference"] = {"kind": "original_owner_scoped_display_envelope",
            "sha256": digest(envelope), "json_pointer": "/slots/" + role,
            "candidate_pool_hash": envelope["candidate_pool_hash"],
            "lower_pointer": "/slots/" + role + "/L", "upper_pointer": "/slots/" + role + "/H"}
    whole = whole_display_ref if type(whole_display_ref) is dict else None
    if whole is not None:
        need(whole.get("representation_only") is True and whole.get("scientific_whole_result") is False
             and whole.get("new_scientific_result_issued") is False and whole.get("freeze_ref") == ref
             and whole.get("instance_refs") == instances and whole.get("owner_package_pin") == projected.get("owner_result_pin")
             and whole.get("owner_scope") == prepared["owner_scope"],
             "FIVE_VIEW_ORIGINAL_WHOLE_DISPLAY_REF_MISMATCH")
    component = copy.deepcopy(envelope.get("component_view")) if envelope_ok and whole else None
    if component:
        current = whole.get("current_scoped_display") or {}
        need(current.get("envelope_sha256") == digest(envelope) and current.get("component_view") == component
             and component.get("V") == whole.get("value_lexeme"), "FIVE_VIEW_ORIGINAL_COMPONENT_RANGE_MISMATCH")
        component["source_reference"] = {"kind": "original_owner_scoped_display_envelope", "sha256": digest(envelope),
            "json_pointer": "/component_view", "candidate_pool_hash": envelope["candidate_pool_hash"],
            "lower_pointer": "/component_view/L", "upper_pointer": "/component_view/H"}
    result = {"schema_version": SCHEMA, "status": "original_owner_frozen_projection", "fixture_only": fixture,
        "input_schema_version": INPUT_SCHEMA, "freeze_ref": copy.deepcopy(ref), "instance_refs": copy.deepcopy(instances),
        "scope": {k: actual[k] for k in SCOPE_KEYS}, "preparation_sha256": actual["preparation_sha256"],
        "snapshot_identity": copy.deepcopy(actual["snapshot"]), "capture_ref": copy.deepcopy(prepared["capture_pin"]),
        "observed_component_scope_id": rows[0]["observed_component_scope_id"],
        "native_binding": {k: copy.deepcopy(prepared["native_binding"][k]) for k in ("document", "wall", "wall_type", "model_scope")},
        "slots": [{k: copy.deepcopy(slot[k]) for k in SLOT_FIELDS if k in slot} for slot in slots],
        "slot_views": views, "component_view": component, "whole_display_ref": copy.deepcopy(whole),
        "original_owner_package_pin": copy.deepcopy(projected.get("owner_result_pin")),
        "frozen_transport_owner_package_pin": copy.deepcopy(transport.get("owner_pin")),
        "result_read_binding": "original_accepted_owner_results_for_the_same_frozen_preparation_not_freeze_rewrite",
        "frozen_source_pointers": {"preparation": "/collection/walls/0/transport/preparation", "slots": "/slots",
            "snapshot": "/snapshot", "native_identity": "/instance_refs/0/identity_binding"},
        "original_read_schema": frozen["schema_version"],
        "representation_only": True, "scientific_whole_result": False, "new_scientific_result_issued": False,
        "original_freeze_modified": False, "partial_sum_performed": False,
        "effects": {"Store_written": False, "ENV_called": False, "ECO_called": False, "Host_called": False}}
    result["projection_sha256"] = digest(result)
    return result


def project_original_frozen_five_views(command, frozen, projected, whole_display_ref):
    """Existing qualified original Owner only; no new public acceptance API."""
    return _project(command, frozen, projected, whole_display_ref, fixture=False)


def project_frozen_five_views_fixture(command, frozen, projected, whole_display_ref):
    """Pure nonproduction tests; the fixture flag is retained in every packet."""
    return _project(command, frozen, projected, whole_display_ref, fixture=True)


def validate_frozen_five_views(value):
    """Validate projection integrity, never authenticate an Owner from JSON."""
    need(type(value) is dict and value.get("schema_version") == SCHEMA
         and value.get("status") == "original_owner_frozen_projection" and value.get("input_schema_version") == INPUT_SCHEMA,
         "FIVE_VIEW_EIGHT_AGENT_OWNER_PACKET_REQUIRED")
    need(value.get("projection_sha256") == digest({k: v for k, v in value.items() if k != "projection_sha256"})
         and value.get("representation_only") is True and value.get("scientific_whole_result") is False
         and value.get("new_scientific_result_issued") is False and value.get("original_freeze_modified") is False
         and value.get("partial_sum_performed") is False, "FIVE_VIEW_OWNER_PACKET_INTEGRITY")
    ref = value["freeze_ref"]
    need(ref["freeze_id"] == ref["sha256"] and len(value["instance_refs"]) == 1
         and {s["role"] for s in value["slots"]} == set(ROLES) and len(value["slots"]) == 4
         and all(value["scope"].get(k) == v for k, v in ref["identity"].items()), "FIVE_VIEW_OWNER_PACKET_SCOPE")
    return value
