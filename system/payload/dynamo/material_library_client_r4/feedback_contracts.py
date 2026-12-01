"""Pure joins for one fresh native observation and its fixed-owner HTTP read.

No calculation, model access, source selection, Store or network occurs here.
The scientific owner's normal admission remains authoritative.
"""
import copy
from decimal import Decimal
import hashlib
import json
import math
import re

ROLES = ("COMPONENT", "CORE", "EXTF", "INSL", "INTF")
PALETTE = ("#8fbd51", "#f2e529", "#c95750")
GREY = "#8a8a8a"
CAPTURE = "mas-bound-wall-native-capture/1.0-source"
PREPARATION = "mas-new-model-current-design-preparation/0.1-source"
TRANSPORT = "mas-current-design-read-transport/0.1-source"
DISPLAY = "mas-current-design-five-view-display/0.1-source"


class FeedbackError(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise FeedbackError(reason)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def pin(raw):
    need(type(raw) is bytes and bool(raw), "FEEDBACK_ORIGINAL_BYTES_REQUIRED")
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def document(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "FEEDBACK_DUPLICATE_JSON_KEY")
            result[key] = value
        return result
    def nonfinite(_):
        raise FeedbackError("FEEDBACK_NONFINITE_JSON")
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=nonfinite)
    need(type(value) is dict, "FEEDBACK_JSON_OBJECT_REQUIRED")
    return value


def same_pin(reference, raw):
    return type(reference) is dict and all(reference.get(key) == value for key, value in pin(raw).items())


def capture_body(raw, *, fixture=False):
    capture = document(raw)
    need(capture.get("schema_version") == CAPTURE and capture.get("status") == "OBSERVED_NOT_ADMITTED", "FEEDBACK_BOUND_NATIVE_CAPTURE_REQUIRED")
    # The real engineering capture has no top-level fixture marker. Its absence
    # is not a supplied qualification boolean. Fixtures are explicitly marked.
    need(capture.get("fixture_only", False) is fixture, "FEEDBACK_FIXTURE_CAPTURE_REFUSED")
    observation = capture["observation"]
    payload = hashlib.sha256(canonical(observation)).hexdigest()
    snapshot = capture["snapshot_identity"]
    semantic = copy.deepcopy(observation)
    semantic.pop("observed_at_utc", None)
    need(snapshot.get("observation_payload_sha256") == payload and
         snapshot.get("snapshot_id") == "bound-wall-observation-sha256:" + payload and
         snapshot.get("semantic_observation_sha256") == hashlib.sha256(canonical(semantic)).hexdigest(), "FEEDBACK_CAPTURE_OBSERVATION_HASH_DRIFT")
    need(observation["state_before"] == observation["state_after"], "FEEDBACK_CAPTURE_CHANGED_DURING_READ")
    need(observation["state_before"].get("wall_kind") == "Basic" and
         observation["state_before"].get("is_modifiable") is False, "FEEDBACK_BOUND_BASIC_WALL_WITHOUT_OPEN_TRANSACTION_REQUIRED")
    need(len(observation["slot_bindings"]) == 4 and {row["role"] for row in observation["slot_bindings"]} == set(ROLES[1:]), "FEEDBACK_FOUR_NATIVE_BINDINGS_REQUIRED")
    return capture


def validate_original(raw, *, material_contracts, content, expected_source_refs, fixture=False):
    capture = capture_body(raw, fixture=fixture)
    engineering = capture["engineering_plan"]
    plan = material_contracts.build_plan(content, {key: engineering[key] for key in ("target", "design")}, fixture=fixture)
    need(plan == engineering and capture.get("binding_plan_sha256") == material_contracts.digest(plan), "FEEDBACK_ENGINEERING_PLAN_OR_FORMAL_CONTENT_DRIFT")
    actual = capture.get("source_refs")
    need(type(actual) is list and len(actual) == len(expected_source_refs) and
         {canonical(item) for item in actual} == {canonical(item) for item in expected_source_refs}, "FEEDBACK_FIXED_CAPTURE_SOURCE_VECTOR_REQUIRED")
    replay = material_contracts.assemble_capture(capture["observation"], plan, actual)
    need(replay["snapshot_identity"] == capture["snapshot_identity"], "FEEDBACK_ORIGINAL_CAPTURE_REPLAY_DRIFT")
    return capture, plan


def _selection(prepared, capture):
    rows = prepared.get("selected_slots")
    need(type(rows) is list and len(rows) == 4 and {row.get("role") for row in rows} == set(ROLES[1:]), "FEEDBACK_PREPARATION_EXACT_SELECTION_REQUIRED")
    for slot in capture["observation"]["slot_bindings"]:
        selected = [row for row in rows if row.get("role") == slot["role"]]
        need(len(selected) == 1 and selected[0].get("slot_instance_id") == slot["current_slot_instance_id"] and
             selected[0].get("native_material_unique_id") == slot["material"]["unique_id"], "FEEDBACK_PREPARATION_NATIVE_SLOT_MISMATCH")


def preparation(value, fresh_raw, *, fixture=False):
    if value.get("schema_version") == TRANSPORT:
        need(same_pin(value.get("capture_pin"), fresh_raw) and value.get("capture_raw_utf8") == fresh_raw.decode("utf-8"), "FEEDBACK_PREPARED_ORIGINAL_CAPTURE_PIN_MISMATCH")
        value = value.get("preparation")
    need(type(value) is dict and value.get("schema_version") == PREPARATION, "FEEDBACK_PREPARATION_SCHEMA_REQUIRED")
    need(value.get("fixture_only", False) is fixture, "FEEDBACK_FIXTURE_PREPARATION_REFUSED")
    capture = capture_body(fresh_raw, fixture=fixture)
    need(same_pin(value.get("capture_pin"), fresh_raw) and value.get("snapshot_id") == capture["snapshot_identity"]["snapshot_id"], "FEEDBACK_PREPARATION_CAPTURE_OR_SNAPSHOT_MISMATCH")
    need(type(value.get("preparation_sha256")) is str and re.fullmatch(r"[a-f0-9]{64}", value["preparation_sha256"]), "FEEDBACK_EXACT_PREPARATION_HASH_REQUIRED")
    need(type(value.get("current_design_id")) is str and bool(value["current_design_id"]) and bool(value.get("project_context_id")), "FEEDBACK_PREPARATION_DESIGN_AND_CONTEXT_REQUIRED")
    scope = value.get("owner_scope", {})
    need(scope.get("mode_id") == "material_mode" and scope.get("path_id") == "Path_A", "FEEDBACK_MATERIAL_MODE_PATH_A_REQUIRED")
    _selection(value, capture)
    return value


def owner_transport(value, fresh_raw, prepared, request_id, *, fixture=False):
    need(value.get("schema_version") == TRANSPORT, "FEEDBACK_OWNER_TRANSPORT_SCHEMA_REQUIRED")
    need(same_pin(value.get("capture_pin"), fresh_raw) and value.get("capture_raw_utf8") == fresh_raw.decode("utf-8"), "FEEDBACK_EXECUTED_CAPTURE_ORIGINAL_BYTES_MISMATCH")
    replay = preparation(value, fresh_raw, fixture=fixture)
    need(replay == prepared, "FEEDBACK_EXECUTED_PREPARATION_CHANGED")
    text = value.get("owner_raw_utf8")
    need(type(text) is str, "FEEDBACK_ORIGINAL_OWNER_RETURN_REQUIRED")
    raw = text.encode("utf-8")
    need(same_pin(value.get("owner_pin"), raw), "FEEDBACK_OWNER_RETURN_ORIGINAL_PIN_MISMATCH")
    owner = document(raw)
    _owner_identity(owner, fresh_raw, prepared, request_id, fixture=fixture)
    return owner, raw


def _owner_identity(owner, fresh_raw, prepared, request_id, *, fixture):
    need(owner.get("schema_version") == "mas-current-design-owner-return/0.1-source" and
         owner.get("fixture_only", False) is fixture and owner.get("operation") == "calculate_current_design", "FEEDBACK_OWNER_RETURN_SCHEMA_OR_OPERATION")
    need(owner.get("mode_id") == "material_mode" and owner.get("path_id") == "Path_A", "FEEDBACK_OWNER_MODE_OR_PATH_MISMATCH")
    need(owner.get("request_id") == request_id and owner.get("preparation_sha256") == prepared["preparation_sha256"] and
         owner.get("current_design_id") == prepared["current_design_id"] and owner.get("snapshot_id") == prepared["snapshot_id"] and
         same_pin(owner.get("capture_pin"), fresh_raw), "FEEDBACK_OWNER_RETURN_REQUEST_OR_INPUT_MISMATCH")
    need(owner.get("Path_B_started", False) is False and owner.get("old_B_freeze_unchanged", True) is True, "FEEDBACK_UNEXPECTED_PATH_B_EFFECT")
    _selection(owner, capture_body(fresh_raw, fixture=fixture))


def owner_from_read(value, fresh_raw, prepared, request_id, *, fixture=False):
    """GET exposes the parsed owner plus its exact original byte pin.

    The owning service writes canonical(report), without a trailing LF. We
    accept a reconstruction only when those bytes match its returned exact
    byte count and SHA. This does not create a result or owner qualification.
    """
    need(type(value) is dict and same_pin(value.get("capture_pin"), fresh_raw) and
         value.get("capture_raw_utf8") == fresh_raw.decode("utf-8"), "FEEDBACK_READ_CAPTURE_ORIGINAL_BYTES_MISMATCH")
    replay = preparation(value.get("preparation", {}), fresh_raw, fixture=fixture)
    need(replay == prepared, "FEEDBACK_READ_PREPARATION_CHANGED")
    owner = value.get("current_design")
    need(type(owner) is dict, "FEEDBACK_READ_ORIGINAL_OWNER_RETURN_REQUIRED")
    raw = canonical(owner)
    need(same_pin(value.get("owner_pin"), raw), "FEEDBACK_READ_OWNER_CANONICAL_BYTES_PIN_MISMATCH")
    _owner_identity(owner, fresh_raw, prepared, request_id, fixture=fixture)
    return owner, raw


def _number(value):
    need(type(value) is str and re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?", value), "FEEDBACK_NUMERIC_LEXEME_REQUIRED")
    number = Decimal(value)
    need(number.is_finite(), "FEEDBACK_NONFINITE_NUMERIC_LEXEME")
    return number


def validate_display(display, fresh_raw, prepared, owner_raw, colour_map, *, fixture=False):
    capture = capture_body(fresh_raw, fixture=fixture)
    observation, snapshot = capture["observation"], capture["snapshot_identity"]
    need(type(display) is dict and display.get("schema_version") == DISPLAY and display.get("fixture_only", False) is fixture, "FEEDBACK_DISPLAY_SCHEMA_OR_FIXTURE_REQUIRED")
    need(display.get("mode_id") == "material_mode" and display.get("path_id") == "Path_A" and
         display.get("current_design_id") == prepared["current_design_id"] and display.get("snapshot_id") == snapshot["snapshot_id"] and
         display.get("semantic_observation_sha256") == snapshot["semantic_observation_sha256"] and
         same_pin(display.get("capture_pin"), fresh_raw) and same_pin(display.get("owner_response_pin"), owner_raw), "FEEDBACK_DISPLAY_CURRENT_INPUT_OR_OWNER_PIN_MISMATCH")
    need(display.get("document", {}).get("unique_id") == observation["document"]["unique_id"] and
         display.get("wall", {}).get("unique_id") == observation["wall"]["unique_id"] and display.get("state_after") == observation["state_after"], "FEEDBACK_DISPLAY_DOCUMENT_WALL_OR_NATIVE_STATE_MISMATCH")
    unsigned = {key: value for key, value in display.items() if key != "projection_sha256"}
    need(display.get("projection_sha256") == hashlib.sha256(canonical(unsigned)).hexdigest(), "FEEDBACK_DISPLAY_PROJECTION_HASH_MISMATCH")
    need(display.get("view_order") == list(ROLES) and display.get("palette") == list(PALETTE) and display.get("grey") == GREY and
         display.get("B_freeze_changed") is False and display.get("partial_sum_performed") is False and display.get("Module_D_netted") is False, "FEEDBACK_DISPLAY_VIEW_OR_METHOD_BOUNDARY_MISMATCH")
    rows = display.get("panels")
    need(type(rows) is list and tuple(row.get("role") for row in rows) == ROLES, "FEEDBACK_FIVE_DISPLAY_PANELS_REQUIRED")
    for row in rows:
        source = observation["whole_wall_geometry" if row["role"] == "COMPONENT" else "exterior_preview_geometry"]
        expected = source.get("triangles", []) if source.get("status") == "available" else []
        need(row.get("triangles") == expected, "FEEDBACK_DISPLAY_NATIVE_GEOMETRY_CHANGED")
        for triangle in expected:
            points = triangle.get("points_native_lexemes")
            need(type(points) is list and len(points) == 3 and all(type(point) is list and len(point) == 3 for point in points), "FEEDBACK_NATIVE_TRIANGLE_SHAPE")
            need(all(math.isfinite(float(_number(value))) for point in points for value in point), "FEEDBACK_NATIVE_TRIANGLE_NONFINITE")
        if row.get("status") == "current_value_only":
            # The owning dimension projection retained a qualified current V,
            # while its full dimension-eligible candidate package is unavailable.
            # This grants neither endpoints nor a range/colour/percentage.
            dimension=display.get("material_dimension_identity")
            need(type(dimension) is dict and dimension.get("schema_version")=="mas-current-design-material-dimension-identity/0.1-source"
                 and dimension.get("result_binding_current") is True,
                 "FEEDBACK_CURRENT_VALUE_DIMENSION_IDENTITY_REQUIRED")
            slots=dimension.get("slots")
            need(type(slots) is list and len(slots)==4 and {slot.get("role") for slot in slots}==set(ROLES[1:]),
                 "FEEDBACK_CURRENT_VALUE_DIMENSION_SLOTS_REQUIRED")
            dependent=slots if row["role"]=="COMPONENT" else [slot for slot in slots if slot.get("role")==row["role"]]
            need(bool(dependent) and all(slot.get("status")=="match" and slot.get("dimension_eligible") is True
                 and slot.get("result_binding_current") is True for slot in dependent),
                 "FEEDBACK_CURRENT_VALUE_DIMENSION_OR_RESULT_NOT_CURRENT")
            if row["role"]=="COMPONENT":
                need(dimension.get("current_component_dimension_eligible") is True,
                     "FEEDBACK_CURRENT_VALUE_COMPONENT_DIMENSION_NOT_ELIGIBLE")
            bounds=row.get("candidate_dimension_bounds")
            need(type(bounds) is dict and bounds.get("status")=="unavailable"
                 and bounds.get("reason")=="COMPLETE_DIMENSION_ELIGIBLE_CANDIDATE_PACKAGE_REQUIRED"
                 and bounds.get("exclusions")==dimension.get("candidate_exclusions_by_role",{}).get(row["role"],[])
                 and dimension.get("candidate_bound_status_by_role",{}).get(row["role"])=="unavailable",
                 "FEEDBACK_CURRENT_VALUE_MUST_NOT_GRANT_CANDIDATE_BOUNDS")
            need(row.get("unit")=="kgCO2eq" and str(row.get("study_period_years"))=="50"
                 and row.get("value_lexeme")==row.get("V") and row.get("V") is not None,
                 "FEEDBACK_CURRENT_VALUE_UNIT_OR_HORIZON")
            _number(row["V"])
            need(row.get("color")==GREY and all(row.get(key) is None for key in ("L","H","range","marker")),
                 "FEEDBACK_CURRENT_VALUE_MUST_CLEAR_BOUNDS_MARKER_COLOR")
            refs=row.get("result_references")
            need(type(refs) is dict and bool(refs.get("current")),
                 "FEEDBACK_CURRENT_VALUE_ORIGINAL_RESULT_REFERENCE_REQUIRED")
        elif row.get("status") == "eligible_complete":
            need(row.get("unit") == "kgCO2eq" and str(row.get("study_period_years")) == "50" and row.get("value_lexeme") == row.get("V"), "FEEDBACK_DISPLAY_VALUE_UNIT_OR_HORIZON")
            values = [_number(row.get(key)) for key in ("V", "L", "H")]
            need(values[1] <= values[0] <= values[2], "FEEDBACK_DISPLAY_OWNER_RANGE_INVALID")
            mapped = colour_map(value=row["V"], low=row["L"], high=row["H"])
            need(row.get("color") == mapped["color"], "FEEDBACK_DISPLAY_OWNER_COLOR_MISMATCH")
            domain, marker = row.get("range"), row.get("marker")
            need(type(domain) is dict and all(domain.get(key) == row[value] for key, value in (("low_lexeme", "L"), ("high_lexeme", "H"), ("value_lexeme", "V"))) and
                 domain.get("rounded_before_mapping") is False and domain.get("clamped") is False, "FEEDBACK_DISPLAY_EXACT_RANGE_REQUIRED")
            need(type(marker) is dict and marker.get("shape") == "solid_triangle" and marker.get("position_ratio") == mapped["position_ratio"], "FEEDBACK_DISPLAY_EXACT_TRIANGLE_RATIO_REQUIRED")
            if values[1] == values[2]:
                need(marker.get("layout_anchor") == "degenerate_point_center" and marker["position_ratio"] is None and row["color"] == GREY, "FEEDBACK_EQUAL_RANGE_CENTRE_POINT_REQUIRED")
            refs = row.get("result_references")
            need(type(refs) is dict and all(refs.get(key) for key in ("current", "lower", "upper")), "FEEDBACK_CURRENT_AND_ENDPOINT_REFS_REQUIRED")
        else:
            need(row.get("color") == GREY and all(row.get(key) is None for key in ("V", "L", "H", "value_lexeme", "range", "marker")), "FEEDBACK_UNAVAILABLE_MUST_CLEAR_OLD_VALUES")
    return display


def validate_read(value, fresh_raw, prepared, owner, owner_raw, colour_map, *, fixture=False):
    need(type(value) is dict and same_pin(value.get("capture_pin"), fresh_raw) and value.get("capture_raw_utf8") == fresh_raw.decode("utf-8") and
         same_pin(value.get("owner_pin"), owner_raw) and value.get("current_design") == owner, "FEEDBACK_READ_IS_NOT_SAME_EXECUTED_DESIGN")
    replay = preparation(value.get("preparation", {}), fresh_raw, fixture=fixture)
    need(replay == prepared, "FEEDBACK_READ_PREPARATION_CHANGED")
    return validate_display(value.get("display"), fresh_raw, prepared, owner_raw, colour_map, fixture=fixture)


def unavailable_display(fresh_raw, reason, prepared=None, *, fixture=False):
    capture = capture_body(fresh_raw, fixture=fixture)
    observation = capture["observation"]
    rows = []
    for role in ROLES:
        name = "whole_wall_geometry" if role == "COMPONENT" else "exterior_preview_geometry"
        source = observation.get(name, {})
        rows.append({"role": role, "status": "unavailable", "V": None, "L": None, "H": None,
            "value_lexeme": None, "color": GREY, "range": None, "marker": None, "result_references": None,
            "unit": "kgCO2eq", "study_period_years": "50", "reasons": [reason],
            "triangles": copy.deepcopy(source.get("triangles", [])) if source.get("status") == "available" else [],
            "geometry": {"status": source.get("status", "unavailable"), "scope": "whole_wall_native_boundary" if role == "COMPONENT" else "same_wall_exterior_surface_preview_copy_not_layer_solid"}})
    result = {"schema_version": DISPLAY, "status": "unavailable", "fixture_only": fixture,
        "presentation_only_unavailable_state": True, "reason": reason, "mode_id": "material_mode", "path_id": "Path_A",
        "current_design_id": prepared.get("current_design_id") if prepared else None,
        "snapshot_id": capture["snapshot_identity"]["snapshot_id"], "semantic_observation_sha256": capture["snapshot_identity"]["semantic_observation_sha256"],
        "capture_pin": pin(fresh_raw), "document": copy.deepcopy(observation["document"]), "wall": copy.deepcopy(observation["wall"]),
        "panels": rows, "view_order": list(ROLES), "palette": list(PALETTE), "grey": GREY,
        "old_geometry_reused": False, "old_result_reused": False, "partial_sum_performed": False, "B_freeze_changed": False}
    return result


def reason(value, fallback):
    if type(value) is not dict:
        return fallback
    for key in ("reason", "detail", "error"):
        if type(value.get(key)) is str and value[key]:
            return value[key]
    for state in value.get("member_states") or []:
        if type(state) is dict:
            for key in ("reason", "detail", "error"):
                if type(state.get(key)) is str and state[key]:
                    return state[key]
    return fallback
