"""Bounded multiwall presentation routes on the same original API application."""
from __future__ import annotations

import asyncio
import json
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from fastapi import HTTPException, Query, Request as ASGIRequest
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from eco_persistence_api_r1 import create_app as create_original_app
from new_model_display_r1.api import NoRedirect, OWNER_BASE, LIMIT, unavailable, project_read_transport
from new_model_display_r1.projection import canonical
from .projection import project_collection

ROUTES = {"read": "/current-design.json", "collection": "/current-design/collection.json",
    "capture": "/current-design/capture", "execute": "/current-design/execute",
    "freeze": "/current-design/freeze"}


def owner_http(operation="read", raw=None, *, wall_unique_id=None):
    read = operation in ("read", "collection")
    if operation not in ROUTES or read != (raw is None) or wall_unique_id is not None and operation != "read":
        raise ValueError("CURRENT_DESIGN_FIXED_OWNER_OPERATION_REQUIRED")
    path = ROUTES[operation]
    if wall_unique_id is not None:
        path += "?" + urlencode({"wall_unique_id": wall_unique_id})
    request = Request(OWNER_BASE + path, data=raw, method="GET" if read else "POST",
        headers={"Accept": "application/json", **({"Content-Type": "application/json"} if not read else {})})
    try:
        response = build_opener(NoRedirect()).open(request, timeout=3 if read else 180)
    except HTTPError as error:
        response = error
    with response:
        body = response.read(LIMIT + 1)
        if len(body) > LIMIT or not response.headers.get("Content-Type", "").startswith("application/json"):
            raise ValueError("CURRENT_DESIGN_OWNER_JSON_TRANSPORT_INVALID")
        json.loads(body)
        return response.code, body


class WallCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(pattern=r"^[A-Za-z0-9_.:-]{1,160}$")
    wall_unique_id: str = Field(pattern=r"^[A-Za-z0-9_.:-]{1,160}$")


class ExecuteCommand(WallCommand):
    expected_preparation_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class FreezeCommand(WallCommand):
    expected_current_design_result_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


def install_routes(app):
    @app.get("/api/current-design/collection")
    async def read_collection():
        try:
            status, raw = await asyncio.to_thread(owner_http, "collection")
            result = project_collection(json.loads(raw))
            return JSONResponse(result, status_code=status, headers={"Cache-Control": "no-store"})
        except Exception as error:
            reason = str(error) if str(error).startswith(("WALL_", "CURRENT_DESIGN_")) else "CURRENT_DESIGN_OWNER_UNAVAILABLE"
            return JSONResponse(unavailable(reason), status_code=503, headers={"Cache-Control": "no-store"})

    @app.get("/api/current-design")
    async def read_current(request: ASGIRequest,
            wall_unique_id: str | None = Query(default=None, pattern=r"^[A-Za-z0-9_.:-]{1,160}$")):
        keys = list(request.query_params.multi_items())
        if keys and (len(keys) != 1 or keys[0][0] != "wall_unique_id"):
            raise HTTPException(422, "MULTIWALL_CLOSED_READ_QUERY_REQUIRED")
        try:
            status, raw = await asyncio.to_thread(owner_http, "read", wall_unique_id=wall_unique_id)
            return JSONResponse(project_read_transport(json.loads(raw)), status_code=status,
                                headers={"Cache-Control": "no-store"})
        except Exception as error:
            reason = str(error) if str(error).startswith("CURRENT_DESIGN_") else "CURRENT_DESIGN_OWNER_UNAVAILABLE"
            return JSONResponse(unavailable(reason), status_code=503, headers={"Cache-Control": "no-store"})

    @app.post("/api/current-design/capture")
    async def capture(request: ASGIRequest):
        if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
            raise HTTPException(415, "CURRENT_DESIGN_NATIVE_CAPTURE_JSON_REQUIRED")
        chunks, size = [], 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > LIMIT:
                raise HTTPException(413, "CURRENT_DESIGN_CAPTURE_TOO_LARGE")
            chunks.append(chunk)
        raw = b"".join(chunks)
        if not raw:
            raise HTTPException(422, "CURRENT_DESIGN_NATIVE_CAPTURE_REQUIRED")
        try:
            status, response = await asyncio.to_thread(owner_http, "capture", raw)
        except Exception as error:
            raise HTTPException(503, "CURRENT_DESIGN_OWNER_UNAVAILABLE") from error
        return Response(response, status_code=status, media_type="application/json", headers={"Cache-Control": "no-store"})

    async def send_command(operation, command):
        try:
            status, raw = await asyncio.to_thread(owner_http, operation, canonical(command.model_dump()))
        except Exception as error:
            raise HTTPException(503, "CURRENT_DESIGN_OWNER_UNAVAILABLE") from error
        return Response(raw, status_code=status, media_type="application/json", headers={"Cache-Control": "no-store"})

    @app.post("/api/current-design/execute")
    async def execute(command: ExecuteCommand):
        return await send_command("execute", command)

    @app.post("/api/current-design/freeze")
    async def freeze(command: FreezeCommand):
        return await send_command("freeze", command)

    return app


def create_app(**options):
    return install_routes(create_original_app(**options))
