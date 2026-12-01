"""New native observations to existing SharedENV input objects; no assessment.

Only the fixed MAS-local formal source locator and its exact members are read.
Old project records supply unchanged method/source semantics, never new model
quantities, identities, results, or execution permission.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
from pathlib import Path
from eco_service_profile import _workspace

import env_candidate_slot_inputs as original_inputs
from eco_replacement_candidate_r1.schedule import _derive, _normal_life

RUNTIME = Path(__file__).resolve().parents[2]
PREFIX = '.bounded/mas_product_integrated_closure_r1/product_runtime_r1/'
LOCATOR = {"relative_path": PREFIX + "integration_inputs/new_model_r1/COL_NEW_MODEL_CURRENT_FOUR_FORMAL_SOURCE_AND_IMPORT_INPUTS_OWNER_RETURN_20261011_R1.json",
           "bytes": 41039, "sha256": "ac2faa23250c761e4d448f5e975ec530a30abb584c36eea12ff1e25fa693d5d9"}
OLD_FREEZE = {"relative_path": PREFIX + "eco_execution_r7/persistence_r1/ORIGINAL_FREEZE_HTTP_R5.json",
              "bytes": 1752852, "sha256": "6a15afb95ae16f56d910c2b9d8db2240b51925b4a784e59db1b4e706a2181274"}
SOURCE_PROOF = {"relative_path": PREFIX + "mas/path_b_start_freeze_r1/SCIENTIFIC_INPUT_REUSE_PROOF_R1.json",
                "bytes": 253312, "sha256": "03154916d97f2d8750391039dc2bd904a603f51e899d6e751fa6b6bfdd703003"}
ROLES = ("CORE", "EXTF", "INSL", "INTF")
SLOTS = {"CORE": "external_wall_core_structure", "EXTF": "external_wall_exterior_finish",
         "INSL": "external_wall_insulation", "INTF": "external_wall_interior_finish"}
NO_EFFECTS = {"ENV_called": False, "ECO_called": False, "Store_called": False,
              "Store_written": False, "Host_called": False, "Start_B_started": False,
              "Agent_called": False, "LLM_called": False, "formal_search_enabled": False}


class NewModelInputError(ValueError):
    pass


def need(condition, reason):
    if not condition:
        raise NewModelInputError(reason)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def pin(raw):
    need(type(raw) is bytes and bool(raw), "EXACT_INPUT_BYTES_REQUIRED")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def document(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                            parse_constant=lambda value: (_ for _ in ()).throw(NewModelInputError("NONFINITE_JSON")))
        canonical(result)
        return result
    except (UnicodeError, json.JSONDecodeError, TypeError) as error:
        raise NewModelInputError("VALID_ORIGINAL_JSON_BYTES_REQUIRED") from error


def _fixture_markers(value):
    if type(value) is dict:
        for key, item in value.items():
            if key in {"fixture_only", "synthetic_fixture", "test_only", "is_fixture"}:
                need(item is False, "FIXTURE_CANNOT_ENTER_NORMAL_PREPARATION")
            _fixture_markers(item)
    elif type(value) is list:
        for item in value:
            _fixture_markers(item)


def _pointer(value, pointer):
    for key in pointer.lstrip("/").split("/") if pointer else ():
        key = key.replace("~1", "/").replace("~0", "~")
        value = value[int(key)] if type(value) is list else value[key]
    return value


def _local_pin(value):
    if "relative_path" in value:
        path = Path(value["relative_path"])
        need(not path.is_absolute() and all(part not in (".", "..") for part in path.parts)
             and ":" not in value["relative_path"], "EXACT_OWN_LOCAL_SOURCE_PATH_REQUIRED")
    else:
        actual = Path(value["path"]).resolve()
        need(actual.is_relative_to(_workspace()), "COL_LOCATOR_OUTSIDE_MAS_LOCAL_FORMAL_CONTENT")
        path = actual.relative_to(_workspace())
    return {"relative_path": path.as_posix(), "bytes": value["bytes"], "sha256": value["sha256"]}


def _read(expected):
    expected = _local_pin(expected)
    path = _workspace() / expected["relative_path"]
    need(path.resolve().is_relative_to(_workspace()), "OWN_LOCAL_SOURCE_ONLY")
    raw = path.read_bytes()
    need(pin(raw) == {key: expected[key] for key in ("bytes", "sha256")}, "SOURCE_BYTES_DRIFT:" + expected["relative_path"])
    return raw


def _relative_member(manifest_pin, reference):
    base = Path(manifest_pin["relative_path"]).parent
    relative = Path(reference["path"])
    need(not relative.is_absolute() and ".." not in relative.parts and ":" not in reference["path"], "RELEASE_MEMBER_RELATIVE_PATH_REQUIRED")
    return {"relative_path": (base / relative).as_posix(), "bytes": reference["bytes"], "sha256": reference["sha256"]}


def historical_source_catalog():
    """Before-change reference only; never a normal current-design fallback."""
    locator_raw = _read(LOCATOR)
    locator = document(locator_raw)
    old = document(_read(OLD_FREEZE))
    proof = document(_read(SOURCE_PROOF))
    vectors = {row["member_record_id"]: row["scientific_vector"] for row in proof["members"]}
    current = {row["role"]: row for row in locator["current_four"]}
    result, blobs = [], {LOCATOR["sha256"]: locator_raw}
    for slot in old["actual_inputs"]["slots"]:
        role = slot["role"]
        template_ref = slot["project_use"]["source_pin"]
        template_raw = _read(template_ref)
        template = _pointer(document(template_raw), slot["project_use"]["json_pointer"])
        for member in slot["selected_package"]["members"]:
            source = member["source_binding"]
            member_id = member["member_record_id"]
            need(vectors[member_id]["source_binding"] == source, "RETAINED_SCIENTIFIC_SOURCE_BINDING_DRIFT")
            fields = {name: _local_pin(source[key]) for name, key in (
                ("manifest", "release_manifest_pin"), ("member", "member_pin"),
                ("source_payload", "source_payload_pin"), ("source_profile", "source_profile_pin"))}
            raws = {name: _read(ref) for name, ref in fields.items()}
            manifest = document(raws["manifest"])
            fields["index"] = _relative_member(fields["manifest"], manifest["member_index"])
            raws["index"] = _read(fields["index"])
            payload = document(raws["source_payload"])
            profile = json.loads(raws["source_profile"], parse_float=str)
            need(manifest["release_id"] == source["release_id"] and manifest["producer_commit"] == source["producer_commit"], "FORMAL_SOURCE_RELEASE_IDENTITY_DRIFT")
            need(profile["identity"]["permanent_id"] == member_id and
                 document(raws["member"])["object_identity"]["permanent_object_id"] == member_id, "FORMAL_MEMBER_IDENTITY_DRIFT")
            selected = member_id == current[role]["object_identity"]["permanent_object_id"]
            if selected:
                formal = current[role]["formal_ENV_source"]
                need(all(fields[name] == _local_pin(formal[key]) for name, key in
                         (("manifest", "manifest_pin"), ("member", "member_pin"), ("source_profile", "profile_pin"))), "CURRENT_FOUR_LOCATOR_BINDING_DRIFT")
            release = {"release_id": source["release_id"], "release_version": manifest["release_subject_version"],
                "producer_domain": source["producer_domain"], "producer_commit": source["producer_commit"],
                **{key: fields[key] for key in ("manifest", "member", "source_profile")}}
            library = {"mode_id": "material_mode", **document(raws["member"])["object_identity"],
                       "database_version": manifest["database_version"]}
            result.append({"role": role, "member_record_id": member_id, "selected": selected,
                "source_ref": {key: source[key] for key in ("release_id", "member_record_id", "member_sha256")},
                "release_binding": release, "library_identity": library, "pins": fields, "raws": raws,
                "profile": profile, "template_context": copy.deepcopy(template),
                "service_life": copy.deepcopy(vectors[member_id]["service_life"]),
                "event_rules": copy.deepcopy(vectors[member_id]["event_rules"]),
                "original_replacement_event_years": copy.deepcopy(vectors[member_id]["replacement_event_years"]),
                "retained_conditions": copy.deepcopy(slot["project_use"]["retained_conditions"]),
                "retained_template_ref": copy.deepcopy(template_ref),
                "original_old_material_id": slot["material_identity"]["material_id"],
                "original_quantity_binary64": next(row["quantity_consumption"]["original"]["binary64_hex"]
                    for row in proof["members"] if row["member_record_id"] == member_id)})
            blobs.update({pin(raw)["sha256"]: raw for raw in raws.values()})
    need(len(result) == 8 and sum(row["selected"] for row in result) == 4, "EXACT_RETAINED_EIGHT_MEMBER_CATALOG_REQUIRED")
    scope = {key: old["actual_inputs"][key] for key in ("mode_id", "case_id", "component_id", "mode_session_id")}
    scope["path_id"] = "Path_A"
    return {"rows": result, "blobs": blobs, "locator_pin": copy.deepcopy(LOCATOR),
        "scope": scope, "old_inputs": old["actual_inputs"], "fixture_only": False}


def current_project_context():
    raw = (RUNTIME / "business_state_r1/project-context.json").read_bytes()
    saved = document(raw)
    context = saved["context"]
    need(saved["context_id"] == "project-context-sha256:" + hashlib.sha256(canonical(context)).hexdigest(), "CURRENT_PROJECT_CONTEXT_HASH_DRIFT")
    return raw, {**pin(raw), "relative_path": PREFIX + "business_state_r1/project-context.json", "record_id": saved["context_id"]}, context


def _quantity(value, unit):
    need(type(value) is dict and value.get("status") == "available", "NATIVE_QUANTITY_UNAVAILABLE")
    need(value.get("parameter_source") is None and value["si"]["unit"] == unit and
         value["si"]["method"] == "UnitUtils.ConvertFromInternalUnits", "ACTUAL_NATIVE_UNIT_CONVERSION_REQUIRED")
    for lexeme, hexadecimal in ((value["native_lexeme"], value["native_binary64_hex"]),
                                (value["si"]["lexeme"], value["si"]["binary64_hex"])):
        need(type(lexeme) is str and math.isfinite(float(lexeme)) and float(lexeme) >= 0
             and float(lexeme).hex() == hexadecimal, "NATIVE_BINARY64_LEXEME_DRIFT")


def validate_capture(capture_raw, catalog, *, fixture=False):
    capture = document(capture_raw)
    if not fixture:
        _fixture_markers(capture)
    need(capture.get("schema_version") == "mas-bound-wall-native-capture/1.0-source" and
         capture.get("status") == "OBSERVED_NOT_ADMITTED", "NEW_BOUND_NATIVE_CAPTURE_REQUIRED")
    obs = capture["observation"]
    digest = hashlib.sha256(canonical(obs)).hexdigest()
    need(capture["snapshot_identity"]["observation_payload_sha256"] == digest and
         capture["snapshot_identity"]["snapshot_id"] == "bound-wall-observation-sha256:" + digest, "CAPTURE_PAYLOAD_HASH_DRIFT")
    semantic = copy.deepcopy(obs)
    semantic.pop("observed_at_utc", None)
    need(capture["snapshot_identity"]["semantic_observation_sha256"] == pin(canonical(semantic))["sha256"],
         "CAPTURE_SEMANTIC_OBSERVATION_HASH_DRIFT")
    need(obs["state_before"] == obs["state_after"], "MODEL_CHANGED_DURING_CAPTURE")
    old_slots = catalog["old_inputs"]["slots"]
    old_walls = {row["material_identity"]["element_id"] for row in old_slots}
    old_materials = {row["material_identity"]["material_id"] for row in old_slots}
    # ProjectInformation.UniqueId can survive a template copy. It is native
    # evidence, not a globally unique document identifier. The owning policy
    # joins the actual saved document path, this ID and the actual wall ID.
    need(type(obs["document"].get("unique_id")) is str and bool(obs["document"]["unique_id"])
         and type(obs["document"].get("path")) is str and bool(obs["document"]["path"])
         and obs["wall"]["unique_id"] not in old_walls, "NEW_MODEL_NATIVE_DOCUMENT_PATH_AND_NEW_WALL_REQUIRED")
    need(obs["state_before"].get("wall_kind") == "Basic" and
         ("wall_kind" not in obs or obs["wall_kind"] == obs["state_before"]["wall_kind"]),
         "SUPPORTED_BASIC_WALL_CAPTURE_REQUIRED")
    need(obs.get("model_scope", {}).get("document_kind") == "active_local_project_document" and
         obs["model_scope"].get("linked_document") is False, "LOCAL_DOCUMENT_CAPTURE_SCOPE_REQUIRED")
    layers = obs["compound_structure"]["layers"]
    bindings = obs["slot_bindings"]
    quantity = obs["nonpaint_material_quantities"]
    need(len(layers) == len(bindings) == 4 and quantity["status"] == "available", "FOUR_BOUND_LAYERS_AND_NATIVE_QUANTITIES_REQUIRED")
    need({row["role"] for row in bindings} == set(ROLES), "EXACT_FOUR_BOUND_ROLES_REQUIRED")
    by_uid = {row["material"]["unique_id"]: (index, row) for index, row in enumerate(quantity["items"])}
    need(len(by_uid) == len(quantity["items"]), "DUPLICATE_NATIVE_MATERIAL_QUANTITY")
    ledger, material_ids, slot_ids = {}, set(), set()
    for binding in bindings:
        role, layer_index = binding["role"], binding["native_layer_index"]
        matches = [row for row in catalog["rows"] if row["role"] == role and
                   row["library_identity"] == binding["library_identity"] and
                   row["release_binding"] == binding["release_binding"]]
        need(len(matches) == 1, "CAPTURE_PERMANENT_ID_VERSION_OR_RELEASE_DRIFT")
        source = matches[0]
        need(binding["library_identity"] == source["library_identity"] and binding["release_binding"] == source["release_binding"], "CAPTURE_PERMANENT_ID_VERSION_OR_RELEASE_DRIFT")
        need(binding["canonical_slot_id"] == SLOTS[role] and type(layer_index) is int and 0 <= layer_index < len(layers), "SLOT_LAYER_BINDING_REQUIRED")
        layer = layers[layer_index]
        material = binding["material"]
        uid = material["unique_id"]
        need(uid not in old_materials and uid not in material_ids, "NEW_DISTINCT_NATIVE_MATERIAL_PER_SLOT_REQUIRED")
        need(layer["native_layer_id"] == binding["native_layer_id"] and layer["material"]["unique_id"] == uid and
             layer["material"]["element_id"] == material["element_id"] and layer["material"]["version_guid"] == material["version_guid"], "LAYER_NATIVE_MATERIAL_IDENTITY_DRIFT")
        expected_slot = "revit-slot-sha256:" + hashlib.sha256(canonical({"document_unique_id": obs["document"]["unique_id"],
            "wall_unique_id": obs["wall"]["unique_id"], "native_layer_id": binding["native_layer_id"], "canonical_slot_id": SLOTS[role]})).hexdigest()
        need(binding["current_slot_instance_id"] == expected_slot and expected_slot not in slot_ids, "NEW_SLOT_IDENTITY_DRIFT")
        need(uid in by_uid, "BOUND_MATERIAL_QUANTITY_MISSING")
        index, row = by_uid[uid]
        need(row["paint"] is False and row["native_layer_indices"] == [layer_index] and
             all(row["material"][key] == material[key] for key in ("unique_id", "element_id", "version_guid")), "CURRENT_NONPAINT_MATERIAL_QUANTITY_JOIN_REQUIRED")
        for field, unit in (("area", "m2"), ("volume", "m3")):
            _quantity(row[field], unit)
        _quantity(layer["width"], "m")
        ledger[role] = {"binding": copy.deepcopy(binding), "selected_member_record_id": source["member_record_id"],
                        "quantity": copy.deepcopy(row), "layer": copy.deepcopy(layer),
                        "pointer": "/observation/nonpaint_material_quantities/items/" + str(index)}
        material_ids.add(uid)
        slot_ids.add(expected_slot)
    return capture, ledger


def _calendar(source, context, object_id, helpers):
    shared = helpers["shared_env_evaluator_candidate"]
    life = _normal_life(source["service_life"], source["source_ref"])
    years, derivation, reason = _derive(life, helpers["replacement_schedule_adapter"])
    proof = {"object_id": object_id, "context_sha256": context["context_sha256"], "service_life": life,
             "derivation": derivation, "source_profile_pin": source["pins"]["source_profile"],
             "source_conditions": source["retained_conditions"], "algorithm_only_not_review_binding": True}
    evidence_raw = canonical(proof)
    ident = "MAS_NEW_MODEL_SCHEDULE_" + pin(evidence_raw)["sha256"]
    initial, cohort, events = object_id + ":INITIAL_COHORT", object_id + ":INITIAL_COHORT", []
    for year in years or []:
        following = object_id + ":COHORT_AT_" + str(year)
        events.append({"event_id": ident + ":YEAR_" + str(year), "year": year,
                       "retired_cohort_id": cohort, "replacement_cohort_id": following})
        cohort = following
    result = shared.seal({"schedule_id": ident, "object_id": object_id, "context_sha256": context["context_sha256"],
        "status": "complete" if years is not None else "unavailable", "reason": reason,
        "events": events if years is not None else None, "initial_cohort_id": initial, "final_cohort_id": cohort,
        "service_life": life, "source_ref": {"evidence_kind": "mas_replacement_schedule", "record_id": ident, **pin(evidence_raw)},
        "source_derivation_evidence": proof, "calendar_derivation": derivation,
        "shared_consumers": ["ENV:B4", "ECO:replacement_expenditure"], "year_50_role": "terminal_retirement_not_replacement"}, "schedule_sha256")
    shared.validate_schedule(result, context, object_id)
    return result


def _context_for_source(source, project_pin, capture_pin, shared):
    """Preserve actual heterogeneous released method metadata, never rename it."""
    profile, template = source["profile"], source["template_context"]
    metadata = profile["source_LCIA_method_binding"]
    marker = metadata.get("source_method_marker", metadata.get("source_method_or_A2_marker"))
    need(type(marker) is str and bool(marker), "EXACT_RELEASED_SOURCE_METHOD_MARKER_REQUIRED")
    context = copy.deepcopy(template)
    context.pop("context_sha256")
    context.pop("original_observation_snapshot_identity", None)
    context["retained_lifecycle_context_ref"] = copy.deepcopy(template["project_context_ref"])
    context["project_context_id"] = project_pin["record_id"]
    context["project_context_ref"] = {"evidence_kind": "mas_project_context", "record_id": project_pin["record_id"],
        "bytes": project_pin["bytes"], "sha256": project_pin["sha256"]}
    context["snapshot_id"] = "sha256:" + capture_pin["sha256"]
    context["method_id"] = marker
    context["source_method_binding"] = {"source_method_label": marker,
        "source_indicator_label": metadata.get("source_indicator", metadata.get("indicator")),
        "consumer_indicator_alias": "GWP-total", "source_metadata_ref": {**source["pins"]["source_profile"],
            "json_pointer": "/source_LCIA_method_binding"},
        "original_source_metadata": copy.deepcopy(metadata), "cross_product_common_LCIA_identity_established": False,
        "scientific_comparability_granted": False, "MAS_algorithm_id": "selected_env_calculation:native_volume_times_intensity"}
    context["source_scenario_binding"] = {"state": "exact_selected_source_scenarios_retained_for_new_use_inspection",
        "source_profile_pin": copy.deepcopy(source["pins"]["source_profile"]), "json_pointer": "/common_ENV/factors",
        "new_scenario_choice_made": False, "project_owner_acceptance_created": False}
    if source["retained_conditions"] is not None:
        context["project_use_conditions"] = copy.deepcopy(source["retained_conditions"])
    return shared.seal(context, "context_sha256")


def _prepare_source(*, capture_raw, catalog=None, project_context=None, fixture=False):
    """Prepare fresh eight-member requests' operands. This does no ENV/ECO math."""
    if catalog is None:
        from .common_source import fixed_source_catalog
        catalog = fixed_source_catalog()
    capture, ledger = validate_capture(capture_raw, catalog, fixture=fixture)
    context_raw, project_pin, project = current_project_context() if project_context is None else project_context
    need(project_pin["record_id"] == "project-context-sha256:" + hashlib.sha256(canonical(project)).hexdigest(), "PROJECT_SCENARIO_IDENTITY_DRIFT")
    helpers, helper_pins = original_inputs._helpers()
    shared = helpers["shared_env_evaluator_candidate"]
    capture_pin = pin(capture_raw)
    candidates = []
    for source in catalog["rows"]:
        role, profile = source["role"], source["profile"]
        native = ledger[role]
        volume = native["quantity"]["volume"]
        profile_pin = source["pins"]["source_profile"]
        selected_C = profile["common_ENV"]["selected_C_modules"]
        validation, _ = original_inputs._source_validation(profile, source["raws"]["source_profile"], profile_pin,
                                                            source["member_record_id"], selected_C, helpers)
        context = _context_for_source(source, project_pin, capture_pin, shared)
        context.pop("context_sha256")
        context.update(case_id=catalog["scope"]["case_id"], scenario_id=project_pin["record_id"],
                       scenario_identity_role="current_project_scenario_with_retained_source_event_rules_not_new_admission")
        if catalog.get("base_binding") is not None:
            context.update(common_base_binding=copy.deepcopy(catalog["base_binding"]),
                           common_base_use_refs=copy.deepcopy(catalog["base_use_refs"]))
        context = shared.seal(context, "context_sha256")
        shared.validate_context(context)
        instance = {**catalog["scope"], "slot_instance_id": native["binding"]["current_slot_instance_id"],
            "canonical_slot_id": SLOTS[role], "document_id": capture["observation"]["document"]["unique_id"],
            "element_id": capture["observation"]["wall"]["unique_id"], "material_id": native["binding"]["material"]["unique_id"],
            "source_capture_sha256": capture_pin["sha256"]}
        native_quantity = {**copy.deepcopy(volume), "si_lexeme": volume["si"]["lexeme"],
            "material": copy.deepcopy(native["binding"]["material"]), "quantity_grain": "wall_material_aggregate",
            "source_pointer": native["pointer"] + "/volume", "capture_pin": capture_pin,
            "per_layer_quantity_allocation": False}
        identity = {"source_ref": source["source_ref"], "profile_pin": profile_pin, "instance_identity": instance,
                    "native_quantity": native_quantity, "context_sha256": context["context_sha256"]}
        own_key = "MAS_PREPARED_SLOT_SCENARIO_" + shared.digest(identity)
        object_id = "MAS_PREPARED_SLOT_OBJECT_" + shared.digest({"own_use_key": own_key})
        evidence = "native-capture:" + capture_pin["sha256"] + "#" + native_quantity["source_pointer"] + "/si/lexeme"
        quantity = {"schema_version": "mas-quantity-reconciliation/1.0", "conversion_route": "identity",
            "source_quantity": {"value": volume["si"]["lexeme"], "unit": "m3", "evidence_id": evidence},
            "converted_quantity": {"value": volume["si"]["lexeme"], "unit": "m3"},
            "declared_reference_flow": {"value": "1", "unit": "m3", "evidence_id": "source-profile:" + profile_pin["sha256"] + "#/common_ENV/factors/A1-A3/selected_factor/reference_flow"},
            "declared_unit_count": volume["si"]["lexeme"], "parameters": [], "status": "compatible_for_exact_declared_use"}
        helpers["selected_env_calculation"].reconcile_quantity(quantity)
        factors = {}
        for module in ("A1-A3", "C3", "C4"):
            if module not in validation["factors"]:
                selected = profile["common_ENV"]["factors"][module]["selected_factor"]
                factors[module] = {"status": "not_declared", "value": None, "reason": selected.get("reason", selected["state"]),
                    "source_status": selected["state"], "source_ref": source["source_ref"], "source_profile_pointer": "/common_ENV/factors/" + module}
            else:
                fact = validation["factors"][module]
                factors[module] = {"status": "available", "value": fact["value_original_literal"], "unit": "kgCO2eq",
                    "raw_unit": "kgCO2eq/m3", "indicator": "GWP-total", "source_module": module,
                    "declared_reference_flow": {"value": "1", "unit": "m3"}, "method_id": context["method_id"],
                    "scenario_id": context["scenario_id"], "source_ref": source["source_ref"], "source_profile_pointer": "/common_ENV/factors/" + module,
                    "origin": fact["origin"], "factor_conversion_route": "none_native_source", "factor_arithmetic_performed": False,
                    "native_source_binding": {"permanent_material_id": source["member_record_id"], "profile_ref": profile_pin,
                        "source_record_pin": profile["source_record"], "selected_C_modules": selected_C, "validated_native_factor": fact}}
        native_D = profile["common_ENV"]["factors"]["D"]["selected_factor"]
        factors["D"] = {"status": "not_declared" if native_D.get("state") == "not_declared" else "unavailable",
            "value": None, "source_ref": source["source_ref"],
            "reason": "SOURCE_D_NOT_DECLARED" if native_D.get("state") == "not_declared" else "D_EVENT_MAPPING_OR_APPLICABILITY_UNRESOLVED", "raw_selected_source_factor": native_D,
            "summed_or_netted": False, "main_ENV_blocking": False}
        coverage, _ = helpers["unified_native_source_assembler_candidate"].bound_C_coverage_candidate(profile, profile_pin)
        schedule = _calendar(source, context, object_id, helpers)
        obj = shared.seal({"object_id": object_id, "context_sha256": context["context_sha256"], "record_grain": "per_instance_wall_material_aggregate",
            **{key: instance[key] for key in ("document_id", "element_id", "material_id")},
            "quantity_basis": {**{key: instance[key] for key in ("document_id", "element_id", "material_id")},
                "source_grain": "wall_material_aggregate", "allocation": "not_allocated_to_layers", "source_quantity_evidence_id": evidence},
            "quantity_reconciliation": quantity, "replacement_schedule": schedule, "selected_C_modules": selected_C,
            "C_coverage": coverage, "factors": factors, "native_D_source_trace": validation["D"],
            **({"project_use_conditions": copy.deepcopy(source["retained_conditions"])} if source["retained_conditions"] is not None else {})}, "object_sha256")
        shared.resolve_C_coverage(obj)
        candidates.append({"slot": role, "member_record_id": source["member_record_id"],
            "is_current_member": source["member_record_id"] == native["selected_member_record_id"],
            "source_ref": source["source_ref"], "own_use_key": own_key, "object_id": object_id,
            "object_identity": document(source["raws"]["member"])["object_identity"], "instance_identity": instance,
            "source_pins": {key: source["pins"][key] for key in ("member", "source_payload", "source_profile")},
            "manifest_pin": source["pins"]["manifest"], "index_pin": source["pins"]["index"],
            "common_member_pins": copy.deepcopy(source.get("common_member_pins", {})),
            "base_binding": copy.deepcopy(catalog.get("base_binding")),
            "base_use_refs": copy.deepcopy(source.get("base_use_refs", [])),
            "native_quantity": native_quantity, "native_area": copy.deepcopy(native["quantity"]["area"]),
            "native_layer_width": copy.deepcopy(native["layer"]["width"]), "context": context,
            "input_object": obj, "source_validation": validation,
            "owner_use_status": "prepared_not_admitted", "source_conditions": source["retained_conditions"]})
        if source.get("static_source_identity") is not None:
            candidates[-1]["static_source_identity"] = copy.deepcopy(source["static_source_identity"])
    schedule_rows = [{"slot_instance_id": row["instance_identity"]["slot_instance_id"], "role": row["slot"],
        "member_record_id": row["member_record_id"], "is_current_member": row["is_current_member"],
        "schedule": row["input_object"]["replacement_schedule"]} for row in candidates]
    schedule_catalog = {"schema_version": "mas-current-design-shared-replacement/0.1-source", "study_period_years": 50,
        "rows": schedule_rows, "year_50_role": "terminal_retirement_not_replacement",
        "shared_access_grouping": "one_package_per_same_project_event_year_not_per_slot", "qualified": False}
    selected_slots = []
    for role in ROLES:
        native = ledger[role]
        binding = native["binding"]
        selected_slots.append({**copy.deepcopy(binding), "role": role,
            "member_record_id": binding["library_identity"]["permanent_object_id"],
            "native_material_unique_id": binding["material"]["unique_id"],
            "slot_instance_id": binding["current_slot_instance_id"],
            "display_material_name": native["quantity"]["material"].get("name"),
            "project_quantity": {"area_m2_lexeme": native["quantity"]["area"]["si"]["lexeme"],
                "volume_m3_lexeme": native["quantity"]["volume"]["si"]["lexeme"],
                "thickness_m_lexeme": native["layer"]["width"]["si"]["lexeme"]}})
    old_slots = {row["role"]: row for row in catalog["old_inputs"]["slots"]}
    comparison_checks = {"same_project_scenario": project == catalog["old_inputs"].get("user_project", {}).get("context"),
        "same_eight_source_members": True, "same_50_year_method_and_event_rules": all(
            row["context"]["study_period_years"] == 50 and
            row["input_object"]["replacement_schedule"]["status"] == "complete" and
            [event["year"] for event in row["input_object"]["replacement_schedule"].get("events") or []]
            == next(source["original_replacement_event_years"]
                for source in catalog["rows"] if source["member_record_id"] == row["member_record_id"])
            for row in candidates),
        "same_kernel_binary64_quantities": all(row["native_quantity"]["si"]["binary64_hex"] ==
            next(source["original_quantity_binary64"] for source in catalog["rows"] if source["member_record_id"] == row["member_record_id"])
            for row in candidates),
        "same_selected_native_area_and_thickness": all(
            native["quantity"]["area"]["si"]["binary64_hex"] == old_slots[role]["effective_parameters"]["native_area"]["si"]["binary64_hex"] and
            [native["layer"]["width"]["si"]["binary64_hex"]] == [row["width"]["si"]["binary64_hex"] for row in old_slots[role]["effective_parameters"]["layer_widths"]]
            for role, native in ledger.items())}
    result = {"schema_version": "mas-new-model-current-design-preparation/0.1-source", "operation": "prepare_current_design",
        "status": "prepared_not_owner_admitted", "capture_pin": capture_pin,
        "snapshot_id": capture["snapshot_identity"]["snapshot_id"], "project_context_id": project_pin["record_id"], "project_context": copy.deepcopy(project),
        "project_context_pin": project_pin, "owner_scope": catalog["scope"], "selected_slots": selected_slots,
        "candidates": candidates, "shared_replacement_schedule": shared.seal(schedule_catalog, "schedule_catalog_sha256"),
        "source_refs": [catalog["locator_pin"], SOURCE_PROOF, *helper_pins,
                        *copy.deepcopy(catalog.get("common_source_refs", [])), *copy.deepcopy(catalog.get("base_use_refs", []))],
        "inventory_pin": copy.deepcopy(catalog.get("inventory_pin", catalog["locator_pin"])),
        "scope_status": {"ENV": "prepared_not_owner_admitted", "ECO": "new_model_cost_owner_binding_missing"},
        "snapshot_identity": copy.deepcopy(capture["snapshot_identity"]),
        "native_binding": {key: copy.deepcopy(capture["observation"][key]) for key in ("document", "wall", "wall_type", "model_scope")},
        "base_binding": copy.deepcopy(catalog.get("base_binding")),
        "base_use_refs": copy.deepcopy(catalog.get("base_use_refs", [])),
        "comparison": {"status": "operands_equal_pending_fresh_owner_results" if all(comparison_checks.values()) else "not_comparable_different_operands",
            "checks": comparison_checks, "old_reference_pin": copy.deepcopy(OLD_FREEZE),
            "reference_values_are_not_new_results": True, "old_result_fallback_used": False},
        "fixture_only": fixture, "effects": dict(NO_EFFECTS), "scientific_ready": False,
        "Path_B_freeze_required_for_Path_A": False, "old_B_freeze_unchanged": True}
    result["current_design_id"] = "current-design-sha256:" + shared.digest(result)
    result["preparation_sha256"] = shared.digest(result)
    return result, {**catalog["blobs"], capture_pin["sha256"]: capture_raw, project_pin["sha256"]: context_raw}


def prepare_current_design_source(*, capture_raw):
    """Closed normal Source preparation; no caller-selected source or qualification."""
    from .common_source import fixed_source_catalog
    with fixed_source_catalog() as catalog:
        return _prepare_source(capture_raw=capture_raw, catalog=catalog, project_context=catalog["project_context"])


def prepare_current_design_source_fixture(*, capture_raw, fixture_root, catalog=None, project_context=None):
    """Explicit retained external fixture; outputs can never enter owner dispatch."""
    from eco_replacement_candidate_r1.schedule import fixture_boundary
    fixture_boundary(fixture_root)
    return _prepare_source(capture_raw=capture_raw, catalog=catalog, project_context=project_context, fixture=True)


def __getattr__(name):
    if name == "WORKSPACE":
        return _workspace()
    raise AttributeError(name)
