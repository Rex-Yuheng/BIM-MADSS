"""MAS pure native-volume source guard. Bytes in, Source DATA out; no IO/ENV."""
from __future__ import annotations

import copy
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re


class NativeSourceRefusal(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise NativeSourceRefusal(reason)


def _pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def _parse(raw, expected):
    require(type(raw) is bytes and type(expected) is dict, "EXACT_BYTES_AND_EXPECTED_PIN_REQUIRED")
    require(type(expected.get("bytes")) is int and len(raw) == expected["bytes"] and
            hashlib.sha256(raw).hexdigest() == expected.get("sha256"), "ORIGINAL_BYTE_PIN_MISMATCH")
    return json.loads(raw, parse_float=str, object_pairs_hook=_pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(NativeSourceRefusal("NONFINITE_SOURCE_NUMBER")))


def _same_pin(source, expected):
    return type(source) is dict and source.get("bytes") == expected.get("bytes") and source.get("sha256") == expected.get("sha256")


def _number(value):
    require(type(value) in (str, int), "SOURCE_VALUE_LITERAL_REQUIRED")
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        raise NativeSourceRefusal("SOURCE_VALUE_LITERAL_INVALID")
    require(number.is_finite(), "NONFINITE_SOURCE_NUMBER")
    return number


def _factor(module, projection, profile, record, expected_record_pin, material_id):
    projected = projection["factors"][module]
    factor = projected.get("factor")
    require(projected.get("eligible") is True and projected.get("arithmetic_performed") is False and
            type(factor) is dict, "NATIVE_SOURCE_FACTOR_UNAVAILABLE:" + module)
    origin = factor.get("origin")
    require(origin in ("native_source", "retained_precision_trace") and factor.get("state") == "recorded_value" and
            factor.get("is_project_result") is False and factor.get("source_module") == module,
            "DERIVED_OR_PROJECT_FACTOR_FORBIDDEN:" + module)
    require(factor.get("unit") == "kgCO2eq/m3" and factor.get("quantity_unit") == "m3",
            "NATIVE_VOLUME_UNIT_REQUIRED:" + module)
    source = factor["source"]
    require(_same_pin(source.get("file"), expected_record_pin), "NATIVE_RECORD_PIN_DRIFT:" + module)
    match = re.fullmatch(r"/current_environmental_factors/(0|[1-9][0-9]*)/Native factor", source.get("value_pointer", ""))
    require(match is not None, "EXACT_NATIVE_VALUE_FIELD_REQUIRED:" + module)
    index = int(match.group(1))
    pointer = "/current_environmental_factors/" + str(index)
    require(source.get("unit_pointer") == pointer + "/Native unit", "EXACT_NATIVE_UNIT_FIELD_REQUIRED:" + module)
    module_profile = profile["common_ENV"]["factors"][module]
    rows = module_profile["source_rows"]
    matched = [item for item in rows if item.get("json_pointer") == pointer]
    require(len(matched) == 1 and _same_pin(matched[0].get("source_file"), expected_record_pin),
            "PROFILE_ORIGINAL_ROW_PIN_REQUIRED:" + module)
    # The immutable delivered profile contains exact retained source rows.
    # Their original-record fidelity is owned by the existing coverage map;
    # absence of separately delivered record bytes is not a new input gate.
    row = matched[0]["row"] if record is None else record["current_environmental_factors"][index]
    expected_source_module = module if origin == "native_source" else module + "_locked_precise"
    require(row.get("Material ID") == material_id and row.get("Module") == expected_source_module,
            "SOURCE_MATERIAL_OR_MODULE_DRIFT:" + module)
    canonical_pointer = None
    if origin == "retained_precision_trace":
        require(row.get("Row role") == "precision_trace" and row.get("Existing application factor") is None and
                row.get("Application unit") in (None, ""), "PRECISE_NATIVE_TRACE_NOT_APPLICATION_MAPPING:" + module)
        canonical_rows = [item for item in rows if item.get("row", {}).get("Module") == module and
                          item["row"].get("Row role") == "canonical_selection"]
        require(len(canonical_rows) == 1 and _same_pin(canonical_rows[0].get("source_file"), expected_record_pin),
                "PRECISE_TRACE_CANONICAL_SOURCE_BINDING_REQUIRED:" + module)
        canonical_row = canonical_rows[0]["row"]
        canonical_pointer = canonical_rows[0]["json_pointer"]
        for field in ("Material ID", "Dataset UUID", "Dataset version", "Declared reference flow",
                      "Method or source A2 marker", "Indicator", "Scenario", "Native unit"):
            require(row.get(field) == canonical_row.get(field), "PRECISE_TRACE_SCOPE_MISMATCH:" + module + ":" + field)
        require(canonical_row.get("Value state") == "recorded_value", "CANONICAL_SOURCE_NOT_RECORDED:" + module)
        trace_refs = projected.get("source_trace_refs", [])
        require(all(any(ref.get("json_pointer") == expected_pointer and _same_pin(ref.get("file"), expected_record_pin)
                        for ref in trace_refs) for expected_pointer in (pointer, canonical_pointer)),
                "PRECISE_TRACE_EXACT_POINTER_CHAIN_REQUIRED:" + module)
    require(row.get("Native unit") == "kgCO2eq/m3", "RAW_SOURCE_MASS_OR_AREA_FACTOR_REJECTED:" + module)
    require(row.get("Value state") == "recorded_value", "RAW_SOURCE_VALUE_NOT_RECORDED:" + module)
    original_value = row.get("Native factor")
    require(_number(factor.get("value")) == _number(original_value), "NATIVE_VALUE_DRIFT:" + module)
    fields = {"dataset_uuid": "Dataset UUID", "dataset_version": "Dataset version",
              "reference_flow": "Declared reference flow", "indicator": "Indicator",
              "scenario": "Scenario", "method_marker": "Method or source A2 marker"}
    for target, original in fields.items():
        require(type(row.get(original)) is str and
                (bool(row[original]) or (module == "A1-A3" and target == "scenario" and row[original] == "")) and
                source.get(target) == row[original],
                "SOURCE_IDENTITY_FLOW_OR_SCENARIO_DRIFT:" + module + ":" + target)
    selected = module_profile["selected_factor"]
    require(selected.get("origin") == origin and selected.get("contains_existing_application_mapping") is False and
            selected.get("is_project_result") is False and selected.get("unit") == "kgCO2eq/m3" and
            selected.get("value_field") == "Native factor" and selected.get("unit_field") == "Native unit" and
            selected.get("source_index") == index, "PROFILE_NATIVE_SELECTION_REQUIRED:" + module)
    require(_number(selected.get("value")) == _number(original_value), "PROFILE_NATIVE_VALUE_DRIFT:" + module)
    for name in ("dataset_uuid", "dataset_version", "reference_flow", "scenario"):
        require(selected.get(name) == source[name], "PROFILE_SOURCE_SCOPE_DRIFT:" + module + ":" + name)
    copied = matched[0]["row"]
    require(copied == row, "PROFILE_ORIGINAL_NATIVE_ROW_NOT_IDENTICAL:" + module)
    return {"status": "native_source_validated", "value_original_literal": str(original_value),
            "raw_unit": "kgCO2eq/m3", "source_module": module, "origin": origin,
            "source_record_module": expected_source_module, "canonical_module_row_pointer": canonical_pointer,
            "source_ref": copy.deepcopy(source), "source_record_row_pointer": pointer,
            "factor_arithmetic_performed": False,
            **({"empty_production_scenario_preserved": True}
               if module == "A1-A3" and source["scenario"] == "" else {})}


def validate_native_volume_source_candidate(*, projection_raw, projection_pin,
        source_profile_raw, source_profile_pin, source_record_pin,
        expected_material_id, expected_selected_C_modules, source_record_raw=None):
    """No release IDs invented; a selected ineligible module blocks this route.

    Expected pins and selected coverage must come from the independently bound
    manifest/owner input. This function cannot establish trust in caller pins.
    D is checked independently and never blocks the A1-A3 + selected-C route.
    """
    selected = copy.deepcopy(expected_selected_C_modules)
    base = {"source_validation_only": True, "runtime_consumable": False,
            "scientific_ready": False, "selected_C_modules": selected,
            "factor_arithmetic_performed": False, "impact_calculation_performed": False}
    try:
        require(selected in (["C3"], ["C4"], ["C3", "C4"]), "INDEPENDENT_SELECTED_C_REQUIRED")
        projection = _parse(projection_raw, projection_pin)
        profile = _parse(source_profile_raw, source_profile_pin)
        record = None if source_record_raw is None else _parse(source_record_raw, source_record_pin)
        require(projection.get("schema_version") == "col-native-volume-env-source-input/0.1-preparation",
                "NATIVE_VOLUME_PROJECTION_SCHEMA_REQUIRED")
        require(projection.get("identity", {}).get("permanent_id") == profile.get("identity", {}).get("permanent_id") ==
                expected_material_id, "PROFILE_MATERIAL_IDENTITY_DRIFT")
        require(_same_pin(projection.get("source_profile"), source_profile_pin) and
                _same_pin(projection.get("source_record"), source_record_pin) and
                _same_pin(profile.get("source_record"), source_record_pin), "PROJECTION_SOURCE_PIN_DRIFT")
        require(projection.get("source_selected_C_modules") == profile["common_ENV"]["selected_C_modules"] == selected,
                "SELECTED_C_CANNOT_BE_SILENTLY_FILTERED")
        contract = projection.get("input_contract", {})
        require(contract.get("raw_factor_unit") == "kgCO2eq/m3" and contract.get("actual_quantity_unit") == "m3" and
                all(contract.get(name) is False for name in ("derived_factor_fallback_permitted",
                    "mass_or_area_factor_fallback_permitted", "factor_conversion_permitted", "extra_thickness_multiplier_permitted")) and
                projection.get("new_factor_arithmetic") is False, "NATIVE_ONLY_NO_CONVERSION_CONTRACT_REQUIRED")
        validated = {m: _factor(m, projection, profile, record, source_record_pin, expected_material_id)
                     for m in ("A1-A3", *selected)}
        try:
            d = _factor("D", projection, profile, record, source_record_pin, expected_material_id)
            d.update(event_use_status="unavailable", event_value=None,
                     reason="NATIVE_SOURCE_VALIDITY_IS_NOT_D_SCENARIO_OR_EVENT_ALLOCATION")
        except (ValueError, KeyError, IndexError, TypeError) as error:
            d = {"status": "unavailable", "value_original_literal": None, "reason": str(error), "event_value": None}
        return {**base, "status": "native_source_fields_validated_not_admitted", "factors": validated, "D": d,
                "validation_source": "immutable_profile_retained_native_rows" if record is None else "explicitly_supplied_exact_record_bytes",
                "source_projection_pin": copy.deepcopy(projection_pin)}
    except (ValueError, KeyError, IndexError, TypeError) as error:
        return {**base, "status": "unavailable", "factors": None, "D": None,
                "reason": str(error), "value": None, "selected_scope_reduced": False}
