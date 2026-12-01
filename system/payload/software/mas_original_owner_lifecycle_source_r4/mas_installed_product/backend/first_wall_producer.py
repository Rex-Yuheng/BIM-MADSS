"""Current R3 protected producer and explicit nonproduction numeric mechanism.

The protected export consumes the same Scope/lease/scientific acceptance. The
selected owning profile/schema remain the immutable three-null Source view.
Protected production requires the independently authenticated signed17/M/E getter. The explicit Source mechanism
implements actual Reader -> quantity raw/pointer replay -> fixed kernel calls.
It creates no installation, scientific admission, method or producer grant.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
import types
from decimal import Decimal

from ..local_entry import LocalInstallationScope, LocalOwnerLease
from ..installed_package_closure import assert_installed_source_exports
from ..local_original_phase_inputs import inspect_local_original_quantity_binding_source_data
from .first_wall_original_binding import _OriginalFirstWallBinding
from .first_wall_owner_branch_body import _FirstWallOwnerBranchBody
from .material_scientific_reader import _object, _decimal, _selected
from .scientific_intake import (
    inspect_first_wall_scientific_intake_source_proposed,
    inspect_first_wall_reference_area_use_source_proposed,
)
from .env_r3_quantity_adapter import adapt_r3_quantity_reconciliation_source_proposed
from .selected_env_calculation import (
    reconcile_quantity, calculate_indicator_impact, calculate_native_volume_intensity_impact,
)

INPUT_SCHEMA = "mas-first-wall-scientific-input/0.2-source-proposed"
BINDING_SCHEMA = "mas-root-r3-quantity-preparation-bindings/0.1-source-proposed"
METHOD_FIELDS = ("accepted_scientific_method", "accepted_ENV_producer",
                 "accepted_claim_comparability")
NO_GRANTS = {
    "scientific_ready": False, "scientific_admission": False,
    "production_consumption_allowed": False, "release_admitted": False,
    "current_activation": False, "runtime_authorization_created": False,
    "new_machine_input_allowed": False, "reader_qualification_created": False,
    "formal_search_runtime_enabled": False,
}
_SOURCE_MODULES = {
    "producer": "mas_installed_product.backend.first_wall_producer",
    "consumer": "mas_installed_product.backend.first_wall_scientific_packet_consumer",
    "reader": "mas_installed_product.backend.material_scientific_reader",
    "intake": "mas_installed_product.backend.scientific_intake",
    "mapper": "mas_installed_product.backend.scientific_path_token_mapper",
    "quantity_adapter": "mas_installed_product.backend.env_r3_quantity_adapter",
    "kernel": "mas_installed_product.backend.selected_env_calculation",
    "body": "mas_installed_product.backend.first_wall_owner_branch_body",
    "binding": "mas_installed_product.backend.first_wall_original_binding",
}
_BINDING_KEYS = frozenset(("schema_version", "slot_instance_id",
    "expected_quantity_schema_version", "converted_quantity_unit",
    "source_quantity_binding", "reference_flow_binding", "parameter_bindings"))
_OUTPUT_UNIT_SOURCE_DESIGN = {
    "original_ref": {"workspace_id":"structure_control_plane","path":"_bounded_work/G20_S74_PUBLISHER_R1/ROOT_FIRST_WALL_OUTPUT_UNIT_SEMANTIC_BINDING_R1/ROOT_FIRST_WALL_OUTPUT_UNIT_SEMANTIC_BINDING_R1.json","bytes":4575,"sha256":"2ca765b552ba0311bd598a7b52fe1c1ee6929710937b8caed9b08b665dfcc4d7"},
    "pointer": "/output_units/environmental_impact",
    "machine_unit": "kgCO2eq", "human_display_unit": "kg CO₂-eq",
    "status": "EXPLICIT_ROOT_OWNED_OUTPUT_UNIT_DESIGN_NOT_SCIENTIFIC_QUALIFICATION",
}
LOCAL_MUTABLE_STATE_NAMES = ("_FAILURES",)
_FAILURES = {}

class CurrentR3ProducerRefusal(ValueError):
    def __init__(self, code, subject=""):
        self.code, self.subject = code, subject
        super().__init__(code + (":" + subject if subject else ""))

class CurrentR3ProducerUnavailable(RuntimeError):
    def __init__(self, code, missing=()):
        self.code, self.missing = code, tuple(missing)
        super().__init__(code)

def _need(value, code, subject=""):
    if not value:
        raise CurrentR3ProducerRefusal(code, subject)

def _keep(first, secondary):
    previous = _FAILURES.get(id(first))
    retained = () if previous is None or previous[0] is not first else previous[1]
    for error in secondary:
        if error is not first and not any(error is item for item in retained):
            retained += (error,)
    _FAILURES[id(first)] = (first, retained)

def producer_failure_custody(original_error):
    previous = _FAILURES.get(id(original_error))
    return None if previous is None or previous[0] is not original_error else {
        "first": original_error, "secondary": previous[1]}

def _output_unit_design_data():
    # Detached representation of the exact Source-pinned Root semantic design;
    # no live Root lookup, credential, registry or scientific acceptance created.
    return {"original_ref": dict(_OUTPUT_UNIT_SOURCE_DESIGN["original_ref"]),
            "pointer": _OUTPUT_UNIT_SOURCE_DESIGN["pointer"],
            "machine_unit": _OUTPUT_UNIT_SOURCE_DESIGN["machine_unit"],
            "human_display_unit": _OUTPUT_UNIT_SOURCE_DESIGN["human_display_unit"],
            "status": _OUTPUT_UNIT_SOURCE_DESIGN["status"],
            "official_source_machine_unit": None,
            "official_method_unit_mapping_created": False,
            "scientific_method_or_producer_accepted": False}

def inspect_current_r3_method_requirements_source(*, packet_raw,
        original_project_input_raw, selected_profile_raw, selected_schema_raw):
    """Exact selected DATA, not method/producer authentication or permission."""
    profile, schema = _selected(selected_profile_raw, selected_schema_raw)
    packet = _object(packet_raw, "packet")
    document = _object(original_project_input_raw, "scientific_input")
    _need(packet.get("schema_version") == "mas-first-wall-scientific-packet/0.2-source-proposed" and
          document.get("schema_version") == INPUT_SCHEMA and
          document.get("mode_id") == "material_mode" and document.get("path_id") == "Path_A",
          "CURRENT_R3_INPUT_FAMILY_REQUIRED")
    _need(document.get("method") == packet.get("method") and
          type(packet.get("method")) is dict, "CURRENT_R3_EXACT_PACKET_INPUT_METHOD_JOIN")
    requirements = profile["method_requirements"]
    declared = schema["$defs"]["profile_candidate"]["properties"]["method_requirements"]["properties"]
    comparability_use = {"status": "REQUIRED_BY_ORIGINAL_DECLARED_USE",
                         "accepted_record_created": False}
    if document.get("assessment_purpose") == "per_instance_wall_material_aggregate_unnormalized_screening":
        area_use = inspect_first_wall_reference_area_use_source_proposed(original_project_input_raw)
        _need(area_use["unnormalized_per_instance_use"] is True,
              "CURRENT_R3_EXACT_PER_INSTANCE_UNNORMALIZED_USE_REQUIRED")
        comparability_use = {
            "status": "not_applicable_to_this_per_instance_unnormalized_use",
            "assessment_purpose": area_use["assessment_purpose"],
            "reason": "Independent wall_material_aggregate native m3 times original combined A1-A3 source intensity per m3; original 1m3 flow is source applicability only; no sum, comparison, normalization, ranking or before-after delta.",
            "accepted_record_created": False}
    missing = tuple(field for field in METHOD_FIELDS if
                    requirements[field] is None and
                    not (field == "accepted_claim_comparability" and
                         comparability_use["status"] == "not_applicable_to_this_per_instance_unnormalized_use"))
    return {
        "schema_version": "mas-current-r3-method-requirements-source-observation/0.1-source-proposed",
        "status": "OWNER_METHOD_PRODUCER_NOT_DELIVERED" if missing else "SOURCE_VALUES_ONLY",
        "original_packet_raw": packet_raw,
        "original_project_input_raw": original_project_input_raw,
        "original_profile_raw": selected_profile_raw,
        "original_schema_raw": selected_schema_raw,
        "original_method": document["method"], "missing_owner_fields": missing,
        "claim_comparability_requirement": comparability_use,
        "output_unit_source_design": (_output_unit_design_data()
            if comparability_use["status"] == "not_applicable_to_this_per_instance_unnormalized_use"
            else None),
        "selected_profile_sha256": hashlib.sha256(selected_profile_raw).hexdigest(),
        "selected_schema_sha256": hashlib.sha256(selected_schema_raw).hexdigest(),
        "method_producer_authenticated": False, **NO_GRANTS,
    }

def _numeric_records(original_project_input_raw, *, packet_raw, request_raw,
        release_input_items, selected_profile_raw, selected_schema_raw, quantity_bindings):
    # These bindings describe Source-owned JSONPointer/unit mechanics only. They
    # are neither a new Root schema nor an admission requirement for pure intake.
    observation = inspect_first_wall_scientific_intake_source_proposed(
        packet_raw, request_raw=request_raw, release_input_items=release_input_items,
        selected_profile_raw=selected_profile_raw, selected_schema_raw=selected_schema_raw,
        scientific_input_raw=original_project_input_raw)
    _need(observation.scientific_input_raw is original_project_input_raw and
          observation.original_release_input_items is release_input_items,
          "CURRENT_R3_ORIGINAL_INTAKE_TUPLE_IDENTITY")
    document = _object(original_project_input_raw, "scientific_input")
    packet = _object(packet_raw, "packet")
    direct_intensity_use = document.get("assessment_purpose") == (
        "per_instance_wall_material_aggregate_unnormalized_screening")
    if direct_intensity_use:
        area_use = inspect_first_wall_reference_area_use_source_proposed(original_project_input_raw)
        _need(area_use["unnormalized_per_instance_use"] is True,
              "CURRENT_R3_EXACT_NATIVE_INTENSITY_PURPOSE_REQUIRED")
    _need(type(quantity_bindings) is tuple, "CURRENT_R3_EXPLICIT_NUMERIC_BINDINGS_REQUIRED")
    by_id = {}
    for binding in quantity_bindings:
        _need(type(binding) is dict and set(binding) == _BINDING_KEYS and
              binding["schema_version"] == BINDING_SCHEMA,
              "CURRENT_R3_CLOSED_SOURCE_QUANTITY_BINDING")
        instance_id = binding["slot_instance_id"]
        _need(type(instance_id) is str and instance_id and instance_id not in by_id,
              "CURRENT_R3_DUPLICATE_SOURCE_QUANTITY_BINDING")
        by_id[instance_id] = binding
    instances = document["instances"]
    ids = [instance["slot_instance_id"] for instance in instances]
    _need(len(set(ids)) == len(ids) and set(by_id) == set(ids),
          "CURRENT_R3_EXACT_INSTANCE_QUANTITY_BINDING_SET")
    roles = tuple((ref["key"], ref["role"]) for ref in packet["raw_refs"])
    rows = []
    for instance in instances:
        instance_id, quantity = instance["slot_instance_id"], instance["quantity_reconciliation"]
        binding = by_id[instance_id]
        _need(binding["expected_quantity_schema_version"] == quantity["schema_version"] and
              binding["converted_quantity_unit"] ==
                  quantity["declared_reference_flow"]["machine_unit"],
              "CURRENT_R3_ACTUAL_QUANTITY_VERSION_UNIT_JOIN", instance_id)
        values = tuple(_decimal(value, instance_id, nonnegative=True) for value in
            (quantity["source_quantity"]["value"], quantity["converted_quantity"],
             quantity["declared_unit_count"]))
        factor = instance["factors"]["A1-A3"]
        _need(instance["factor_basis"] == "native_combined_A1_A3" and
              set(instance["factors"]) == {"A1-A3"} and factor["module"] == "A1-A3",
              "CURRENT_R3_EXCLUSIVE_COMBINED_A1_A3", instance_id)
        row = {
            "slot_instance_id": instance_id, "physical_node_id": instance["physical_node_id"],
            "member_record_id": instance["member_record_id"],
            "object_identity": instance["object_identity"],
            "original_quantity": quantity, "original_factor": factor,
            "combined_A1_A3_factor_count": 1, "quantity_pointer": "/instances/" +
                str(len(rows)) + "/quantity_reconciliation",
            "reconciliation": None, "impact_value": None, "kernel_called": False,
            "module_D": {"status": "not_mapped_by_current_R3_combined_projection",
                "value": None, "included_in_A1_A3_or_A_C": False,
                "reason": "Declared signed D stays in original native evidence; no invented zero or netting."},
        }
        if direct_intensity_use:
            row.update(
                numeric_basis="NATIVE_SOURCE_INTENSITY_PER_M3_TIMES_ORIGINAL_PROJECT_VOLUME_M3",
                declared_reference_flow_use="SOURCE_REFERENCE_APPLICABILITY_AND_UNIT_JOIN_ONLY",
                declared_count_used_as_impact_multiplier=False,
                derived_impact_unit=_OUTPUT_UNIT_SOURCE_DESIGN["machine_unit"],
                derived_impact_human_display_unit=_OUTPUT_UNIT_SOURCE_DESIGN["human_display_unit"],
                output_unit_source_binding=_output_unit_design_data())
        if all(value == 0 for value in values):
            row["status"] = "EXPLICIT_ZERO_DATA_NOT_ACTIVE_KERNEL_INPUT"
            rows.append(row)
            continue
        _need(all(value > 0 for value in values),
              "CURRENT_R3_ZERO_OR_POSITIVE_QUANTITY_DOMAIN", instance_id)
        inputs = observation.quantity_adapter_inputs(slot_instance_id=instance_id)
        adapted = adapt_r3_quantity_reconciliation_source_proposed(
            input_raw=original_project_input_raw, input_bytes=len(original_project_input_raw),
            input_sha256=hashlib.sha256(original_project_input_raw).hexdigest(),
            quantity_pointer=inputs["quantity_pointer"],
            expected_quantity_schema_version=binding["expected_quantity_schema_version"],
            evidence_items=release_input_items, item_roles=roles,
            converted_quantity_unit=binding["converted_quantity_unit"],
            source_quantity_binding=binding["source_quantity_binding"],
            reference_flow_binding=binding["reference_flow_binding"],
            parameter_bindings=binding["parameter_bindings"])
        _need(adapted["original_input_raw"] is original_project_input_raw and
              adapted["original_evidence_items"] is release_input_items,
              "CURRENT_R3_ORIGINAL_ADAPTER_RAW_IDENTITY", instance_id)
        reconciliation = reconcile_quantity(adapted["kernel_record"])
        if direct_intensity_use:
            # Use the original raw-bound native m3 scalar, not the rounded
            # reconciliation count or a display-label conversion. Original
            # flow/count reconciliation above remains provenance verification.
            impact = calculate_native_volume_intensity_impact(
                assessment_purpose=document["assessment_purpose"],
                native_project_volume=quantity["source_quantity"]["value"],
                native_project_unit=quantity["source_quantity"]["machine_unit"],
                source_intensity_per_m3=factor["factor_value"],
                source_intensity_unit=factor["machine_unit"],
                output_unit=_OUTPUT_UNIT_SOURCE_DESIGN["machine_unit"])
            row.update(
                numeric_basis="NATIVE_SOURCE_INTENSITY_PER_M3_TIMES_ORIGINAL_PROJECT_VOLUME_M3",
                declared_reference_flow_use="SOURCE_REFERENCE_APPLICABILITY_AND_UNIT_JOIN_ONLY",
                declared_count_used_as_impact_multiplier=False,
                derived_impact_unit=_OUTPUT_UNIT_SOURCE_DESIGN["machine_unit"],
                derived_impact_human_display_unit=_OUTPUT_UNIT_SOURCE_DESIGN["human_display_unit"],
                output_unit_source_binding=_output_unit_design_data())
        else:
            impact = calculate_indicator_impact(
                declared_unit_count=reconciliation["computed_declared_unit_count"],
                factor_value=factor["factor_value"])
        row.update(status="SOURCE_NUMERIC_MECHANISM_CALCULATED_NOT_QUALIFIED",
            reconciliation=reconciliation, impact_value=impact, kernel_called=True,
            factor_machine_unit=factor["machine_unit"],
            native_human_unit=factor["human_display_unit"],
            derived_impact_unit=row.get("derived_impact_unit"),
            output_unit_status=("EXACT_ROOT_OUTPUT_UNIT_SOURCE_DESIGN_NOT_SCIENTIFIC_QUALIFICATION"
                if direct_intensity_use else
                "OWNER_OUTPUT_UNIT_NOT_AUTHENTICATED_NATIVE_FACTOR_LABEL_RETAINED"))
        rows.append(row)
    return document, observation, tuple(rows)

def produce_baseline_source_mechanism(original_project_input_raw, *, packet_raw,
        request_raw, release_input_items, selected_profile_raw, selected_schema_raw,
        quantity_bindings):
    """Explicit Source fixture mechanism using fixed kernel imports, no callback.

    Numeric observations are not scientific results. No library alternative is
    cloned into a layer; partial coverage and zero DATA remain separate. No
    subtotal/comparison/normalization is inferred from a common unit label.
    """
    document, observation, rows = _numeric_records(original_project_input_raw,
        packet_raw=packet_raw, request_raw=request_raw, release_input_items=release_input_items,
        selected_profile_raw=selected_profile_raw, selected_schema_raw=selected_schema_raw,
        quantity_bindings=quantity_bindings)
    return {
        "schema_version": "mas-current-r3-source-numeric-mechanism/0.1-source-proposed",
        "status": "SOURCE_NUMERIC_MECHANISM_ONLY_NOT_SCIENTIFIC_RESULT",
        "input_sha256": hashlib.sha256(original_project_input_raw).hexdigest(),
        "original_project_input_raw": original_project_input_raw,
        "original_release_input_items": release_input_items,
        "reader_intake_observation": observation, "instances": rows,
        "json_safe_instance_ledger": _json_instance_ledger(
            original_project_input_raw, quantity_bindings, rows),
        "facts": {"request_sha256": document["request_sha256"],
            "scientific_packet_sha256": document["scientific_packet_sha256"],
            "raw_snapshot_sha256": document["raw_snapshot_sha256"],
            "component_id": document["component_id"], "coverage": document["coverage"],
            "typed_missing": document["typed_missing"], "method": document["method"],
            "whole_wall_claim_allowed": False, "baseline_delta": None,
            "aggregate_impact": None, "absolute_ENV": None, **NO_GRANTS},
        "kernel_call_instance_count": sum(row["kernel_called"] for row in rows),
        "Store_called": False, "Root_called": False, "getter_called": False, **NO_GRANTS,
    }

def _json_pairs(rows):
    values = {}
    for key, value in rows:
        _need(key not in values, "CURRENT_R3_DUPLICATE_JSON_TRACE_KEY", key)
        values[key] = value
    return values

def _json_number_lexeme(token):
    # JSON numeric text from the original decoder, not a working number or
    # an additional precision claim. Integers are traced too, including -0.
    return {"original_json_number_lexeme": token}

def _json_nonfinite(token):
    raise CurrentR3ProducerRefusal("CURRENT_R3_NONFINITE_JSON_TRACE_TOKEN", token)

def _original_token_trace(raw):
    _need(type(raw) is bytes and bool(raw), "CURRENT_R3_ORIGINAL_TRACE_BYTES")
    return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_json_pairs,
        parse_int=_json_number_lexeme, parse_float=_json_number_lexeme,
        parse_constant=_json_nonfinite)

def _json_numeric_data(value):
    # Actual kernel outputs already use the selected float/round12 policy.
    # Never coerce an original Decimal/token/raw/observation into a float.
    kind = type(value)
    if kind in (str, int, bool, type(None)):
        return value
    if kind is float:
        _need(math.isfinite(value), "CURRENT_R3_NONFINITE_RESULT_DATA")
        return value
    if kind is Decimal:
        # The adapter/kernel echo retains an exact Decimal value, not the
        # original JSON spelling. Its original token remains in the raw trace.
        _need(value.is_finite(), "CURRENT_R3_NONFINITE_RESULT_DATA")
        return {"retained_decimal_value": str(value),
                "representation_origin": "ADAPTER_KERNEL_DECIMAL_VALUE_NOT_ORIGINAL_JSON_LEXEME"}
    if kind in (list, tuple):
        return [_json_numeric_data(item) for item in value]
    if kind is dict:
        _need(all(type(key) is str for key in value), "CURRENT_R3_RESULT_STRING_KEYS")
        return {key: _json_numeric_data(item) for key, item in value.items()}
    raise CurrentR3ProducerRefusal("CURRENT_R3_JSON_DATA_REQUIRED")

def _json_instance_ledger(original_project_input_raw, quantity_bindings, rows):
    trace = _original_token_trace(original_project_input_raw)
    _need(type(trace) is dict and type(trace.get("instances")) is list and
          len(trace["instances"]) == len(rows), "CURRENT_R3_ORIGINAL_TRACE_INSTANCE_SET")
    bindings = {item["slot_instance_id"]: item for item in quantity_bindings}
    ledger = []
    for index, row in enumerate(rows):
        original = trace["instances"][index]
        _need(original["slot_instance_id"] == row["slot_instance_id"],
              "CURRENT_R3_ORIGINAL_TRACE_INSTANCE_IDENTITY")
        quantity = row["original_quantity"]
        factor = row["original_factor"]
        ledger.append({
            "slot_instance_id": row["slot_instance_id"],
            "physical_node_id": row["physical_node_id"],
            "member_record_id": row["member_record_id"],
            "object_identity": _json_numeric_data(row["object_identity"]),
            "quantity_pointer": row["quantity_pointer"],
            "original_quantity_JSON_token_trace": original["quantity_reconciliation"],
            "original_factor_JSON_token_trace": original["factors"]["A1-A3"],
            "original_quantity_raw_refs": {
                "snapshot_ref": _json_numeric_data(quantity["source_quantity"]["snapshot_ref"]),
                "reference_flow_ref": _json_numeric_data(quantity["declared_reference_flow"]["source_ref"]),
                "parameter_refs": _json_numeric_data(quantity["parameters"])},
            "original_factor_raw_ref": _json_numeric_data(factor["source_ref"]),
            "original_factor_subject_pointer": factor["source_subject_pointer"],
            "original_quantity_field_binding": _json_numeric_data(bindings[row["slot_instance_id"]]),
            "status": row["status"], "combined_A1_A3_factor_count": 1,
            "kernel_called": row["kernel_called"],
            "kernel_reconciliation": _json_numeric_data(row["reconciliation"]),
            "indicator_impact_working_value": _json_numeric_data(row["impact_value"]),
            "native_factor_machine_unit": factor["machine_unit"],
            "native_human_unit": factor["human_display_unit"],
            "derived_impact_unit": row.get("derived_impact_unit"),
            "derived_impact_human_display_unit": row.get("derived_impact_human_display_unit"),
            "output_unit_source_binding": _json_numeric_data(row.get("output_unit_source_binding")),
            "unit_claim_ceiling": ("Exact Root-owned output semantic design after direct intensity times native volume; source factor unit retained separately; no official-method, comparison or normalized unit qualification."
                if row.get("declared_count_used_as_impact_multiplier") is False else
                "Original native factor unit retained; no derived/normalized unit claim."),
            "numeric_basis": row.get("numeric_basis", "ORIGINAL_DECLARED_COUNT_TIMES_FACTOR"),
            "declared_reference_flow_use": row.get("declared_reference_flow_use",
                "ORIGINAL_DECLARED_COUNT_AND_REFERENCE_FLOW_METHOD"),
            "declared_count_used_as_impact_multiplier": row.get(
                "declared_count_used_as_impact_multiplier", True),
            "module_D": _json_numeric_data(row["module_D"])})
    return ledger

def _owned_binding_parser(scope):
    module = sys.modules.get("mas_installed_product.local_original_phase_inputs")
    members = vars(scope).get("local_product_source_members")
    _need(type(module) is types.ModuleType and type(members) is types.MappingProxyType and
          "local_original_phase_inputs" in members,
          "CURRENT_R3_FIXED_ORIGINAL_INPUT_PARSER_SOURCE")
    exports = assert_installed_source_exports(custody=scope.custody,
        member_id=members["local_original_phase_inputs"], module=module)
    functions = tuple(value for name, value in exports
        if name == "inspect_local_original_quantity_binding_source_data")
    _need(len(functions) == 1 and functions[0] is inspect_local_original_quantity_binding_source_data and
          type(functions[0]) is types.FunctionType and functions[0].__globals__ is vars(module),
          "CURRENT_R3_ACTUAL_ORIGINAL_BINDING_PARSER")
    return functions[0]

def _owned_numeric_exports(scope):
    for alias, name, expected in (
        ("intake", "inspect_first_wall_scientific_intake_source_proposed",
            inspect_first_wall_scientific_intake_source_proposed),
        ("quantity_adapter", "adapt_r3_quantity_reconciliation_source_proposed",
            adapt_r3_quantity_reconciliation_source_proposed),
        ("kernel", "reconcile_quantity", reconcile_quantity),
        ("kernel", "calculate_indicator_impact", calculate_indicator_impact),
        ("kernel", "calculate_native_volume_intensity_impact", calculate_native_volume_intensity_impact)):
        _, original = _held(scope, alias, name)
        _need(original is expected, "CURRENT_R3_FIXED_NUMERIC_IMPORT_IDENTITY", name)
    _owned_binding_parser(scope)
    return None

def _scope_call(scope, name):
    LocalInstallationScope._same(scope)
    entry = sys.modules.get("mas_installed_product.local_entry")
    function = vars(LocalInstallationScope).get(name)
    _need(type(entry) is types.ModuleType and
          vars(entry).get("LocalInstallationScope") is LocalInstallationScope and
          type(function) is types.FunctionType and function.__globals__ is vars(entry),
          "CURRENT_R3_ORIGINAL_SCOPE_EXPORT", name)
    return function(scope)

def _held(scope, alias, name, *, container=None):
    modules = vars(scope).get("original_business_modules")
    _need(type(modules) is types.MappingProxyType and alias in modules,
          "CURRENT_R3_FIXED_INSTALLED_BUSINESS_MODULE", alias)
    module, member, function = LocalInstallationScope.require_original_business_export_v1(
        scope, alias, name, container=container)
    _need(type(module) is types.ModuleType and module is modules[alias] and
          module is sys.modules.get(_SOURCE_MODULES[alias]) and
          type(member) is str and member and type(function) is types.FunctionType and
          function.__globals__ is vars(module), "CURRENT_R3_ACTUAL_HELD_FUNCTION", name)
    return module, function

def _original_context(caller, original_project_input_raw, original_attempts):
    body_module = sys.modules.get(_SOURCE_MODULES["body"])
    start = vars(_FirstWallOwnerBranchBody).get("start_first_wall")
    _need(type(body_module) is types.ModuleType and
          vars(body_module).get("_FirstWallOwnerBranchBody") is _FirstWallOwnerBranchBody and
          type(start) is types.FunctionType and start.__globals__ is vars(body_module) and
          caller.f_code is start.__code__ and caller.f_globals is vars(body_module),
          "CURRENT_R3_ORIGINAL_BODY_CALLER_REQUIRED")
    body = caller.f_locals.get("self")
    _need(type(body) is _FirstWallOwnerBranchBody, "CURRENT_R3_ORIGINAL_BODY_CLASS")
    binding = vars(body).get("_original_binding")
    _need(type(binding) is _OriginalFirstWallBinding, "CURRENT_R3_ORIGINAL_BINDING_CLASS")
    scope = _OriginalFirstWallBinding._same_scope(binding)
    _need(type(scope) is LocalInstallationScope, "CURRENT_R3_ORIGINAL_SCOPE_CLASS")
    _, held_start = _held(scope, "body", "start_first_wall", container=_FirstWallOwnerBranchBody)
    _, own = _held(scope, "producer", "produce_baseline_qualified")
    _need(held_start is start and own is produce_baseline_qualified,
          "CURRENT_R3_ORIGINAL_BODY_PRODUCER_SOURCE")
    lease = _scope_call(scope, "current_original_first_wall_lease")
    _need(type(lease) is LocalOwnerLease and lease.phase == "EXPLICIT_START" and
          type(original_attempts) is list and
          original_attempts is vars(body).get("_environmental_attempts"),
          "CURRENT_R3_ORIGINAL_START_LEASE_ATTEMPTS")
    LocalOwnerLease._active(lease)
    business = _scope_call(scope, "original_first_wall_phase_inputs")
    science = _scope_call(scope, "original_first_wall_scientific_evidence")
    selection = _scope_call(scope, "original_first_wall_scientific_selection")
    _need(type(business) is tuple and len(business) == 3 and
          type(science) is tuple and len(science) == 2 and type(selection) is tuple and len(selection) == 2 and
          original_project_input_raw is science[0] and original_project_input_raw is vars(body).get("_input_raw"),
          "CURRENT_R3_ORIGINAL_PROJECT_INPUT_IDENTITY")
    _need(scope.lease is lease and lease.owner is scope.owner and lease.db is scope.db and
          lease.mutex is scope.mutex, "CURRENT_R3_SAME_ORIGINAL_STORE_RESOURCES")
    return scope, lease, (business, science, selection)

def _replay(scope, lease, originals):
    LocalOwnerLease._active(lease)
    _need(type(originals) is tuple and len(originals) in (3, 4),
          "CURRENT_R3_ORIGINAL_PRODUCER_REPLAY_PREFIX")
    current = (_scope_call(scope, "original_first_wall_phase_inputs"),
        _scope_call(scope, "original_first_wall_scientific_evidence"),
        _scope_call(scope, "original_first_wall_scientific_selection"))
    if len(originals) == 4:
        current += (_scope_call(scope, "original_first_wall_quantity_bindings"),)
    _need(len(current) == len(originals) and
          all(old is new for old, new in zip(originals, current)),
          "CURRENT_R3_ORIGINAL_PRODUCER_TUPLE_DRIFT")
    _held(scope, "producer", "produce_baseline_qualified")
    _owned_numeric_exports(scope)
    _scope_call(scope, "validate_original_first_wall_scientific_acceptance_v1")
    scope.custody.replay()

def _replay_method_producer_return(scope, original):
    _need(type(original) is tuple and len(original) == 3,
          "CURRENT_R3_PROTECTED_SCIENTIFIC_METHOD_PRODUCER_TRIPLE")
    for pair in original:
        _need(type(pair) is tuple and len(pair) == 2 and
              type(pair[0]) is types.MappingProxyType and
              all(type(key) is str for key in pair[0]) and
              set(pair[0]) == {"member_id", "bytes", "sha256"} and
              type(pair[0]["member_id"]) is str and type(pair[0]["bytes"]) is int and
              type(pair[0]["sha256"]) is str and type(pair[1]) is bytes and
              scope.custody.member_raw(pair[0]["member_id"]) is pair[1] and
              len(pair[1]) == pair[0]["bytes"] and
              hashlib.sha256(pair[1]).hexdigest() == pair[0]["sha256"],
              "CURRENT_R3_ORIGINAL_PROTECTED_METHOD_PRODUCER_RAW")
    current = _scope_call(scope, "original_first_wall_scientific_method_producer_acceptance")
    _need(current is original, "CURRENT_R3_SAME_PROTECTED_ACCEPTANCE_RETURN")
    scope.custody.replay()
    return None

def produce_baseline_qualified(original_project_input_raw, *, original_attempts):
    """Actual protected production route, not an alias for Source mechanics.

    Current profile nulls are immutable Source observations. Only a genuinely
    authenticated same-association signed17/M/E getter can bind method/producer.
    Exact same-input quantity bindings feed the existing single numeric path.
    This function neither selects nor authenticates an owner record from a
    caller flag. Every absence remains typed before the first numeric attempt.
    """
    scope, lease, originals = _original_context(
        sys._getframe(1), original_project_input_raw, original_attempts)
    business, science, selection = originals
    first, secondary, returned, accepted = None, [], None, None
    try:
        _scope_call(scope, "validate_original_first_wall_scientific_acceptance_v1")
        for alias, name in (("reader", "inspect_material_scientific_projection_source_proposed"),
            ("intake", "inspect_first_wall_scientific_intake_source_proposed"),
            ("intake", "inspect_first_wall_reference_area_use_source_proposed"),
            ("mapper", "map_scientific_path_token_source_proposed"),
            ("quantity_adapter", "adapt_r3_quantity_reconciliation_source_proposed"),
            ("kernel", "reconcile_quantity"), ("kernel", "calculate_indicator_impact")):
            _held(scope, alias, name)
        method = inspect_current_r3_method_requirements_source(
            packet_raw=business[2], original_project_input_raw=science[0],
            selected_profile_raw=selection[0], selected_schema_raw=selection[1])
        accepted = _scope_call(scope, "original_first_wall_scientific_method_producer_acceptance")
        _replay_method_producer_return(scope, accepted)
        remaining = tuple(field for field in method["missing_owner_fields"]
            if field not in ("accepted_scientific_method", "accepted_ENV_producer"))
        if remaining:
            raise CurrentR3ProducerUnavailable(
                "CURRENT_R3_ACCEPTED_CLAIM_COMPARABILITY_NOT_DELIVERED", remaining)
        kernel_raw = scope.custody.member_raw(scope.original_business_source_members["kernel"])
        _need(type(kernel_raw) is bytes and hashlib.sha256(kernel_raw).hexdigest() ==
              method["original_method"]["kernel_source_sha256"],
              "CURRENT_R3_EXACT_OWNED_METHOD_KERNEL_SOURCE_JOIN")
        _owned_numeric_exports(scope)
        quantity_pair = _scope_call(scope, "original_first_wall_quantity_bindings")
        _need(type(quantity_pair) is tuple and len(quantity_pair) == 2 and
              type(quantity_pair[0]) is types.MappingProxyType and type(quantity_pair[1]) is bytes,
              "CURRENT_R3_ORIGINAL_QUANTITY_BINDING_PAIR")
        originals += (quantity_pair,)
        parser = _owned_binding_parser(scope)
        bound = parser(original_quantity_bindings_raw=quantity_pair[1],
            original_scientific_input_raw=science[0])
        _need(bound["original_quantity_bindings_raw"] is quantity_pair[1] and
              bound["original_scientific_input_raw"] is science[0],
              "CURRENT_R3_SAME_ACCEPTED_INPUT_QUANTITY_BINDING_RAW")
        # The preceding fixed owning verifier authenticates the exact complete
        # association/profile/schema/method scope. Non-null strings or a source
        # hash alone cannot enter this branch. Preserve all owner missing gates.
        _replay(scope, lease, originals)
        _replay_method_producer_return(scope, accepted)
        attempt = {"stage": "ORIGINAL_NUMERIC_RECORD_CALL_ENTERED",
            "input_sha256": hashlib.sha256(science[0]).hexdigest(),
            "quantity_bindings_ref": dict(quantity_pair[0]), "returned": None,
            "completed_kernel_instance_count": None, "original_error": None}
        original_attempts.append(attempt)
        try:
            document, observation, rows = _numeric_records(science[0],
                packet_raw=business[2], request_raw=business[0],
                release_input_items=business[1], selected_profile_raw=selection[0],
                selected_schema_raw=selection[1], quantity_bindings=bound["bindings"])
            attempt["returned"] = True
            attempt["completed_kernel_instance_count"] = sum(row["kernel_called"] for row in rows)
        except BaseException as numeric_error:
            attempt["original_error"] = numeric_error
            # An incomplete call is not a zero count or a successful attempt.
            raise
        ledger = _json_instance_ledger(science[0], bound["bindings"], rows)
        returned = {
            "schema_version": "mas-current-r3-owning-numeric-result-data/0.1-source-proposed",
            "status": "OWNING_CALLER_VALIDATED_INDIVIDUAL_NUMERIC_DATA",
            "input_sha256": hashlib.sha256(science[0]).hexdigest(),
            "original_quantity_bindings_ref": dict(quantity_pair[0]),
            "instances": ledger,
            "kernel_call_instance_count": attempt["completed_kernel_instance_count"],
            "facts": {
                "request_sha256": document["request_sha256"],
                "scientific_packet_sha256": document["scientific_packet_sha256"],
                "raw_snapshot_sha256": document["raw_snapshot_sha256"],
                "component_id": document["component_id"],
                "coverage": _json_numeric_data(document["coverage"]),
                "typed_missing": _json_numeric_data(document["typed_missing"]),
                "method": _json_numeric_data(document["method"]),
                "individual_instance_ledger": ledger,
                "original_quantity_bindings_ref": dict(quantity_pair[0]),
                "method_producer_authentication_basis": "Protected same-Scope signed17 and exact independently authenticated M/E original pairs; no authority minted here.",
                "original_method_producer_acceptance_refs": [dict(pair[0]) for pair in accepted],
                "whole_wall_claim_allowed": False, "aggregate_impact": None,
                "absolute_ENV": None, "baseline_delta": None, **NO_GRANTS},
            "numeric_precision_policy": "Selected existing guarded float/round12 kernel; original JSON token trace remains separate.",
            "Store_called_by_producer": False, "Root_called": False, **NO_GRANTS}
        _json_numeric_data(returned)
    except BaseException as original:
        first = original
    finally:
        try:
            _replay(scope, lease, originals)
            if accepted is not None:
                _replay_method_producer_return(scope, accepted)
        except BaseException as original_replay:
            if first is None:
                first = original_replay
            elif original_replay is not first:
                secondary.append(original_replay)
    if first is not None:
        _keep(first, secondary)
        raise first
    return returned

__all__ = ["CurrentR3ProducerRefusal", "CurrentR3ProducerUnavailable",
    "inspect_current_r3_method_requirements_source", "produce_baseline_source_mechanism",
    "produce_baseline_qualified", "producer_failure_custody"]

# Ordinary local pre-claim validation; no impact calls in this copied finite glue.
def _inspect_local_baseline_numeric_inputs(original_project_input_raw, *, packet_raw, request_raw,
        release_input_items, selected_profile_raw, selected_schema_raw, quantity_bindings):
    # These bindings describe Source-owned JSONPointer/unit mechanics only. They
    # are neither a new Root schema nor an admission requirement for pure intake.
    observation = inspect_first_wall_scientific_intake_source_proposed(
        packet_raw, request_raw=request_raw, release_input_items=release_input_items,
        selected_profile_raw=selected_profile_raw, selected_schema_raw=selected_schema_raw,
        scientific_input_raw=original_project_input_raw)
    _need(observation.scientific_input_raw is original_project_input_raw and
          observation.original_release_input_items is release_input_items,
          "CURRENT_R3_ORIGINAL_INTAKE_TUPLE_IDENTITY")
    document = _object(original_project_input_raw, "scientific_input")
    packet = _object(packet_raw, "packet")
    direct_intensity_use = document.get("assessment_purpose") == (
        "per_instance_wall_material_aggregate_unnormalized_screening")
    _need(direct_intensity_use, "LOCAL_BASELINE_EXACT_PER_INSTANCE_PURPOSE_REQUIRED")
    if direct_intensity_use:
        area_use = inspect_first_wall_reference_area_use_source_proposed(original_project_input_raw)
        _need(area_use["unnormalized_per_instance_use"] is True,
              "CURRENT_R3_EXACT_NATIVE_INTENSITY_PURPOSE_REQUIRED")
    _need(type(quantity_bindings) is tuple, "CURRENT_R3_EXPLICIT_NUMERIC_BINDINGS_REQUIRED")
    by_id = {}
    for binding in quantity_bindings:
        _need(type(binding) is dict and set(binding) == _BINDING_KEYS and
              binding["schema_version"] == BINDING_SCHEMA,
              "CURRENT_R3_CLOSED_SOURCE_QUANTITY_BINDING")
        instance_id = binding["slot_instance_id"]
        _need(type(instance_id) is str and instance_id and instance_id not in by_id,
              "CURRENT_R3_DUPLICATE_SOURCE_QUANTITY_BINDING")
        by_id[instance_id] = binding
    instances = document["instances"]
    ids = [instance["slot_instance_id"] for instance in instances]
    _need(len(set(ids)) == len(ids) and set(by_id) == set(ids),
          "CURRENT_R3_EXACT_INSTANCE_QUANTITY_BINDING_SET")
    roles = tuple((ref["key"], ref["role"]) for ref in packet["raw_refs"])
    rows = []
    for instance in instances:
        instance_id, quantity = instance["slot_instance_id"], instance["quantity_reconciliation"]
        binding = by_id[instance_id]
        _need(binding["expected_quantity_schema_version"] == quantity["schema_version"] and
              binding["converted_quantity_unit"] ==
                  quantity["declared_reference_flow"]["machine_unit"],
              "CURRENT_R3_ACTUAL_QUANTITY_VERSION_UNIT_JOIN", instance_id)
        values = tuple(_decimal(value, instance_id, nonnegative=True) for value in
            (quantity["source_quantity"]["value"], quantity["converted_quantity"],
             quantity["declared_unit_count"]))
        factor = instance["factors"]["A1-A3"]
        _need(instance["factor_basis"] == "native_combined_A1_A3" and
              set(instance["factors"]) == {"A1-A3"} and factor["module"] == "A1-A3",
              "CURRENT_R3_EXCLUSIVE_COMBINED_A1_A3", instance_id)
        row = {
            "slot_instance_id": instance_id, "physical_node_id": instance["physical_node_id"],
            "member_record_id": instance["member_record_id"],
            "object_identity": instance["object_identity"],
            "original_quantity": quantity, "original_factor": factor,
            "combined_A1_A3_factor_count": 1, "quantity_pointer": "/instances/" +
                str(len(rows)) + "/quantity_reconciliation",
            "reconciliation": None, "impact_value": None, "kernel_called": False,
            "module_D": {"status": "not_mapped_by_current_R3_combined_projection",
                "value": None, "included_in_A1_A3_or_A_C": False,
                "reason": "Declared signed D stays in original native evidence; no invented zero or netting."},
        }
        if direct_intensity_use:
            row.update(
                numeric_basis="NATIVE_SOURCE_INTENSITY_PER_M3_TIMES_ORIGINAL_PROJECT_VOLUME_M3",
                declared_reference_flow_use="SOURCE_REFERENCE_APPLICABILITY_AND_UNIT_JOIN_ONLY",
                declared_count_used_as_impact_multiplier=False,
                derived_impact_unit=_OUTPUT_UNIT_SOURCE_DESIGN["machine_unit"],
                derived_impact_human_display_unit=_OUTPUT_UNIT_SOURCE_DESIGN["human_display_unit"],
                output_unit_source_binding=_output_unit_design_data())
        if all(value == 0 for value in values):
            row["status"] = "EXPLICIT_ZERO_DATA_NOT_ACTIVE_KERNEL_INPUT"
            rows.append(row)
            continue
        _need(all(value > 0 for value in values),
              "CURRENT_R3_ZERO_OR_POSITIVE_QUANTITY_DOMAIN", instance_id)
        inputs = observation.quantity_adapter_inputs(slot_instance_id=instance_id)
        adapted = adapt_r3_quantity_reconciliation_source_proposed(
            input_raw=original_project_input_raw, input_bytes=len(original_project_input_raw),
            input_sha256=hashlib.sha256(original_project_input_raw).hexdigest(),
            quantity_pointer=inputs["quantity_pointer"],
            expected_quantity_schema_version=binding["expected_quantity_schema_version"],
            evidence_items=release_input_items, item_roles=roles,
            converted_quantity_unit=binding["converted_quantity_unit"],
            source_quantity_binding=binding["source_quantity_binding"],
            reference_flow_binding=binding["reference_flow_binding"],
            parameter_bindings=binding["parameter_bindings"])
        _need(adapted["original_input_raw"] is original_project_input_raw and
              adapted["original_evidence_items"] is release_input_items,
              "CURRENT_R3_ORIGINAL_ADAPTER_RAW_IDENTITY", instance_id)
        reconciliation = reconcile_quantity(adapted["kernel_record"])
        row.update(status="LOCAL_BASELINE_QUANTITY_PREVALIDATED_NO_IMPACT",
            reconciliation=reconciliation, impact_value=None, kernel_called=False,
            factor_machine_unit=factor["machine_unit"],
            native_human_unit=factor["human_display_unit"],
            output_unit_status="PER_INSTANCE_OUTPUT_SCOPE_REQUIRES_LOCAL_ACCEPTANCE")
        rows.append(row)
    return document, observation, tuple(rows)


# Ordinary local project API. Software installation is not scientific admission.
# Original protected and explicit Source-mechanism functions remain unchanged.


# Ordinary owner-installed DATA configuration; not an HTTP/request argument.
# The independent installer owns activation/currentness and replaces this DATA
# binding on withdrawal. The fixed software manifest creates no admission.
def _local_acceptance_installed_binding():
    from pathlib import Path
    path = Path(__file__).resolve().parent / "local_project_acceptance_binding.json"
    try:
        raw = path.read_bytes()
    except FileNotFoundError as error:
        raise CurrentR3ProducerUnavailable("LOCAL_PROJECT_ACCEPTANCE_BINDING_NOT_INSTALLED",
            ("backend/local_project_acceptance_binding.json",)) from error
    binding = _object(raw, "local_project_acceptance_binding")
    _need(type(binding) is dict, "LOCAL_PROJECT_BINDING_FIELDS")
    fields = {"schema_version", "status", "acceptance_record_sha256", "current_binding",
              "ordinary_entry_package", "original_store"}
    if binding.get("schema_version") == "mas-local-project-acceptance-binding/1.2-source-candidate":
        from jsonschema import Draft202012Validator
        schema = json.loads(Path(__file__).with_name("local_project_read_use_binding.schema.json").read_bytes())
        _need(not list(Draft202012Validator(schema).iter_errors(binding)), "READ_USE_BINDING_SCHEMA")
        if binding["status"] != "active":
            raise CurrentR3ProducerUnavailable("LOCAL_PROJECT_ACCEPTANCE_BINDING_INACTIVE")
        return binding
    if binding.get("schema_version") == "mas-local-project-acceptance-binding/1.1-source-candidate":
        raise CurrentR3ProducerUnavailable("CURRENT_RETAINED_READ_BINDING_SUCCESSOR_REQUIRED")
    else:
        _need(binding.get("schema_version") == "mas-local-project-acceptance-binding/1.0",
              "LOCAL_PROJECT_BINDING_SCHEMA")
    _need(set(binding) == fields, "LOCAL_PROJECT_BINDING_FIELDS")
    if binding["status"] != "active":
        raise CurrentR3ProducerUnavailable("LOCAL_PROJECT_ACCEPTANCE_BINDING_INACTIVE")
    return binding


def _local_acceptance_ref(value, subject):
    _need(type(value) is dict and set(value) == {"id", "bytes", "sha256"} and
        type(value["id"]) is str and bool(value["id"]) and
        type(value["bytes"]) is int and value["bytes"] > 0 and
        type(value["sha256"]) is str and len(value["sha256"]) == 64 and
        all(c in "0123456789abcdef" for c in value["sha256"]),
        "LOCAL_PROJECT_ACCEPTANCE_EXACT_REF", subject)


def _local_project_acceptance_read_face(*, local_project_acceptance_raw,
        expected_local_project_acceptance_sha256, document, observation,
        selected_profile_raw, selected_schema_raw):
    """Replay one independently installed record; caller hash alone grants nothing."""
    binding = _local_acceptance_installed_binding()
    if local_project_acceptance_raw is None:
        raise CurrentR3ProducerUnavailable("LOCAL_PROJECT_SCIENTIFIC_ACCEPTANCE_NOT_DELIVERED")
    _need(type(local_project_acceptance_raw) is bytes and local_project_acceptance_raw,
        "LOCAL_PROJECT_ACCEPTANCE_ORIGINAL_BYTES_REQUIRED")
    expected = binding["acceptance_record_sha256"]
    _need(type(expected) is str and len(expected) == 64 and
        all(c in "0123456789abcdef" for c in expected) and
        expected_local_project_acceptance_sha256 == expected and
        hashlib.sha256(local_project_acceptance_raw).hexdigest() == expected,
        "LOCAL_PROJECT_ACCEPTANCE_INSTALLED_HASH_MISMATCH")
    # Use ordinary JSON integer parsing for record refs. Scientific input retains
    # its separate original-number token parser throughout the numeric pipeline.
    record = json.loads(local_project_acceptance_raw, object_pairs_hook=_local_acceptance_pairs)
    keys = {"schema_version", "decision", "acceptance_id", "issuer", "current_binding",
        "request", "profile_sha256", "schema_sha256", "scientific_packet_sha256",
        "scientific_input_sha256", "release", "method", "producer", "instances",
        "ordinary_entry_package", "original_store", "claim_scope"}
    _need(type(record) is dict and set(record) == keys, "LOCAL_PROJECT_ACCEPTANCE_FIELDS")
    _need(record["schema_version"] == "structure-first-wall-local-assessment-acceptance/1.0",
        "LOCAL_PROJECT_ACCEPTANCE_SCHEMA")
    if record["decision"] != "accepted":
        raise CurrentR3ProducerUnavailable("LOCAL_PROJECT_SCIENTIFIC_ACCEPTANCE_NOT_ACCEPTED")
    _need(type(record["acceptance_id"]) is str and record["acceptance_id"] and
        record["issuer"] == {"owner": "structure_control_plane", "role": "Root"},
        "LOCAL_PROJECT_ACCEPTANCE_ISSUER")
    current = record["current_binding"]
    _need(type(current) is dict and set(current) == {
        "generation", "state_id", "pointer_ref", "intake_ref"} and
        type(current["generation"]) is int and current["generation"] == 22 and
        type(current["state_id"]) is str and current["state_id"] and
        current == binding["current_binding"], "LOCAL_PROJECT_CURRENT_G22_BINDING")
    for key in ("pointer_ref", "intake_ref"):
        _local_acceptance_ref(current[key], "current_binding." + key)
    for key in ("ordinary_entry_package", "original_store"):
        _need(record[key] == binding[key], "LOCAL_PROJECT_INSTALLED_SCOPE_JOIN", key)
    _local_acceptance_ref(record["ordinary_entry_package"], "ordinary_entry_package")
    project = record["original_store"]
    _need(type(project) is dict and set(project) == {"schema_version", "project_id", "scope", "store"}
        and project["schema_version"] == "mas-local-project-baseline-scope/1.0"
        and type(project["project_id"]) is str and project["project_id"]
        and type(project["scope"]) is dict and set(project["scope"]) == {
            "case_id", "mode_session_id", "component_id", "mode_id", "path_id"}
        and all(type(v) is str and v for v in project["scope"].values())
        and type(project["store"]) is dict and set(project["store"]) == {"database_path", "device", "inode"}
        and type(project["store"]["database_path"]) is str and project["store"]["database_path"]
        and all(type(project["store"][key]) is int and project["store"][key] >= 0
            for key in ("device", "inode")), "LOCAL_PROJECT_ORIGINAL_STORE_SCOPE")
    request = _object(observation.request_raw, "original_request")
    packet = _object(observation.packet_raw, "original_packet")
    _need(project["scope"] == request["scope"] and project["project_id"] == packet["project"],
        "LOCAL_PROJECT_ORIGINAL_STORE_REQUEST_PROJECT_JOIN")
    _need(record["request"] == {"request_id": request["request_id"],
        "operation_id": request["operation_id"], "scope": request["scope"],
        "sha256": hashlib.sha256(observation.request_raw).hexdigest()},
        "LOCAL_PROJECT_ACCEPTANCE_REQUEST_JOIN")
    _need(record["profile_sha256"] == hashlib.sha256(selected_profile_raw).hexdigest() and
        record["schema_sha256"] == hashlib.sha256(selected_schema_raw).hexdigest() and
        record["scientific_packet_sha256"] == hashlib.sha256(observation.packet_raw).hexdigest() and
        record["scientific_input_sha256"] == hashlib.sha256(observation.scientific_input_raw).hexdigest(),
        "LOCAL_PROJECT_ACCEPTANCE_INPUT_PINS")
    release = record["release"]
    _need(type(release) is dict and set(release) == {"identity", "admission_ref",
        "nonrevocation_ref", "owner_source_eligibility_refs"} and
        release["identity"] == packet["release"], "LOCAL_PROJECT_ACCEPTANCE_RELEASE_JOIN")
    for key in ("admission_ref", "nonrevocation_ref"):
        _local_acceptance_ref(release[key], "release." + key)
    refs = release["owner_source_eligibility_refs"]
    _need(type(refs) is list and refs, "LOCAL_PROJECT_OWNER_ELIGIBILITY_REFS")
    for ref in refs:
        _local_acceptance_ref(ref, "owner_source_eligibility")
    method = record["method"]
    _need(type(method) is dict and set(method) == {"decision", "scientific_method", "acceptance_ref"}
        and method["decision"] == "accepted" and method["scientific_method"] == document["method"],
        "LOCAL_PROJECT_ACCEPTANCE_METHOD_JOIN")
    _local_acceptance_ref(method["acceptance_ref"], "method.acceptance_ref")
    producer = record["producer"]
    _need(type(producer) is dict and set(producer) == {"decision", "source", "kernel_source", "acceptance_ref"}
        and producer["decision"] == "accepted", "LOCAL_PROJECT_ACCEPTANCE_PRODUCER")
    for key in ("source", "kernel_source", "acceptance_ref"):
        _local_acceptance_ref(producer[key], "producer." + key)
    from pathlib import Path
    for key, path in (("source", Path(__file__)),
            ("kernel_source", Path(__file__).parent / "selected_env_calculation.py")):
        raw = path.read_bytes()
        _need(len(raw) == producer[key]["bytes"] and
            hashlib.sha256(raw).hexdigest() == producer[key]["sha256"],
            "LOCAL_PROJECT_ACCEPTANCE_SOURCE_PIN", key)
    _need(producer["kernel_source"]["sha256"] ==
        "b5ad6c575411c335ab370c4241ea772dc399987d0b38e4a79ce4918c1ffc2e59",
        "LOCAL_PROJECT_ORIGINAL_NATIVE_VOLUME_KERNEL")
    _need(record["claim_scope"] == {
        "assessment_purpose": document["assessment_purpose"],
        "quantity_grain": "wall_material_aggregate", "output_unit": "kgCO2eq",
        "whole_wall_sum": False, "area_normalization": False,
        "cross_source_comparison": False, "ranking": False,
        "generic_proxy_limitations_retained": True}, "LOCAL_PROJECT_ACCEPTANCE_CLAIM_SCOPE")
    accepted_instances = record["instances"]
    _need(type(accepted_instances) is list and len(accepted_instances) == len(document["instances"]),
        "LOCAL_PROJECT_ACCEPTANCE_INSTANCE_SET")
    for accepted, instance in zip(accepted_instances, document["instances"]):
        expected_instance = {key: instance[key] for key in (
            "slot_instance_id", "object_identity", "physical_node_id", "source_identity",
            "native_source_sha256", "owner_source_view_sha256")}
        expected_instance.update(
            quantity_occurrence_id=instance["quantity_reconciliation"]["source_quantity"]["occurrence_id"],
            quantity_snapshot_ref=instance["quantity_reconciliation"]["source_quantity"]["snapshot_ref"],
            source_factor_ref=instance["factors"]["A1-A3"]["source_ref"])
        _need(type(accepted) is dict and set(accepted) == set(expected_instance) | {"owner_source_eligibility_ref"}
            and all(accepted[key] == value for key, value in expected_instance.items()) and
            accepted["owner_source_eligibility_ref"] in refs,
            "LOCAL_PROJECT_ACCEPTANCE_INSTANCE_JOIN", instance["slot_instance_id"])
    return {"status": "accepted", "acceptance_id": record["acceptance_id"],
        "record_sha256": expected, "current_binding": record["current_binding"],
        "original_store": record["original_store"], "claim_scope": record["claim_scope"],
        "method_acceptance_ref": method["acceptance_ref"],
        "producer_acceptance_ref": producer["acceptance_ref"],
        "ordinary_entry_package": record["ordinary_entry_package"],
        "new_scientific_acceptance_created": False}


def _local_acceptance_pairs(pairs):
    out = {}
    for key, value in pairs:
        _need(key not in out, "LOCAL_PROJECT_ACCEPTANCE_DUPLICATE_KEY", key)
        out[key] = value
    return out


def _local_project_baseline_facts(original_project_input_raw, quantity_bindings,
        document, rows, acceptance):
    trace = _original_token_trace(original_project_input_raw)
    ledger = _json_instance_ledger(original_project_input_raw, quantity_bindings, rows)
    for original, row in zip(trace["instances"], ledger):
        factor = original["factors"]["A1-A3"]
        quantity = original["quantity_reconciliation"]
        row["display_provenance"] = {
            "source_identity": original["source_identity"],
            "native_source_sha256": original["native_source_sha256"],
            "owner_source_view_sha256": original["owner_source_view_sha256"],
            "source_method_label": factor["source_method_label"],
            "formal_indicator_id": factor["formal_indicator_id"],
            "source_label": factor["source_label"], "module": factor["module"],
            "dataset_method_refs": trace["method"]["dataset_method_refs"],
            "source_factor_ref": factor["source_ref"],
            "source_factor_subject_pointer": factor["source_subject_pointer"],
            "quantity_grain": "wall_material_aggregate",
            "quantity_snapshot_ref": quantity["source_quantity"]["snapshot_ref"],
            "quantity_occurrence_id": quantity["source_quantity"]["occurrence_id"],
            "quantity_interpretation": quantity["interpretation"],
            "assessment_purpose": trace["assessment_purpose"],
            "scope_binding": trace["scope_binding"],
            "mapping_review_ref": original["mapping_review_ref"],
            "owner_review_ref": original["owner_review_ref"],
            "applicability_review_ref": original["applicability_review_ref"],
            "face_quantity_inferred": False,
            "repeated_faces_may_be_summed": False,
            "cross_source_comparability_inferred": False,
        }
    return {
        "request_sha256": document["request_sha256"],
        "scientific_packet_sha256": document["scientific_packet_sha256"],
        "raw_snapshot_sha256": document["raw_snapshot_sha256"],
        "component_id": document["component_id"],
        "scope_binding": trace["scope_binding"],
        "coverage": trace["coverage"], "typed_missing": trace["typed_missing"],
        "method": trace["method"],
        "assessment_purpose": document["assessment_purpose"],
        "instances": ledger,
        "local_project_acceptance": acceptance,
        "output_unit": "kgCO2eq", "output_grain": "per_instance_wall_material_aggregate",
        "common_LCIA_method": {"status": "unknown", "value": None,
            "reason": "A shared output unit does not establish common method equivalence."},
        "whole_wall_sum": None, "normalized_impact": None,
        "cross_method_comparison": None, "ranking": None,
        "baseline_predecessor": None, "baseline_delta": None,
        "module_D_netted": False, "new_scientific_acceptance_created": False,
    }


def inspect_local_project_baseline_inputs(*, original_project_input_raw,
        packet_raw, request_raw, release_input_items, selected_profile_raw,
        selected_schema_raw, quantity_bindings, local_project_acceptance_raw,
        expected_local_project_acceptance_sha256):
    """Validate original DATA/quantity before Store claim; never call impact ENV."""
    document, observation, rows = _inspect_local_baseline_numeric_inputs(
        original_project_input_raw, packet_raw=packet_raw, request_raw=request_raw,
        release_input_items=release_input_items, selected_profile_raw=selected_profile_raw,
        selected_schema_raw=selected_schema_raw, quantity_bindings=quantity_bindings)
    acceptance = _local_project_acceptance_read_face(
        local_project_acceptance_raw=local_project_acceptance_raw,
        expected_local_project_acceptance_sha256=expected_local_project_acceptance_sha256,
        document=document, observation=observation,
        selected_profile_raw=selected_profile_raw, selected_schema_raw=selected_schema_raw)
    if acceptance["status"] != "accepted":
        raise CurrentR3ProducerUnavailable(acceptance["code"], tuple(acceptance["missing"]))
    return {
        "schema_version": "mas-local-project-baseline-inspection/1.0-source-proposed",
        "status": "LOCAL_BASELINE_INPUTS_PREVALIDATED",
        "input_sha256": hashlib.sha256(original_project_input_raw).hexdigest(),
        "facts": _local_project_baseline_facts(original_project_input_raw,
            quantity_bindings, document, rows, acceptance),
        "impact_kernel_call_count": 0, "Store_called": False,
        "scientific_acceptance_created": False,
    }


def produce_local_project_baseline(*, original_project_input_raw,
        packet_raw, request_raw, release_input_items, selected_profile_raw,
        selected_schema_raw, quantity_bindings, local_project_acceptance_raw,
        expected_local_project_acceptance_sha256):
    """Called only by original Store's actual claimed execute callback.

    Rechecks the same explicit inputs, then calls the fixed ENV native-volume
    export once per positive instance. It creates no Store or accepted record.
    Pending independent science acceptance prevents all impact calls.
    """
    document, observation, rows = _inspect_local_baseline_numeric_inputs(
        original_project_input_raw, packet_raw=packet_raw, request_raw=request_raw,
        release_input_items=release_input_items, selected_profile_raw=selected_profile_raw,
        selected_schema_raw=selected_schema_raw, quantity_bindings=quantity_bindings)
    acceptance = _local_project_acceptance_read_face(
        local_project_acceptance_raw=local_project_acceptance_raw,
        expected_local_project_acceptance_sha256=expected_local_project_acceptance_sha256,
        document=document, observation=observation,
        selected_profile_raw=selected_profile_raw, selected_schema_raw=selected_schema_raw)
    if acceptance["status"] != "accepted":
        raise CurrentR3ProducerUnavailable(acceptance["code"], tuple(acceptance["missing"]))
    calls = 0
    for row in rows:
        if row["reconciliation"] is None:
            continue  # Explicit measured zero DATA remains an inactive numeric row.
        quantity, factor = row["original_quantity"], row["original_factor"]
        impact = calculate_native_volume_intensity_impact(
            assessment_purpose=document["assessment_purpose"],
            native_project_volume=quantity["source_quantity"]["value"],
            native_project_unit=quantity["source_quantity"]["machine_unit"],
            source_intensity_per_m3=factor["factor_value"],
            source_intensity_unit=factor["machine_unit"], output_unit="kgCO2eq")
        calls += 1
        row.update(status="LOCAL_BASELINE_PER_INSTANCE_CALCULATED",
            impact_value=impact, kernel_called=True,
            output_unit_status="PER_INSTANCE_KGCO2EQ_NO_COMMON_LCIA_OR_AGGREGATION_CLAIM")
    return {
        "schema_version": "mas-local-project-baseline-result/1.0-source-proposed",
        "status": "LOCAL_BASELINE_PRODUCED",
        "input_sha256": hashlib.sha256(original_project_input_raw).hexdigest(),
        "facts": _local_project_baseline_facts(original_project_input_raw,
            quantity_bindings, document, rows, acceptance),
        "impact_kernel_call_count": calls, "Store_called": False,
        "scientific_acceptance_created": False,
    }
