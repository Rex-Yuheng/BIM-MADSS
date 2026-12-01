"""Necessary physical identity gate, independent of ENV flow and ECO quotes.

Inputs are supplied by an already qualified immutable-release reader. This
module reads nothing and grants no admission. A permanent option's registered
physical thickness is fixed; an ENV reference flow or quote band cannot stand
in for it. The existing shared fixed comparison permits conversion noise only.
"""
from __future__ import annotations

import copy
import hashlib
import json
from decimal import Decimal, InvalidOperation

from thickness_applicability import evaluate_thickness_applicability

SCHEMA = "mas-material-dimension-identity/0.1-source"
INPUT_SCHEMA = "mas-admitted-material-dimension-input/0.1-source"
MESSAGE = "The registered material specification does not match the Revit dimensions. Choose a material with matching dimensions."
GREY = "#8a8a8a"
IDENTITY_KEYS = ("mode_id", "authority_namespace_id", "permanent_object_id", "option_version", "database_version")


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
        separators=(",", ":")).encode("utf-8")


def _metres(value):
    if type(value) is not dict or set(value) != {"value_lexeme", "unit"}:
        return None
    if type(value["value_lexeme"]) is not str or value["unit"] not in ("m", "mm", "cm"):
        return None
    try:
        number = Decimal(value["value_lexeme"])
        if not number.is_finite() or number <= 0 or abs(number.adjusted()) > 300:
            return None
        number *= {"m": Decimal(1), "mm": Decimal("0.001"), "cm": Decimal("0.01")}[value["unit"]]
        return {"value_lexeme": format(number, "f"), "unit": "m"}
    except InvalidOperation:
        return None


def evaluate_material_dimension(*, library_identity, canonical_slot_id, component_instance_id,
        slot_instance_id, actual_thickness, registered_input):
    """One instance/slot/option version. Not a complete-system fit check."""
    key = {"library_identity": copy.deepcopy(library_identity), "canonical_slot_id": canonical_slot_id,
        "component_instance_id": component_instance_id, "slot_instance_id": slot_instance_id}
    result = {"schema_version": SCHEMA, **key, "actual_thickness": _metres(actual_thickness),
        "actual_thickness_original": copy.deepcopy(actual_thickness), "registered_thickness": None,
        "status": "unavailable", "reason_code": "MATERIAL_REGISTERED_DIMENSION_UNAVAILABLE",
        "reason": "Registered material dimensions are unknown; the current heatmap is unavailable.", "dimension_eligible": False,
        "color": GREY, "qualification_created": False, "comparison": None,
        "dimension_grain": "registered_material_application_thickness_only",
        "ENV_reference_flow_permission_created": False, "ECO_quote_permission_created": False}
    source = registered_input if type(registered_input) is dict else {}
    valid_key = (type(library_identity) is dict and set(library_identity) == set(IDENTITY_KEYS)
        and all(type(library_identity[name]) is str and library_identity[name] for name in IDENTITY_KEYS)
        and all(type(value) is str and value for value in (canonical_slot_id, component_instance_id, slot_instance_id)))
    if not valid_key:
        result.update(reason_code="MATERIAL_DIMENSION_INSTANCE_IDENTITY_INCOMPLETE")
    elif source.get("schema_version") != INPUT_SCHEMA:
        pass
    elif source.get("library_identity") != library_identity or source.get("canonical_slot_id") != canonical_slot_id:
        result.update(reason_code="MATERIAL_DIMENSION_PERMANENT_ID_OR_VERSION_MISMATCH",
            reason="Permanent material ID or version does not match the registered specification. Select a registered material again.")
    else:
        registered = source.get("registered_thickness")
        refs = source.get("source_refs")
        # Only a fixed physical field is accepted here, never range/not_limited.
        if type(registered) is dict and registered.get("unit") == "m" and _metres(registered) is not None:
            result["registered_thickness"] = {**copy.deepcopy(registered), "source_refs": copy.deepcopy(refs or [])}
            decision = evaluate_thickness_applicability(
                current_thickness_m_lexeme=(result["actual_thickness"] or {}).get("value_lexeme"),
                material_specification={"kind": "fixed", "unit": "m", "fixed_m_lexeme": registered["value_lexeme"],
                    "basis": "registered_physical_identity", "source_refs": refs},
                environmental_applicability=None, installed_cost_applicability=None)["material_specification"]
            result["comparison"] = copy.deepcopy(decision["comparison"])
            if decision["status"] == "applicable":
                result.update(status="match", reason_code=None, reason=None, dimension_eligible=True, color=None)
            elif decision["status"] == "mismatch":
                result.update(status="mismatch", reason_code="MATERIAL_REGISTERED_DIMENSION_MISMATCH", reason=MESSAGE)
            elif result["actual_thickness"] is None:
                result.update(reason_code="NATIVE_MATERIAL_DIMENSION_UNAVAILABLE", reason="Actual Revit dimensions are unknown; the current heatmap is unavailable.")
    result["binding_sha256"] = hashlib.sha256(canonical({**key,
        "actual_thickness": result["actual_thickness"], "registered_input": source})).hexdigest()
    return result


def require_current_dimension(value, *, option_identity, slot_instance_id, actual_thickness_m):
    """Read projection guard. Existing result admission cannot override it."""
    if (type(value) is not dict or value.get("schema_version") != SCHEMA
            or value.get("library_identity") != option_identity
            or value.get("slot_instance_id") != slot_instance_id
            or value.get("actual_thickness") != _metres({"value_lexeme": actual_thickness_m, "unit": "m"})
            or value.get("status") != "match" or value.get("dimension_eligible") is not True
            or value.get("result_binding_current") is not True):
        raise ValueError((value.get("reason_code") if type(value) is dict else None) or "CURRENT_MATERIAL_DIMENSION_BINDING_UNAVAILABLE")


def replay_candidate_dimension_ranges(overlay, *, range_builder, component_builder):
    """G28 applicable package: known exclusions, explicit unknowns, original math.

    The caller binds the exact original pure _range and component aggregate
    functions. Values below are accepted original-result display operands, not
    new performance calculations or source-thickness quantity reconstruction.
    """
    ranges, status, exclusions, pool = {}, {}, {}, []
    component_rows = []
    for current in overlay["slots"]:
        role = current["role"]
        rows = [row for row in overlay["candidate_dimensions"] if row["role"] == role]
        excluded = [row for row in rows if row["status"] == "mismatch"]
        unknown = [row for row in rows if row["status"] not in ("match", "mismatch") or
            (row["status"] == "match" and (row.get("result_binding_current") is not True
                or row.get("environmental_use_eligible") is not True))]
        applicable = [row for row in rows if row["status"] == "match" and row["dimension_eligible"] is True
            and row.get("result_binding_current") is True and row.get("environmental_use_eligible") is True]
        selected = [row for row in rows if row["is_current_member"] is True]
        current_result = selected[0].get("accepted_result") if len(selected) == 1 else None
        value = current_result.get("value_lexeme") if type(current_result) is dict else None
        complete = bool(rows) and not unknown and bool(applicable) and value is not None
        bounds = range_builder(value, [dict(row["accepted_result"], member_record_id=row["member_record_id"])
            for row in applicable]) if complete else None
        exclusions[role] = [{key: copy.deepcopy(row[key]) for key in
            ("member_record_id", "library_identity", "status", "reason_code", "reason", "registered_thickness", "actual_thickness")}
            for row in excluded]
        status[role] = "complete" if complete else "unavailable"
        pool_row = {"role": role, "slot_instance_id": current["slot_instance_id"],
            "package_member_records": copy.deepcopy(rows), "applicable_member_ids": [row["member_record_id"] for row in applicable],
            "known_not_applicable": copy.deepcopy(exclusions[role]),
            "unknown_member_ids": [row["member_record_id"] for row in unknown],
            "quantity_rule": "same_slot_actual_quantity_and_accepted_candidate_parameters",
            "registered_reference_quantity_created": False}
        pool.append(pool_row)
        references = {row["member_record_id"]: row["accepted_result"]["reference"] for row in applicable}
        ranges[role] = {"status": status[role], "V": value, "range": bounds,
            "L": bounds["low_lexeme"] if bounds else None, "H": bounds["high_lexeme"] if bounds else None,
            "color": bounds["color"] if bounds else GREY, "marker": copy.deepcopy(bounds["marker"]) if bounds else None,
            "result_references": {"current": copy.deepcopy(current_result.get("reference")) if current_result else None,
                "lower": [copy.deepcopy(references[member]) for member in bounds["minimum_member_record_ids"]] if bounds else [],
                "upper": [copy.deepcopy(references[member]) for member in bounds["maximum_member_record_ids"]] if bounds else [],
                "members": copy.deepcopy(list(references.values()))},
            "pool": pool_row}
        component_rows.append({"role": role, "slot_instance_id": current["slot_instance_id"],
            "status": "accepted_original_result" if current["dimension_eligible"] is True and current.get("result_binding_current") is True
                and current.get("environmental_use_eligible") is True else "unavailable",
            "unit": "kgCO2eq", "value_lexeme": value, "reference": current_result.get("reference") if current_result else {},
            "candidate_range": {"status": bounds["status"], "range": bounds} if bounds else {"status": "unavailable"},
            "candidate_package": pool_row})
    aggregate = component_builder(component_id="external_wall", component_instance_id=overlay["wall_unique_id"],
        required_slot_ids=[row["slot_instance_id"] for row in component_rows], slot_rows=component_rows)
    whole_complete = aggregate["current_values_complete"] and aggregate["candidate_bounds_complete"]
    whole_range = (range_builder(aggregate["V"], [{"member_record_id": "DISPLAY_LOWER", "value_lexeme": aggregate["L"]},
        {"member_record_id": "DISPLAY_UPPER", "value_lexeme": aggregate["H"]}]) if whole_complete else None)
    status["COMPONENT"] = "complete" if whole_complete else "unavailable"
    exclusions["COMPONENT"] = [dict(row, role=role) for role, rows in exclusions.items() for row in rows]
    ranges["COMPONENT"] = {"status": status["COMPONENT"], "V": aggregate["V"], "L": aggregate["L"], "H": aggregate["H"],
        "range": whole_range, "color": whole_range["color"] if whole_range else GREY,
        "marker": copy.deepcopy(whole_range["marker"]) if whole_range else None,
        "result_references": {key: {role: copy.deepcopy(value["result_references"][key]) for role, value in ranges.items()}
            for key in ("current", "lower", "upper")}, "range_rule": aggregate["range_rule"]}
    return {"candidate_ranges_by_role": ranges, "candidate_bound_status_by_role": status,
        "candidate_exclusions_by_role": exclusions,
        "candidate_pool_hash": hashlib.sha256(canonical(pool)).hexdigest(),
        "pool_contract": "applicable_candidates_from_user_selected_local_formal_package_exact_manifest",
        "bounds_formula_changed": False, "registered_reference_quantity_created": False}


def replay_candidate_ranges_from_owner(overlay, owner, *, range_builder, component_builder):
    """Rebind numeric operands to original owner bytes before pure range replay."""
    if not all(owner.get(key) == overlay.get(key) for key in
            ("capture_pin", "preparation_sha256", "current_design_id", "snapshot_id", "base_binding")):
        raise ValueError("DIMENSION_RANGE_ORIGINAL_OWNER_IDENTITY_CHANGED")
    required = {row["role"]: (row["slot_instance_id"], row["additive_scope"]["required_member_record_ids"])
        for row in owner["candidate_ranges"]["slots"]}
    rebuilt = copy.deepcopy(overlay)
    declared = rebuilt["candidate_dimensions"]
    for role, (slot_id, members) in required.items():
        current = [row for row in declared if row["role"] == role]
        if (len(current) != len(members) or {row["member_record_id"] for row in current} != set(members)
                or any(row["slot_instance_id"] != slot_id for row in current)):
            raise ValueError("DIMENSION_RANGE_EXACT_ORIGINAL_PACKAGE_CHANGED")
    if len(declared) != sum(len(members) for _, members in required.values()):
        raise ValueError("DIMENSION_RANGE_EXTRA_CANDIDATE")
    for row in declared:
        original = [value for value in owner["results"] if value.get("member_record_id") == row["member_record_id"]
            and value.get("slot_instance_id") == row["slot_instance_id"] and value.get("status") == "available"
            and value.get("unit") == "kgCO2eq" and value.get("read_admission", {}).get("status") == "current_accepted"]
        if len(original) > 1:
            raise ValueError("DIMENSION_RANGE_DUPLICATE_ORIGINAL_RESULT")
        bound = ({key: copy.deepcopy(original[0][key]) for key in
            ("value_lexeme", "unit", "reference", "object_sha256", "context_sha256", "module_D", "included_modules")} if original else None)
        if row.get("accepted_result") != bound or row.get("result_binding_current") is not (bound is not None):
            raise ValueError("DIMENSION_RANGE_ORIGINAL_VALUE_OR_REFERENCE_CHANGED")
        specification = row.get("registered_thickness") or {}
        decision = evaluate_material_dimension(library_identity=row["library_identity"],
            canonical_slot_id=row["canonical_slot_id"], component_instance_id=row["component_instance_id"],
            slot_instance_id=row["slot_instance_id"], actual_thickness=row["actual_thickness"],
            registered_input={"schema_version": INPUT_SCHEMA, "library_identity": row["library_identity"],
                "canonical_slot_id": row["canonical_slot_id"], "registered_thickness": {
                    "value_lexeme": specification.get("value_lexeme"), "unit": specification.get("unit")},
                "source_refs": specification.get("source_refs", [])})
        if row["status"] != decision["status"] or row["dimension_eligible"] is not decision["dimension_eligible"]:
            raise ValueError("DIMENSION_RANGE_PHYSICAL_PREDICATE_CHANGED")
    return replay_candidate_dimension_ranges(rebuilt, range_builder=range_builder, component_builder=component_builder)


def mask_display_for_dimension(display, overlay):
    """Pure consumer delta: mask invalid current values and their ranges."""
    result = copy.deepcopy(display)
    rows = {row["role"]: row for row in overlay["slots"]}
    masked = {role for role, row in rows.items() if row["status"] != "match"
        or row["dimension_eligible"] is not True or row["result_binding_current"] is not True
        or row.get("environmental_use_eligible") is not True}
    if overlay["result_binding_current"] is not True:
        masked = set(rows)
    if masked:
        masked.add("COMPONENT")
    for panel in result.get("panels", []):
        if panel["role"] in masked:
            source = rows.get(panel["role"]) or next((row for row in rows.values() if row["role"] in masked), {})
            reason = source.get("reason") or source.get("environmental_use_refusal_reason") or "Current results do not match the current material identity. Historical values cannot be used in the current heatmap."
            panel.update(status="unavailable", color=GREY, reasons=[reason],
                additive_scope={"status": "unavailable", "reason": reason})
            panel.update({key: None for key in ("V", "L", "H", "value_lexeme", "display_value", "range",
                "marker", "result_references", "module_D")})
        elif overlay.get("candidate_bound_status_by_role", {}).get(panel["role"]) != "complete":
            # A valid current value is not a complete qualified candidate pool.
            # Unknown applicability/missing accepted result is incomplete.
            bound = overlay["candidate_ranges_by_role"].get(panel["role"], {})
            if panel.get("V") is None and bound.get("V") is not None:
                panel.update(V=bound["V"], value_lexeme=bound["V"], result_references=copy.deepcopy(bound["result_references"]))
            if panel.get("V") is not None:
                panel["status"] = "current_value_only"
            panel.update(L=None, H=None, range=None, marker=None, color=GREY)
            panel["reasons"] = list(panel.get("reasons") or []) + ["COMPLETE_DIMENSION_ELIGIBLE_CANDIDATE_PACKAGE_REQUIRED"]
            panel["candidate_dimension_bounds"] = {"status": "unavailable",
                "reason": "COMPLETE_DIMENSION_ELIGIBLE_CANDIDATE_PACKAGE_REQUIRED",
                "exclusions": copy.deepcopy(overlay.get("candidate_exclusions_by_role", {}).get(panel["role"], []))}
        else:
            bounds = overlay["candidate_ranges_by_role"][panel["role"]]
            panel.update(status="eligible_complete", V=bounds["V"], value_lexeme=bounds["V"],
                L=bounds["L"], H=bounds["H"], range=copy.deepcopy(bounds["range"]),
                color=bounds["color"], marker=copy.deepcopy(bounds["marker"]),
                result_references=copy.deepcopy(bounds["result_references"]))
            panel["additive_scope"] = {"status": "complete", "pool_contract": overlay["pool_contract"],
                "candidate_pool_hash": overlay["candidate_pool_hash"], "Module_D_netted": False}
            panel["candidate_dimension_bounds"] = {"status": "complete", "candidate_pool_hash": overlay["candidate_pool_hash"],
                "pool_contract": overlay["pool_contract"],
                "exclusions": copy.deepcopy(overlay["candidate_exclusions_by_role"].get(panel["role"], []))}
    for binding in result.get("native_bindings", []):
        if binding["role"] in masked:
            binding.update(result_available=False, result_reference=None)
    if masked:
        result["status"] = "partial" if len(masked) < len(rows) + 1 else "unavailable"
    elif any(value != "complete" for value in overlay.get("candidate_bound_status_by_role", {}).values()):
        result["status"] = "partial"
    result["material_dimension_identity"] = copy.deepcopy(overlay)
    if "projection_sha256" in result:
        result.pop("projection_sha256")
        result["projection_sha256"] = hashlib.sha256(canonical(result)).hexdigest()
    return result
