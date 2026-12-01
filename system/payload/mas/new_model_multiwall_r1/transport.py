"""Fixed loopback transport; HTTP threads only queue closed owner commands.

GET/HEAD copy published bytes. Only the serial original-owner loop drains the
queue. Creating this object does not bind a socket or construct a Store.
"""
from __future__ import annotations

from concurrent.futures import Future
import copy
import hashlib
import os
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import queue
import re
import threading
from urllib.parse import urlsplit, parse_qs, unquote

from .inputs import NO_EFFECTS, canonical, document, need

from application_endpoints_r1 import current_owner_endpoint
OWNER_PORT = current_owner_endpoint()["port"]
ROUTES = {"/current-design/capture": "capture", "/current-design/execute": "execute",
          "/current-design/freeze": "freeze"}
READ_ROUTE = "/current-design.json"
COLLECTION_ROUTE = "/current-design/collection.json"
MAX_CAPTURE_BYTES = 64 * 1024 * 1024
COMMAND_READ_PREFIX = "/current-design/operations/"
COMMAND_STATUS_SCHEMA = "mas-current-design-command-status/1.0"


def validate_command(operation, raw):
    need(operation in ("execute", "freeze"), "CLOSED_CURRENT_DESIGN_OPERATION_REQUIRED")
    command = document(raw)
    expected = "expected_preparation_sha256" if operation == "execute" else "expected_current_design_result_sha256"
    need(type(command) is dict and set(command) == {"request_id", "wall_unique_id", expected}, "CLOSED_CURRENT_DESIGN_COMMAND_FIELDS")
    need(type(command["request_id"]) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", command["request_id"]),
         "CLOSED_CURRENT_DESIGN_REQUEST_ID_REQUIRED")
    need(type(command[expected]) is str and re.fullmatch(r"[0-9a-f]{64}", command[expected]),
         "EXACT_CURRENT_DESIGN_EXPECTED_HASH_REQUIRED")
    need(type(command["wall_unique_id"]) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", command["wall_unique_id"]),
         "EXACT_CURRENT_DESIGN_WALL_ID_REQUIRED")
    return command


def unavailable(reason, *, attempted=False, request_id=None):
    return canonical({"schema_version": "mas-current-design-read-transport/0.1-source", "status": "unavailable",
        "reason": reason, "request_id": request_id, "capture_raw_utf8": None, "owner_raw_utf8": None,
        "capture_pin": None, "owner_pin": None, "preparation": None,
        "effects": {**NO_EFFECTS, "ENV_called": None if attempted else False,
            "Store_called": None if attempted else False, "Store_written": None if attempted else False}})


class _CurrentDesignCommandQueue(queue.Queue):
    """The same single queue; metadata follows actual original dequeue."""
    def __init__(self, started, *, maxsize):
        super().__init__(maxsize=maxsize)
        self._started = started

    def get(self, block=True, timeout=None):
        item = super().get(block=block, timeout=timeout)
        self._started(item)
        return item


class CurrentDesignHttpServer:
    def __init__(self):
        self.port = OWNER_PORT
        self._lock, self._server, self._thread = threading.Lock(), None, None
        self._current_design_command_records = {}
        self._transport_instance_id, self._transport_process_id = uuid.uuid4().hex, os.getpid()
        self.commands = _CurrentDesignCommandQueue(self._current_design_command_started, maxsize=16)
        self._status, self._raw = 503, unavailable("CURRENT_DESIGN_NOT_OBSERVED")
        self._collection = canonical({"schema_version": "mas-current-design-collection-read/0.1-source", "status": "unavailable",
            "reason": "MULTIWALL_NOT_OBSERVED", "walls": [], "maximum_walls": 3, "effects": {**NO_EFFECTS, "read_only": True}})
        self._wall_cache, self._default_wall = {}, None

    def publish(self, raw, status=200):
        need(type(raw) is bytes and type(document(raw)) is dict, "CURRENT_DESIGN_PUBLISHED_JSON_BYTES_REQUIRED")
        with self._lock:
            self._status, self._raw = status, raw

    def publish_collection(self, raw):
        value = document(raw)
        need(value.get("schema_version") == "mas-current-design-collection-read/0.1-source"
             and value.get("maximum_walls") == 3 and type(value.get("walls")) is list
             and len(value["walls"]) <= 3, "MULTIWALL_CACHED_COLLECTION_REQUIRED")
        cached = {}
        for row in value["walls"]:
            wall = row["wall_unique_id"]
            need(wall not in cached, "MULTIWALL_DUPLICATE_CACHE_WALL")
            transport = row["transport"]
            cached[wall] = (200 if transport["status"] != "unavailable" else 503, canonical(transport))
        with self._lock:
            self._collection, self._wall_cache, self._default_wall = raw, cached, value.get("default_wall_unique_id")
            self._status, self._raw = cached.get(self._default_wall, (503, unavailable("MULTIWALL_FIRST_WALL_NOT_OBSERVED")))

    def snapshot(self, wall_unique_id=None):
        with self._lock:
            if wall_unique_id is None:
                return self._status, self._raw
            return self._wall_cache.get(wall_unique_id, (503, unavailable("MULTIWALL_REQUESTED_WALL_NOT_OBSERVED")))

    def collection_snapshot(self):
        with self._lock:
            return 200 if self._wall_cache else 503, self._collection

    def _queue_current_design_command(self, operation, command, request_raw):
        """Retain this exact original Future; no duplicate queues or workers."""
        key = operation, command["request_id"]
        command_raw = canonical(command)
        request_pin = {"bytes": len(request_raw), "sha256": hashlib.sha256(request_raw).hexdigest()}
        with self._lock:
            previous = self._current_design_command_records.get(key)
            if previous is not None:
                need(previous["command_raw"] == command_raw,
                     "CURRENT_DESIGN_COMMAND_IDEMPOTENCY_CONTENT_CONFLICT")
                return previous["future"]
            future = Future()
            view = {"operation": operation, "request_id": command["request_id"],
                "wall_unique_id": command["wall_unique_id"], "command": copy.deepcopy(command),
                "command_sha256": hashlib.sha256(command_raw).hexdigest(), "original_http_request_pin": request_pin,
                "phase": "queued", "original_http_status": None, "original_response_pin": None,
                "original_response_schema_version": None, "original_response_utf8": None, "reason": None,
                "domain_effects": {"ENV_called": None, "Store_called": None, "Store_written": None},
                "retry_authorized": False, "owner_outcome_inferred_from_http_status": False,
                "completion_persistence": "original_Future_transport_lifetime_only"}
            self._current_design_command_records[key] = {"command_raw": command_raw, "request_raw": request_raw,
                "future": future, "view": view}
            future.add_done_callback(lambda done: self._capture_current_design_completion(key, done))
            try:
                self.commands.put_nowait((operation, command, future))
            except queue.Full:
                self._current_design_command_records.pop(key)
                raise
            return future

    def _current_design_command_started(self, item):
        # All existing inherited drains dequeue this same queue. Never call an
        # Owner, parse a Source or acquire a Store from this metadata seam.
        operation, payload, future = item
        if operation not in ("execute", "freeze") or type(payload) is not dict:
            return
        with self._lock:
            record = self._current_design_command_records.get((operation, payload.get("request_id")))
            if record is not None and record["future"] is future and not future.done():
                record["view"]["phase"] = "running"

    def _capture_current_design_completion(self, key, future):
        """Original Future completion survives an already-returned HTTP202."""
        try:
            need(not future.cancelled(), "CURRENT_DESIGN_ORIGINAL_FUTURE_CANCELLED_OUTCOME_UNKNOWN")
            status, raw = future.result()
            need(type(status) is int and 100 <= status <= 599 and type(raw) is bytes,
                 "CURRENT_DESIGN_ORIGINAL_FUTURE_RESPONSE_REQUIRED")
            value = document(raw)
            need(type(value) is dict, "CURRENT_DESIGN_ORIGINAL_FUTURE_JSON_OBJECT_REQUIRED")
            completion = {"phase": "completed" if 200 <= status < 300 else "failed",
                "original_http_status": status,
                "original_response_pin": {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
                "original_response_schema_version": value.get("schema_version"),
                "original_response_utf8": raw.decode("utf-8") if not 200 <= status < 300 else None,
                "reason": value.get("reason") or value.get("detail"),
                "domain_effects": copy.deepcopy(value.get("effects")) if type(value.get("effects")) is dict else
                    {"ENV_called": None, "Store_called": None, "Store_written": None}}
        except Exception as error:
            completion = {"phase": "unknown", "reason": str(error), "original_exception_type": type(error).__name__}
        with self._lock:
            self._current_design_command_records[key]["view"].update(completion)

    def command_snapshot(self, operation, request_id):
        """Read retained transport metadata only; never drain or retry work."""
        with self._lock:
            record = self._current_design_command_records.get((operation, request_id))
            published = self._collection
            view = copy.deepcopy(record["view"]) if record is not None else {
                "operation": operation, "request_id": request_id, "phase": "unknown",
                "reason": "CURRENT_DESIGN_NO_RETAINED_COMMAND_IN_THIS_TRANSPORT_LIFETIME", "retry_authorized": False}
            if record is None and operation == "execute":
                recovered = self._published_command_snapshot(published, request_id)
                if recovered is not None:
                    view = recovered
            view.update(schema_version=COMMAND_STATUS_SCHEMA,
                status="pending" if view["phase"] in ("queued", "running") else view["phase"],
                transport_instance_id=self._transport_instance_id, transport_process_id=self._transport_process_id,
                mode_id="material_mode", path_id="Path_A",
                read_effects={**NO_EFFECTS, "read_only": True, "request_triggers_owner_read": False})
            return (200 if record is not None or view.get("recovered_from_original_owner_publication") is True else 404), canonical(view)

    def _published_command_snapshot(self, published, request_id):
        """Read the existing published cache; never call an Owner or a Store here."""
        collection = document(published)
        matches = []
        for wall in collection.get("walls", []):
            response = wall.get("transport", {})
            recovery = response.get("original_operation_recovery")
            if type(recovery) is not dict or recovery.get("request_id") != request_id:
                continue
            need(recovery.get("schema_version") == "mas-current-design-owner-publication-recovery/1.0"
                 and recovery.get("operation") == "execute"
                 and recovery.get("mode_id") == "material_mode" and recovery.get("path_id") == "Path_A",
                 "CURRENT_DESIGN_RECOVERED_COMMAND_SCOPE_REQUIRED")
            command, prepared = recovery.get("command"), response.get("preparation")
            need(type(command) is dict and validate_command("execute", canonical(command)) == command
                 and command["request_id"] == request_id and type(prepared) is dict
                 and command["wall_unique_id"] == wall.get("wall_unique_id")
                 and recovery.get("component_id") == wall.get("component_id")
                 and recovery.get("publication_ref") == wall.get("publication_ref") == response.get("publication_ref")
                 and command["expected_preparation_sha256"] == prepared.get("preparation_sha256"),
                 "CURRENT_DESIGN_RECOVERED_COMMAND_PUBLICATION_CHANGED")
            for key in ("publication_ref", "capture_ref", "prepared_ref", "owner_ref"):
                ref = recovery.get(key)
                need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}
                     and type(ref["relative_path"]) is str and bool(ref["relative_path"])
                     and not ref["relative_path"].startswith(("/", "\\")) and "\\" not in ref["relative_path"]
                     and ":" not in ref["relative_path"] and all(part not in ("", ".", "..") for part in ref["relative_path"].split("/"))
                     and type(ref["bytes"]) is int and ref["bytes"] > 0
                     and type(ref["sha256"]) is str and bool(re.fullmatch(r"[0-9a-f]{64}", ref["sha256"])),
                     "CURRENT_DESIGN_RECOVERED_EXACT_REFERENCE_REQUIRED:" + key)
            capture_raw = response.get("capture_raw_utf8")
            owner_raw = response.get("owner_raw_utf8")
            publication_raw = recovery.get("publication_raw_utf8")
            need(type(capture_raw) is str and type(owner_raw) is str and type(publication_raw) is str,
                 "CURRENT_DESIGN_RECOVERED_ORIGINAL_BYTES_REQUIRED")
            capture_raw, owner_raw, publication_raw = capture_raw.encode("utf-8"), owner_raw.encode("utf-8"), publication_raw.encode("utf-8")
            owner = document(owner_raw)
            publication = document(publication_raw)
            for key, raw in (("capture_ref", capture_raw), ("owner_ref", owner_raw), ("publication_ref", publication_raw)):
                need({name: recovery[key][name] for name in ("bytes", "sha256")} ==
                     {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
                     "CURRENT_DESIGN_RECOVERED_ORIGINAL_PIN_CHANGED:" + key)
            need(publication.get("schema_version") == "mas-current-design-component-publication/0.1-source"
                 and publication.get("fixture_only") is False and publication.get("command") == command
                 and publication.get("component_id") == recovery["component_id"]
                 and publication.get("wall_unique_id") == command["wall_unique_id"]
                 and publication.get("policy_sha256") == recovery.get("policy_sha256")
                 and all(publication.get(key) == recovery[key] for key in ("capture_ref", "prepared_ref", "owner_ref")),
                 "CURRENT_DESIGN_RECOVERED_PUBLICATION_RECORD_CHANGED")
            need(owner.get("request_id") == request_id
                 and owner.get("mode_id") == prepared.get("owner_scope", {}).get("mode_id") == "material_mode"
                 and owner.get("path_id") == prepared.get("owner_scope", {}).get("path_id") == "Path_A"
                 and owner.get("owner_scope") == prepared.get("owner_scope") == recovery.get("owner_scope")
                 and owner.get("project_context_id") == prepared.get("project_context_id") == recovery.get("project_context_id")
                 and owner.get("capture_pin") == response.get("capture_pin") ==
                     {name: recovery["capture_ref"][name] for name in ("bytes", "sha256")}
                 and response.get("owner_pin") == {name: recovery["owner_ref"][name] for name in ("bytes", "sha256")},
                 "CURRENT_DESIGN_RECOVERED_OWNER_RESULT_SCOPE_CHANGED")
            response_raw = canonical(response)
            matches.append({"operation": "execute", "request_id": request_id, "wall_unique_id": command["wall_unique_id"],
                "command": copy.deepcopy(command), "command_sha256": hashlib.sha256(canonical(command)).hexdigest(),
                "phase": "completed", "reason": None, "retry_authorized": False,
                "completion_persistence": "original_owner_accepted_immutable_publication",
                "recovered_from_original_owner_publication": True, "original_http_status": None,
                "owner_outcome_inferred_from_http_status": False,
                "recovered_response_utf8": response_raw.decode("utf-8"),
                "recovered_response_pin": {"bytes": len(response_raw), "sha256": hashlib.sha256(response_raw).hexdigest()},
                "original_publication_inputs": copy.deepcopy(recovery), "domain_effects": copy.deepcopy(owner.get("effects"))})
        need(len(matches) <= 1, "CURRENT_DESIGN_RECOVERED_COMMAND_AMBIGUOUS")
        return matches[0] if matches else None

    def respond(self, handler):
        """Actual route handler, also exercised without opening fixture sockets."""
        expected_host = "127.0.0.1:" + str(OWNER_PORT)
        origin = handler.headers.get("Origin")
        if handler.headers.get("Host") != expected_host or origin not in (
                None, "http://" + expected_host, "http://127.0.0.1:44919", "http://127.0.0.1:43808"):
            handler.reply(403, unavailable("EXACT_CURRENT_DESIGN_LOCAL_ORIGIN_REQUIRED"))
            return
        parsed = urlsplit(handler.path)
        if parsed.path.startswith(COMMAND_READ_PREFIX):
            if handler.command not in ("GET", "HEAD"):
                handler.reply(405, unavailable("CURRENT_DESIGN_METHOD_NOT_ALLOWED"))
                return
            try:
                parts = parsed.path[len(COMMAND_READ_PREFIX):].split("/")
                need(not parsed.query and not parsed.fragment and len(parts) == 2 and parts[0] in ("execute", "freeze")
                     and bool(re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", unquote(parts[1]))),
                     "CURRENT_DESIGN_EXACT_COMMAND_READ_IDENTITY_REQUIRED")
            except ValueError as error:
                handler.reply(422, unavailable(str(error)))
                return
            handler.reply(*self.command_snapshot(parts[0], unquote(parts[1])))
            return
        if parsed.path in (READ_ROUTE, COLLECTION_ROUTE):
            if handler.command not in ("GET", "HEAD"):
                handler.reply(405, unavailable("CURRENT_DESIGN_METHOD_NOT_ALLOWED"))
                return
            try:
                params = parse_qs(parsed.query, keep_blank_values=True, strict_parsing=True)
                need(not parsed.fragment and (not params or parsed.path == READ_ROUTE and
                     set(params) == {"wall_unique_id"} and len(params["wall_unique_id"]) == 1
                     and bool(re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", params["wall_unique_id"][0]))),
                     "MULTIWALL_CLOSED_READ_QUERY_REQUIRED")
            except ValueError as error:
                handler.reply(422, unavailable(str(error)))
                return
            handler.reply(*(self.collection_snapshot() if parsed.path == COLLECTION_ROUTE else
                            self.snapshot(params.get("wall_unique_id", [None])[0])))
            return
        if handler.path not in ROUTES:
            handler.reply(404, unavailable("UNKNOWN_CURRENT_DESIGN_ROUTE"))
            return
        if handler.command != "POST":
            handler.reply(405, unavailable("CURRENT_DESIGN_METHOD_NOT_ALLOWED"))
            return
        operation = ROUTES[handler.path]
        try:
            length = handler.headers.get("Content-Length", "")
            limit = MAX_CAPTURE_BYTES if operation == "capture" else 2048
            need(handler.headers.get("Transfer-Encoding") is None and length.isdigit() and 1 <= int(length) <= limit,
                 "BOUNDED_CURRENT_DESIGN_BODY_REQUIRED")
            need(handler.headers.get("Content-Type", "").split(";")[0].strip() == "application/json",
                 "CURRENT_DESIGN_JSON_REQUIRED")
            raw = handler.rfile.read(int(length))
            need(len(raw) == int(length), "COMPLETE_CURRENT_DESIGN_BODY_REQUIRED")
            if operation == "capture":
                value = document(raw)
                need(type(value) is dict and value.get("schema_version") == "mas-bound-wall-native-capture/1.0-source",
                     "ORIGINAL_CURRENT_CAPTURE_BODY_REQUIRED")
                payload = raw
            else:
                payload = validate_command(operation, raw)
        except (ValueError, TypeError, KeyError) as error:
            handler.reply(422, unavailable(str(error)))
            return
        try:
            if operation == "capture":
                # Capture has no command request_id in the existing contract.
                # Preserve its original queue/response semantics unchanged.
                future = Future()
                self.commands.put_nowait((operation, payload, future))
            else:
                future = self._queue_current_design_command(operation, payload, raw)
        except ValueError as error:
            handler.reply(409, unavailable(str(error)))
            return
        except queue.Full:
            handler.reply(503, unavailable("CURRENT_DESIGN_OWNER_QUEUE_BUSY"))
            return
        try:
            response = future.result(timeout=45)
        except TimeoutError:
            response = 202, canonical({"schema_version": "mas-current-design-read-transport/0.1-source",
                "status": "pending", "request_id": payload.get("request_id") if type(payload) is dict else None,
                "wall_unique_id": payload.get("wall_unique_id") if type(payload) is dict else None,
                "reason": "CURRENT_DESIGN_IN_FLIGHT_RETRY_SAME_IDENTITY"})
        except Exception:
            if operation == "capture":
                raise
            # An original Future exception/cancellation has no invented domain
            # outcome. Its existing record remains queryable and never requeues.
            _, packet = self.command_snapshot(operation, payload["request_id"])
            response = 503, packet
        handler.reply(*response)

    def start(self):
        need(self._server is None, "CURRENT_DESIGN_HTTP_ALREADY_STARTED")
        source = self
        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_):
                pass

            def reply(self, status, raw, *, content_encoding=None):
                self.close_connection = True
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Length", str(len(raw)))
                    if content_encoding is not None:
                        self.send_header("Content-Encoding", content_encoding)
                        self.send_header("Vary", "Accept-Encoding")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("ETag", '"' + hashlib.sha256(raw).hexdigest() + '"')
                    if status == 405:
                        self.send_header("Allow", "GET, HEAD" if self.path == READ_ROUTE else "POST")
                    self.end_headers()
                    self.close_connection = True
                    if self.command != "HEAD":
                        self.wfile.write(raw)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    # Transport ended after dispatch; the Owner result is unchanged.
                    return

            def dispatch(self):
                source.respond(self)

            do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = dispatch

        server = ThreadingHTTPServer(("127.0.0.1", OWNER_PORT), Handler)
        server.daemon_threads = True
        try:
            thread = threading.Thread(target=server.serve_forever, name="mas-current-design-http", daemon=True)
            thread.start()
            self._server, self._thread = server, thread
        except BaseException:
            server.server_close()
            raise

    def close(self):
        server, thread = self._server, self._thread
        self._server = self._thread = None
        if server is not None:
            server.shutdown()
            server.server_close()
        if thread is not None:
            thread.join(timeout=5)


def drain_one_on_owner(*, server, service):
    """One queued command, called only by the original owner's main loop."""
    try:
        operation, payload, future = server.commands.get_nowait()
    except queue.Empty:
        return False
    attempted = False
    try:
        # Service independently enforces its constructor's owner thread.
        attempted = operation in ("execute", "freeze")
        response = service.handle(operation, payload)
        server.publish_collection(canonical(service.read_collection()))
    except Exception as error:
        reason = str(error)
        code = 409 if any(word in reason for word in ("CHANGED", "CONFLICT", "MISMATCH", "DRIFT")) else 503 if any(
            word in reason for word in ("UNAVAILABLE", "NOT_BOUND", "NOT_REGISTERED")) else 422
        response = code, unavailable(reason, attempted=attempted,
            request_id=payload.get("request_id") if type(payload) is dict else None)
    if not future.cancelled():
        future.set_result(response)
    return True
