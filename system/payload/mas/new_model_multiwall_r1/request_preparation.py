"""Source39/62/59 preparation successor: only actual project scope is parameterized.

The copied original _one algorithm is retained in SOURCE_ORIGINS_R1.json.
It never substitutes new bytes beneath the original SCOPE_PIN.
"""
import copy
import json
from env_candidate_execution_seam.owner_source_successor_r2.adapter import api
from env_candidate_execution_seam.owner_source_successor_r2.adapter.request_preparation import METHOD_PIN, QUANTITY_SCHEMA, canonical, pin, _seal
from .scope import request_project

def _one(candidate, factory_output, loader, factory, *, project_scope_raw):
    project = request_project(project_scope_raw)
    evidence, roles = [], []
    def add(key, raw, role):
        evidence.append((key, raw)); roles.append((key, role))
        return {"key": key, "role": role, **pin(raw)}
    capture_pin = candidate["native_quantity"]["capture_pin"]
    capture_raw = factory._read(capture_pin, factory._RUNTIME)
    capture_ref = add("actual_native_capture", capture_raw, "snapshot")
    for key, role in (("member", "member"), ("source_payload", "source_preimage")):
        add(key, factory._read(candidate["source_pins"][key]), role)
    profile_raw = factory._read(candidate["source_pins"]["source_profile"])
    profile = json.loads(profile_raw, parse_float=str)
    profile_ref = add("native_source_profile", profile_raw, "source_preimage")
    for key, role in (("manifest_pin", "manifest"), ("index_pin", "index")):
        add(key, factory._read(factory_output[key]), role)
    add("static_transport_inventory", factory._read(factory._INVENTORY), "source_preimage")
    add("current_project_context", factory._read(factory_output["project_context_pin"]), "owner_source_view")
    add("actual_per_wall_project_scope", project_scope_raw, "owner_source_view")
    method_raw = factory._read(METHOD_PIN)
    add("accepted_shared_method_source", method_raw, "owner_source_view")
    schedule_raw = canonical(candidate["input_object"]["replacement_schedule"]["source_derivation_evidence"])
    api._need(pin(schedule_raw) == {key: candidate["input_object"]["replacement_schedule"]["source_ref"][key]
                                   for key in ("bytes", "sha256")}, "SCHEDULE_DERIVATION_ORIGINAL_PIN_REQUIRED")
    add("prepared_schedule_derivation", schedule_raw, "owner_source_view")
    flow = {"schema_version": "mas-source-reference-flow-expression/0.1-source-preparation",
        "value": "1", "machine_unit": "m3", "source_profile_ref": profile_ref,
        "source_pointer": "/common_ENV/factors/A1-A3/selected_factor/reference_flow",
        "original_literal": profile["common_ENV"]["factors"]["A1-A3"]["selected_factor"]["reference_flow"],
        "expression_owner": "MAS_mechanical_representation_not_COL_issuance",
        "owner_accepted": False, "new_factor_arithmetic": False}
    flow_ref = add("explicit_native_source_reference_flow", canonical(flow), "native_source_record")
    obj = copy.deepcopy(candidate["input_object"])
    source_pointer = candidate["native_quantity"]["source_pointer"]
    item_pointer = source_pointer[:-len("/volume")]
    source_binding = {"value_pointer": source_pointer + "/si/lexeme",
        "machine_unit_pointer": source_pointer + "/si/unit",
        "occurrence_id_pointer": item_pointer + "/material/unique_id"}
    flow_binding = {"value_pointer": "/value", "machine_unit_pointer": "/machine_unit"}
    interpretation = {"basis": "actual_frozen_native_material_quantity", "reference_grain": "wall_material_aggregate",
        "review_scope": {"status": "actual_source_preparation_not_owner_acceptance",
                         "full_model_snapshot": False, "current_owner_quantity_acceptance": False},
        "input_snapshot_sha256": capture_ref["sha256"],
        "limitations": ["Same-slot same-native-volume early screening scenario; no functional-equivalence claim.",
                        "Source DATA compatibility does not admit the new observation or issue owner use."]}
    value = candidate["native_quantity"]["si_lexeme"]
    quantity = {"schema_version": QUANTITY_SCHEMA, "status": "compatible_for_exact_declared_use",
        "source_quantity": {"value": value, "machine_unit": "m3", "snapshot_ref": capture_ref,
                            "occurrence_id": candidate["instance_identity"]["material_id"],
                            "interpretation": copy.deepcopy(interpretation)},
        "converted_quantity": value, "declared_reference_flow": {"value": "1", "machine_unit": "m3", "source_ref": flow_ref},
        "parameters": [], "conversion_route": "identity", "declared_unit_count": value, "interpretation": interpretation}
    instance = {"slot_instance_id": obj["object_id"], "material_slot_id": candidate["instance_identity"]["canonical_slot_id"],
        "target_project_slot_instance_id": candidate["instance_identity"]["slot_instance_id"],
        "object_identity": copy.deepcopy(candidate["object_identity"]),
        "physical_node_id": "native-wall-material-aggregate:" + candidate["instance_identity"]["material_id"],
        "quantity_reconciliation": quantity,
        "factors": {"A1-A3": {"factor_value": obj["factors"]["A1-A3"]["value"], "machine_unit": "kgCO2eq/m3",
                              "source_ref": copy.deepcopy(candidate["source_ref"])}}}
    original = {"schema_version": "mas-first-wall-scientific-input/0.2-source-proposed", "mode_id": "material_mode",
        "case_id": candidate["context"]["case_id"], "raw_snapshot_sha256": capture_ref["sha256"],
        "bim": capture_ref, "instances": [instance], "candidate_only": True, "scientific_ready": False,
        "preparation_provenance": {"factory_preparation_id": factory_output["preparation_id"],
            "own_use_key": candidate["own_use_key"], "factory_object_sha256": obj["object_sha256"]}}
    original_raw = canonical(original)
    quantity_adapter = loader.import_module("mas_installed_product.backend.env_r3_quantity_adapter")
    adapted = quantity_adapter.adapt_r3_quantity_reconciliation_source_proposed(
        input_raw=original_raw, input_bytes=len(original_raw), input_sha256=pin(original_raw)["sha256"],
        quantity_pointer="/instances/0/quantity_reconciliation", expected_quantity_schema_version=QUANTITY_SCHEMA,
        evidence_items=tuple(evidence), item_roles=tuple(roles), converted_quantity_unit="m3",
        source_quantity_binding=source_binding, reference_flow_binding=flow_binding, parameter_bindings=())
    # Source39 changes evidence labels only. Values and native units survive.
    obj["quantity_reconciliation"] = json.loads(canonical(adapted["kernel_record"]))
    obj["quantity_basis"]["source_quantity_evidence_id"] = obj["quantity_reconciliation"]["source_quantity"]["evidence_id"]
    guard = {"profile_ref": profile_ref,
        "source_record_pin": {key: profile["source_record"][key] for key in ("bytes", "sha256")},
        "permanent_material_id": candidate["member_record_id"], "selected_C_modules": candidate["input_object"]["selected_C_modules"]}
    assembler = loader.import_module("mas_installed_product.backend.unified_native_source_assembler_candidate")
    # Preserve the exact factory validation. The old guard is replayed below;
    # its two known empty-production-scenario refusals are never suppressed.
    validated = candidate["source_validation"]
    for module in ("A1-A3", *guard["selected_C_modules"]):
        obj["factors"][module].update(assembler._factor_fields(validated, guard, module))
    obj["native_D_source_trace"] = copy.deepcopy(validated["D"])
    obj.pop("object_sha256")
    obj = _seal(obj, "object_sha256")
    identity_pointers = {"document_id": "/observation/document/unique_id", "element_id": "/observation/wall/unique_id",
                         "material_id": item_pointer + "/material/unique_id"}
    supplement = {"schema_version": "mas-unified-env-supplement/0.3-source-candidate",
        "scope_id": "path_a_b_shared_A1A3_B4_selected_C_direct_kernel_source_candidate_v2",
        "session_id": "MAS_CANDIDATE_SOURCE62_" + candidate["own_use_key"].removeprefix("MAS_PREPARED_SLOT_SCENARIO_"),
        "workflow_path": "path_a", "original_input": pin(original_raw), "profile": copy.deepcopy(candidate["context"]),
        "bindings": [{"slot_instance_id": obj["object_id"],
            "quantity_binding": {"expected_quantity_schema_version": QUANTITY_SCHEMA,
                "source_quantity_binding": source_binding, "reference_flow_binding": flow_binding},
            "identity_pointers": identity_pointers, "identity_source": {"kind": "quantity_snapshot_inline", "source_ref": capture_ref},
            "native_source_guard": guard, "original_A1_A3_source_ref": candidate["source_ref"], "object": obj}]}
    inputs = {"original_input_raw": original_raw, "supplement_raw": canonical(supplement),
              "evidence_items": tuple(evidence), "item_roles": tuple(roles)}
    prepare = loader.load_public_export("mas_installed_product.backend.unified_env_producer_candidate", "prepare_unified_env_source_candidate")
    source62_error = None
    try:
        read, session = prepare(**inputs)
        api._need(read["objects"] == [obj] and read["profile"] == candidate["context"], "SOURCE62_NORMALIZED_OBJECT_REPLAY_REQUIRED")
        source62_passed = True
    except (ValueError, TypeError, KeyError, RuntimeError) as error:
        source62_passed = False
        source62_error = {"exception_type": type(error).__name__, "reason": str(error)}
        session_prepare = loader.load_public_export("mas_installed_product.backend.shared_env_entries_candidate", "prepare_session_candidate")
        session = session_prepare(session_id=supplement["session_id"], workflow_path="path_a", profile=candidate["context"], objects=[obj])
        read = {"profile": candidate["context"], "objects": [obj]}
    method = json.loads(method_raw)
    method_binding = {key: method[key] for key in ("method_id", "method_version", "method_sha256")}
    method_binding["acceptance_record_sha256"] = pin(method_raw)["sha256"]
    api._need(project["scope"]["case_id"] == candidate["context"]["case_id"] and
              project["scope"]["component_id"] == candidate["instance_identity"]["component_id"], "ORIGINAL_OWNER_PROJECT_SCOPE_JOIN_REQUIRED")
    request_module = loader.import_module("mas_installed_product.backend.unified_env_request_candidate")
    role_map = dict(roles)
    request = {"schema_version": "mas-unified-env-request/1.1-source-candidate", "scope": project["scope"],
        "original_input_sha256": pin(original_raw)["sha256"], "supplement_sha256": pin(inputs["supplement_raw"])["sha256"],
        "evidence_bindings": [{"role": role_map[key], "record_id": key, **pin(raw)} for key, raw in evidence],
        "shared_input_hash": session["input_sha256"], "method_binding": method_binding,
        "source_manifest_sha256": api.SOURCE_MANIFEST_SHA256,
        "object_terminal_coverage": request_module.request_coverage(read["profile"], read["objects"])}
    request_raw = canonical(request)
    request_module.validate_request(request_raw, inputs, read, session)
    inputs = {"request_raw": request_raw, **inputs}
    normalized_candidate = {**copy.deepcopy(candidate), "input_object": obj,
        "source62_representation_of_factory_object_sha256": candidate["input_object"]["object_sha256"]}
    retained = [{"role": "original_input", "record_id": "original_input", **pin(original_raw)},
                {"role": "supplement", "record_id": "supplement", **pin(inputs["supplement_raw"])}] + request["evidence_bindings"]
    return {"member_record_id": candidate["member_record_id"], "own_use_key": candidate["own_use_key"],
        "scientific_inputs": inputs, "request_sha256": pin(request_raw)["sha256"], "request": request,
        "original_project": project, "project_scope_raw": canonical(project), "normalized_candidate": normalized_candidate,
        "factory_object_sha256": candidate["input_object"]["object_sha256"], "source62_object_sha256": obj["object_sha256"],
        "Source39_quantity_adaptation_passed": True, "Source62_preparation_passed": source62_passed,
        "Source62_refusal": source62_error, "Source59_request_validation_passed": True,
        "shared_session": session, "unchanged_method_acceptance_ref": METHOD_PIN,
        "owner_binding_issued": False, "owner_record_fields": {
            "schema_version": "mas-unified-env-local-assessment-acceptance/1.1-source-candidate",
            "request_sha256": pin(request_raw)["sha256"], "method_binding": method_binding,
            "source_manifest_sha256": api.SOURCE_MANIFEST_SHA256,
            "object_terminal_coverage": request["object_terminal_coverage"], "retained_input_refs": retained},
        "required_owner_assertions": ["exact current binding for this request on the original entry",
            "quantity/identity pointers and supplement scenario use for this exact tuple",
            "fixed package-local retained_input_refs and independently selected owning integration"],
        "effects": dict(api.NO_EFFECTS), "scientific_ready": False}

