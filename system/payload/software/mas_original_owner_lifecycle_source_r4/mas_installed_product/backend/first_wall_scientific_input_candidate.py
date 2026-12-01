"""SOURCE PROPOSAL: exact-byte scientific DATA replay, never scientific admission.

No filesystem, Store, kernel, Root, native, or network access occurs here.
A DATA_REPLAY_PASS and evidence review references are not credentials.
The production export deliberately fails closed until its independent fixed
intake/registration/admission implementation has actual qualified Source.
"""

from __future__ import annotations

from decimal import Decimal
import hashlib
import json
import math
import re

PACKET_SCHEMA = "mas-first-wall-scientific-packet/0.1-source-proposed"
PROJECTION_SCHEMA = "construction-material-path-a-scientific-projection/0.1-source-proposed"
INPUT_SCHEMA = "mas-first-wall-scientific-input/0.1-source-proposed"
CONTRACT_SHA256 = "bd88d4499fd264fa257c6fbf909ae3924c091bb9b08c7ce23bac20fc912726e0"
KERNEL_SHA256 = "d5674dcdbfebc1722ccf8249cac0a9440817f6e38bece2b27e52be2b9b317de6"
CATALOGUE = (
    "foundation_loadbearing_structure", "foundation_insulation",
    "foundation_waterproofing_protection", "external_wall_interior_finish",
    "external_wall_core_structure", "external_wall_insulation",
    "external_wall_exterior_finish", "internal_wall_finish_side_a",
    "internal_wall_core_structure", "internal_wall_finish_side_b",
    "floor_upper_finish", "floor_screed_load_distribution", "floor_insulation",
    "floor_loadbearing_structure", "floor_underside_finish",
    "roof_interior_finish", "roof_loadbearing_structure", "roof_insulation",
    "roof_weatherproofing_covering", "window_glazing",
)
WALL_SLOTS = frozenset(CATALOGUE[3:7])
ROUTES = {
    "identity": (None, None, {}),
    "area_to_volume": ("m2", "m3", {"thickness": "m"}),
    "volume_to_mass": ("m3", "kg", {"density": "kg/m3"}),
    "area_to_mass": ("m2", "kg", {"mass_per_area": "kg/m2"}),
    "area_to_volume_to_mass": ("m2", "kg", {"thickness": "m", "density": "kg/m3"}),
    "length_to_area": ("m", "m2", {"area_per_length": "m2/m"}),
    "count_to_area": ("pcs", "m2", {"area_per_item": "m2/pcs"}),
    "count_to_mass": ("pcs", "kg", {"mass_per_item": "kg/pcs"}),
}
MAX_PACKET_BYTES = 524288  # Historical planning observation only.
MAX_RAW_BYTES = 16777216
MAX_TOTAL_INPUT_BYTES = 67108864
MAX_RAW_ITEMS = 256
MAX_INSTANCES = 128

class ScientificInputDataRefusal(ValueError):
    def __init__(self, code, subject="", detail=""):
        self.code, self.subject, self.detail = code, subject, detail
        super().__init__(":".join(part for part in (code, subject, detail) if part))

class _ScientificMissing(ScientificInputDataRefusal):
    """Known scientific DATA gap, not a custody, IO, or authority exception."""

def _require(condition, code, subject="", detail=""):
    if not condition:
        raise ScientificInputDataRefusal(code, subject, detail)

def _missing(condition, code, subject="", detail=""):
    if not condition:
        raise _ScientificMissing(code, subject, detail)

def _closed(value, fields, subject):
    _require(type(value) is dict and set(value) == set(fields),
             "CLOSED_FIELDS_MISMATCH", subject)

def _text(value, subject):
    _require(type(value) is str and 0 < len(value)
             and value.strip() == value and not any(ord(c) < 32 for c in value),
             "EXPLICIT_TEXT_REQUIRED", subject)
    _require(value.casefold() != "latest", "LATEST_FORBIDDEN", subject)
    return value

def _id(value, subject):
    _text(value, subject)
    _require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]*", value) is not None,
             "EXPLICIT_ID_REQUIRED", subject)
    return value

def _sha(raw):
    _require(type(raw) is bytes, "EXACT_BYTES_REQUIRED")
    return hashlib.sha256(raw).hexdigest()

def _digest(value, subject):
    _require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
             "SHA256_REQUIRED", subject)
    return value

def _pairs(items):
    out = {}
    for key, item in items:
        _require(key not in out, "DUPLICATE_JSON_KEY", key)
        out[key] = item
    return out

def _constant(text):
    raise ScientificInputDataRefusal("NONSTANDARD_JSON_NUMBER", text)

def _resource_unavailable(error, subject):
    refusal = ScientificInputDataRefusal("RESOURCE_UNAVAILABLE", subject, type(error).__name__)
    refusal.original_error = error
    return refusal


def _integer_conversion_unavailable(error):
    # Report an actual local CPython conversion failure; never change globals.
    message = str(error)
    return type(error) is ValueError and message.startswith("Exceeds the limit (") and "for integer string conversion" in message


def _tree(value, depth=0, budget=None):
    # Existing numbers are planning observations, never acceptance ceilings.
    # Keep the actual node counter and traverse complete DATA without recursion.
    if budget is None:
        budget = [0]
    try:
        stack = [(iter((value,)), depth, None)]
        active = set()
        while stack:
            iterator, current_depth, owner = stack[-1]
            try:
                item = next(iterator)
            except StopIteration:
                stack.pop()
                if owner is not None:
                    active.remove(owner)
                continue
            budget[0] += 1
            kind = type(item)
            if kind is dict or kind is list:
                marker = id(item)
                _require(marker not in active, "CYCLIC_JSON_DATA")
                if kind is dict:
                    _require(all(type(k) is str for k in item), "JSON_KEY_LIMIT")
                    children = iter(item.values())
                else:
                    children = iter(item)
                active.add(marker)
                stack.append((children, current_depth + 1, marker))
            elif kind is str or kind is int:
                pass
            else:
                _require(kind in (Decimal, bool, type(None)), "BUILTIN_JSON_DATA_REQUIRED")
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "data_tree") from error


def _parse(raw, subject, limit=MAX_RAW_BYTES):
    # Retain the old argument as a planning observation; it grants no authority.
    _require(type(raw) is bytes and 0 < len(raw), "RAW_BYTE_LIMIT", subject)
    try:
        value = json.loads(raw.decode("utf-8", errors="strict"),
                           object_pairs_hook=_pairs, parse_float=Decimal,
                           parse_constant=_constant)
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, subject) from error
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ScientificInputDataRefusal("JSON_INVALID", subject,
                                         type(error).__name__) from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, subject + "/integer_conversion") from error
    _tree(value)
    _require(type(value) is dict, "JSON_OBJECT_REQUIRED", subject)
    return value

def _decimal(value, subject, *, positive=False):
    _missing(type(value) in (int, Decimal), "NUMERIC_VALUE_MISSING_OR_BOOL", subject)
    number = Decimal(value) if type(value) is int else value
    _missing(number.is_finite(), "NONFINITE_NUMERIC_VALUE", subject)
    if positive:
        _missing(number > 0, "UNSUPPORTED_ZERO_OR_NEGATIVE_QUANTITY", subject)
    return number

def _native_number(value, subject, *, positive=False):
    number = _decimal(value, subject, positive=positive)
    try:
        result = value if type(value) is int else float(number)
        finite = math.isfinite(result)
    except (OverflowError, ValueError):
        finite, result = False, None
    _missing(finite, "NUMERIC_FLOAT_RANGE_UNSUPPORTED", subject)
    _missing(number == 0 or result != 0, "NUMERIC_FLOAT_UNDERFLOW_UNSUPPORTED", subject)
    return result

def _native(value):
    if type(value) is Decimal:
        return _native_number(value, "canonical_data")
    if type(value) is dict:
        return {k: _native(v) for k, v in value.items()}
    if type(value) is list:
        return [_native(v) for v in value]
    return value

def _canonical(value):
    _tree(value)
    try:
        return json.dumps(_native(value), ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "canonical") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "canonical_integer_conversion") from error

def _relative_path(value):
    _text(value, "member_path")
    _require(not value.startswith("/") and "\\" not in value and ":" not in value
             and all(part not in ("", ".", "..") for part in value.split("/")),
             "RELATIVE_MEMBER_PATH_REQUIRED", value)
    return value

_OBSERVATION_FIELDS = (
    "quantity_id", "kind", "scope", "value", "unit", "raw_internal_value",
    "raw_internal_unit", "api_read", "api_conversion", "api_unit_type", "material_id",
    "layer_index", "value_ref", "unit_ref", "raw_internal_value_ref",
    "raw_internal_unit_ref", "api_read_ref", "api_conversion_ref", "api_unit_type_ref",
    "scope_review_ref",
)

_INPUT_FIELDS = (
    "schema_version", "mode_id", "path_id", "result_kind", "case_id", "mode_session_id",
    "component_id", "request_id", "operation_id", "request_sha256",
    "scientific_packet_sha256", "transport", "scientific_projection", "bim",
    "raw_snapshot_sha256", "reference_area", "method", "instances", "coverage",
    "typed_missing", "predecessor_snapshot_id", "predecessor_result_id",
    "predecessor_result_sha256", "delta", "delta_reason",
)
_INSTANCE_FIELDS = (
    "slot_instance_id", "material_slot_id", "physical_node_id", "member_record_id",
    "object_identity", "source_identity", "native_source_sha256", "owner_source_view_sha256",
    "quantity_reconciliation", "factors", "factor_basis", "selected_observation", "mapping_review_ref",
    "owner_review_ref", "applicability_review_ref",
)
_COVERAGE_FIELDS = (
    "label", "name", "expected_part_ids", "data_replayed_part_ids", "unrepresented_part_ids",
    "explicit_absence_data", "paint_scope", "special_geometry_scope", "capture_limitations",
    "whole_wall_claim_allowed", "reason",
)

def validate_scientific_input_raw(raw):
    """Strict new DTO DATA validation for the Source producer, not admission."""
    value = _parse(raw, "scientific_input", MAX_PACKET_BYTES)
    _closed(value, _INPUT_FIELDS, "scientific_input")
    _require(value["schema_version"] == INPUT_SCHEMA
             and value["mode_id"] == "material_mode" and value["path_id"] == "Path_A"
             and value["result_kind"] == "BASELINE", "NEW_SCIENTIFIC_BASELINE_DTO_REQUIRED")
    for key in ("case_id", "mode_session_id", "component_id", "request_id", "operation_id"):
        _id(value[key], key)
    for key in ("request_sha256", "scientific_packet_sha256", "raw_snapshot_sha256"):
        _digest(value[key], key)
    _require(all(value[key] is None for key in ("predecessor_snapshot_id", "predecessor_result_id",
                                               "predecessor_result_sha256", "delta"))
             and value["delta_reason"] == "no_accepted_predecessor", "BASELINE_PREDECESSOR_INVALID")
    transport = value["transport"]
    _closed(transport, ("envelope_schema", "mode_id", "release_id", "producer_domain",
                        "producer_commit", "envelope_sha256", "manifest_sha256", "index_sha256",
                        "member_set_sha256", "members", "current_manifest_calculation_consumption_allowed"),
            "dto_transport")
    _require(transport["envelope_schema"] == "construction-mode-release-envelope/1.0"
             and transport["mode_id"] == "material_mode"
             and transport["producer_domain"] == "construction_options_library"
             and transport["current_manifest_calculation_consumption_allowed"] is False,
             "DTO_CURRENT_TRANSPORT_FALSE_REQUIRED")
    _id(transport["release_id"], "dto_release_id")
    _require(type(transport["producer_commit"]) is str and
             re.fullmatch(r"[0-9a-f]{40}", transport["producer_commit"]), "DTO_PRODUCER_COMMIT_REQUIRED")
    for key in ("envelope_sha256", "manifest_sha256", "index_sha256", "member_set_sha256"):
        _digest(transport[key], key)
    _closed(transport["members"], CATALOGUE, "dto_members")
    for member in transport["members"].values():
        _closed(member, ("path", "raw_key", "sha256"), "dto_member")
        _relative_path(member["path"])
        _id(member["raw_key"], "dto_member_raw")
        _digest(member["sha256"], "dto_member")
    projection = value["scientific_projection"]
    _closed(projection, ("sha256", "contract_sha256", "projection_source_pin"), "dto_projection")
    _digest(projection["sha256"], "dto_projection")
    _require(projection["contract_sha256"] == CONTRACT_SHA256, "DTO_CONTRACT_PIN_MISMATCH")
    _closed(projection["projection_source_pin"], ("commit", "path", "blob", "bytes", "sha256", "raw_ref"),
            "dto_projection_source_pin")
    _closed(value["bim"], ("snapshot_id", "snapshot_version", "model_id", "model_sha256",
                          "wall_element_id", "wall_unique_id", "wall_type_id"), "dto_bim")
    _digest(value["bim"]["model_sha256"], "dto_model")
    for key in ("wall_element_id", "wall_type_id"):
        _require(type(value["bim"][key]) is int and value["bim"][key] > 0, "DTO_NATIVE_ELEMENT_ID_REQUIRED")
    for key in ("snapshot_id", "snapshot_version", "model_id", "wall_unique_id"):
        _text(value["bim"][key], "dto_bim/" + key)
    if value["reference_area"] is not None:
        _closed(value["reference_area"], _OBSERVATION_FIELDS, "dto_reference_area")
        _native_number(value["reference_area"]["value"], "dto_reference_area", positive=True)
        _require(value["reference_area"]["kind"] == "HOST_AREA_COMPUTED"
                 and value["reference_area"]["unit"] == "m2", "DTO_HOST_AREA_REQUIRED")
    method = value["method"]
    _closed(method, ("method_id", "owner", "kernel_source_sha256", "method_review_ref"), "dto_method")
    _require(method["owner"] == "environmental_performance_screening_agent"
             and method["kernel_source_sha256"] == KERNEL_SHA256, "DTO_FROZEN_ENV_KERNEL_REQUIRED")
    _id(method["method_id"], "dto_method")
    instances = value["instances"]
    _require(type(instances) is list, "DTO_INSTANCE_LIMIT")
    seen = set()
    for instance in instances:
        _closed(instance, _INSTANCE_FIELDS, "dto_instance")
        sid = _id(instance["slot_instance_id"], "dto_instance_id")
        _require(sid not in seen, "DTO_INSTANCE_DUPLICATE")
        seen.add(sid)
        _require(type(instance["material_slot_id"]) is str and instance["material_slot_id"] in WALL_SLOTS, "DTO_WALL_SLOT_REQUIRED")
        _id(instance["physical_node_id"], sid + "/physical_node")
        _id(instance["member_record_id"], sid + "/record_id")
        _digest(instance["native_source_sha256"], sid + "/native_source")
        _digest(instance["owner_source_view_sha256"], sid + "/owner_source")
        q = instance["quantity_reconciliation"]
        _closed(q, ("schema_version", "source_quantity", "converted_quantity", "declared_reference_flow",
                    "parameters", "conversion_route", "declared_unit_count", "status"), sid + "/q")
        _require(q["schema_version"] == "mas-quantity-reconciliation/1.0", "DTO_QUANTITY_SCHEMA_INVALID")
        for key, fields in (("source_quantity", ("value", "unit", "evidence_id")),
                            ("converted_quantity", ("value", "unit")),
                            ("declared_reference_flow", ("value", "unit", "evidence_id"))):
            _closed(q[key], fields, sid + "/" + key)
            _native_number(q[key]["value"], sid + "/" + key, positive=True)
            _text(q[key]["unit"], sid + "/" + key)
            if "evidence_id" in fields:
                _id(q[key]["evidence_id"], sid + "/evidence")
        _native_number(q["declared_unit_count"], sid + "/count", positive=True)
        _require(type(q["conversion_route"]) is str and q["conversion_route"] in ROUTES, "DTO_QUANTITY_ROUTE_UNSUPPORTED")
        source_unit, target_unit, parameters = ROUTES[q["conversion_route"]]
        if q["conversion_route"] == "identity":
            source_unit = target_unit = q["declared_reference_flow"]["unit"]
        _require(q["source_quantity"]["unit"] == source_unit
                 and q["converted_quantity"]["unit"] == target_unit
                 and q["declared_reference_flow"]["unit"] == target_unit, "DTO_ROUTE_UNIT_MISMATCH")
        _require(type(q["parameters"]) is list and len(q["parameters"]) == len(parameters),
                 "DTO_PARAMETER_SET_MISMATCH")
        names = set()
        for parameter in q["parameters"]:
            _closed(parameter, ("name", "value", "unit", "evidence_id"), sid + "/parameter")
            _require(type(parameter["name"]) is str and parameter["name"] in parameters and parameter["name"] not in names
                     and parameter["unit"] == parameters[parameter["name"]], "DTO_PARAMETER_SET_MISMATCH")
            names.add(parameter["name"])
            _native_number(parameter["value"], sid + "/parameter", positive=True)
            _id(parameter["evidence_id"], sid + "/parameter_evidence")
        factors = instance["factors"]
        _require(type(factors) is list and len(factors) in (1, 3), "DTO_FACTOR_COVERAGE_INVALID")
        modules = []
        for factor in factors:
            _closed(factor, ("module", "value", "unit", "indicator", "source_field", "original_value",
                            "original_denominator", "basis", "indicator_binding", "basis_review_ref",
                            "conversion"), sid + "/factor")
            _require(factor["unit"] == "kgCO2e" and factor["indicator"] == "GWP-total",
                     "DTO_FACTOR_UNIT_INDICATOR_INVALID")
            _native_number(factor["value"], sid + "/factor")
            _native_number(factor["original_value"], sid + "/original_factor")
            _closed(factor["original_denominator"], ("value", "unit"), sid + "/denominator")
            _native_number(factor["original_denominator"]["value"], sid + "/denominator", positive=True)
            _require(factor["original_denominator"]["unit"] == q["declared_reference_flow"]["unit"],
                     "DTO_FACTOR_DENOMINATOR_UNIT_INVALID")
            _require(factor["basis"] in ("per_exact_declared_reference_flow",
                "per_source_unit_with_explicit_reviewed_conversion_to_exact_declared_reference_flow"),
                "DTO_FACTOR_RATE_BASIS_INVALID")
            modules.append(factor["module"])
        _require(modules == ["A1-A3"] or modules == ["A1", "A2", "A3"],
                 "DTO_FACTOR_MODULE_OVERLAP_OR_INCOMPLETE")
        basis = instance["factor_basis"]
        _closed(basis, ("indicator", "normalized_indicator_unit", "declared_reference_flow",
                        "original_rate_basis", "original_rate_denominator", "modules",
                        "basis_review_refs", "owner_source_view_sha256"), sid + "/factor_basis")
        _require(basis["indicator"] == "GWP-total" and basis["normalized_indicator_unit"] == "kgCO2e"
                 and basis["declared_reference_flow"] == q["declared_reference_flow"]
                 and basis["modules"] == modules
                 and basis["owner_source_view_sha256"] == instance["owner_source_view_sha256"]
                 and basis["basis_review_refs"] == [f["basis_review_ref"] for f in factors]
                 and all(f["basis"] == basis["original_rate_basis"]
                         and f["original_denominator"] == basis["original_rate_denominator"]
                         and f["indicator_binding"]["source_indicator_unit"] == "kgCO2e"
                         for f in factors), "DTO_A1_A3_SHARED_RATE_BASIS_CONFLICT")
    coverage = value["coverage"]
    _closed(coverage, _COVERAGE_FIELDS, "dto_coverage")
    _require(coverage["label"] == "named_subtotal" and coverage["whole_wall_claim_allowed"] is False,
             "DTO_CANNOT_AUTHORIZE_WHOLE_WALL")
    _text(coverage["name"], "dto_subtotal_name")
    expected = coverage["expected_part_ids"]
    represented = coverage["data_replayed_part_ids"]
    unrepresented = coverage["unrepresented_part_ids"]
    _require(type(expected) is list and type(represented) is list and type(unrepresented) is list
             and set(represented) == {row["physical_node_id"] for row in instances}
             and set(represented) <= set(expected)
             and set(unrepresented) == set(expected) - set(represented),
             "DTO_COVERAGE_IDENTITY_MISMATCH")
    _require(type(value["typed_missing"]) is list, "DTO_TYPED_MISSING_REQUIRED")
    for gap in value["typed_missing"]:
        _closed(gap, ("owner", "code", "subject", "detail",
                      "original_packet_sha256", "original_snapshot_sha256"), "dto_gap")
        _text(gap["owner"], "dto_gap_owner")
        _text(gap["code"], "dto_gap_code")
        _require(type(gap["subject"]) is str and type(gap["detail"]) is str, "DTO_GAP_TEXT_REQUIRED")
        _require(gap["original_packet_sha256"] == value["scientific_packet_sha256"]
                 and gap["original_snapshot_sha256"] == value["raw_snapshot_sha256"], "DTO_GAP_RAW_JOIN")
    _require(_canonical(value) == raw, "DTO_CANONICAL_RAW_REQUIRED")
    return _native(value)

def source_input_requirements(value):
    """Return DATA gaps only; UNBOUND Source origins never become readiness."""
    _require(type(value) is dict, "SCIENTIFIC_INPUT_OBJECT_REQUIRED")
    value = validate_scientific_input_raw(_canonical(value))
    return tuple((gap["owner"], gap["code"], gap["subject"]) for gap in value["typed_missing"])


__all__ = ["ScientificInputDataRefusal", "INPUT_SCHEMA",
           "validate_scientific_input_raw", "source_input_requirements"]

