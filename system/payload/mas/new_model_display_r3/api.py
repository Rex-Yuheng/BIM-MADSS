"""Two fixed ECO routes; the original multiwall API owns the one lifespan.

GET transports published owner cache bytes. Only the explicit, closed POST
requests the owning cost tool; neither route constructs a Store or derives fees.
"""
from __future__ import annotations

import asyncio
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from fastapi import HTTPException, Query, Request as ASGIRequest
from fastapi.responses import Response
from pydantic import Field

from new_model_display_r2.api import create_app as create_multiwall_app
from new_model_display_r2.api import NoRedirect, OWNER_BASE, LIMIT, WallCommand, canonical

WALL_PATTERN = r"^[A-Za-z0-9_.:-]{1,160}$"


class EcoCommand(WallCommand):
    expected_preparation_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    expected_current_design_result_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


def owner_eco_http(*, wall_unique_id=None, raw=None):
    if raw is None:
        if type(wall_unique_id) is not str or re.fullmatch(WALL_PATTERN, wall_unique_id) is None:
            raise ValueError("CURRENT_DESIGN_ECO_EXACT_WALL_REQUIRED")
        path = "/current-design/eco.json?" + urlencode({"wall_unique_id": wall_unique_id})
        method = "GET"
    else:
        if type(raw) is not bytes or wall_unique_id is not None or not 0 < len(raw) <= 2048:
            raise ValueError("CURRENT_DESIGN_ECO_CLOSED_COMMAND_REQUIRED")
        path, method = "/current-design/eco/execute", "POST"
    request = Request(OWNER_BASE + path, data=raw, method=method,
        headers={"Accept": "application/json", **({"Content-Type": "application/json"} if raw else {})})
    try:
        response = build_opener(NoRedirect()).open(request, timeout=3 if method == "GET" else 180)
    except HTTPError as error:
        response = error
    with response:
        body = response.read(LIMIT + 1)
        if len(body) > LIMIT or not response.headers.get("Content-Type", "").startswith("application/json"):
            raise ValueError("CURRENT_DESIGN_ECO_OWNER_JSON_REQUIRED")
        if type(json.loads(body)) is not dict:
            raise ValueError("CURRENT_DESIGN_ECO_OWNER_OBJECT_REQUIRED")
        return response.code, body


def install_eco_routes(app):
    @app.get("/api/current-design/eco")
    async def read_cost(request: ASGIRequest, wall_unique_id: str = Query(pattern=WALL_PATTERN)):
        if list(request.query_params.multi_items()) != [("wall_unique_id", wall_unique_id)]:
            raise HTTPException(422, "CURRENT_DESIGN_ECO_CLOSED_READ_QUERY_REQUIRED")
        try:
            status, raw = await asyncio.to_thread(owner_eco_http, wall_unique_id=wall_unique_id)
        except Exception as error:
            raise HTTPException(503, "CURRENT_DESIGN_ECO_OWNER_UNAVAILABLE") from error
        return Response(raw, status_code=status, media_type="application/json", headers={"Cache-Control": "no-store"})

    @app.post("/api/current-design/eco/execute")
    async def execute_cost(request: ASGIRequest, command: EcoCommand):
        if request.query_params:
            raise HTTPException(422, "CURRENT_DESIGN_ECO_CLOSED_COMMAND_QUERY_REQUIRED")
        try:
            status, raw = await asyncio.to_thread(owner_eco_http, raw=canonical(command.model_dump()))
        except Exception as error:
            raise HTTPException(503, "CURRENT_DESIGN_ECO_OWNER_UNAVAILABLE") from error
        return Response(raw, status_code=status, media_type="application/json", headers={"Cache-Control": "no-store"})

    return app


def create_app(**options):
    return install_eco_routes(create_multiwall_app(**options))
