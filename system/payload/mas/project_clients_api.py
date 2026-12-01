"""HTTP/SSE facade for the original supervisor's project-use connections.

The API owns only its relay sockets. Its lifespan never constructs a Store or
starts a supervisor. Lost sockets retain the same token through supervisor grace.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import re
import threading
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request as HttpRequest

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

from standalone_core import NoRedirect, SCHEMA, canonical, document, loopback_http_opener, no_reparse
from project_clients import SCHEMA as CLIENT_SCHEMA, checked_binding, checked_observation

_TOKEN = re.compile(r"[0-9a-f]{32}\Z")
_PATHS = {"/project-clients/binding", "/project-clients/attach", "/project-clients/detach", "/project-clients/host-update", "/project-clients/native-action", "/project-clients/native-outcome"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def validate_model_notice(value, command, binding):
    fields = {'schema_version', 'binding', 'supervisor_session_id', 'source_client_id',
              'notification_revision', 'native_document_unique_id', 'native_revision',
              'change_kind', 'accepted_model_ref_at_change', 'capture_required', 'automatic_analysis'}
    require(type(value) is dict and set(value) == fields
            and value['schema_version'] == 'mas-native-model-change-notification/1.0'
            and value['supervisor_session_id'] == command['supervisor_session_id']
            and checked_binding(value['binding']) == binding
            and type(value['source_client_id']) is str and _TOKEN.fullmatch(value['source_client_id'])
            and type(value['notification_revision']) is int and 0 < value['notification_revision'] <= 9007199254740991
            and type(value['native_revision']) is int and 0 <= value['native_revision'] <= 9007199254740991
            and type(value['native_document_unique_id']) is str and 0 < len(value['native_document_unique_id']) <= 200
            and type(value['capture_required']) is bool and value['automatic_analysis'] is False
            and ((value['change_kind'] in ('committed', 'undo', 'redo', 'document_switch') and value['capture_required'])
                 or value['change_kind'] == 'capture_covered' and not value['capture_required']),
            'PROJECT_CLIENT_NATIVE_NOTICE_IDENTITY_MISMATCH')
    ref = value['accepted_model_ref_at_change']
    keys = ('project_id', 'assessment_session_id') if 'assessment_session_id' in binding else ('project_id', 'mode_id', 'mode_session_id')
    require(type(ref) is dict and set(ref) == {'preparation_id', 'scope', 'input_sha256'}
            and type(ref['preparation_id']) is str and bool(ref['preparation_id'])
            and type(ref['input_sha256']) is str and re.fullmatch(r'[0-9a-f]{64}', ref['input_sha256'])
            and type(ref['scope']) is dict and all(ref['scope'].get(key) == binding[key] for key in keys)
            and ref['scope'].get('native_document_unique_id') == value['native_document_unique_id'],
            'PROJECT_CLIENT_NATIVE_NOTICE_ACCEPTED_REFERENCE_MISMATCH')


class SupervisorClientsTransport:
    def __init__(self, control_root):
        self.root = Path(control_root)
        self.closing = threading.Event()
        self.streams = {}

    def record(self):
        value = document(no_reparse(self.root / "control.json").read_bytes())
        require(value.get("schema_version") == SCHEMA and type(value.get("port")) is int
                and 1 <= value["port"] <= 65535 and type(value.get("pid")) is int and value["pid"] > 0
                and type(value.get("session_id")) is str and _TOKEN.fullmatch(value["session_id"])
                and type(value.get("token")) is str and re.fullmatch(r"[0-9a-f]{64}", value["token"]),
                "PROJECT_CLIENT_ORIGINAL_CONTROL_RECORD_REQUIRED")
        return value

    def json(self, path, command=None):
        route = path.split("?",1)[0]
        require(route in _PATHS and (route == "/project-clients/native-action"
                or (command is None) == (route == "/project-clients/binding")),
                "PROJECT_CLIENT_FIXED_SUPERVISOR_ROUTE_REQUIRED")
        record = self.record()
        require(command is None or route == "/project-clients/native-action" or command.get("supervisor_session_id") == record["session_id"],
                "PROJECT_CLIENT_ORIGINAL_SUPERVISOR_CHANGED")
        raw = None if command is None else canonical(command)
        command_limit = 524288 if route == "/project-clients/native-outcome" else 65536 if route == "/project-clients/native-action" else 4096
        require(raw is None or len(raw) <= command_limit, "PROJECT_CLIENT_BOUNDED_COMMAND_REQUIRED")
        request = HttpRequest(f"http://127.0.0.1:{record['port']}{path}", data=raw,
            method="GET" if raw is None else "POST", headers={"Content-Type": "application/json",
            "Accept": "application/json", "X-MAS-Supervisor-Token": record["token"]})
        try:
            response = loopback_http_opener(NoRedirect()).open(request, timeout=5)
        except HTTPError as error:
            response = error
        with response:
            limit = 524288 if route == "/project-clients/native-action" else 16384
            payload = response.read(limit + 1)
            require(len(payload) <= limit and response.headers.get_content_type() == "application/json",
                    "PROJECT_CLIENT_BOUNDED_SUPERVISOR_RESPONSE_REQUIRED")
            value = document(payload)
            require(type(value) is dict, "PROJECT_CLIENT_SUPERVISOR_OBJECT_REQUIRED")
            if 200 <= response.code < 300:
                require(value.get("supervisor_session_id") == record["session_id"],
                        "PROJECT_CLIENT_SUPERVISOR_RESPONSE_IDENTITY_MISMATCH")
            return response.code, value

    async def observations(self, command):
        tokens, _cursors = checked_observation(command)
        record = self.record()
        require(not self.closing.is_set() and command["supervisor_session_id"] == record["session_id"],
                "PROJECT_CLIENT_ORIGINAL_SUPERVISOR_CHANGED_OR_API_CLOSING")
        status, current = await asyncio.to_thread(self.json, '/project-clients/binding')
        require(status == 200 and current.get('status') == 'available'
                and current.get('schema_version') == CLIENT_SCHEMA
                and current.get('supervisor_session_id') == command['supervisor_session_id'],
                'PROJECT_CLIENT_ORIGINAL_OBSERVATION_BINDING_MISMATCH')
        binding = checked_binding(current.get('binding'))
        writer = None
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", record["port"], limit=65600), timeout=5)
            self.streams[writer] = asyncio.get_running_loop()
            route = "/project-clients/observe?" + urlencode(command)
            headers = (f"GET {route} HTTP/1.1\r\nHost: 127.0.0.1:{record['port']}\r\n"
                       f"X-MAS-Supervisor-Token: {record['token']}\r\n"
                       "Accept: text/event-stream\r\nConnection: close\r\n\r\n")
            writer.write(headers.encode("ascii"))
            await writer.drain()
            head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=5)
            require(len(head) <= 8192 and head.split(b"\r\n", 1)[0].split(b" ")[1] == b"200"
                    and b"content-type: text/event-stream" in head.lower(),
                    "PROJECT_CLIENT_ORIGINAL_OBSERVATION_REFUSED")
            event, data_seen, observing = None, False, False
            frame, frame_bytes = [], 0
            while not self.closing.is_set():
                line = await asyncio.wait_for(reader.readline(), timeout=15)
                if not line:
                    require(not frame, 'PROJECT_CLIENT_INCOMPLETE_OBSERVATION_FRAME')
                    break
                require(len(line) <= (65544 if event == b'native_action' else 16392 if event in (b'model_changed', b'progress') and line.startswith(b'data: ') else 4096),
                        "PROJECT_CLIENT_BOUNDED_OBSERVATION_REQUIRED")
                if line.startswith(b'event: '):
                    require(event is None and line.rstrip(b'\r\n') in (b'event: model_changed', b'event: progress', b'event: display_history', b'event: native_action', b'event: shutdown', b'event: refused'),
                            'PROJECT_CLIENT_OBSERVATION_EVENT_REQUIRED')
                    event = line[7:].strip()
                if line.startswith(b"data: "):
                    require(not data_seen, 'PROJECT_CLIENT_SINGLE_OBSERVATION_DATA_REQUIRED')
                    data_seen = True
                    value = document(line[6:])
                    if event == b'progress':
                        require(observing and value.get('schema_version') == 'mas-project-progress-notification/1.0'
                                and value.get('supervisor_session_id') == command['supervisor_session_id']
                                and checked_binding(value.get('binding')) == binding
                                and type(value.get('notification_revision')) is int and 0 <= value['notification_revision'] <= 9007199254740991
                                and type(value.get('owner_pid')) is int and value['owner_pid'] > 0
                                and type(value.get('owner_session_id')) is str and _TOKEN.fullmatch(value['owner_session_id'])
                                and value.get('starts_calculation') is False,
                                'PROJECT_CLIENT_PROGRESS_IDENTITY_MISMATCH')
                    elif event == b'display_history':
                        require(observing and set(value) == {'binding','supervisor_session_id','revision'}
                                and value['supervisor_session_id'] == command['supervisor_session_id']
                                and checked_binding(value['binding']) == binding
                                and isinstance(value['revision'], str) and re.fullmatch('[a-f0-9]{64}',value['revision']),
                                'PROJECT_CLIENT_DISPLAY_HISTORY_IDENTITY_MISMATCH')
                    elif event == b'native_action':
                        require(observing and value.get('schema_version') == 'mas-native-desktop-action/1.0'
                                and value.get('connection_id') == tokens['connection_id']
                                and value.get('supervisor_session_id') == tokens['supervisor_session_id'],
                                'PROJECT_CLIENT_NATIVE_COMMAND_IDENTITY_MISMATCH')
                    elif event == b'model_changed':
                        require(observing and len(line[6:].rstrip(b'\r\n')) <= 16384,
                                'PROJECT_CLIENT_NATIVE_NOTICE_OBSERVATION_REQUIRED')
                        validate_model_notice(value, command, binding)
                    elif event == b'shutdown':
                        require(observing and value == {'status': 'original_session_ended'},
                                'PROJECT_CLIENT_ORIGINAL_SHUTDOWN_REQUIRED')
                    elif event == b'refused':
                        require(observing and value == {'status': 'original_observation_refused'},
                                'PROJECT_CLIENT_ORIGINAL_REFUSAL_REQUIRED')
                    else:
                        require(type(value) is dict and value.get('schema_version') == CLIENT_SCHEMA
                                and value.get('status') == 'observing'
                                and all(value.get(key) == expected for key, expected in tokens.items()),
                                "PROJECT_CLIENT_OBSERVATION_IDENTITY_MISMATCH")
                        observing = True
                frame.append(line)
                frame_bytes += len(line)
                require(frame_bytes <= (65600 if event == b'native_action' else 16448), 'PROJECT_CLIENT_BOUNDED_OBSERVATION_FRAME_REQUIRED')
                if line in (b'\n', b'\r\n'):
                    require(event is None or data_seen, 'PROJECT_CLIENT_OBSERVATION_DATA_REQUIRED')
                    # Never expose a header until its complete event is checked.
                    yield b''.join(frame)
                    frame, frame_bytes = [], 0
                    event, data_seen = None, False
        finally:
            if writer is not None:
                self.streams.pop(writer, None)
                writer.close()
                try:
                    await writer.wait_closed()
                except OSError:
                    pass

    def request_close(self):
        """Called from the original API stdin shutdown bridge before uvicorn waits."""
        self.closing.set()
        for writer, loop in list(self.streams.items()):
            try:
                loop.call_soon_threadsafe(writer.close)
            except RuntimeError:
                pass

    async def close(self):
        self.request_close()
        writers = list(self.streams)
        if writers:
            await asyncio.gather(*(writer.wait_closed() for writer in writers), return_exceptions=True)


def install_project_client_routes(app, *, control_root=None, transport=None):
    require(not any(getattr(route, "path", "").startswith("/api/project-clients") for route in app.router.routes),
            "PROJECT_CLIENT_API_ALREADY_INSTALLED")
    transport = transport or SupervisorClientsTransport(control_root or
        Path(__file__).resolve().parents[1] / "standalone_r1/runtime")
    app.state.project_clients_transport = transport
    original_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(current):
        try:
            async with original_lifespan(current) as state:
                yield state
        finally:
            await transport.close()

    app.router.lifespan_context = lifespan

    def local(request):
        require(request.url.hostname == "127.0.0.1" and request.headers.get("origin") in
                (None, "http://127.0.0.1:43808", "http://127.0.0.1:44919"),
                "PROJECT_CLIENT_EXACT_LOCAL_ORIGIN_REQUIRED")

    async def json_request(request, route):
        try:
            local(request)
            if request.query_params:
                pairs = list(request.query_params.multi_items())
                require(route == "/project-clients/native-action" and request.method == "GET"
                        and len(pairs) == 2 and set(dict(pairs)) == {'connection_id','command_id'}
                        and all(_TOKEN.fullmatch(value) for _,value in pairs), "NATIVE_ACTION_EXACT_QUERY_REQUIRED")
                route += "?" + urlencode(pairs)
            command = None
            if request.method == "POST":
                require(request.headers.get("content-type", "").split(";")[0] == "application/json",
                        "PROJECT_CLIENT_JSON_REQUIRED")
                raw = bytearray()
                command_limit = 524288 if route.endswith("/native-outcome") else 65536 if route.endswith("/native-action") else 4096
                async for chunk in request.stream():
                    require(len(raw) + len(chunk) <= command_limit, "PROJECT_CLIENT_BOUNDED_COMMAND_REQUIRED")
                    raw.extend(chunk)
                command = document(bytes(raw))
                require(type(command) is dict, "PROJECT_CLIENT_COMMAND_OBJECT_REQUIRED")
            status, value = await asyncio.to_thread(transport.json, route, command)
            return JSONResponse(value, status_code=status, headers={"Cache-Control": "no-store"})
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        except (OSError, RuntimeError):
            return JSONResponse({"status": "unavailable", "reason": "PROJECT_CLIENT_ORIGINAL_SUPERVISOR_UNAVAILABLE",
                "supervisor_started": False, "work_cancelled": False}, status_code=503)

    @app.get("/api/project-clients/binding")
    async def binding(request: Request):
        return await json_request(request, "/project-clients/binding")

    @app.post("/api/project-clients/attach")
    async def attach(request: Request):
        return await json_request(request, "/project-clients/attach")

    @app.post("/api/project-clients/detach")
    async def detach(request: Request):
        return await json_request(request, "/project-clients/detach")

    @app.post("/api/project-clients/host-update")
    async def host_update(request: Request):
        return await json_request(request, "/project-clients/host-update")

    @app.get("/api/project-clients/native-action")
    @app.post("/api/project-clients/native-action")
    async def native_action(request: Request):
        return await json_request(request, "/project-clients/native-action")

    @app.post("/api/project-clients/native-outcome")
    async def native_outcome(request: Request):
        return await json_request(request, "/project-clients/native-outcome")

    @app.get("/api/project-clients/observe")
    async def observe(request: Request):
        try:
            local(request)
            pairs = list(request.query_params.multi_items())
            command = dict(pairs)
            require(len(pairs) == len(command),
                    "PROJECT_CLIENT_EXACT_OBSERVATION_QUERY_REQUIRED")
            checked_observation(command)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

        async def relay():
            try:
                async for line in transport.observations(command):
                    yield line
            except ValueError:
                yield b'event: refused\ndata: {"status":"original_observation_refused"}\n\n'
            except (OSError, RuntimeError):
                if not transport.closing.is_set():
                    yield b"event: unavailable\ndata: {\"status\":\"observation_unavailable\"}\n\n"
            if transport.closing.is_set():
                yield b'event: shutdown\ndata: {"status":"original_session_ended"}\n\n'

        return StreamingResponse(relay(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    app.openapi_schema = None
    return app
