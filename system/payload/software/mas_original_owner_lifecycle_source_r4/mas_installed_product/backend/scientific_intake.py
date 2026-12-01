"""Root R3 scientific intake Source proposal over the original C12 request.

Pure inspection preserves packet/request/input bytes and the original evidence
tuple. It never borrows or fabricates an application scope/lease. The production
three-argument ABI remains unavailable at the exact unimplemented owning seam.
"""
from __future__ import annotations

from dataclasses import dataclass

from .first_wall_request_candidate import validate_first_wall_owner_request_source
from .material_scientific_reader import (
    NO_GRANTS, PACKET_SCHEMA, INPUT_SCHEMA, MaterialScientificSelectionObservation,
    MaterialScientificSourceUnavailable,
    _canonical, _decimal, _items, _object, _raw, _ref_raw, _review_use,
    _selected, _sha, _validate,
    inspect_material_scientific_projection_source_proposed,
)

OBSERVATION_SCHEMA = "mas-root-r3-scientific-intake-observation/0.2-source-proposed"


class ScientificIntakeRefusal(ValueError):
    def __init__(self, code, subject=""):
        self.code, self.subject = code, subject
        super().__init__(code + (":" + subject if subject else ""))


class ScientificIntakeUnavailable(ScientificIntakeRefusal):
    def __init__(self, original_packet_raw, original_request_raw, original_input_items,
                 *, original_reader_unavailable=None):
        if (original_reader_unavailable is not None and
                type(original_reader_unavailable) is not MaterialScientificSourceUnavailable):
            raise ScientificIntakeRefusal("EXACT_READER_SOURCE_UNAVAILABLE_REQUIRED")
        code = ("CURRENT_OWNER_PROFILE_SCHEMA_AND_PROTECTED_ASSOCIATION_NOT_DELIVERED"
                if original_reader_unavailable is None else original_reader_unavailable.code)
        super().__init__(code)
        self.original_packet_raw = original_packet_raw
        self.original_request_raw = original_request_raw
        self.original_input_items = original_input_items
        self.original_reader_unavailable = original_reader_unavailable
        self.available_source_facts_raw = (None if original_reader_unavailable is None
                                          else original_reader_unavailable.available_source_facts_raw)
        self.missing_seams = required_production_seams()


def _need(condition, code, subject=""):
    if not condition:
        raise ScientificIntakeRefusal(code, subject)


def _request_join(packet_raw, request_raw, release_input_items):
    # Original validator exceptions are propagated unchanged.
    request = validate_first_wall_owner_request_source(_raw(request_raw, "request"))
    packet = _object(_raw(packet_raw, "packet"), "scientific_packet")
    _need(packet.get("schema_version") == PACKET_SCHEMA, "EXACT_ROOT_R3_PACKET_FAMILY_REQUIRED")
    _need(packet.get("request_sha256") == _sha(request_raw), "ORIGINAL_REQUEST_RAW_HASH_MISMATCH")
    _need(packet.get("scope_binding") == {
        "scope_profile_id": "C12_first_wall5", "dimensions": request["scope"]},
        "EXACT_ORIGINAL_C12_FIVE_DIMENSIONS_REQUIRED")
    by_key = _items(release_input_items, packet["raw_refs"])
    return request, packet, by_key


@dataclass(frozen=True)
class ScientificIntakeObservation:
    packet_raw: bytes
    request_raw: bytes
    original_release_input_items: tuple
    scientific_input_raw: bytes | None
    reader_observation: MaterialScientificSelectionObservation
    observation_raw: bytes

    def to_data(self):
        return _object(self.observation_raw, "derived_intake_observation")

    def quantity_adapter_inputs(self, *, slot_instance_id):
        """Return retained Source DATA, not a qualified or legacy quantity."""
        _need(self.scientific_input_raw is not None, "SCIENTIFIC_INPUT_RAW_NOT_SUPPLIED")
        document = _object(self.scientific_input_raw, "scientific_input")
        indices = [i for i, item in enumerate(document["instances"])
                   if item["slot_instance_id"] == slot_instance_id]
        _need(len(indices) == 1, "EXACT_SLOT_INSTANCE_ID_NOT_FOUND", slot_instance_id)
        index = indices[0]
        return {
            "original_scientific_input_raw": self.scientific_input_raw,
            "original_scientific_input_bytes": len(self.scientific_input_raw),
            "original_scientific_input_sha256": _sha(self.scientific_input_raw),
            "quantity_pointer": "/instances/" + str(index) + "/quantity_reconciliation",
            "original_evidence_items": self.original_release_input_items,
            "original_packet_raw": self.packet_raw,
            "quantity_schema_id": document["instances"][index]["quantity_reconciliation"]["schema_version"],
            "converted_quantity_unit": None,
            "converted_quantity_unit_status": "OWNER_EXPLICIT_BINDING_REQUIRED_NOT_INFERRED",
            "qualification": "SOURCE_PROPOSED_DATA_ONLY", **dict(NO_GRANTS),
        }


PER_INSTANCE_UNNORMALIZED_PURPOSE = "per_instance_wall_material_aggregate_unnormalized_screening"
REFERENCE_AREA_NOT_APPLICABLE = "not_applicable_to_this_per_instance_unnormalized_use"


def _reference_area_use(document):
    """Inspect declared use only; neither schema selection nor science admission."""
    _need(type(document) is dict, "EXACT_SCIENTIFIC_INPUT_DOCUMENT_REQUIRED")
    purpose = document.get("assessment_purpose")
    if purpose != PER_INSTANCE_UNNORMALIZED_PURPOSE:
        _need(document.get("functional_denominator") != REFERENCE_AREA_NOT_APPLICABLE,
              "REFERENCE_AREA_NOT_APPLICABLE_ONLY_FOR_EXPLICIT_PER_INSTANCE_USE")
        area = document.get("reference_area")
        _need(type(area) is dict and "value" in area,
              "POSITIVE_REFERENCE_AREA_REQUIRED_FOR_OTHER_USES")
        _decimal(area["value"], "reference_area.value", positive=True, nonnegative=True)
        return {"assessment_purpose": purpose,
                "reference_area_requirement": "POSITIVE_FROZEN_REFERENCE_AREA_REQUIRED",
                "functional_denominator": "ORIGINAL_AREA_AND_OWNER_JOIN_REQUIRED",
                "area_snapshot_binding": "CHECKED_BY_FULL_INTAKE_NOT_BY_THIS_USE_INSPECTOR",
                "unnormalized_per_instance_use": False}
    _need("reference_area" in document and document["reference_area"] is None and
          document.get("functional_denominator") == REFERENCE_AREA_NOT_APPLICABLE,
          "PER_INSTANCE_UNNORMALIZED_REFERENCE_AREA_MUST_BE_EXPLICITLY_NOT_APPLICABLE")
    _need(document.get("result_kind") == "BASELINE" and
          all(key in document and document[key] is None for key in
              ("predecessor_snapshot_id", "predecessor_result_id", "predecessor_result_sha256", "delta")) and
          document.get("delta_reason") == "no_accepted_predecessor",
          "PER_INSTANCE_FIRST_BASELINE_PREDECESSOR_AND_DELTA_MUST_REMAIN_NULL")
    method = document.get("method")
    _need(type(method) is dict and
          method.get("claim_kind") == "individual_native_source_impact" and
          method.get("comparability_status") == "not_required_for_declared_individual_claim",
          "PER_INSTANCE_UNNORMALIZED_INDIVIDUAL_CLAIM_REQUIRED")
    instances = document.get("instances")
    _need(type(instances) is list and bool(instances),
          "PER_INSTANCE_NATIVE_VOLUME_INSTANCES_REQUIRED")
    for index, instance in enumerate(instances):
        subject = "instances/" + str(index)
        _need(type(instance) is dict and
              instance.get("factor_basis") == "native_combined_A1_A3",
              "PER_INSTANCE_NATIVE_COMBINED_A1_A3_ONLY", subject)
        factors = instance.get("factors")
        _need(type(factors) is dict and set(factors) == {"A1-A3"} and
              type(factors["A1-A3"]) is dict and factors["A1-A3"].get("module") == "A1-A3",
              "PER_INSTANCE_COMBINED_FACTOR_MODULE_REQUIRED", subject)
        quantity = instance.get("quantity_reconciliation")
        _need(type(quantity) is dict, "PER_INSTANCE_QUANTITY_RECONCILIATION_REQUIRED", subject)
        native = quantity.get("source_quantity")
        flow = quantity.get("declared_reference_flow")
        converted_interpretation = quantity.get("interpretation")
        _need(type(native) is dict and native.get("machine_unit") == "m3" and
              type(flow) is dict and flow.get("machine_unit") == "m3",
              "PER_INSTANCE_ORIGINAL_NATIVE_AND_REFERENCE_VOLUME_M3_REQUIRED", subject)
        native_interpretation = native.get("interpretation")
        _need(type(native_interpretation) is dict and
              type(converted_interpretation) is dict and
              all(item.get("basis") == "actual_frozen_native_material_quantity" and
                  item.get("reference_grain") == "wall_material_aggregate"
                  for item in (native_interpretation, converted_interpretation)),
              "PER_INSTANCE_ORIGINAL_WALL_MATERIAL_AGGREGATE_GRAIN_REQUIRED", subject)
        _need(_decimal(flow.get("value"), subject + ".reference_flow", positive=True) == 1,
              "PER_INSTANCE_EXACT_ORIGINAL_ONE_M3_SOURCE_REFERENCE_REQUIRED", subject)
        _need(quantity.get("conversion_route") == "identity" and
              type(quantity.get("parameters")) is list and not quantity["parameters"],
              "PER_INSTANCE_NATIVE_VOLUME_IDENTITY_ROUTE_WITHOUT_PARAMETERS_REQUIRED", subject)
        _need(_decimal(native.get("value"), subject + ".native_volume", nonnegative=True) ==
              _decimal(quantity.get("converted_quantity"), subject + ".converted_volume", nonnegative=True),
              "PER_INSTANCE_ORIGINAL_NATIVE_CONVERTED_VOLUME_EXACT_JOIN_REQUIRED", subject)
        _need(factors["A1-A3"].get("machine_unit") == "kgCO2eq/m3" and
              factors["A1-A3"].get("human_display_unit") == "kgCO2eq/m3",
              "PER_INSTANCE_EXPLICIT_ORIGINAL_SOURCE_INTENSITY_UNIT_REQUIRED", subject)
    return {"assessment_purpose": purpose,
            "reference_area_requirement": REFERENCE_AREA_NOT_APPLICABLE,
            "functional_denominator": REFERENCE_AREA_NOT_APPLICABLE,
            "area_snapshot_binding": "NOT_APPLICABLE_TO_THIS_EXPLICIT_USE",
            "unnormalized_per_instance_use": True,
            "calculation_route": "NATIVE_SOURCE_INTENSITY_PER_M3_TIMES_ORIGINAL_PROJECT_VOLUME_M3",
            "declared_reference_flow_use": "SOURCE_REFERENCE_APPLICABILITY_AND_UNIT_JOIN_ONLY",
            "declared_count_used_as_impact_multiplier": False,
            "derived_impact_unit": None,
            "output_unit_mapping_status": "EXACT_ROOT_OUTPUT_UNIT_SOURCE_DESIGN_NOT_SCIENTIFIC_QUALIFICATION",
            "output_unit_source_design": {
                "original_ref": {"workspace_id":"structure_control_plane","path":"_bounded_work/G20_S74_PUBLISHER_R1/ROOT_FIRST_WALL_OUTPUT_UNIT_SEMANTIC_BINDING_R1/ROOT_FIRST_WALL_OUTPUT_UNIT_SEMANTIC_BINDING_R1.json","bytes":4575,"sha256":"2ca765b552ba0311bd598a7b52fe1c1ee6929710937b8caed9b08b665dfcc4d7"},
                "pointer": "/output_units/environmental_impact",
                "machine_unit": "kgCO2eq", "human_display_unit": "kg CO₂-eq",
                "official_method_unit_mapping_created": False,
                "scientific_method_or_producer_accepted": False},
            "HOST_AREA": "GEOMETRY_ONLY_NOT_A_FUNCTIONAL_DENOMINATOR",
            "whole_wall_sum": None, "normalized_impact": None,
            "cross_method_comparison": None, "single_slot_attribution": None,
            "baseline_predecessor": None, "baseline_delta": None}


def inspect_first_wall_reference_area_use_source_proposed(original_scientific_input_raw):
    """Public pure use inspection, without Root schema/Scope/lease/ENV permission.

    Full intake still validates the actual selected schema first and replays the
    original Scope5, packet, evidence tuple and quantity/snapshot bindings.
    """
    raw = _raw(original_scientific_input_raw, "scientific_input")
    document = _object(raw, "scientific_input")
    return {**_reference_area_use(document),
            "schema_version": "mas-first-wall-reference-area-use-observation/0.1-source-proposed",
            "status": "SOURCE_PROPOSED_DECLARED_USE_INSPECTED_NOT_QUALIFIED",
            "original_scientific_input_sha256": _sha(raw),
            "Root_schema_validated": False, "quantity_arithmetic_performed": False,
            "method_owner_eligibility": "NOT_AUTHENTICATED_BY_THIS_USE_INSPECTOR",
            **dict(NO_GRANTS)}


def _snapshot_quantity(quantity, packet, by_key, refs, subject, positive=False):
    _decimal(quantity["value"], subject + ".value", positive=positive, nonnegative=True)
    _need(quantity["snapshot_ref"] == packet["snapshot"], "QUANTITY_EXACT_FROZEN_SNAPSHOT_JOIN", subject)
    raw = _ref_raw(quantity["snapshot_ref"], by_key, refs, ("snapshot",))
    _need(quantity["interpretation"]["input_snapshot_sha256"] == _sha(raw),
          "QUANTITY_INTERPRETATION_ORIGINAL_SNAPSHOT_SHA_JOIN", subject)


# Included in the Source37 successor; no extra runtime module or private protocol.
PROJECT_MAPPING_USE_SCHEMA = "mas-project-mapping-evidence-use/0.1-source-proposed"
HUMAN_SELECTION_RAW_PIN = (8349, "5e8e4c566b15ff5ee41063b37ff15686b124ed8c5078ceb706088bebf86f43a0")
PRIOR_QUANTITY_PURPOSE_RAW_PIN = (22919, "8cdf2d8845c893ef1744708bbf92fefc8d300777526cd8c016e920a6f9161c6a")


def _project_mapping_use(use, instance, document, request, packet, by_key, refs, schema):
    """Replay DATA links, not a signature, accepted quantity, lease or admission.

    The original human choice is retained in its native schema. The prior Root
    quantity acceptance contributes purpose/identity only. Fresh byte pins and
    canonical occurrence must be accepted at the original Source13/Root seam.
    """
    import base64
    from .material_scientific_reader import _pointer

    _validate(use, schema, "project_mapping_evidence_use")
    subject = instance["slot_instance_id"]
    def need(ok, code):
        _need(ok, "PROJECT_MAPPING_" + code, subject)
    def raw(ref, role):
        value = _ref_raw(ref, by_key, refs, (role,))
        need((len(value), _sha(value)) == (ref["bytes"], ref["sha256"]), "RAW_PIN_CONFLICT")
        return value
    def pin(ref):
        return {"bytes": ref["bytes"], "sha256": ref["sha256"]}
    def row_at(value, pointer, prefix):
        need(pointer.startswith(prefix + "/"), "ROW_POINTER_FAMILY")
        token = pointer[len(prefix) + 1:]
        need(token == "0" or (token.isascii() and token.isdigit() and not token.startswith("0")),
             "ROW_POINTER_INDEX")
        return _pointer(value, pointer)

    need(use["scope"] == request["scope"] == packet["scope_binding"]["dimensions"] and
         use["request_sha256"] == packet["request_sha256"] and
         use["scope"]["mode_id"] == "material_mode" and use["scope"]["path_id"] == "Path_A",
         "ORIGINAL_REQUEST_SCOPE5_JOIN")
    need(document["assessment_purpose"] ==
         "per_instance_wall_material_aggregate_unnormalized_screening", "LIMITED_PURPOSE")
    human_raw = raw(use["human_selection_ref"], "source_preimage")
    prior_raw = raw(use["prior_quantity_purpose_ref"], "source_preimage")
    need((len(human_raw), _sha(human_raw)) == HUMAN_SELECTION_RAW_PIN and
         (len(prior_raw), _sha(prior_raw)) == PRIOR_QUANTITY_PURPOSE_RAW_PIN, "ORIGINAL_ROOT_FACT_PINS")
    human, prior = _object(human_raw, "human_selection"), _object(prior_raw, "prior_quantity_purpose")
    need(human["schema_version"] == "structure-human-first-wall-project-material-selection-intake/1.0" and
         human["human_origin"]["kind"] == "direct_human_user_reply_in_this_root_thread" and
         human["human_origin"]["sender_is_human"] is True and
         human["human_origin"]["exact_human_answer"] == "采用这四项映射（推荐）" and
         human["mode_id"] == "material_mode" and human["path_id"] == "path_a", "ORIGINAL_HUMAN_FACT")
    selected = row_at(human, use["human_selection_pointer"], "/selections")
    old = row_at(prior, use["prior_quantity_purpose_pointer"], "/per_material_acceptance")
    need(prior["schema_version"] == "structure-root-first-wall-limited-native-quantity-source-association-acceptance/1.0" and
         prior["assessment_purpose"] == document["assessment_purpose"] and
         prior["semantic_purpose_accepted"] is True and prior["mode_id"] == "material_mode" and
         prior["path_id"] == "path_a", "PRIOR_PURPOSE_FACT")
    need(selected["object_identity"] == old["object_identity"] == instance["object_identity"] and
         selected["canonical_slot_id"] == old["canonical_slot_id"] == instance["material_slot_id"] and
         str(selected["native_material_id"]) == old["native_material_id"] and
         selected["native_material_unique_id"] == old["native_material_unique_id"] and
         selected["quantity_grain"] == old["quantity_grain"] == "wall_material_aggregate" and
         old["capture_ref"]["bytes"] == human["capture_ref"]["bytes"] and
         old["capture_ref"]["sha256"] == human["capture_ref"]["sha256"], "ORIGINAL_MAPPING_IDENTITY_VERSION_SLOT")
    need(old["accepted_quantity_use"] == "actual_native_aggregate_volume_for_this_explicit_generic_or_proxy_per_instance_screening_scenario" and
         old["numeric_operation_intent"] == "existing_normalized_intensity_f_unit_times_actual_Q_once" and
         old["quantity_unit"] == old["source_reference_unit"] == "m3" and
         old["source_intensity_interface_unit"] == "kgCO2eq/m3" and
         old["exact_product_or_source_volume_equivalence_proven"] is False and
         old["layer_quantity"] is None and old["functional_denominator"] is None,
         "PRIOR_LIMITED_GENERIC_NATIVE_SOURCE_SCOPE")

    wrapper_raw = raw(use["representation_ref"], "snapshot")
    receiver_raw = raw(use["receiver_snapshot_ref"], "source_preimage")
    quantity_raw = raw(use["original_quantity_ref"], "source_preimage")
    binding_raw = raw(use["occurrence_binding_ref"], "source_preimage")
    wrapper, receiver = _object(wrapper_raw, "representation"), _object(receiver_raw, "receiver")
    quantity, binding = _object(quantity_raw, "native_quantity"), _object(binding_raw, "occurrence_binding")
    need(use["representation_ref"] == packet["snapshot"] == document["bim"] ==
         instance["quantity_reconciliation"]["source_quantity"]["snapshot_ref"], "EXACT_SNAPSHOT_ROLE")
    need(wrapper["schema_version"] == "mas-native-quantity-representation/0.1-source-proposed" and
         wrapper["state"] == "REPRESENTATION_ONLY_NOT_ORIGINAL_OR_ACCEPTED_SNAPSHOT" and
         wrapper["original_receiver_snapshot_ref"] == pin(use["receiver_snapshot_ref"]) and
         wrapper["original_quantity_ref"] == pin(use["original_quantity_ref"]) and
         wrapper["original_occurrence_binding_ref"] == pin(use["occurrence_binding_ref"]) and
         wrapper["native_numeric_tokens_copied_without_arithmetic"] is True and
         wrapper["occurrence_mapping_authenticated"] is False and
         wrapper["accepted_capture_association"] is None and wrapper["scientific_input_raw"] is None and
         all(wrapper.get(k) is False for k in ("scientific_ready", "accepted_snapshot_created", "quantity_accepted",
              "current_activation", "production_consumption_allowed", "release_admitted", "reader_qualification_created",
              "new_machine_input_allowed", "method_qualified", "producer_qualified", "HTTP_called", "ENV_called", "Store_called")),
         "REPRESENTATION_ORIGINAL_RAW_ASSOCIATIONS")
    need(receiver["schema_version"] == "mas-same-callback-readonly-observation/0.1-source-proposed" and
         receiver["snapshot_kind"] == "LOCAL_SERIALIZED_OBSERVATION_NOT_ACCEPTED_MODEL_SNAPSHOT" and
         all(receiver.get(k) is False for k in ("scientific_ready", "actual_Store_READ", "qualification_created", "model_write_performed")) and
         all(receiver.get(k) is None for k in ("accepted_capture_association", "scientific_input_association", "sealed_result_association")),
         "ORIGINAL_RECEIVER_KIND")
    need(base64.b64decode(receiver["original_quantity_raw_base64"], validate=True) == quantity_raw and
         receiver["original_quantity_bytes"] == len(quantity_raw) and
         receiver["original_quantity_sha256"] == _sha(quantity_raw), "SAME_CALLBACK_ORIGINAL_QUANTITY_BYTES")
    need(quantity["schema_version"] == "mas-host-readonly-capture/1.0" and
         all(quantity.get(k) is False for k in ("model_write_performed", "assessment_input_ready", "scientific_ready",
              "formal_search_runtime_enabled", "runtime_authorization_created")), "NATIVE_QUANTITY_KIND")
    geometry = receiver["geometry"]
    need(quantity["document"]["project_information_unique_id"] == geometry["project_information_unique_id"] ==
         human["model_document"]["project_information_unique_id"] and
         quantity["document"]["actual_path"] == geometry["actual_document_path"] == human["model_document"]["actual_path"] and
         quantity["wall"]["wall"]["unique_id"] == geometry["original_identity"]["WallUniqueId"] == human["wall_identity"]["unique_id"],
         "DOCUMENT_WALL_GEOMETRY_UID_JOIN")
    need(binding["schema_version"] == "mas-native-quantity-occurrence-binding/0.1-source-proposed" and
         set(binding) == {"schema_version", "records"}, "OCCURRENCE_BINDING_KIND")
    represented = row_at(wrapper, use["representation_pointer"], "/records")
    origin = represented["native_origin"]
    occurrence_origin = represented["occurrence_origin"]
    need(origin["quantity_ref"] == pin(use["original_quantity_ref"]) and
         occurrence_origin["binding_ref"] == pin(use["occurrence_binding_ref"]) and
         occurrence_origin["review_authenticated"] is False, "ORIGIN_RAW_ROLES")
    occurrence_pointer = occurrence_origin["occurrence_id_pointer"]
    need(occurrence_pointer.endswith("/occurrence_id"), "OCCURRENCE_POINTER")
    occurrence_row = row_at(binding, occurrence_pointer[:-len("/occurrence_id")], "/records")
    index = occurrence_row["material_aggregate_index"]
    need(type(index) is int and index >= 0, "NATIVE_ROW_INDEX")
    prefix = "/wall/material_aggregates/" + str(index)
    native = _pointer(quantity, prefix)
    need(origin["material_identity_pointer"] == prefix + "/material" and
         origin["value_pointer"] == prefix + "/volume/conversion/converted_value" and
         origin["machine_unit_pointer"] == prefix + "/volume/conversion/destination_unit_label", "NATIVE_EXACT_POINTERS")
    need(occurrence_row["project_information_unique_id"] == human["model_document"]["project_information_unique_id"] and
         occurrence_row["wall_unique_id"] == human["wall_identity"]["unique_id"] and
         occurrence_row["native_material_id"] == native["material"]["native_element_id_value"] == selected["native_material_id"] and
         occurrence_row["native_material_unique_id"] == native["material"]["unique_id"] == selected["native_material_unique_id"] and
         occurrence_origin["owner_review_refs"] == occurrence_row["owner_review_refs"], "NATIVE_MATERIAL_OCCURRENCE_JOIN")
    need(len([r for r in binding["records"] if r["occurrence_id"] == occurrence_row["occurrence_id"]]) == 1 and
         len([r for r in binding["records"] if r["material_aggregate_index"] == index]) == 1, "UNIQUE_OCCURRENCE_NATIVE_ROW")
    volume = native["volume"]
    need(native["quantity_scope"] == represented["quantity_grain"] == "wall_material_aggregate" and
         native["paint_included"] is False and volume["state"] == "available" and
         volume["error"] is None and volume["reason_code"] is None and
         volume["api_origin"] == "Element.GetMaterialVolume(actual non-paint materialId)" and
         volume["conversion"]["api"] == "UnitUtils.ConvertFromInternalUnits" and
         volume["conversion"]["destination_unit_label"] == "m3", "AVAILABLE_NATIVE_VOLUME")
    actual = represented["source_quantity"]
    source = instance["quantity_reconciliation"]["source_quantity"]
    need(_canonical(actual["value"]) == _canonical(_pointer(quantity, origin["value_pointer"])) and
         _decimal(source["value"], subject, nonnegative=True) == _decimal(actual["value"], subject, nonnegative=True) and
         source["machine_unit"] == actual["machine_unit"] == _pointer(quantity, origin["machine_unit_pointer"]) == "m3" and
         source["occurrence_id"] == actual["occurrence_id"] == _pointer(binding, occurrence_pointer), "FRESH_QUANTITY_OCCURRENCE_VALUES")
    need(use["source_quantity_binding"] == {
        "value_pointer": use["representation_pointer"] + "/source_quantity/value",
        "machine_unit_pointer": use["representation_pointer"] + "/source_quantity/machine_unit",
        "occurrence_id_pointer": use["representation_pointer"] + "/source_quantity/occurrence_id"}, "SOURCE39_POINTER_BINDING")
    return {"evidence_kind": PROJECT_MAPPING_USE_SCHEMA,
        "human_selection_ref": use["human_selection_ref"], "human_selection_pointer": use["human_selection_pointer"],
        "original_human_selection_fact_replayed": True, "human_signature_authenticated": False,
        "prior_purpose_ref": use["prior_quantity_purpose_ref"], "prior_purpose_pointer": use["prior_quantity_purpose_pointer"],
        "prior_source_scope_data": {k: old[k] for k in ("accepted_quantity_use", "numeric_operation_intent",
            "source_facts_ref", "source_facts_pointer", "source_reference_flow_ref", "source_reference_unit",
            "source_intensity_interface_unit", "exact_product_or_source_volume_equivalence_proven", "layer_quantity", "functional_denominator")},
        "prior_scientific_limits": prior["scientific_limits"],
        "prior_quantity_values_reused": False, "fresh_quantity_accepted": False,
        "fresh_association_refs": {k: use[k] for k in ("representation_ref", "receiver_snapshot_ref", "original_quantity_ref", "occurrence_binding_ref")},
        "source_quantity_binding": use["source_quantity_binding"], "scope": use["scope"],
        "request_sha256": use["request_sha256"], "remaining_gate": "ORIGINAL_SOURCE13_FIXED_BINDING_AND_ROOT_CLOSED17_FRESH_USE_ACCEPTANCE",
        **dict(NO_GRANTS)}


def _mapping_use(use, instance, document, request, packet, by_key, refs, schema):
    if use.get("schema_version") == PROJECT_MAPPING_USE_SCHEMA:
        return _project_mapping_use(use, instance, document, request, packet, by_key, refs, schema)
    return _review_use(use, instance["object_identity"], by_key, refs,
                       schema, instance["slot_instance_id"] + ".mapping_review_ref")



def _input_join(document, scientific_input_raw, request, request_raw, packet_raw,
                packet, by_key, refs, schema, reader_data):
    _validate(document, schema, "scientific_input")
    _need(document["schema_version"] == INPUT_SCHEMA and
          document["scientific_packet_sha256"] == _sha(packet_raw) and
          document["request_sha256"] == _sha(request_raw) and
          document["request_id"] == request["request_id"] and
          document["operation_id"] == request["operation_id"] and
          document["scope_binding"] == packet["scope_binding"] and
          all(document[key] == request["scope"][key] for key in
              ("case_id", "mode_session_id", "component_id", "mode_id", "path_id")),
          "SCIENTIFIC_INPUT_EXACT_REQUEST_SCOPE_AND_RAW_JOIN")
    _need(document["transport"] == reader_data["transport_binding"] and
          document["scientific_projection"] == packet["projection_ref"] and
          document["method"] == packet["method"],
          "SCIENTIFIC_INPUT_EXACT_PACKET_TRANSPORT_METHOD_JOIN")
    _ref_raw(document["scientific_projection"], by_key, refs, ("scientific_projection",))
    _need(document["bim"] == packet["snapshot"] and
          document["raw_snapshot_sha256"] == _sha(_ref_raw(document["bim"], by_key, refs, ("snapshot",))),
          "SCIENTIFIC_INPUT_ORIGINAL_BIM_SNAPSHOT_JOIN")
    area_use = _reference_area_use(document)
    if not area_use["unnormalized_per_instance_use"]:
        _snapshot_quantity(document["reference_area"], packet, by_key, refs, "reference_area", positive=True)
    ids, quantity_observations = set(), []
    for index, instance in enumerate(document["instances"]):
        instance_id = instance["slot_instance_id"]
        _need(instance_id not in ids, "DUPLICATE_SLOT_INSTANCE_ID", instance_id)
        ids.add(instance_id)
        matching = [record for record in reader_data["records"]
                    if record["record_id"] == instance["member_record_id"]]
        _need(len(matching) == 1, "INSTANCE_FULL_LIBRARY_RECORD_ID_JOIN", instance_id)
        record = matching[0]
        _need(instance["material_slot_id"] == record["canonical_slot_id"] and
              instance["object_identity"] == record["object_identity"] and
              instance["physical_specification"] == record["physical_specification"] and
              instance["source_identity"] == record["source_identity"] and
              instance["factors"] == record["factors"],
              "INSTANCE_FULL_BUSINESS_PHYSICAL_SOURCE_FACTOR_JOIN", instance_id)
        projection = _object(_ref_raw(packet["projection_ref"], by_key, refs), "projection")
        source_record = next(item for item in projection["records"]
                             if item["record_id"] == instance["member_record_id"])
        _need(instance["native_source_sha256"] == source_record["native_source_ref"]["sha256"] and
              instance["owner_source_view_sha256"] == source_record["owner_source_view_ref"]["sha256"],
              "INSTANCE_NATIVE_OWNER_RAW_HASH_ROLE_JOIN", instance_id)
        _ref_raw(instance["selected_observation"], by_key, refs)
        quantity = instance["quantity_reconciliation"]
        _snapshot_quantity(quantity["source_quantity"], packet, by_key, refs, instance_id)
        converted = _decimal(quantity["converted_quantity"], instance_id + ".converted", nonnegative=True)
        count = _decimal(quantity["declared_unit_count"], instance_id + ".count", nonnegative=True)
        source_amount = _decimal(quantity["source_quantity"]["value"], instance_id + ".source", nonnegative=True)
        _need((source_amount == 0 and converted == 0 and count == 0) or
              (source_amount > 0 and converted > 0 and count > 0),
              "EXPLICIT_ZERO_OR_POSITIVE_QUANTITY_DOMAIN_REQUIRED", instance_id)
        _need(quantity["declared_reference_flow"] == record["declared_reference_flow"],
              "QUANTITY_EXACT_DECLARED_SOURCE_REFERENCE_FLOW_JOIN", instance_id)
        _decimal(quantity["declared_reference_flow"]["value"], instance_id + ".reference_flow", positive=True)
        _need(quantity["interpretation"]["input_snapshot_sha256"] == document["raw_snapshot_sha256"],
              "CONVERTED_QUANTITY_INTERPRETATION_SNAPSHOT_JOIN", instance_id)
        for parameter in quantity["parameters"]:
            _ref_raw(parameter, by_key, refs)
        for interpretation in (quantity["source_quantity"]["interpretation"], quantity["interpretation"]):
            if interpretation["basis"] != "actual_frozen_native_material_quantity":
                _need(bool(quantity["parameters"]) and bool(interpretation["limitations"]),
                      "DERIVED_PROXY_EXACT_PARAMETER_REFS_AND_LIMITS_REQUIRED", instance_id)
        uses = {name: _review_use(instance[name], instance["object_identity"], by_key, refs,
                    schema, instance_id + "." + name)
                for name in ("owner_review_ref", "applicability_review_ref")}
        uses["mapping_review_ref"] = _mapping_use(instance["mapping_review_ref"], instance,
            document, request, packet, by_key, refs, schema)
        quantity_observations.append({
            "slot_instance_id": instance_id, "physical_node_id": instance["physical_node_id"],
            "member_record_id": instance["member_record_id"],
            "quantity_pointer": "/instances/" + str(index) + "/quantity_reconciliation",
            "original_quantity": quantity, "declared_review_observations": uses,
            "converted_quantity_unit": None,
            "converted_quantity_unit_status": "EXPLICIT_OWNER_ADAPTER_BINDING_REQUIRED",
            "active_numeric_use": "NOT_AUTHENTICATED; ZERO_IS_EXPLICIT_DATA_NOT_MISSING",
            "quantity_arithmetic_performed": False, "impact_value": None,
        })
    coverage = document["coverage"]
    sets = [set(coverage[key]) for key in
            ("expected_part_ids", "data_replayed_part_ids", "unrepresented_part_ids")]
    _need(all(len(coverage[key]) == len(value) for key, value in zip(
        ("expected_part_ids", "data_replayed_part_ids", "unrepresented_part_ids"), sets)),
        "DUPLICATE_COVERAGE_PART_ID")
    _need(not (sets[1] & sets[2]) and sets[0] == sets[1] | sets[2],
          "DECLARED_COVERAGE_PARTITION_JOIN")
    for ref in coverage["explicit_absence_data"]:
        _ref_raw(ref, by_key, refs)
    return {"scientific_input_raw_sha256": _sha(scientific_input_raw),
            "instance_count": len(document["instances"]),
            "instances": quantity_observations, "coverage": coverage,
            "typed_missing": document["typed_missing"],
            "baseline_predecessor": None, "baseline_delta": None,
            "reference_area_use": area_use,
            "same_slot_library_alternatives_auto_selected_as_layers": False,
            "selection_mapping_review_authenticated": False,
            "absolute_GWP": None, "whole_wall_claim_allowed": False}


def inspect_first_wall_scientific_intake_source_proposed(
        packet_raw, *, request_raw, release_input_items, selected_profile_raw,
        selected_schema_raw, scientific_input_raw=None):
    """Public pure inspection; no protected scope, getter, ENV or Store calls."""
    request, packet, by_key = _request_join(packet_raw, request_raw, release_input_items)
    _, schema = _selected(selected_profile_raw, selected_schema_raw)
    try:
        reader = inspect_material_scientific_projection_source_proposed(
            packet_raw, release_input_items=release_input_items,
            selected_profile_raw=selected_profile_raw, selected_schema_raw=selected_schema_raw)
    except MaterialScientificSourceUnavailable as original:
        raise ScientificIntakeUnavailable(
            packet_raw, request_raw, release_input_items,
            original_reader_unavailable=original) from original
    input_observation = {"status": "not_supplied", "value": None,
                         "reason": "ORIGINAL_SCIENTIFIC_INPUT_AND_QUANTITY_NOT_SUPPLIED"}
    if scientific_input_raw is not None:
        document = _object(_raw(scientific_input_raw, "scientific_input"), "scientific_input")
        input_observation = _input_join(document, scientific_input_raw, request, request_raw,
            packet_raw, packet, by_key, packet["raw_refs"], schema, reader.to_data())
    observed = {
        "schema_version": OBSERVATION_SCHEMA, "status": "SOURCE_PROPOSED_DATA_JOINED_NOT_QUALIFIED",
        "scope": request["scope"], "request_id": request["request_id"],
        "operation_id": request["operation_id"], "request_raw_sha256": _sha(request_raw),
        "scientific_packet_raw_sha256": _sha(packet_raw),
        "original_input_item_count": len(release_input_items),
        "original_tuple_and_bytes_retained": True,
        "scope_lease_FD_association": "NOT_OBSERVED_BY_PURE_INTAKE",
        "reader_observation": reader.to_data(), "scientific_input": input_observation,
        "contract_hash_owner_acceptance": "NOT_AUTHENTICATED",
        "method_owner_eligibility": "NOT_DELIVERED",
        "missing_production_seams": required_production_seams(),
        "Store_called": False, "Root_called": False, "ENV_called": False, **dict(NO_GRANTS),
    }
    return ScientificIntakeObservation(packet_raw, request_raw, release_input_items,
        scientific_input_raw, reader, _canonical(observed))


def consume_first_wall_scientific_packet(packet_raw, *, request_raw, release_input_items):
    """Keep the original production-shaped three arguments, with precise absence.

    The supplied packet's selected-profile hash is DATA, not an authenticated
    current selection. This module is not adopted as C4/BODY/W17 and cannot create
    or retrieve the missing original owning profile/Reader/admission association.
    Source implementation of the pure Reader remains callable independently.
    """
    _request_join(packet_raw, request_raw, release_input_items)
    raise ScientificIntakeUnavailable(packet_raw, request_raw, release_input_items)


def required_production_seams():
    return [
        {"seam": "originalBinding02_same_scope_current_phase_lease_and_raw_getter_tuple",
         "status": "owner_integration_not_delivered"},
        {"seam": "current_owner_authenticated_profile_schema_and_reader_local_admission",
         "status": "not_delivered"},
        {"seam": "original_root_get_first_wall_scientific_evidence_v1",
         "status": "actual_Source_admission_and_return_contract_pending"},
        {"seam": "actual_ENV_method_producer_precision_claim_comparability",
         "status": "not_delivered"},
        {"seam": "frozen_native_or_scoped_derived_quantity_and_explicit_conversion_unit",
         "status": "not_delivered"},
    ]


__all__ = ["ScientificIntakeRefusal", "ScientificIntakeUnavailable",
           "ScientificIntakeObservation", "inspect_first_wall_scientific_intake_source_proposed",
           "consume_first_wall_scientific_packet", "required_production_seams",
           "inspect_first_wall_reference_area_use_source_proposed"]
