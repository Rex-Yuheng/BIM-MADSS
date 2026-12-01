"""Transport-independent synthetic A1-A3 core; no filesystem or runtime access."""
import hashlib
import json
import re
from decimal import Decimal, localcontext

MATERIAL_SLOTS = (
    "foundation_loadbearing_structure", "foundation_insulation",
    "foundation_waterproofing_protection", "external_wall_interior_finish",
    "external_wall_core_structure", "external_wall_insulation",
    "external_wall_exterior_finish", "internal_wall_finish_side_a",
    "internal_wall_core_structure", "internal_wall_finish_side_b",
    "floor_upper_finish", "floor_screed_load_distribution", "floor_insulation",
    "floor_loadbearing_structure", "floor_underside_finish", "roof_interior_finish",
    "roof_loadbearing_structure", "roof_insulation", "roof_weatherproofing_covering",
    "window_glazing",
)
COMPONENT_TYPES = tuple("complete_" + x + "_option" for x in
                        ("foundation", "external_wall", "internal_wall", "floor", "roof", "window"))
MODES = ("material_mode", "component_mode")
METHOD = "VERIFY_SYNTHETIC_A1_A3_DECIMAL_V1"
CEILING = "Synthetic A1-A3 software fixture only; no real assessment, admission, ranking, recommendation or scientific claim."



def _resource_unavailable(error, subject):
    refusal = ValueError("RESOURCE_UNAVAILABLE")
    refusal.code = "RESOURCE_UNAVAILABLE"
    refusal.subject = subject
    refusal.original_error = error
    return refusal


def _integer_conversion_unavailable(error):
    message = str(error)
    return (type(error) is ValueError and message.startswith("Exceeds the limit (")
            and "for integer string conversion" in message)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def material_slots_for_preparation(binding, catalogue_raw, *, expected_binding):
    """Staged selection only; snapshot()/assess() retain their existing defaults."""
    from .candidate_semantics import selected_successor
    return tuple(selected_successor(binding, catalogue_raw,
                 expected_binding=expected_binding)["material_slot_ids"])


def keys(obj, expected):
    require(type(obj) is dict and set(obj) == set(expected.split()), "CLOSED_WORLD_FIELDS")


def encode(value):
    try:
        # Reused canonical encoder semantics from protected core.path_a_contract._encode.
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                          allow_nan=False).encode("utf-8")
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "path_a.encode") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "path_a.encode") from error


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def load(raw):
    try:
        require(type(raw) is bytes and 0 < len(raw), "BOUNDED_BYTES_REQUIRED")
        try:
            obj = json.loads(raw.decode("utf-8"))
            require(encode(obj) == raw, "CANONICAL_JSON_REQUIRED")
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("INVALID_JSON") from exc
        return obj
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "path_a.load") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "path_a.load") from error


def identity(value):
    require(type(value) is str and re.fullmatch(r"VERIFY_SYNTHETIC_[A-Z0-9_]+", value),
            "SYNTHETIC_ID_REQUIRED")


def sha(value):
    require(type(value) is str and re.fullmatch(r"[a-f0-9]{64}", value), "HASH_REQUIRED")


def number(value, nonnegative=False):
    try:
        require(type(value) is str and re.fullmatch(r"-?(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,12})?", value),
                "DECIMAL_STRING_REQUIRED")
        result = Decimal(value)
        require(not nonnegative or result >= 0, "NEGATIVE_QUANTITY")
        return result
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "path_a.number") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "path_a.number") from error


def measurement(obj, unit, nonnegative=False):
    keys(obj, "status value unit reason")
    require(obj["unit"] == unit, "UNIT_MISMATCH")
    require(obj["status"] in ("known", "unknown"), "MEASUREMENT_STATUS")
    if obj["status"] == "unknown":
        require(obj["value"] is None and type(obj["reason"]) is str and
                0 < len(obj["reason"]), "UNKNOWN_REQUIRES_REASON_AND_NULL")
        return None
    require(obj["reason"] is None, "KNOWN_REASON_MUST_BE_NULL")
    return number(obj["value"], nonnegative)


def snapshot(obj):
    try:
        return _snapshot(obj, MATERIAL_SLOTS)
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "path_a.snapshot") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "path_a.snapshot") from error


def snapshot_successor(obj, catalogue_raw, binding, *, expected_binding, production=False):
    """Offline adoption adapter to the existing snapshot kernel, not a host.

    Explicit control selection only. The existing default snapshot is unchanged.
    Flooring without a material has null option_id and no fabricated constituent.
    """
    try:
        require(not production, "PRODUCTION_NOT_AUTHORIZED")
        require(obj.get("mode_id") == "material_mode", "SUCCESSOR_MATERIAL_MODE_ONLY")
        slots = material_slots_for_preparation(binding, catalogue_raw, expected_binding=expected_binding)
        values, traces, unknown = _snapshot(obj, slots, flooring_unbound=True)
        return {"binding": dict(binding), "values": values, "traces": traces,
                "unknown_reasons": unknown, "runtime_authorized": False}
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "path_a.snapshot_successor") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "path_a.snapshot_successor") from error


def _snapshot(obj, material_slots, *, flooring_unbound=False):
    keys(obj, "snapshot_id project_id session_id context_id mode_id predecessor_sha256 method_id evidence_version reference_area_m2 objects")
    for key in ("snapshot_id", "project_id", "session_id", "context_id", "evidence_version"):
        identity(obj[key])
    require(obj["mode_id"] in MODES, "MODE_INVALID")
    identity(obj["method_id"])
    if obj["predecessor_sha256"] is not None:
        sha(obj["predecessor_sha256"])
    area = number(obj["reference_area_m2"], True)
    require(area > 0, "POSITIVE_REFERENCE_AREA_REQUIRED")
    require(type(obj["objects"]) is list and 1 <= len(obj["objects"]), "BOUNDED_OBJECTS")
    ids = []
    totals, traces, unknown = {}, [], []
    for row in obj["objects"]:
        keys(row, "object_id grain slot_or_type option_id geometry_id thickness_m coverage constituents")
        for key in ("object_id", "geometry_id"):
            identity(row[key])
        ids.append(row["object_id"])
        material = obj["mode_id"] == "material_mode"
        require(row["grain"] == ("material_slot_instance" if material else "complete_component_option"), "GRAIN_MISMATCH")
        require(row["slot_or_type"] in (material_slots if material else COMPONENT_TYPES), "CANONICAL_SLOT_OR_TYPE_REQUIRED")
        require(row["coverage"] == ("declared_slot" if material else "complete_synthetic_option"), "INCOMPLETE_OPTION")
        if flooring_unbound and row["slot_or_type"] == "foundation_flooring":
            require(row["option_id"] is None and row["constituents"] == [], "FLOORING_MATERIAL_NOT_ADMITTED")
            measurement(row["thickness_m"], "m", True)
            totals[row["object_id"]] = None
            unknown.append(row["object_id"] + ".flooring_material_not_bound")
            continue
        identity(row["option_id"])
        thickness = measurement(row["thickness_m"], "m", True)
        if thickness is None:
            unknown.append(row["object_id"] + ".thickness")
        parts = row["constituents"]
        require(type(parts) is list and 1 <= len(parts) and (not material or len(parts) == 1), "CONSTITUENT_GRAIN")
        part_ids, total, missing = [], Decimal(0), thickness is None
        for part in parts:
            keys(part, "part_id quantity declared_unit reference_flow factor provenance")
            identity(part["part_id"])
            part_ids.append(part["part_id"])
            unit = part["declared_unit"]
            require(unit in ("kg", "m2", "m3", "item"), "DECLARED_UNIT_UNSUPPORTED")
            qty = measurement(part["quantity"], unit, True)
            flow = number(part["reference_flow"], True)
            require(flow > 0, "POSITIVE_REFERENCE_FLOW_REQUIRED")
            require(flow == 1, "PER_UNIT_FACTOR_REQUIRES_UNIT_REFERENCE_FLOW")
            factor = measurement(part["factor"], "kgCO2e/" + unit)
            provenance = part["provenance"]
            keys(provenance, "evidence_class source_name record_id sha256 module")
            require(provenance["evidence_class"] == "VERIFY_SYNTHETIC", "REAL_EVIDENCE_FORBIDDEN")
            require(type(provenance["source_name"]) is str and re.fullmatch(r"[A-Za-z0-9 _-]+", provenance["source_name"]), "PROVENANCE_LABEL_NOT_LOCATOR")
            identity(provenance["record_id"])
            sha(provenance["sha256"])
            require(provenance["module"] == "A1-A3", "MODULE_MISMATCH")
            impact = None if qty is None or factor is None else qty * factor
            if impact is None:
                missing = True
                unknown.append(row["object_id"] + "." + part["part_id"])
            else:
                total += impact
            traces.append({"object_id": row["object_id"], "part_id": part["part_id"],
                           "quantity": part["quantity"], "reference_flow": part["reference_flow"],
                           "factor": part["factor"], "provenance": provenance,
                           "impact_kgCO2e": decimal_text(impact)})
        require(len(set(part_ids)) == len(part_ids) and part_ids == sorted(part_ids), "PART_ID_DUPLICATE_OR_ORDER")
        totals[row["object_id"]] = None if missing else total / area
    require(len(set(ids)) == len(ids) and ids == sorted(ids), "OBJECT_ID_DUPLICATE_OR_ORDER")
    return totals, traces, unknown


def decimal_text(value):
    if value is None:
        return None
    if value == 0:
        return "0"
    return format(value, "f").rstrip("0").rstrip(".") if "." in format(value, "f") else format(value, "f")


def physical_signature(row):
    return {k: v for k, v in row.items() if k not in ("option_id", "constituents")}, [
        {k: part[k] for k in ("part_id", "quantity", "declared_unit", "reference_flow")}
        for part in row["constituents"]]


def assess(raw):
    """Fully recompute both supplied sides. Pure function; lineage trust is caller-bound."""
    try:
        with localcontext() as ctx:
            ctx.prec = 80
            return _assess(raw)
    except (MemoryError, RecursionError, OSError) as error:
        raise _resource_unavailable(error, "path_a.assess") from error
    except ValueError as error:
        if not _integer_conversion_unavailable(error):
            raise
        raise _resource_unavailable(error, "path_a.assess") from error


def _assess(raw):
    request = load(raw)
    keys(request, "schema_version evidence_class request_id current predecessor recompute")
    require(request["schema_version"] == "mas-synthetic-path-a/1.0", "SCHEMA_UNSUPPORTED")
    require(request["evidence_class"] == "VERIFY_SYNTHETIC", "SYNTHETIC_ONLY")
    identity(request["request_id"])
    current, prior = request["current"], request["predecessor"]
    current_values, trace, unknown = snapshot(current)
    old_values, old_trace, changed = {}, [], []
    recompute = request["recompute"]
    if recompute is not None:
        keys(recompute, "method_id evidence_version both_sides")
        require(recompute["method_id"] == METHOD and recompute["both_sides"] is True and prior is not None, "RECOMPUTE_SCOPE")
        identity(recompute["evidence_version"])
    require(recompute is not None or current["method_id"] == METHOD, "METHOD_UNSUPPORTED")
    if prior is None:
        require(current["predecessor_sha256"] is None, "MISSING_PREDECESSOR")
        classification = "baseline"
    else:
        old_values, old_trace, old_unknown = snapshot(prior)
        unknown += ["predecessor." + x for x in old_unknown]
        for key in ("project_id", "session_id", "context_id", "mode_id"):
            require(current[key] == prior[key], "CROSS_IDENTITY_OR_MODE")
        require(current["snapshot_id"] != prior["snapshot_id"] and current["predecessor_sha256"] == digest(prior), "PREDECESSOR_DRIFT")
        require(current["evidence_version"] == prior["evidence_version"] and
                (recompute is not None or current["method_id"] == prior["method_id"]),
                "METHOD_EVIDENCE_MISMATCH")
        if recompute is not None:
            require(recompute["evidence_version"] == current["evidence_version"],
                    "RECOMPUTE_EVIDENCE_BINDING_REQUIRED")
        require(number(current["reference_area_m2"]) == number(prior["reference_area_m2"]),
                "COMPARISON_BASIS_MISMATCH")
        a = {x["object_id"]: x for x in prior["objects"]}
        b = {x["object_id"]: x for x in current["objects"]}
        for oid in a.keys() & b.keys():
            require(a[oid]["slot_or_type"] == b[oid]["slot_or_type"], "COMPARISON_BASIS_MISMATCH")
            prior_units = {p["part_id"]: p["declared_unit"] for p in a[oid]["constituents"]}
            new_units = {p["part_id"]: p["declared_unit"] for p in b[oid]["constituents"]}
            require(all(prior_units[k] == new_units[k] for k in prior_units.keys() & new_units.keys()),
                    "COMPARISON_BASIS_MISMATCH")
        changed = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
        if not changed and current["reference_area_m2"] == prior["reference_area_m2"]:
            classification = "no_delta"
        elif (current["mode_id"] == "material_mode" and len(changed) == 1 and
              changed[0] in a and changed[0] in b and current["reference_area_m2"] == prior["reference_area_m2"] and
              physical_signature(a[changed[0]]) == physical_signature(b[changed[0]]) and
              a[changed[0]]["option_id"] != b[changed[0]]["option_id"]):
            classification = "single_slot_material_comparison"
        else:
            classification = "multi_change_snapshot_delta"
    heatmap = []
    current_objects = {x["object_id"]: x for x in current["objects"]}
    prior_objects = {} if prior is None else {x["object_id"]: x for x in prior["objects"]}
    for oid in sorted(current_values.keys() | old_values.keys()):
        value, old = current_values.get(oid), old_values.get(oid)
        delta = value - old if value is not None and old is not None else None
        obj = current_objects.get(oid, prior_objects.get(oid))
        heatmap.append({"object_id": oid, "grain": obj["grain"], "slot_or_type": obj["slot_or_type"],
                        "option_id": current_objects.get(oid, {}).get("option_id"),
                        "predecessor_option_id": prior_objects.get(oid, {}).get("option_id"),
                        "value": decimal_text(value), "predecessor_value": decimal_text(old),
                        "delta": decimal_text(delta), "unit": "kgCO2e/m2", "status": "known" if delta is not None else "unknown",
                        "reason": None if delta is not None else "no_accepted_predecessor" if prior is None else "missing_or_changed_scope_evidence"})
    return encode({"schema_version": "mas-synthetic-path-a-result/1.0", "evidence_class": "VERIFY_SYNTHETIC",
                   "request_id": request["request_id"], "input_sha256": hashlib.sha256(raw).hexdigest(),
                   "mode_id": current["mode_id"], "project_id": current["project_id"], "session_id": current["session_id"],
                   "context_id": current["context_id"], "reference_area_m2": current["reference_area_m2"],
                   "source_method_id": current["method_id"], "source_evidence_version": current["evidence_version"],
                   "snapshot_id": current["snapshot_id"], "snapshot_sha256": digest(current),
                   "predecessor_sha256": current["predecessor_sha256"], "classification": classification,
                   "changed_objects": changed, "unknown_reasons": unknown, "heatmap": heatmap,
                   "trace": trace, "predecessor_trace": old_trace, "recompute": recompute,
                   "method_id": METHOD, "runtime_agent_invocations": 0, "llm_invocations": 0,
                   "formal_consumption_allowed": False, "claim_ceiling": CEILING})
