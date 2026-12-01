"""Thin browser facade on the retained Owner transport, with no solver startup."""
import asyncio
import hashlib
import re
from application_endpoints_r1 import current_owner_endpoint
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request as HttpRequest

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from eight_agent_runtime_r1.api import _NoRedirect

from .admission import need
from .service import unavailable

# 64 MiB: an NSGA-II run with ~370 usable candidates after 10 generations is ~20 MB (2026-11-29).
RESPONSE_LIMIT = 64 * 1024 * 1024


def library_operation_command(raw):
    """Only the existing retained management command, never a new execution."""
    import json
    from production_owner_bridge_r1.core import document
    from .project_library_lifecycle_r1 import GLOBAL_SCHEMAS, parse_command
    value=document(raw)
    if type(value) is dict and value.get('schema_version') == 'mas-shared-library-operation-read/1.2':
        need(set(value) == {'schema_version','command','action'} and value['action'] == 'read',
             'EXACT_ORIGINAL_LIBRARY_OPERATION_READ_REQUIRED')
        command = parse_command(json.dumps(value['command'], ensure_ascii=False, allow_nan=False).encode('utf-8'))
        need(command['schema_version'] in GLOBAL_SCHEMAS and command['action'] in ('retire','restore','set_display_name'),
             'EXACT_ORIGINAL_LIBRARY_OPERATION_READ_REQUIRED')
        return command
    need(type(value) is dict and set(value)=={'expected_owner_pid','expected_owner_session_id','operation','command','action'}
         and value['operation']=='pipeline_library_manage' and value['action'] in ('read','release')
         and type(value['expected_owner_pid']) is int and value['expected_owner_pid']>0
         and type(value['expected_owner_session_id']) is str and bool(value['expected_owner_session_id']),
         'EXACT_ORIGINAL_LIBRARY_OPERATION_READ_REQUIRED')
    return parse_command(json.dumps(value['command'],sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8'),allow_retired_history=True)


def owner_request(path, raw=None):
    from standalone_core import loopback_http_opener

    retained=path in ('/project-lifecycle/operation-read','/material-pipeline/data-packages/library/operation')
    if retained:
        library_operation_command(raw)
        from production_owner_bridge_r1.core import document
        if document(raw).get('schema_version') != 'mas-shared-library-operation-read/1.2':
            path = '/project-lifecycle/operation-read'
    need(retained or re.fullmatch(r"/(?:material-pipeline/(?:status|diagnostics/(?:prepare|save|[0-9a-f]{64})|"
                     r"grain-intakes(?:/(?:recover|[0-9a-f]{64}))?|"
                     r"library|data-packages(?:/(?:capabilities|recover|[A-Za-z0-9_-]{1,96}))?|"
                     r"lifecycle-cost/(?:capabilities|events|calculate|recover|results|operations/(?:[A-Za-z0-9_-]|%3A){1,600})|"
                     r"native-references(?:/[0-9a-f]{64})?|"
                     r"portable-preparations(?:/(?:verify-origin|release|[0-9a-f]{64}))?)|"
                     r"optimization-runs(?:/component|/external-wall-example|/mas-optimization-run%3Asha256%3A[0-9a-f]{64}(?:/report|/progress/(?:0|[1-9][0-9]{0,8})/(?:0|[1-9][0-9]{0,8}))?)?)", path),
         "MATERIAL_PIPELINE_FIXED_OWNER_ROUTE_REQUIRED")
    request = HttpRequest(current_owner_endpoint()["base_url"] + path, data=raw,
        method="POST" if raw is not None else "GET", headers={"Content-Type": "application/json"})
    try:
        response = loopback_http_opener(_NoRedirect()).open(request, timeout=50)
    except HTTPError as error:
        response = error
    with response:
        payload = response.read(RESPONSE_LIMIT + 1)
        need(len(payload) <= RESPONSE_LIMIT, "MATERIAL_PIPELINE_BOUNDED_RESPONSE_REQUIRED")
        from production_owner_bridge_r1.core import document
        return response.code, document(payload)


def install_routes(app, *, transport=owner_request):
    need(not any(getattr(route, "path", "").startswith(("/api/material-pipeline", "/api/optimization-runs"))
                 for route in app.router.routes), "MATERIAL_PIPELINE_ROUTES_ALREADY_INSTALLED")
    install_live_routes(app)  # BIM-MAS Live Link: front end -> Revit

    async def forward(request, path, *, projection=None):
        raw = None
        transport_started = False
        package_operation = (path.startswith("/material-pipeline/data-packages")
                             and path != "/material-pipeline/data-packages/capabilities")
        library_continuation=path in ('/project-lifecycle/operation-read','/material-pipeline/data-packages/library/operation')
        library_operation=path=="/material-pipeline/data-packages/library" or library_continuation
        lcc=path.startswith("/material-pipeline/lifecycle-cost/")
        lcc_operation=lcc and (request.method=="POST" or "/operations/" in path)
        selected = ({"request_id": path.rsplit("/", 1)[-1], "mode_id": None}
                    if package_operation and request.method == "GET" else None)
        try:
            need(not request.query_params, "MATERIAL_PIPELINE_CLOSED_QUERY_REQUIRED")
            if request.method == "POST":
                need(request.headers.get("origin") in (None, "http://127.0.0.1:43808", "http://127.0.0.1:44919"),
                     "MATERIAL_PIPELINE_LOCAL_ORIGIN_REQUIRED")
                need(request.headers.get("content-type", "").split(";")[0].strip() == "application/json",
                     "MATERIAL_PIPELINE_JSON_REQUIRED")
                from .user_data_packages_r1 import MAX_UPLOAD_BODY_BYTES
                limit = MAX_UPLOAD_BODY_BYTES if path == "/material-pipeline/data-packages" else 1048576
                body = bytearray()
                async for chunk in request.stream():
                    need(len(body) + len(chunk) <= limit, "MATERIAL_PIPELINE_BOUNDED_JSON_BODY_REQUIRED")
                    body.extend(chunk)
                raw = bytes(body)
                need(bool(raw), "MATERIAL_PIPELINE_BOUNDED_JSON_BODY_REQUIRED")
                from production_owner_bridge_r1.core import document
                document(raw)
            if library_operation and raw is not None:
                from .project_library_lifecycle_r1 import parse_command
                selected=library_operation_command(raw) if library_continuation else parse_command(raw)
            elif raw is not None and path.startswith("/material-pipeline/data-packages"):
                from .user_data_packages_r1 import parse_command
                selected = parse_command(raw, recover=path.endswith("/recover"))
            if lcc and raw is not None:
                from .lcc_contracts_r1 import parse_command
                selected=parse_command(raw,path.rsplit("/",1)[-1])
            elif lcc_operation:
                from urllib.parse import unquote
                selected={"request_id":unquote(path.rsplit("/",1)[-1])}
            # From this point the original Owner may have committed even if
            # response reading, decoding or rendering fails. Never infer that
            # no operation exists from a failed transport response.
            transport_started = True
            status, value = await asyncio.to_thread(transport, path, raw)
            if projection is not None and status == 200:
                value = await asyncio.to_thread(projection, value)
            return JSONResponse(value, status_code=status, headers={"Cache-Control": "no-store"})
        except ValueError as error:
            if library_operation:
                from .project_library_lifecycle_r1 import disposition,public_reason
                if selected is None and raw is not None:
                    try:
                        from production_owner_bridge_r1.core import document
                        selected=document(raw)
                    except ValueError:pass
                result=disposition(selected if type(selected) is dict else {},status="unknown" if transport_started else "rejected",
                    reason="SHARED_LIBRARY_ORIGINAL_OWNER_RESPONSE_UNKNOWN" if transport_started else public_reason(error),
                    no_operation=not transport_started)
                if not transport_started and path=="/material-pipeline/data-packages/library":
                    result['dispatch']={'schema_version':'mas-library-api-dispatch/1.0',
                        'phase':'before_owner_forward','owner_forwarded':False,
                        'route':'/api/material-pipeline/data-packages/library',
                        'original_command_sha256':result['original_command_sha256'],
                        'wire_sha256':hashlib.sha256(raw).hexdigest() if raw is not None else None}
                return JSONResponse(result,status_code=503 if transport_started else 422,headers={"Cache-Control":"no-store"})
            if package_operation and request.method=="GET":
                return JSONResponse({"schema_version":"mas-original-operation-status/1.0","status":"unknown",
                    "request_id":path.rsplit("/",1)[-1],"reason":"ORIGINAL_OWNER_RESPONSE_UNAVAILABLE",
                    "retry_authorized":False,"no_operation":False,"recovery_action":"read_original_operation"},
                    status_code=503,headers={"Cache-Control":"no-store"})
            if lcc:
                from .lcc_contracts_r1 import disposition,reason,unavailable_read
                unknown=transport_started or request.method=="GET" or path.endswith("/recover")
                value=(disposition(selected,status="unknown" if unknown else "rejected",
                    code="LCC_ORIGINAL_OWNER_RESPONSE_UNKNOWN" if unknown else reason(error),no_operation=not unknown)
                    if lcc_operation else unavailable_read(path.rsplit("/",1)[-1],"LCC_ORIGINAL_OWNER_RESPONSE_UNAVAILABLE"))
                return JSONResponse(value,status_code=503 if unknown else 422,headers={"Cache-Control":"no-store"})
            if path.startswith("/material-pipeline/data-packages"):
                from .user_data_packages_r1 import disposition, document as package_document, public_reason
                if selected is None and raw is not None:
                    try:
                        selected = package_document(raw)
                    except ValueError:
                        pass
                if transport_started or (package_operation and
                        (request.method == "GET" or path.endswith("/recover"))):
                    return JSONResponse(disposition(selected,
                        status="unknown" if package_operation else "unavailable",
                        reason="USER_DATA_PACKAGE_ORIGINAL_OWNER_RESPONSE_UNAVAILABLE",
                        recovery_available=package_operation, no_operation=not package_operation),
                        status_code=503, headers={"Cache-Control": "no-store"})
                return JSONResponse(disposition(selected, status="rejected", reason=public_reason(error), no_operation=True),
                    status_code=422, headers={"Cache-Control": "no-store"})
            raise HTTPException(422, str(error)) from error
        except OSError:
            if library_operation:
                from .project_library_lifecycle_r1 import disposition
                return JSONResponse(disposition(selected if type(selected) is dict else {},status="unknown" if transport_started else "rejected",
                    reason="SHARED_LIBRARY_ORIGINAL_OWNER_RESPONSE_UNKNOWN" if transport_started else "SHARED_LIBRARY_REQUEST_READ_UNAVAILABLE",
                    no_operation=not transport_started),status_code=503,headers={"Cache-Control":"no-store"})
            if package_operation and request.method=="GET":
                return JSONResponse({"schema_version":"mas-original-operation-status/1.0","status":"unknown",
                    "request_id":path.rsplit("/",1)[-1],"reason":"ORIGINAL_OWNER_RESPONSE_UNAVAILABLE",
                    "retry_authorized":False,"no_operation":False,"recovery_action":"read_original_operation"},
                    status_code=503,headers={"Cache-Control":"no-store"})
            if lcc:
                from .lcc_contracts_r1 import disposition,unavailable_read
                value=(disposition(selected,status="unknown",code="LCC_ORIGINAL_OWNER_RESPONSE_UNKNOWN") if lcc_operation else
                    unavailable_read(path.rsplit("/",1)[-1],"LCC_ORIGINAL_OWNER_RESPONSE_UNAVAILABLE"))
                return JSONResponse(value,status_code=503,headers={"Cache-Control":"no-store"})
            if path.startswith("/material-pipeline/data-packages"):
                from .user_data_packages_r1 import disposition
                return JSONResponse(disposition(selected,
                    status="unknown" if package_operation else "unavailable",
                    reason="USER_DATA_PACKAGE_ORIGINAL_OWNER_RESPONSE_UNAVAILABLE",
                    recovery_available=package_operation, no_operation=not package_operation),
                    status_code=503, headers={"Cache-Control": "no-store"})
            return JSONResponse(unavailable("MATERIAL_PIPELINE_ORIGINAL_OWNER_UNAVAILABLE"),
                status_code=503, headers={"Cache-Control": "no-store"})

    @app.get('/api/material-pipeline/library')
    async def library_owner(request: Request):
        return await forward(request,'/material-pipeline/library')

    @app.post('/api/material-pipeline/library')
    async def library_read(request: Request):
        return await forward(request,'/material-pipeline/library')

    @app.get("/api/material-pipeline/status")
    async def status(request: Request):
        return await forward(request, "/material-pipeline/status")

    @app.get("/api/material-pipeline/lifecycle-cost/capabilities")
    async def lcc_capabilities(request: Request):
        return await forward(request,"/material-pipeline/lifecycle-cost/capabilities")

    @app.get("/api/material-pipeline/lifecycle-cost/events")
    async def lcc_events(request: Request):
        return await forward(request,"/material-pipeline/lifecycle-cost/events")

    @app.post("/api/material-pipeline/lifecycle-cost/events")
    async def save_lcc_events(request: Request):
        return await forward(request,"/material-pipeline/lifecycle-cost/events")

    @app.post("/api/material-pipeline/lifecycle-cost/calculate")
    async def calculate_lcc(request: Request):
        return await forward(request,"/material-pipeline/lifecycle-cost/calculate")

    @app.get("/api/material-pipeline/lifecycle-cost/operations/{request_id}")
    async def lcc_operation(request: Request,request_id: str):
        from .lcc_contracts_r1 import request_id as validate_request_id
        try:validate_request_id(request_id)
        except ValueError as error:raise HTTPException(422,str(error)) from error
        return await forward(request,"/material-pipeline/lifecycle-cost/operations/"+quote(request_id,safe=""))

    @app.post("/api/material-pipeline/lifecycle-cost/recover")
    async def recover_lcc(request: Request):
        return await forward(request,"/material-pipeline/lifecycle-cost/recover")

    @app.get("/api/material-pipeline/lifecycle-cost/results")
    async def lcc_results(request: Request):
        from unified_assessment_r1.component_report import with_saved_scenarios
        return await forward(request, "/material-pipeline/lifecycle-cost/results", projection=with_saved_scenarios)

    @app.get("/api/material-pipeline/diagnostics/{input_sha256}")
    async def diagnostic(request: Request, input_sha256: str):
        if not re.fullmatch(r"[0-9a-f]{64}", input_sha256):
            raise HTTPException(422, "MATERIAL_PIPELINE_EXACT_INPUT_HASH_REQUIRED")
        return await forward(request, "/material-pipeline/diagnostics/" + input_sha256)

    @app.post("/api/material-pipeline/diagnostics/save")
    async def save(request: Request):
        return await forward(request, "/material-pipeline/diagnostics/save")

    @app.post("/api/material-pipeline/diagnostics/prepare")
    async def prepare(request: Request):
        return await forward(request, "/material-pipeline/diagnostics/prepare")

    @app.get("/api/material-pipeline/data-packages/capabilities")
    async def data_package_capabilities(request: Request):
        return await forward(request, "/material-pipeline/data-packages/capabilities")

    @app.post("/api/material-pipeline/data-packages")
    async def import_data_package(request: Request):
        return await forward(request, "/material-pipeline/data-packages")

    @app.post("/api/material-pipeline/data-packages/library")
    async def manage_project_library(request: Request):
        return await forward(request,"/material-pipeline/data-packages/library")

    @app.post("/api/material-pipeline/data-packages/library/operation")
    async def read_original_library_operation(request: Request):
        return await forward(request,"/material-pipeline/data-packages/library/operation")

    @app.post("/api/material-pipeline/data-packages/recover")
    async def recover_data_package(request: Request):
        return await forward(request, "/material-pipeline/data-packages/recover")

    @app.get("/api/material-pipeline/data-packages/{request_id}")
    async def read_data_package(request: Request, request_id: str):
        from .user_data_packages_r1 import request_id as validate_request_id
        try:
            validate_request_id(request_id)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return await forward(request, "/material-pipeline/data-packages/" + request_id)

    @app.post("/api/material-pipeline/grain-intakes")
    async def intake_grains(request: Request):
        return await forward(request, "/material-pipeline/grain-intakes")

    @app.post("/api/material-pipeline/grain-intakes/recover")
    async def recover_grains(request: Request):
        return await forward(request, "/material-pipeline/grain-intakes/recover")

    @app.get("/api/material-pipeline/grain-intakes/{command_sha256}")
    async def read_grains(request: Request, command_sha256: str):
        if not re.fullmatch(r"[0-9a-f]{64}", command_sha256):
            raise HTTPException(422, "MATERIAL_GRAIN_EXACT_COMMAND_HASH_REQUIRED")
        return await forward(request, "/material-pipeline/grain-intakes/" + command_sha256)

    @app.post("/api/material-pipeline/portable-preparations")
    async def prepare_portable(request: Request):
        return await forward(request, "/material-pipeline/portable-preparations")

    @app.post("/api/material-pipeline/native-references")
    async def evaluate_native_reference(request: Request):
        return await forward(request, "/material-pipeline/native-references")

    @app.get("/api/material-pipeline/native-references/{command_sha256}")
    async def read_native_reference(request: Request, command_sha256: str):
        if not re.fullmatch(r"[0-9a-f]{64}", command_sha256):
            raise HTTPException(422, "NATIVE_REFERENCE_EXACT_COMMAND_HASH_REQUIRED")
        return await forward(request, "/material-pipeline/native-references/" + command_sha256)

    @app.post("/api/material-pipeline/portable-preparations/verify-origin")
    async def verify_portable_origin(request: Request):
        return await forward(request, "/material-pipeline/portable-preparations/verify-origin")

    @app.post("/api/material-pipeline/portable-preparations/release")
    async def release_portable(request: Request):
        return await forward(request, "/material-pipeline/portable-preparations/release")

    @app.get("/api/material-pipeline/portable-preparations/{command_sha256}")
    async def read_portable(request: Request, command_sha256: str):
        if not re.fullmatch(r"[0-9a-f]{64}", command_sha256):
            raise HTTPException(422, "PORTABLE_EXACT_COMMAND_HASH_REQUIRED")
        return await forward(request, "/material-pipeline/portable-preparations/" + command_sha256)

    @app.get("/api/optimization-runs")
    async def examples(request: Request):
        return await forward(request,"/optimization-runs")

    @app.post("/api/optimization-runs/external-wall-example")
    async def external_wall_example(request: Request):
        return await forward(request,"/optimization-runs/external-wall-example")
    @app.post("/api/optimization-runs/component")
    async def optimize_component(request: Request):
        return await forward(request, "/optimization-runs/component")

    @app.post("/api/optimization-runs")
    async def start(request: Request):
        return await forward(request, "/optimization-runs")

    @app.get("/api/optimization-runs/{run_id}")
    async def read(request: Request, run_id: str):
        if not re.fullmatch(r"mas-optimization-run:sha256:[0-9a-f]{64}", run_id):
            raise HTTPException(422, "MATERIAL_PIPELINE_EXACT_RUN_ID_REQUIRED")
        return await forward(request, "/optimization-runs/" + quote(run_id, safe=""))

    @app.api_route('/api/optimization-runs/{run_id}/report', methods=['GET', 'HEAD'])
    async def component_report(request: Request, run_id: str):
        if not re.fullmatch(r'mas-optimization-run:sha256:[0-9a-f]{64}', run_id):
            raise HTTPException(422, 'MATERIAL_PIPELINE_EXACT_RUN_ID_REQUIRED')
        return await forward(request, '/optimization-runs/' + quote(run_id, safe='') + '/report')

    @app.get('/api/optimization-runs/{run_id}/progress/{revision}/{offset}')
    async def progress(request: Request, run_id: str, revision: str, offset: str):
        if not re.fullmatch(r'mas-optimization-run:sha256:[0-9a-f]{64}',run_id) or not all(re.fullmatch(r'0|[1-9][0-9]{0,8}',value) for value in (revision,offset)):
            raise HTTPException(422,'OPTIMIZATION_PROGRESS_ROUTE_REQUIRED')
        return await forward(request,'/optimization-runs/'+quote(run_id,safe='')+'/progress/'+revision+'/'+offset)

    app.openapi_schema = None
    return app


# ---------------------------------------------------------------------------
# BIM-MAS Live Link (C:\\BIM-MAS copy): MAS front end -> Revit open/new/status.
# The Revit side is the BIM-MAS Live Link add-in listening on a local named pipe.
# ---------------------------------------------------------------------------
import json as _live_json
import os as _live_os
import subprocess as _live_subprocess
import time as _live_time
from pathlib import Path as _LivePath

PIPE = r"\\.\pipe\BimMasLiveLink"
SCHEMA = "mas-live-revit-command/1.0"


def _live_sessions() -> list:
    """Every running Revit with the add-in: one pipe per Revit process (BimMasLiveLink.<pid>)."""
    try:
        names = _live_os.listdir("\\\\.\\pipe\\")
    except OSError:
        return []
    prefix = PIPE.rsplit("\\", 1)[1] + "."
    return sorted("\\\\.\\pipe\\" + name for name in names if name.startswith(prefix))


def _session_for(path: str | None = None):
    """The Revit that already has this file open, else the one showing an active project, else any."""
    replies = []
    for pipe in _live_sessions():
        try:
            reply = _pipe_request({"action": "status"}, 30, pipe=pipe)
        except OSError:
            continue
        replies.append((pipe, reply))
        if path and any(str(item.get("path", "")).lower() == path.lower() for item in reply.get("documents", [])):
            return pipe, reply, replies
    for pipe, reply in replies:
        if reply.get("active_document"):
            return pipe, reply, replies
    return (replies[0][0], replies[0][1], replies) if replies else (None, None, replies)


def _pipe_request(request: dict, timeout_s: float = 600.0, *, pipe: str | None = None) -> dict:
    """One JSON line to the add-in pipe and one JSON line back."""
    if pipe is None:
        pipe = _session_for()[0]
        if pipe is None:
            raise ConnectionRefusedError("REVIT_LIVE_LINK_NOT_RUNNING")
    started = _live_time.monotonic()
    deadline = started + 20.0  # a Revit busy opening a file answers late
    while True:
        try:
            stream = open(pipe, "r+b", buffering=0)
            break
        except FileNotFoundError:
            # Right after answering, the add-in re-creates its pipe; the name is briefly absent.
            if _live_time.monotonic() > min(deadline, started + 3.0):
                raise ConnectionRefusedError("REVIT_LIVE_LINK_NOT_RUNNING")
            _live_time.sleep(0.1)
        except OSError:
            # All pipe instances busy: retry briefly.
            if _live_time.monotonic() > deadline:
                raise
            _live_time.sleep(0.1)
    with stream:
        stream.write((_live_json.dumps(request, ensure_ascii=False) + "\n").encode("utf-8"))
        line = b""
        while not line.endswith(b"\n"):
            chunk = stream.read(1)
            if not chunk:
                break
            line += chunk
    return _live_json.loads(line.decode("utf-8")) if line else {"status": "error", "message": "empty reply"}


def _revit_executable() -> str | None:
    """The installed Revit 2026, from the registry, as the desktop session already does for its probe."""
    try:
        import winreg
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for key in (r"SOFTWARE\Autodesk\Revit\Autodesk Revit 2026", r"SOFTWARE\Autodesk\Revit\2026"):
                try:
                    with winreg.OpenKey(hive, key) as handle:
                        location, _ = winreg.QueryValueEx(handle, "InstallationLocation")
                        candidate = _LivePath(location) / "Revit.exe"
                        if candidate.is_file():
                            return str(candidate)
                except OSError:
                    continue
        # Installs that record their folder only in the uninstall entry (for example D:\Revit 2026).
        uninstall = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, uninstall) as root:
            for index in range(winreg.QueryInfoKey(root)[0]):
                try:
                    with winreg.OpenKey(root, winreg.EnumKey(root, index)) as entry:
                        if winreg.QueryValueEx(entry, "DisplayName")[0] not in ("Revit 2026", "Autodesk Revit 2026"):
                            continue
                        candidate = _LivePath(str(winreg.QueryValueEx(entry, "InstallLocation")[0]).strip()) / "Revit.exe"
                        if candidate.is_file():
                            return str(candidate)
                except OSError:
                    continue
    except ImportError:
        pass
    configured = _live_os.environ.get("MAS_REVIT_EXE")
    return configured if configured and _LivePath(configured).is_file() else None


def _checked_path(value, *, must_exist: bool) -> str:
    if type(value) is not str or not value.strip() or not value.lower().endswith(".rvt"):
        raise ValueError("LIVE_LINK_RVT_PATH_REQUIRED")
    path = _LivePath(value).expanduser()
    if not path.is_absolute():
        raise ValueError("LIVE_LINK_ABSOLUTE_RVT_PATH_REQUIRED")
    if must_exist and not path.is_file():
        raise ValueError("LIVE_LINK_RVT_FILE_NOT_FOUND")
    return str(path)


def status() -> dict:
    pipe, reply, replies = _session_for()
    if pipe is None:
        return {"schema_version": "mas-live-revit-status/1.0", "revit": "not_running",
                "revit_installed": _revit_executable() is not None}
    return {"schema_version": "mas-live-revit-status/1.0", "revit": "connected", **reply,
            "revit_sessions": [item for _, item in replies]}


def open_project(body: dict) -> dict:
    if type(body) is not dict or body.get("schema_version") != SCHEMA:
        raise ValueError("LIVE_LINK_COMMAND_SCHEMA_REQUIRED")
    path = _checked_path(body.get("path"), must_exist=True)
    try:
        # A file already open in some Revit is activated there, never opened a second time.
        pipe = _session_for(path)[0]
        if pipe is None:
            raise ConnectionRefusedError("REVIT_LIVE_LINK_NOT_RUNNING")
        reply = _pipe_request({"action": "open", "path": path}, pipe=pipe)
        return {"schema_version": "mas-live-revit-result/1.0", "via": "live_link", **reply}
    except (ConnectionRefusedError, OSError):
        if _live_sessions():
            # A Revit with the add-in is running but did not answer in time; never start another.
            raise ValueError("LIVE_LINK_REVIT_BUSY_TRY_AGAIN")
        executable = _revit_executable()
        if executable is None:
            raise ValueError("LIVE_LINK_REVIT_NOT_INSTALLED")
        # Revit opens the file; the add-in connects it when the document opens.
        _live_subprocess.Popen([executable, path], close_fds=True,
                         creationflags=getattr(_live_subprocess, "DETACHED_PROCESS", 0))
        return {"schema_version": "mas-live-revit-result/1.0", "via": "revit_started", "status": "starting", "path": path}


def new_project(body: dict) -> dict:
    if type(body) is not dict or body.get("schema_version") != SCHEMA:
        raise ValueError("LIVE_LINK_COMMAND_SCHEMA_REQUIRED")
    path = _checked_path(body.get("path"), must_exist=False)
    template = body.get("template")
    if template is not None and (type(template) is not str or not _LivePath(template).is_file()):
        raise ValueError("LIVE_LINK_TEMPLATE_NOT_FOUND")
    try:
        reply = _pipe_request({"action": "new", "path": path, **({"template": template} if template else {})})
    except (ConnectionRefusedError, OSError):
        raise ValueError("LIVE_LINK_START_REVIT_FIRST_TO_CREATE_A_PROJECT")
    return {"schema_version": "mas-live-revit-result/1.0", "via": "live_link", **reply}


def show_elements(body: dict) -> dict:
    """Select and zoom to elements in the Revit that holds them (read-only, no transaction)."""
    if type(body) is not dict or body.get("schema_version") != SCHEMA:
        raise ValueError("LIVE_LINK_COMMAND_SCHEMA_REQUIRED")
    ids = body.get("unique_ids", [body["unique_id"]] if "unique_id" in body else [])
    if type(ids) is not list or not 0 < len(ids) <= 200 or any(type(item) is not str or not item for item in ids):
        raise ValueError("LIVE_LINK_UNIQUE_IDS_REQUIRED")
    sessions = _live_sessions()
    if not sessions:
        raise ValueError("REVIT_LIVE_LINK_NOT_RUNNING")
    busy = False
    for pipe in sessions:
        try:
            reply = _pipe_request({"action": "show_elements", "unique_ids": ids}, 30, pipe=pipe)
        except OSError:
            continue
        if reply.get("status") == "shown":
            return {"schema_version": "mas-live-revit-result/1.0", "via": "live_link", **reply}
        if reply.get("status") == "pending":
            busy = True
    raise ValueError("LIVE_LINK_REVIT_BUSY_TRY_AGAIN" if busy else "LIVE_LINK_ELEMENT_NOT_IN_AN_OPEN_DOCUMENT")


def selection() -> dict:
    """The latest Revit selection over all linked Revit sessions (answered without waiting for Revit)."""
    latest = None
    for pipe in _live_sessions():
        try:
            reply = _pipe_request({"action": "selection"}, 5, pipe=pipe)
        except OSError:
            continue
        value = reply.get("last_selection")
        if value and (latest is None or str(value.get("at", "")) > str(latest.get("at", ""))):
            latest = {**value, "process_id": reply.get("process_id")}
    return {"schema_version": "mas-live-revit-selection/1.0", "last_selection": latest}


def install_live_routes(app):
    import asyncio
    from fastapi import Request
    from fastapi.responses import JSONResponse

    async def body_of(request):
        raw = await request.body()
        if len(raw) > 16384:
            raise ValueError("LIVE_LINK_BOUNDED_BODY_REQUIRED")
        return _live_json.loads(raw or b"{}")

    def respond(function, *args):
        async def run():
            try:
                value = await asyncio.to_thread(function, *args)
                return JSONResponse(value, headers={"Cache-Control": "no-store"})
            except ValueError as error:
                return JSONResponse({"status": "refused", "reason": str(error)}, status_code=422,
                                    headers={"Cache-Control": "no-store"})
        return run()

    @app.get("/api/live/revit/status")
    async def live_status(request: Request):
        return await respond(status)

    @app.post("/api/live/revit/open")
    async def live_open(request: Request):
        return await respond(open_project, await body_of(request))

    @app.post("/api/live/revit/new")
    async def live_new(request: Request):
        return await respond(new_project, await body_of(request))

    @app.post("/api/live/revit/show")
    async def live_show(request: Request):
        return await respond(show_elements, await body_of(request))

    @app.get("/api/live/revit/selection")
    async def live_selection(request: Request):
        return await respond(selection)

    install_writeback_routes(app)  # BIM-MAS optimization write-back
    install_thermal_routes(app)  # BIM-MAS thermal U value (V2.1 experimental)


# >>> BIM-MAS optimization write-back (merge_writeback.py)
# Write-back of one optimization candidate to the Revit component it was searched for.
#
# The plan is derived only from the saved search (its progress view): the browser names a run and a
# candidate, nothing else. Each sub-component (canonical slot) of the candidate is paired with the
# native layer index that MAS captured for the accepted model, and every material is named by its
# permanent ID and record version, the vocabulary the Revit library materials carry in their MAS
# payload. Thickness is compared with the existing binary64 unit-conversion rule only (no tolerance,
# no rounding). The optimization policy and the saved search are not changed; the Revit add-in
# executes the plan in one transaction and keeps the original type untouched.
import copy
import hashlib
import json
import re
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

WRITEBACK_COMMAND_SCHEMA = 'mas-live-revit-writeback/1.0'
WRITEBACK_PREPARATION_SCHEMA = 'mas-revit-writeback-preparation/1.0'
WRITEBACK_PLAN_SCHEMA = 'mas-revit-writeback-plan/1.0'
WRITEBACK_RECORD_SCHEMA = 'mas-optimization-writeback-record/1.0'
WRITEBACK_POLICY = {
    'schema_version': 'mas-optimization-writeback-policy/1.0',
    # Owner decisions 2026-11-26 (D2-D5): one component instance gets a duplicated type, the .rvt is not saved,
    # layered components only. Rex 2026-11-30: layer thicknesses are set to the candidate's ('set').
    'scope': 'instance',
    'thickness_mode': 'set',
    'save': False,
    'layered_categories': ['external_wall', 'internal_wall', 'floor', 'roof', 'foundation'],
}
WRITEBACK_ACTIVE_STATUSES = ('queued', 'running', 'pause_requested', 'cancel_requested')
WRITEBACK_RUN_ID = re.compile(r'mas-optimization-run:sha256:[0-9a-f]{64}')
WRITEBACK_HEX64 = re.compile(r'[0-9a-f]{64}')
WRITEBACK_ID_PATTERN = re.compile(r'mas-writeback:sha256:([0-9a-f]{64})')

WRITEBACK_MESSAGES = {
    'WRITEBACK_RUN_STILL_ACTIVE': 'The search is still running. Apply a candidate once it has finished or is paused.',
    'WRITEBACK_CANDIDATE_NOT_IN_RUN': 'This candidate is not a finished result of the selected search.',
    'WRITEBACK_CANDIDATE_WITHOUT_OBJECTIVES': 'This candidate has no complete GWP and initial installation result.',
    'WRITEBACK_LAYERED_COMPONENTS_ONLY': 'Write-back is available for layered components only.',
    'WRITEBACK_BASELINE_LAYERS_MISSING': 'The search does not record the Revit layers of the existing build-up.',
    'WRITEBACK_SLOT_LAYER_UNKNOWN': 'The search does not record which Revit layer holds {slot}.',
    'WRITEBACK_SLOT_SET_MISMATCH': 'The candidate and the existing build-up do not have the same sub-components.',
    'WRITEBACK_MATERIAL_IDENTITY_MISSING': '{slot} has no permanent ID and record version.',
    'WRITEBACK_THICKNESS_UNKNOWN': '{slot} has no thickness in the search record.',
    'WRITEBACK_THICKNESS_CHANGED': ('{slot} is {candidate} mm in this candidate and {model} mm in the model. '
                                    'Only candidates that keep every layer thickness can be applied.'),
    'WRITEBACK_NOTHING_TO_APPLY': 'This candidate is the existing build-up. Nothing to apply.',
    'WRITEBACK_RUN_NOT_FOUND': 'The selected search could not be read.',
    'WRITEBACK_PLAN_CHANGED': 'The search result changed after the check. Check the candidate again.',
    'WRITEBACK_REVIT_NOT_RUNNING': 'Revit is not running with the BIM-MAS Live Link.',
    'WRITEBACK_REVIT_BUSY': 'Revit is busy. Try again in a moment.',
    'WRITEBACK_ELEMENT_NOT_OPEN': 'The optimized component is not in any project open in Revit.',
    'WRITEBACK_ELEMENT_OPEN_TWICE': ('The optimized component is in more than one open project. '
                                     'Keep only the project MAS is linked to open.'),
    'WRITEBACK_RECORD_NOT_FOUND': 'No write-back of this candidate is recorded.',
    'WRITEBACK_NOT_APPLIED': 'The component in Revit does not carry this write-back.',
}


class WritebackRefused(ValueError):
    def __init__(self, code, **values):
        self.code = code
        self.message = WRITEBACK_MESSAGES.get(code, code).format(**values)
        super().__init__(code)


def writeback_canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def writeback_digest(value):
    return hashlib.sha256(writeback_canonical(value).encode('utf-8')).hexdigest()


def _writeback_need(condition, code):
    if not condition:
        raise ValueError(code)


def writeback_parse_command(value, action):
    """Closed browser command: only a run, a candidate (and the checked plan hash) or a record id."""
    _writeback_need(type(value) is dict and value.get('schema_version') == WRITEBACK_COMMAND_SCHEMA, 'WRITEBACK_COMMAND_SCHEMA_REQUIRED')
    if action in ('candidates', 'records'):
        _writeback_need(set(value) == {'schema_version', 'run_id'}, 'WRITEBACK_CLOSED_COMMAND_REQUIRED')
        _writeback_need(type(value['run_id']) is str and WRITEBACK_RUN_ID.fullmatch(value['run_id']) is not None,
                        'WRITEBACK_EXACT_RUN_REQUIRED')
        return copy.deepcopy(value)
    if action == 'restore':
        _writeback_need(set(value) == {'schema_version', 'writeback_id'} and type(value['writeback_id']) is str
              and WRITEBACK_ID_PATTERN.fullmatch(value['writeback_id']) is not None, 'WRITEBACK_EXACT_RECORD_ID_REQUIRED')
        return copy.deepcopy(value)
    fields = {'schema_version', 'run_id', 'candidate_key'}
    if action in ('apply', 'verify'):
        fields.add('plan_sha256')
    _writeback_need(set(value) == fields, 'WRITEBACK_CLOSED_COMMAND_REQUIRED')
    _writeback_need(type(value['run_id']) is str and WRITEBACK_RUN_ID.fullmatch(value['run_id']) is not None, 'WRITEBACK_EXACT_RUN_REQUIRED')
    _writeback_need(type(value['candidate_key']) is str and WRITEBACK_HEX64.fullmatch(value['candidate_key']) is not None,
          'WRITEBACK_EXACT_CANDIDATE_REQUIRED')
    if 'plan_sha256' in fields:
        _writeback_need(type(value['plan_sha256']) is str and WRITEBACK_HEX64.fullmatch(value['plan_sha256']) is not None,
              'WRITEBACK_CHECKED_PLAN_REQUIRED')
    return copy.deepcopy(value)


def _writeback_millimetres(value):
    if type(value) is not str:
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    return number if number.is_finite() and number > 0 else None


def writeback_same_thickness(candidate_mm, model_mm):
    """The existing native rule: binary64 unit-conversion noise only, no design tolerance."""
    from thickness_applicability import compare_source_thickness_bounds
    candidate, model = float(candidate_mm / 1000), float(model_mm / 1000)
    return compare_source_thickness_bounds(candidate, model, model)[0]


def _writeback_identity(row):
    identity = (row or {}).get('material_identity') or {}
    permanent, version = identity.get('permanent_object_id'), identity.get('database_version')
    if type(permanent) is str and permanent and type(version) is str and version:
        return {'permanent_id': permanent, 'record_version': version}
    return None


def writeback_prepare(progress, candidate_key, *, policy=WRITEBACK_POLICY):
    """The write-back plan for one candidate of a saved search, or the reasons it cannot be applied.

    Always returns the layer comparison so the page can show what differs, also when refused.
    """
    reasons, rows = [], []

    def refuse(code, **values):
        error = WritebackRefused(code, **values)
        reasons.append({'code': error.code, 'message': error.message})

    if progress.get('status') in WRITEBACK_ACTIVE_STATUSES:
        refuse('WRITEBACK_RUN_STILL_ACTIVE')
    category = progress.get('component_category')
    if category not in policy['layered_categories']:
        refuse('WRITEBACK_LAYERED_COMPONENTS_ONLY')
    points = [p for p in progress.get('points') or [] if p.get('candidate_key') == candidate_key]
    candidate = points[0] if len(points) == 1 else None
    if candidate is None:
        refuse('WRITEBACK_CANDIDATE_NOT_IN_RUN')
    elif not candidate.get('objectives_per_m2_be') and not candidate.get('objectives'):
        refuse('WRITEBACK_CANDIDATE_WITHOUT_OBJECTIVES')
    baseline = {row.get('canonical_slot_id'): row
                for row in ((progress.get('accepted_baseline') or {}).get('captured_layers') or [])}
    if not baseline:
        refuse('WRITEBACK_BASELINE_LAYERS_MISSING')
    composition = (candidate or {}).get('composition_by_functional_slot') or []
    if candidate is not None and baseline and {row.get('canonical_slot_id') for row in composition} != set(baseline):
        refuse('WRITEBACK_SLOT_SET_MISMATCH')
    indices = [row.get('native_layer_index') for row in baseline.values()]
    for row in composition:
        slot = row.get('canonical_slot_id')
        label = row.get('display_name') or slot
        base = baseline.get(slot)
        if base is None:
            continue
        index = base.get('native_layer_index')
        if type(index) is not int or index < 0 or indices.count(index) != 1:
            refuse('WRITEBACK_SLOT_LAYER_UNKNOWN', slot=label)
        expected, target = _writeback_identity(base), _writeback_identity(row)
        if expected is None or target is None:
            refuse('WRITEBACK_MATERIAL_IDENTITY_MISSING', slot=label)
        model_mm, candidate_mm = (_writeback_millimetres(base.get('registered_thickness_mm')),
                                  _writeback_millimetres(row.get('registered_thickness_mm')))
        if model_mm is None or candidate_mm is None:
            refuse('WRITEBACK_THICKNESS_UNKNOWN', slot=label)
            keeps = False
        else:
            keeps = writeback_same_thickness(candidate_mm, model_mm)
            if not keeps and policy['thickness_mode'] == 'unchanged':
                refuse('WRITEBACK_THICKNESS_CHANGED', slot=label, candidate=row['registered_thickness_mm'],
                       model=base['registered_thickness_mm'])
        rows.append({
            'native_layer_index': index, 'canonical_slot_id': slot, 'display_name': label,
            'change': bool(expected and target and expected != target),
            'thickness_kept': keeps,
            'expected': {**(expected or {}), 'width_mm': base.get('registered_thickness_mm')},
            'target': {**(target or {}), 'width_mm': row.get('registered_thickness_mm')},
        })
    rows.sort(key=lambda row: row['native_layer_index'] if type(row['native_layer_index']) is int else -1)
    if candidate is not None and rows and not reasons and not any(row['change'] or not row['thickness_kept'] for row in rows):
        refuse('WRITEBACK_NOTHING_TO_APPLY')
    result = {'schema_version': WRITEBACK_PREPARATION_SCHEMA, 'run_id': progress.get('run_id'), 'candidate_key': candidate_key,
              'component_instance_id': progress.get('component_instance_id'), 'component_category': category,
              'eligible': not reasons, 'reasons': reasons, 'layers': rows, 'plan': None, 'plan_sha256': None}
    if not reasons:
        plan = {
            'schema_version': WRITEBACK_PLAN_SCHEMA,
            'run_id': progress['run_id'], 'candidate_key': candidate_key,
            'component_instance_id': progress['component_instance_id'], 'component_category': category,
            'scope': policy['scope'], 'thickness_mode': policy['thickness_mode'], 'save': policy['save'],
            'new_type_suffix': ' - MADSS ' + candidate_key[:8],
            'layers': [{key: copy.deepcopy(row[key]) for key in
                        ('native_layer_index', 'canonical_slot_id', 'change', 'expected', 'target')} for row in rows],
        }
        plan['writeback_id'] = 'mas-writeback:sha256:' + writeback_digest({key: plan[key] for key in (
            'run_id', 'candidate_key', 'component_instance_id', 'scope', 'thickness_mode')})
        result['plan'] = plan
        result['plan_sha256'] = writeback_digest(plan)
        result['writeback_id'] = plan['writeback_id']
    return result


def writeback_candidates(progress, *, policy=WRITEBACK_POLICY):
    """Whether each finished candidate of a search can be applied, with the English reasons if not."""
    rows = []
    for point in progress.get('points') or []:
        key = point.get('candidate_key')
        if type(key) is not str or WRITEBACK_HEX64.fullmatch(key) is None:
            continue
        prepared = writeback_prepare(progress, key, policy=policy)
        rows.append({'candidate_key': key, 'eligible': prepared['eligible'], 'reasons': prepared['reasons'],
                     'changed_layers': sum(1 for row in prepared['layers'] if row['change'])})
    return {'schema_version': 'mas-revit-writeback-candidates/1.0', 'run_id': progress.get('run_id'),
            'component_instance_id': progress.get('component_instance_id'), 'policy': copy.deepcopy(policy),
            'candidates': rows}


def writeback_records_root():
    """Run data beside the installed App: <run>\\Data\\work\\writeback (never in the pinned bundle).

    BIM_MAS_WRITEBACK_DIR names another folder (tests, a relocated installation).
    """
    import os
    configured = os.environ.get('BIM_MAS_WRITEBACK_DIR')
    return Path(configured) if configured else Path(__file__).resolve().parents[3] / 'Data' / 'work' / 'writeback'


class WritebackRecordBook:
    """One JSON file per write-back: the plan and every step that touched or read Revit."""

    def __init__(self, root=None):
        self.root = Path(root) if root is not None else writeback_records_root()

    def _path(self, writeback_id):
        match = WRITEBACK_ID_PATTERN.fullmatch(writeback_id or '')
        _writeback_need(match is not None, 'WRITEBACK_EXACT_RECORD_ID_REQUIRED')
        return self.root / (match.group(1) + '.json')

    def read(self, writeback_id):
        path = self._path(writeback_id)
        return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None

    def append(self, writeback_id, stage, value, *, plan=None):
        path = self._path(writeback_id)
        record = self.read(writeback_id) or {'schema_version': WRITEBACK_RECORD_SCHEMA, 'writeback_id': writeback_id,
                                             'plan': None, 'events': []}
        if plan is not None:
            record['plan'] = copy.deepcopy(plan)
        record['events'].append({'stage': stage, 'at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                                 'value': copy.deepcopy(value)})
        self.root.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix('.tmp')
        temporary.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding='utf-8')
        temporary.replace(path)
        return record

    def list(self, run_id=None):
        rows = []
        if self.root.is_dir():
            for path in self.root.glob('*.json'):
                try:
                    record = json.loads(path.read_text(encoding='utf-8'))
                except (OSError, ValueError):
                    continue
                plan = record.get('plan') or {}
                if run_id is not None and plan.get('run_id') != run_id:
                    continue
                last = (record.get('events') or [{}])[-1]
                rows.append({'writeback_id': record.get('writeback_id'), 'run_id': plan.get('run_id'),
                             'candidate_key': plan.get('candidate_key'),
                             'component_instance_id': plan.get('component_instance_id'),
                             'last_stage': last.get('stage'), 'last_at_utc': last.get('at_utc'),
                             'last_status': (last.get('value') or {}).get('status')})
        return sorted(rows, key=lambda row: row['last_at_utc'] or '', reverse=True)


# ---------------------------------------------------------------------------
# BIM-MAS optimization write-back: MAS front end -> Revit (one candidate, one component).
# The browser names only a search and a candidate (closed commands). MAS derives the plan from the
# saved search, finds the Revit session that holds the component and lets the Live Link add-in
# check, apply or restore it. Every step that touched or read Revit is kept in the record book.
# ---------------------------------------------------------------------------


def _writeback_progress(run_id):
    """The saved search exactly as the Optimization page reads it (read-only Owner route)."""
    try:
        code, value = owner_request('/optimization-runs/' + quote(run_id, safe='') + '/progress/0/0')
    except (OSError, ValueError):
        raise WritebackRefused('WRITEBACK_RUN_NOT_FOUND')
    if code != 200 or type(value) is not dict or value.get('run_id') != run_id:
        raise WritebackRefused('WRITEBACK_RUN_NOT_FOUND')
    return value


def _writeback_plan(command):
    prepared = writeback_prepare(_writeback_progress(command['run_id']), command['candidate_key'], policy=WRITEBACK_POLICY)
    if 'plan_sha256' in command and prepared['eligible'] and prepared['plan_sha256'] != command['plan_sha256']:
        raise WritebackRefused('WRITEBACK_PLAN_CHANGED')
    return prepared


def _writeback_locate(plan):
    """The one Revit session and project that hold the optimized component (prefer the linked one)."""
    sessions = _live_sessions()
    if not sessions:
        raise WritebackRefused('WRITEBACK_REVIT_NOT_RUNNING')
    found, busy = [], False
    for pipe in sessions:
        try:
            reply = _pipe_request({'action': 'writeback_check', 'plan': plan}, 60, pipe=pipe)
        except OSError:
            continue
        status = reply.get('status')
        if status == 'pending':
            busy = True
        elif status == 'ambiguous':
            raise WritebackRefused('WRITEBACK_ELEMENT_OPEN_TWICE')
        elif status == 'found':
            found.append((pipe, reply))
        elif status == 'error':
            # An add-in without the write-back actions, or a plan it cannot read: say so in English.
            raise ValueError('Revit could not check the component: ' + str(reply.get('message', 'unknown error')))
    if len(found) > 1:
        linked = [item for item in found if item[1].get('connected')]
        if len(linked) != 1:
            raise WritebackRefused('WRITEBACK_ELEMENT_OPEN_TWICE')
        found = linked
    if not found:
        raise WritebackRefused('WRITEBACK_REVIT_BUSY' if busy else 'WRITEBACK_ELEMENT_NOT_OPEN')
    return found[0]


def _writeback_public(prepared):
    return {key: prepared[key] for key in ('schema_version', 'run_id', 'candidate_key', 'component_instance_id',
                                            'component_category', 'eligible', 'reasons', 'layers', 'plan_sha256')}


def writeback_candidates_route(body):
    command = writeback_parse_command(body, 'candidates')
    return writeback_candidates(_writeback_progress(command['run_id']), policy=WRITEBACK_POLICY)


def writeback_check_route(body):
    """MAS plan plus the Revit state of the component (no model change)."""
    command = writeback_parse_command(body, 'check')
    prepared = _writeback_plan(command)
    result = {**_writeback_public(prepared), 'revit': None}
    if prepared['eligible']:
        _, reply = _writeback_locate(prepared['plan'])
        result['revit'] = reply
        result['writeback_id'] = prepared['writeback_id']
    return result


def writeback_apply_route(body):
    command = writeback_parse_command(body, 'apply')
    prepared = _writeback_plan(command)
    if not prepared['eligible']:
        return {**_writeback_public(prepared), 'status': 'refused'}
    plan, book = prepared['plan'], WritebackRecordBook()
    pipe, check = _writeback_locate(plan)
    if check.get('state') == 'applied':
        return {**_writeback_public(prepared), 'status': 'already_applied', 'writeback_id': plan['writeback_id'], 'revit': check}
    book.append(plan['writeback_id'], 'apply_requested', {'status': 'requested', 'revit': check}, plan=plan)
    reply = _pipe_request({'action': 'writeback_apply', 'plan': plan, 'plan_sha256': prepared['plan_sha256']}, 600, pipe=pipe)
    stage = {'applied': 'applied', 'pending': 'apply_pending'}.get(reply.get('status'), 'apply_refused')
    book.append(plan['writeback_id'], stage, reply)
    return {**_writeback_public(prepared), 'status': reply.get('status'), 'writeback_id': plan['writeback_id'], 'revit': reply}


def writeback_verify_route(body):
    """Read the component back from Revit: its type must carry this write-back and the target layers."""
    command = writeback_parse_command(body, 'verify')
    prepared = _writeback_plan(command)
    if not prepared['eligible']:
        return {**_writeback_public(prepared), 'status': 'refused'}
    plan = prepared['plan']
    _, check = _writeback_locate(plan)
    applied = check.get('state') == 'applied' and (check.get('applied') or {}).get('writeback_id') == plan['writeback_id']
    status = 'verified' if applied else 'not_applied'
    WritebackRecordBook().append(plan['writeback_id'], status, check, plan=plan)
    return {**_writeback_public(prepared), 'status': status, 'writeback_id': plan['writeback_id'], 'revit': check,
            **({} if applied else {'message': WritebackRefused('WRITEBACK_NOT_APPLIED').message})}


def writeback_restore_route(body):
    """Move the component back to the type it had before; the write-back type goes if nothing uses it."""
    command = writeback_parse_command(body, 'restore')
    book = WritebackRecordBook()
    record = book.read(command['writeback_id'])
    applied = [event['value'] for event in (record or {}).get('events', [])
               if event.get('stage') == 'applied' and (event.get('value') or {}).get('status') == 'applied']
    if record is None or record.get('plan') is None or not applied:
        raise WritebackRefused('WRITEBACK_RECORD_NOT_FOUND')
    plan, last = record['plan'], applied[-1]
    pipe, _ = _writeback_locate(plan)
    reply = _pipe_request({'action': 'writeback_restore', 'writeback_id': plan['writeback_id'],
                           'component_instance_id': plan['component_instance_id'],
                           'original_type_unique_id': last['original_type']['unique_id'],
                           'new_type_unique_id': last['new_type']['unique_id']}, 600, pipe=pipe)
    book.append(plan['writeback_id'], 'restored' if reply.get('status') == 'restored' else 'restore_refused', reply)
    return {'schema_version': 'mas-revit-writeback-restore/1.0', 'writeback_id': plan['writeback_id'],
            'status': reply.get('status'), 'revit': reply}


def writeback_records_route(body):
    command = writeback_parse_command(body, 'records')
    return {'schema_version': 'mas-revit-writeback-records/1.0', 'run_id': command['run_id'],
            'records': WritebackRecordBook().list(command['run_id'])}


WRITEBACK_ROUTES = (('candidates', writeback_candidates_route), ('check', writeback_check_route),
                    ('apply', writeback_apply_route), ('verify', writeback_verify_route),
                    ('restore', writeback_restore_route), ('records', writeback_records_route))


def install_writeback_routes(app):
    import asyncio
    import json
    from fastapi import Request
    from fastapi.responses import JSONResponse

    headers = {'Cache-Control': 'no-store'}

    def route(function):
        async def handler(request: Request):
            raw = await request.body()
            try:
                if len(raw) > 16384:
                    raise ValueError('WRITEBACK_BOUNDED_BODY_REQUIRED')
                try:
                    body = json.loads(raw or b'{}')
                except ValueError:
                    raise ValueError('WRITEBACK_JSON_BODY_REQUIRED')
                value = await asyncio.to_thread(function, body)
                return JSONResponse(value, headers=headers)
            except WritebackRefused as error:
                return JSONResponse({'status': 'refused', 'reason': error.code, 'message': error.message},
                                    status_code=422, headers=headers)
            except ValueError as error:
                return JSONResponse({'status': 'refused', 'reason': str(error), 'message': str(error)},
                                    status_code=422, headers=headers)
            except OSError as error:
                return JSONResponse({'status': 'refused', 'reason': 'WRITEBACK_REVIT_LINK_FAILED',
                                     'message': 'Revit did not answer: ' + str(error)}, status_code=422, headers=headers)
        return handler

    for name, function in WRITEBACK_ROUTES:
        app.add_api_route('/api/live/revit/writeback/' + name, route(function), methods=['POST'])
# <<< BIM-MAS optimization write-back

# >>> BIM-MAS thermal U value (V2.1 experimental)
# Read-only routes of the experimental thermal feature; the code lives in mas/thermal_r1.
def install_thermal_routes(app):
    from thermal_r1.routes import install_thermal_routes as install
    install(app)
# <<< BIM-MAS thermal U value
