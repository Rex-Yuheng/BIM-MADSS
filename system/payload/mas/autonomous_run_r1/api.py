"""Install one POST route on the parent's existing application/lifespan."""
from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from production_owner_bridge_r1.core import Refusal, document, need
from .service import SCHEMA, WALL_UID_PATTERN, run_cycle

ROUTE = "/api/project-assessment/autonomous-run"


class AutonomousRunInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    mode_id: Literal["material_mode"]
    wall_unique_id: str = Field(pattern=WALL_UID_PATTERN)


def install_routes(app):
    need(not any(getattr(route, "path", None) == ROUTE for route in app.router.routes),
         "AUTONOMOUS_RUN_ROUTE_ALREADY_INSTALLED")

    @app.post(ROUTE, openapi_extra={"requestBody": {"required": True, "content": {
        "application/json": {"schema": AutonomousRunInput.model_json_schema()}}}})
    async def autonomous(request: Request):
        if request.query_params:
            raise HTTPException(422, "AUTONOMOUS_RUN_CLOSED_QUERY_REQUIRED")
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise HTTPException(422, "AUTONOMOUS_RUN_JSON_BODY_REQUIRED")
        try:
            raw = await request.body()
            need(len(raw) <= 2048, "AUTONOMOUS_RUN_BOUNDED_TWO_FIELD_BODY_REQUIRED")
            command = AutonomousRunInput.model_validate(document(raw))
        except (ValueError, UnicodeDecodeError, ValidationError) as error:
            raise HTTPException(422, getattr(error, "code", "AUTONOMOUS_RUN_STRICT_TWO_FIELD_BODY_REQUIRED")) from error
        try:
            value = await asyncio.to_thread(run_cycle, **command.model_dump())
        except Refusal as error:
            value = {"schema_version": SCHEMA, "status": "unavailable", "reason": error.code,
                **command.model_dump(), "scientific_ready": False, "fixture_only": False}
        return JSONResponse(value, headers={"Cache-Control": "no-store"})

    app.state.autonomous_run_source = {"entry": "autonomous_run_r1.api.install_routes",
        "existing_application_and_lifespan_retained": True, "new_Store_constructors": 0,
        "formal_solver_run": False, "LLM_execution": False}
    app.openapi_schema = None
    return app
