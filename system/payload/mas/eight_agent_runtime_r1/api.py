"""Same-application HTTP facade; reads never resume, freeze or calculate."""
from __future__ import annotations
from application_endpoints_r1 import current_owner_endpoint
import asyncio
import re
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request as HttpRequest, build_opener, ProxyHandler, HTTPRedirectHandler
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from .admission import need
from .owner_port import canonical

# Preserve complete Owner JSON while bounding response memory independently of requests.
AGENT_RUN_RESPONSE_LIMIT = 64 * 1024 * 1024


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def owner_request(path, raw=None):
    need(path.startswith("/agent-runs") and ".." not in path, "EIGHT_AGENT_FIXED_ROUTE_REQUIRED")
    request = HttpRequest(current_owner_endpoint()["base_url"] + path, data=raw, method="POST" if raw is not None else "GET",
        headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        response = build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=50)
    except HTTPError as error:
        response = error
    with response:
        raw_response = response.read(AGENT_RUN_RESPONSE_LIMIT + 1)
        need(len(raw_response) <= AGENT_RUN_RESPONSE_LIMIT, "EIGHT_AGENT_RESPONSE_TOO_LARGE")
        from production_owner_bridge_r1.core import document
        if raw is None and 200 <= response.code < 300 and re.fullmatch(r"/agent-runs/[^/?#]+/events", path):
            # Keep the shared object-only parser and all its JSON checks. Only
            # this successful GET may carry the Owner's established event list.
            wrapped = document(b'{"events":' + raw_response + b'}')
            need(set(wrapped) == {"events"}, "EIGHT_AGENT_EVENTS_SINGLE_JSON_VALUE_REQUIRED")
            value = wrapped["events"]
            need(type(value) is dict or type(value) is list and all(type(row) is dict for row in value),
                 "EIGHT_AGENT_EVENTS_OBJECT_LIST_REQUIRED")
            canonical(value)
            return response.code, value
        return response.code, document(raw_response)


def install_routes(app, *, transport=owner_request):
    need(not any(getattr(r, "path", "").startswith("/api/agent-runs") for r in app.router.routes), "EIGHT_AGENT_ROUTES_ALREADY_INSTALLED")

    async def forward(request, suffix="", *, preparation=False):
        try:
            if preparation:
                pairs = list(request.query_params.multi_items())
                need(len(pairs) == 1 and pairs[0][0] == "wall_unique_id", "EIGHT_AGENT_EXACT_PREPARATION_QUERY")
                suffix += "?wall_unique_id=" + quote(pairs[0][1], safe="")
            else:
                need(not request.query_params, "EIGHT_AGENT_CLOSED_QUERY_REQUIRED")
            raw = None
            if request.method == "POST":
                need(request.headers.get("origin") in (None, "http://127.0.0.1:43808", "http://127.0.0.1:44919"),
                     "EIGHT_AGENT_LOCAL_ORIGIN_REQUIRED")
                need(request.headers.get("content-type", "").split(";")[0].strip() == "application/json", "EIGHT_AGENT_JSON_REQUIRED")
                raw = await request.body()
                need(0 < len(raw) <= 1048576, "EIGHT_AGENT_BOUNDED_JSON_BODY_REQUIRED")
                from production_owner_bridge_r1.core import document
                document(raw)
            status, value = await asyncio.to_thread(transport, "/agent-runs" + suffix, raw)
            return JSONResponse(value, status_code=status, headers={"Cache-Control": "no-store"})
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        except OSError:
            return JSONResponse({"status": "unavailable", "reason": "EIGHT_AGENT_ORIGINAL_OWNER_UNAVAILABLE"}, status_code=503)

    @app.get("/api/agent-runs/preparation")
    async def preparation(request: Request):
        return await forward(request, "/preparation", preparation=True)

    @app.post("/api/agent-runs/freeze")
    async def freeze(request: Request):
        return await forward(request, "/freeze")

    @app.post("/api/agent-runs")
    async def start(request: Request):
        return await forward(request)

    @app.get("/api/agent-runs/{run_id}")
    async def read(request: Request, run_id: str):
        return await forward(request, "/" + quote(run_id, safe=""))

    @app.get("/api/agent-runs/{run_id}/events")
    async def events(request: Request, run_id: str):
        return await forward(request, "/" + quote(run_id, safe="") + "/events")

    @app.post("/api/agent-runs/{run_id}/resume")
    async def resume(request: Request, run_id: str):
        return await forward(request, "/" + quote(run_id, safe="") + "/resume")

    @app.post("/api/agent-runs/{run_id}/cancel")
    async def cancel(request: Request, run_id: str):
        return await forward(request, "/" + quote(run_id, safe="") + "/cancel")

    app.openapi_schema = None
    return app


def create_app(**options):
    from project_demo_context_r1.api import create_app as original_app
    return install_routes(original_app(**options))
