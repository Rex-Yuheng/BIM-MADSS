"""Local candidate SIRADOS source-service input; not a formal release contract.

Construction owns source review and immutable release publication. Schema
validation neither verifies the referenced files nor admits scientific input.
No prices, quantities, factors, service periods or ECO results are defaulted.
JSON Schema: https://json-schema.org/draft/2020-12
Specification source: https://github.com/json-schema-org/json-schema-spec
"""
from __future__ import annotations

import copy
import json
from typing import Any


SCHEMA_VERSION = "mas-eco-source-service-candidate/1.0-source"
SERVICE_TYPES = ("scaffolding", "whole_wall_demolition", "disposal", "maintenance")
_DECIMAL = r"^-?(0|[1-9][0-9]*)(\.[0-9]+)?$"


def _object(properties: dict, required: tuple | list | None = None) -> dict:
    return {"type": "object", "properties": properties,
            "required": list(properties if required is None else required), "additionalProperties": False}


def eco_input_schema() -> dict[str, Any]:
    """Return a fresh Draft 2020-12 schema for source-only collection.

    A partial set of found services is valid source collection. The validation
    report lists absent service classes; absence never becomes a zero price.
    """
    text = {"type": "string", "minLength": 1}
    nullable_text = {"type": ["string", "null"], "minLength": 1}
    decimal = {"type": "string", "pattern": _DECIMAL}
    nullable_decimal = {"type": ["string", "null"], "pattern": _DECIMAL}
    text_list = {"type": "array", "items": text, "uniqueItems": True}
    pin = _object({"path": text, "bytes": {"type": "integer", "minimum": 1},
                   "sha256": {"type": "string", "pattern": r"^[a-f0-9]{64}$"}})
    period = _object({
        "status": {"enum": ["declared", "not_declared"]},
        "value": nullable_decimal, "unit": nullable_text,
        "source_reference": nullable_text,
    })
    period["allOf"] = [
        {"if": {"properties": {"status": {"const": "declared"}}},
         "then": {"properties": {"value": decimal, "unit": text, "source_reference": text}},
         "else": {"properties": {"value": {"type": "null"}, "unit": {"type": "null"}}}},
    ]
    inclusion = _object({"status": {"enum": ["included", "excluded", "not_declared"]},
                         "source_reference": nullable_text})
    common_rule = {
        "source_rule_reference": text, "native_unit": text,
        "quantity_basis_reference": text,
        "multiply_by_material_layer_count": {"const": False},
        "charge_shared_scaffolding_again": {"const": False},
    }
    scaffolding = _object({
        **common_rule, "kind": {"const": "source_scaffolding_rule"},
        "shared_rule_id": text,
        "erection_and_disassembly": {"$ref": "#/$defs/inclusion"},
        "transport": {"$ref": "#/$defs/inclusion"},
        "included_period": {"$ref": "#/$defs/period"},
        "additional_period": {"$ref": "#/$defs/period"},
        "additional_period_position_reference": nullable_text,
        "application_scope": text,
    })
    whole_component = _object({
        **common_rule, "kind": {"const": "whole_component_source_rule"},
        "assessment_grain": {"const": "whole_wall_component"},
        "application_scope": text,
        "counting_rule": {"const": "whole_component_once_not_once_per_material_layer"},
        "shared_scaffolding_rule_ref": nullable_text,
        "related_service_inclusions": text_list,
    })
    maintenance = _object({
        **common_rule, "kind": {"const": "source_maintenance_rule"},
        "application_scope": text, "source_period": {"$ref": "#/$defs/period"},
        "shared_scaffolding_rule_ref": nullable_text,
    })
    record = _object({
        "service_type": {"enum": list(SERVICE_TYPES)},
        "source_id": text, "source_type": text, "source_reference": text,
        "position": _object({"id": text, "text": text}),
        "price_date_or_year": text,
        "currency": {"type": "string", "pattern": r"^[A-Z]{3}$"},
        "region": text, "unit": text,
        "Mittel": {**decimal, "description": "Original declared Mittel lexeme, never reconstructed from trace prices."},
        "net_basis": {"enum": ["net", "gross", "not_declared"]},
        "vat": _object({"status": {"enum": ["included", "excluded", "not_declared"]},
                         "rate_percent": nullable_decimal, "source_reference": nullable_text}),
        "installed_service_boundary": text,
        "included": text_list, "excluded": text_list, "warnings": text_list,
        "source_pins": {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/source_pin"}},
        "review_status": text,
        "permitted_use": {"type": "array", "minItems": 1, "items": text, "uniqueItems": True},
        "quantity_rule": {"oneOf": [{"$ref": "#/$defs/scaffolding_rule"},
            {"$ref": "#/$defs/whole_component_rule"}, {"$ref": "#/$defs/maintenance_rule"}]},
        "trace_fields": {"type": "object", "additionalProperties": {"type": ["string", "null"]}},
    }, required=["service_type", "source_id", "source_type", "source_reference", "position",
        "price_date_or_year", "currency", "region", "unit", "Mittel", "net_basis", "vat",
        "installed_service_boundary", "included", "excluded", "warnings", "source_pins",
        "review_status", "permitted_use", "quantity_rule"])
    record["allOf"] = [
        {"if": {"properties": {"service_type": {"const": service}}},
         "then": {"properties": {"quantity_rule": {"$ref": reference}}}}
        for service, reference in (
            ("scaffolding", "#/$defs/scaffolding_rule"),
            ("whole_wall_demolition", "#/$defs/whole_component_rule"),
            ("disposal", "#/$defs/whole_component_rule"),
            ("maintenance", "#/$defs/maintenance_rule"),
        )
    ]
    context = _object({
        "construction_year": {"type": "integer", "minimum": 1},
        "location": text, "scaffold_weeks": {"type": "number", "exclusiveMinimum": 0},
        "actual_wall_identity_reference": text,
        "quantity_references": {"type": "array", "items": text, "uniqueItems": True},
    }, required=[])
    schema = _object({
        "schema_version": {"const": SCHEMA_VERSION},
        "source_evidence_only": {"const": True},
        "accepted_scientific_input": {"const": False},
        "context": context,
        "services": {"type": "array", "minItems": 1, "items": {"$ref": "#/$defs/service"}},
    }, required=["schema_version", "source_evidence_only", "accepted_scientific_input", "services"])
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:mas:local-source-candidate:eco-services:1.0-source",
        "title": "MAS local candidate ECO source-service collection; no scientific admission",
        "description": "Local Source interface only; formal Construction release and owning ECO gates remain separate.",
        **schema,
        "$defs": {"source_pin": pin, "period": period, "inclusion": inclusion,
                  "scaffolding_rule": scaffolding, "whole_component_rule": whole_component,
                  "maintenance_rule": maintenance, "service": record},
    }


def validate_eco_service_bundle(bundle: dict) -> dict[str, Any]:
    """Validate shape using official jsonschema; preserve input, calculate nothing."""
    base = {
        "schema_version": SCHEMA_VERSION, "source_evidence_only": True,
        "accepted_scientific_input": False, "scientific_admission_created": False,
        "source_pin_verification_performed": False, "ECO_calculated": False,
        "quantity_mapping_performed": False, "formal_release_gates_satisfied_by_this_check": False,
    }
    try:
        if type(bundle) is not dict:
            raise TypeError("bundle")
        # Only ordinary JSON values are accepted; nonfinite numeric tokens fail.
        json.dumps(bundle, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError, OverflowError):
        return {**base, "status": "invalid", "valid": False,
                "errors": [{"path": "", "rule": "json_object", "code": "ECO_JSON_OBJECT_REQUIRED"}]}
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return {**base, "status": "validation_unavailable", "valid": False,
                "errors": [{"path": "", "code": "JSONSCHEMA_DEPENDENCY_UNAVAILABLE"}]}
    validator = Draft202012Validator(eco_input_schema())
    errors = []
    for error in validator.iter_errors(bundle):
        path = "/" + "/".join(str(item).replace("~", "~0").replace("/", "~1") for item in error.absolute_path)
        errors.append({"path": path, "rule": error.validator, "code": "ECO_SOURCE_SCHEMA_MISMATCH",
                       "message": error.message})
    if errors:
        return {**base, "status": "invalid", "valid": False, "errors": errors}
    for index, service in enumerate(bundle["services"]):
        if service["quantity_rule"]["native_unit"] != service["unit"]:
            errors.append({"path": f"/services/{index}/quantity_rule/native_unit",
                           "code": "ECO_NATIVE_PRICE_UNIT_MISMATCH"})
    if errors:
        return {**base, "status": "invalid", "valid": False, "errors": errors}
    present = {service["service_type"] for service in bundle["services"]}
    return {**base, "status": "source_evidence_only", "valid": True, "errors": [],
            "bundle": copy.deepcopy(bundle), "service_record_count": len(bundle["services"]),
            "missing_service_types": [service for service in SERVICE_TYPES if service not in present],
            "limits": ["Shape validation does not verify source pins, source review or permitted-use truth.",
                       "Native source units and Mittel remain unchanged; no quantities or totals are calculated.",
                       "Scaffolding/shared whole-component rules require owning quantity and double-counting checks.",
                       "Formal immutable Construction release and ECO owner gates remain required."]}


__all__ = ["SCHEMA_VERSION", "SERVICE_TYPES", "eco_input_schema", "validate_eco_service_bundle"]
