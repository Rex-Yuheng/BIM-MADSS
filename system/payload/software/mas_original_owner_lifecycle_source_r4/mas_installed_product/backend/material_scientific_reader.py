"""Root R3 scientific-family Reader Source proposal; ordinary DATA inspection.

Exact selected 0.6 profile/schema bytes are required; 0.2 scientific wires stay unchanged. Local schema structure,
raw pins and full variable member/identity joins are not Source/caller/admission,
human review or numerical method qualification. No path is opened or selected
from a sibling, no Store/provider created, and no impact is calculated.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256
import json
from types import MappingProxyType
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from .scientific_path_token_mapper import (
    map_scientific_path_token_source_proposed,
)

PROFILE_ID = "material_path_a_native_scientific_input"
PROFILE_VERSION = "0.6-source-proposed"
PROFILE_RAW_PIN = (18722, "b62ca125cd238925b868d2f7ea57680ddfbbcab4b700070bf687b6de14b6399d")
SCHEMA_RAW_PIN = (185256, "d2aca63c78e4d4bb996989b740c668fe08a8834042c6016d1e8d6728f4740dd0")
PACKET_SCHEMA = "mas-first-wall-scientific-packet/0.2-source-proposed"
PROJECTION_SCHEMA = "construction-material-path-a-scientific-projection/0.2-source-proposed"
INPUT_SCHEMA = "mas-first-wall-scientific-input/0.2-source-proposed"
OBSERVATION_SCHEMA = "mas-root-r3-scientific-reader-observation/0.2-source-proposed"
NO_GRANTS = MappingProxyType({
    "scientific_ready": False, "release_admitted": False,
    "qualified_reader_created": False, "production_consumption_allowed": False,
    "current_activation": False, "new_machine_input_allowed": False,
    "formal_search_enabled": False, "owner_authentication_performed": False,
})
ARTIFACT_RAW_ROLES = MappingProxyType({
    "source_payload": ("source_preimage",),
    "member": ("member",), "format_interface": ("source_preimage",),
    "owner_review": ("review_record",), "nonrevocation": ("source_preimage",),
    "member_index": ("index",), "scientific_projection": ("scientific_projection", "source_preimage"),
    "physical_subject": ("source_preimage",),
})

EXACT_PLASTER_POLICY_RAW_PIN = (
    50259, "d9eec1b4dafac9050904492a220591de637130354517b981a6c03eb8a36c0a02",
)
EXACT_PLASTER_POLICY_POINTER = "/time_and_source_locks/environmental/material_path_a_exact_source_use_exceptions"
EXACT_OUTPUT_UNIT_RAW_PIN = (
    4575, "2ca765b552ba0311bd598a7b52fe1c1ee6929710937b8caed9b08b665dfcc4d7",
)
EXACT_OUTPUT_UNIT_POINTER = "/output_units/environmental_impact"


class MaterialScientificReaderRefusal(ValueError):
    def __init__(self, code, subject="", original_error=None):
        self.code, self.subject, self.original_error = code, subject, original_error
        super().__init__(code + (":" + subject if subject else ""))


def _need(condition, code, subject=""):
    if not condition:
        raise MaterialScientificReaderRefusal(code, subject)


class _LexicalDecimal(Decimal):
    """Lossless JSON number DATA token, not accepted working precision."""
    def __new__(cls, token):
        result = super().__new__(cls, token)
        result.source_lexeme = token
        return result


def _pairs(rows):
    value = {}
    for key, item in rows:
        _need(key not in value, "DUPLICATE_JSON_KEY", key)
        value[key] = item
    return value


def _constant(token):
    raise MaterialScientificReaderRefusal("NONSTANDARD_JSON_NUMBER", token)


def _raw(raw, subject):
    _need(type(raw) is bytes and bool(raw), "ORIGINAL_NONEMPTY_BYTES_REQUIRED", subject)
    return raw


def _object(raw, subject):
    value = json.loads(_raw(raw, subject).decode("utf-8", errors="strict"),
                       object_pairs_hook=_pairs, parse_float=_LexicalDecimal,
                       parse_constant=_constant)
    _need(type(value) is dict, "JSON_OBJECT_REQUIRED", subject)
    return value


def _canonical(value, single_lf=True):
    # Profile R3 explicitly distinguishes exact-decimal, single-LF subject hashes
    # from raw bytes and old float/no-LF0.1 projections. No float is admitted here.
    def emit(item):
        if isinstance(item, _LexicalDecimal):
            _need(item.is_finite(), "FINITE_SOURCE_NUMBER_REQUIRED")
            return item.source_lexeme
        if type(item) is Decimal:
            _need(item.is_finite(), "FINITE_SOURCE_NUMBER_REQUIRED")
            return str(item)
        if type(item) is dict:
            _need(all(type(key) is str for key in item), "STRING_JSON_KEYS_REQUIRED")
            return "{" + ",".join(emit(key) + ":" + emit(item[key]) for key in sorted(item)) + "}"
        if type(item) in (list, tuple):
            return "[" + ",".join(emit(child) for child in item) + "]"
        _need(type(item) in (str, int, bool, type(None)), "LOSSLESS_JSON_DATA_REQUIRED")
        return json.dumps(item, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return (emit(value) + ("\n" if single_lf else "")).encode("utf-8")


def _sha(raw):
    return sha256(raw).hexdigest()


def _decimal(value, subject, positive=False, nonnegative=False):
    _need(type(value) in (str, int, Decimal, _LexicalDecimal) and type(value) is not bool,
          "SOURCE_DECIMAL_REQUIRED", subject)
    result = Decimal(value)
    _need(result.is_finite() and (not positive or result > 0) and
          (not nonnegative or result >= 0), "FINITE_VALID_SOURCE_DECIMAL_REQUIRED", subject)
    return result


def _selected(profile_raw, schema_raw):
    for raw, pin, label in ((profile_raw, PROFILE_RAW_PIN, "profile"),
                            (schema_raw, SCHEMA_RAW_PIN, "schema")):
        _raw(raw, label)
        _need((len(raw), _sha(raw)) == pin, "EXACT_ROOT_R3_SELECTION_RAW_PIN_REQUIRED", label)
    profile, schema = _object(profile_raw, "profile"), _object(schema_raw, "schema")
    _need(profile["profile_id"] == PROFILE_ID and profile["profile_version"] == PROFILE_VERSION,
          "EXACT_ROOT_R3_PROFILE_REQUIRED")
    # The pinned Root schema embeds its original unified review definitions
    # but retains one fixed URN. Resolve that exact selected URI locally only.
    # This in-memory structural view never changes the retained original raw.
    def local_copy(value):
        if type(value) is dict:
            result = {key: local_copy(item) for key, item in value.items()}
            if "$ref" in result:
                ref = result["$ref"]
                if ref == "urn:structure:unified-owner-review:1.0":
                    result["$ref"] = "#/$defs/review_unified_review"
                else:
                    _need(type(ref) is str and ref.startswith("#/"),
                          "PINNED_LOCAL_SCHEMA_REFERENCE_REQUIRED")
            return result
        if type(value) is list:
            return [local_copy(item) for item in value]
        return value
    return profile, local_copy(schema)


def _validate(value, schema, definition):
    local = {"$schema": schema["$schema"], "$ref": "#/$defs/" + definition,
             "$defs": schema["$defs"]}
    try:
        Draft202012Validator(local).validate(value)
    except ValidationError as original:
        raise MaterialScientificReaderRefusal(
            "ROOT_R3_LOCAL_SCHEMA_STRUCTURE_REFUSAL", definition, original) from original


class MaterialScientificSourceUnavailable(MaterialScientificReaderRefusal):
    """Scoped missing scientific input after limited source DATA fidelity."""
    def __init__(self, code, subject, available_source_facts_raw):
        super().__init__(code, subject)
        self.available_source_facts_raw = _raw(
            available_source_facts_raw, "available_source_facts")


LIMITED_NATIVE_JSON_SOURCE_VERSION = "col-material-limited-native-json-observation/0.3-source-candidate"
LIMITED_NATIVE_MAPPING_PIN = (
    129810, "ad88ae41af53a06d1f5be4797b5fafef1ea9d767104eef392c37b470c2e71994",
)


def _limited_subject(ref, by_key, refs):
    raw = _file_raw(ref["file"], by_key, refs,
                    ("source_preimage", "owner_source_view", "native_source_record"))
    return _pointer(_object(raw, "limited_source_subject"), ref["pointer"])


def _limited_native_source_fidelity(source, record, by_key, refs, native_raw):
    # Port only the exact owning R5 limited literal branch. This does not
    # import a Structure runtime, authenticate a review, or create admission.
    environment = source["environment"]
    indicator = environment["native_total_indicator"]
    binding = indicator["literal_binding_ref"]
    _need((binding["file"]["bytes"], binding["file"]["sha256"]) ==
          LIMITED_NATIVE_MAPPING_PIN, "LIMITED_EXACT_MAPPING_PIN_REQUIRED")
    _limited_subject(binding, by_key, refs)
    mapping_raw = _file_raw(binding["file"], by_key, refs,
        ("source_preimage", "owner_source_view", "native_source_record"))
    mapping = _object(mapping_raw, "limited_field_mapping")
    _need(mapping["record_kind"] ==
          "current_seven_formal_source_payload_field_mapping_candidate/1.0",
          "LIMITED_MAPPING_FAMILY_REQUIRED")
    matches = [(index, row) for index, row in enumerate(mapping["rows"])
               if row["object_identity"] == source["object_identity"] and
               row["canonical_slot_id"] == source["canonical_slot_id"]]
    _need(len(matches) == 1, "LIMITED_FULL_SOURCE_SCOPE_JOIN", record["record_id"])
    row_index, row = matches[0]
    owner = row["eight_ENV_branch_mapping"]
    root = "/rows/" + str(row_index) + "/eight_ENV_branch_mapping"
    def owner_ref(pointer):
        return {"file": binding["file"], "pointer": root + pointer}
    _need(binding == owner_ref("/native_total_indicator") and
          environment["source_identity"] == owner["source_identity"]["value"],
          "LIMITED_INDICATOR_DATASET_BINDING")
    owner_indicator = owner["native_total_indicator"]
    for field in ("name_source", "project_alias", "unit", "source_method_label",
                  "formal_indicator_id", "formal_indicator_id_state"):
        _need(indicator[field] == owner_indicator[field],
              "LIMITED_NATIVE_INDICATOR_LITERAL_JOIN", field)
    _need(indicator["formal_indicator_id"] is None and
          indicator["formal_indicator_id_state"] == "not_bound_in_reviewed_scope",
          "LIMITED_FORMAL_INDICATOR_MISSING_STATE")
    for field in ("method_uuid", "method_resource_version", "original_href"):
        missing = indicator[field]
        _need(field in owner_indicator["not_proven_fields"] and
              missing["value"] is None and
              missing["state"] == "not_bound_in_reviewed_scope" and
              type(missing["reason"]) is str and bool(missing["reason"]) and
              missing["binding_ref"] == binding,
              "LIMITED_FORMAL_METADATA_MISSING_STATE", field)
    evidence = environment["native_evidence"]
    available = owner["native_evidence"]["available"]
    _need(evidence["evidence_kind"] == "json_source_observation" and
          evidence["observation_format"] == available["format"] and
          evidence["observation_ref"] ==
          {"file": available["file"], "pointer": available["pointer"]},
          "LIMITED_JSON_OBSERVATION_BINDING")
    native_pin = evidence["observation_ref"]["file"]
    _need((len(native_raw), _sha(native_raw)) ==
          (native_pin["bytes"], native_pin["sha256"]),
          "NATIVE_SOURCE_ORIGINAL_PIN_JOIN", record["record_id"])
    _need(native_raw is _file_raw(native_pin, by_key, refs,
          ("native_source_record",)), "LIMITED_SAME_NATIVE_RAW_REQUIRED")
    native_value = _pointer(_object(native_raw, "native_JSON_observation"),
                            evidence["observation_ref"]["pointer"])
    factors = environment["factors"]
    _need(len(factors) == 1, "LIMITED_SINGLE_COMBINED_FACTOR_REQUIRED")
    factor, owner_factor = factors[0], owner["factors"]
    _need(factor["module"] == owner_factor["module"] == "A1-A3" and
          factor["source_label"] == owner_indicator["name_source"] and
          factor["project_alias"] == owner_indicator["project_alias"] and
          factor["value_literal"] == owner_factor["value_literal"] and
          factor["unit_source_native"] == owner_factor["unit"] == indicator["unit"] and
          factor["other_module_or_subindicator_addition"] is False and
          factor["literal_binding_ref"] == owner_ref("/factors") and
          factor["source_ref"] == evidence["observation_ref"],
          "LIMITED_COMBINED_FACTOR_LITERAL_UNIT_SCOPE")
    scientific_factor = record["factors"]["A1-A3"]
    factor_raw = _ref_raw(scientific_factor["source_ref"], by_key, refs,
                          ("native_source_record",))
    _need(factor_raw is native_raw and
          scientific_factor["source_subject_pointer"] == evidence["observation_ref"]["pointer"] and
          _decimal(native_value, "native_factor") ==
          _decimal(factor["value_literal"], "limited_factor_literal") ==
          _decimal(scientific_factor["factor_value"], "declared_combined_factor"),
          "LIMITED_NATIVE_FACTOR_SUBJECT_VALUE_JOIN", record["record_id"])
    _ref_raw(record["owner_source_view_ref"], by_key, refs, ("owner_source_view",))
    _ref_raw(record["declared_reference_flow"]["source_ref"], by_key, refs)
    flow = environment["declared_reference_flow"]
    _need(flow["source_ref"] == owner["declared_reference_flow"]["source_ref"] and
          factor["quantity_unit_ref"] == flow["source_ref"] and
          type(_limited_subject(flow["source_ref"], by_key, refs)) is dict,
          "LIMITED_QUANTITY_SOURCE_BINDING")
    compliance = environment["native_source_compliance"]
    _need(compliance["source_method_label"] ==
          owner["native_source_compliance"]["source_label"] and
          compliance["source_ref"] == owner_ref("/native_source_compliance") and
          compliance["method_equivalence"] == "not_established_by_source_observation" and
          compliance["additional_compliance_claim"] is False,
          "LIMITED_METHOD_LABEL_CLAIM_BOUNDARY")
    fields = environment["field_mapping_fact"]
    _need(fields["mapping_ref"] == owner_ref("/field_mapping_fact") and
          fields["source_native_fields_and_claims"] ==
          owner["field_mapping_fact"]["original_fields_and_claims"] and
          fields["cross_method_aggregation_or_comparison_created"] is False and
          fields["qualification_created"] is False and
          environment["fact_ref"] == evidence["observation_ref"],
          "LIMITED_SOURCE_FACT_CLAIM_SCOPE")
    # The selected owning implementation admits only an honest ref-only static
    # flow. A positive value needs its actual owning serialization/binding.
    _need(flow["state"] == "exact_source_reference_available_not_serialized" and
          flow["value"] is None and flow["quantity_unit"] is None,
          "LIMITED_SELECTED_STATIC_FLOW_IMPLEMENTATION_NOT_DELIVERED",
          record["record_id"])
    fact = {
        "schema_version": "mas-limited-native-source-facts/0.1-source-proposed",
        "status": "SOURCE_FACTS_REPLAYED_SCIENTIFIC_REFERENCE_FLOW_UNAVAILABLE",
        "record_id": record["record_id"], "object_identity": source["object_identity"],
        "canonical_slot_id": source["canonical_slot_id"],
        "source_identity": environment["source_identity"],
        "native_total_indicator": indicator, "native_evidence": evidence,
        "combined_A1_A3_factor": factor, "declared_reference_flow": flow,
        "native_source_raw_sha256": _sha(native_raw),
        "mapping_raw_sha256": _sha(mapping_raw),
        "source_lexical_precision_verified": False,
        "reference_only_state_is_not_a_material_core_or_cost_block": True,
        "impact_value": None, **dict(NO_GRANTS),
    }
    raise MaterialScientificSourceUnavailable(
        "SCIENTIFIC_REFERENCE_FLOW_NOT_SERIALIZED", record["record_id"],
        _canonical(fact))


EXPLICIT_NATIVE_JSON_SOURCE_VERSION = "col-material-limited-native-json-observation/0.4-source-candidate"
EXPLICIT_NATIVE_FLOW_CONNECTION_PIN = (
    31594, "8e7e1c91e0d07cf0a4106e323dfc5e4d3c7b03adfe345463e862573c053f52df",
)


def _explicit_native_reference_flow_fidelity(source, owner, mapping_binding,
                                             record, by_key, refs):
    """Replay source reference flow DATA; never supply an actual model quantity."""
    flow = source["environment"]["declared_reference_flow"]
    _need(type(flow) is dict and set(flow) == {
        "state", "value", "value_literal", "quantity_unit", "interpretation",
        "binding_ref", "native_reference_scope_ref", "value_ref", "unit_ref",
        "explicit_state_refs", "dataset_uuid_ref", "dataset_version_ref",
        "quantity_use_ref", "fullUse_ref"}, "EXPLICIT_FLOW_CLOSED_FIELDS")
    connection_ref = flow["binding_ref"]
    selected = _limited_subject(connection_ref, by_key, refs)
    _need((connection_ref["file"]["bytes"], connection_ref["file"]["sha256"]) ==
          EXPLICIT_NATIVE_FLOW_CONNECTION_PIN, "EXPLICIT_FLOW_CONNECTION_PIN_REQUIRED")
    connection_raw = _file_raw(connection_ref["file"], by_key, refs,
        ("source_preimage", "owner_source_view", "native_source_record"))
    connection = _object(connection_raw, "explicit_flow_connection")
    _need(connection["record_kind"] ==
          "COL_actual_inline_source_declared_reference_flow_and_parameter_connection/1.0",
          "EXPLICIT_FLOW_CONNECTION_FAMILY")
    _need((connection["mapping"]["bytes"], connection["mapping"]["sha256"]) ==
          (mapping_binding["file"]["bytes"], mapping_binding["file"]["sha256"]),
          "EXPLICIT_FLOW_MAPPING_PIN_JOIN")
    matches = [(index, row) for index, row in enumerate(connection["rows"])
               if row["object_identity"] == source["object_identity"] and
               row["canonical_slot_id"] == source["canonical_slot_id"]]
    _need(len(matches) == 1, "EXPLICIT_FLOW_FULL_BUSINESS_SLOT_JOIN", record["record_id"])
    row_index, row = matches[0]
    _need(connection_ref["pointer"] == "/rows/" + str(row_index) and selected == row,
          "EXPLICIT_FLOW_CONNECTION_POINTER_JOIN")
    _need(row["dataset_identity"] == source["environment"]["source_identity"],
          "EXPLICIT_FLOW_DATASET_IDENTITY_JOIN")
    for name in ("native_reference_scope_ref", "value_ref", "unit_ref",
                 "explicit_state_refs", "dataset_uuid_ref", "dataset_version_ref",
                 "quantity_use_ref", "fullUse_ref"):
        _need(flow[name] == row[name], "EXPLICIT_FLOW_ORIGINAL_REF_JOIN", name)
    _need(flow["quantity_use_ref"] == owner["declared_reference_flow"]["source_ref"] and
          flow["fullUse_ref"] == owner["declared_reference_flow"]["fullUse_ref"],
          "EXPLICIT_FLOW_ORIGINAL_ROUTE_FULL_USE_JOIN")
    _need(flow["state"] == "explicit_source_flow_serialized_not_qualified" and
          flow["interpretation"] ==
          "existing_inline_source_reference_only_not_actual_model_quantity",
          "EXPLICIT_FLOW_STATIC_INTERPRETATION_REQUIRED")
    _need(type(flow["value_literal"]) is str and
          flow["value_literal"] == row["value_literal"],
          "EXPLICIT_FLOW_SERIALIZED_SOURCE_LITERAL_JOIN")
    full_use = _limited_subject(flow["fullUse_ref"], by_key, refs)
    route = _limited_subject(flow["quantity_use_ref"], by_key, refs)
    native = _limited_subject(flow["native_reference_scope_ref"], by_key, refs)
    _need(type(full_use) is dict and type(route) is dict and type(native) is dict,
          "EXPLICIT_FLOW_ORIGINAL_SCOPE_OBJECTS_REQUIRED")
    _need(full_use["object_identity"] == source["object_identity"] and
          full_use["canonical_slot_id"] == source["canonical_slot_id"] and
          full_use["quantity_use"] == route, "EXPLICIT_FLOW_FULL_USE_IDENTITY_ROUTE_JOIN")
    _need(type(flow["explicit_state_refs"]) is list, "EXPLICIT_FLOW_STATE_REF_LIST_REQUIRED")
    for ref in ([flow["native_reference_scope_ref"], flow["value_ref"], flow["unit_ref"],
                 flow["dataset_uuid_ref"], flow["dataset_version_ref"], flow["quantity_use_ref"]]
                + flow["explicit_state_refs"]):
        _need(ref["file"] == flow["fullUse_ref"]["file"] and
              ref["pointer"].startswith(flow["fullUse_ref"]["pointer"] + "/"),
              "EXPLICIT_FLOW_FULL_USE_POINTER_SCOPE")
    for ref in [flow["value_ref"], flow["unit_ref"]] + flow["explicit_state_refs"]:
        _need(ref["pointer"].startswith(flow["native_reference_scope_ref"]["pointer"] + "/"),
              "EXPLICIT_FLOW_NATIVE_POINTER_SCOPE")
    value = _limited_subject(flow["value_ref"], by_key, refs)
    unit = _limited_subject(flow["unit_ref"], by_key, refs)
    _need(_decimal(value, "native_reference_value", positive=True) ==
          _decimal(row["value"], "connection_reference_value", positive=True) ==
          _decimal(flow["value"], "serialized_reference_value", positive=True) ==
          _decimal(flow["value_literal"], "serialized_reference_literal", positive=True),
          "EXPLICIT_FLOW_NATIVE_VALUE_JOIN")
    _need(type(unit) is str and unit == row["quantity_unit"] == flow["quantity_unit"],
          "EXPLICIT_FLOW_NATIVE_UNIT_JOIN")
    for ref in flow["explicit_state_refs"]:
        _need(_limited_subject(ref, by_key, refs) == "known",
              "EXPLICIT_FLOW_NATIVE_STATE_NOT_KNOWN")
    _need(_limited_subject(flow["dataset_uuid_ref"], by_key, refs) ==
          row["dataset_identity"]["record_id"] and
          _limited_subject(flow["dataset_version_ref"], by_key, refs) ==
          row["dataset_identity"]["version"], "EXPLICIT_FLOW_NATIVE_DATASET_JOIN")
    # Existing scientific0.2 has a whole-raw source_ref, not a subject pointer.
    # Bind it to the exact original carrier of the native parent. The separate
    # old quantity_use/fullUse refs above are never substituted for that parent.
    scientific_flow = record["declared_reference_flow"]
    carrier = _file_raw(flow["native_reference_scope_ref"]["file"], by_key, refs,
        ("source_preimage", "owner_source_view", "native_source_record"))
    _need(_ref_raw(scientific_flow["source_ref"], by_key, refs,
          ("source_preimage", "owner_source_view", "native_source_record")) is carrier,
          "EXPLICIT_FLOW_SCIENTIFIC_ORIGINAL_CARRIER_JOIN", record["record_id"])
    _need(_decimal(scientific_flow["value"], "scientific_reference_value", positive=True) ==
          _decimal(value, "native_reference_value", positive=True) and
          scientific_flow["machine_unit"] == unit,
          "EXPLICIT_FLOW_SCIENTIFIC_VALUE_MACHINE_UNIT_JOIN", record["record_id"])
    return scientific_flow


def _limited_explicit_native_source_fidelity(source, record, by_key, refs, native_raw):
    # Port the exact owning explicit-flow branch separately. This does not
    # import a Structure runtime, authenticate a review, or create admission.
    environment = source["environment"]
    indicator = environment["native_total_indicator"]
    binding = indicator["literal_binding_ref"]
    _need((binding["file"]["bytes"], binding["file"]["sha256"]) ==
          LIMITED_NATIVE_MAPPING_PIN, "LIMITED_EXACT_MAPPING_PIN_REQUIRED")
    _limited_subject(binding, by_key, refs)
    mapping_raw = _file_raw(binding["file"], by_key, refs,
        ("source_preimage", "owner_source_view", "native_source_record"))
    mapping = _object(mapping_raw, "limited_field_mapping")
    _need(mapping["record_kind"] ==
          "current_seven_formal_source_payload_field_mapping_candidate/1.0",
          "LIMITED_MAPPING_FAMILY_REQUIRED")
    matches = [(index, row) for index, row in enumerate(mapping["rows"])
               if row["object_identity"] == source["object_identity"] and
               row["canonical_slot_id"] == source["canonical_slot_id"]]
    _need(len(matches) == 1, "LIMITED_FULL_SOURCE_SCOPE_JOIN", record["record_id"])
    row_index, row = matches[0]
    owner = row["eight_ENV_branch_mapping"]
    root = "/rows/" + str(row_index) + "/eight_ENV_branch_mapping"
    def owner_ref(pointer):
        return {"file": binding["file"], "pointer": root + pointer}
    _need(binding == owner_ref("/native_total_indicator") and
          environment["source_identity"] == owner["source_identity"]["value"],
          "LIMITED_INDICATOR_DATASET_BINDING")
    owner_indicator = owner["native_total_indicator"]
    for field in ("name_source", "project_alias", "unit", "source_method_label",
                  "formal_indicator_id", "formal_indicator_id_state"):
        _need(indicator[field] == owner_indicator[field],
              "LIMITED_NATIVE_INDICATOR_LITERAL_JOIN", field)
    _need(indicator["formal_indicator_id"] is None and
          indicator["formal_indicator_id_state"] == "not_bound_in_reviewed_scope",
          "LIMITED_FORMAL_INDICATOR_MISSING_STATE")
    for field in ("method_uuid", "method_resource_version", "original_href"):
        missing = indicator[field]
        _need(field in owner_indicator["not_proven_fields"] and
              missing["value"] is None and
              missing["state"] == "not_bound_in_reviewed_scope" and
              type(missing["reason"]) is str and bool(missing["reason"]) and
              missing["binding_ref"] == binding,
              "LIMITED_FORMAL_METADATA_MISSING_STATE", field)
    evidence = environment["native_evidence"]
    available = owner["native_evidence"]["available"]
    _need(evidence["evidence_kind"] == "json_source_observation" and
          evidence["observation_format"] == available["format"] and
          evidence["observation_ref"] ==
          {"file": available["file"], "pointer": available["pointer"]},
          "LIMITED_JSON_OBSERVATION_BINDING")
    native_pin = evidence["observation_ref"]["file"]
    _need((len(native_raw), _sha(native_raw)) ==
          (native_pin["bytes"], native_pin["sha256"]),
          "NATIVE_SOURCE_ORIGINAL_PIN_JOIN", record["record_id"])
    _need(native_raw is _file_raw(native_pin, by_key, refs,
          ("native_source_record",)), "LIMITED_SAME_NATIVE_RAW_REQUIRED")
    native_value = _pointer(_object(native_raw, "native_JSON_observation"),
                            evidence["observation_ref"]["pointer"])
    factors = environment["factors"]
    _need(len(factors) == 1, "LIMITED_SINGLE_COMBINED_FACTOR_REQUIRED")
    factor, owner_factor = factors[0], owner["factors"]
    _need(factor["module"] == owner_factor["module"] == "A1-A3" and
          factor["source_label"] == owner_indicator["name_source"] and
          factor["project_alias"] == owner_indicator["project_alias"] and
          factor["value_literal"] == owner_factor["value_literal"] and
          factor["unit_source_native"] == owner_factor["unit"] == indicator["unit"] and
          factor["other_module_or_subindicator_addition"] is False and
          factor["literal_binding_ref"] == owner_ref("/factors") and
          factor["source_ref"] == evidence["observation_ref"],
          "LIMITED_COMBINED_FACTOR_LITERAL_UNIT_SCOPE")
    scientific_factor = record["factors"]["A1-A3"]
    factor_raw = _ref_raw(scientific_factor["source_ref"], by_key, refs,
                          ("native_source_record",))
    _need(factor_raw is native_raw and
          scientific_factor["source_subject_pointer"] == evidence["observation_ref"]["pointer"] and
          _decimal(native_value, "native_factor") ==
          _decimal(factor["value_literal"], "limited_factor_literal") ==
          _decimal(scientific_factor["factor_value"], "declared_combined_factor"),
          "LIMITED_NATIVE_FACTOR_SUBJECT_VALUE_JOIN", record["record_id"])
    _ref_raw(record["owner_source_view_ref"], by_key, refs, ("owner_source_view",))
    _need(factor["quantity_unit_ref"] ==
          environment["declared_reference_flow"]["quantity_use_ref"],
          "EXPLICIT_FLOW_FACTOR_ORIGINAL_ROUTE_JOIN")
    flow = _explicit_native_reference_flow_fidelity(
        source, owner, binding, record, by_key, refs)
    compliance = environment["native_source_compliance"]
    _need(compliance["source_method_label"] ==
          owner["native_source_compliance"]["source_label"] and
          compliance["source_ref"] == owner_ref("/native_source_compliance") and
          compliance["method_equivalence"] == "not_established_by_source_observation" and
          compliance["additional_compliance_claim"] is False,
          "LIMITED_METHOD_LABEL_CLAIM_BOUNDARY")
    fields = environment["field_mapping_fact"]
    _need(fields["mapping_ref"] == owner_ref("/field_mapping_fact") and
          fields["source_native_fields_and_claims"] ==
          owner["field_mapping_fact"]["original_fields_and_claims"] and
          fields["cross_method_aggregation_or_comparison_created"] is False and
          fields["qualification_created"] is False and
          environment["fact_ref"] == evidence["observation_ref"],
          "LIMITED_SOURCE_FACT_CLAIM_SCOPE")
    for name in ("Von_lexical", "Bis_lexical", "EP_lexical", "Mittel_lexical"):
        _decimal(source["locked_internal_input"]["cost"][name],
                 "limited_native_cost." + name)
    return flow


def _items(items, refs):
    _need(type(items) is tuple and bool(items), "ORIGINAL_IMMUTABLE_RAW_TUPLE_REQUIRED")
    by_key = {}
    for row in items:
        _need(type(row) is tuple and len(row) == 2 and type(row[0]) is str and row[0],
              "ORIGINAL_RAW_PAIR_REQUIRED")
        key, raw = row
        _raw(raw, key)
        _need(key not in by_key, "ORIGINAL_RAW_KEY_DUPLICATE", key)
        by_key[key] = raw
    _need(type(refs) is list, "DECLARED_COMPLETE_RAW_REFS_REQUIRED")
    declared = tuple((ref["key"], ref["bytes"], ref["sha256"]) for ref in refs)
    actual = tuple((key, len(raw), _sha(raw)) for key, raw in items)
    _need(actual == declared, "COMPLETE_ORIGINAL_RAW_TUPLE_ORDER_AND_PIN_JOIN")
    return by_key


def _ref_raw(ref, by_key, refs, expected_roles=None):
    matches = [row for row in refs if row == ref]
    _need(len(matches) == 1 and ref["key"] in by_key, "DECLARED_RAW_REF_NOT_DELIVERED", ref["key"])
    if expected_roles is not None:
        _need(ref["role"] in expected_roles, "EXACT_RAW_ROLE_REQUIRED", ref["key"])
    return by_key[ref["key"]]


def _file_raw(ref, by_key, refs, roles):
    # Logical release path and protected raw key are distinct declarations. Do
    # not infer a filesystem path or fetch bytes. Ambiguous hash-role bindings
    # refuse; a future owning key/path association remains independently gated.
    matches = [row for row in refs if row["role"] in roles and
               (row["bytes"], row["sha256"]) == (ref["bytes"], ref["sha256"])]
    _need(len(matches) == 1, "UNAMBIGUOUS_DECLARED_FILE_RAW_PIN_ROLE_REQUIRED", ref["path"])
    return _ref_raw(matches[0], by_key, refs, roles)


def _pointer(document, pointer):
    _need(type(pointer) is str and (not pointer or pointer.startswith("/")),
          "EXACT_SUBJECT_POINTER_REQUIRED")
    current = document
    if pointer:
        for encoded in pointer[1:].split("/"):
            part = encoded.replace("~1", "/").replace("~0", "~")
            if type(current) is list:
                _need(part == "0" or (all("0" <= char <= "9" for char in part) and not part.startswith("0")),
                      "EXACT_ARRAY_POINTER_REQUIRED", pointer)
                index = int(part)
                _need(index < len(current), "SUBJECT_POINTER_NOT_FOUND", pointer)
                current = current[index]
            else:
                _need(type(current) is dict and part in current, "SUBJECT_POINTER_NOT_FOUND", pointer)
                current = current[part]
    return current


def _identity(value):
    keys = ("authority_namespace_id", "permanent_object_id", "option_version")
    _need(type(value) is dict and set(value) == set(keys) and
          all(type(value[key]) is str and value[key] for key in keys),
          "EXACT_CLOSED_BUSINESS_IDENTITY_REQUIRED")
    return tuple(value[name] for name in keys)


def _physical(value, by_key, refs):
    raw = _file_raw(value["physical_subject"], by_key, refs, ("source_preimage",))
    subject = _pointer(_object(raw, "physical_subject"), value["subject_pointer"])
    _need(_sha(_canonical(subject)) == value["physical_subject_sha256"],
          "PHYSICAL_SUBJECT_CANONICAL_HASH_JOIN", value["specification_id"])
    return (value["specification_id"], value["specification_version"],
            value["physical_subject_sha256"])


def _review_use(use, identity, by_key, refs, schema, subject, database_version=None):
    """Replay declared scope/content/claims; syntax never authenticates a human."""
    map_scientific_path_token_source_proposed(use["path_id"],
        source_domain="review_semantic", target_domain="MAS_wire")
    _need(len(set(use["fields_and_claims"])) == len(use["fields_and_claims"]),
          "DUPLICATE_REVIEWED_FIELDS_AND_CLAIMS", subject)
    matching = [ref for ref in refs if ref["key"] == use["raw_key"] and
                ref["role"] == "review_record"]
    _need(len(matching) == 1, "SCOPED_USE_REVIEW_RAW_REF_REQUIRED", subject)
    review_raw = _ref_raw(matching[0], by_key, refs, ("review_record",))
    review = _object(review_raw, "declared_review")
    _validate(review, schema, "review_unified_review")
    _need(review["review_id"] == use["record_id"] and
          review["mode_id"] == use["mode_id"] and review["path_id"] == use["path_id"] and
          review["issuer"]["owner_domain"] == use["owner"],
          "DECLARED_REVIEW_ID_MODE_PATH_JOIN", subject)
    scopes = [row for row in review["scope_items"] if row["scope_item_id"] == use["scope_item_id"]]
    _need(len(scopes) == 1, "DECLARED_REVIEW_SCOPE_EXACT_JOIN", subject)
    scope = scopes[0]
    binding = scope["binding"]
    _need(binding["mode_id"] == use["mode_id"] and binding["path_id"] == use["path_id"] and
          binding["object_identity"] == identity and
          binding["reviewed_content_hash"] == use["content_sha256"] and
          (database_version is None or binding["database_version"] == database_version) and
          set(use["fields_and_claims"]).issubset(set(scope["fields_and_claims"])),
          "DECLARED_REVIEW_CONTENT_IDENTITY_CLAIM_JOIN", subject)
    # reviewed_content_hash is its own owner-bound hash role, not an ENV or
    # physical-subject digest. A signature-shaped object supplies no credentials.
    return {"raw_sha256": _sha(review_raw), "record_id": review["review_id"],
            "scope_item_id": scope["scope_item_id"], "status": scope["status"],
            "reason": scope["reason"], "limits": scope["limits"],
            "reviewed_content_sha256": binding["reviewed_content_hash"],
            "human_signature_authenticated": False}

def _optional_source_preimage(pin, by_key, refs):
    matches = [ref for ref in refs if ref["role"] == "source_preimage" and
               (ref["bytes"], ref["sha256"]) == pin]
    if not matches:
        return None
    _need(len(matches) == 1, "EXACT_POLICY_SOURCE_PREIMAGE_UNAMBIGUOUS")
    return _ref_raw(matches[0], by_key, refs, ("source_preimage",))


def _policy_subject(ref, by_key, refs, roles):
    # Root policy ref grammar is immutable Source DATA, not a path to open.
    raw = _file_raw({"path": ref["repo_relative_path"], "bytes": ref["bytes"],
                     "sha256": ref["sha256"]}, by_key, refs, roles)
    return raw, _pointer(_object(raw, "exact_policy_subject"), ref["json_pointer"])


def _exact_plaster_source_use_facts(source, record, packet, manifest, by_key, refs):
    """Exact Source-only match; no current/adopted policy interface exists here."""
    raw = _optional_source_preimage(EXACT_PLASTER_POLICY_RAW_PIN, by_key, refs)
    if raw is None:
        return None  # The existing unrelated/default Source route is unchanged.
    policy = _pointer(_object(raw, "exact_plaster_policy"), EXACT_PLASTER_POLICY_POINTER)
    matches = [item for item in policy["items"]
               if item["object_identity"] == record["object_identity"]]
    if not matches:
        return None  # No extra subject, alias or policy inheritance.
    _need(len(matches) == 1, "EXACT_PLASTER_ONE_POLICY_SUBJECT")
    item = matches[0]
    applicability = policy["applicability"]
    _need(packet["scope_binding"]["dimensions"]["mode_id"] == applicability["mode_id"] ==
          "material_mode" and
          applicability["path_id"] == "path_a" and
          packet["scope_binding"]["dimensions"]["path_id"] == map_scientific_path_token_source_proposed(
              applicability["path_id"], source_domain="COL", target_domain="MAS_wire") and
          manifest["database_version"] == applicability["database_version"] ==
          "1.0.0", "EXACT_PLASTER_MATERIAL_PATH_A_DATABASE_SCOPE")
    _need(source["schema_version"] == EXPLICIT_NATIVE_JSON_SOURCE_VERSION and
          source["object_identity"] == record["object_identity"] == item["object_identity"] and
          source["canonical_slot_id"] == record["canonical_slot_id"] == item["catalogue"]["slot"] and
          source["environment"]["source_identity"] == record["source_identity"] and
          all(record["source_identity"][key] == item["source_identity"][key]
              for key in ("record_id", "version", "edition")) and
          record["source_identity"]["edition"] is None,
          "EXACT_PLASTER_FULL_ID_SLOT_UUID_VERSION")
    environment = source["environment"]
    native_factor = item["native_factor"]
    factor = environment["factors"][0]
    _need(len(environment["factors"]) == 1 and
          factor["value_literal"] == native_factor["value_literal"] and
          factor["unit_source_native"] == native_factor["raw_source_unit"] ==
          native_factor["machine_unit"] == "kgCO2eq/m3" and
          factor["module"] == native_factor["module"] == "A1-A3" and
          environment["native_total_indicator"]["formal_indicator_id"] is None and
          environment["native_total_indicator"]["formal_indicator_id_state"] ==
          native_factor["formal_indicator_id_state"] == "not_bound_in_reviewed_scope" and
          environment["native_source_compliance"]["source_method_label"] ==
          native_factor["method_source_label"] and
          environment["native_source_compliance"]["method_equivalence"] ==
          "not_established_by_source_observation" and
          environment["native_source_compliance"]["additional_compliance_claim"] is False,
          "EXACT_PLASTER_NATIVE_LITERAL_UNIT_METHOD_LIMIT")
    # Replay every original policy subject. These bytes and pointers are not
    # fabricated candidate values, filesystem selectors, or review credentials.
    subject_refs = {
        "source_candidate_member": item["source_candidate_member"],
        "fullUse": item["fullUse"]["file"],
        "native_factor": item["native_factor_evidence"]["file"],
        "explicit_source_reference_flow": item["explicit_source_reference_flow"],
        "quantity_use": item["quantity_declaration"]["source_ref"]["file"],
        **item["review"]["raw_pins"],
    }
    subject_pins = {}
    for name, ref in subject_refs.items():
        roles = (("review_record", "source_preimage") if name == "signed_original" else
                 ("native_source_record", "source_preimage") if name == "native_factor" else
                 ("source_preimage", "owner_source_view"))
        subject_raw, subject = _policy_subject(ref, by_key, refs, roles)
        subject_pins[name] = {"bytes": len(subject_raw), "sha256": _sha(subject_raw),
                              "pointer": ref["json_pointer"]}
        if name == "native_factor":
            _need(factor["source_ref"]["pointer"] == ref["json_pointer"] and
                  (factor["source_ref"]["file"]["bytes"],
                   factor["source_ref"]["file"]["sha256"]) ==
                  (ref["bytes"], ref["sha256"]) and
                  _decimal(subject, "policy_native_factor") ==
                  _decimal(factor["value_literal"], "source_native_factor"),
                  "EXACT_PLASTER_POLICY_NATIVE_FACTOR_POINTER_JOIN")
        elif name in ("fullUse", "quantity_use"):
            actual = environment["declared_reference_flow"][
                "fullUse_ref" if name == "fullUse" else "quantity_use_ref"]
            _need(actual["pointer"] == ref["json_pointer"] and
                  (actual["file"]["bytes"], actual["file"]["sha256"]) ==
                  (ref["bytes"], ref["sha256"]),
                  "EXACT_PLASTER_POLICY_FULL_USE_QUANTITY_POINTER_JOIN", name)
    declared = record["owner_review_ref"]
    review = item["review"]
    _need(declared["record_id"] == review["review_id"] and
          declared["scope_item_id"] == review["scope_item_id"] and
          set(declared["fields_and_claims"]).issubset(set(review["accepted_fields_and_claims"])),
          "EXACT_PLASTER_ORIGINAL_REVIEW_SCOPE_CLAIM_JOIN")
    return {
        "status": "EXACT_SOURCE_MATCH_ONLY_NOT_CURRENT_USE_ELIGIBILITY",
        "policy_source_raw_sha256": _sha(raw), "policy_pointer": EXACT_PLASTER_POLICY_POINTER,
        "policy_id": policy["policy_id"], "object_identity": item["object_identity"],
        "canonical_slot_id": item["catalogue"]["slot"], "source_identity": item["source_identity"],
        "original_subject_pins": subject_pins, "review_id": review["review_id"],
        "decision_id": review["decision_id"], "signature_id": review["signature_id"],
        "scope_item_id": review["scope_item_id"],
        "original_accepted_fields_and_claims": review["accepted_fields_and_claims"],
        "original_limits": review["limits"], "claim_ceiling": item["claim_ceiling"],
        "addressed_prerequisite_only": policy["replaces_only"],
        "edition": None, "local_batch_member_membership_state": "not_checked",
        "generic_proxy_source_scope_only": True, "actual_wet_product_equivalence_established": False,
        "current_policy_adoption": "NOT_DELIVERED_TO_THIS_READER",
        "policy_current_nonrevoked": "NOT_OBSERVED_BY_THIS_READER",
        "remaining_owner_authentication": "NOT_DELIVERED",
        "source_use_runtime_eligible": False, "owner_authentication_performed": False,
        **dict(NO_GRANTS),
    }


def _per_instance_output_unit_source_design(packet, by_key, refs):
    raw = _optional_source_preimage(EXACT_OUTPUT_UNIT_RAW_PIN, by_key, refs)
    if raw is None:
        return None
    original = _object(raw, "original_output_unit_source")
    unit = _pointer(original, EXACT_OUTPUT_UNIT_POINTER)
    # The original unit Source already fixes purpose/grain/null area/denominator.
    # Source37, not this packet-only Reader, checks the actual scientific input
    # and same frozen m3 quantity. No arithmetic or inferred quantity is added.
    return {
        "status": "EXACT_ROOT_OUTPUT_UNIT_SOURCE_DESIGN_NOT_SCIENTIFIC_QUALIFICATION",
        "source_raw_sha256": _sha(raw), "pointer": EXACT_OUTPUT_UNIT_POINTER,
        "declared_applicable_scope": original["scope"],
        "output_machine_unit": unit["machine_unit"],
        "output_human_display_unit": unit["human_display_unit"],
        "source_intensity_unit": unit["source_intensity_unit"],
        "actual_project_quantity_unit": unit["project_quantity_unit"],
        "operation": unit["operation"], "dimensional_expression": unit["dimensional_expression"],
        "original_reference_flow_role": unit["original_reference_flow_role"],
        "actual_per_instance_quantity_association": "NOT_OBSERVED_BY_SOURCE36_PACKET_ONLY_READER",
        "Source37_scientific_input_binding_required": True,
        "declared_reference_count_used_as_impact_multiplier": False,
        "density_or_area_multiplier_added": False, "arithmetic_performed": False,
        "impact_value": None, "D_netted_into_A1_A3": False,
        "economic_total": original["output_units"]["economic_total"],
        "official_source_machine_unit": unit["official_source_machine_unit"],
        "current_policy_or_method_authenticated": False, **dict(NO_GRANTS),
    }


@dataclass(frozen=True)
class MaterialScientificSelectionObservation:
    packet_raw: bytes
    original_input_items: tuple
    selected_profile_raw: bytes
    selected_schema_raw: bytes
    scientific_projection_raw: bytes
    member_raws: tuple
    observation_raw: bytes

    def to_data(self):
        return _object(self.observation_raw, "derived_reader_observation")

    def read_member(self, *, record_id, object_identity, physical_specification,
                    member_sha256):
        expected = (record_id, _identity(object_identity),
                    (physical_specification["specification_id"],
                     physical_specification["specification_version"],
                     physical_specification["physical_subject_sha256"]), member_sha256)
        matches = [row for row in self.member_raws if row[:4] == expected]
        _need(len(matches) == 1, "EXACT_MEMBER_FULL_IDENTITY_NOT_FOUND", record_id)
        raw = matches[0][4]
        _need(type(physical_specification) is dict and
              physical_specification == _object(raw, "selected_member")["physical_specification"],
              "EXACT_MEMBER_FULL_PHYSICAL_DECLARATION_REQUIRED", record_id)
        return raw


def inspect_material_scientific_projection_source_proposed(
        packet_raw, *, release_input_items, selected_profile_raw, selected_schema_raw):
    """Pure original DATA joins. Success creates no qualified Reader/admission."""
    profile, schema = _selected(selected_profile_raw, selected_schema_raw)
    packet = _object(packet_raw, "scientific_packet")
    _validate(packet, schema, "scientific_packet")
    _need(packet["schema_version"] == PACKET_SCHEMA and
          packet["profile_selection_sha256"] == PROFILE_RAW_PIN[1] and
          packet["schema_selection_sha256"] == SCHEMA_RAW_PIN[1],
          "PACKET_EXACT_ROOT_R3_SOURCE_SELECTION_JOIN")
    refs = packet["raw_refs"]
    by_key = _items(release_input_items, refs)
    for ref in refs:
        _ref_raw(ref, by_key, refs)
    envelope_rows = [ref for ref in refs if ref["role"] == "envelope"]
    _need(len(envelope_rows) == 1, "ONE_DECLARED_ENVELOPE_REQUIRED")
    envelope = _object(_ref_raw(envelope_rows[0], by_key, refs), "envelope")
    _validate(envelope, schema, "static_release_envelope")
    _need(envelope == packet["release"], "PACKET_ORIGINAL_ENVELOPE_JOIN")
    manifest_raw = _file_raw(envelope["source_manifest"], by_key, refs, ("manifest",))
    index_raw = _file_raw(envelope["source_index"], by_key, refs, ("index",))
    manifest, index = _object(manifest_raw, "manifest"), _object(index_raw, "index")
    _validate(manifest, schema, "static_release_manifest")
    _validate(index, schema, "static_member_index")
    common = ("mode_id", "release_id", "release_subject_id", "release_subject_version", "producer_commit")
    _need(all(envelope[key] == manifest[key] == index[key] for key in common),
          "TRANSPORT_FULL_RELEASE_IDENTITY_JOIN")
    _need(envelope["member_count"] == manifest["member_count"] == index["member_count"] ==
          len(index["members"]), "COMPLETE_VARIABLE_MEMBER_COUNT_JOIN")
    _need(envelope["member_set_sha256"] == manifest["member_set_sha256"] == index["member_set_sha256"],
          "DECLARED_TRANSPORT_MEMBER_SET_HASH_JOIN")
    _need(manifest["member_index"] == envelope["source_index"] and
          manifest["specification_ref"] == index["specification_ref"], "TRANSPORT_INDEX_SPECIFICATION_JOIN")
    projection_raw = _ref_raw(packet["projection_ref"], by_key, refs, ("scientific_projection",))
    projection = _object(projection_raw, "scientific_projection")
    _validate(projection, schema, "scientific_projection")
    _need(projection["schema_version"] == PROJECTION_SCHEMA and
          all(projection[key] == envelope[key] for key in ("mode_id", "release_id", "producer_domain", "producer_commit")),
          "SCIENTIFIC_PROJECTION_RELEASE_JOIN")
    transport = projection["transport_binding"]
    _need(transport == {
        "envelope_sha256": _sha(_ref_raw(envelope_rows[0], by_key, refs)),
        "manifest_sha256": _sha(manifest_raw), "index_sha256": _sha(index_raw),
        "member_set_sha256": manifest["member_set_sha256"],
    }, "SCIENTIFIC_PROJECTION_TRANSPORT_PIN_JOIN")
    artifacts = manifest["artifacts"]
    _need(len({row["path"] for row in artifacts}) == len(artifacts), "DUPLICATE_ARTIFACT_LOGICAL_PATH")
    for artifact in artifacts:
        _file_raw({key: artifact[key] for key in ("path", "bytes", "sha256")},
                  by_key, refs, ARTIFACT_RAW_ROLES[artifact["file_role"]])
    member_artifacts = [row for row in artifacts if row["file_role"] == "member"]
    _need(len(member_artifacts) == len(index["members"]) and
          {(x["path"], x["bytes"], x["sha256"]) for x in member_artifacts} ==
          {(x["member"]["path"], x["member"]["bytes"], x["member"]["sha256"]) for x in index["members"]},
          "COMPLETE_MEMBER_ARTIFACT_SET_JOIN")
    for method_ref in packet["method"]["dataset_method_refs"]:
        _ref_raw(method_ref, by_key, refs)
    _ref_raw(packet["snapshot"], by_key, refs, ("snapshot",))
    records = projection["records"]
    _need(len(records) == len(index["members"]), "COMPLETE_VARIABLE_SCIENTIFIC_RECORD_SET_JOIN")
    seen_records, seen_objects, observed, member_raws = set(), set(), [], []
    for row in index["members"]:
        record_id, identity = row["record_id"], _identity(row["object_identity"])
        _need(record_id not in seen_records and identity not in seen_objects,
              "DUPLICATE_MEMBER_FULL_BUSINESS_IDENTITY", record_id)
        seen_records.add(record_id)
        seen_objects.add(identity)
        matches = [record for record in records if record["record_id"] == record_id]
        _need(len(matches) == 1, "SCIENTIFIC_RECORD_ID_EXACT_SET_JOIN", record_id)
        record = matches[0]
        member_raw = _file_raw(row["member"], by_key, refs, ("member",))
        member = _object(member_raw, "member")
        _validate(member, schema, "static_member")
        _need(member["object_identity"] == row["object_identity"] == record["object_identity"] and
              member["canonical_slot_id"] == row["canonical_slot_id"] == record["canonical_slot_id"] and
              member["source_payload"] == row["source_payload"] == record["source_payload"] and
              member["specification_ref"] == index["specification_ref"] and
              member["physical_specification"] == row["physical_specification"] == record["physical_specification"] and
              record["member_sha256"] == _sha(member_raw), "FULL_MEMBER_SOURCE_PHYSICAL_JOIN", record_id)
        _need(all(member[key] == envelope[key] for key in
                  ("mode_id", "release_id", "release_subject_id", "release_subject_version")),
              "MEMBER_FULL_RELEASE_SUBJECT_JOIN", record_id)
        source_raw = _file_raw(row["source_payload"], by_key, refs, ("source_preimage",))
        source = _object(source_raw, "source_payload")
        _validate(source, schema, "static_source_payload")
        _need(source["object_identity"] == record["object_identity"] and
              source["canonical_slot_id"] == record["canonical_slot_id"] and
              source["environment"]["source_identity"] == record["source_identity"],
              "SOURCE_FULL_BUSINESS_DATASET_IDENTITY_JOIN", record_id)
        scientific_subject = _pointer(source, record["scientific_subject_pointer"])
        _need(_sha(_canonical(scientific_subject)) == record["scientific_subject_sha256"],
              "SCIENTIFIC_SUBJECT_CANONICAL_HASH_JOIN", record_id)
        physical = _physical(record["physical_specification"], by_key, refs)
        native_raw = _ref_raw(record["native_source_ref"], by_key, refs, ("native_source_record",))
        if source["schema_version"] == "col-seven-static-member/0.2-source-candidate":
            native_pin = source["environment"]["native_evidence"]["raw_html"]
            _need((len(native_raw), _sha(native_raw)) == (native_pin["bytes"], native_pin["sha256"]),
                  "NATIVE_SOURCE_ORIGINAL_PIN_JOIN", record_id)
            _ref_raw(record["owner_source_view_ref"], by_key, refs, ("owner_source_view",))
            flow = record["declared_reference_flow"]
            _decimal(flow["value"], "reference_flow", positive=True)
            _ref_raw(flow["source_ref"], by_key, refs)
            source_flow = source["environment"]["declared_reference_flow"]
            _need(_decimal(source_flow["value"], "source_reference_flow", positive=True) ==
                  _decimal(source_flow["value_lexical"], "source_reference_flow_lexical", positive=True) ==
                  _decimal(flow["value"], "declared_reference_flow", positive=True),
                  "REFERENCE_FLOW_SOURCE_VALUE_LEXICAL_JOIN", record_id)
            factor = record["factors"]["A1-A3"]
            factor_source = _ref_raw(factor["source_ref"], by_key, refs)
            native_value = _pointer(_object(factor_source, "factor_source"), factor["source_subject_pointer"])
            _need(_decimal(native_value, "native_factor") == _decimal(factor["factor_value"], "A1-A3"),
                  "EXACT_NATIVE_FACTOR_VALUE_SUBJECT_JOIN", record_id)
            source_factor = source["environment"]["factors"][0]
            _need(_decimal(source_factor["normalized_value"], "source_factor") ==
                  _decimal(source_factor["normalized_value_lexical"], "source_factor_lexical") ==
                  _decimal(factor["factor_value"], "declared_combined_factor"),
                  "COMBINED_FACTOR_SOURCE_VALUE_LEXICAL_JOIN", record_id)
        elif source["schema_version"] == LIMITED_NATIVE_JSON_SOURCE_VERSION:
            _limited_native_source_fidelity(source, record, by_key, refs, native_raw)
        elif source["schema_version"] == EXPLICIT_NATIVE_JSON_SOURCE_VERSION:
            flow = _limited_explicit_native_source_fidelity(
                source, record, by_key, refs, native_raw)
        else:
            raise MaterialScientificReaderRefusal(
                "EXACT_SOURCE_PAYLOAD_VERSION_REQUIRED", record_id)
        review_observations = {name: _review_use(record[name], record["object_identity"],
            by_key, refs, schema, record_id + "." + name, manifest["database_version"])
            for name in ("owner_review_ref", "applicability_review_ref")}
        source_use_facts = _exact_plaster_source_use_facts(
            source, record, packet, manifest, by_key, refs)
        member_raws.append((record_id, identity, physical, _sha(member_raw), member_raw))
        observed.append({
            "record_id": record_id, "object_identity": record["object_identity"],
            "canonical_slot_id": record["canonical_slot_id"],
            "physical_specification": record["physical_specification"],
            "source_identity": record["source_identity"],
            "member_raw_sha256": _sha(member_raw),
            "source_payload_raw_sha256": _sha(source_raw),
            "scientific_subject_sha256": record["scientific_subject_sha256"],
            "factors": record["factors"], "declared_reference_flow": flow,
            "combined_A1_A3_factor_count": 1, "impact_value": None,
            "D_separate_report": {"status": "unknown", "value": None,
                "reason": "NO_D_MAPPING_IN_SELECTED_COMBINED_PROJECTION; NATIVE_RAW_RETAINED",
                "included_in_A1_A3_or_A_C": False},
            "unit_method_authentication": "NOT_DELIVERED; OWNER_LITERAL_RETAINED_NOT_GUESSED",
            "owner_review_authenticated": False, "declared_review_observations": review_observations,
            **({"exact_plaster_source_use": source_use_facts} if source_use_facts is not None else {}),
        })
    slots = [row["canonical_slot_id"] for row in index["members"]]
    _need(set(slots) == set(index["covered_canonical_slot_ids"]) ==
          set(manifest["covered_canonical_slot_ids"]) and
          manifest["covered_slot_count"] == len(set(slots)), "COMPLETE_COVERED_SLOT_SET_JOIN")
    diagnostic = {
        "schema_version": OBSERVATION_SCHEMA, "status": "ROOT_R3_SOURCE_DATA_JOINED_NOT_QUALIFIED",
        "subject_canonicalization": "SOURCE_PROPOSED_EXACT_DECIMAL_TOKEN_SINGLE_LF; NOT_NUMERIC_METHOD",
        "profile_version": PROFILE_VERSION,
        "profile_raw_sha256": PROFILE_RAW_PIN[1], "schema_raw_sha256": SCHEMA_RAW_PIN[1],
        "scientific_packet_raw_sha256": _sha(packet_raw),
        "scientific_projection_raw_sha256": _sha(projection_raw),
        "release_id": envelope["release_id"], "transport_binding": transport,
        "member_count": len(observed), "covered_slot_count": len(set(slots)),
        "records": observed, "same_slot_alternatives_are_simultaneous_layers": False,
        "original_input_tuple_retained": True, "scope_lease_FD_association": "NOT_OBSERVED_BY_PURE_READER",
        "member_set_hash_semantics": "DECLARED_EXACT_TRANSPORT_JOIN; INDEPENDENT_OWNER_STATIC_INTEGRITY_REQUIRED",
        "logical_file_raw_key_association": "DECLARED_UNAMBIGUOUS_HASH_ROLE_JOIN_NOT_AUTHENTICATED",
        "review_signature_issuer_authentication": "NOT_PERFORMED",
        "canonical_subject_binding": "LOCAL_SOURCE_PROPOSED_ALGORITHM_ONLY; OWNER_CANONICAL_IMPLEMENTATION_QUALIFICATION_PENDING",
        "reference_quantity": None, "working_numeric_method": None, "absolute_GWP": None,
        "quantity_or_density_defaulted": False, **dict(NO_GRANTS),
    }
    unit_design = _per_instance_output_unit_source_design(packet, by_key, refs)
    if unit_design is not None:
        diagnostic["per_instance_output_unit_source_design"] = unit_design
    return MaterialScientificSelectionObservation(packet_raw, release_input_items,
        selected_profile_raw, selected_schema_raw, projection_raw, tuple(member_raws),
        _canonical(diagnostic))


__all__ = ["NO_GRANTS", "PACKET_SCHEMA", "PROJECTION_SCHEMA", "INPUT_SCHEMA",
           "MaterialScientificReaderRefusal", "MaterialScientificSelectionObservation",
           "inspect_material_scientific_projection_source_proposed"]
