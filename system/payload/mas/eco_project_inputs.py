"""Fillable project ECO observations; no admission, service rule or calculation.

The authorised MAS-local R2 metadata and the existing A28/implementation method
references inform this Source interface. Private source pins are not opened.
Exact references await the existing owning consumers, never acting as their
verification results.
Scaffold use/allocation rules remain pending the human's requested review.
"""
from __future__ import annotations

import copy
from datetime import date
from decimal import Decimal
from fractions import Fraction
import json
from typing import Any


SCHEMA_VERSION = "mas-eco-project-service-input/2.0-source"
SLOTS = ("CORE", "INSL", "INTF", "EXTF")
_SCAFFOLD_PHASE_FIELDS = (
    ("scaffold_installation_weeks", "installation_weeks"),
    ("scaffold_replacement_weeks", "replacement_weeks"),
)
METADATA_REFS = (
    {"relative_path": "eco_preparation_metadata_r2/COL_MAS_EXTERNAL_WALL_ECO_SOURCE_PREPARATION_METADATA_RETURN_R2.json",
     "bytes": 11736, "sha256": "47ebc0836cc2e892a51935437b8cba962c1911c8704572d650cc88f0f2b7e556"},
    {"relative_path": "eco_preparation_metadata_r2/COL_EXTERNAL_WALL_ECO_SOURCE_PREPARATION_NON_AUTHOR_QA_R2.json",
     "bytes": 15933, "sha256": "0474307e2749e7cbfa8356a7b8c9a3db66dbb1a4861ccc7ab4bb4da47788c26a"},
)
EXISTING_MAINTENANCE_FORMULA_REF = {
    "rule_id": "BNB_0p1_percent_on_one_reviewed_installed_cost_basis",
    "contract_ref": {"relative_path": "authority/structure/structure_audited_dual_line_lifecycle_cost_successor_contract_a28.json",
                     "bytes": 8763, "sha256": "da75d18b24b87f26e98998299ed61bab464b4973e149f5292c0b208b427c9f7f"},
    "contract_pointer": "/affected_semantics/cost_method",
    "implementation_ref": {"relative_path": "bim_agent_prototype/agents/economic_performance_screening_agent/implementation.py",
                           "bytes": 71894, "sha256": "8d2a92b7aaaa58a28814b1c738598c5b1ef675ddcb4b07223cbe833f272a7492"},
    "implementation_line_start": 434, "implementation_line_end": 483,
    "annual_rate_lexeme": "0.001", "first_year": 1, "last_year": 50,
    "maintenance_in_main_front": False, "scientific_qualification_inferred": False,
}
_DECIMAL = r"^(0|[1-9][0-9]*)(\.[0-9]+)?$"
_HASH = r"^[a-f0-9]{64}$"


def _object(properties: dict, *, required=None) -> dict:
    return {"type": "object", "properties": properties,
            "required": list(properties if required is None else required), "additionalProperties": False}


def _nullable(schema: dict) -> dict:
    return {"anyOf": [schema, {"type": "null"}]}


def eco_project_input_schema() -> dict[str, Any]:
    """Fresh Draft 2020-12 input form; it is not a formal release profile."""
    text = {"type": "string", "minLength": 1, "pattern": r"\S"}
    nullable_text = _nullable(text)
    nullable_date = _nullable({**text, "pattern": r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"})
    sha = {"type": "string", "pattern": _HASH}
    decimal = {"type": "string", "pattern": _DECIMAL, "maxLength": 1000}
    phase_weeks = _nullable({"type": "integer", "minimum": 0,
                             "description": "User project scenario only; zero creates no approved zero cost."})
    pin = _object({"relative_path": {**text, "pattern": r"^[^:\\\x00]+$"},
                   "bytes": {"type": "integer", "minimum": 1}, "sha256": sha})
    quantity = _object({"value_lexeme": decimal, "unit": text,
                        "measurement_ref": {"$ref": "#/$defs/pin"}})
    profile = _object({
        "release_id": text, "member_record_id": text, "profile_id": text,
        "profile_version": text, "profile_content_sha256": sha,
        "release_manifest_sha256": sha, "member_sha256": sha,
    })
    library = _object({
        "release_id": text, "member_record_id": text, "permanent_id": text,
        "version": text, "content_sha256": sha, "release_manifest_sha256": sha,
        "member_sha256": sha, "producer_domain": text,
        "producer_commit": {"type": "string", "pattern": r"^[a-f0-9]{40}$"},
        "admission_receipt_ref": {"$ref": "#/$defs/pin"},
    })
    freeze = _object({
        "binding_kind": {"const": "admitted_complete_current_freeze"},
        "mode_id": {"const": "material_mode"}, "workflow_path": {"const": "path_b"},
        "freeze_id": text, "snapshot_id": text, "assessment_context_sha256": sha,
        "component_scope_id": text,
        "wall_identity": _object({"document_unique_id": text, "wall_unique_id": text,
                                  "wall_version_guid": text}),
        "freeze_pin": {"$ref": "#/$defs/pin"}, "admission_receipt_ref": {"$ref": "#/$defs/pin"},
    })
    layer = _object({
        "slot": {"enum": list(SLOTS)}, "layer_index": _nullable({"type": "integer", "minimum": 0, "maximum": 3}),
        "material_id": nullable_text, "material_version": nullable_text,
        "thickness": _nullable({"$ref": "#/$defs/quantity"}),
        "admitted_library_member_ref": _nullable({"$ref": "#/$defs/library_member"}),
        "freeze_id": nullable_text, "snapshot_id": nullable_text,
    })
    coverage = _object({"slot": {"enum": list(SLOTS)}, "fraction_lexeme": decimal})
    demolition_service = _object({
        "service_line_id": text, "operation_id": text, "charge_key": text,
        "formal_profile_ref": {"$ref": "#/$defs/formal_profile_ref"},
        "applicability_review_ref": {"$ref": "#/$defs/pin"},
        "native_quantity": {"$ref": "#/$defs/quantity"}, "source_native_unit": text,
        "coverage": {"type": "array", "minItems": 1, "items": coverage},
        "disposal_boundary": _object({"status": {"enum": ["included", "excluded", "not_declared"]},
            "waste_stream_ids": {"type": "array", "items": text, "uniqueItems": True}}),
    })
    disposal_service = _object({
        "service_line_id": text, "operation_id": text, "charge_key": text,
        "formal_profile_ref": {"$ref": "#/$defs/formal_profile_ref"},
        "applicability_review_ref": {"$ref": "#/$defs/pin"},
        "native_quantity": {"$ref": "#/$defs/quantity"}, "source_native_unit": text,
        "waste_stream_ids": {"type": "array", "minItems": 1, "items": text, "uniqueItems": True},
    })
    proposed_allocation = _object({"component_scope_id": text, "share_lexeme": decimal,
        "proposal_ref": {"$ref": "#/$defs/pin"}})
    scaffold_service = _object({
        "service_line_id": text, "physical_event_id": text, "charge_key": text,
        "operation": {"enum": ["erection", "dismantling", "rental", "other_declared"]},
        "formal_profile_ref": {"$ref": "#/$defs/formal_profile_ref"},
        "applicability_review_ref": {"$ref": "#/$defs/pin"},
        "native_quantity": {"$ref": "#/$defs/quantity"}, "source_native_unit": text,
        "allocations_proposed": {"type": "array", "items": proposed_allocation},
    })
    source_cycle = _object({"basis": {"const": "source_supported_maintenance_cycle"},
        "period": {"$ref": "#/$defs/quantity"}, "formal_profile_ref": {"$ref": "#/$defs/formal_profile_ref"}})
    assumption_cycle = _object({"basis": {"const": "project_assumption"}, "assumption_id": text,
        "period": {"$ref": "#/$defs/quantity"}, "reason": text})
    formula = _object({"rule_id": text, "version": text, "content_sha256": sha,
        "record_pin": {"$ref": "#/$defs/pin"}, "original_approval_ref": {"$ref": "#/$defs/pin"},
        "approved_scope": text, "covered_parameter_names": {"type": "array", "items": text, "uniqueItems": True},
        "parameter_contract": {"type": "array", "items": _object({"name": text, "unit": text,
            "kind": {"enum": ["coefficient", "project_input", "maintenance_cycle"]}})}})
    parameter = _object({"name": text, "value_lexeme": {"type": "string", "pattern": r"^-?(0|[1-9][0-9]*)(\.[0-9]+)?$", "maxLength": 1000},
        "unit": text, "basis": {"enum": ["accepted_rule_source", "project_input", "source_supported_cycle", "project_assumption"]},
        "reference": {"$ref": "#/$defs/pin"}})
    cost_basis = _object({"basis_id": text, "basis_source": {"enum": ["BKI", "SIRADOS"]},
        "amount_lexeme": decimal, "currency": {"const": "EUR"}, "assessment_grain": text, "scope_id": text,
        "reviewed_basis_ref": {"$ref": "#/$defs/pin"}, "coverage_receipt_ref": {"$ref": "#/$defs/pin"}})
    schema = _object({
        "schema_version": {"const": SCHEMA_VERSION},
        "project_context": _object({"location": text,
            **{context_key: copy.deepcopy(phase_weeks) for context_key, _ in _SCAFFOLD_PHASE_FIELDS}},
            required=["location"]),
        "freeze_binding": _nullable({"$ref": "#/$defs/freeze_binding"}),
        "layers": {"type": "array", "maxItems": 4, "items": layer},
        "whole_wall_demolition": _object({
            "operation_id": nullable_text,
            "trigger": _nullable(_object({"kind": {"const": "explicit_whole_wall_demolition"},
                                           "decision_ref": {"$ref": "#/$defs/pin"}})),
            "native_measurement": _nullable({"$ref": "#/$defs/quantity"}), "source_native_unit": nullable_text,
            "services": {"type": "array", "items": demolition_service},
            "separate_disposal_services": {"type": "array", "items": disposal_service},
        }),
        "scaffold": _object({
            "physical_event_id": nullable_text, "scaffold_id": nullable_text, "use": nullable_text,
            "load_class": nullable_text, "width_class": nullable_text,
            "measurement_basis": _nullable({"const": "actual_outer_scaffold_dimensions"}),
            "outer_dimensions": _object({name: _nullable({"$ref": "#/$defs/quantity"})
                                          for name in ("length", "width", "height")}),
            "phase_durations": _object({phase_key: copy.deepcopy(phase_weeks)
                                         for _, phase_key in _SCAFFOLD_PHASE_FIELDS}),
            "interval": _object({"interval_id": nullable_text, "start_date": nullable_date, "end_date": nullable_date,
                "duration_weeks": _nullable(decimal), "duration_basis": _nullable({"const": "event_bound_declared"})}),
            "rule_review": _object({"status": {"const": "pending_human_rule_review"},
                                    "selected_rule_ref": {"type": "null"}}),
            "services": {"type": "array", "items": scaffold_service},
        }),
        "maintenance": _object({"available_formula_ref": {"const": copy.deepcopy(EXISTING_MAINTENANCE_FORMULA_REF)},
            "accepted_formula_ref": _nullable(formula), "installed_cost_basis": _nullable(cost_basis),
            "parameters": {"type": "array", "items": parameter}, "source_cycle": _nullable(source_cycle),
            "project_assumption_cycle": _nullable(assumption_cycle),
            "events": {"type": "array", "items": _object({"event_id": text,
                "rule_id": text,
                "affected_slots": {"type": "array", "minItems": 1, "uniqueItems": True, "items": {"enum": list(SLOTS)}}})}}),
    })
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "$id": "urn:mas:local-source-input:eco-project-services:2.0-source",
            "title": "MAS project ECO service observations, unqualified Source input",
            "description": "Input completeness never supplies owning freeze, release, review or execution qualification.",
            **schema, "$defs": {"pin": pin, "quantity": quantity, "formal_profile_ref": profile,
                                 "library_member": library, "freeze_binding": freeze}}


def new_eco_project_inputs(*, context: dict | None = None) -> dict[str, Any]:
    """Create missing-value form; supplied human context is copied without defaults.

    Slot list order is a form layout. Actual wall layer indexes remain unknown.
    Phase weeks are project scenarios, never a physical event interval or cost.
    """
    if context is not None and type(context) is not dict:
        raise TypeError("ECO_PROJECT_CONTEXT_OBJECT_REQUIRED")
    context = copy.deepcopy(context) if context is not None else {}
    if set(context) - {"location", *(key for key, _ in _SCAFFOLD_PHASE_FIELDS)}:
        raise ValueError("NEW_TWO_PHASE_CONTEXT_REVISION_REQUIRED")
    return {
        "schema_version": SCHEMA_VERSION, "project_context": context,
        "freeze_binding": None,
        "layers": [{"slot": slot, "layer_index": None, "material_id": None, "material_version": None,
                    "thickness": None, "admitted_library_member_ref": None, "freeze_id": None, "snapshot_id": None}
                   for slot in SLOTS],
        "whole_wall_demolition": {"operation_id": None, "trigger": None, "native_measurement": None,
                                  "source_native_unit": None, "services": [], "separate_disposal_services": []},
        "scaffold": {"physical_event_id": None, "scaffold_id": None, "use": None, "load_class": None,
            "width_class": None, "measurement_basis": None,
            "outer_dimensions": {"length": None, "width": None, "height": None},
            "phase_durations": {phase_key: context.get(context_key)
                                for context_key, phase_key in _SCAFFOLD_PHASE_FIELDS},
            "interval": {"interval_id": None, "start_date": None, "end_date": None,
                         "duration_weeks": None, "duration_basis": None},
            "rule_review": {"status": "pending_human_rule_review", "selected_rule_ref": None}, "services": []},
        "maintenance": {"available_formula_ref": copy.deepcopy(EXISTING_MAINTENANCE_FORMULA_REF),
                        "accepted_formula_ref": None, "installed_cost_basis": None, "parameters": [],
                        "source_cycle": None, "project_assumption_cycle": None, "events": []},
    }


def validate_eco_project_inputs(bundle: dict) -> dict[str, Any]:
    """Validate only JSON structure and supplied consistency; perform no I/O.

    valid means no malformed value; missing inputs may remain. References and
    claimed binding kind are never treated as verified admission or currency.
    Scaffold allocations are stored as proposals and are never applied here.
    """
    result = {"schema_version": SCHEMA_VERSION, "qualification_ceiling": "project_input_preparation_only",
        "scientificReady": False, "accepted_scientific_input": False, "admission_created": False,
        "runtime_grant_created": False, "source_pin_verification_performed": False,
        "ECO_calculated": False, "quantity_conversion_performed": False,
        "whole_wall_event_derived_from_material_replacement": False,
        "scaffold_rule_status": "pending_human_rule_review", "scaffold_rule_applied": False,
        "allocation_applied": False, "maintenance_rule_applied": False, "formula_evaluated": False,
        "existing_maintenance_approval_reissued": False,
        "effects": {"Store_called": False, "ENV_called": False, "Host_called": False,
                    "LLM_called": False, "authority_activated": False},
        "qualification_gaps": ["CURRENT_COMPLETE_FREEZE_REQUIRES_EXISTING_OWNER_VERIFICATION",
            "EXACT_LIBRARY_ADMISSION_AND_ACTUAL_LAYER_FIT_REQUIRE_EXISTING_OWNER_VERIFICATION",
            "FORMAL_SERVICE_PROFILE_CONSUMPTION_AND_SOURCE_APPLICABILITY_NOT_PERFORMED",
            "SCAFFOLD_RULE_PENDING_HUMAN_REVIEW", "EXACT_EXISTING_MAINTENANCE_RULE_AND_ORIGINAL_APPROVAL_COVERAGE_NOT_VERIFIED"],
        "metadata_refs": copy.deepcopy(list(METADATA_REFS)),
    }
    missing, invalid = [], []
    def issue(target, path, code):
        item = {"path": path, "code": code}
        if item not in target:
            target.append(item)
    try:
        if type(bundle) is not dict:
            raise TypeError("bundle")
        json.dumps(bundle, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError, OverflowError):
        return {**result, "status": "invalid", "valid": False, "schema_valid": False,
                "required_inputs_complete": False, "missing": [],
                "invalid": [{"path": "", "code": "ECO_PROJECT_JSON_OBJECT_REQUIRED"}]}
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        return {**result, "status": "validation_unavailable", "valid": False, "schema_valid": False,
                "required_inputs_complete": False, "missing": [],
                "invalid": [{"path": "", "code": "JSONSCHEMA_DEPENDENCY_UNAVAILABLE"}]}
    shape_errors = list(Draft202012Validator(eco_project_input_schema()).iter_errors(bundle))
    for error in shape_errors:
        path = "/" + "/".join(str(item) for item in error.absolute_path)
        if error.validator == "required":
            for name in error.validator_value:
                if name not in error.instance:
                    issue(missing, path.rstrip("/") + "/" + name, "REQUIRED_PROJECT_INPUT_MISSING")
        else:
            issue(invalid, path, "ECO_PROJECT_SCHEMA_MISMATCH")
    # Malformed nested values must not enter Decimal/date/reference comparisons.
    if invalid:
        return {**result, "status": "invalid", "valid": False, "schema_valid": False,
                "required_inputs_complete": False, "missing": missing, "invalid": invalid}
    if shape_errors:
        return {**result, "status": "pending_inputs", "valid": True, "schema_valid": False,
                "required_inputs_complete": False, "missing": missing, "invalid": [],
                "bundle": copy.deepcopy(bundle)}

    # JSON Schema's integer accepts 4.0; the user contract requires integer input.
    phase_paths = set()
    for context_key, phase_key in _SCAFFOLD_PHASE_FIELDS:
        context_value = bundle["project_context"].get(context_key)
        phase_value = bundle["scaffold"]["phase_durations"][phase_key]
        phase_path = "/scaffold/phase_durations/" + phase_key
        for value, path in ((context_value, "/project_context/" + context_key), (phase_value, phase_path)):
            phase_paths.add(path)
            if value is None:
                issue(missing, path, "PROJECT_PHASE_WEEKS_REQUIRED")
            elif type(value) is not int or value < 0:
                issue(invalid, path, "NONNEGATIVE_INTEGER_PHASE_WEEKS_REQUIRED")
        if type(context_value) is int and type(phase_value) is int and context_value != phase_value:
            issue(invalid, phase_path, "PROJECT_PHASE_WEEKS_MISMATCH")

    def walk(value, path=""):
        if value is None:
            if path not in phase_paths and path not in ("/maintenance/project_assumption_cycle", "/maintenance/source_cycle", "/scaffold/rule_review/selected_rule_ref"):
                issue(missing, path, "EXACT_ADMITTED_CURRENT_FREEZE_BINDING_REQUIRED" if path == "/freeze_binding"
                      else "EXISTING_MAINTENANCE_RULE_APPLICABILITY_BINDING_REQUIRED" if path == "/maintenance/accepted_formula_ref"
                      else "ONE_REVIEWED_INSTALLED_COST_BASIS_BINDING_REQUIRED" if path == "/maintenance/installed_cost_basis"
                      else "REQUIRED_PROJECT_INPUT_MISSING")
        elif type(value) is dict:
            if set(("value_lexeme", "unit", "measurement_ref")).issubset(value):
                if Decimal(value["value_lexeme"]) <= 0:
                    issue(invalid, path + "/value_lexeme", "POSITIVE_NATIVE_QUANTITY_REQUIRED")
            if "relative_path" in value:
                parts = value["relative_path"].split("/")
                if parts[0] == "" or any(part in ("", ".", "..") or part.lower() == "latest" for part in parts):
                    issue(invalid, path + "/relative_path", "EXACT_LOCAL_RELATIVE_REFERENCE_REQUIRED")
            for key, item in value.items():
                walk(item, path + "/" + key)
        elif type(value) is list:
            for index, item in enumerate(value):
                walk(item, path + "/" + str(index))
    walk(bundle)
    freeze = bundle.get("freeze_binding") or {}
    layers = bundle.get("layers", [])
    seen_slots, seen_indexes = set(), set()
    for index, layer in enumerate(layers):
        path = f"/layers/{index}"
        slot = layer.get("slot")
        if slot in seen_slots:
            issue(invalid, path + "/slot", "DUPLICATE_ACTUAL_LAYER_SLOT")
        seen_slots.add(slot)
        position = layer.get("layer_index")
        if position is not None:
            if position in seen_indexes:
                issue(invalid, path + "/layer_index", "DUPLICATE_ACTUAL_LAYER_INDEX")
            seen_indexes.add(position)
        for key in ("freeze_id", "snapshot_id"):
            if layer.get(key) is not None and freeze.get(key) is not None and layer[key] != freeze[key]:
                issue(invalid, path + "/" + key, "LAYER_NOT_BOUND_TO_SAME_CURRENT_FREEZE")
        thickness = layer.get("thickness")
        if thickness and thickness.get("unit") != "m":
            issue(invalid, path + "/thickness/unit", "EXPLICIT_THICKNESS_METRES_REQUIRED_NO_CONVERSION")
        library = layer.get("admitted_library_member_ref") or {}
        for key, reference_key in (("material_id", "permanent_id"), ("material_version", "version")):
            if layer.get(key) and library.get(reference_key) and layer[key] != library[reference_key]:
                issue(invalid, path + "/" + key, "ACTUAL_MATERIAL_LIBRARY_IDENTITY_MISMATCH")
    for slot in SLOTS:
        if slot not in seen_slots:
            issue(missing, "/layers", "ACTUAL_LAYER_REQUIRED:" + slot)

    charge_keys, line_ids, waste_keys = set(), set(), set()
    def service(line, path, parent_id, parent_key):
        for key, seen in (("charge_key", charge_keys), ("service_line_id", line_ids)):
            if line.get(key) in seen:
                issue(invalid, path + "/" + key, "DUPLICATE_PHYSICAL_SERVICE_CHARGE")
            seen.add(line.get(key))
        if parent_id is not None and line.get(parent_key) != parent_id:
            issue(invalid, path + "/" + parent_key, "SERVICE_EVENT_IDENTITY_MISMATCH")
        quantity = line.get("native_quantity") or {}
        if quantity.get("unit") is not None and quantity.get("unit") != line.get("source_native_unit"):
            issue(invalid, path + "/native_quantity/unit", "NATIVE_SOURCE_UNIT_MISMATCH_NO_CONVERSION")
    demolition = bundle.get("whole_wall_demolition", {})
    operation_id = demolition.get("operation_id")
    measurement = demolition.get("native_measurement") or {}
    if measurement.get("unit") and demolition.get("source_native_unit") and measurement["unit"] != demolition["source_native_unit"]:
        issue(invalid, "/whole_wall_demolition/native_measurement/unit", "NATIVE_SOURCE_UNIT_MISMATCH_NO_CONVERSION")
    totals = {slot: Fraction(0) for slot in SLOTS}
    for index, line in enumerate(demolition.get("services", [])):
        path = f"/whole_wall_demolition/services/{index}"
        service(line, path, operation_id, "operation_id")
        for coverage in line.get("coverage", []):
            fraction = Fraction(coverage["fraction_lexeme"])
            if fraction <= 0 or fraction > 1:
                issue(invalid, path + "/coverage", "LAYER_COVERAGE_FRACTION_INVALID")
            totals[coverage["slot"]] += fraction
        disposal = line.get("disposal_boundary", {})
        waste = disposal.get("waste_stream_ids", [])
        if disposal.get("status") == "not_declared" or (disposal.get("status") == "included" and not waste):
            issue(missing, path + "/disposal_boundary", "DISPOSAL_SOURCE_BOUNDARY_REQUIRED")
        if disposal.get("status") == "excluded" and waste:
            issue(invalid, path + "/disposal_boundary", "EXCLUDED_DISPOSAL_CANNOT_CLAIM_INCLUDED_WASTE")
        if disposal.get("status") == "included":
            for waste_id in waste:
                key = (operation_id, waste_id)
                if key in waste_keys:
                    issue(invalid, path + "/disposal_boundary", "DUPLICATE_DISPOSAL_FOR_SAME_WASTE_AND_OPERATION")
                waste_keys.add(key)
    for slot, total in totals.items():
        if total > 1:
            issue(invalid, "/whole_wall_demolition/services", "OVERLAPPING_WHOLE_WALL_LAYER_COVERAGE:" + slot)
        elif total < 1:
            issue(missing, "/whole_wall_demolition/services", "INCOMPLETE_WHOLE_WALL_LAYER_COVERAGE:" + slot)
    for index, line in enumerate(demolition.get("separate_disposal_services", [])):
        path = f"/whole_wall_demolition/separate_disposal_services/{index}"
        service(line, path, operation_id, "operation_id")
        for waste_id in line.get("waste_stream_ids", []):
            key = (operation_id, waste_id)
            if key in waste_keys:
                issue(invalid, path + "/waste_stream_ids", "DUPLICATE_DISPOSAL_FOR_SAME_WASTE_AND_OPERATION")
            waste_keys.add(key)

    scaffold = bundle.get("scaffold", {})
    for dimension, quantity in scaffold.get("outer_dimensions", {}).items():
        if quantity and quantity.get("unit") != "m":
            issue(invalid, "/scaffold/outer_dimensions/" + dimension, "EXPLICIT_OUTER_DIMENSION_METRES_REQUIRED")
    interval = scaffold.get("interval", {})
    parsed_dates = {}
    for key in ("start_date", "end_date"):
        if interval.get(key):
            try:
                parsed_dates[key] = date.fromisoformat(interval[key])
            except ValueError:
                issue(invalid, "/scaffold/interval/" + key, "ISO_CALENDAR_DATE_REQUIRED")
    if len(parsed_dates) == 2 and parsed_dates["end_date"] < parsed_dates["start_date"]:
        issue(invalid, "/scaffold/interval", "SCAFFOLD_INTERVAL_REVERSED")
    duration = interval.get("duration_weeks")
    if duration is not None and Decimal(duration) <= 0:
        issue(invalid, "/scaffold/interval/duration_weeks", "POSITIVE_EVENT_BOUND_WEEKS_REQUIRED")
    if not scaffold.get("services"):
        issue(missing, "/scaffold/services", "SCAFFOLD_SERVICE_EVENTS_NOT_SPECIFIED_NO_DEFAULT_COUNTS")
    physical_charges = set()
    for index, line in enumerate(scaffold.get("services", [])):
        path = f"/scaffold/services/{index}"
        service(line, path, scaffold.get("physical_event_id"), "physical_event_id")
        profile = line.get("formal_profile_ref", {})
        measurement_ref = line.get("native_quantity", {}).get("measurement_ref", {})
        physical_key = (line.get("physical_event_id"), line.get("operation"), profile.get("release_id"),
                        profile.get("member_record_id"), measurement_ref.get("sha256"))
        if physical_key in physical_charges:
            issue(invalid, path, "DUPLICATE_EXACT_PHYSICAL_SERVICE_MEASUREMENT")
        physical_charges.add(physical_key)
        # Proposals are retained, without selecting, balancing or applying shares.
        proposed_targets = set()
        for share in line.get("allocations_proposed", []):
            if not 0 < Decimal(share["share_lexeme"]) <= 1:
                issue(invalid, path + "/allocations_proposed", "PROPOSED_SHARE_OUT_OF_RANGE")
            if share["component_scope_id"] in proposed_targets:
                issue(invalid, path + "/allocations_proposed", "DUPLICATE_PROPOSED_ALLOCATION_TARGET")
            proposed_targets.add(share["component_scope_id"])
    maintenance = bundle.get("maintenance", {})
    formula = maintenance.get("accepted_formula_ref") or {}
    contract = {}
    for index, parameter in enumerate(formula.get("parameter_contract", [])):
        if parameter["name"] in contract:
            issue(invalid, f"/maintenance/accepted_formula_ref/parameter_contract/{index}", "DUPLICATE_MAINTENANCE_PARAMETER_NAME")
        contract[parameter["name"]] = parameter
        if parameter["name"] not in formula.get("covered_parameter_names", []):
            issue(invalid, f"/maintenance/accepted_formula_ref/parameter_contract/{index}", "MAINTENANCE_PARAMETER_OUTSIDE_DECLARED_ORIGINAL_APPROVAL_COVERAGE")
    supplied = {}
    for index, parameter in enumerate(maintenance.get("parameters", [])):
        path = f"/maintenance/parameters/{index}"
        name = parameter["name"]
        if name in supplied:
            issue(invalid, path, "DUPLICATE_MAINTENANCE_PARAMETER_NAME")
        supplied[name] = parameter
        if formula and name not in contract:
            issue(invalid, path, "MAINTENANCE_PARAMETER_NOT_IN_EXACT_RULE_CONTRACT")
        elif name in contract and parameter["unit"] != contract[name]["unit"]:
            issue(invalid, path + "/unit", "MAINTENANCE_PARAMETER_NATIVE_UNIT_MISMATCH")
    for name, parameter in contract.items():
        if name not in supplied:
            issue(missing, "/maintenance/parameters", "MAINTENANCE_FORMULA_PARAMETER_REQUIRED:" + name)
        elif parameter["kind"] == "maintenance_cycle" and Decimal(supplied[name]["value_lexeme"]) <= 0:
            issue(invalid, "/maintenance/parameters", "POSITIVE_EXPLICIT_MAINTENANCE_CYCLE_PARAMETER_REQUIRED")
    event_ids = set()
    for index, event in enumerate(maintenance.get("events", [])):
        event_id = event.get("event_id")
        if event_id in event_ids or event_id in (operation_id, scaffold.get("physical_event_id")):
            issue(invalid, f"/maintenance/events/{index}/event_id", "DUPLICATE_OR_CONFLATED_SERVICE_EVENT_ID")
        if formula.get("rule_id") is not None and event.get("rule_id") != formula["rule_id"]:
            issue(invalid, f"/maintenance/events/{index}/rule_id", "MAINTENANCE_EVENT_RULE_IDENTITY_MISMATCH")
        event_ids.add(event_id)
    complete = not missing and not invalid
    return {**result, "status": "invalid" if invalid else "pending_inputs" if missing else "prepared_unqualified",
            "valid": not invalid, "schema_valid": not shape_errors, "required_inputs_complete": complete,
            "missing": missing, "invalid": invalid, "bundle": copy.deepcopy(bundle),
            "maintenance_parameter_bases": {name: parameter["basis"] for name, parameter in supplied.items()},
            "source_maintenance_cycle_supplied": maintenance.get("source_cycle") is not None,
            "project_cycle_assumption_supplied": maintenance.get("project_assumption_cycle") is not None}


__all__ = ["SCHEMA_VERSION", "SLOTS", "METADATA_REFS", "EXISTING_MAINTENANCE_FORMULA_REF", "eco_project_input_schema",
           "new_eco_project_inputs", "validate_eco_project_inputs"]
