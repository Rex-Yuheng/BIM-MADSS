"""Parameterize the existing pinned Path A joins/renderer by actual wall UID.

HTTP remains the normal 44919 entry. This module is a presentation/client
consumer and creates no owner, Store, result, range or scientific admission.
"""
import copy
import urllib.error
import urllib.parse
import urllib.request

from .contracts import canonical, digest, need, strict

API = "http://127.0.0.1:44919/api/current-design"


class SelectedWallTransport:
    def __init__(self, wall_uid):
        self.wall_uid = wall_uid

    def send(self, operation, raw=None):
        if operation == "read":
            url, method = API + "?" + urllib.parse.urlencode({"wall_unique_id": self.wall_uid}), "GET"
        elif operation in ("capture", "execute"):
            url, method = API + "/" + operation, "POST"
            if operation == "execute":
                command = strict(raw)
                need(set(command) == {"request_id", "expected_preparation_sha256"}, "CLIENT_CLOSED_NORMAL_EXECUTE_REQUIRED")
                raw = canonical({**command, "wall_unique_id": self.wall_uid})
        else:
            raise ValueError("CLIENT_UNSUPPORTED_NORMAL_FEEDBACK_OPERATION")
        request = urllib.request.Request(url, data=raw, method=method,
            headers={"Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=50) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()
        except urllib.error.URLError as error:
            raise ValueError("CLIENT_NORMAL_CURRENT_DESIGN_API_UNAVAILABLE:" + str(error.reason)) from error


def calculate_current(capture_raw, *, modules, source_guard, native_guard, request_id, resume=None):
    capture = strict(capture_raw)
    wall_uid = capture["observation"]["wall"]["unique_id"]
    result = modules["cycle"]._cycle(capture_raw, transport=SelectedWallTransport(wall_uid),
        source_guard=source_guard, native_guard=native_guard,
        colour_map=modules["component_colour"].map_component_colour,
        request_id=request_id, fixture=False, resume=resume)
    if result.get("owner_return") is not None and result.get("status") not in ("unavailable", "pending"):
        owner_raw = modules["contracts"].canonical(result["owner_return"])
        projected = modules["projection"].project_current_design(capture_raw=capture_raw, owner_raw=owner_raw)
        need(projected == result["display"], "CLIENT_NORMAL_GET_AND_SAME_OWNER_PROJECTION_MISMATCH")
    result["wall_unique_id"] = wall_uid
    result["observed_component_scope_id"] = capture["observation"]["native_association"]["observed_component_scope_id"]
    return result


def read_accepted(transport, *, modules, source_guard, native_guard):
    C = modules["contracts"]
    need(type(transport) is dict and type(transport.get("capture_raw_utf8")) is str,
         "CLIENT_ACCEPTED_WALL_CAPTURE_BYTES_UNAVAILABLE")
    capture_raw = transport["capture_raw_utf8"].encode("utf-8")
    prepared = C.preparation(transport.get("preparation", {}), capture_raw)
    # The API exposes the exact original owner bytes as well as the parsed
    # report. Both must agree. A display JSON flag does not qualify an owner.
    owner_raw = transport.get("owner_raw_utf8")
    if type(owner_raw) is str:
        raw = owner_raw.encode("utf-8")
        need(C.same_pin(transport.get("owner_pin"), raw), "CLIENT_ACCEPTED_OWNER_ORIGINAL_PIN_MISMATCH")
        owner = C.document(raw)
        request_id = owner["request_id"]
        C._owner_identity(owner, capture_raw, prepared, request_id, fixture=False)
        need(transport.get("current_design") == owner, "CLIENT_PARSED_OWNER_AND_ORIGINAL_BYTES_DIFFER")
    else:
        owner = transport.get("current_design")
        need(type(owner) is dict, "CLIENT_ACCEPTED_WALL_OWNER_UNAVAILABLE")
        request_id = owner["request_id"]
        owner, raw = C.owner_from_read(transport, capture_raw, prepared, request_id)
    display = C.validate_read(transport, capture_raw, prepared, owner, raw,
        modules["component_colour"].map_component_colour)
    need(modules["projection"].project_current_design(capture_raw=capture_raw, owner_raw=raw) == display,
         "CLIENT_READ_AND_ORIGINAL_OWNER_PROJECTION_MISMATCH")
    source_guard()
    native_guard(C.capture_body(capture_raw))
    capture = strict(capture_raw)
    return {"status": display["status"], "display": display, "preparation": prepared,
        "owner_return": owner, "owner_pin": C.pin(raw), "fixture_only": False,
        "wall_unique_id": capture["observation"]["wall"]["unique_id"],
        "observed_component_scope_id": capture["observation"]["native_association"]["observed_component_scope_id"],
        "trace": {"read_only_accepted_result": True, "execute_sent": False, "direct_Store_calls": 0,
                  "model_writes": 0, "RVT_saved": False, "Path_B_requested": False}}


def render_results(results, *, modules):
    need(type(results) is list and 1 <= len(results) <= 3, "CLIENT_ONE_TO_THREE_DISTINCT_WALL_RESULTS_REQUIRED")
    need(len({row["wall_unique_id"] for row in results}) == len(results), "CLIENT_DUPLICATE_WALL_PREVIEW_REFUSED")
    preview, texts, data = [], [], []
    for result in results:
        rendered = modules["renderer"].render(result, modules["component_colour"].map_component_colour)
        preview.append(rendered[0])  # keep each wall's own native coordinate frame
        texts.append("Wall " + result["wall_unique_id"] + "\n" + rendered[1])
        data.append(rendered[2])
    return [preview, "\n\n".join(texts), {"schema_version": "mas-selected-wall-dynamo-comparison/1.0-source",
        "status": "accepted_wall_views_rendered", "walls": data, "maximum_walls": 3,
        "selected_wall_geometry_repeated_as_other_walls": False, "model_writes": 0,
        "RVT_saved": False, "direct_Store_calls": 0, "Path_B_requested_by_render": False}]
