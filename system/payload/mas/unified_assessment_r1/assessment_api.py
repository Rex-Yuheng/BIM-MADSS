"""Add the one unified read to the existing application; no new lifespan/Store."""
from __future__ import annotations

import asyncio
import re

from fastapi import HTTPException, Request
from fastapi.responses import Response

from .assessment_scheduler import read_assessment

def assessment_read(*, catalogue_provider, since=None, compact=False):
    return read_assessment(catalogue_provider=catalogue_provider, since=since, compact=compact)


def install_routes(app, *, catalogue_provider):
    """Use a bound selected-catalogue provider, never caller-supplied data."""
    if any(getattr(route, "path", None) == "/api/assessment" for route in app.router.routes):
        raise ValueError("UNIFIED_ASSESSMENT_ROUTE_ALREADY_INSTALLED")
    pending = None

    @app.get("/api/assessment")
    async def read(request: Request):
        from production_owner_bridge_r1.core import Refusal
        nonlocal pending
        since = request.query_params.get("since")
        query = list(request.query_params.multi_items())
        compact = query == [("since", since), ("compact", "1")]
        if query and ((query != [("since", since)] and not compact) or not re.fullmatch(r"[0-9a-f]{64}", since or "")):
            raise HTTPException(422, "UNIFIED_ASSESSMENT_CLOSED_READ_QUERY_REQUIRED")
        try:
            if since is not None:
                return await asyncio.to_thread(assessment_read, catalogue_provider=catalogue_provider, since=since, compact=compact)
            if pending is None or pending.done():
                pending = asyncio.create_task(asyncio.to_thread(assessment_read, catalogue_provider=catalogue_provider))
                def settled(task):
                    nonlocal pending
                    if pending is task:
                        pending = None
                    if not task.cancelled():
                        task.exception()
                pending.add_done_callback(settled)
            return await asyncio.shield(pending)
        except Refusal as exc:
            if str(exc) == 'UNIFIED_ASSESSMENT_RESPONSE_LIMIT':
                raise HTTPException(502, detail=str(exc)) from exc
            if str(exc) not in ('OWNER_BRIDGE_PUBLISHED_TRANSPORT_UNAVAILABLE', 'CURRENT_ASSESSMENT_DISPLAY_CHANGED'):
                raise
            raise HTTPException(503, detail=str(exc)) from exc

    @app.api_route('/api/assessment/report/overview', methods=['GET', 'HEAD'])
    async def overview(request: Request):
        if request.query_params:
            raise HTTPException(422, 'REPORT_OVERVIEW_CLOSED_READ_REQUIRED')
        from .report_overview import report_overview
        from material_pipeline_integration_r1.api import owner_request
        from production_owner_bridge_r1.core import Refusal
        try:
            view = await asyncio.to_thread(read_assessment, catalogue_provider=catalogue_provider, report=True)
        except Refusal as exc:
            if str(exc) == 'UNIFIED_ASSESSMENT_RESPONSE_LIMIT':
                raise HTTPException(502, detail=str(exc)) from exc
            if str(exc) in ('OWNER_BRIDGE_PUBLISHED_TRANSPORT_UNAVAILABLE', 'CURRENT_ASSESSMENT_DISPLAY_CHANGED'):
                raise HTTPException(503, detail=str(exc)) from exc
            raise
        # Search-directory failure must not hide independent saved assessment data.
        searches = None
        try:
            status, directory = await asyncio.to_thread(owner_request, '/optimization-runs')
            if (status == 200 and directory.get('read_starts_calculation') is False
                    and directory.get('capabilities', {}).get('accepted_model_ref') == view.get('accepted_model_ref')):
                searches = directory.get('runs')
        except (OSError, ValueError):
            pass
        return report_overview(view, searches)

    @app.get("/api/assessment/geometry/{sha256}.json")
    @app.api_route("/api/assessment/details/{sha256}.json", methods=['GET', 'HEAD'])
    async def geometry(request: Request, sha256: str):
        import re
        if request.query_params or re.fullmatch(r"[0-9a-f]{64}", sha256) is None:
            raise HTTPException(422, "EXACT_GEOMETRY_HASH_CLOSED_QUERY_REQUIRED")
        from .geometry_http import read_geometry
        status, raw = await asyncio.to_thread(read_geometry, sha256,
            detail=request.url.path.startswith('/api/assessment/details/'))
        return Response(raw, status_code=status, media_type="application/json", headers={"Cache-Control": "no-store"})

    @app.post("/api/assessment/analyze")
    @app.post("/api/assessment/analyze/operation")
    async def analyze(request: Request):
        if request.query_params or request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
            raise HTTPException(422, "CANONICAL_ANALYZE_CLOSED_JSON_COMMAND_REQUIRED")
        raw = await request.body()
        if not 0 < len(raw) <= 16384:
            raise HTTPException(422, "CANONICAL_ANALYZE_BOUNDED_COMMAND_REQUIRED")
        from .assessment_command import analyze_original
        status, body = await asyncio.to_thread(analyze_original, raw,
            read_operation=request.url.path == "/api/assessment/analyze/operation")
        return Response(body, status_code=status, media_type="application/json", headers={"Cache-Control": "no-store"})

    from .project_scenario_api import install_routes as install_scenario_routes
    install_scenario_routes(app)
    from .report_api import install_routes as install_report_routes
    install_report_routes(app)
    app.openapi_schema = None
    return app


def create_app(**options):
    """Retain the installed factory, single ProjectRuntime and original lifespan."""
    from pathlib import Path
    from .catalogue.catalogue_provider import load_catalogue
    from project_context_api import create_app as existing_app
    from project_clients_api import install_project_client_routes
    from .context.context_api import install_routes as install_context_routes
    from .context.project_files import install_routes as install_file_routes
    options["unified_assessment"] = True
    control_root = options.pop("control_root", None)
    app = install_project_client_routes(existing_app(**options), control_root=control_root)
    from material_pipeline_integration_r1.api import install_routes as install_material_routes
    install_material_routes(app)
    return install_routes(install_file_routes(install_context_routes(app)),
        catalogue_provider=lambda: load_catalogue(Path(__file__).parent / "catalogue"))
