"""Pure consumers of the original owner's saved Path B actual-input freeze.

No Store, Host, ENV, source intake or aggregation is called. Unavailable owner
results stay null; the six retained component kinds are not six invented inputs.
"""
from __future__ import annotations

import copy
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re

OWNER_SCHEMA = "mas-path-b-actual-input-freeze-read/1.0"
INPUT_SCHEMA = "mas-path-b-actual-inputs/1.0"
COMPONENTS = ("foundation", "external_wall", "internal_wall", "floor", "roof", "window")
LABELS = dict(zip(COMPONENTS, ("基础", "外墙", "内墙", "楼板", "屋面", "窗")))
WALL_ROLES = ("CORE", "EXTF", "INSL", "INTF")
PALETTE = ("#8fbd51", "#f2e529", "#c95750")
GREY = "#8a8a8a"
EFFECTS = {"ENV_called": False, "ECO_called": False, "Store_called": False,
           "Store_written": False, "Host_called": False, "Start_B_started": False,
           "LLM_called": False, "model_writes": 0, "RVT_saved": False,
           "formal_search_enabled": False, "scientific_admission_created": False,
           "old_result_rebound": False, "source_projection_only": True}
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?\Z")
_HASH = re.compile(r"[a-f0-9]{64}\Z")


def _decimal(value):
    if type(value) is not str or len(value) > 1024 or not _NUMBER.fullmatch(value):
        return False
    try:
        return Decimal(value).is_finite()
    except InvalidOperation:
        return False


def _text(value):
    return type(value) is str and bool(value)


def _hash(value):
    return type(value) is str and bool(_HASH.fullmatch(value))


def _reasons(value):
    if type(value) is not dict:
        return []
    reasons = value.get("reasons", [])
    result = [item for item in reasons if _text(item)] if type(reasons) is list else []
    if _text(value.get("reason")):
        result.append(value["reason"])
    return list(dict.fromkeys(result))


def validate_saved_freeze_read(value):
    """Validate the closed saved-owner presentation envelope, without admission."""
    def require(ok, reason):
        if not ok:
            raise ValueError(reason)
    require(type(value) is dict and value.get("schema_version") == OWNER_SCHEMA,
            "FROZEN_PRIMARY_OWNER_SCHEMA_REQUIRED")
    require(type(value.get("owner_acceptance")) is dict and
            value["owner_acceptance"].get("accepted_saved_by_original_owner") is True,
            "FROZEN_PRIMARY_ORIGINAL_OWNER_SAVED_ACCEPTANCE_REQUIRED")
    require(_text(value.get("freeze_id")) and _hash(value.get("input_sha256")) and
            _hash(value.get("saved_record_sha256")), "FROZEN_PRIMARY_SAVED_FREEZE_IDENTITY_REQUIRED")
    effects = value.get("effects")
    require(type(effects) is dict and value.get("fixture_only") is False and
            value["owner_acceptance"].get("fixture_only") is False and all(
        key not in effects or type(effects[key]) is type(expected) and effects[key] == expected
        for key, expected in EFFECTS.items() if key != "source_projection_only"),
        "FROZEN_PRIMARY_READ_ONLY_REQUIRED")
    inputs = value.get("actual_inputs")
    require(type(inputs) is dict and inputs.get("schema_version") == INPUT_SCHEMA and
            inputs.get("mode_id") == "material_mode" and inputs.get("path_id") == "Path_B",
            "FROZEN_PRIMARY_ACTUAL_INPUT_SCHEMA_REQUIRED")
    slots = inputs.get("slots")
    require(type(slots) is list and len(slots) == 4 and all(
        sum(type(row) is dict and row.get("role") == role for row in slots) == 1 for role in WALL_ROLES),
        "FROZEN_PRIMARY_EXACT_FOUR_INPUT_SLOTS_REQUIRED")
    require(all(_text(row.get("slot_instance_id")) for row in slots) and
            len({row["slot_instance_id"] for row in slots}) == 4,
            "FROZEN_PRIMARY_DUPLICATE_INPUT_SLOT")
    for row in slots:
        quantity = row.get("source_quantity")
        require(row.get("material_identity") is not None and type(quantity) is dict and
                _decimal(quantity.get("value_lexeme")) and _text(quantity.get("unit")),
                "FROZEN_PRIMARY_ORIGINAL_INPUT_ROW_REQUIRED")
        require("effective_parameters" in row and row.get("source_binding") is not None,
                "FROZEN_PRIMARY_EFFECTIVE_INPUT_BINDING_REQUIRED")
    require(value["freeze_id"] == value["input_sha256"], "FROZEN_PRIMARY_FREEZE_ID_INPUT_HASH_MISMATCH")
    canonical_inputs = json.dumps(inputs, ensure_ascii=False, sort_keys=True,
                                  separators=(",", ":"), allow_nan=False).encode("utf-8")
    require(hashlib.sha256(canonical_inputs).hexdigest() == value["input_sha256"],
            "FROZEN_PRIMARY_ACTUAL_INPUT_CONTENT_HASH_MISMATCH")
    original = value.get("original_saved_raw_utf8")
    require(_text(original) and hashlib.sha256(original.encode("utf-8")).hexdigest() ==
            value["saved_record_sha256"], "FROZEN_PRIMARY_ORIGINAL_SAVED_BYTE_HASH_MISMATCH")
    def pairs(items):
        parsed = {}
        for key, item in items:
            require(key not in parsed, "FROZEN_PRIMARY_DUPLICATE_SAVED_JSON_KEY")
            parsed[key] = item
        return parsed
    try:
        saved = json.loads(original, object_pairs_hook=pairs)
    except (json.JSONDecodeError, UnicodeError) as failure:
        raise ValueError("FROZEN_PRIMARY_ORIGINAL_SAVED_JSON_INVALID") from failure
    require(type(saved) is dict and saved.get("actual_inputs") == inputs,
            "FROZEN_PRIMARY_SAVED_ACTUAL_INPUTS_DIFFER")
    return value


def unavailable_numeric(reasons):
    return {"status": "unavailable", "V": None, "L": None, "H": None,
            "value_lexeme": None, "display_value": None, "midpoint": None,
            "range": None, "color": GREY, "marker": None,
            "unit": "kgCO2eq", "study_period_years": "50",
            "result_references": None, "additive_scope": None,
            "reasons": list(dict.fromkeys(reasons))}


def _numeric_projection(freeze_read):
    numeric = freeze_read.get("numeric_projection")
    if numeric is None:
        return None
    if (type(numeric) is not dict or numeric.get("schema_version") !=
            "mas-frozen-numeric-display-projection/1.0-source" or numeric.get("fixture_only") is not False or
            any(numeric.get(key) != freeze_read.get(key) for key in
                ("freeze_id", "input_sha256", "saved_record_sha256"))):
        raise ValueError("NUMERIC_PROJECTION_SAVED_FREEZE_OR_FIXTURE_MISMATCH")
    return numeric


def project_owner_component(freeze_read):
    """Copy an eligible complete owner component; never sum material results."""
    freeze_read = freeze_read if type(freeze_read) is dict else {}
    try:
        validate_saved_freeze_read(freeze_read)
        _numeric_projection(freeze_read)
    except ValueError as failure:
        return unavailable_numeric([str(failure)])
    component = freeze_read.get("component")
    component = component if type(component) is dict else {}
    reasons = _reasons(component)
    if component.get("status") != "eligible_complete":
        reasons.append("COMPLETE_FROZEN_COMPONENT_OWNER_RESULT_UNAVAILABLE")
    if (component.get("freeze_id") != freeze_read.get("freeze_id") or
            component.get("input_sha256") != freeze_read.get("input_sha256")):
        reasons.append("COMPONENT_SAVED_FREEZE_IDENTITY_NOT_MATCHED")
    if component.get("unit") != "kgCO2eq" or str(component.get("study_period_years")) != "50":
        reasons.append("COMPONENT_50_YEAR_UNIT_BINDING_UNAVAILABLE")
    if not all(_decimal(component.get(key)) for key in ("V", "L", "H", "value_lexeme")) or \
            component.get("V") != component.get("value_lexeme"):
        reasons.append("COMPONENT_EXACT_VALUE_AND_ENDPOINTS_UNAVAILABLE")
    refs = component.get("result_references")
    if type(refs) is not dict or not all(refs.get(key) for key in ("current", "lower", "upper")):
        reasons.append("COMPONENT_CURRENT_AND_ENDPOINT_REFERENCES_UNAVAILABLE")
    scope = component.get("additive_scope")
    if type(scope) is not dict or scope.get("status") != "complete":
        reasons.append("COMPONENT_COMPLETE_ADDITIVE_SCOPE_UNAVAILABLE")
    if reasons:
        return unavailable_numeric(reasons)
    domain = component.get("range")
    range_ok = (type(domain) is dict and all(_decimal(domain.get(key)) for key in
        ("low_lexeme", "midpoint_lexeme", "high_lexeme")) and
        domain.get("low_lexeme") == component["L"] and domain.get("high_lexeme") == component["H"] and
        domain.get("value_lexeme") == component["V"] and domain.get("palette") == list(PALETTE) and
        domain.get("rounded_before_mapping") is False and domain.get("clamped") is False and
        domain.get("status") in ("mapped", "equal_range", "single_candidate", "out_of_range") and
        type(component.get("color")) is str and re.fullmatch(r"#[a-f0-9]{6}", component["color"]))
    if not range_ok:
        return unavailable_numeric(["OWNER_COMPONENT_PRESENTATION_RANGE_UNAVAILABLE"])
    return {"status": "eligible_complete", "V": component["V"], "L": component["L"], "H": component["H"],
            "value_lexeme": component["value_lexeme"],
            "display_value": component.get("display_value", component["value_lexeme"]),
            "midpoint": domain["midpoint_lexeme"], "range": copy.deepcopy(domain),
            "color": component["color"], "marker": copy.deepcopy(component.get("marker")),
            "unit": component["unit"], "study_period_years": str(component["study_period_years"]),
            "result_references": copy.deepcopy(refs), "additive_scope": copy.deepcopy(scope),
            "owner_result": component.get("owner_result"), "sealed_ENV_result": component.get("sealed_ENV_result"),
            "projection_kind": component.get("projection_kind"), "Module_D_netted": False,
            "theoretical_range": component.get("theoretical_range"),
            "feasible_optimum_claim": component.get("feasible_optimum_claim", False), "reasons": []}


def project_owner_slot(freeze_read, slot):
    """Only an exact qualified saved-freeze slot row may supply primary values."""
    try:
        validate_saved_freeze_read(freeze_read)
    except ValueError as failure:
        return unavailable_numeric([str(failure)])
    try:
        numeric = _numeric_projection(freeze_read)
    except ValueError as failure:
        return unavailable_numeric([str(failure)])
    if numeric is not None:
        refs = numeric.get("result_references")
    else:
        refs = freeze_read.get("result_references")
    rows = refs if type(refs) is list else refs.get("slots") if type(refs) is dict else None
    matched = [row for row in rows if type(row) is dict and row.get("role") == slot["role"] and
               row.get("slot_instance_id") == slot["slot_instance_id"]] if type(rows) is list else []
    if len(matched) != 1:
        return unavailable_numeric(["EXACT_FROZEN_SLOT_RESULT_REFERENCE_UNAVAILABLE"])
    row = matched[0]
    refs = row.get("result_references")
    scope = row.get("additive_scope")
    if (row.get("status") != "eligible_complete" or row.get("freeze_id") != freeze_read["freeze_id"] or
            row.get("input_sha256") != freeze_read["input_sha256"] or row.get("unit") != "kgCO2eq" or
            str(row.get("study_period_years")) != "50" or not all(_decimal(row.get(key)) for key in
            ("value_lexeme", "L", "H")) or not row.get("reference") or type(scope) is not dict or
            scope.get("status") != "complete" or type(refs) is not dict or
            not refs.get("lower") or not refs.get("upper")):
        return unavailable_numeric(_reasons(row) + ["EXACT_FROZEN_SLOT_VALUE_AND_ENDPOINTS_UNAVAILABLE"])
    domain = row.get("range")
    if (type(domain) is not dict or domain.get("value_lexeme") != row["value_lexeme"] or
            domain.get("low_lexeme") != row["L"] or domain.get("high_lexeme") != row["H"] or
            not _decimal(domain.get("midpoint_lexeme")) or domain.get("palette") != list(PALETTE) or
            domain.get("rounded_before_mapping") is not False or domain.get("clamped") is not False or
            type(row.get("color")) is not str or not re.fullmatch(r"#[a-f0-9]{6}", row["color"])):
        return unavailable_numeric(["OWNER_SLOT_PRESENTATION_RANGE_UNAVAILABLE"])
    return {"status": "eligible_complete", "V": row["value_lexeme"], "L": row["L"], "H": row["H"],
            "value_lexeme": row["value_lexeme"], "display_value": row.get("display_value", row["value_lexeme"]),
            "midpoint": domain["midpoint_lexeme"], "range": copy.deepcopy(domain), "color": row["color"],
            "marker": copy.deepcopy(row.get("marker")), "unit": row["unit"],
            "study_period_years": str(row["study_period_years"]),
            "result_references": {"current": copy.deepcopy(row["reference"]),
                                  "lower": copy.deepcopy(refs["lower"]), "upper": copy.deepcopy(refs["upper"])},
            "additive_scope": copy.deepcopy(scope),
            "module_D": copy.deepcopy(row.get("current", {}).get("module_D")),
            "module_values": copy.deepcopy(row.get("current", {}).get("module_values")),
            "selected_C_modules": copy.deepcopy(row.get("current", {}).get("selected_C_modules")),
            "Module_D_netted": False, "reasons": []}


def build_component_collection(*, freeze_read=None):
    """Six component kinds, only the owner-provided frozen wall has input rows."""
    accepted, error = False, None
    try:
        validate_saved_freeze_read(freeze_read)
        accepted = True
    except ValueError as failure:
        error = str(failure)
    inputs = freeze_read["actual_inputs"] if accepted else None
    collection = []
    for kind in COMPONENTS:
        numeric = project_owner_component(freeze_read) if kind == "external_wall" and accepted else \
            unavailable_numeric([error or "NO_FROZEN_COMPONENT_INPUTS"])
        row = {"component_id": kind, "label": LABELS[kind], "component_instance_id": None,
               **numeric, "slots": [], "freeze_id": None, "input_sha256": None,
               "current_values_complete": numeric["status"] == "eligible_complete",
               "candidate_bounds_complete": numeric["status"] == "eligible_complete",
               "scope": "original_owner_saved_actual_freeze_only", "partial_sum_performed": False,
               "current_snapshot_rebinding": False, "new_scientific_result_issued": False,
               "Module_D_netted": False}
        if kind == "external_wall" and accepted:
            row.update(component_instance_id=inputs.get("component_id"),
                       freeze_id=freeze_read["freeze_id"], input_sha256=freeze_read["input_sha256"],
                       slots=[{**copy.deepcopy(slot), **project_owner_slot(freeze_read, slot)}
                              for slot in inputs["slots"]],
                       source_component=copy.deepcopy(freeze_read.get("component")))
        collection.append(row)
    return {"schema_version": "mas-path-b-frozen-component-collection/1.0-source",
            "status": "accepted_saved_freeze" if accepted else "unavailable",
            "mode_id": "material_mode", "component_ids": list(COMPONENTS), "components": collection,
            "freeze_id": freeze_read["freeze_id"] if accepted else None,
            "input_sha256": freeze_read["input_sha256"] if accepted else None,
            "saved_record_sha256": freeze_read["saved_record_sha256"] if accepted else None,
            "observed_at_utc": inputs.get("observed_at_utc") if accepted else None,
            "owner_acceptance": copy.deepcopy(freeze_read["owner_acceptance"]) if accepted else None,
            "source_actual_inputs": copy.deepcopy(inputs),
            "component_catalogue_use": "retained_six_component_semantics_not_execution_authority",
            "aggregation_rule": {"rule_id": "sum_slot_min_max_and_current/1.0",
                "L": "sum(min(complete_selected_package_for_each_slot))",
                "H": "sum(max(complete_selected_package_for_each_slot))",
                "V": "sum(qualified_current_material_result_for_each_slot)",
                "metric": "cumulative_excluding_D", "unit": "kgCO2eq", "study_period_years": 50,
                "complete_slots_and_packages_required": True, "Module_D_netted": False,
                "range_is_theoretical": True, "feasible_optimum_claim": False},
            "current_result_binding": copy.deepcopy(freeze_read.get("current_result_binding")) if accepted else None,
            "original_owner_component_used_directly": True, "data_package_aggregation_performed": False,
            "reasons": [] if accepted else list(dict.fromkeys(_reasons(freeze_read) + [error])),
            "effects": copy.deepcopy(EFFECTS)}


def component_range_collection(frozen_read_packet=None):
    """Explicit integration name; a legacy display packet is not an input."""
    return build_component_collection(freeze_read=frozen_read_packet)


__all__ = ["OWNER_SCHEMA", "INPUT_SCHEMA", "COMPONENTS", "WALL_ROLES", "PALETTE", "GREY",
           "validate_saved_freeze_read", "unavailable_numeric", "project_owner_component",
           "project_owner_slot", "build_component_collection", "component_range_collection"]
