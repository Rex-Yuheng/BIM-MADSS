"""Registered Python tools and an explicit owner-gated ECO dispatch seam."""
from __future__ import annotations

import inspect
from pathlib import Path
from typing import Any

import business_read_tools_thickness_r17 as reads
from business_role_registry import load_role_registry, role_for_responsibility


ROLE_LABELS = {
    "project_bim_context": "项目、BIM 与场地上下文",
    "material_component_binding": "材料与构件证据绑定",
    "environmental_assessment": "环境评价",
    "economic_assessment": "经济评价",
    "constraint_evidence_quality": "约束、证据质量与社会诊断",
    "optimisation": "优化",
    "explanation": "结果解释",
}


def business_registry(*, workspace: Path) -> dict[str, Any]:
    registry = load_role_registry(workspace)
    tools = []
    for name, responsibility in reads.TOOL_RESPONSIBILITIES.items():
        fn = getattr(reads, name)
        tools.append({"tool_name": name, "role_id": role_for_responsibility(
            responsibility, registry=registry), "responsibility_id": responsibility,
            "python_signature": str(inspect.signature(fn)),
            "allowed_effects": {**reads.NO_NEW_EFFECTS,
                **({"ECO_called": "current_owner_qualified_calculation_only",
                    "original_owner_method_called": "original_ECO_owner_only"} if name == "execute_eco_project" else {})},
            "ECO_calculation": "current_owner_qualified_only" if name == "execute_eco_project" else "not_performed",
            "interface": "ordinary_keyword_only_python_function"})
    return {**registry, "tools": tools,
            "role_labels": ROLE_LABELS, "LLM_dispatch_connected": False,
            "formal_search_enabled": False,
            "registered_tool_count": len(tools),
            "logical_role_count": len(registry["mapping"]),
            "registration_scope": "local_registered_tools_not_owner_authority_activation"}


def run_business_tool(tool_name: str, *, role_id: str, workspace: Path,
                      inputs: dict[str, Any]) -> dict[str, Any]:
    """Check role ownership before invoking one finite public Python tool."""
    responsibility = reads.TOOL_RESPONSIBILITIES.get(tool_name)
    try:
        registry = load_role_registry(workspace)
        if tool_name not in reads.TOOL_RESPONSIBILITIES:
            raise ValueError("UNKNOWN_BUSINESS_TOOL")
        responsibility = reads.TOOL_RESPONSIBILITIES[tool_name]
        if role_for_responsibility(responsibility, registry=registry) != role_id:
            raise ValueError("BUSINESS_TOOL_ROLE_MISMATCH")
        if type(inputs) is not dict:
            raise ValueError("BUSINESS_TOOL_INPUT_OBJECT_REQUIRED")
        fn = getattr(reads, tool_name)
        signature = inspect.signature(fn)
        arguments = dict(inputs)
        if "workspace" in signature.parameters:
            if "workspace" in arguments:
                raise ValueError("CALLER_WORKSPACE_OVERRIDE_REFUSED")
            arguments["workspace"] = workspace
        signature.bind(**arguments)
        result = fn(**arguments)
        if type(result) is not dict or result.get("tool") != tool_name:
            raise ValueError("BUSINESS_TOOL_OUTPUT_IDENTITY_MISMATCH")
        if result.get("responsibility_id") != responsibility:
            raise ValueError("BUSINESS_TOOL_OUTPUT_RESPONSIBILITY_MISMATCH")
        if result.get("status") not in ("ok", "unavailable"):
            raise ValueError("BUSINESS_TOOL_OUTPUT_STATUS_MISMATCH")
        if not reads.business_effects_valid(tool_name, result.get("effects")):
            raise ValueError("BUSINESS_TOOL_EFFECT_BOUNDARY_MISMATCH")
        return {**result, "role_id": role_id, "registered_tool_invoked": True}
    except Exception as error:
        return {"tool": tool_name, "role_id": role_id, "responsibility_id": responsibility,
                "status": "unavailable",
                "reason": str(error), "exception_type": type(error).__name__,
                "blocking_scope": tool_name, "effects": {**reads.NO_NEW_EFFECTS,
                    **({"ECO_called": False} if tool_name == "execute_eco_project" else {})},
                "registered_tool_invoked": False}


def consume_registered_business(*, workspace: Path, display_url: str,
                                projection_sha256: str,
                                context: dict | None = None,
                                execute_eco: bool = False,
                                project_inputs: dict | None = None,
                                thickness_inputs: dict | None = None) -> dict:
    registry = business_registry(workspace=workspace)

    def dispatch(*, tool_name, responsibility_id, inputs):
        expected = reads.TOOL_RESPONSIBILITIES.get(tool_name)
        if expected != responsibility_id:
            raise ValueError("REGISTERED_RESPONSIBILITY_MISMATCH")
        return run_business_tool(tool_name, role_id=role_for_responsibility(
            responsibility_id, registry=registry), workspace=workspace, inputs=inputs)

    from autonomous_business_scheduler_thickness_r17 import run_autonomous_read_cycle
    cycle = run_autonomous_read_cycle(workspace=workspace, display_url=display_url,
        projection_sha256=projection_sha256, context=context, dispatch=dispatch,
        execute_eco=execute_eco, project_inputs=project_inputs, thickness_inputs=thickness_inputs)
    return {**cycle, "registration_source": registry["source_pin"],
            "role_mapping": registry["mapping"],
            "provider_execution": "not_requested_LLM_interface_only",
            "formal_search_enabled": False}
