"""Memory-only diagnostics published by the existing owner CLI lifecycle.

HTTP requests never call observe, construct a Store, or open a report. This
transport does not confer read admission or scientific execution qualification.
"""
import json
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


SCHEMA = "mas-owner-live-status/1.0"
MAX_BYTES = 262144
REPORT_FIELDS = (
    "role", "consuming_path", "status", "reason", "exception_type", "reference",
    "result_bytes", "result_sha256", "original_result_bytes_equal", "value_lexeme",
    "unit", "read_admission", "ENV_called", "preparation_created", "job_created",
    "result_sealed",
)


class LiveStatusError(RuntimeError):
    """Typed, local status-transport failure; independent owner work may continue."""


def _project_observation(observation):
    if type(observation) is not dict:
        raise LiveStatusError("LIVE_STATUS_OBSERVATION_DICT_REQUIRED")
    projected = {key: observation[key] for key in (
        "operation", "observation_sequence", "observation_clock", "status", "reason",
        "exception_type", "original_Store_owner_startup_requested", "effects",
        "connection_observations", "owner_close_returned", "owner_close_unknown",
        "input_descriptors_closed", "close_error",
    ) if key in observation}
    projected["tools"] = []
    owner_read = None
    for result in observation.get("results", []):
        if type(result) is not dict:
            raise LiveStatusError("LIVE_STATUS_TOOL_DICT_REQUIRED")
        projected["tools"].append({key: result[key] for key in
            ("tool", "status", "reason", "exception_type") if key in result})
        if result.get("tool") != "owner-read":
            continue
        if owner_read is not None:
            raise LiveStatusError("LIVE_STATUS_DUPLICATE_OWNER_READ")
        owner_read = {key: result[key] for key in
            ("status", "reason", "exception_type") if key in result}
        output = result.get("output")
        if type(output) is dict:
            owner_read.update({key: output[key] for key in (
                "operation", "owner_class", "entry_class", "scope_source_sha256",
                "project_scope_raw_sha256", "scope_encoding", "effects", "source_selection",
                "scientific_execution_qualification_created",
            ) if key in output})
            reports = output.get("reports", [])
            if type(reports) is not list or len(reports) > 8:
                raise LiveStatusError("LIVE_STATUS_AT_MOST_EIGHT_READS_REQUIRED")
            owner_read["reports"] = []
            for report in reports:
                if type(report) is not dict:
                    raise LiveStatusError("LIVE_STATUS_REPORT_DICT_REQUIRED")
                owner_read["reports"].append({key: report[key] for key in REPORT_FIELDS if key in report})
        else:
            owner_read["reports"] = []
    projected["owner_read"] = owner_read
    return projected


class LiveStatusServer:
    def __init__(self, port):
        if type(port) is not int or not 1 <= port <= 65535:
            raise LiveStatusError("LIVE_STATUS_VALID_TCP_PORT_REQUIRED")
        self.port = port
        self._lock = threading.Lock()
        self._server = None
        self._thread = None
        self._revision = 0
        self._session = uuid.uuid4().hex
        self._raw = self._encode("not_observed", None)

    def _encode(self, state, observation, reason=None):
        packet = {
            "schema_version": SCHEMA, "diagnostic_only": True,
            "session_id": self._session, "revision": self._revision,
            "state": state, "reason": reason, "observation": observation,
            "request_triggers_owner_read": False, "whole_process_read_only": False,
            "scientific_execution": False, "formal_search_enabled": False,
        }
        raw = json.dumps(packet, ensure_ascii=False, allow_nan=False,
                         separators=(",", ":")).encode("utf-8")
        if len(raw) > MAX_BYTES:
            raise LiveStatusError("LIVE_STATUS_SUMMARY_TOO_LARGE")
        return raw

    def snapshot(self):
        """Return immutable published bytes; never access an owner or a file."""
        with self._lock:
            return self._raw

    def publish(self, observation):
        with self._lock:
            self._revision += 1
            try:
                projected = _project_observation(observation)
                operation = projected.get("operation")
                state = {"existing_original_owner_start": "owner_started",
                         "existing_original_owner_close": "owner_closed"}.get(operation, "observed")
                self._raw = self._encode(state, projected)
            except Exception as error:
                # A failed publish must not leave successful old reads as current.
                reason = str(error) if isinstance(error, LiveStatusError) else "LIVE_STATUS_SUMMARY_INVALID"
                self._raw = self._encode("unavailable", None, reason)
                raise LiveStatusError(reason) from error

    def start(self):
        if self._server is not None:
            raise LiveStatusError("LIVE_STATUS_ALREADY_STARTED")
        source = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *_):
                pass

            def _respond(self):
                expected = "127.0.0.1:" + str(source.port)
                if (self.headers.get("Host") != expected or
                    (self.headers.get("Origin") is not None and
                     self.headers.get("Origin") != "http://" + expected)):
                    status, raw = 403, b""
                elif self.command not in ("GET", "HEAD"):
                    status, raw = 405, b""
                elif self.path != "/status.json":
                    status, raw = 404, b""
                else:
                    status, raw = 200, source.snapshot()
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Security-Policy", "default-src 'none'")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Connection", "close")
                if status == 405:
                    self.send_header("Allow", "GET, HEAD")
                self.end_headers()
                self.close_connection = True
                if self.command != "HEAD" and raw:
                    self.wfile.write(raw)

            do_GET = do_HEAD = do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = _respond

        server = None
        try:
            server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
            server.daemon_threads = True
            thread = threading.Thread(target=server.serve_forever, name="mas-owner-status", daemon=True)
            thread.start()
            self._server, self._thread = server, thread
        except Exception as error:
            if server is not None:
                server.server_close()
            raise LiveStatusError("LIVE_STATUS_BIND_OR_START_UNAVAILABLE") from error

    def close(self):
        server, thread = self._server, self._thread
        self._server = self._thread = None
        if server is not None:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
            if thread.is_alive():
                raise LiveStatusError("LIVE_STATUS_THREAD_CLOSE_UNAVAILABLE")
