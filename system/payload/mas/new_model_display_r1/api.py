"""Current-design HTTP successor of the existing project API.

Only the serial original owner accepts calculations and freezes. This API
copies its published original bytes; GET never starts a calculation or Store.
"""
from __future__ import annotations

import asyncio
import copy
import hashlib
import json
from typing import Literal
from urllib.error import HTTPError
from urllib.request import Request, HTTPRedirectHandler, build_opener

from fastapi import HTTPException, Request as ASGIRequest
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from eco_persistence_api_r1 import create_app as create_original_app
from material_dimension_identity_r1 import mask_display_for_dimension
from .projection import canonical, project_current_design

from application_endpoints_r1 import current_owner_endpoint
OWNER_BASE = current_owner_endpoint()["base_url"]
LIMIT = 16 * 1024 * 1024
ROUTES = {"read": "/current-design.json", "capture": "/current-design/capture",
          "execute": "/current-design/execute", "freeze": "/current-design/freeze"}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def owner_http(operation="read", raw=None):
    if operation not in ROUTES or (operation == "read") != (raw is None):
        raise ValueError("CURRENT_DESIGN_FIXED_OWNER_OPERATION_REQUIRED")
    request = Request(OWNER_BASE + ROUTES[operation], data=raw,
        method="GET" if operation == "read" else "POST",
        headers={"Accept": "application/json", **({"Content-Type": "application/json"} if raw is not None else {})})
    try:
        response = build_opener(NoRedirect()).open(request, timeout=3 if operation == "read" else 180)
    except HTTPError as error:
        response = error
    with response:
        body = response.read(LIMIT + 1)
        if len(body) > LIMIT or not response.headers.get("Content-Type", "").startswith("application/json"):
            raise ValueError("CURRENT_DESIGN_OWNER_JSON_TRANSPORT_INVALID")
        json.loads(body)
        return response.code, body


def unavailable(reason):
    return {"schema_version": "mas-current-design-service-state/0.1-source", "status": "unavailable",
        "reason": reason, "display": None, "current_design": None, "preparation": None,
        "read_starts_calculation": False, "effects": {"ENV_called": False, "ECO_called": False,
            "Store_called": False, "Host_called": False, "Start_B_started": False, "LLM_called": False}}


def project_read_transport(value):
    if type(value) is not dict or value.get("schema_version") != "mas-current-design-read-transport/0.1-source":
        raise ValueError("CURRENT_DESIGN_OWNER_READ_SCHEMA_REQUIRED")
    result = unavailable(value.get("reason") or "CURRENT_DESIGN_NOT_CALCULATED")
    qualification = value.get("current_design_qualification")
    owner_unavailable = value.get("status") == "unavailable" or (type(qualification) is dict and
        qualification.get("eligibility", {}).get("independent_env_eligible") is False)
    if owner_unavailable:
        # A Native HTTP error must remain compact and typed. Do not replay a
        # historical result into a current complete/green projection or put
        # the full geometry/source dossier in the legacy client's error text.
        thickness = value.get("material_thickness_applicability")
        result.update(reason=value.get("reason") or (qualification.get("reason") if type(qualification) is dict else None) or
            "CURRENT_DESIGN_CURRENT_USE_NOT_QUALIFIED", wall_unique_id=value.get("wall_unique_id") or
            (thickness.get("wall_unique_id") if type(thickness) is dict else None),
            capture_pin=copy.deepcopy(value.get("capture_pin")), owner_pin=copy.deepcopy(value.get("owner_pin")),
            current_design_qualification=copy.deepcopy(qualification))
        return result
    result["preparation"] = value.get("preparation")
    result["status"] = value.get("status", "unavailable")
    result["material_thickness_applicability"] = copy.deepcopy(value.get("material_thickness_applicability"))
    result["material_dimension_identity"] = copy.deepcopy(value.get("material_dimension_identity"))
    result["current_design_qualification"] = copy.deepcopy(qualification)
    if value.get("owner_raw_utf8") is None:
        return result
    originals = {}
    for name in ("capture", "owner"):
        raw_text, pin = value.get(name + "_raw_utf8"), value.get(name + "_pin", {})
        if type(raw_text) is not str:
            raise ValueError("CURRENT_DESIGN_ORIGINAL_READ_BYTES_REQUIRED")
        raw = raw_text.encode("utf-8")
        if len(raw) != pin.get("bytes") or hashlib.sha256(raw).hexdigest() != pin.get("sha256"):
            raise ValueError("CURRENT_DESIGN_ORIGINAL_READ_PIN_MISMATCH")
        originals[name] = raw
    owner = json.loads(originals["owner"])
    display = project_current_design(capture_raw=originals["capture"], owner_raw=originals["owner"])
    dimension = result["material_dimension_identity"]
    if type(dimension) is not dict or dimension.get("schema_version") != "mas-current-design-material-dimension-identity/0.1-source":
        raise ValueError("CURRENT_DESIGN_MATERIAL_DIMENSION_DTO_REQUIRED")
    display = mask_display_for_dimension(display, dimension)
    return {**result, "status": display["status"], "reason": None,
        "current_design": owner, "display": display,
        "capture_raw_utf8": originals["capture"].decode("utf-8"),
        "capture_pin": value["capture_pin"], "owner_pin": value["owner_pin"],
        "read_starts_calculation": False}


class ExecuteCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(pattern=r"^[A-Za-z0-9_.:-]{1,160}$")
    expected_preparation_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class FreezeCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(pattern=r"^[A-Za-z0-9_.:-]{1,160}$")
    expected_current_design_result_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


def install_routes(app):
    @app.get("/api/current-design")
    async def read_current():
        try:
            status, raw = await asyncio.to_thread(owner_http)
            value = project_read_transport(json.loads(raw))
            return JSONResponse(value, status_code=status, headers={"Cache-Control": "no-store"})
        except Exception as error:
            reason = str(error) if str(error).startswith("CURRENT_DESIGN_") else "CURRENT_DESIGN_OWNER_UNAVAILABLE"
            return JSONResponse(unavailable(reason), status_code=503, headers={"Cache-Control": "no-store"})

    @app.post("/api/current-design/capture")
    async def prepare_current(request: ASGIRequest):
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
            status, response = await asyncio.to_thread(owner_http, operation, canonical(command.model_dump()))
        except Exception as error:
            raise HTTPException(503, "CURRENT_DESIGN_OWNER_UNAVAILABLE") from error
        return Response(response, status_code=status, media_type="application/json", headers={"Cache-Control": "no-store"})

    @app.post("/api/current-design/execute")
    async def execute_current(command: ExecuteCommand):
        return await send_command("execute", command)

    @app.post("/api/current-design/freeze")
    async def freeze_current(command: FreezeCommand):
        return await send_command("freeze", command)

    return app


def create_app(**options):
    return install_routes(create_original_app(**options))
