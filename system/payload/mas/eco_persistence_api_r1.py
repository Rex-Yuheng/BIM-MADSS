"""Standard ASGI extension for original-Store ECO readback.

The accepted R5 API stays byte-identical. GET restores only an observation read
from the sole owner's Store transport; neither startup nor GET calculates ECO.
"""
from __future__ import annotations

import asyncio
import copy
import hashlib
import json
from typing import Literal
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fastapi import HTTPException
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.base import BaseHTTPMiddleware

from project_context_api import create_app as create_original_app
from path_b_start_freeze_r1.http_persistence_r1 import READ_SCHEMA, SAVE_SCHEMA


OWNER_BASE = "http://127.0.0.1:44929"
MAX_OWNER_BYTES = 4 * 1024 * 1024


def owner_eco_http(*, command=None):
    raw = None if command is None else json.dumps(command, ensure_ascii=False,
        allow_nan=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    request = Request(OWNER_BASE + ("/eco-result.json" if command is None else "/eco-result/save"),
        data=raw, method="GET" if command is None else "POST",
        headers={"Accept": "application/json", **({"Content-Type": "application/json"} if raw else {})})
    try:
        response = urlopen(request, timeout=3 if command is None else 50)
    except HTTPError as error:
        response = error
    with response:
        body = response.read(MAX_OWNER_BYTES + 1)
        if (len(body) > MAX_OWNER_BYTES or
                not response.headers.get("Content-Type", "").startswith("application/json")):
            raise ValueError("ORIGINAL_STORE_ECO_READ_TRANSPORT_INVALID")
        value = json.loads(body)
        if command is None and value.get("schema_version") != READ_SCHEMA:
            raise ValueError("ORIGINAL_STORE_ECO_READ_SCHEMA_INVALID")
        return response.code, body


def unavailable_persistence(reason):
    return {"status": "unavailable", "reason": reason, "read_only": True,
            "read_starts_calculation": False, "Store_written": False}


def project_eco_readback(base, saved, *, context_id, current_freeze_id):
    """Project a validated stored observation; keep current and missing scopes.

    ``saved`` is exclusively the owner's published read transport. Its original
    byte string, hash, context and freeze are checked before values are exposed.
    """
    result = copy.deepcopy(base)
    if not isinstance(saved, dict) or saved.get("schema_version") != READ_SCHEMA:
        result["persistence"] = unavailable_persistence("ORIGINAL_STORE_ECO_READ_UNAVAILABLE")
        return result
    if saved.get("status") not in ("saved", "restored"):
        result["persistence"] = {**unavailable_persistence(saved.get("reason") or
            "ORIGINAL_STORE_ECO_RESULT_NOT_SAVED"),
            "status": "not_saved" if saved.get("status") == "not_saved" else "unavailable"}
        return result
    metadata = {key: copy.deepcopy(saved.get(key)) for key in (
        "freeze_id", "project_context_id", "result_id", "result_sha256", "stored_bytes",
        "owner_store_identity", "persistence_qualification_ref", "observed_at")}
    effects = saved.get("effects", {})
    raw_text = saved.get("original_result_raw_utf8")
    if (type(raw_text) is not str or effects.get("read_only") is not True or
            effects.get("request_triggers_owner_read") is not False or
            any(effects.get(key) is not False for key in ("ECO_called", "ENV_called", "Host_called"))):
        result["persistence"] = unavailable_persistence("ORIGINAL_STORE_ECO_READ_EFFECTS_INVALID")
        return result
    raw = raw_text.encode("utf-8")
    if (len(raw) != saved.get("stored_bytes") or
            hashlib.sha256(raw).hexdigest() != saved.get("result_sha256") or
            saved.get("result_id") != saved.get("result_sha256")):
        result["persistence"] = unavailable_persistence("ORIGINAL_STORE_ECO_RAW_INTEGRITY_INVALID")
        return result
    try:
        original = json.loads(raw)
    except (UnicodeError, ValueError):
        result["persistence"] = unavailable_persistence("ORIGINAL_STORE_ECO_RAW_JSON_INVALID")
        return result
    if (saved.get("fixture_only") is not False or original.get("fixture_only") is not False or
            original.get("project_context_id") != saved.get("project_context_id") or
            original.get("current_project_context_id") != saved.get("project_context_id") or
            original.get("context_matches_current") is not True or
            original.get("schema_version") != "mas-eco-project-cost-execution/0.1-source"):
        result["persistence"] = unavailable_persistence("ORIGINAL_STORE_ECO_IDENTITY_INVALID")
        return result
    if (saved.get("project_context_id") != context_id or
            saved.get("freeze_id") != current_freeze_id or current_freeze_id is None):
        # The legacy in-memory DTO has no assessment-freeze binding. Retaining
        # its numbers here would imply they belong to a changed current freeze.
        # Preserve that observation as history; a different run ID alone does
        # not establish a new qualified freeze. With the same bound freeze the
        # newer explicit run remains current in the branch below.
        previous = result
        result = {"schema_version": base.get("schema_version", "mas-eco-dispatch-state/1.0"),
            "status": "stale", "reason": "ORIGINAL_STORE_ECO_CONTEXT_OR_FREEZE_CHANGED",
            "ECO_calculated": False, "ECO_value": None, "ECO_NPV_value": None,
            "unit": "EUR", "execution_requested": False, "scientific_ready": False,
            "result_sealed": False, "current_project_context_id": context_id,
            "context_matches_current": False, "read_starts_calculation": False,
            "blocking_reasons": ["ORIGINAL_STORE_ECO_CONTEXT_OR_FREEZE_CHANGED"],
            "previous_observation": previous}
        if isinstance(base.get("scope_results"), dict):
            result["scope_results"] = {key: {"status": "unavailable",
                "reason": "ORIGINAL_STORE_ECO_CONTEXT_OR_FREEZE_CHANGED", "calculated": False,
                "ECO_calculated": False, "value_lexeme": None, "amount_real_lexeme": None,
                "npv_value_lexeme": None, "unit": "EUR"} for key in base["scope_results"]}
        result["persistence"] = {**metadata, **unavailable_persistence(
            "ORIGINAL_STORE_ECO_CONTEXT_OR_FREEZE_CHANGED"), "status": "stale"}
        return result
    # A newer explicit in-memory assessment remains current. A stored earlier
    # observation cannot overwrite it merely because it is available to read.
    current_run = base.get("run_id")
    current_executed = base.get("execution_requested") is True
    if current_executed and current_run and current_run != original.get("run_id"):
        result["persistence"] = {**metadata, **unavailable_persistence(
            "CURRENT_ECO_RUN_NOT_SAVED"), "status": "not_saved"}
        return result
    restored = not current_executed
    if restored:
        result = copy.deepcopy(original)
    result["persistence"] = {**metadata, "status": "restored" if restored else "saved",
        "reason": None, "read_only": True, "read_starts_calculation": False,
        "Store_written": False, "result_original_precision_preserved": True,
        "observation_compute_time": original.get("observed_at"),
        "restored_from_same_original_Store": restored,
        "effects_since_restore": {"ECO_called": False, "ENV_called": False,
                                  "Host_called": False, "Store_written": False}}
    return result


class SaveCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["mas-original-store-eco-save-command/1.0"] = SAVE_SCHEMA
    request_id: str = Field(pattern=r"^[A-Za-z0-9_.:-]{1,160}$")
    freeze_id: str = Field(pattern=r"^[a-f0-9]{64}$")
    project_context_id: str = Field(pattern=r"^project-context-sha256:[a-f0-9]{64}$")
    result_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


def create_app(**options):
    app = create_original_app(**options)
    runtime = app.state.project_runtime

    class ECOReadbackMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            response = await call_next(request)
            if (request.method != "GET" or response.status_code != 200 or request.url.path not in (
                    "/api/eco/status", "/api/business-status")):
                return response
            chunks = []
            size = 0
            async for chunk in response.body_iterator:
                size += len(chunk)
                if size > 16 * 1024 * 1024:
                    return JSONResponse({"status": "unavailable",
                        "detail": "ECO_READBACK_API_BODY_TOO_LARGE"}, status_code=503)
                chunks.append(chunk)
            body = json.loads(b"".join(chunks))
            try:
                _, saved_raw = await asyncio.to_thread(owner_eco_http)
                saved = json.loads(saved_raw)
            except Exception as error:
                saved = {"schema_version": READ_SCHEMA, "status": "unavailable",
                    "reason": str(error) if str(error).startswith("ORIGINAL_STORE_")
                        else "ORIGINAL_STORE_ECO_READ_TRANSPORT_UNAVAILABLE"}
            if request.url.path == "/api/business-status":
                freeze_id = body.get("current_path_b_freeze", {}).get("freeze_id")
                body["eco_calculation"] = project_eco_readback(body.get("eco_calculation", {}), saved,
                    context_id=runtime.state.get("context_id"), current_freeze_id=freeze_id)
                body["eco_result_persistence"] = body["eco_calculation"]["persistence"]
            else:
                from path_b_start_freeze_r1.client import current_freeze
                frozen = await asyncio.to_thread(current_freeze)
                body = project_eco_readback(body, saved, context_id=runtime.state.get("context_id"),
                    current_freeze_id=frozen.get("freeze_id"))
            headers = {key: value for key, value in response.headers.items()
                if key.lower() not in ("content-length", "content-type")}
            headers["Cache-Control"] = "no-store"
            return JSONResponse(body, status_code=response.status_code, headers=headers)

    app.add_middleware(ECOReadbackMiddleware)

    @app.post("/api/eco/persist")
    async def persist_eco(command: SaveCommand):
        if command.project_context_id != runtime.state.get("context_id"):
            raise HTTPException(409, "ECO_SAVE_PROJECT_CONTEXT_CHANGED")
        try:
            status, raw = await asyncio.to_thread(owner_eco_http, command=command.model_dump())
        except Exception as error:
            raise HTTPException(503, "ORIGINAL_STORE_ECO_SAVE_TRANSPORT_UNAVAILABLE") from error
        return Response(content=raw, status_code=status, media_type="application/json")

    return app
