"""Requested-target closure over the existing task catalogue, without an LLM.

Quality consumes a cost observation, never a hidden calculation dependency.
Path A calls the read port directly and does not enter this role dispatcher.
"""
from __future__ import annotations

import copy
from graphlib import TopologicalSorter

import business_read_tools_thickness_r17 as original
import autonomous_business_scheduler_thickness_r17 as legacy
from business_role_registry import load_role_registry, role_for_responsibility
from common_base_read_r1.adapter import read_common_base, read_common_base_fixture
from common_base_read_r1.contracts import FIXTURE_CLASS, need, validate_request
from .data_access import LocalDataAccess, checked_access, fixture_access
from .tool_adapter import dispatch_tool


def dependency_closure(target_tasks):
    need(type(target_tasks) in (list, tuple) and bool(target_tasks)
         and all(type(task) is str and task in legacy.DEPENDENCIES for task in target_tasks)
         and len(set(target_tasks)) == len(target_tasks), "FINITE_KNOWN_UNIQUE_TARGET_TASKS_REQUIRED")
    graph = {}

    def include(task):
        if task in graph:
            return
        dependencies = legacy.DEPENDENCIES[task]
        if task == "quality_diagnostics":
            dependencies = tuple(item for item in dependencies if item != "ECO_calculation")
        graph[task] = dependencies
        for dependency in dependencies:
            include(dependency)

    for target in target_tasks:
        include(target)
    return graph


def _empty(reason, *, fixture=False):
    return {"schema_version": "mas-common-base-business-cycle/0.1-source-candidate",
        "status": "unavailable", "reason": reason, "fixture_only": fixture,
        "scientific_ready": False, "production_bridge_bound": False, "outputs": {}, "capabilities": [],
        "effects": {**original.NO_NEW_EFFECTS, "ECO_called": False},
        "Agent_count": 0, "LLM_count": 0, "formal_solver_run": False}


def _is_ok(value):
    return type(value) is dict and value.get("status") == "ok"


def _execute_cycle(access, *, target_tasks, context=None, project_inputs=None,
                   display_url="http://127.0.0.1:43808/", projection_sha256=None, thickness_inputs=None):
    access = checked_access(access)
    try:
        graph = dependency_closure(target_tasks)
        if access.request is not None:
            request = validate_request(access.request)
            need(request["consumer"]["workflow_path"] == "path_b", "PATH_A_BUSINESS_AGENT_DISPATCH_REFUSED")
        registry = load_role_registry(access.workspace)
        values, nodes, batches = {}, [], []

        def tool(task, inputs):
            name = legacy.CAPABILITY_TOOLS[task]
            role = role_for_responsibility(legacy.RESPONSIBILITIES[task], registry=registry)
            return dispatch_tool(name, role_id=role, inputs=inputs, access=access)

        def capability(task):
            if task == "optimisation_boundary":
                return legacy._optimisation_boundary()
            view = access.read_task(task)
            if view["status"] != "ok":
                return view
            for dependency in graph[task]:
                need(_is_ok(values[dependency]), "COMMON_BUSINESS_REQUIRED_DEPENDENCY_UNAVAILABLE:" + dependency)
            if task == "project_context":
                need(context is None or context == view["context"], "COMMON_BUSINESS_PROJECT_PARAMETER_OVERRIDE_REFUSED")
                output = legacy._context(view["context"])
                need(output["context_ready"] is True, "COMMON_BUSINESS_PROJECT_CONTEXT_INVALID")
            elif task == "material_evidence_binding":
                output = legacy._material_binding(values["current_wall"], values["original_ENV_reports"])
                need(view["payloads"]["capture"]["object_identity"] == view["fields"]["identity"]["value"],
                     "COMMON_BUSINESS_MATERIAL_IDENTITY_MISMATCH")
                output["physical_source_fields"] = copy.deepcopy(view["fields"]["physical"])
            elif task == "ENV_read_reuse":
                output = legacy._ENV_read_reuse(values["project_context"], values["original_ENV_reports"])
                output["common_source_fields"] = copy.deepcopy(view["fields"])
            elif task == "constraint_diagnostics":
                output = legacy._constraints(values["project_context"], values["material_evidence_binding"])
                output["physical_source_fields"] = copy.deepcopy(view["fields"]["physical"])
            elif task == "SOC_source_collection":
                output = {"status": "ok", "source_fields": copy.deepcopy(view["fields"]),
                    "original_report_refs": [copy.deepcopy(row["reference"]) for row in view["payloads"]["reports"]["results"]],
                    "SOC_score": None, "new_SOC_assessment": {"status": "unavailable",
                        "reason": "NO_SCOPED_SOC_INDICATOR_METHOD_AND_ACCEPTED_INPUT_BINDING"}}
            elif task == "component_heatmap":
                output = {"status": "ok", "display_rows": copy.deepcopy(view["payloads"]["display"]["rows"]),
                    "new_scientific_result_issued": False, "numeric_assessment": None,
                    "reason": "FIXTURE_REFERENCE_VIEW_NOT_A_NEW_COMPONENT_ASSESSMENT"}
            else:
                need(False, "UNKNOWN_COMMON_BUSINESS_CAPABILITY")
            return {**output, "fixture_only": True, "scientific_ready": False,
                    "view_receipt": view["receipt"], "data_access_consumed": True}

        def operation(task):
            if task == "thickness_applicability":
                need(type(thickness_inputs) is dict, "THICKNESS_APPLICABILITY_INPUTS_REQUIRED")
                return tool(task, thickness_inputs)
            if task not in legacy.CAPABILITY_TOOLS:
                return capability(task)
            if task in ("current_wall", "original_ENV_reports"):
                return tool(task, {})
            if task == "display_identity":
                return tool(task, {"display_url": display_url, "projection_sha256": projection_sha256,
                    "owner_reports": values["original_ENV_reports"]})
            if task in ("ECO_inputs", "ECO_calculation"):
                ctx = values["project_context"].get("provided_context", context)
                if task == "ECO_inputs":
                    return tool(task, {"context": ctx})
                prepared = values["ECO_inputs"]
                bundle = project_inputs
                if bundle is None and _is_ok(prepared):
                    bundle = prepared["output"]["bundle"]
                return tool(task, {"context": ctx, "project_inputs": bundle})
            inputs = {"capture": values["current_wall"], "owner_reports": values["original_ENV_reports"],
                      "display": values["display_identity"]}
            if task == "quality_diagnostics":
                economic = values.get("ECO_calculation")
                output = economic.get("output", {}) if type(economic) is dict else {}
                inputs["economic_execution"] = {"status": output.get("status", "not_requested"),
                    "reason": output.get("reason", "ECO_EXECUTION_NOT_REQUESTED"), "ECO_called": False,
                    "ECO_calculated": False, "blocking_reasons": output.get("blocking_reasons", []),
                    "calculated_scopes": [], "scope_statuses": {}, "current_project_binding_verified": False}
            return tool(task, inputs)

        sorter = TopologicalSorter(graph)
        sorter.prepare()
        while sorter.is_active():
            ready = sorter.get_ready()
            batches.append(list(ready))
            for task in ready:
                try:
                    value = operation(task)
                except Exception as error:
                    value = {"status": "unavailable", "reason": getattr(error, "code", str(error)),
                             "fixture_only": access.fixture_only, "scientific_ready": False}
                values[task] = value
                nodes.append({"capability": task, "role": role_for_responsibility(legacy.RESPONSIBILITIES[task], registry=registry),
                    "responsibility_id": legacy.RESPONSIBILITIES[task], "dependencies": list(graph[task]),
                    "tool_name": legacy.CAPABILITY_TOOLS.get(task), "status": value.get("status"),
                    "reason": value.get("reason"), "operation_invoked": True,
                    "registered_tool_invoked": value.get("registered_tool_invoked") is True,
                    "data_access_consumed": value.get("data_access_consumed") is True,
                    "effects": copy.deepcopy(value.get("effects", original.NO_NEW_EFFECTS))})
            sorter.done(*ready)
        access.finish()
        successful_targets = sum(_is_ok(values[target]) or values[target].get("status") == "disabled" for target in target_tasks)
        reason = next((values[target].get("reason") for target in target_tasks if not _is_ok(values[target])
                       and values[target].get("status") != "disabled"), None)
        economic = values.get("ECO_calculation", {}).get("output") or legacy.eco_not_executed()
        return {"schema_version": "mas-common-base-business-cycle/0.1-source-candidate",
            "status": "ok" if successful_targets == len(target_tasks) else "partial" if successful_targets else "unavailable",
            "reason": reason, "fixture_only": access.fixture_only, "scientific_ready": False,
            "production_bridge_bound": False, "target_tasks": list(target_tasks),
            "ready_batches": batches, "capabilities": nodes, "outputs": values,
            "role_mapping": registry["mapping"], "registration_source": registry["source_pin"],
            "roles": [{"role": role, "responsibility_ids": owners,
                "requested": any(node["role"] == role for node in nodes),
                "capabilities": [node for node in nodes if node["role"] == role]} for role, owners in registry["mapping"].items()],
            "dispatch_summary": {"logical_role_count": 7, "semantic_responsibility_count": 11,
                "catalogue_task_count": len(legacy.DEPENDENCIES), "task_count": len(graph),
                "registered_tool_count": len(original.TOOL_RESPONSIBILITIES),
                "registered_tool_invocations": sum(node["registered_tool_invoked"] for node in nodes),
                "data_access_consumptions": sum(node["data_access_consumed"] for node in nodes),
                "ECO_execution_requested": "ECO_calculation" in target_tasks, "ECO_called": False,
                "ECO_calculated": False, "Agent_count": 0, "LLM_count": 0},
            "data_access_calls": copy.deepcopy(access.calls), "eco_calculation": economic,
            "component_heatmap": values.get("component_heatmap", {"status": "not_requested", "reason": "TASK_NOT_REQUESTED"}),
            "context_ready": values.get("project_context", {}).get("context_ready", False),
            "effects": {**original.NO_NEW_EFFECTS, "ECO_called": False}, "Agent_count": 0,
            "LLM_count": 0, "formal_solver_run": False, "provider_execution": "disabled"}
    except Exception as error:
        return _empty(getattr(error, "code", str(error)), fixture=access.fixture_only)


def run_cycle(*, target_tasks, read_request=None, context=None, project_inputs=None,
              display_url="http://127.0.0.1:43808/", projection_sha256=None, thickness_inputs=None):
    return _execute_cycle(LocalDataAccess(read_request), target_tasks=target_tasks, context=context,
        project_inputs=project_inputs, display_url=display_url, projection_sha256=projection_sha256,
        thickness_inputs=thickness_inputs)


def run_cycle_fixture(*, target_tasks, fixture_root, evidence_class, read_request=None,
                      context=None, project_inputs=None, thickness_inputs=None):
    try:
        access = fixture_access(fixture_root=fixture_root, evidence_class=evidence_class, request=read_request)
        return _execute_cycle(access, target_tasks=target_tasks, context=context, project_inputs=project_inputs,
            display_url=access.binding["display_url"], projection_sha256=access.binding["projection_sha256"],
            thickness_inputs=thickness_inputs)
    except Exception as error:
        return _empty(getattr(error, "code", str(error)), fixture=True)


def read_path_a_common_base(read_request):
    try:
        request = validate_request(read_request)
        need(request["consumer"]["workflow_path"] == "path_a", "PATH_A_READ_CONSUMER_REQUIRED")
        return {**read_common_base(request), "Agent_count": 0, "LLM_count": 0, "business_tools_invoked": 0}
    except Exception as error:
        return {**_empty(getattr(error, "code", str(error))), "business_tools_invoked": 0}


def read_path_a_common_base_fixture(read_request, *, fixture_root, evidence_class):
    try:
        access = fixture_access(fixture_root=fixture_root, evidence_class=evidence_class, request=read_request)
        request = access._validate_consumer()
        need(request["consumer"]["workflow_path"] == "path_a", "PATH_A_READ_CONSUMER_REQUIRED")
        result = read_common_base_fixture(request, fixture_root=access.root, evidence_class=FIXTURE_CLASS)
        return {**result, "Agent_count": 0, "LLM_count": 0, "business_tools_invoked": 0}
    except Exception as error:
        return {**_empty(getattr(error, "code", str(error)), fixture=True), "business_tools_invoked": 0}
