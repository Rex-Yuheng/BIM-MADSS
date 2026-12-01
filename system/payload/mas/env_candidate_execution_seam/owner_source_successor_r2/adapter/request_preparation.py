"""Four actual-source Source39/62/59 request DATA bundles, with no owner call.

Reuses the existing exact algorithms and method acceptance. A Source62 refusal
is retained per request. No selected binding or acceptance is issued here.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import sys

try:
    from . import api
except ImportError:
    import api

HERE = Path(__file__).resolve().parent.parent
METHOD_PIN = {"relative_path": ".bounded/fw_scoped_lifecycle_candidate_r1/MAS_METHOD_SOURCE_ACCEPTANCE_R1.json",
              "bytes": 1655, "sha256": "521ce3f1480dab22b12997da42c3c7ee038160e22429f1ba6751a314fe1a0c95"}
SCOPE_PIN = {"relative_path": ".bounded/fw_input_join_r1/ACTUAL_ORIGINAL_STORE_LOCAL_PROJECT_SCOPE_R1.json",
             "bytes": 3407, "sha256": "0bbeeb783c8557b15ed947572ab739e2a0018145e59ee42a32b58d259d6d01a2"}
QUANTITY_SCHEMA = "mas-env-candidate-native-quantity/0.1-source-preparation"
MEMBERS = ("M-EW-CORE-002", "M-EW-INSL-002", "M-EW-INSL-003", "M-EW-INSL-004")


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def _seal(value, field):
    return {**copy.deepcopy(value), field: pin(canonical(value))["sha256"]}


def _one(candidate, factory_output, loader, factory):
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
    project = json.loads(factory._read(SCOPE_PIN))["local_project_scope"]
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


def prepare_env_candidate_owner_requests(*, candidate_inputs=None):
    """Return four exact five-field input bundles; no owner or scientific call."""
    import env_candidate_slot_inputs as factory
    prepared = candidate_inputs if candidate_inputs is not None else factory.prepare_env_candidate_slot_inputs()
    api._need(prepared.get("actual_source_preparation") is True and prepared.get("fixture_only") is False,
              "ACTUAL_SOURCE_CANDIDATE_FACTORY_REQUIRED")
    loader, _ = api._source_loader()
    _reuse_exact_method_acceptance(loader, factory)
    rows = [_one(candidate, prepared, loader, factory) for candidate in prepared["candidates"]]
    return {"schema_version": "mas-env-candidate-owner-requests/0.1-source-preparation",
        "status": "four_exact_owner_request_bundles_prepared_not_issued", "requests": rows,
        "factory_preparation_id": prepared["preparation_id"], "owner_binding_issued": False,
        "effects": dict(api.NO_EFFECTS), "scientific_ready": False}


def _reuse_exact_method_acceptance(loader, factory):
    try:
        from .source_selection import SOURCE_PACKAGE as EXTF_OWNER_PACKAGE, MANIFEST, WORKSPACE as SOURCE_WORKSPACE
    except ImportError:
        from source_selection import SOURCE_PACKAGE as EXTF_OWNER_PACKAGE, MANIFEST, WORKSPACE as SOURCE_WORKSPACE
    bridge = sys.modules.get("normal_entry_pool_bridge_r1")
    def software_path(relative, expected):
        original = EXTF_OWNER_PACKAGE / relative
        if bridge is None:
            return original  # Original Source engineering entry, without an installed lifetime.
        reference = {"relative_path": original.relative_to(SOURCE_WORKSPACE).as_posix(), **expected}
        return Path(bridge.installed_software_path(reference))
    # Exact original 0.18 software manifest; method evidence remains separate.
    manifest_raw = software_path(MANIFEST, {"bytes": 46690, "sha256": api.SOURCE_MANIFEST_SHA256}).read_bytes()
    api._need(pin(manifest_raw)["sha256"] == api.SOURCE_MANIFEST_SHA256,
              "EXACT_NORMAL_SOURCE_MANIFEST_REQUIRED")
    members = {row["relative_path"]: row for row in json.loads(manifest_raw)["members"]}
    def source_reader(name):
        filename = "selected_env_calculation.py" if name == "accepted_env_kernel.py" else name
        api._need(filename in ("selected_env_calculation.py", "shared_env_evaluator_candidate.py",
            "shared_env_entries_candidate.py", "method_source_acceptance.schema.json"),
            "EXACT_UNCHANGED_METHOD_MEMBER_REQUIRED")
        row = members["mas_installed_product/backend/" + filename]
        raw = software_path(row["relative_path"], {key: row[key] for key in ("bytes", "sha256")}).read_bytes()
        api._need(pin(raw) == {key: row[key] for key in ("bytes", "sha256")}, "METHOD_SOURCE_MEMBER_PIN_MISMATCH")
        return raw
    method_raw = factory._read(METHOD_PIN)
    method = json.loads(method_raw)
    binding = {key: method[key] for key in ("method_id", "method_version", "method_sha256")}
    binding["acceptance_record_sha256"] = pin(method_raw)["sha256"]
    owner_source = loader.import_module("mas_installed_product.backend.unified_env_owner_acceptance")
    owner_source._validate_method_source_acceptance(method_raw, binding,
        json.loads(source_reader("method_source_acceptance.schema.json")), source_reader)


def _fixed_output(relative):
    path = HERE / relative
    api._need(path.resolve().is_relative_to(HERE.resolve()) and
              not any(parent.is_symlink() or parent.is_junction() for parent in (path, *path.parents)),
              "CANDIDATE_ARCHIVE_CUSTODY_REQUIRED")
    return path


def _read_output(ref):
    import os
    path = _fixed_output(ref["relative_path"])
    before = path.stat()
    with path.open("rb") as handle:
        held = os.fstat(handle.fileno())
        raw = handle.read()
        after = os.fstat(handle.fileno())
        current = path.stat()
        api._need(before.st_nlink == held.st_nlink == after.st_nlink == current.st_nlink == 1 and
            (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
            (held.st_dev, held.st_ino, held.st_size, held.st_mtime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns) ==
            (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns),
            "CANDIDATE_ARCHIVE_CHANGED_DURING_READ")
        api._need(pin(raw) == {key: ref[key] for key in ("bytes", "sha256")}, "CANDIDATE_ARCHIVE_EXACT_PIN_REQUIRED")
    return raw


def seal_env_candidate_owner_request_artifacts(*, prepared):
    """Write only new immutable Source DATA under this isolated seam directory.

    Equal bytes are a no-op. Any changed existing byte is a conflict. Files are
    candidate archives, not installed backend/unified_env_inputs members.
    """
    api._need(prepared["owner_binding_issued"] is False and
              [row["member_record_id"] for row in prepared["requests"]] == list(MEMBERS),
              "EXACT_FOUR_PREPARATION_BUNDLES_REQUIRED")
    artifacts, index_rows = {}, []
    def artifact(relative, raw):
        api._need(relative not in artifacts or artifacts[relative] == raw, "CANDIDATE_ARCHIVE_DUPLICATE_CONFLICT")
        artifacts[relative] = raw
        return {"relative_path": relative, **pin(raw)}
    for row in prepared["requests"]:
        folder = "requests_r2/" + row["member_record_id"] + "/"
        inputs = row["scientific_inputs"]
        refs = {key: artifact(folder + filename, inputs[key]) for key, filename in
                (("request_raw", "request.json"), ("original_input_raw", "original_input.json"), ("supplement_raw", "supplement.json"))}
        evidence = [{"key": key, "role": dict(inputs["item_roles"])[key],
            **artifact("requests_r2/evidence/" + pin(raw)["sha256"] + ".json", raw)}
            for key, raw in inputs["evidence_items"]]
        refs["evidence_items"] = artifact(folder + "evidence_items.json", canonical(evidence))
        refs["item_roles"] = artifact(folder + "item_roles.json", canonical(inputs["item_roles"]))
        refs["candidate"] = artifact(folder + "normalized_candidate.json", canonical(row["normalized_candidate"]))
        refs["project_scope"] = artifact(folder + "original_project_scope.json", row["project_scope_raw"])
        requirements = {"schema_version": "mas-env-candidate-owner-use-binding-preparation/0.1",
            "status": "preparation_only_not_owner_issuance", "member_record_id": row["member_record_id"],
            "own_use_key": row["own_use_key"], "owner_record_fields": row["owner_record_fields"],
            "owner_acceptance_refs_available_for_unchanged_reuse": [METHOD_PIN],
            "current_binding": {"status": "unavailable", "value": None,
                                "reason": "The original owner must select its exact current binding for this new request."},
            "required_owner_assertions": row["required_owner_assertions"],
            "decision": {"status": "unavailable", "value": None, "reason": "No owner issuance is created by preparation."},
            "Source62_preparation_passed": row["Source62_preparation_passed"], "Source62_refusal": row["Source62_refusal"],
            "owner_binding_issued": False, "scientific_ready": False}
        refs["owner_use_binding_preparation"] = artifact(folder + "owner_use_binding_preparation.json", canonical(requirements))
        index_rows.append({"member_record_id": row["member_record_id"], "own_use_key": row["own_use_key"],
            "request_sha256": row["request_sha256"], "factory_object_sha256": row["factory_object_sha256"],
            "source62_object_sha256": row["source62_object_sha256"],
            "Source39_quantity_adaptation_passed": row["Source39_quantity_adaptation_passed"],
            "Source62_preparation_passed": row["Source62_preparation_passed"], "Source62_refusal": row["Source62_refusal"],
            "Source59_request_validation_passed": True, "owner_binding_issued": False, "artifacts": refs})
    index = {"schema_version": prepared["schema_version"], "status": prepared["status"],
        "factory_preparation_id": prepared["factory_preparation_id"], "requests": index_rows,
        "source_manifest_sha256": api.SOURCE_MANIFEST_SHA256,
        "unchanged_method_acceptance_ref": METHOD_PIN, "effects": dict(api.NO_EFFECTS),
        "owner_binding_issued": False, "scientific_ready": False}
    index_ref = artifact("requests_r2/REQUEST_BUNDLE_INDEX_R2.json", canonical(index))
    # Check every existing file before the first creation; no overwrite/delete.
    for relative, raw in artifacts.items():
        path = _fixed_output(relative)
        if path.exists():
            api._need(path.is_file() and path.stat().st_nlink == 1 and path.read_bytes() == raw,
                      "IMMUTABLE_CANDIDATE_ARCHIVE_CONFLICT:" + relative)
    for relative, raw in artifacts.items():
        path = _fixed_output(relative)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as handle:
                handle.write(raw)
    return {"index": index_ref, "artifact_count": len(artifacts), "owner_binding_issued": False,
            "effects": dict(api.NO_EFFECTS)}


def load_prepared_env_candidate_owner_inputs(*, member_record_id, index_sha256=None):
    """Restore candidate five-field bytes only; creates no current owner binding."""
    api._need(member_record_id in MEMBERS, "EXACT_PREPARED_CANDIDATE_MEMBER_REQUIRED")
    index_path = _fixed_output("requests_r2/REQUEST_BUNDLE_INDEX_R2.json")
    raw = index_path.read_bytes()
    if index_sha256 is not None:
        api._need(pin(raw)["sha256"] == index_sha256, "EXACT_CANDIDATE_BUNDLE_INDEX_REQUIRED")
    index = json.loads(raw)
    rows = [row for row in index["requests"] if row["member_record_id"] == member_record_id]
    api._need(len(rows) == 1 and rows[0]["owner_binding_issued"] is False, "EXACT_UNISSUED_CANDIDATE_BUNDLE_REQUIRED")
    row = rows[0]
    refs = row["artifacts"]
    evidence_refs = json.loads(_read_output(refs["evidence_items"]))
    inputs = {key: _read_output(refs[key]) for key in ("request_raw", "original_input_raw", "supplement_raw")}
    inputs["evidence_items"] = tuple((ref["key"], _read_output(ref)) for ref in evidence_refs)
    inputs["item_roles"] = tuple(tuple(role) for role in json.loads(_read_output(refs["item_roles"])))
    api._need(pin(inputs["request_raw"])["sha256"] == row["request_sha256"], "EXACT_RESTORED_CANDIDATE_REQUEST_REQUIRED")
    return {"scientific_inputs": inputs, "candidate": json.loads(_read_output(refs["candidate"])),
            "owner_use_binding_preparation": json.loads(_read_output(refs["owner_use_binding_preparation"])),
            "Source62_preparation_passed": row["Source62_preparation_passed"], "Source62_refusal": row["Source62_refusal"],
            "owner_binding_issued": False, "effects": dict(api.NO_EFFECTS)}
