"""Additional ECO persistence transport on the existing original-owner server.

Reads serve published bytes. A closed save command is queued for the sole owner
thread; this HTTP layer never opens a Store or accepts scientific result bytes.
"""
from __future__ import annotations

from concurrent.futures import Future, TimeoutError
import hashlib
import json
import queue
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .http import FreezeHttpServer, canonical, validate_start_command


READ_SCHEMA = "mas-original-store-eco-result-read/1.0"
SAVE_SCHEMA = "mas-original-store-eco-save-command/1.0"
READ_ROUTE = "/eco-result.json"
SAVE_ROUTE = "/eco-result/save"


def validate_save_command(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError("ECO_SAVE_DUPLICATE_COMMAND_FIELD")
            value[key] = item
        return value

    value = json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("ECO_SAVE_FINITE_JSON_REQUIRED")))
    if (type(value) is not dict or set(value) != {
            "schema_version", "request_id", "freeze_id", "project_context_id", "result_sha256"}
            or value["schema_version"] != SAVE_SCHEMA
            or type(value["request_id"]) is not str
            or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", value["request_id"])
            or any(type(value[key]) is not str or not re.fullmatch(r"[a-f0-9]{64}", value[key])
                   for key in ("freeze_id", "result_sha256"))
            or type(value["project_context_id"]) is not str
            or not re.fullmatch(r"project-context-sha256:[a-f0-9]{64}", value["project_context_id"])):
        raise ValueError("ECO_SAVE_CLOSED_EXACT_IDENTITY_COMMAND_REQUIRED")
    return value


class PersistenceFreezeHttpServer(FreezeHttpServer):
    def __init__(self, port=44929):
        super().__init__(port)
        self.eco_commands = queue.Queue(maxsize=16)
        self._eco_raw = canonical({"schema_version": READ_SCHEMA, "status": "unavailable",
            "reason": "ORIGINAL_OWNER_ECO_PERSISTENCE_NOT_READY", "original_result_raw_utf8": None,
            "effects": {"read_only": True, "request_triggers_owner_read": False,
                        "ECO_called": False, "ENV_called": False, "Host_called": False}})
        self._eco_status = 503

    def publish_eco(self, raw, status=200):
        if (type(raw) is not bytes or status not in (200, 503)
                or json.loads(raw).get("schema_version") != READ_SCHEMA):
            raise ValueError("ECO_PERSISTENCE_EXACT_READ_BYTES_REQUIRED")
        with self._lock:
            self._eco_raw, self._eco_status = raw, status

    def eco_snapshot(self):
        with self._lock:
            return self._eco_status, self._eco_raw

    def respond_extension(self, handler):
        if handler.path not in (READ_ROUTE, SAVE_ROUTE):
            return False
        if handler.path == READ_ROUTE and handler.command in ("GET", "HEAD"):
            handler.reply(*self.eco_snapshot())
            return True
        if handler.path != SAVE_ROUTE or handler.command != "POST":
            handler.reply(405, canonical({"status": "unavailable", "detail": "ECO_PERSISTENCE_METHOD_NOT_ALLOWED"}))
            return True
        try:
            length = handler.headers.get("Content-Length", "")
            if (handler.headers.get("Transfer-Encoding") is not None or not length.isdigit()
                    or not 1 <= int(length) <= 2048
                    or handler.headers.get("Content-Type", "").split(";")[0].strip() != "application/json"):
                raise ValueError("BOUNDED_JSON_ECO_SAVE_COMMAND_REQUIRED")
            raw = handler.rfile.read(int(length))
            if len(raw) != int(length):
                raise ValueError("COMPLETE_ECO_SAVE_COMMAND_REQUIRED")
            command = validate_save_command(raw)
        except (ValueError, UnicodeError) as error:
            handler.reply(422, canonical({"status": "unavailable", "detail": str(error)}))
            return True
        future = Future()
        try:
            self.eco_commands.put_nowait((command, future))
        except queue.Full:
            handler.reply(503, canonical({"status": "unavailable", "detail": "ECO_SAVE_OWNER_QUEUE_BUSY"}))
            return True
        try:
            status, response = future.result(timeout=45)
        except TimeoutError:
            status, response = 202, canonical({"status": "pending", "request_id": command["request_id"],
                "detail": "ECO_SAVE_IN_FLIGHT_RETRY_SAME_REQUEST_ID"})
        handler.reply(status, response)
        return True

    # Retained original HTTP start implementation; only the explicit extension
    # dispatch and its Allow header differ. Original http.py remains unchanged.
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
                        ("/current-freeze.json", "/current-env-reuse-request.json", READ_ROUTE) else "POST")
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
                if source.respond_extension(self):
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

