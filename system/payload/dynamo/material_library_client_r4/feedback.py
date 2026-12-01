"""Validate and render existing owner results, preserving per-slot refusals."""
import copy

from .contracts import need, strict
from .applicability_projection import project_current_read


def read_accepted(transport, *, modules, source_guard, native_guard):
    C = modules["contracts"]
    need(type(transport) is dict and type(transport.get("capture_raw_utf8")) is str,
         "CLIENT_ACCEPTED_WALL_CAPTURE_BYTES_UNAVAILABLE")
    capture_raw = transport["capture_raw_utf8"].encode("utf-8")
    prepared = C.preparation(transport.get("preparation", {}), capture_raw)
    owner_text = transport.get("owner_raw_utf8")
    if type(owner_text) is str:
        raw = owner_text.encode("utf-8")
        need(C.same_pin(transport.get("owner_pin"), raw), "CLIENT_ACCEPTED_OWNER_ORIGINAL_PIN_MISMATCH")
        owner = C.document(raw)
        C._owner_identity(owner, capture_raw, prepared, owner["request_id"], fixture=False)
        need(transport.get("current_design") == owner, "CLIENT_PARSED_OWNER_AND_ORIGINAL_BYTES_DIFFER")
    else:
        owner = transport.get("current_design")
        need(type(owner) is dict, "CLIENT_ACCEPTED_WALL_OWNER_UNAVAILABLE")
        owner, raw = C.owner_from_read(transport, capture_raw, prepared, owner["request_id"])
    display = project_current_read(transport, capture_raw=capture_raw, owner_raw=raw,
        original_projection=modules["projection"].project_current_design,
        dimension_module=modules["dimension"], range_builder=modules["range_builder"]._range,
        component_builder=modules["component_ranges"].aggregate_component_display_range)
    C.validate_read({**transport, "display": display}, capture_raw, prepared, owner, raw,
        modules["component_colour"].map_component_colour)
    source_guard()
    native_guard(C.capture_body(capture_raw))
    capture = strict(capture_raw)
    owner_unavailable = transport.get("status") == "unavailable"
    return {"status": "unavailable" if owner_unavailable else display["status"],
        "presentation_status": display["status"], "reason": transport.get("reason") if owner_unavailable else None,
        "display": display, "preparation": prepared, "owner_return": owner, "owner_pin": C.pin(raw),
        "current_design_qualification": copy.deepcopy(transport.get("current_design_qualification")),
        "material_thickness_applicability": copy.deepcopy(transport.get("material_thickness_applicability")),
        "material_dimension_identity": copy.deepcopy(transport.get("material_dimension_identity")),
        "original_owner_retained_not_current_whole_qualification": owner_unavailable,
        "fixture_only": False, "wall_unique_id": capture["observation"]["wall"]["unique_id"],
        "observed_component_scope_id": capture["observation"]["native_association"]["observed_component_scope_id"],
        "trace": {"read_only_accepted_result": True, "execute_sent": False, "direct_Store_calls": 0,
            "direct_ENV_calls": 0, "direct_ECO_calls": 0, "model_writes": 0, "RVT_saved": False,
            "Path_B_requested": False, "LLM_called": False, "qualification_created": False}}


def render_results(results, *, modules):
    need(type(results) is list and 1 <= len(results) <= 3, "CLIENT_ONE_TO_THREE_DISTINCT_WALL_RESULTS_REQUIRED")
    need(len({row["wall_unique_id"] for row in results}) == len(results), "CLIENT_DUPLICATE_WALL_PREVIEW_REFUSED")
    preview, texts, data = [], [], []
    for result in results:
        rendered = modules["renderer"].render(result, modules["component_colour"].map_component_colour)
        preview.append(rendered[0])
        texts.append("Selected wall results\n" + result.get("visible_summary", rendered[1]))
        data.append({**rendered[2], "auxiliary_results": copy.deepcopy(result.get("auxiliary_results"))})
    return [preview, "\n\n".join(texts), {"schema_version": "mas-selected-wall-dynamo-comparison/0.2-source",
        "status": "existing_wall_views_rendered", "walls": data, "maximum_walls": 3,
        "selected_wall_geometry_repeated_as_other_walls": False, "model_writes": 0,
        "RVT_saved": False, "direct_Store_calls": 0, "Path_B_requested_by_render": False}]
