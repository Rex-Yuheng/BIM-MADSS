"""Fixed new-use selection, retaining the original selected-record/method validators."""
from __future__ import annotations

from .admission import ROUTE, ROOT_THREAD
from .inputs import WORKSPACE, canonical, document, pin, need, _fixture_markers, _pointer
from env_candidate_execution_seam.owner_source_successor_r2.adapter import api as original_api
from env_candidate_execution_seam.owner_source_successor_r2.adapter import source_selection


def validate_root_row(admission, row):
    catalog = admission.catalog
    record_raw = admission.read(row["owner_selected_acceptance_ref"])
    record = document(record_raw)
    registration = document(admission.read(row["root_registration_ref"]))
    request_raw = admission.read(row["request_ref"])
    request = document(request_raw)
    _fixture_markers(record)
    _fixture_markers(registration)
    need(registration.get("schema_version") == "structure-mas-unified-env-owning-integration-registration/1.0"
         and registration.get("decision") == "registered_for_exact_owner_use"
         and registration.get("issuer") == {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}, "CURRENT_DESIGN_ROOT_EXACT_OWNER_USE_ISSUER_OR_DECISION")
    for key in ("current_binding", "ordinary_entry_package", "original_store", "source_git"):
        need(registration[key] == catalog[key], "CURRENT_DESIGN_ROOT_CATALOG_JOIN:" + key)
    for key in ("current_binding", "ordinary_entry_package", "original_store"):
        need(record[key] == catalog[key], "CURRENT_DESIGN_SELECTED_OWNER_CATALOG_JOIN:" + key)
    need(registration["route"] == ROUTE and registration["request_ref"]["sha256"] == pin(request_raw)["sha256"]
         and registration["request_ref"]["bytes"] == len(request_raw) and record["request_sha256"] == pin(request_raw)["sha256"], "CURRENT_DESIGN_ROOT_FIXED_ROUTE_FULL_REQUEST_JOIN")
    selected_ref = {"record_id": record["acceptance_id"], **pin(record_raw)}
    need(registration["owner_selected_acceptance_ref"] == selected_ref, "CURRENT_DESIGN_ROOT_ORIGINAL_SELECTED_RECORD_JOIN")
    refs = [{key: ref[key] for key in ("role", "record_id", "bytes", "sha256")} for ref in row["retained_input_refs"]]
    need(registration["retained_input_refs"] == record["retained_input_refs"] == refs and
         registration["owner_acceptance_refs"] == record["owner_acceptance_refs"] and
         registration["method_binding"] == record["method_binding"] == request["method_binding"], "CURRENT_DESIGN_ROOT_ORDERED_RESTART_METHOD_AND_REVIEW_JOIN")
    return record_raw, record


def inspect_parameterized_source_use(*, normal_loader, admission, row):
    """Reuse Source62/59; join exact G23/G28 static facts to the new policy.

    Original generations stay immutable provenance. The registered repeated-use
    policy independently qualifies each new request, not a forged G23 resolver.
    """
    admission.replay()
    inputs = row["scientific_inputs"]
    prepare = normal_loader.load_public_export("mas_installed_product.backend.unified_env_producer_candidate", "prepare_unified_env_source_candidate")
    data = {key: value for key, value in inputs.items() if key != "request_raw"}
    read, session = prepare(**data)
    request = normal_loader.load_public_export("mas_installed_product.backend.unified_env_request_candidate", "validate_request")(
        inputs["request_raw"], data, read, session)
    need(request["scope"] == admission.policy["original_store"]["scope"] and request["method_binding"] == admission.policy["method_binding"]
         and read["workflow_path"] == "path_a", "PARAMETERIZED_SOURCE_REQUEST_SCOPE_METHOD_JOIN")
    supplement = document(admission.read(admission.delivery["boundary_supplement_ref"]))
    need(supplement.get("schema_version") == "structure-parameterized-native-intake-boundary-supplement/1.0",
         "PARAMETERIZED_EXACT_STATIC_ORIGIN_SUPPLEMENT_REQUIRED")
    evidence = {pin(raw)["sha256"]: raw for _, raw in inputs["evidence_items"]}
    def exact(ref):
        raw = evidence.get(ref["sha256"])
        need(raw is not None and pin(raw) == {key: ref[key] for key in ("bytes", "sha256")},
             "PARAMETERIZED_STATIC_SOURCE_ATTACHMENT_MISSING:" + ref["sha256"])
        return document(raw)
    joined = []
    for source_join, obj in zip(read["source_joins"], read["objects"]):
        facts = source_join["shared_source_exception_facts"]
        if facts["status"] == "not_applicable":
            continue
        need(facts["status"] == "source_facts_compatible_not_current", "PARAMETERIZED_ORIGINAL_SOURCE_FACTS_UNAVAILABLE")
        origin = supplement["static_source_uses"][row["member_record_id"]]
        need(facts["object_identity"] == origin["object_identity"] and facts["slot"] == origin["canonical_slot_id"],
             "PARAMETERIZED_STATIC_SUBJECT_IDENTITY")
        for fact_key, source_key in (("policy_pin", "original_policy_ref"), ("path_contract_pin", "original_path_ref"),
                                     ("subject_profile_binding", "source_profile_ref"), ("subject_specific_bridge_binding", "bridge_ref")):
            need({key: facts[fact_key][key] for key in ("bytes", "sha256")} == {key: origin[source_key][key] for key in ("bytes", "sha256")},
                 "PARAMETERIZED_STATIC_ORIGIN_DRIFT:" + fact_key)
            exact(origin[source_key])
        carry = origin["current_carry_forward_basis"]
        need(carry["generation"] == admission.policy["current_binding"]["generation"] and carry["state_id"] == admission.policy["current_binding"]["state_id"],
             "PARAMETERIZED_CURRENT_STATIC_CARRY_FORWARD_REQUIRED")
        subject = _pointer(exact(carry["contract"]), carry["subject_pointer"])
        need(subject["object_identity"] == facts["object_identity"] and subject["reviewed_source_use_binding"]["review_id"] == origin["review_id"]
             and subject["reviewed_source_use_binding"]["signature_id"] == origin["signature_id"], "PARAMETERIZED_CARRIED_REVIEW_SUBJECT_JOIN")
        need(obj["selected_C_modules"] == origin["original_selected_C_modules"] and obj.get("project_use_conditions") == read["profile"].get("project_use_conditions")
             and obj.get("project_use_conditions") == row["normalized_candidate"]["source_conditions"], "PARAMETERIZED_NEW_PROJECT_FUNCTIONAL_CONDITIONS_JOIN")
        joined.append({"status": "exact_static_source_facts_joined_to_new_policy", "member_record_id": row["member_record_id"],
            "original_source_use_binding": origin["original_source_use_binding"], "current_policy_ref": admission.delivery["policy_ref"],
            "current_carry_forward_basis": carry, "source_review_repeated": False, "legacy_current_binding_forged": False,
            "new_request_sha256": pin(inputs["request_raw"])["sha256"], "native_quantity_reconciled": True,
            "schedule_sha256": obj["replacement_schedule"]["schedule_sha256"]})
    return {"status": "source_and_request_prevalidated", "shared_source_joins": joined, "method_binding": request["method_binding"],
        "source_manifest_sha256": request["source_manifest_sha256"], "object_terminal_coverage": request["object_terminal_coverage"]}


def inspect_current_design_owner_acceptance(*, entry, normal_loader, admission, scientific_inputs):
    original_api._borrow_original_entry(entry, normal_loader)
    admission.replay()
    row = admission.selection(scientific_inputs["request_raw"])
    need(admission.restore(scientific_inputs["request_raw"]) == scientific_inputs, "CURRENT_DESIGN_EXACT_ORDERED_FIVE_FIELD_ARCHIVE_JOIN")
    record = row["record"]
    record_raw = admission.archive.read(row["owner_selected_acceptance_ref"])
    prepare = normal_loader.load_public_export("mas_installed_product.backend.unified_env_producer_candidate", "prepare_unified_env_source_candidate")
    data = {key: value for key, value in scientific_inputs.items() if key != "request_raw"}
    read, session = prepare(**data)
    request_module = normal_loader.import_module("mas_installed_product.backend.unified_env_request_candidate")
    request = request_module.validate_request(scientific_inputs["request_raw"], scientific_inputs, read, session)
    original = normal_loader.import_module("mas_installed_product.backend.unified_env_owner_acceptance")
    manifest_path = source_selection.SOURCE_PACKAGE / source_selection.MANIFEST
    manifest_raw = admission.read({"relative_path": manifest_path.relative_to(WORKSPACE).as_posix(),
        "bytes": admission.catalog["ordinary_entry_package"]["bytes"], "sha256": original_api.SOURCE_MANIFEST_SHA256})
    manifest = document(manifest_raw)
    members = {item["relative_path"]: item for item in manifest["members"]}
    def source_reader(name):
        filename = "selected_env_calculation.py" if name == "accepted_env_kernel.py" else name
        need(filename in ("selected_env_calculation.py", "shared_env_evaluator_candidate.py", "shared_env_entries_candidate.py", "method_source_acceptance.schema.json"), "CURRENT_DESIGN_FINITE_METHOD_SOURCE_ONLY")
        ref = members["mas_installed_product/backend/" + filename]
        path = source_selection.SOURCE_PACKAGE / ref["relative_path"]
        return admission.read({"relative_path": path.relative_to(WORKSPACE).as_posix(), "bytes": ref["bytes"], "sha256": ref["sha256"]})
    binding = {"schema_version": "mas-local-project-acceptance-binding/1.0", "status": "active",
        "acceptance_record_sha256": pin(record_raw)["sha256"], **{key: admission.catalog[key] for key in ("current_binding", "ordinary_entry_package", "original_store")}}
    result = original._validate_selected_record(binding=binding, record_raw=record_raw, project=entry.project,
        request_raw=scientific_inputs["request_raw"], request=request, inputs=data, retained_reader=admission.retained,
        method_schema=document(source_reader("method_source_acceptance.schema.json")), method_source_reader=source_reader)
    member_id = read["objects"][0]["factors"]["A1-A3"]["source_ref"]["member_record_id"]
    joins = inspect_parameterized_source_use(normal_loader=normal_loader, admission=admission,
        row={"scientific_inputs": scientific_inputs, "member_record_id": member_id,
             "normalized_candidate": {"source_conditions": admission.policy["source_use_rules"][member_id]["retained_conditions"]}})
    result["facts"]["shared_source_exception_owner_joins"] = joins["shared_source_joins"]
    result["facts"]["owning_integration"] = {"registration_ref": admission.delivery["policy_ref"],
        "nonrevocation_ref": admission.delivery["nonrevocation_ref"], "runtime_vector_ref": admission.delivery["runtime_vector_ref"],
        "route": ROUTE, "new_acceptance_created_by_reader": False,
        "acceptance_kind": "original_owner_machine_inspection_under_registered_policy", "human_or_Root_signature_created": False}
    entry._same_original_store()
    return result, read, session
