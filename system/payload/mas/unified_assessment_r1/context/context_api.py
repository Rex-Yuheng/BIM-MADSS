"""Thin input transport; the original Owner validates and persists the command."""
import asyncio
import json
import gzip
import io
import sqlite3
import threading
from pathlib import Path
import zlib
from urllib.error import HTTPError, URLError
from urllib.request import Request, ProxyHandler, HTTPRedirectHandler, build_opener

from fastapi import HTTPException, Request as ASGIRequest
from fastapi.responses import JSONResponse

from .project_context import SCHEMA, canonical, document
from .context_transport import READ_PATH, SAVE_PATH, unavailable, MAX_CONTEXT_COMMAND_BYTES


MAX_CONTEXT_RESPONSE_BYTES = 16 * 1024 * 1024
MAX_CONTEXT_COMPRESSED_BYTES = 2 * 1024 * 1024
_history_lock = threading.Lock()
_clear_history_command = {"schema_version": "mas-clear-visible-run-history/1.0", "scope": "all_projects"}


def _history_rows(db):
    """Read run identities at one Store snapshot. Never select model or material payloads."""
    from discrete_optimization_r1.engine import TERMINAL
    from material_pipeline_integration_r1.journal import REVISION_KIND
    for project, request_id in db.execute("""
        SELECT json_extract(CAST(p.scope AS TEXT), '$.project_id'), o.id
        FROM reviewed_material_operations o JOIN reviewed_material_jobs j ON j.id = o.job
        JOIN reviewed_material_preparations p ON p.id = j.prep
        WHERE j.state IN ('COMPLETED','FAILED','INTERRUPTED')
        AND (o.id GLOB 'canonical-model-analyze:*' OR o.id GLOB 'canonical-assessment-analyze:*')
    """):
        yield project, "assessment", request_id
    for project, run_id, status in db.execute("""
        WITH tips AS (SELECT scope, kind, MAX(CAST(id AS INTEGER)) revision
                      FROM records WHERE kind GLOB ? GROUP BY scope, kind)
        SELECT json_extract(r.scope, '$.project_id'), substr(r.kind, ?),
               json_extract(CAST(r.payload AS TEXT), '$.checkpoint.status')
        FROM tips t JOIN records r ON r.scope=t.scope AND r.kind=t.kind AND r.id=CAST(t.revision AS TEXT)
    """, (REVISION_KIND + ":*", len(REVISION_KIND) + 2)):
        if status in TERMINAL:
            yield project, "optimization", run_id


def _record_visible_history(path, rows):
    from standalone_core import backed_write, no_reparse
    path = no_reparse(path)
    schema = "mas-run-history-visibility/1.0"
    policy = document(path.read_bytes()) if path.exists() else {"schema_version": schema, "projects": {}}
    if policy.get("schema_version") != schema or not isinstance(policy.get("projects"), dict):
        raise ValueError("INVALID_EXISTING_HISTORY_VISIBILITY")
    additions = {}
    for project, kind, identity in rows:
        if not isinstance(project, str) or not project or not isinstance(identity, str) or not identity:
            raise ValueError("RUN_HISTORY_IDENTITY_REQUIRED")
        additions.setdefault((project, kind), set()).add(identity)
    added = 0
    for (project, kind), identities in additions.items():
        target = policy["projects"].setdefault(project, {})
        old = target.get(kind, [])
        if not isinstance(old, list) or not all(isinstance(item, str) for item in old):
            raise ValueError("INVALID_EXISTING_HISTORY_IDENTITIES")
        new = identities.difference(old)
        if new:
            target[kind] = sorted(set(old) | new)
            added += len(new)
    if added:
        backed_write(path, canonical(policy))
    return {"status": "cleared", "newly_hidden": added}


def _clear_visible_history():
    from normal_entry_pool_bridge_r1 import installation_instance_and_profile
    from standalone_r1 import installation_instance, store_continuity
    record, profile = installation_instance_and_profile()
    root = Path(record["root_layout"]["app_root"]["path"])
    layout = installation_instance.resolve_installation_layout(record, profile, root)
    data = layout["data_root"]
    with _history_lock:
        project = installation_instance.read_initialized_project_scope(record, profile, root)
        with store_continuity.read_project_store(data, {"original_store": project}) as db:
            rows = list(_history_rows(db))
        return _record_visible_history(layout["work_root"] / "desktop" / "run-history-visibility.json", rows)


def _preview_history_clear(command):
    from normal_entry_pool_bridge_r1 import installation_instance_and_profile
    from standalone_r1 import installation_instance, store_continuity
    from material_pipeline_integration_r1.sqlite_business_handoff import unknown_assessments
    record, profile = installation_instance_and_profile()
    root = Path(record['root_layout']['app_root']['path'])
    layout = installation_instance.resolve_installation_layout(record, profile, root)
    project = installation_instance.read_initialized_project_scope(record, profile, root)
    scope = project['scope']
    if any(command[k] != scope[k] for k in ('project_id','assessment_session_id')):
        raise ValueError('RUN_HISTORY_CURRENT_PROJECT_REQUIRED')
    with store_continuity.read_project_store(layout['data_root'], {'original_store':project}) as db:
        return {'status':'preview','assessments':unknown_assessments(db,scope['project_id'],scope['assessment_session_id'])}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request_context(raw=None):
    from application_endpoints_r1 import current_owner_endpoint
    request = Request(current_owner_endpoint()["base_url"] + (READ_PATH if raw is None else SAVE_PATH),
        data=raw, method="GET" if raw is None else "POST",
        headers={"Accept": "application/json", "Accept-Encoding": "gzip", **({"Content-Type": "application/json"} if raw is not None else {})})
    try:
        response = build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=4 if raw is None else 50)
    except HTTPError as error:
        response = error
    except (URLError, TimeoutError, OSError):
        return 503, unavailable("PROJECT_CONTEXT_ORIGINAL_RESPONSE_UNKNOWN_READ_BEFORE_RETRY")
    with response:
        encoding = response.headers.get("Content-Encoding", "identity")
        limit = MAX_CONTEXT_COMPRESSED_BYTES if encoding == "gzip" else MAX_CONTEXT_RESPONSE_BYTES
        body = response.read(limit + 1)
        if len(body) > limit or encoding not in ("identity", "gzip") or response.headers.get_content_type() != "application/json":
            return 503, unavailable("PROJECT_CONTEXT_BOUNDED_JSON_REQUIRED")
        try:
            if encoding == "gzip":
                with gzip.GzipFile(fileobj=io.BytesIO(body)) as stream:
                    body = stream.read(MAX_CONTEXT_RESPONSE_BYTES + 1)
                if len(body) > MAX_CONTEXT_RESPONSE_BYTES:
                    return 503, unavailable("PROJECT_CONTEXT_BOUNDED_JSON_REQUIRED")
            value = document(body)
        except (ValueError, UnicodeError, OSError, EOFError, zlib.error):
            return 503, unavailable("PROJECT_CONTEXT_RESPONSE_INVALID_READ_BEFORE_RETRY")
        if type(value) is not dict or value.get("schema_version") != SCHEMA:
            return 503, unavailable("PROJECT_CONTEXT_ORIGINAL_ROUTE_UNAVAILABLE")
        return response.code, value


def install_routes(app):
    @app.get("/api/project-data/context")
    async def read(request: ASGIRequest):
        if request.query_params:
            raise HTTPException(422, "PROJECT_CONTEXT_CLOSED_QUERY_REQUIRED")
        status, value = await asyncio.to_thread(request_context)
        return JSONResponse(value, status_code=status, headers={"Cache-Control": "no-store"})

    @app.post("/api/project-data/context")
    async def save(request: ASGIRequest):
        if request.query_params:
            raise HTTPException(422, "PROJECT_CONTEXT_CLOSED_QUERY_REQUIRED")
        raw = await request.body()
        if not 0 < len(raw) <= MAX_CONTEXT_COMMAND_BYTES:
            raise HTTPException(413, "PROJECT_CONTEXT_BOUNDED_COMMAND_REQUIRED")
        try:
            value = document(raw)
            if type(value) is not dict:
                raise ValueError("PROJECT_CONTEXT_OBJECT_REQUIRED")
            canonical(value)
        except (ValueError, TypeError) as error:
            raise HTTPException(422, str(error)) from error
        if value.get('schema_version') == 'mas-preview-run-history-clear/1.0':
            if set(value) != {'schema_version','project_id','assessment_session_id'}:
                raise HTTPException(422,'RUN_HISTORY_PREVIEW_FIELDS_REQUIRED')
            try:
                result = await asyncio.to_thread(_preview_history_clear,value)
            except (ValueError,OSError,sqlite3.Error) as error:
                raise HTTPException(409,str(error)) from error
            return JSONResponse(result,headers={'Cache-Control':'no-store'})
        if (value.get('schema_version') == 'mas-clear-run-history/2.0'
                and request.headers.get('content-type', '').split(';')[0].strip() != 'application/json'):
            raise HTTPException(415, 'RUN_HISTORY_JSON_REQUIRED')
        if value.get("schema_version") == _clear_history_command["schema_version"]:
            if value != _clear_history_command or request.headers.get("content-type", "").split(";")[0] != "application/json":
                raise HTTPException(422, "EXACT_CLEAR_VISIBLE_HISTORY_COMMAND_REQUIRED")
            try:
                result = await asyncio.to_thread(_clear_visible_history)
            except (OSError, ValueError, sqlite3.Error) as error:
                raise HTTPException(409, str(error)) from error
            return JSONResponse(result, headers={"Cache-Control": "no-store"})
        status, value = await asyncio.to_thread(request_context, raw=raw)
        return JSONResponse(value, status_code=status, headers={"Cache-Control": "no-store"})
    app.openapi_schema = None
    return app
