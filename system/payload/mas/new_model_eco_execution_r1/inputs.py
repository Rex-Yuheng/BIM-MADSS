"""Fresh native operands and events, without prices, fee math or qualification.

The private normal caller has already replayed the genuine multiwall owner and
the separately bound ECO use. Fixture inputs never acquire those capabilities.
Material areas are joined by native material identity, never array order or V/t.
"""
from __future__ import annotations

import copy
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math

from eco_cost_execution_r7 import calculations as cost
from regional_project_context_r1 import current_scaffold_phase_weeks
from eco_functional_quantities import _validate_native_quantity

ROLES = ("CORE", "INSL", "INTF", "EXTF")
GEOMETRY_RULE = {
    "method": "native_two_point_horizontal_chord_times_captured_length_conversion_lexeme",
    "supported_geometry": "two_point_horizontal_location_with_one_rectangular_vertical_exterior_mesh",
    "height_pointer": "/observation/state_before/unconnected_height",
    "length_points_pointer": "/observation/state_before/location_curve_points",
    "area_formula": "facade_length_m_times_estimated_tower_height_m_once",
    "decimal_sqrt_precision": 100,
    "professional_scaffold_design_claim": False,
    "analytic_Curve_Length_observed": False,
}
ACCESS_RULE = {"installation": True, "replacement": True}
PHASES = ("installation", "replacement")
# Original policy provenance; phase intervals use only the prepared input below.
PHASE_WEEKS = {"installation": 4, "replacement": 2}
SERVICE_KEYS = ("access_erection", "access_dismantling", "access_rental", "whole_composite", "insulation_only")


def need(ok, code):
    if not ok:
        raise ValueError(code)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


def pin(raw):
    need(type(raw) is bytes, "CURRENT_DESIGN_ECO_ORIGINAL_BYTES_REQUIRED")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def document(raw):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            need(key not in value, "CURRENT_DESIGN_ECO_DUPLICATE_JSON_KEY")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=unique, parse_constant=lambda _: need(False, "CURRENT_DESIGN_ECO_NONFINITE_JSON"))


def _hash_preparation(prepared):
    value = copy.deepcopy(prepared)
    token = value.pop("preparation_sha256", None)
    need(token == pin(canonical(value))["sha256"], "CURRENT_DESIGN_ECO_PREPARATION_HASH_MISMATCH")


def _quantities(capture, prepared):
    """Replay the actual native MaterialQuantity/slot/selected-member join."""
    obs = capture["observation"]
    need(obs["document"] == prepared["native_binding"]["document"] and
         obs["wall"] == prepared["native_binding"]["wall"] and
         obs["wall_type"] == prepared["native_binding"]["wall_type"], "CURRENT_DESIGN_ECO_NATIVE_SCOPE_DRIFT")
    bindings = obs["slot_bindings"]
    items = obs["nonpaint_material_quantities"]
    need(items.get("status") == "available" and len(bindings) == 4 and
         {row["role"] for row in bindings} == set(ROLES), "CURRENT_DESIGN_ECO_FOUR_NATIVE_SLOTS_REQUIRED")
    selected = {row["role"]: row for row in prepared["selected_slots"]}
    need(set(selected) == set(ROLES), "CURRENT_DESIGN_ECO_FOUR_SELECTED_SLOTS_REQUIRED")
    rows, seen = {}, set()
    for binding in bindings:
        role, material = binding["role"], binding["material"]
        slot = selected[role]
        need(all(slot.get(key) == binding.get(key) for key in
                 ("material", "library_identity", "release_binding", "current_slot_instance_id", "native_layer_index", "native_layer_id")) and
             slot["member_record_id"] == binding["library_identity"]["permanent_object_id"],
             "CURRENT_DESIGN_ECO_SELECTED_NATIVE_BINDING_CHANGED:" + role)
        matches = [(i, row) for i, row in enumerate(items["items"])
                   if row["material"]["unique_id"] == material["unique_id"]]
        need(len(matches) == 1 and material["unique_id"] not in seen,
             "CURRENT_DESIGN_ECO_EXACT_NATIVE_MATERIAL_QUANTITY_REQUIRED:" + role)
        index, item = matches[0]
        need(item.get("paint") is False and item.get("grain") == "wall_material_aggregate" and
             item.get("native_layer_indices") == [binding["native_layer_index"]] and
             all(item["material"][key] == material[key] for key in ("element_id", "unique_id", "version_guid")),
             "CURRENT_DESIGN_ECO_NONPAINT_NATIVE_JOIN_REQUIRED:" + role)
        layer = obs["compound_structure"]["layers"][binding["native_layer_index"]]
        need(layer["native_layer_id"] == binding["native_layer_id"] and
             all(layer["material"][key] == material[key] for key in ("element_id", "unique_id", "version_guid")),
             "CURRENT_DESIGN_ECO_LAYER_MATERIAL_DRIFT:" + role)
        for field, unit in (("area", "m2"), ("volume", "m3")):
            _validate_native_quantity(item[field], unit)
            need(Fraction(item[field]["si"]["lexeme"]) >= 0, "CURRENT_DESIGN_ECO_NEGATIVE_NATIVE_QUANTITY")
        _validate_native_quantity(layer["width"], "m")
        expected = {"area_m2_lexeme": item["area"]["si"]["lexeme"],
                    "volume_m3_lexeme": item["volume"]["si"]["lexeme"],
                    "thickness_m_lexeme": layer["width"]["si"]["lexeme"]}
        need(slot["project_quantity"] == expected, "CURRENT_DESIGN_ECO_PREPARED_QUANTITY_LITERAL_DRIFT:" + role)
        identity = {"document_id": obs["document"]["unique_id"], "element_id": obs["wall"]["unique_id"],
            "material_id": material["unique_id"], "material_version_guid": material["version_guid"],
            "permanent_material_id": slot["member_record_id"], "slot_instance_id": binding["current_slot_instance_id"]}
        rows[role] = {"role": role, "slot_instance_id": binding["current_slot_instance_id"],
            "member_record_id": slot["member_record_id"], "material_identity": identity,
            "native_area": copy.deepcopy(item["area"]), "native_volume": copy.deepcopy(item["volume"]),
            "native_layer_width": copy.deepcopy(layer["width"]),
            "native_layer_width_pointer": "/observation/compound_structure/layers/" + str(binding["native_layer_index"]) + "/width",
            "thickness": {"value_lexeme": layer["width"]["si"]["lexeme"], "unit": "m"},
            "area": {"value_lexeme": item["area"]["si"]["lexeme"], "unit": "m2"},
            "volume": {"value_lexeme": item["volume"]["si"]["lexeme"], "unit": "m3"},
            "native_quantity_pointer": "/observation/nonpaint_material_quantities/items/" + str(index)}
        seen.add(material["unique_id"])
    return rows


def _scaffold_dimensions(capture):
    """An explicit early quantity, not an unobserved analytic Length field."""
    obs, before, after = capture["observation"], capture["observation"]["state_before"], capture["observation"]["state_after"]
    need(before.get("wall_kind") == "Basic" and before.get("location_curve_points") == after.get("location_curve_points") and
         before.get("unconnected_height") == after.get("unconnected_height"), "SCAFFOLD_NATIVE_DIMENSIONS_NOT_STABLE_BASIC_WALL")
    points, height = before.get("location_curve_points"), before.get("unconnected_height")
    need(type(points) is list and len(points) == 2, "SCAFFOLD_TWO_POINT_NATIVE_LOCATION_GEOMETRY_REQUIRED")
    _validate_native_quantity(height, "m")
    values, factors = [], set()
    for point in points:
        row = []
        for axis in ("x", "y", "z"):
            _validate_native_quantity(point[axis], "m")
            factors.add(point[axis]["si"]["one_internal_unit_in_si"])
            row.append(Decimal.from_float(float.fromhex(point[axis]["native_binary64_hex"])))
        values.append(row)
    factors.add(height["si"]["one_internal_unit_in_si"])
    need(len(factors) == 1 and values[0][2] == values[1][2], "SCAFFOLD_HORIZONTAL_NATIVE_LOCATION_AND_ONE_CONVERSION_REQUIRED")
    mesh = obs.get("exterior_preview_geometry", {})
    need(mesh.get("status") == "available" and mesh.get("unit") == "Revit_internal_length" and
         mesh.get("api_origin") == "HostObjectUtils.GetSideFaces(Exterior).Face.Triangulate" and
         type(mesh.get("triangles")) is list and len(mesh["triangles"]) == 2,
         "SCAFFOLD_SINGLE_RECTANGULAR_EXTERIOR_MESH_REQUIRED")
    vertices = set()
    for triangle in mesh["triangles"]:
        vertices_for_triangle = triangle.get("points_native_lexemes")
        need(type(vertices_for_triangle) is list and len(vertices_for_triangle) == 3, "SCAFFOLD_NATIVE_TRIANGLE_REQUIRED")
        for vertex in vertices_for_triangle:
            need(type(vertex) is list and len(vertex) == 3 and all(type(v) is str and math.isfinite(float(v)) for v in vertex),
                 "SCAFFOLD_NATIVE_VERTEX_LEXEME_REQUIRED")
            vertices.add(tuple(Decimal(v) for v in vertex))
    xy, z = {(x, y) for x, y, _ in vertices}, {z for _, _, z in vertices}
    need(len(vertices) == 4 and len(xy) == len(z) == 2 and
         vertices == {(x, y, level) for x, y in xy for level in z},
         "SCAFFOLD_CURVED_OR_VARIABLE_HEIGHT_FACADE_NOT_SUPPORTED")
    with localcontext() as arithmetic:
        arithmetic.prec = GEOMETRY_RULE["decimal_sqrt_precision"]
        delta = [values[1][i] - values[0][i] for i in (0, 1)]
        length = (delta[0] * delta[0] + delta[1] * delta[1]).sqrt() * Decimal(next(iter(factors)))
        tower = Decimal(height["si"]["lexeme"])
        area = length * tower
    need(length > 0 and tower > 0, "SCAFFOLD_POSITIVE_NATIVE_FACADE_DIMENSIONS_REQUIRED")
    return {"facade_length_m_lexeme": format(length, "f"), "estimated_tower_height_m_lexeme": height["si"]["lexeme"],
        "area_lexeme": format(area, "f"), "unit": "m2", "rule": copy.deepcopy(GEOMETRY_RULE),
        "native_length_points": copy.deepcopy(points), "native_height": copy.deepcopy(height),
        "exterior_mesh_pointer": "/observation/exterior_preview_geometry",
        "mesh_used_for_geometry_support_only": True, "material_area_aliased_as_scaffold_area": False}


def _selected_events(prepared):
    catalog = prepared["shared_replacement_schedule"]
    need(catalog.get("study_period_years") == 50 and catalog.get("year_50_role") == "terminal_retirement_not_replacement",
         "CURRENT_DESIGN_ECO_SHARED_50_YEAR_SCHEDULE_REQUIRED")
    selected = {row["role"]: row for row in prepared["selected_slots"]}
    rows = [(i, row) for i, row in enumerate(catalog["rows"]) if row.get("is_current_member") is True]
    need(len(rows) == 4 and {row["role"] for _, row in rows} == set(ROLES), "CURRENT_DESIGN_ECO_SELECTED_SHARED_SCHEDULE_REQUIRED")
    grouped = {}
    for index, row in rows:
        role, schedule = row["role"], row["schedule"]
        need(row["member_record_id"] == selected[role]["member_record_id"] and
             row["slot_instance_id"] == selected[role]["slot_instance_id"], "CURRENT_DESIGN_ECO_SHARED_SCHEDULE_SLOT_DRIFT")
        need(schedule.get("status") == "complete" and type(schedule.get("events")) is list,
             "CURRENT_DESIGN_ECO_SHARED_SCHEDULE_UNAVAILABLE:" + role)
        for ordinal, event in enumerate(schedule["events"]):
            year = event.get("year")
            need(type(year) is int and 0 < year < 50 and type(event.get("event_id")) is str and bool(event["event_id"]),
                 "CURRENT_DESIGN_ECO_REPLACEMENT_MUST_BE_INTERIOR_SHARED_EVENT")
            grouped.setdefault(year, []).append({"role": role, "slot_instance_id": row["slot_instance_id"],
                "event_id": event["event_id"], "schedule_id": schedule["schedule_id"],
                "json_pointer": "/shared_replacement_schedule/rows/" + str(index) + "/schedule/events/" + str(ordinal)})
    return grouped


def _owned_plan(*, capture_raw, prepared, capture_ref, prepared_ref, policy_ref, service_bindings,
                demolition_member_ids, fixture=False):
    """Private operand builder; neither this packet nor fixtures are admission."""
    need(prepared.get("fixture_only") is fixture, "CURRENT_DESIGN_ECO_FIXTURE_PROMOTION_FORBIDDEN")
    need(pin(capture_raw) == prepared["capture_pin"] == {key: capture_ref[key] for key in ("bytes", "sha256")},
         "CURRENT_DESIGN_ECO_CAPTURE_HASH_MISMATCH")
    _hash_preparation(prepared)
    need(pin(canonical(prepared)) == {key: prepared_ref[key] for key in ("bytes", "sha256")},
         "CURRENT_DESIGN_ECO_PREPARED_BYTES_MISMATCH")
    capture = document(capture_raw)
    need(capture["snapshot_identity"] == prepared["snapshot_identity"] and
         capture["snapshot_identity"]["snapshot_id"] == prepared["snapshot_id"], "CURRENT_DESIGN_ECO_SNAPSHOT_DRIFT")
    need(set(service_bindings) == set(SERVICE_KEYS), "CURRENT_DESIGN_ECO_FIVE_ORIGINAL_SERVICE_BINDINGS_REQUIRED")
    context = prepared["project_context"]
    need(prepared["project_context_id"] == "project-context-sha256:" + pin(canonical(context))["sha256"],
         "CURRENT_DESIGN_ECO_PROJECT_CONTEXT_HASH_DRIFT")
    rows = _quantities(capture, prepared)
    identity = {"project_id": capture["observation"]["document"]["unique_id"], "snapshot_id": prepared["snapshot_id"],
        "scope_id": capture["observation"]["wall"]["unique_id"], "assessment_context_sha256": prepared["project_context_id"].split(":")[-1],
        # The existing fee ABI labels this assessment-scenario identity field
        # price_date_or_year. It is not original quotation metadata or a date.
        "price_date_or_year": prepared["project_context_id"]}
    refs = [copy.deepcopy(capture_ref), copy.deepcopy(prepared_ref), copy.deepcopy(policy_ref)]
    reason = {"replacement": "NEW_MODEL_REPLACEMENT_EXPENDITURE_SOURCE_NOT_BOUND"}
    scaffolding, dimensions = None, None
    try:
        phase_weeks = current_scaffold_phase_weeks(context)
        dimensions = _scaffold_dimensions(capture)
        grouped = _selected_events(prepared)
        facade = "facade:" + identity["scope_id"]
        events = []
        cases = [("installation", 0, [])] + [("replacement", year, original) for year, original in sorted(grouped.items())]
        if not grouped:
            cases.append(("replacement", 0, None))
        for phase, year, original in cases:
            required = ACCESS_RULE[phase] and original is not None
            event_id = "native-wall-access:" + hashlib.sha256(canonical({"wall": identity["scope_id"],
                "capture_sha256": capture_ref["sha256"], "phase": phase, "year": year})).hexdigest()
            event = {"phase": phase, "event_year": year, "access_required": required,
                "physical_event_id": event_id, "access_package_id": event_id + ":package", "work_zone_id": facade,
                "compatible_system_id": "original_admitted_functional_scaffold_system",
                "interval": {"basis": "phase_relative_weeks", "start_lexeme": "0", "end_lexeme": str(phase_weeks[phase])},
                "source_refs": copy.deepcopy(refs), "services": [],
                "access_decision_basis": "no_interior_event_in_complete_shared_schedule" if original is None else "explicit_bound_project_phase_access",
                "shared_schedule_event_refs": copy.deepcopy(original or [])}
            if original:
                event.update(replacement_schedule_event_id=original[0]["event_id"], replacement_schedule_ref=copy.deepcopy(prepared_ref),
                    replacement_schedule_event_pointer=original[0]["json_pointer"])
            if required:
                event["services"] = [{"profile_key": key, "operation": operation,
                    "service_line_id": event_id + ":" + key,
                    "quantity": {"value_lexeme": dimensions["area_lexeme"], "unit": "m2", "source_refs": copy.deepcopy(refs)},
                    "covered_scope_ids": [rows[role]["slot_instance_id"] for role in ROLES],
                    "charge_key": event_id + ":" + key, "source_refs": copy.deepcopy(refs)}
                    for key, operation in (("access_erection", "erection"), ("access_dismantling", "scaffold_dismantling"), ("access_rental", "rental"))]
            events.append(event)
        scaffolding = {"events": events, "source_refs": copy.deepcopy(refs)}
    except (ValueError, KeyError, TypeError, ArithmeticError) as error:
        reason["scaffolding"] = str(error) if isinstance(error, ValueError) else "CURRENT_DESIGN_ECO_FACADE_DIMENSIONS_UNAVAILABLE"
    demolition = None
    unsupported = [role for role in ROLES if rows[role]["member_record_id"] not in demolition_member_ids.get(role, [])]
    if unsupported:
        reason["whole_wall_demolition"] = "DEMOLITION_MEMBER_APPLICABILITY_NOT_BOUND:" + ",".join(unsupported)
    else:
        composite = cost.lexeme(sum((cost.decimal(rows[role]["volume"]["value_lexeme"]) for role in ("CORE", "EXTF", "INTF")), Fraction(0)))
        event_id = "native-wall-terminal:" + hashlib.sha256(canonical({"wall": identity["scope_id"], "capture": capture_ref["sha256"]})).hexdigest()
        demolition = {"source_refs": copy.deepcopy(refs), "events": [{"event_year": 50,
            "trigger": "explicit_whole_wall_demolition", "operation_id": event_id, "source_refs": copy.deepcopy(refs),
            "services": [{"profile_key": key, "operations": ["demolition", "disposal"],
                "quantity": {**quantity, "source_refs": copy.deepcopy(refs)}, "charge_key": event_id + ":" + key,
                "service_line_id": event_id + ":" + key,
                "coverage": [{"slot": role, "fraction_lexeme": "1"} for role in roles],
                "covered_scope_ids": [rows[role]["slot_instance_id"] for role in roles],
                "waste_stream_ids": [event_id + ":" + key], "source_refs": copy.deepcopy(refs)}
                for key, quantity, roles in (("whole_composite", {"value_lexeme": composite, "unit": "m3"}, ("CORE", "EXTF", "INTF")),
                    ("insulation_only", copy.deepcopy(rows["INSL"]["area"]), ("INSL",)))]}]}
    return {"context": identity, "fixture_only": fixture, "service_bindings": copy.deepcopy(service_bindings),
        "scaffolding": scaffolding, "scaffold_quantity_binding": dimensions, "whole_wall_demolition": demolition,
        "replacement": None, "installed_cost_basis": None, "installed_cost_evidence": None,
        "discount_context": None, "cost_discount_context": None, "source_refs": refs,
        "owning_scope_unavailable_reasons": reason, "native_quantity_rows": rows,
        "scope_grain": "one_selected_wall_scenario", "collection_aggregation": "independent_wall_scenarios_not_additive"}


def prepare_quantity_events_source_fixture(**arguments):
    """Shape/quantity fixture only: no price or owning result may be returned."""
    arguments["fixture"] = True
    value = _owned_plan(**arguments)
    return {"fixture_only": True, "status": "source_fixture_operands_not_project_cost", "fixture_operands": value,
        "project_result_emitted": False, "ECO_called": False, "ENV_called": False, "Store_called": False}
