"""Explicit current Owner HTTP cycle with R5's qualified partial read replay.

No new Owner, Store, scientific value, partial whole sum or failure promotion.
"""
import urllib.error
import urllib.parse
import urllib.request

from .contracts import canonical, need, strict

API = "http://127.0.0.1:44919/api/current-design"
def _owner_base(value):
    parsed = urllib.parse.urlsplit(value)
    need(parsed.scheme == 'http' and parsed.hostname == '127.0.0.1'
         and parsed.username is None and parsed.password is None and not parsed.path
         and not parsed.query and not parsed.fragment and parsed.port is not None
         and 1024 <= parsed.port < 49152 and value == 'http://127.0.0.1:' + str(parsed.port),
         'CLIENT_EXACT_SELECTED_OWNER_ENDPOINT_REQUIRED')
    return value


class IndependentCaptureClient:
    """Explicit lifecycle calls; caller retains Native/Source custody throughout."""
    def __init__(self, *, owner_base):
        self.owner_base = _owner_base(owner_base)

    def request(self, operation, value):
        need(operation in ('reserve', 'submit', 'close', 'status'), 'CLIENT_CLOSED_INDEPENDENT_CAPTURE_OPERATION')
        request = urllib.request.Request(self.owner_base + '/project-lifecycle/independent-capture/' + operation,
            data=canonical(value), method='POST', headers={'Content-Type': 'application/json', 'Accept': 'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=50) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()


class ReservedWallTransport:
    def __init__(self, wall_uid, reservation, source_guard, native_guard, *, owner_base):
        self.original = SelectedWallTransport(wall_uid, owner_base=owner_base)
        self.wall_uid, self.reservation = wall_uid, reservation
        self.source_guard, self.native_guard = source_guard, native_guard
        self.client = IndependentCaptureClient(owner_base=owner_base)

    def send(self, operation, raw=None):
        if operation not in ('capture', 'execute'):
            return self.original.send(operation, raw)
        self.source_guard()
        self.native_guard()
        if operation == 'execute':
            command = strict(raw)
            need(set(command) == {'request_id', 'expected_preparation_sha256'}, 'CLIENT_CLOSED_NORMAL_EXECUTE_REQUIRED')
            raw = canonical({**command, 'wall_unique_id': self.wall_uid})
        return self.client.request('submit', {'reservation_id': self.reservation['reservation_id'],
            'operation': operation, 'raw_utf8': raw.decode('utf-8'),
            **{key: self.reservation[key] for key in ('binding', 'host_action', 'source_refs')}})

class SelectedWallTransport:
    def __init__(self, wall_uid, *, owner_base):
        self.owner_base = _owner_base(owner_base)
        self.wall_uid = wall_uid

    def send(self, operation, raw=None):
        if operation == "read":
            url, method = API + "?" + urllib.parse.urlencode({"wall_unique_id": self.wall_uid}), "GET"
        elif operation == "read_operation":
            command = strict(raw)
            need(set(command) == {"operation", "request_id"} and command["operation"] in ("execute", "freeze")
                 and type(command["request_id"]) is str and bool(command["request_id"]),
                 "CLIENT_EXACT_ORIGINAL_COMMAND_READ_REQUIRED")
            url, method = self.owner_base + "/current-design/operations/" + command["operation"] + "/" + urllib.parse.quote(command["request_id"], safe=""), "GET"
            raw = None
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



def qualified_read(value, fresh_raw, prepared, owner, owner_raw, colour_map, *, modules, fixture=False):
    # Same owning pure join and thickness/dimension/range replay as R5. The
    # published transport must equal that replay, rather than an unmasked R1.
    display = modules["applicability_projection"].project_current_read(value,
        capture_raw=fresh_raw, owner_raw=owner_raw,
        original_projection=modules["projection"].project_current_design,
        dimension_module=modules["dimension"], range_builder=modules["range_builder"]._range,
        component_builder=modules["component_ranges"].aggregate_component_display_range)
    need(display == value.get("display"), "CLIENT_PUBLISHED_QUALIFIED_DIMENSION_PROJECTION_MISMATCH")
    return modules["display_contracts"].validate_read(value, fresh_raw, prepared,
        owner, owner_raw, colour_map, fixture=fixture)


def calculate_current(capture_raw, *, modules, source_guard, native_guard, request_id, owner_base, resume=None, read_only=False, independent_reservation=None):
    capture = strict(capture_raw)
    wall_uid = capture["observation"]["wall"]["unique_id"]
    def validate(value, fresh_raw, prepared, owner, owner_raw, colour_map, *, fixture=False):
        return qualified_read(value, fresh_raw, prepared, owner, owner_raw,
            colour_map, modules=modules, fixture=fixture)
    transport = (SelectedWallTransport(wall_uid, owner_base=owner_base) if independent_reservation is None else
                 ReservedWallTransport(wall_uid, independent_reservation, source_guard, native_guard, owner_base=owner_base))
    result = modules["cycle"]._cycle(capture_raw, transport=transport,
        source_guard=source_guard, native_guard=native_guard,
        colour_map=modules["component_colour"].map_component_colour,
        request_id=request_id, fixture=False, resume=resume, read_only=read_only, read_validator=validate)
    result["wall_unique_id"] = wall_uid
    result["observed_component_scope_id"] = capture["observation"]["native_association"]["observed_component_scope_id"]
    result["published_display_join"] = "original_owner_and_R5_thickness_dimension_range_replay"
    result["partial_whole_sum_created"] = False
    return result
