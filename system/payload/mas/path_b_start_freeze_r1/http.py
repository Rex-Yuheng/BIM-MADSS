"""Loopback transport; only the owner's main thread accesses its Store.

GET returns published immutable bytes. POST accepts a closed command containing
an idempotency key and an optional expected input hash, never client input paths.
"""
from concurrent.futures import Future, TimeoutError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import queue
import re
import threading

PORT = 44929
READ_SCHEMA = "mas-path-b-actual-input-freeze-read/1.0"


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def validate_start_command(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("DUPLICATE_START_COMMAND_FIELD")
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=pairs,
                       parse_constant=lambda _: (_ for _ in ()).throw(ValueError("FINITE_JSON_REQUIRED")))
    if (type(value) is not dict or not {"request_id"} <= value.keys()
            or not value.keys() <= {"request_id", "expected_input_sha256"}
            or type(value["request_id"]) is not str
            or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", value["request_id"])):
        raise ValueError("CLOSED_START_B_COMMAND_REQUIRED")
    expected = value.get("expected_input_sha256")
    if expected is not None and (type(expected) is not str or not re.fullmatch(r"[0-9a-f]{64}", expected)):
        raise ValueError("EXACT_EXPECTED_INPUT_SHA256_REQUIRED")
    return value


class FreezeHttpServer:
    def __init__(self, port=PORT):
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("VALID_FREEZE_PORT_REQUIRED")
        self.port = port
        self.commands = queue.Queue(maxsize=16)
        self._lock = threading.Lock()
        self._raw = canonical({"schema_version": READ_SCHEMA, "status": "unavailable",
            "reason": "CURRENT_START_B_NOT_SAVED", "freeze_id": None, "input_sha256": None,
            "saved_record_sha256": None, "actual_inputs": None, "result_references": [],
            "component": {"status": "unavailable", "V": None, "L": None, "H": None,
                          "value_lexeme": None, "range": None},
            "effects": {"read_only": True, "request_triggers_owner_read": False,
                        "ENV_called": False, "Host_called": False}})
        self._status = 503
        self._reuse_request = None
        self._server = self._thread = None

    def publish(self, raw, status=200):
        if type(raw) is not bytes or status not in (200, 503):
            raise ValueError("IMMUTABLE_FREEZE_HTTP_BYTES_REQUIRED")
        value = json.loads(raw)
        if value.get("schema_version") != READ_SCHEMA:
            raise ValueError("EXACT_FREEZE_READ_SCHEMA_REQUIRED")
        with self._lock:
            self._raw, self._status = raw, status

    def snapshot(self):
        with self._lock:
            return self._status, self._raw

    def publish_reuse_request(self, raw):
        if raw is not None:
            if type(raw) is not bytes or json.loads(raw).get("status") != "pending_owner_return":
                raise ValueError("PENDING_CURRENT_OWNER_REUSE_REQUEST_REQUIRED")
        with self._lock:
            self._reuse_request = raw

    def reuse_request_snapshot(self):
        with self._lock:
            raw = self._reuse_request
        return (200, raw) if raw is not None else (503, canonical({
            "status": "unavailable", "detail": "NO_SCOPED_REUSE_REQUEST_FOR_CURRENT_FREEZE"}))

    def start(self):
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
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Connection", "close")
                self.send_header("ETag", '"' + hashlib.sha256(raw).hexdigest() + '"')
                if status == 405:
                    self.send_header("Allow", "GET, HEAD" if self.path in
                        ("/current-freeze.json", "/current-env-reuse-request.json") else "POST")
                self.end_headers()
                self.close_connection = True
                if self.command != "HEAD":
                    self.wfile.write(raw)

            def respond(self):
                expected = "127.0.0.1:" + str(source.port)
                origin = self.headers.get("Origin")
                if (self.headers.get("Host") != expected or origin is not None and origin not in (
                        "http://" + expected, "http://127.0.0.1:43808", "http://127.0.0.1:44919")):
                    self.reply(403, canonical({"status": "unavailable", "detail": "EXACT_LOCAL_FREEZE_ORIGIN_REQUIRED"}))
                    return
                if self.path == "/current-freeze.json" and self.command in ("GET", "HEAD"):
                    self.reply(*source.snapshot())
                    return
                if self.path == "/current-env-reuse-request.json" and self.command in ("GET", "HEAD"):
                    self.reply(*source.reuse_request_snapshot())
                    return
                if self.path not in ("/current-freeze.json", "/current-env-reuse-request.json", "/start"):
                    self.reply(404, canonical({"status": "unavailable", "detail": "UNKNOWN_FREEZE_ROUTE"}))
                    return
                if self.path != "/start" or self.command != "POST":
                    self.reply(405, canonical({"status": "unavailable", "detail": "FREEZE_METHOD_NOT_ALLOWED"}))
                    return
                try:
                    length = self.headers.get("Content-Length", "")
                    if (self.headers.get("Transfer-Encoding") is not None
                            or not length.isdigit() or not 1 <= int(length) <= 2048):
                        raise ValueError("BOUNDED_START_COMMAND_LENGTH_REQUIRED")
                    if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                        raise ValueError("JSON_START_COMMAND_REQUIRED")
                    raw = self.rfile.read(int(length))
                    if len(raw) != int(length):
                        raise ValueError("COMPLETE_START_COMMAND_REQUIRED")
                    command = validate_start_command(raw)
                except (ValueError, UnicodeError) as error:
                    self.reply(422, canonical({"status": "unavailable", "detail": str(error)}))
                    return
                future = Future()
                try:
                    source.commands.put_nowait((command, future))
                except queue.Full:
                    self.reply(503, canonical({"status": "unavailable", "detail": "OWNER_COMMAND_QUEUE_BUSY"}))
                    return
                try:
                    status, response = future.result(timeout=45)
                except TimeoutError:
                    # The idempotency key safely identifies an in-flight command.
                    self.reply(202, canonical({"status": "pending", "request_id": command["request_id"],
                        "detail": "OWNER_COMMAND_IN_FLIGHT_RETRY_SAME_REQUEST_ID"}))
                    return
                self.reply(status, response)

            do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = respond

        server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, name="mas-freeze-http", daemon=True)
        thread.start()
        self._server, self._thread = server, thread

    def close(self):
        server, thread = self._server, self._thread
        self._server = self._thread = None
        if server is not None:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
            if thread.is_alive():
                raise ValueError("FREEZE_HTTP_THREAD_CLOSE_UNAVAILABLE")
