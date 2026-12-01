"""Copy one accepted current design onto its own captured geometry.

This is a presentation consumer. The normal owning reader authenticates the
owner and its field-specific use before calling it. JSON flags are not owner
authentication. It never accepts results into Store, derives an ENV value or
adds incomplete slots. A Path B freeze remains a separate immutable object.
"""
from __future__ import annotations

import copy
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math

from component_heatmap import GREY, PALETTE, map_component_colour

ROLES = ("COMPONENT", "CORE", "EXTF", "INSL", "INTF")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _need(ok, reason):
    if not ok:
        raise ValueError(reason)


def _json(raw):
    def pairs(items):
        result = {}
        for key, item in items:
            _need(key not in result, "CURRENT_DISPLAY_DUPLICATE_JSON_KEY")
            result[key] = item
        return result
    def nonfinite(_):
        raise ValueError("CURRENT_DISPLAY_NONFINITE_JSON")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=nonfinite)


def _number(value):
    _need(type(value) is str and bool(value), "CURRENT_DISPLAY_EXACT_NUMERIC_LEXEME_REQUIRED")
    try:
        result = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("CURRENT_DISPLAY_NUMERIC_LEXEME_INVALID") from error
    _need(result.is_finite(), "CURRENT_DISPLAY_NUMERIC_LEXEME_INVALID")
    return result


def _triangles(observation, name):
    source = observation.get(name, {})
    if source.get("status") != "available":
        return [], {"status": "unavailable", "reason": source.get("reason", name + "_UNAVAILABLE")}
    _need(source.get("unit") == "Revit_internal_length", "CURRENT_DISPLAY_NATIVE_GEOMETRY_UNIT_REQUIRED")
    triangles = source.get("triangles")
    _need(type(triangles) is list and bool(triangles), "CURRENT_DISPLAY_GEOMETRY_EMPTY")
    for triangle in triangles:
        points = triangle.get("points_native_lexemes")
        _need(type(points) is list and len(points) == 3 and all(
            type(point) is list and len(point) == 3 for point in points), "CURRENT_DISPLAY_TRIANGLE_SHAPE")
        for point in points:
            for value in point:
                _number(value)
                _need(math.isfinite(float(value)), "CURRENT_DISPLAY_GEOMETRY_OUTSIDE_BINARY64")
    return copy.deepcopy(triangles), {"status": "available", "api_origin": source.get("api_origin"),
        "scope": "whole_wall_native_boundary" if name == "whole_wall_geometry" else
                 "same_wall_exterior_surface_preview_copy_not_layer_solid"}


def _unavailable(role, reason):
    return {"role": role, "status": "unavailable", "V": None, "L": None, "H": None,
            "value_lexeme": None, "display_value": None, "color": GREY,
            "range": None, "marker": None, "result_references": None,
            "unit": "kgCO2eq", "study_period_years": "50", "reasons": [reason]}


def _numeric(row, role):
    if type(row) is not dict or row.get("status") != "eligible_complete":
        return _unavailable(role, "CURRENT_DESIGN_OWNER_NUMERIC_RANGE_UNAVAILABLE")
    _need(row.get("unit") == "kgCO2eq" and str(row.get("study_period_years")) == "50",
          "CURRENT_DISPLAY_UNIT_OR_HORIZON_MISMATCH")
    _need(row.get("additive_scope", {}).get("status") == "complete",
          "CURRENT_DISPLAY_EXPLICIT_COMPLETE_SCOPE_REQUIRED")
    v, lo, hi = (_number(row.get(key)) for key in ("V", "L", "H"))
    _need(lo <= v <= hi, "CURRENT_DISPLAY_VALUE_OUTSIDE_OWNER_RANGE")
    _need(row.get("value_lexeme") == row["V"], "CURRENT_DISPLAY_VALUE_LEXEME_MISMATCH")
    refs, domain = row.get("result_references"), row.get("range")
    _need(type(refs) is dict and all(refs.get(key) for key in ("current", "lower", "upper")),
          "CURRENT_DISPLAY_CURRENT_AND_ENDPOINT_REFS_REQUIRED")
    _need(type(domain) is dict and domain.get("low_lexeme") == row["L"] and
          domain.get("high_lexeme") == row["H"] and domain.get("value_lexeme") == row["V"] and
          domain.get("palette") == list(PALETTE) and domain.get("rounded_before_mapping") is False and
          domain.get("clamped") is False, "CURRENT_DISPLAY_OWNER_RANGE_MISMATCH")
    mapped = map_component_colour(value=row["V"], low=row["L"], high=row["H"])
    _need(row.get("color") == mapped["color"], "CURRENT_DISPLAY_OWNER_COLOR_MISMATCH")
    marker = row.get("marker")
    _need(type(marker) is dict and marker.get("shape") == "solid_triangle",
          "CURRENT_DISPLAY_CURRENT_TRIANGLE_REQUIRED")
    # A center anchor for a degenerate domain is a layout convention, not 50%.
    if lo == hi:
        _need(marker.get("layout_anchor") == "degenerate_point_center" and
              marker.get("position_ratio") is None, "CURRENT_DISPLAY_DEGENERATE_MARKER_REQUIRED")
    else:
        _need(marker.get("position_ratio") == mapped.get("position_ratio"),
              "CURRENT_DISPLAY_UNROUNDED_MARKER_MISMATCH")
    fields = ("V", "L", "H", "value_lexeme", "display_value", "color", "range", "marker",
              "result_references", "unit", "study_period_years", "additive_scope", "module_D")
    return {"role": role, "status": "eligible_complete", **{
        key: copy.deepcopy(row.get(key)) for key in fields}, "reasons": []}


def _project(capture_raw, owner_raw, fixture):
    _need(type(capture_raw) is bytes and type(owner_raw) is bytes,
          "CURRENT_DISPLAY_ORIGINAL_BYTES_REQUIRED")
    capture, owner = _json(capture_raw), _json(owner_raw)
    _need(capture.get("schema_version") == "mas-bound-wall-native-capture/1.0-source" and
          owner.get("schema_version") == "mas-current-design-owner-return/0.1-source",
          "CURRENT_DISPLAY_CAPTURE_AND_OWNER_SCHEMA_REQUIRED")
    _need(capture.get("fixture_only", False) is fixture and owner.get("fixture_only") is fixture,
          "CURRENT_DISPLAY_FIXTURE_MODE_MISMATCH")
    _need(owner.get("mode_id") == "material_mode" and owner.get("path_id") == "Path_A" and
          owner.get("operation") == "calculate_current_design", "CURRENT_DISPLAY_PATH_A_OWNER_REQUIRED")
    pin = owner.get("capture_pin", {})
    _need(pin.get("bytes") == len(capture_raw) and pin.get("sha256") == hashlib.sha256(capture_raw).hexdigest(),
          "CURRENT_DISPLAY_CAPTURE_RAW_PIN_MISMATCH")
    observation = capture.get("observation", {})
    snapshot = capture.get("snapshot_identity", {})
    _need(snapshot.get("observation_payload_sha256") == hashlib.sha256(canonical(observation)).hexdigest() and
          owner.get("snapshot_id") == snapshot.get("snapshot_id") and bool(owner.get("current_design_id")),
          "CURRENT_DISPLAY_CAPTURE_OBSERVATION_MISMATCH")
    slots = observation.get("slot_bindings")
    _need(type(slots) is list and len(slots) == 4 and
          {slot.get("role") for slot in slots} == set(ROLES[1:]), "CURRENT_DISPLAY_EXACT_FOUR_SLOTS_REQUIRED")
    _need(len({slot.get("current_slot_instance_id") for slot in slots}) == 4 and all(
        slot.get("current_slot_instance_id") for slot in slots), "CURRENT_DISPLAY_SLOT_IDENTITY_REQUIRED")
    selected, results = owner.get("selected_slots"), owner.get("results")
    _need(type(selected) is list and len(selected) == 4 and type(results) is list,
          "CURRENT_DISPLAY_OWNER_SELECTION_REQUIRED")
    native_bindings = []
    for slot in slots:
        sid = slot["current_slot_instance_id"]
        match = [row for row in selected if row.get("slot_instance_id") == sid and row.get("role") == slot["role"]]
        _need(len(match) == 1 and match[0].get("native_material_unique_id") ==
              slot.get("material", {}).get("unique_id"), "CURRENT_DISPLAY_SELECTED_NATIVE_SLOT_MISMATCH")
        accepted = [row for row in results if row.get("slot_instance_id") == sid and row.get("is_current_member") is True]
        for row in accepted:
            _need(row.get("read_admission", {}).get("status") == "current_accepted" and
                  row.get("original_result_reference"), "CURRENT_DISPLAY_QUALIFIED_RESULT_READ_REQUIRED")
            _need(row.get("member_record_id") == match[0].get("member_record_id") and
                  row.get("snapshot_id") == owner["snapshot_id"],
                  "CURRENT_DISPLAY_RESULT_MEMBER_OR_SNAPSHOT_MISMATCH")
        _need(len(accepted) <= 1, "CURRENT_DISPLAY_DUPLICATE_SELECTED_RESULT")
        native_bindings.append({"role": slot["role"], "slot_instance_id": sid,
            "material_unique_id": slot["material"]["unique_id"], "result_available": bool(accepted),
            "result_reference": copy.deepcopy(accepted[0]["original_result_reference"]) if accepted else None})
    ranges = owner.get("candidate_ranges") or {}
    range_slots = ranges.get("slots", [])
    _need(type(range_slots) is list, "CURRENT_DISPLAY_OWNER_RANGE_ROWS_REQUIRED")
    wall_mesh, wall_geometry = _triangles(observation, "whole_wall_geometry")
    surface_mesh, surface_geometry = _triangles(observation, "exterior_preview_geometry")
    panels = []
    for role in ROLES:
        if role == "COMPONENT":
            row = ranges.get("component")
            numeric = _numeric(row, role) if all(item["result_available"] for item in native_bindings) else \
                _unavailable(role, "CURRENT_DESIGN_REQUIRED_SELECTED_RESULT_UNAVAILABLE")
            mesh, geometry = wall_mesh, wall_geometry
        else:
            binding = next(item for item in native_bindings if item["role"] == role)
            rows = [row for row in range_slots if row.get("slot_instance_id") == binding["slot_instance_id"]]
            _need(len(rows) <= 1, "CURRENT_DISPLAY_DUPLICATE_SLOT_RANGE")
            if rows and binding["result_available"] and rows[0].get("status") == "eligible_complete":
                _need(rows[0].get("result_references", {}).get("current") == binding["result_reference"],
                      "CURRENT_DISPLAY_SLOT_RANGE_RESULT_REFERENCE_MISMATCH")
            numeric = _numeric(rows[0] if rows else None, role) if binding["result_available"] else \
                _unavailable(role, "CURRENT_DESIGN_SELECTED_RESULT_UNAVAILABLE")
            mesh, geometry = surface_mesh, surface_geometry
        panels.append({**numeric, "triangles": copy.deepcopy(mesh), "geometry": copy.deepcopy(geometry)})
    if not all(row["status"] == "eligible_complete" for row in panels[1:]):
        panels[0].update(_unavailable("COMPONENT", "CURRENT_DESIGN_REQUIRED_SLOT_RANGE_UNAVAILABLE"))
    packet = {"schema_version": "mas-current-design-five-view-display/0.1-source",
        "status": "complete" if all(row["status"] == "eligible_complete" for row in panels) else "partial",
        "fixture_only": fixture, "mode_id": "material_mode", "path_id": "Path_A",
        "current_design_id": owner["current_design_id"], "snapshot_id": owner["snapshot_id"],
        "semantic_observation_sha256": snapshot.get("semantic_observation_sha256"),
        "capture_pin": copy.deepcopy(pin), "owner_response_pin": {"bytes": len(owner_raw),
            "sha256": hashlib.sha256(owner_raw).hexdigest()}, "document": copy.deepcopy(observation.get("document")),
        "wall": copy.deepcopy(observation.get("wall")), "state_after": copy.deepcopy(observation.get("state_after")),
        "native_bindings": native_bindings, "panels": panels, "view_order": list(ROLES),
        "palette": list(PALETTE), "grey": GREY, "unit": "kgCO2eq", "study_period_years": "50",
        "B_freeze_changed": False, "partial_sum_performed": False, "Module_D_netted": False,
        "effects": {"Store_called": False, "ENV_called": False, "ECO_called": False,
            "Host_called": False, "LLM_called": False, "formal_search_enabled": False}}
    packet["projection_sha256"] = hashlib.sha256(canonical(packet)).hexdigest()
    return packet


def project_current_design(*, capture_raw, owner_raw):
    return _project(capture_raw, owner_raw, False)


def project_current_design_fixture(*, capture_raw, owner_raw):
    return _project(capture_raw, owner_raw, True)
