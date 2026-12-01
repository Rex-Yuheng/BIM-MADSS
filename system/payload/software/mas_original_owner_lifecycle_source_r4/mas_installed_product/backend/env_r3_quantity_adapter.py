"""Pure R3-to-legacy quantity representation adapter; Source proposed.

It consumes only supplied original immutable raw DATA and explicit field
bindings. No Reader/owner qualification, file, Store, callback or kernel call.
Decimal decodes exact scalar tokens; this module performs no impact arithmetic.
"""
from __future__ import annotations

import copy
import hashlib
import json
from decimal import Decimal, InvalidOperation

ADAPTER_SCHEMA = "mas-env-r3-quantity-adapter/0.1-source-proposed"
PARAMETER_BINDING_SCHEMA = "mas-env-r3-parameter-field-binding/0.1-source-proposed"
KERNEL_SCHEMA = "mas-quantity-reconciliation/1.0"
RAW_ROLES = frozenset(("envelope", "manifest", "index", "member",
    "scientific_projection", "snapshot", "native_source_record",
    "owner_source_view", "review_record", "source_preimage"))
ROUTES = {
    "identity": ({}, None),
    "area_to_volume": ({"thickness": "m"}, ("m2", "m3")),
    "volume_to_mass": ({"density": "kg/m3"}, ("m3", "kg")),
    "area_to_mass": ({"mass_per_area": "kg/m2"}, ("m2", "kg")),
    "area_to_volume_to_mass": ({"thickness": "m", "density": "kg/m3"}, ("m2", "kg")),
}
NO_GRANTS = {"scientific_ready": False, "release_admitted": False,
    "current_activation": False, "production_consumption_allowed": False,
    "reader_qualification_created": False, "new_machine_input_allowed": False,
    "method_qualified": False, "producer_qualified": False}


class R3QuantityAdapterRefusal(ValueError):
    def __init__(self, code, field):
        self.code, self.field = code, field
        self.status = "unavailable_for_affected_quantity_adapter"
        super().__init__(code + ":" + field)


def _need(condition, code, field):
    if not condition:
        raise R3QuantityAdapterRefusal(code, field)


def _closed(value, keys, field):
    _need(type(value) is dict and set(value) == set(keys),
          "ENV_R3_CLOSED_FIELDS_REQUIRED", field)


def _text(value, field):
    _need(type(value) is str and bool(value), "ENV_R3_LITERAL_REQUIRED", field)
    return value


def _sha(value, field):
    _need(type(value) is str and len(value) == 64 and
          all(c in "0123456789abcdef" for c in value), "ENV_R3_SHA_REQUIRED", field)
    return value


def _pairs(rows):
    result = {}
    for key, value in rows:
        _need(key not in result, "ENV_R3_DUPLICATE_JSON_KEY", key)
        result[key] = value
    return result


def _constant(value):
    raise R3QuantityAdapterRefusal("ENV_R3_NONFINITE_JSON_TOKEN", value)


def _decode(raw):
    return json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_pairs,
                      parse_float=Decimal, parse_constant=_constant)


def _decimal(value, field):
    _need(type(value) in (int, str, Decimal), "ENV_R3_DECIMAL_TOKEN_REQUIRED", field)
    try:
        number = Decimal(value) if type(value) is int else Decimal(str(value))
    except InvalidOperation as exc:
        raise R3QuantityAdapterRefusal("ENV_R3_DECIMAL_TOKEN_INVALID", field) from exc
    _need(number.is_finite(), "ENV_R3_FINITE_DECIMAL_REQUIRED", field)
    return number


def _active(value, field):
    _need(_decimal(value, field) > 0, "ENV_R3_ACTIVE_POSITIVE_REQUIRED", field)


def _pointer(value, pointer, field):
    _text(pointer, field)
    _need(pointer.startswith("/"), "ENV_R3_EXPLICIT_JSON_POINTER_REQUIRED", field)
    for part in pointer[1:].split("/"):
        # Reject invalid RFC6901 escape sequences, never a wildcard/fallback.
        pos = 0
        while pos < len(part):
            if part[pos] == "~":
                _need(pos + 1 < len(part) and part[pos + 1] in "01",
                      "ENV_R3_JSON_POINTER_ESCAPE", field)
                pos += 2
            else:
                pos += 1
        token = part.replace("~1", "/").replace("~0", "~")
        if type(value) is dict:
            _need(token in value, "ENV_R3_REFERENCED_FIELD_MISSING", field)
            value = value[token]
        elif type(value) is list:
            _need(token.isascii() and token.isdigit() and
                  (token == "0" or not token.startswith("0")) and int(token) < len(value),
                  "ENV_R3_REFERENCED_INDEX_MISSING", field)
            value = value[int(token)]
        else:
            raise R3QuantityAdapterRefusal("ENV_R3_REFERENCED_CONTAINER_REQUIRED", field)
    return value


def _raw_ref(ref, field):
    _closed(ref, ("key", "role", "bytes", "sha256"), field)
    _text(ref["key"], field + ".key")
    _need(type(ref["role"]) is str and ref["role"] in RAW_ROLES,
          "ENV_R3_RAW_ROLE_UNSUPPORTED", field)
    _need(type(ref["bytes"]) is int and ref["bytes"] >= 0, "ENV_R3_RAW_BYTES", field)
    _sha(ref["sha256"], field)
    return ref


def _raw_map(evidence_items, item_roles):
    _need(type(evidence_items) is tuple and type(item_roles) is tuple,
          "ENV_R3_ORIGINAL_IMMUTABLE_ITEMS_REQUIRED", "evidence_items")
    rows, roles = {}, {}
    for item in evidence_items:
        _need(type(item) is tuple and len(item) == 2 and type(item[0]) is str and item[0] and
              type(item[1]) is bytes and item[1], "ENV_R3_ORIGINAL_KEY_RAW_PAIR", "evidence_items")
        _need(item[0] not in rows, "ENV_R3_DUPLICATE_RAW_KEY", item[0])
        rows[item[0]] = item[1]
    for row in item_roles:
        _need(type(row) is tuple and len(row) == 2 and type(row[0]) is str and
              type(row[1]) is str and row[1] in RAW_ROLES and row[0] not in roles,
              "ENV_R3_EXPLICIT_UNIQUE_ITEM_ROLE_REQUIRED", "item_roles")
        roles[row[0]] = row[1]
    _need(set(rows) == set(roles), "ENV_R3_EXACT_ITEM_ROLE_KEY_JOIN", "item_roles")
    return rows, roles


def _resolve(ref, rows, roles, field):
    _raw_ref(ref, field)
    _need(ref["key"] in rows, "ENV_R3_RAW_REFERENCE_NOT_DELIVERED", field)
    raw = rows[ref["key"]]
    _need(roles[ref["key"]] == ref["role"], "ENV_R3_RAW_REFERENCE_ROLE_MISMATCH", field)
    _need(len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"],
          "ENV_R3_RAW_REFERENCE_HASH_MISMATCH", field)
    return raw


def _interpretation(value, snapshot_sha, field):
    _closed(value, ("basis", "reference_grain", "review_scope",
                   "input_snapshot_sha256", "limitations"), field)
    _need(value["basis"] in ("actual_frozen_native_material_quantity",
              "compatible_geometry_derived_quantity", "source_bound_estimated_proxy_quantity"),
          "ENV_R3_INTERPRETATION_BASIS", field)
    _text(value["reference_grain"], field + ".reference_grain")
    _need(type(value["review_scope"]) is dict, "ENV_R3_REVIEW_SCOPE_DATA_REQUIRED", field)
    _sha(value["input_snapshot_sha256"], field)
    _need(value["input_snapshot_sha256"] == snapshot_sha,
          "ENV_R3_INTERPRETATION_SNAPSHOT_JOIN", field)
    _need(type(value["limitations"]) is list and
          all(type(x) is str and x for x in value["limitations"]),
          "ENV_R3_LIMITATIONS_DATA_REQUIRED", field)
    # Review contents stay original DATA. This does not authenticate signatures.


def _label(ref, pointer=None):
    # Kernel evidence_id is an exact reference label, never review authentication.
    return "raw-ref:" + json.dumps({"ref": ref, "pointer": pointer},
                                   sort_keys=True, separators=(",", ":"))


def _bound_quantity(raw, binding, value, unit, occurrence=None, field="quantity"):
    keys = ("value_pointer", "machine_unit_pointer") + (() if occurrence is None else ("occurrence_id_pointer",))
    _closed(binding, keys, field + "_binding")
    original = _decode(raw)
    actual_value = _pointer(original, binding["value_pointer"], field + ".value")
    actual_unit = _pointer(original, binding["machine_unit_pointer"], field + ".machine_unit")
    _need(_decimal(actual_value, field) == _decimal(value, field),
          "ENV_R3_REFERENCED_VALUE_MISMATCH", field)
    _need(type(actual_unit) is str and actual_unit == unit,
          "ENV_R3_REFERENCED_MACHINE_UNIT_MISMATCH", field)
    if occurrence is not None:
        actual_occurrence = _pointer(original, binding["occurrence_id_pointer"], field + ".occurrence_id")
        _need(type(actual_occurrence) is str and actual_occurrence == occurrence,
              "ENV_R3_REFERENCED_OCCURRENCE_MISMATCH", field)


def adapt_r3_quantity_reconciliation_source_proposed(
        *, input_raw, input_bytes, input_sha256, quantity_pointer,
        expected_quantity_schema_version, evidence_items, item_roles,
        converted_quantity_unit, source_quantity_binding,
        reference_flow_binding, parameter_bindings):
    """Represent the actual R3 DTO explicitly for the legacy numeric protocol.

    Root R3 quantity.schema_version is a literal ID, not a fixed invented
    quantity namespace. The exact expected ID is supplied by the selected owner
    contract. Explicit field bindings are this adapter's Source-proposed DATA
    ABI, not additions to or substitutes for the original Root schema.
    """
    _need(type(input_raw) is bytes and bool(input_raw), "ENV_R3_ORIGINAL_INPUT_RAW_REQUIRED", "input")
    _need(type(input_bytes) is int and input_bytes == len(input_raw), "ENV_R3_INPUT_BYTES", "input")
    _sha(input_sha256, "input")
    _need(hashlib.sha256(input_raw).hexdigest() == input_sha256, "ENV_R3_INPUT_RAW_HASH", "input")
    quantity = _pointer(_decode(input_raw), quantity_pointer, "quantity")
    _closed(quantity, ("schema_version", "source_quantity", "converted_quantity",
              "declared_reference_flow", "parameters", "conversion_route",
              "declared_unit_count", "status", "interpretation"), "quantity")
    _text(expected_quantity_schema_version, "expected_quantity_schema_version")
    _need(quantity["schema_version"] == expected_quantity_schema_version,
          "ENV_R3_EXACT_QUANTITY_SCHEMA_ID_REQUIRED", "quantity.schema_version")
    _need(quantity["status"] == "compatible_for_exact_declared_use",
          "ENV_R3_EXPLICIT_USE_STATUS_REQUIRED", "quantity.status")
    source, flow = quantity["source_quantity"], quantity["declared_reference_flow"]
    _closed(source, ("value", "machine_unit", "snapshot_ref", "occurrence_id", "interpretation"), "source_quantity")
    _closed(flow, ("value", "machine_unit", "source_ref"), "declared_reference_flow")
    _need(source["machine_unit"] in ("m2", "m3", "kg") and flow["machine_unit"] in ("m3", "kg"),
          "ENV_R3_NATIVE_MACHINE_UNIT_UNSUPPORTED", "quantity")
    _need(type(converted_quantity_unit) is str and converted_quantity_unit == flow["machine_unit"],
          "ENV_R3_EXPLICIT_CONVERTED_UNIT_JOIN_REQUIRED", "converted_quantity_unit")
    for field, value in (("source_quantity.value", source["value"]),
                         ("converted_quantity", quantity["converted_quantity"]),
                         ("declared_reference_flow.value", flow["value"]),
                         ("declared_unit_count", quantity["declared_unit_count"])):
        _active(value, field)
    _text(source["occurrence_id"], "occurrence_id")
    rows, roles = _raw_map(evidence_items, item_roles)
    snapshot_raw = _resolve(source["snapshot_ref"], rows, roles, "snapshot_ref")
    flow_raw = _resolve(flow["source_ref"], rows, roles, "declared_reference_flow.source_ref")
    _bound_quantity(snapshot_raw, source_quantity_binding, source["value"], source["machine_unit"],
                    source["occurrence_id"], "source_quantity")
    _bound_quantity(flow_raw, reference_flow_binding, flow["value"], flow["machine_unit"],
                    field="declared_reference_flow")
    _interpretation(source["interpretation"], source["snapshot_ref"]["sha256"], "source_quantity.interpretation")
    _interpretation(quantity["interpretation"], source["snapshot_ref"]["sha256"], "quantity.interpretation")
    grain = quantity["interpretation"]["reference_grain"]
    _need(grain == source["interpretation"]["reference_grain"],
          "ENV_R3_REFERENCE_GRAIN_CHANGE_UNSUPPORTED", "quantity.interpretation")
    route = quantity["conversion_route"]
    _need(type(route) is str and route in ROUTES, "ENV_R3_ROUTE_UNSUPPORTED", "conversion_route")
    names, units = ROUTES[route]
    _need((route != "identity" or source["machine_unit"] == converted_quantity_unit) and
          (units is None or units == (source["machine_unit"], converted_quantity_unit)),
          "ENV_R3_ROUTE_MACHINE_UNIT_MISMATCH", "conversion_route")
    _need(type(quantity["parameters"]) is list and type(parameter_bindings) is tuple,
          "ENV_R3_EXPLICIT_PARAMETER_BINDINGS_REQUIRED", "parameters")
    declared = {}
    for ref in quantity["parameters"]:
        _resolve(ref, rows, roles, "parameter_ref")
        key = (ref["key"], ref["role"], ref["bytes"], ref["sha256"])
        _need(key not in declared, "ENV_R3_DUPLICATE_PARAMETER_REFERENCE", "parameters")
        declared[key] = ref
    parameters, used_refs, used_names = [], set(), set()
    for binding in parameter_bindings:
        _closed(binding, ("schema_version", "parameter_ref", "name", "value_pointer",
                          "machine_unit_pointer", "reference_grain"), "parameter_binding")
        _need(binding["schema_version"] == PARAMETER_BINDING_SCHEMA,
              "ENV_R3_PARAMETER_BINDING_VERSION", "parameter_binding")
        ref = _raw_ref(binding["parameter_ref"], "parameter_ref")
        key = (ref["key"], ref["role"], ref["bytes"], ref["sha256"])
        _need(key in declared, "ENV_R3_PARAMETER_REFERENCE_NOT_DECLARED", "parameter_binding")
        name = binding["name"]
        _need(type(name) is str and name in names and name not in used_names,
              "ENV_R3_PARAMETER_NAME_ROUTE_JOIN", "parameter_binding")
        _need(binding["reference_grain"] == grain, "ENV_R3_PARAMETER_GRAIN_JOIN", name)
        parameter_raw = _resolve(ref, rows, roles, name)
        original = _decode(parameter_raw)
        value = _pointer(original, binding["value_pointer"], name + ".value")
        unit = _pointer(original, binding["machine_unit_pointer"], name + ".machine_unit")
        _active(value, name)
        _need(type(unit) is str and unit == names[name],
              "ENV_R3_PARAMETER_MACHINE_UNIT_JOIN", name)
        parameters.append({"name": name, "value": value, "unit": unit,
                           "evidence_id": _label(ref, binding["value_pointer"])})
        used_names.add(name)
        used_refs.add(key)
    _need(used_names == set(names) and used_refs == set(declared),
          "ENV_R3_COMPLETE_PARAMETER_FIELD_JOIN_REQUIRED", "parameters")
    kernel = {
        "schema_version": KERNEL_SCHEMA,
        "source_quantity": {"value": source["value"], "unit": source["machine_unit"],
                            "evidence_id": _label(source["snapshot_ref"], source_quantity_binding["value_pointer"])},
        "converted_quantity": {"value": quantity["converted_quantity"], "unit": converted_quantity_unit},
        "declared_reference_flow": {"value": flow["value"], "unit": flow["machine_unit"],
                                   "evidence_id": _label(flow["source_ref"], reference_flow_binding["value_pointer"])},
        "parameters": parameters, "conversion_route": route,
        "declared_unit_count": quantity["declared_unit_count"], "status": quantity["status"],
    }
    return {
        "schema_version": ADAPTER_SCHEMA,
        "original_input_raw": input_raw, "input_bytes": input_bytes, "input_sha256": input_sha256,
        "quantity_pointer": quantity_pointer, "original_quantity": copy.deepcopy(quantity),
        "original_evidence_items": evidence_items, "original_item_roles": item_roles,
        "explicit_converted_quantity_unit": converted_quantity_unit,
        "source_quantity_binding": copy.deepcopy(source_quantity_binding),
        "reference_flow_binding": copy.deepcopy(reference_flow_binding),
        "parameter_bindings": copy.deepcopy(parameter_bindings),
        "kernel_record": kernel,
        "reference_grain": grain, "interpretation": copy.deepcopy(quantity["interpretation"]),
        "scope":"SOURCE_PROPOSED_DATA_ADAPTER_ONLY_NOT_SCIENTIFIC_ADMISSION",
        "evidence_labels_authenticate_review": False, **NO_GRANTS,
    }
