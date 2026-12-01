"""Derive fixed physical identity from the existing admitted common reader.

No new table, resolver, path parameter or release is introduced. Original review
paths inside retained documents are provenance only, never opened as locators.
"""
from __future__ import annotations

import copy
import json
from decimal import Decimal

from material_dimension_identity_r1 import INPUT_SCHEMA, evaluate_material_dimension, replay_candidate_dimension_ranges
from .inputs import canonical, document, need, pin

OVERLAY = "mas-current-design-material-dimension-identity/0.1-source"
READ_EFFECTS = {"read_only": True, "ENV_called": False, "ECO_called": False,
    "Host_called": False, "Store_called": False, "Store_written": False, "Start_B_started": False}


def _pointer(value, pointer):
    for token in pointer.split("/")[1:]:
        key = token.replace("~1", "/").replace("~0", "~")
        value = value[int(key)] if type(value) is list else value[key]
    return value


def load_owner_dimension_inputs(admission):
    reader = admission.common_read
    receipt = reader.receipt()
    base = receipt["base_binding"]
    need(base["mode_id"] == "material_mode" and receipt["allowed_member_record_ids"] ==
        admission.policy["allowed_member_record_ids"], "DIMENSION_EXACT_ADMITTED_MEMBER_SCOPE_REQUIRED")
    prefix = base["namespace_relative_path"] + "/"

    def full(ref):
        path = ref["path"]
        need(type(path) is str and path and not path.startswith(("/", "\\")) and
            "\\" not in path and ":" not in path and all(part not in ("", ".", "..") for part in path.split("/")),
            "DIMENSION_FIXED_RELEASE_MEMBER_PATH_REQUIRED")
        return {"relative_path": prefix + path, "bytes": ref["bytes"], "sha256": ref["sha256"]}

    def read(ref):
        raw = reader.read(full(ref))
        need(pin(raw) == {key: ref[key] for key in ("bytes", "sha256")}, "DIMENSION_ADMITTED_SOURCE_BYTES_CHANGED")
        return json.loads(raw, parse_float=str)

    manifest, index = read(base["manifest"]), read(base["index"])
    need(manifest["release_id"] == index["release_id"] == base["release_id"] and
        manifest["database_version"] == index["database_version"] == base["database_version"], "DIMENSION_RELEASE_IDENTITY_CHANGED")
    registered = {(row["path"], row["bytes"], row["sha256"]) for row in manifest["files"]}

    def source(ref):
        need((ref["path"], ref["bytes"], ref["sha256"]) in registered, "DIMENSION_SOURCE_NOT_IN_ADMITTED_MANIFEST")
        return read(ref)

    def reference(ref, pointer):
        return {"file": {"path": full(ref)["relative_path"], "bytes": ref["bytes"], "sha256": ref["sha256"]},
            "json_pointer": pointer}

    result = {}
    for member_id in receipt["allowed_member_record_ids"]:
        indexed = [row for row in index["members"] if row["object_identity"]["permanent_object_id"] == member_id]
        need(len(indexed) == 1, "DIMENSION_EXACT_INDEX_MEMBER_REQUIRED")
        row = indexed[0]
        member = source(row["member_ref"])
        identity = {"mode_id": member["mode_id"], **member["object_identity"], "database_version": member["database_version"]}
        need(member["object_identity"] == row["object_identity"] and member["canonical_slot_id"] == row["canonical_slot_id"]
            and identity["mode_id"] == base["mode_id"] and identity["database_version"] == base["database_version"]
            and member["release_id"] == base["release_id"], "DIMENSION_MEMBER_IDENTITY_CHANGED")
        output = {"schema_version": INPUT_SCHEMA, "library_identity": identity,
            "canonical_slot_id": member["canonical_slot_id"], "registered_thickness": None,
            "source_refs": [reference(row["member_ref"], "/facets/physical/field_bindings")],
            "source_state": "unavailable", "qualification_created": False}
        bindings = [item for item in member["facets"]["physical"]["field_bindings"] if item["field_id"] == "Thickness (m)"]
        if not bindings:
            result[member_id] = output
            continue
        need(len(bindings) == 1, "DIMENSION_PHYSICAL_FIELD_AMBIGUOUS")
        binding = bindings[0]["value_ref"]
        physical_ref, pointer = binding["file"], binding["json_pointer"]
        physical = source(physical_ref)
        try:
            value = _pointer(physical, pointer)
            number = Decimal(str(value))
            valid = number.is_finite() and number > 0
        except (KeyError, TypeError, ValueError, ArithmeticError):
            valid = False
        if not valid:
            result[member_id] = output
            continue
        reviews = []
        for ref in member["original_review_refs"]:
            review = source(ref)
            for position, subject in enumerate(review.get("subjects", [])):
                if (review.get("decision") == "accepted" and review.get("mode_id") == identity["mode_id"]
                    and subject.get("object_identity") == member["object_identity"]
                    and subject.get("canonical_slot_id") == member["canonical_slot_id"]
                    and subject.get("physical_specification", {}).get("physical_subject_sha256") == physical_ref["sha256"]):
                    reviews.append((ref, "/subjects/" + str(position) + "/physical_specification"))
        if len(reviews) != 1:
            output["source_state"] = "physical_review_binding_unavailable"
            result[member_id] = output
            continue
        profiles = []
        for ref in member["original_profile_refs"]:
            profile = source(ref)
            spec = profile.get("quantity_basis", {}).get("source_physical", {}).get("value", {})
            original = profile.get("identity", {})
            try:
                equal = Decimal(str(spec.get("Thickness (m)"))) == number
            except (ValueError, ArithmeticError):
                equal = False
            if (original.get("permanent_id") == member_id and original.get("namespace") == identity["authority_namespace_id"]
                    and original.get("mode") == identity["mode_id"] and original.get("database_version") == identity["database_version"]
                    and equal):
                profiles.append(ref)
        if len(profiles) != 1:
            output["source_state"] = "physical_profile_binding_unavailable"
            result[member_id] = output
            continue
        output.update(registered_thickness={"value_lexeme": str(value), "unit": "m"}, source_state="reviewed_fixed_physical_application")
        output["source_refs"].extend([reference(physical_ref, pointer), reference(*reviews[0]),
            reference(profiles[0], "/quantity_basis/source_physical/value/Thickness (m)"),
            reference(base["manifest"], "/files"), reference(base["index"], "/members")])
        result[member_id] = output
    return result


def evaluate_candidate_dimension(candidate, owner_inputs):
    identity = {"mode_id": candidate["base_binding"]["mode_id"], **candidate["object_identity"],
        "database_version": candidate["base_binding"]["database_version"]}
    instance = candidate["instance_identity"]
    return evaluate_material_dimension(library_identity=identity, canonical_slot_id=instance["canonical_slot_id"],
        component_instance_id=instance["element_id"], slot_instance_id=instance["slot_instance_id"],
        actual_thickness={"value_lexeme": candidate["native_layer_width"]["si"]["lexeme"], "unit": "m"},
        registered_input=owner_inputs.get(candidate["member_record_id"]))


def dimension_refusal(decision):
    if decision["dimension_eligible"] is True:
        return None
    return {"reason": decision["reason_code"], "message": decision["reason"],
        "material_dimension_identity": copy.deepcopy(decision), "owning_start_invoked": False,
        "ENV_called": False, "ECO_called": False, "Store_called": False, "Store_written": False,
        "Host_called": False, "candidate_admission_created": False, "scientific_qualification_created": False}


def current_dimension_refusal(prepared, requests, owner_inputs):
    # Only the selected current material blocks this wall. A noncurrent member
    # at a different registered thickness is an explicit per-candidate exclusion.
    for selected in prepared["selected_slots"]:
        matches = [row["normalized_candidate"] for row in requests["requests"]
            if row["normalized_candidate"].get("is_current_member") is True
            and row["member_record_id"] == selected["member_record_id"]
            and row["normalized_candidate"]["instance_identity"]["slot_instance_id"] == selected["slot_instance_id"]]
        need(len(matches) == 1, "DIMENSION_CURRENT_SELECTED_CANDIDATE_REQUIRED")
        refusal = dimension_refusal(evaluate_candidate_dimension(matches[0], owner_inputs))
        if refusal is not None:
            return {**refusal, "role": selected["role"], "member_record_id": selected["member_record_id"],
                "wall_unique_id": prepared["native_binding"]["wall"]["unique_id"], "dependent_scope": "current_slot_and_component",
                "capture_pin": copy.deepcopy(prepared["capture_pin"]), "preparation_sha256": prepared["preparation_sha256"],
                "ordinary_archive_file_writes": 0}
    return None


def project_dimension_identity(*, capture_raw, prepared, owner_raw, owner_inputs, requests=None):
    from new_model_eco_execution_r1.inputs import _hash_preparation, _quantities
    need(pin(capture_raw) == prepared["capture_pin"], "DIMENSION_CURRENT_CAPTURE_CHANGED")
    _hash_preparation(prepared)
    native = _quantities(document(capture_raw), prepared)
    owner = document(owner_raw) if owner_raw else {}
    package_current = bool(owner_raw) and all(owner.get(key) == prepared.get(key) for key in
        ("capture_pin", "preparation_sha256", "current_design_id", "snapshot_id", "base_binding"))
    slots = []
    for selected in prepared["selected_slots"]:
        role, instance = selected["role"], selected["slot_instance_id"]
        decision = evaluate_material_dimension(library_identity=selected["library_identity"],
            canonical_slot_id=selected["canonical_slot_id"], component_instance_id=prepared["native_binding"]["wall"]["unique_id"],
            slot_instance_id=instance, actual_thickness=native[role]["thickness"],
            registered_input=owner_inputs.get(selected["member_record_id"]))
        original_selected = [row for row in owner.get("selected_slots", []) if row.get("slot_instance_id") == instance]
        current_results = [row for row in owner.get("results", []) if row.get("slot_instance_id") == instance
            and row.get("member_record_id") == selected["member_record_id"] and row.get("is_current_member") is True
            and row.get("status") == "available"]
        current = (package_current and len(original_selected) == 1 and
            original_selected[0].get("library_identity") == selected["library_identity"] and len(current_results) == 1)
        prepared_rows = [row for row in (requests or {}).get("requests", []) if row["member_record_id"] == selected["member_record_id"]]
        source_row = prepared_rows[0] if len(prepared_rows) == 1 else {}
        env_use = source_row.get("Source62_preparation_passed") is True and source_row.get("thickness_refusal") is None
        slots.append({**decision, "role": role, "member_record_id": selected["member_record_id"],
            "object_identity": {key: selected["library_identity"][key] for key in
                ("authority_namespace_id", "permanent_object_id", "option_version")},
            "database_version": selected["library_identity"]["database_version"],
            "result_binding_current": bool(current), "environmental_use_eligible": env_use,
            "environmental_use_refusal_reason": ((source_row.get("thickness_refusal") or {}).get("reason")
                or (source_row.get("Source62_refusal") or {}).get("reason") or "CURRENT_SOURCE_PREPARATION_NOT_QUALIFIED") if not env_use else None})
    candidates = []
    for row in (requests or {}).get("requests", []):
        candidate = row["normalized_candidate"]
        matches = [value for value in owner.get("results", []) if value.get("member_record_id") == candidate["member_record_id"]
            and value.get("slot_instance_id") == candidate["instance_identity"]["slot_instance_id"]
            and value.get("object_sha256") == candidate["input_object"]["object_sha256"]
            and value.get("context_sha256") == candidate["context"]["context_sha256"]
            and value.get("status") == "available" and value.get("unit") == "kgCO2eq"
            and value.get("read_admission", {}).get("status") == "current_accepted"]
        accepted = ({key: copy.deepcopy(matches[0][key]) for key in
            ("value_lexeme", "unit", "reference", "object_sha256", "context_sha256", "module_D", "included_modules")} if package_current and len(matches) == 1 else None)
        candidates.append({**evaluate_candidate_dimension(candidate, owner_inputs),
            "role": candidate["slot"], "member_record_id": candidate["member_record_id"],
            "is_current_member": candidate["is_current_member"],
            "accepted_result": accepted, "result_binding_current": accepted is not None,
            "environmental_use_eligible": row.get("Source62_preparation_passed") is True and row.get("thickness_refusal") is None,
            "quantity_grain": "same_current_captured_slot_native_volume_not_a_new_registered_dimension_reference",
            "native_quantity_pin": copy.deepcopy(candidate["native_quantity"]["capture_pin"])})
    for slot in slots:
        slot["result_binding_current"] = slot["result_binding_current"] and any(
            row["is_current_member"] is True and row["slot_instance_id"] == slot["slot_instance_id"]
            and row["member_record_id"] == slot["member_record_id"] and row["result_binding_current"] is True for row in candidates)
    overlay = {"schema_version": OVERLAY, **{key: copy.deepcopy(prepared[key]) for key in
        ("capture_pin", "preparation_sha256", "current_design_id", "snapshot_id", "base_binding")},
        "wall_unique_id": prepared["native_binding"]["wall"]["unique_id"],
        "current_design_result_sha256": pin(owner_raw)["sha256"] if owner_raw else None,
        "slots": slots, "result_binding_current": package_current,
        "candidate_dimensions": candidates,
        "current_component_dimension_eligible": all(row["dimension_eligible"] for row in slots),
        "dimension_grain": "registered_material_application_thickness_only",
        "qualification_created": False, "scientific_ready": False, "read_effects": dict(READ_EFFECTS)}
    from env_candidate_ranges_r1.builder import _range
    from component_display_ranges import aggregate_component_display_range
    overlay.update(replay_candidate_dimension_ranges(overlay, range_builder=_range,
        component_builder=aggregate_component_display_range))
    return overlay
