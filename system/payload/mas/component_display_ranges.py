"""One material-slot display range shape for the six retained component kinds.

This is MAS presentation arithmetic, not a Construction objective or a new ENV
assessment. Inputs come from the verified display adapter. Unknowns stay null.
"""
from __future__ import annotations

import copy
from decimal import Decimal, localcontext, ROUND_HALF_UP

from component_heatmap import GREY, PALETTE, map_component_colour, _decimal

COMPONENTS = ("foundation", "external_wall", "internal_wall", "floor", "roof", "window")
LABELS = dict(zip(COMPONENTS, ("Foundation", "External wall", "Internal wall", "Floor", "Roof", "Window")))
WALL_ROLES = ("CORE", "EXTF", "INSL", "INTF")
RANGE_STATES = ("mapped", "single_candidate", "equal_range", "out_of_range")


def _text(value):
    if value == 0:
        return "0"
    return format(value, "f").rstrip("0").rstrip(".") if value.as_tuple().exponent < 0 else format(value, "f")


def aggregate_component_display_range(*, component_id, component_instance_id,
                                      required_slot_ids, slot_rows):
    """Use explicit slots, never an assumed shared count for all components."""
    if component_id not in COMPONENTS:
        raise ValueError("KNOWN_COMPONENT_KIND_REQUIRED")
    if (not required_slot_ids or len(set(required_slot_ids)) != len(required_slot_ids)
            or any(type(value) is not str or not value for value in required_slot_ids)):
        raise ValueError("EXACT_NONEMPTY_COMPONENT_SLOT_SET_REQUIRED")
    expected = set(required_slot_ids)
    ids = [row.get("slot_instance_id") for row in slot_rows]
    complete_slots = len(ids) == len(expected) and set(ids) == expected
    if not complete_slots or len(set(ids)) != len(ids):
        raise ValueError("COMPONENT_SLOT_SET_INCOMPLETE_OR_DUPLICATE")
    ordered = [next(row for row in slot_rows if row["slot_instance_id"] == key) for key in required_slot_ids]
    result = {"component_id": component_id, "component_instance_id": component_instance_id,
        "status": "unavailable", "unit": "kgCO2eq", "study_period_years": "50",
        "required_slot_ids": list(required_slot_ids), "required_slot_count": len(required_slot_ids),
        "V": None, "L": None, "H": None, "midpoint": None, "display_value": None,
        "color": GREY, "palette": list(PALETTE), "current_values_complete": False,
        "candidate_bounds_complete": False, "missing_candidate_slots": [], "slots": [],
        "range_rule": "L=sum(slot package minima); H=sum(slot package maxima); V=sum(current selected slot values)",
        "scope": "original_values_display_aggregate_not_a_new_component_ENV_result",
        "current_snapshot_rebinding": False, "new_scientific_result_issued": False,
        "partial_sum_performed": False, "Module_D_netted": False}
    values, lows, highs = [], [], []
    for row in ordered:
        current = row.get("value_lexeme")
        if (row.get("status") == "accepted_original_result" and row.get("unit") == "kgCO2eq"
                and row.get("reference", {}).get("result_id") and type(current) is str):
            values.append(_decimal(current))
        candidate = row.get("candidate_range") or {}
        bounds = candidate.get("range") or {}
        available = (candidate.get("status") == bounds.get("status")
            and bounds.get("status") in RANGE_STATES
            and type(bounds.get("low_lexeme")) is str and type(bounds.get("high_lexeme")) is str)
        if available:
            low, high = _decimal(bounds["low_lexeme"]), _decimal(bounds["high_lexeme"])
            if low > high:
                raise ValueError("COMPONENT_SLOT_RANGE_REVERSED")
            lows.append(low)
            highs.append(high)
        else:
            result["missing_candidate_slots"].append(row["slot_instance_id"])
        result["slots"].append({"slot_instance_id": row["slot_instance_id"], "role": row.get("role"),
            "current_value_lexeme": current, "reference": copy.deepcopy(row.get("reference")),
            "context": copy.deepcopy(row.get("context")), "module_scope": copy.deepcopy(row.get("module_scope")),
            "candidate_range": copy.deepcopy(row.get("candidate_range")),
            "candidate_package": copy.deepcopy(row.get("candidate_package"))})
    all_numbers = values + lows + highs
    with localcontext() as arithmetic:
        arithmetic.prec = max(40, sum(len(value.as_tuple().digits) + abs(value.as_tuple().exponent)
                                      for value in all_numbers) + 20)
        if len(values) == len(ordered):
            total = sum(values, Decimal(0))
            result.update(V=format(total, "f"), display_value=format(total.quantize(Decimal("0.01"),
                rounding=ROUND_HALF_UP), ".2f"), current_values_complete=True, status="partial")
        if len(lows) == len(ordered):
            lower, upper = sum(lows, Decimal(0)), sum(highs, Decimal(0))
            result.update(L=_text(lower), H=_text(upper), midpoint=_text((lower + upper) / Decimal(2)),
                candidate_bounds_complete=True)
        if result["current_values_complete"] and result["candidate_bounds_complete"]:
            mapped = map_component_colour(value=result["V"], low=result["L"], high=result["H"])
            result.update(status="complete", color=mapped["color"], numeric_position=mapped)
    return result


def component_range_collection(*, display=None):
    """Project the current observed wall; other kinds have no invented inputs."""
    output = display.get("output", {}) if isinstance(display, dict) and display.get("status") == "ok" else {}
    rows = output.get("rows", [])
    collection = []
    for kind in COMPONENTS:
        row = {"component_id": kind, "label": LABELS[kind], "component_instance_id": None,
            "status": "unavailable", "unit": "kgCO2eq", "V": None, "L": None, "H": None,
            "midpoint": None, "display_value": None, "color": GREY, "slots": [],
            "current_values_complete": False, "candidate_bounds_complete": False,
            "reason": "NO_OBSERVED_COMPONENT_SLOT_INPUTS"}
        if kind == "external_wall" and len(rows) == 4 and all(sum(r.get("role") == role for r in rows) == 1 for role in WALL_ROLES):
            ordered = [next(r for r in rows if r["role"] == role) for role in WALL_ROLES]
            native = ordered[0].get("native_identity", {})
            row.update(aggregate_component_display_range(component_id=kind,
                component_instance_id=native.get("element_id"),
                required_slot_ids=[r["slot_instance_id"] for r in ordered], slot_rows=ordered), reason=None)
        collection.append(row)
    return {"schema_version": "mas-component-display-ranges/1.0-source", "mode_id": "material_mode",
        "component_ids": list(COMPONENTS), "components": collection,
        "source_packet": copy.deepcopy(output.get("packet_pin")),
        "source_candidate_ranges": copy.deepcopy(output.get("candidate_ranges_source")),
        "component_catalogue_use": "retained_six_component_semantics_not_execution_authority",
        "current_snapshot_rebinding": False, "new_scientific_result_issued": False,
        "effects": {"ENV_called": False, "ECO_called": False, "Store_called": False, "Host_called": False}}
