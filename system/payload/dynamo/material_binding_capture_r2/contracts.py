"""Pure engineering binding/capture contract. No Revit imports or I/O.

Library identity comes from exact local issued content. User target and layer
thicknesses are project design inputs, never imported product claims. This
module grants no scientific ENV/ECO use and never opens a Store.
"""
import copy
import hashlib
import json
import math
import re

SCHEMA_GUID = "0ce0724a-f9c0-49c8-9593-349948735362"
SCHEMA_NAME = "MASMaterialLibraryBindingR1"
STORAGE_CONTRACT = "mas-revit-library-binding/1.0"
CONTENT_CONTRACT = "mas-revit-current-four-import-content/1.0-source"
CAPTURE_CONTRACT = "mas-bound-wall-native-capture/1.0-source"
ORDER = ("EXTF", "INSL", "CORE", "INTF")
SLOTS = {"CORE": "external_wall_core_structure", "EXTF": "external_wall_exterior_finish",
         "INSL": "external_wall_insulation", "INTF": "external_wall_interior_finish"}
FUNCTIONS = {"EXTF": "Finish1", "INSL": "ThermalAirLayer", "CORE": "Structure", "INTF": "Finish2"}
LIBRARY_KEYS = {"mode_id", "authority_namespace_id", "permanent_object_id", "option_version", "database_version"}
RELEASE_KEYS = {"release_id", "release_version", "producer_domain", "producer_commit", "manifest", "member", "source_profile"}


class BindingError(ValueError):
    def __init__(self, reason, *, effects=None):
        super().__init__(reason)
        self.reason = reason
        self.effects = effects


def need(condition, reason):
    if not condition:
        raise BindingError(reason)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def exact_pin(pin):
    need(type(pin) is dict and set(pin) == {"relative_path", "bytes", "sha256"}, "EXACT_LOCAL_PIN_SHAPE")
    path = pin["relative_path"]
    need(type(path) is str and path and not path.startswith("/") and "\\" not in path
         and ":" not in path and all(part not in ("", ".", "..") for part in path.split("/")), "LOCAL_RELATIVE_SOURCE_ONLY")
    need(type(pin["bytes"]) is int and pin["bytes"] > 0 and type(pin["sha256"]) is str
         and re.fullmatch(r"[0-9a-f]{64}", pin["sha256"]), "ORIGINAL_BYTES_SHA_REQUIRED")
    return pin


def native_uid(value):
    need(type(value) is str and re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}-[0-9a-f]{8}", value), "EXACT_NATIVE_UNIQUE_ID_REQUIRED")
    return value


def display_name(value):
    need(type(value) is str and value.strip() and not any(c in value for c in "{}[]|;<>?`~"), "EXPLICIT_REVIT_DISPLAY_NAME_REQUIRED")
    return value


def validate_content(content, *, fixture=False):
    need(type(content) is dict and set(content) == {"schema_version", "mode_id", "materials", "source_refs", "fixture_only"}, "CONTENT_SHAPE")
    need(content["schema_version"] == CONTENT_CONTRACT and content["mode_id"] == "material_mode", "MATERIAL_MODE_CONTENT_ONLY")
    need(content["fixture_only"] is fixture, "FIXTURE_CONTENT_CANNOT_ENTER_NORMAL_IMPORT")
    rows = content["materials"]
    need(type(rows) is list and len(rows) == 4 and {r.get("role") for r in rows} == set(ORDER), "EXACT_FOUR_MATERIALS_REQUIRED")
    identities = []
    for row in rows:
        need(type(row) is dict and set(row) == {"role", "canonical_slot_id", "display_name", "library_identity", "release_binding"}, "MATERIAL_CONTENT_SHAPE")
        need(row["canonical_slot_id"] == SLOTS[row["role"]], "CANONICAL_SLOT_ROLE_MISMATCH")
        display_name(row["display_name"])
        identity = row["library_identity"]
        need(type(identity) is dict and set(identity) == LIBRARY_KEYS and identity["mode_id"] == "material_mode", "EXACT_LIBRARY_IDENTITY_REQUIRED")
        need(all(type(value) is str and value for value in identity.values()), "LIBRARY_IDENTITY_FIELD_REQUIRED")
        need(identity["permanent_object_id"] == "M-EW-" + row["role"] + "-001", "CURRENT_FOUR_PERMANENT_ID_REQUIRED")
        identities.append(canonical(identity))
        release = row["release_binding"]
        need(type(release) is dict and set(release) == RELEASE_KEYS, "EXACT_RELEASE_BINDING_REQUIRED")
        need(release["producer_domain"] == "construction_options_library" and re.fullmatch(r"[0-9a-f]{40}", release["producer_commit"] or ""), "EXACT_COL_PRODUCER_REQUIRED")
        need(all(type(release[key]) is str and release[key] and release[key] != "latest" for key in ("release_id", "release_version")), "EXPLICIT_RELEASE_VERSION_REQUIRED")
        for name in ("manifest", "member", "source_profile"):
            exact_pin(release[name])
    need(len(set(identities)) == 4, "FOUR_DISTINCT_LIBRARY_IDENTITIES_REQUIRED")
    need(type(content["source_refs"]) is list and content["source_refs"], "EXACT_CONTENT_SOURCE_REFS_REQUIRED")
    for pin in content["source_refs"]:
        exact_pin(pin)
    return content


def build_plan(content, request, *, fixture=False):
    validate_content(content, fixture=fixture)
    need(type(request) is dict and set(request) == {"target", "design"}, "PROJECT_TARGET_AND_DESIGN_ONLY")
    target = request["target"]
    need(type(target) is dict and set(target) == {"document_unique_id", "wall_unique_id"}, "EXPLICIT_NEW_TARGET_REQUIRED")
    for value in target.values():
        native_uid(value)
    design = request["design"]
    need(type(design) is dict and set(design) == {"wall_type_display_name", "basis", "layers"}, "EXPLICIT_PROJECT_DESIGN_REQUIRED")
    display_name(design["wall_type_display_name"])
    need(design["basis"] == "project_comparison_design_not_library_product_assertion", "PROJECT_DESIGN_NOT_SOURCE_DEFAULT")
    layers = design["layers"]
    need(type(layers) is list and len(layers) == 4 and tuple(row.get("role") for row in layers) == ORDER, "EXTERIOR_TO_INTERIOR_FOUR_SLOT_ORDER")
    for layer in layers:
        need(type(layer) is dict and set(layer) == {"role", "width_m_lexeme", "function"}, "LAYER_DESIGN_SHAPE")
        need(layer["function"] == FUNCTIONS[layer["role"]], "EXPLICIT_FOUR_SLOT_FUNCTION_REQUIRED")
        need(type(layer["width_m_lexeme"]) is str, "DESIGN_WIDTH_LEXEME_REQUIRED")
        try:
            value = float(layer["width_m_lexeme"])
        except (ValueError, OverflowError):
            raise BindingError("FINITE_POSITIVE_DESIGN_WIDTH_REQUIRED")
        need(math.isfinite(value) and value > 0, "FINITE_POSITIVE_DESIGN_WIDTH_REQUIRED")
    return {"content": copy.deepcopy(content), "target": copy.deepcopy(target), "design": copy.deepcopy(design)}


FUNCTION_ANNOTATION_FIELDS = ("native_function_name", "native_function_value", "semantic_function", "function_semantic_mapping")


def _preview_native_state_v1(state):
    """Keep the R1 token over all original native inspect fields.

    R2 adds only deterministic enum name/value/semantic annotations. Excluding
    these new representation fields preserves a valid old preview token; it
    never excludes or changes the original native_function string, target,
    versions, curve, material binding, width or quantity observations.
    """
    value = copy.deepcopy(state)
    for layer in value.get("compound_structure", {}).get("layers", []):
        for name in FUNCTION_ANNOTATION_FIELDS:
            layer.pop(name, None)
    return value


def _preview(backend, plan):
    before = backend.inspect()
    need(before["document"]["unique_id"] == plan["target"]["document_unique_id"]
         and before["wall"]["unique_id"] == plan["target"]["wall_unique_id"], "ACTIVE_DOCUMENT_OR_WALL_MISMATCH")
    need(before["wall_kind"] == "Basic" and before["is_modifiable"] is False and before["is_read_only"] is False, "EDITABLE_BASIC_WALL_WITH_NO_OPEN_TRANSACTION_REQUIRED")
    return {"status": "PREVIEW_ONLY", "plan_sha256": digest(plan), "before": before,
            "preview_token": digest({"plan": plan, "before": _preview_native_state_v1(before)}), "model_writes": 0,
            "preview_token_contract": "original_R1_full_native_inspect_state_plus_unchanged_plan",
            "preview_token_annotation_exclusions": list(FUNCTION_ANNOTATION_FIELDS),
            "scientific_admission_created": False, "library_identity_is_not_Revit_local_identity": True}


def _apply(backend, plan, preview_token, source_guard):
    preview = _preview(backend, plan)
    need(type(preview_token) is str and preview_token == preview["preview_token"], "PREVIEW_STALE_OR_WRONG_TARGET")
    old = backend.bound_wall()
    if old is not None:
        need(old.get("plan_sha256") == digest(plan), "BOUND_WALL_CONFLICT_NO_OVERWRITE")
        backend.verify_binding(plan)
        return {"status": "ALREADY_BOUND_IDEMPOTENT", "model_writes": 0, "binding": old}
    source_guard()
    transaction = backend.transaction()
    try:
        need(transaction.start() == "Started", "TRANSACTION_START_FAILED")
        materials = {row["role"]: backend.create_material(row) for row in plan["content"]["materials"]}
        wall_type = backend.create_wall_type(plan["design"], materials)
        backend.assign_wall_type(wall_type)
        backend.write_bindings(plan, materials, wall_type)
        backend.regenerate()
        binding = backend.verify_binding(plan)
        source_guard()
        result = transaction.commit()
        need(result == "Committed", "TRANSACTION_COMMIT_" + result.upper())
    except Exception as error:
        status = transaction.status()
        if status == "Started":
            status = transaction.rollback()
        effects = {"transaction_status": status, "model_changes_committed": status == "Committed" if status != "Pending" else None,
                   "RVT_saved": False, "Store_called": False, "ENV_called": False, "ECO_called": False}
        raise BindingError(str(error), effects=effects) from error
    finally:
        transaction.dispose()
    return {"status": "BOUND_IN_SINGLE_COMMITTED_TRANSACTION", "plan_sha256": digest(plan),
            "binding": binding, "model_changes_committed": True,
            "materials_created": 4, "wall_types_created": 1, "RVT_saved": False,
            "physical_or_thermal_assets_created": False, "scientific_admission_created": False}


def slot_instance_id(document_uid, wall_uid, layer_id, role):
    return "revit-slot-sha256:" + digest({"document_unique_id": document_uid, "wall_unique_id": wall_uid,
        "native_layer_id": layer_id, "canonical_slot_id": SLOTS[role]})


def semantic_observation_sha256(observation):
    """Same actual inputs may be reread without a new organization timestamp."""
    value = copy.deepcopy(observation)
    value.pop("observed_at_utc", None)
    return digest(value)


def assemble_capture(observation, plan, source_refs):
    need(observation["document"]["unique_id"] == plan["target"]["document_unique_id"]
         and observation["wall"]["unique_id"] == plan["target"]["wall_unique_id"], "CAPTURE_TARGET_CHANGED")
    layers = observation["compound_structure"]["layers"]
    slots = observation["slot_bindings"]
    need(len(layers) == len(slots) == 4, "CAPTURE_FOUR_BOUND_LAYERS_REQUIRED")
    need(tuple(row["role"] for row in slots) == ORDER, "CAPTURE_BOUND_SLOT_ORDER")
    materials = {row["role"]: row for row in plan["content"]["materials"]}
    ids = set()
    quantities = observation["nonpaint_material_quantities"]
    need(quantities["status"] == "available", "NATIVE_MATERIAL_QUANTITIES_UNAVAILABLE")
    by_uid = {row["material"]["unique_id"]: row for row in quantities["items"]}
    need(len(by_uid) == len(quantities["items"]), "NATIVE_MATERIAL_QUANTITY_DUPLICATE")
    for index, slot in enumerate(slots):
        material = materials[slot["role"]]
        need(slot["library_identity"] == material["library_identity"] and slot["release_binding"] == material["release_binding"], "CAPTURE_LIBRARY_OR_RELEASE_MISMATCH")
        need(slot["canonical_slot_id"] == SLOTS[slot["role"]] and slot["native_layer_index"] == index
             and slot["native_layer_id"] == layers[index]["native_layer_id"], "CAPTURE_LAYER_BINDING_MISMATCH")
        uid = native_uid(slot["material"]["unique_id"])
        need(uid not in ids and layers[index]["material"]["unique_id"] == uid, "REPEATED_OR_WRONG_NATIVE_MATERIAL_NO_LAYER_ALLOCATION")
        ids.add(uid)
        need(uid in by_uid and by_uid[uid]["native_layer_indices"] == [index] and by_uid[uid]["paint"] is False, "CURRENT_NONPAINT_MATERIAL_QUANTITY_REQUIRED")
        for kind, unit in (("area", "m2"), ("volume", "m3")):
            quantity = by_uid[uid][kind]
            need(quantity["status"] == "available" and quantity["si"]["unit"] == unit
                 and math.isfinite(float(quantity["si"]["lexeme"])) and float(quantity["si"]["lexeme"]) >= 0,
                 "NATIVE_QUANTITY_OR_UNIT_UNAVAILABLE")
    need(observation["state_before"] == observation["state_after"], "MODEL_CHANGED_DURING_CAPTURE")
    return {"schema_version": CAPTURE_CONTRACT, "status": "OBSERVED_NOT_ADMITTED",
            "snapshot_identity": {"kind": "new_bound_wall_native_observation", "observation_payload_sha256": digest(observation),
                "semantic_observation_sha256": semantic_observation_sha256(observation),
                "snapshot_id": "bound-wall-observation-sha256:" + digest(observation), "full_model_snapshot": False, "saved_rvt_bytes_hash": None},
            "source_refs": copy.deepcopy(source_refs), "binding_plan_sha256": digest(plan), "observation": observation,
            "engineering_plan": copy.deepcopy(plan),
            "boundaries": {"quantity_grain": "nonpaint_wall_material_aggregate_one_distinct_material_per_bound_slot",
                "layer_quantity_allocation_performed": False, "scientific_admission": "not_created_by_engineering_binding_or_capture",
                "physical_asset_and_product_compatibility": "not_established_by_material_reference_import",
                "reference_area_and_scaffold_working_height": "not_inferred_from_wall_or_mesh"},
            "effects": {"model_writes": 0, "RVT_saved": False, "Store_called": False, "ENV_called": False,
                        "ECO_called": False, "StartB_called": False, "Agent_called": False, "LLM_called": False, "old_quantity_reused": False}}
