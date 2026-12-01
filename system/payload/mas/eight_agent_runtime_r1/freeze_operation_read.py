"""SELECT-only projections of existing original Path B operation associations.

No new Store, connection, table, event, signature or transport-command history.
The outer command is a canonical projection of the original persisted inner
request. Its hash must never be described as the original HTTP-body hash.
"""
from __future__ import annotations

import copy
import sys
import threading
from .admission import need
from .contracts import hash_required, sha256_json

SCHEMA = "mas-agent-freeze-operation-receipt/1.0"


def freeze_binding(inputs):
    return {"identity": {key: inputs[key] for key in ("mode_id", "case_id", "mode_session_id")},
            "instance_refs": inputs["instance_refs"],
            "context_sha256": sha256_json({key: inputs[key] for key in
                ("project_context", "demo_context", "scenario", "shared_replacement_schedule")})}



def assessment_freeze_reference(command):
    """Reference existing immutable inputs, independently of the code build.

    This is a projection, not a new freeze, review, method or release. Original
    Owner verification remains necessary before consuming the referenced data.
    """
    ref = command["freeze_ref"]
    need(type(ref) is dict and set(ref) == {"freeze_id", "sha256", "record_sha256", "identity"},
         "EIGHT_AGENT_EXACT_ASSESSMENT_FREEZE_REFERENCE_REQUIRED")
    for field in ("freeze_id", "sha256", "record_sha256"):
        hash_required(ref[field], "EIGHT_AGENT_ASSESSMENT_REFERENCE_HASH:" + field)
    need(ref["freeze_id"] == ref["sha256"] and type(ref["identity"]) is dict
         and set(ref["identity"]) == {"mode_id", "case_id", "mode_session_id"}
         and ref["identity"]["mode_id"] == command["mode_id"],
         "EIGHT_AGENT_ASSESSMENT_REFERENCE_IDENTITY_MISMATCH")
    return {"kind": "original_immutable_path_b_freeze", "freeze_ref": copy.deepcopy(ref),
            "instance_refs": copy.deepcopy(command["instance_refs"]),
            "runtime_build_in_scientific_identity": False,
            "original_freeze_modified": False, "scientific_readiness_granted": False}



def frozen_mapping_binding(command, inputs, prepared):
    """Version the existing frozen association content, not scientific rules.

    The association schema, base release/index and original owner-use receipts
    retain their own declared versions. The content digest identifies their
    exact frozen correspondence; it creates no semantic mapping version,
    functional-comparability approval, material release or new freeze.
    """
    base = prepared.get("base_binding")
    association = (prepared.get("native_binding") or {}).get("native_association")
    owner_refs = prepared.get("base_use_refs")
    missing = [name for name, value in (("base_binding", base), ("native_association", association),
        ("base_use_refs", owner_refs)) if not value]
    if missing:
        return {"status": "unavailable", "missing_owner_fields": missing,
            "mapping_content_sha256": None, "scientific_compatibility_granted": False,
            "freeze_ref": copy.deepcopy(command["freeze_ref"])}
    need(type(base) is dict and base.get("mode_id") == inputs["mode_id"]
         and type(base.get("package_version")) is str and bool(base["package_version"])
         and type(base.get("database_version")) is str and bool(base["database_version"])
         and type(base.get("index")) is dict and type(base.get("manifest")) is dict,
         "EIGHT_AGENT_FROZEN_MAPPING_BASE_VERSION_REQUIRED")
    for name in ("index", "manifest"):
        hash_required(base[name].get("sha256"), "EIGHT_AGENT_FROZEN_MAPPING_SOURCE_HASH:" + name)
    instance = command["instance_refs"][0]
    native = instance["identity_binding"]
    need(type(association) is dict
         and association.get("schema_version") == "mas-observed-wall-association/1.0-source"
         and association.get("common_base_binding") == base
         and association.get("common_base_identity_sha256") == sha256_json(base)
         and association.get("wall_unique_id") == instance["instance_id"]
         and association.get("document_unique_id") == native["document_id"]
         and association.get("wall_type_unique_id") == native["element_type_id"],
         "EIGHT_AGENT_FROZEN_MAPPING_NATIVE_BASE_ASSOCIATION_MISMATCH")
    need(type(owner_refs) is list and bool(owner_refs)
         and all(type(ref) is dict and type(ref.get("relative_path")) is str
             and type(ref.get("bytes")) is int and ref["bytes"] > 0 for ref in owner_refs),
         "EIGHT_AGENT_FROZEN_MAPPING_OWNER_REFS_REQUIRED")
    for ref in owner_refs:
        hash_required(ref.get("sha256"), "EIGHT_AGENT_FROZEN_MAPPING_OWNER_HASH_REQUIRED")
    fields = ("canonical_slot_id", "slot_instance_id", "current_slot_instance_id", "role",
        "library_identity", "member_record_id", "native_material_unique_id", "native_layer_id",
        "native_layer_index", "project_quantity", "release_binding", "native_stored_release_binding")
    correspondence = [{key: copy.deepcopy(slot[key]) for key in fields if key in slot}
                      for slot in inputs["slots"]]
    content = {"mode_id": inputs["mode_id"], "instance_refs": command["instance_refs"],
        "association_schema_version": association["schema_version"], "base_binding": base,
        "original_owner_use_refs": owner_refs, "slot_native_material_correspondence": correspondence}
    return {"status": "bound_existing_frozen_correspondence", "version_kind": "original_content_sha256",
        "mapping_content_sha256": sha256_json(content),
        "source_contract_versions": {"association_schema_version": association["schema_version"],
            "base_package_version": base["package_version"], "database_version": base["database_version"]},
        "base_binding": copy.deepcopy(base), "original_owner_use_refs": copy.deepcopy(owner_refs),
        "freeze_ref": copy.deepcopy(command["freeze_ref"]), "instance_refs": copy.deepcopy(command["instance_refs"]),
        "source_pointers": {"correspondence": "/slots",
            "base": "/collection/walls/0/transport/preparation/base_binding",
            "association": "/collection/walls/0/transport/preparation/native_binding/native_association",
            "original_owner_uses": "/collection/walls/0/transport/preparation/base_use_refs"},
        "claim_scope": "exact_frozen_native_material_slot_correspondence_only",
        "scientific_compatibility_granted": False, "new_semantic_mapping_version_issued": False,
        "runtime_build_in_mapping_version": False, "original_freeze_modified": False}


def validate_assessment_binding(command, inputs):
    """Check the already-read original freeze at actual consumption seams.

    No file, database, hash-vector or current-library read occurs here. Missing
    scientific evidence remains missing; this verifies agreement of frozen
    operands rather than promoting any input or result to readiness.
    """
    reference = assessment_freeze_reference(command)
    need(inputs.get("schema_version") == "mas-eight-agent-frozen-inputs/1.0"
         and inputs.get("path_id") == "Path_B"
         and all(inputs.get(key) == reference["freeze_ref"]["identity"][key]
                 for key in ("mode_id", "case_id", "mode_session_id"))
         and inputs.get("instance_refs") == command["instance_refs"],
         "EIGHT_AGENT_ASSESSMENT_FROZEN_SCOPE_MISMATCH")
    instances = inputs["instance_refs"]
    need(type(instances) is list and len(instances) == 1,
         "EIGHT_AGENT_ASSESSMENT_EXACT_INSTANCE_REQUIRED")
    instance = instances[0]
    wall = instance["instance_id"]
    need(instance.get("identity_binding", {}).get("element_unique_id") == wall,
         "EIGHT_AGENT_ASSESSMENT_NATIVE_INSTANCE_MISMATCH")
    rows = inputs.get("collection", {}).get("walls")
    need(type(rows) is list and len(rows) == 1 and rows[0].get("wall_unique_id") == wall,
         "EIGHT_AGENT_ASSESSMENT_COLLECTION_INSTANCE_MISMATCH")
    prepared = rows[0].get("transport", {}).get("preparation")
    need(type(prepared) is dict and prepared.get("preparation_sha256") == inputs.get("preparation_sha256")
         and type(prepared.get("owner_scope")) is dict
         and all(prepared["owner_scope"].get(key) == inputs.get(key)
                 for key in ("mode_id", "case_id", "mode_session_id", "component_id")),
         "EIGHT_AGENT_ASSESSMENT_PREPARATION_SCOPE_MISMATCH")
    need(inputs.get("slots") == prepared.get("selected_slots")
         and type(inputs.get("slots")) is list and bool(inputs["slots"]),
         "EIGHT_AGENT_ASSESSMENT_SLOT_RELEASE_MAPPING_QUANTITY_MISMATCH")
    need(inputs.get("snapshot") == prepared.get("snapshot_identity"),
         "EIGHT_AGENT_ASSESSMENT_BIM_SNAPSHOT_MISMATCH")
    project = inputs.get("project_context") or {}
    need(project.get("context") == prepared.get("project_context")
         and project.get("context_id") == prepared.get("project_context_id")
         and inputs.get("shared_replacement_schedule") == prepared.get("shared_replacement_schedule"),
         "EIGHT_AGENT_ASSESSMENT_PROJECT_OR_REPLACEMENT_MISMATCH")
    releases = []
    for index, slot in enumerate(inputs["slots"]):
        identity = slot.get("library_identity") or {}
        need(not identity or identity.get("mode_id") == inputs["mode_id"],
             "EIGHT_AGENT_ASSESSMENT_MATERIAL_MODE_MISMATCH")
        releases.append({"slot_id": slot.get("canonical_slot_id"),
            "slot_instance_id": slot.get("slot_instance_id"),
            "material_identity": copy.deepcopy(identity) or None,
            "release_binding": copy.deepcopy(slot.get("release_binding")),
            "source_pointer": "/slots/" + str(index),
            "status": "frozen_source_reference" if identity and slot.get("release_binding") else "unavailable"})
    return {**reference, "preparation_sha256": inputs["preparation_sha256"],
        "material_releases": releases,
        "compatibility_mapping": frozen_mapping_binding(command, inputs, prepared),
        "operand_pointers": {"bim_snapshot": "/snapshot", "quantities_and_material_versions": "/slots",
            "project_use": "/project_context", "scenario": "/scenario",
            "replacement_plan": "/shared_replacement_schedule",
            "owning_method_and_result_evidence": "/collection/walls/0/transport"},
        "conclusion_ceiling": "same_original_frozen_operands_not_new_scientific_admission"}


def _read(existing_freeze_entry, wall_unique_id, expected_input_sha256, *, expected_instance_refs, fixture_only, discover_saved=False):
    from path_b_start_freeze_r1 import owner_store as original
    entry = existing_freeze_entry
    need(type(entry) is original.LocalProjectPathBFreezeEntry and entry._fixture_only is fixture_only,
         "EIGHT_AGENT_EXACT_ORIGINAL_FREEZE_ENTRY_REQUIRED")
    if not fixture_only:
        entry_module = sys.modules.get("mas_installed_product.local_entry")
        store_module = sys.modules.get("mas_installed_product.backend.application")
        need(entry_module is not None and store_module is not None
             and type(entry.entry) is vars(entry_module).get("LocalProjectBaselineEntry")
             and type(entry.owner) is vars(store_module).get("Store"),
             "EIGHT_AGENT_GENUINE_EXISTING_ORIGINAL_ENTRY_REQUIRED")
    need(threading.current_thread() is threading.main_thread(), "EIGHT_AGENT_ORIGINAL_OWNER_MAIN_THREAD_REQUIRED")
    result = []
    with entry.mutex:
        entry._same_original_store()
        # The existing scope, operation kind and original open handle are fixed.
        rows = entry.db.execute("SELECT key,request,response FROM operations WHERE scope=? AND op=? ORDER BY key",
                                (entry.scope, original.START_OPERATION)).fetchall()
        for request_id, request_raw, response_raw in rows:
            request = original._start_request(request_raw, fixture_only=fixture_only)
            need(request_id == request["request_id"], "EIGHT_AGENT_FREEZE_OPERATION_REQUEST_ID_CHANGED")
            inputs = request["actual_inputs"]
            entry._require_actual_input_owner_scope(inputs)
            if inputs.get("schema_version") != "mas-eight-agent-frozen-inputs/1.0":
                continue  # Older input purposes remain unchanged, without backfill.
            input_sha = original.sha256(original.canonical_json_bytes(inputs))
            if not discover_saved and input_sha != expected_input_sha256:
                continue
            instances = inputs.get("instance_refs")
            need(type(instances) is list and len(instances) == 1,
                 "EIGHT_AGENT_FREEZE_OPERATION_INSTANCE_REQUIRED")
            if instances[0].get("instance_id") != wall_unique_id:
                continue
            if discover_saved and instances != expected_instance_refs:
                continue
            # The original assessment component scope and the semantic component
            # category occupy different namespaces. Bind the complete current
            # qualified instance tuple; the original Owner guard above owns scope.
            need(instances == expected_instance_refs
                 and instances[0].get("identity_binding", {}).get("element_unique_id") == wall_unique_id,
                 "EIGHT_AGENT_FREEZE_OPERATION_INSTANCE_BINDING_CHANGED")
            saved_raw = entry._load_freeze(input_sha)
            response = entry._operation_response(request_raw, saved_raw)
            need(type(response_raw) is bytes and response_raw == original.canonical_json_bytes(response),
                 "EIGHT_AGENT_FREEZE_OPERATION_RESPONSE_INTEGRITY")
            command = {"schema_version": "mas-agent-freeze-command/1.0", "request_id": request_id,
                       "wall_unique_id": wall_unique_id, "expected_preparation_sha256": inputs["preparation_sha256"],
                       "expected_input_sha256": input_sha}
            result.append({"schema_version": SCHEMA, "request_id": request_id,
                "operation_kind": original.START_OPERATION, "operation_outcome": "settled",
                "command": command, "command_sha256": sha256_json(command),
                "command_binding": "canonical_projection_from_original_path_b_request",
                "original_request_pin": {"bytes": len(request_raw), "sha256": original.sha256(request_raw)},
                "original_response_pin": {"bytes": len(response_raw), "sha256": original.sha256(response_raw)},
                "original_response": response, "freeze_binding": freeze_binding(inputs),
                "freeze_ref": {"freeze_id": input_sha, "sha256": input_sha,
                    "record_sha256": original.sha256(saved_raw),
                    "identity": {key: inputs[key] for key in ("mode_id", "case_id", "mode_session_id")}},
                "fixture_only": fixture_only, "scientificReady": False})
        entry._same_original_store()
    return result


def read_original_freeze_operations(*, existing_freeze_entry, wall_unique_id, expected_input_sha256, expected_instance_refs):
    """Owner-only read; caller has already replayed authority/store qualification."""
    return _read(existing_freeze_entry, wall_unique_id, expected_input_sha256,
                 expected_instance_refs=expected_instance_refs, fixture_only=False)


def read_original_saved_freeze_operations(*, existing_freeze_entry, wall_unique_id, expected_instance_refs):
    """Discover accepted original associations; no Agent run is required.

    The caller owns current scientific compatibility and ambiguity selection.
    Existing exact-input reads keep their required digest and behavior.
    """
    return _read(existing_freeze_entry, wall_unique_id, None,
                 expected_instance_refs=expected_instance_refs, fixture_only=False, discover_saved=True)


def read_original_saved_freeze_operations_fixture(*, existing_freeze_entry, wall_unique_id, expected_instance_refs):
    """Explicit isolated mechanism test; never original-owner acceptance."""
    return _read(existing_freeze_entry, wall_unique_id, None,
                 expected_instance_refs=expected_instance_refs, fixture_only=True, discover_saved=True)


def read_original_freeze_operations_fixture(*, existing_freeze_entry, wall_unique_id, expected_input_sha256, expected_instance_refs):
    """Explicit fixture seam. Its receipts always remain nonproduction."""
    return _read(existing_freeze_entry, wall_unique_id, expected_input_sha256,
                 expected_instance_refs=expected_instance_refs, fixture_only=True)
