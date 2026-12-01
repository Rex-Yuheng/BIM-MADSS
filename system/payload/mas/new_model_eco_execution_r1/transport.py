"""Two ECO routes on the original 54949 listener and same serial queue.

GET/HEAD copy cache bytes. POST validates only the four closed identity fields,
then queues; no HTTP thread reads a Store, release or owner, or runs fee math.
"""
from concurrent.futures import Future
import queue
import re
from urllib.parse import parse_qs, urlsplit

from new_model_multiwall_r1.transport import CurrentDesignHttpServer as OriginalServer, OWNER_PORT
from .inputs import canonical, document, need
from .owner import _unavailable, validate_command

READ_ROUTE = "/current-design/eco.json"
EXECUTE_ROUTE = "/current-design/eco/execute"


def unavailable(wall, reason):
    value = _unavailable(wall, reason)
    value["read_effects"] = {"read_only": True, "request_triggers_owner_read": False,
        "ECO_called": False, "ENV_called": False, "Store_called": False, "Store_written": False,
        "Host_called": False, "LLM_called": False, "Start_B_started": False}
    return canonical(value)


class CurrentDesignECOHttpServer(OriginalServer):
    def __init__(self):
        super().__init__()
        self._eco_cache = {}

    def publish_collection(self, raw):
        value = document(raw)
        # Original validation retains the independent three-wall cache grammar.
        super().publish_collection(raw)
        cached = {}
        for row in value["walls"]:
            wall, eco = row["wall_unique_id"], row.get("ECO")
            if eco is None:
                cached[wall] = 503, unavailable(wall, "CURRENT_DESIGN_ECO_NEW_USE_NOT_BOUND")
            else:
                need(eco.get("wall_unique_id") == wall, "CURRENT_DESIGN_ECO_CACHE_NATIVE_WALL_MISMATCH")
                cached[wall] = (200 if eco.get("original_eco_result_pin") is not None else 503, canonical(eco))
        with self._lock:
            self._eco_cache = cached

    def eco_snapshot(self, wall=None):
        with self._lock:
            wall = self._default_wall if wall is None else wall
            return self._eco_cache.get(wall, (503, unavailable(wall, "CURRENT_DESIGN_ECO_NOT_EXECUTED")))

    def respond(self, handler):
        parsed = urlsplit(handler.path)
        if parsed.path not in (READ_ROUTE, EXECUTE_ROUTE):
            return super().respond(handler)
        expected_host = "127.0.0.1:" + str(OWNER_PORT)
        if handler.headers.get("Host") != expected_host or handler.headers.get("Origin") not in (
                None, "http://" + expected_host, "http://127.0.0.1:44919", "http://127.0.0.1:43808"):
            handler.reply(403, unavailable(None, "EXACT_CURRENT_DESIGN_LOCAL_ORIGIN_REQUIRED"))
            return
        if parsed.path == READ_ROUTE:
            if handler.command not in ("GET", "HEAD"):
                handler.reply(405, unavailable(None, "CURRENT_DESIGN_ECO_METHOD_NOT_ALLOWED"))
                return
            try:
                params = parse_qs(parsed.query, keep_blank_values=True, strict_parsing=True)
                need(not parsed.fragment and (not params or set(params) == {"wall_unique_id"} and
                     len(params["wall_unique_id"]) == 1 and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", params["wall_unique_id"][0])),
                     "CURRENT_DESIGN_ECO_CLOSED_READ_QUERY_REQUIRED")
                handler.reply(*self.eco_snapshot(params.get("wall_unique_id", [None])[0]))
            except (ValueError, TypeError) as error:
                handler.reply(422, unavailable(None, str(error)))
            return
        if handler.path != EXECUTE_ROUTE:
            handler.reply(422, unavailable(None, "CURRENT_DESIGN_ECO_CLOSED_EXECUTE_ROUTE_REQUIRED"))
            return
        if handler.command != "POST":
            handler.reply(405, unavailable(None, "CURRENT_DESIGN_ECO_METHOD_NOT_ALLOWED"))
            return
        try:
            length = handler.headers.get("Content-Length", "")
            need(handler.headers.get("Transfer-Encoding") is None and length.isdigit() and 1 <= int(length) <= 2048,
                 "BOUNDED_CURRENT_DESIGN_ECO_COMMAND_REQUIRED")
            need(handler.headers.get("Content-Type", "").split(";")[0].strip() == "application/json", "CURRENT_DESIGN_ECO_JSON_REQUIRED")
            raw = handler.rfile.read(int(length))
            need(len(raw) == int(length), "COMPLETE_CURRENT_DESIGN_ECO_COMMAND_REQUIRED")
            command = validate_command(raw)
        except (ValueError, TypeError, KeyError) as error:
            handler.reply(422, unavailable(None, str(error)))
            return
        future = Future()
        try:
            self.commands.put_nowait(("eco_execute", command, future))
        except queue.Full:
            handler.reply(503, unavailable(command["wall_unique_id"], "CURRENT_DESIGN_ECO_OWNER_QUEUE_BUSY"))
            return
        try:
            response = future.result(timeout=45)
        except TimeoutError:
            response = 202, canonical({"schema_version": "mas-current-design-eco-owner-return/0.1-source", "status": "pending",
                "request_id": command["request_id"], "wall_unique_id": command["wall_unique_id"],
                "reason": "CURRENT_DESIGN_ECO_IN_FLIGHT_POLL_GET_WITHOUT_NEW_POST"})
        handler.reply(*response)


def drain_one_on_owner(*, server, service):
    """Same single owner's main-loop interleave, including the original routes."""
    try:
        operation, payload, future = server.commands.get_nowait()
    except queue.Empty:
        return False
    try:
        response = service.handle(operation, payload)
        server.publish_collection(canonical(service.read_collection()))
    except Exception as error:
        if operation != "eco_execute":
            from new_model_multiwall_r1.transport import unavailable as old_unavailable
            response = 422, old_unavailable(str(error), attempted=operation in ("execute", "freeze"),
                request_id=payload.get("request_id") if type(payload) is dict else None)
        else:
            reason = str(error)
            code = 409 if any(word in reason for word in ("CHANGED", "CONFLICT", "MISMATCH", "DRIFT")) else 503
            value = _unavailable(payload["wall_unique_id"], reason)
            value["eco"]["effects"].update(ECO_called=None, Store_called=None, Store_written=None)
            value["unexpected_execution_outcome_unknown"] = True
            response = code, canonical(value)
    if not future.cancelled():
        future.set_result(response)
    return True
