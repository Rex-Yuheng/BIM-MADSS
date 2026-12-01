"""Fixed loopback transport; HTTP threads only queue closed owner commands.

GET/HEAD copy published bytes. Only the serial original-owner loop drains the
queue. Creating this object does not bind a socket or construct a Store.
"""
from __future__ import annotations

from concurrent.futures import Future
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import queue
import re
import threading

from .inputs import NO_EFFECTS, canonical, document, need

OWNER_PORT = 54949
ROUTES = {"/current-design/capture": "capture", "/current-design/execute": "execute",
          "/current-design/freeze": "freeze"}
READ_ROUTE = "/current-design.json"
MAX_CAPTURE_BYTES = 64 * 1024 * 1024


def validate_command(operation, raw):
    need(operation in ("execute", "freeze"), "CLOSED_CURRENT_DESIGN_OPERATION_REQUIRED")
    command = document(raw)
    expected = "expected_preparation_sha256" if operation == "execute" else "expected_current_design_result_sha256"
    need(type(command) is dict and set(command) == {"request_id", expected}, "CLOSED_CURRENT_DESIGN_COMMAND_FIELDS")
    need(type(command["request_id"]) is str and re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", command["request_id"]),
         "CLOSED_CURRENT_DESIGN_REQUEST_ID_REQUIRED")
    need(type(command[expected]) is str and re.fullmatch(r"[0-9a-f]{64}", command[expected]),
         "EXACT_CURRENT_DESIGN_EXPECTED_HASH_REQUIRED")
    return command


def unavailable(reason, *, attempted=False, request_id=None):
    return canonical({"schema_version": "mas-current-design-read-transport/0.1-source", "status": "unavailable",
        "reason": reason, "request_id": request_id, "capture_raw_utf8": None, "owner_raw_utf8": None,
        "capture_pin": None, "owner_pin": None, "preparation": None,
        "effects": {**NO_EFFECTS, "ENV_called": None if attempted else False,
            "Store_called": None if attempted else False, "Store_written": None if attempted else False}})


class CurrentDesignHttpServer:
    def __init__(self):
        self.port = OWNER_PORT
        self.commands = queue.Queue(maxsize=16)
        self._lock, self._server, self._thread = threading.Lock(), None, None
        self._status, self._raw = 503, unavailable("CURRENT_DESIGN_NOT_OBSERVED")

    def publish(self, raw, status=200):
        need(type(raw) is bytes and type(document(raw)) is dict, "CURRENT_DESIGN_PUBLISHED_JSON_BYTES_REQUIRED")
        with self._lock:
            self._status, self._raw = status, raw

    def snapshot(self):
        with self._lock:
            return self._status, self._raw

    def respond(self, handler):
        """Actual route handler, also exercised without opening fixture sockets."""
        expected_host = "127.0.0.1:" + str(OWNER_PORT)
        origin = handler.headers.get("Origin")
        if handler.headers.get("Host") != expected_host or origin not in (
                None, "http://" + expected_host, "http://127.0.0.1:44919", "http://127.0.0.1:43808"):
            handler.reply(403, unavailable("EXACT_CURRENT_DESIGN_LOCAL_ORIGIN_REQUIRED"))
            return
        if handler.path == READ_ROUTE:
            handler.reply(*self.snapshot()) if handler.command in ("GET", "HEAD") else handler.reply(
                405, unavailable("CURRENT_DESIGN_METHOD_NOT_ALLOWED"))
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
        future = Future()
        try:
            self.commands.put_nowait((operation, payload, future))
        except queue.Full:
            handler.reply(503, unavailable("CURRENT_DESIGN_OWNER_QUEUE_BUSY"))
            return
        try:
            response = future.result(timeout=45)
        except TimeoutError:
            response = 202, canonical({"schema_version": "mas-current-design-read-transport/0.1-source",
                "status": "pending", "request_id": payload.get("request_id") if type(payload) is dict else None,
                "reason": "CURRENT_DESIGN_IN_FLIGHT_RETRY_SAME_IDENTITY"})
        handler.reply(*response)

    def start(self):
        need(self._server is None, "CURRENT_DESIGN_HTTP_ALREADY_STARTED")
        source = self
        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_):
                pass

            def reply(self, status, raw):
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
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
        server.publish(canonical(service.read_transport()))
    except Exception as error:
        reason = str(error)
        code = 409 if any(word in reason for word in ("CHANGED", "CONFLICT", "MISMATCH", "DRIFT")) else 503 if any(
            word in reason for word in ("UNAVAILABLE", "NOT_BOUND", "NOT_REGISTERED")) else 422
        response = code, unavailable(reason, attempted=attempted,
            request_id=payload.get("request_id") if type(payload) is dict else None)
    if not future.cancelled():
        future.set_result(response)
    return True
