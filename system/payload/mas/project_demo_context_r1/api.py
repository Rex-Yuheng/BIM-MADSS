"""Demo context and dormant explanation routes on the one existing app."""
from __future__ import annotations
import asyncio
import uuid
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from fastapi import HTTPException, Request as ASGIRequest
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from regional_project_context_r1 import DemoProjectContext
from explanation_llm_interfaces_r1 import prepare_explanation
from .contracts import CONTEXT_SCHEMA, READ_SCHEMA, LEGACY_READ_SCHEMA, SAVE_SCHEMA, canonical, document, sha, unavailable

from application_endpoints_r1 import current_owner_endpoint
OWNER = current_owner_endpoint()["base_url"]


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def owner_request(*, raw=None):
    request = Request(OWNER + ("/project-context-demo.json" if raw is None else "/project-context-demo/save"),
        data=raw, method="GET" if raw is None else "POST", headers={"Accept": "application/json",
        **({"Content-Type": "application/json"} if raw is not None else {})})
    try:
        response = build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=4 if raw is None else 50)
    except HTTPError as error:
        response = error
    except (URLError, OSError, TimeoutError):
        return 503, unavailable("DEMO_CONTEXT_ORIGINAL_OWNER_TRANSPORT_UNAVAILABLE")
    with response:
        body = response.read(256 * 1024 + 1)
        if len(body) > 256 * 1024 or response.headers.get_content_type() != "application/json":
            return 503, unavailable("DEMO_CONTEXT_BOUNDED_OWNER_JSON_REQUIRED")
        value = document(body)
        if type(value) is not dict or value.get("schema_version") not in (READ_SCHEMA, LEGACY_READ_SCHEMA):
            return 503, unavailable("DEMO_CONTEXT_ORIGINAL_OWNER_ROUTE_NOT_INSTALLED")
        if value["schema_version"] == LEGACY_READ_SCHEMA:
            value = {**value, "complete": False, "new_cost_execution_eligible": False,
                     "historical_context_preserved": True, "reason": "NEW_TWO_PHASE_CONTEXT_REVISION_REQUIRED"}
        return response.code, value


class DemoContextInput(DemoProjectContext):
    regional_price_selection: dict | None = None


class ExplanationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: str
    model: str = Field(min_length=1)
    input_text: str = Field(min_length=1, max_length=262144)
    instructions: str | None = None
    max_output_tokens: int | None = Field(default=None, gt=0, strict=True)
    thread_id: str | None = None


def install_routes(app):
    runtime = app.state.project_runtime

    @app.get("/api/project-context-demo")
    async def read_context(request: ASGIRequest):
        if request.query_params:
            raise HTTPException(422, "DEMO_CONTEXT_CLOSED_READ_QUERY_REQUIRED")
        status, value = await asyncio.to_thread(owner_request)
        # A legacy input can prefill a new draft. Its original identity/bytes
        # are retained separately and are never relabelled as a stored revision.
        legacy = runtime.state.get("context")
        if value.get("context") is None and type(legacy) is dict:
            try:
                data = DemoProjectContext.model_validate(legacy).model_dump()
            except (KeyError, ValueError):
                pass
            else:
                value.update(status="draft_requires_owner_save", context=data, complete=False, missing_fields=[],
                    new_cost_execution_eligible=False, reason="NEW_TWO_PHASE_CONTEXT_REVISION_REQUIRED",
                    context_id="project-context-demo-sha256:" + sha(canonical(data)),
                    legacy_context_ref={"context_id": runtime.state.get("context_id"), "original_context_retained": True},
                    owner_reason=value.get("reason"), original_store_persisted=False)
                status = 200
        value["schema_version"] = CONTEXT_SCHEMA
        value["owner_schema_version"] = READ_SCHEMA
        value["files"] = [row for row in runtime.state.get("files", []) if row.get("document_role") != "reference_literature"]
        return JSONResponse(value, status_code=status, headers={"Cache-Control": "no-store"})

    @app.post("/api/project-context-demo")
    async def save_context(request: ASGIRequest, submitted: DemoContextInput):
        if request.query_params:
            raise HTTPException(422, "DEMO_CONTEXT_CLOSED_SAVE_QUERY_REQUIRED")
        _, current = await asyncio.to_thread(owner_request)
        body = submitted.model_dump()
        selection = body.pop("regional_price_selection")
        cmd = {"schema_version": SAVE_SCHEMA, "request_id": "demo-context-" + uuid.uuid4().hex,
               "expected_context_revision_id": current.get("context_revision_id"),
               "context": body, "regional_price_selection": selection}
        from .contracts import command
        try:
            raw = canonical(command(cmd))
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        status, result = await asyncio.to_thread(owner_request, raw=raw)
        result["schema_version"] = CONTEXT_SCHEMA
        result["owner_schema_version"] = READ_SCHEMA
        result["files"] = [row for row in runtime.state.get("files", []) if row.get("document_role") != "reference_literature"]
        return JSONResponse(result, status_code=status, headers={"Cache-Control": "no-store"})

    @app.post("/api/explanation/providers/prepare")
    async def prepare(command: ExplanationInput):
        try:
            return prepare_explanation(**command.model_dump())
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    app.state.demo_context_source = {"entry": "project_demo_context_r1.api.install_routes",
        "construction_year_required": False, "year_index_execution": False,
        "separate_original_scientific_contexts_preserved": True, "LLM_execution": False}
    from autonomous_run_r1.api import install_routes as install_autonomous_routes
    install_autonomous_routes(app)
    app.openapi_schema = None
    return app


def create_app(**options):
    from production_owner_bridge_r1.api import create_app as owner_bridge_app
    return install_routes(owner_bridge_app(**options))
