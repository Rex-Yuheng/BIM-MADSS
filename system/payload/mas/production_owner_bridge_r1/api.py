"""Install new read/dispatch routes on the one existing ASGI application.

The factory retains the original API lifespan, project-input runtime, gated
current-design commands and original owner/Store. It starts no server and
constructs no scientific Store. Root decides whether to install this Source.
"""
from __future__ import annotations

import asyncio
import importlib
import importlib.util
from pathlib import Path

from fastapi import HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from .core import NO_EFFECTS, need, pin
from .projection import read_observation
from .public_view import public_observation
from .scheduler import run_cycle
from .tools import dispatch_tool, registry_view


def bounds_module():
    try:
        module = importlib.import_module("assessment_bounds_r1.assessment_bounds")
    except ModuleNotFoundError as error:
        # Only the exact sibling bounded Source is available before installation.
        # This fallback selects code, never data, a release or a scientific owner.
        here = Path(__file__).resolve()
        if here.parents[2].name != "source" or error.name not in ("assessment_bounds_r1", "assessment_bounds_r1.assessment_bounds"):
            raise
        path = here.parents[4] / "assessment_bounds/src/__init__.py"
        spec = importlib.util.spec_from_file_location("assessment_bounds_r1", path,
            submodule_search_locations=[str(path.parent)])
        import sys
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        module = importlib.import_module("assessment_bounds_r1.assessment_bounds")
    need(pin(Path(module.__file__).read_bytes()) == {"bytes": 48469,
        "sha256": "71950a905e312d84895b7fecb076a2ace98d6c943916c87d3eb0734ebcb478eb"},
        "OWNER_BRIDGE_EXACT_ASSESSMENT_BOUNDS_SOURCE_REQUIRED")
    return module


def observation_envelope(*, mode_id="material_mode", workflow_path="path_a", wall_unique_id=None):
    # Only this existing read operation opens a diagnostic scope. No new read,
    # request, activation, Store or task is introduced by these stderr spans.
    import sys
    helper = str(Path(__file__).resolve().parents[2] / "standalone_runtime_r1")
    if helper not in sys.path:
        sys.path.insert(0, helper)
    from startup_diagnostics_r1 import diagnostic_scope, phase
    with diagnostic_scope("api_observation"):
        with phase("api.observation_envelope_inclusive"):
            return _observation_envelope(mode_id=mode_id, workflow_path=workflow_path, wall_unique_id=wall_unique_id)


def _observation_envelope(*, mode_id="material_mode", workflow_path="path_a", wall_unique_id=None):
    from startup_diagnostics_r1 import call
    cycle = call("api.run_cycle_inclusive", run_cycle, mode_id=mode_id, workflow_path=workflow_path, wall_unique_id=wall_unique_id,
        target_tasks=["report_references", "display_identity", "SOC_source_collection", "ECO_inputs", "site_climate_context", "new_demo_context",
                      "optimisation_boundary", "LLM_boundary"])
    observation = cycle.get("observation")
    if observation is None:
        observation = {"schema_version": "mas-seven-role-owner-observation/0.1-source-candidate", "mode_id": mode_id,
            "workflow_path": workflow_path, "fixture_only": False, "status": "unavailable",
            "reason": cycle.get("reason"), "component_instances": [], "scientific_ready": False}
    result = {"observation": observation, "qualification_dependencies": cycle.get("qualification_dependencies") or {},
        "source_binding_status": (cycle.get("tool_registry") or {}).get("source_binding_status") or
            {"status": "unavailable", "production_bridge_bound": False}}
    try:
        bounds = bounds_module().project_assessment_bounds(observation=result["observation"],
            qualification=result["qualification_dependencies"])
    except Exception as error:
        bounds = {"status": "unavailable", "reason": str(error), "component_instances": [], "scientific_ready": False}
    tools = cycle.get("tool_registry") or {"status": "unavailable", "reason": cycle.get("reason"),
        "tools": [], "registered_tool_count": 8}
    return {"schema_version": "mas-project-assessment-read-envelope/0.1-source-candidate",
        "status": result["observation"]["status"], "observation": public_observation(result["observation"]),
        "bounds": bounds, "tool_registry": tools, "source_binding_status": result["source_binding_status"],
        "client_read": cycle.get("client_read"),
        "read_cycle": {key: cycle.get(key) for key in ("status", "reason", "dependency_graph", "ready_batches",
            "capabilities", "dispatch_summary", "dispatch_mode", "data_access_calls")},
        "Agent_count": 0, "LLM_count": 0, "registered_tools_invoked_by_GET":
            (cycle.get("dispatch_summary") or {}).get("registered_tool_invocations", 0),
        "read_starts_calculation": False, "scientific_ready": False, "effects": dict(NO_EFFECTS)}


class CycleCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    target_tasks: list[str] = Field(min_length=1)
    mode_id: str = "material_mode"
    workflow_path: str = "path_b"
    wall_unique_id: str | None = None
    context: dict | None = None
    project_inputs: dict | None = None
    execution_command: dict | None = None
    thickness_inputs: dict | None = None


class ToolCommand(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    tool_name: str
    role_id: str
    inputs: dict
    mode_id: str = "material_mode"
    workflow_path: str = "path_b"
    wall_unique_id: str | None = None


def install_routes(app):
    existing = {getattr(route, "path", None) for route in app.router.routes}
    routes = {"/api/project-assessment/observation", "/api/project-assessment/run",
        "/api/project-assessment/tool-registry", "/api/project-assessment/tools/dispatch"}
    need(not existing.intersection(routes), "OWNER_BRIDGE_ROUTES_ALREADY_INSTALLED")
    pending_observations = {}

    @app.get("/api/project-assessment/observation")
    async def read(request: Request, mode_id: str = Query(default="material_mode", pattern="^(material_mode|component_mode)$"),
            wall_unique_id: str | None = Query(default=None, pattern=r"^[A-Za-z0-9_.:-]{1,160}$")):
        keys = [key for key, _ in request.query_params.multi_items()]
        if len(keys) != len(set(keys)) or not set(keys).issubset({"mode_id", "wall_unique_id"}):
            raise HTTPException(422, "OWNER_BRIDGE_CLOSED_READ_QUERY_REQUIRED")
        key = (mode_id, "path_a", wall_unique_id)
        task = pending_observations.get(key)
        if task is None or task.done():
            task = asyncio.create_task(asyncio.to_thread(observation_envelope,
                mode_id=mode_id, workflow_path="path_a", wall_unique_id=wall_unique_id))
            pending_observations[key] = task
            def settled(done):
                if pending_observations.get(key) is done:
                    pending_observations.pop(key)
                if not done.cancelled():
                    done.exception()
            task.add_done_callback(settled)
        # One disconnected observer cannot cancel the original finite read.
        return await asyncio.shield(task)

    @app.get("/api/project-assessment/tool-registry")
    async def tools():
        return await asyncio.to_thread(registry_view)

    @app.post("/api/project-assessment/run")
    async def run(command: CycleCommand):
        return await asyncio.to_thread(run_cycle, **command.model_dump())

    @app.post("/api/project-assessment/tools/dispatch")
    async def dispatch(command: ToolCommand):
        return await asyncio.to_thread(dispatch_tool, **command.model_dump())

    app.state.production_owner_bridge_source = {"status": "source_candidate_root_installation_required",
        "entry": "production_owner_bridge_r1.api.install_routes", "same_original_application": True,
        "new_Store_constructor_calls": 0, "formal_search_enabled": False, "LLM_execution": "interface_only"}
    app.openapi_schema = None
    return app


def create_app(**options):
    """Successor entry: retain the original single application and lifespan."""
    from new_model_display_r3.api import create_app as original_app
    return install_routes(original_app(**options))
