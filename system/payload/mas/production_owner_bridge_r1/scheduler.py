"""Requested dependency closure. Partial evidence is local and never executes ECO."""
from __future__ import annotations

import copy
from contextlib import nullcontext
from graphlib import TopologicalSorter
import sys

from .core import NO_EFFECTS, need, unavailable, canonical, pin
from .owner_port import NormalOwnerPort, OWNER_BASE
from .tools import _dispatch_tool, _observation, _registry, registry_view

DEPENDENCIES = {
    "project_context": (), "new_demo_context": (), "current_wall": (),
    "site_climate_context": ("project_context",),
    "material_evidence_binding": ("project_context", "current_wall"),
    "original_ENV_reports": ("material_evidence_binding",),
    "thickness_applicability": ("current_wall",),
    "display_identity": ("original_ENV_reports",),
    "ENV_read_reuse": ("original_ENV_reports",),
    "ECO_inputs": ("project_context", "material_evidence_binding"),
    "ECO_read_reuse": ("project_context", "current_wall"),
    "ECO_calculation": ("ECO_inputs", "thickness_applicability"),
    "constraint_diagnostics": ("material_evidence_binding", "thickness_applicability"),
    "SOC_source_collection": ("material_evidence_binding",),
    "quality_diagnostics": ("material_evidence_binding", "original_ENV_reports", "ECO_read_reuse", "constraint_diagnostics"),
    "component_heatmap": ("original_ENV_reports", "ECO_read_reuse"),
    "report_references": ("original_ENV_reports", "quality_diagnostics"),
    "optimisation_boundary": ("ENV_read_reuse", "ECO_read_reuse", "constraint_diagnostics"),
    "LLM_boundary": ("report_references",),
}
CAPABILITY_TOOLS = {"current_wall": "read_current_wall_capture", "original_ENV_reports": "read_accepted_owner_reports",
    "display_identity": "verify_shared_display", "ECO_inputs": "prepare_eco_project_inputs",
    "ECO_calculation": "execute_eco_project", "quality_diagnostics": "diagnose_business_quality",
    "report_references": "build_display_references", "thickness_applicability": "assess_material_thickness_applicability"}
RESPONSIBILITIES = {"project_context": "project_context_agent", "current_wall": "bim_agent",
    "new_demo_context": "project_context_agent",
    "site_climate_context": "site_climate_agent",
    "material_evidence_binding": "material_epd_mapping_agent", "original_ENV_reports": "environmental_performance_screening_agent",
    "display_identity": "bim_agent", "ENV_read_reuse": "environmental_performance_screening_agent",
    "ECO_inputs": "economic_performance_screening_agent", "ECO_read_reuse": "economic_performance_screening_agent",
    "ECO_calculation": "economic_performance_screening_agent", "constraint_diagnostics": "constraint_agent",
    "thickness_applicability": "constraint_agent", "SOC_source_collection": "social_performance_screening_agent",
    "quality_diagnostics": "data_quality_uncertainty_agent", "component_heatmap": "mcdm_explanation_agent",
    "report_references": "mcdm_explanation_agent", "optimisation_boundary": "optimization_agent", "LLM_boundary": "mcdm_explanation_agent"}


def _diagnostic_phase(name):
    diagnostic = sys.modules.get("startup_diagnostics_r1")
    return diagnostic.phase(name) if diagnostic is not None else nullcontext()


def dependency_closure(target_tasks):
    need(type(target_tasks) in (list, tuple) and target_tasks and len(set(target_tasks)) == len(target_tasks)
         and all(task in DEPENDENCIES for task in target_tasks), "FINITE_KNOWN_UNIQUE_TARGET_TASKS_REQUIRED")
    graph = {}
    def include(task):
        if task not in graph:
            graph[task] = DEPENDENCIES[task]
            for parent in graph[task]:
                include(parent)
    for target in target_tasks:
        include(target)
    return graph


def _client_read(port):
    """Compose separate published reads; never open another reader or Store."""
    result = {"schema_version": "mas-current-model-client-read/1.0", "mode_id": port.mode_id,
        "read_only": True, "atomic_snapshot": False, "calculation_started": False,
        "owner_endpoint": {"host": "127.0.0.1", "port": int(OWNER_BASE.rsplit(":", 1)[1]), "base_url": OWNER_BASE},
        "publication_semantics": "collection_and_ECO_are_separate_original_owner_publications",
        "collection": {"status": "unavailable", "reason": "CURRENT_MODEL_COLLECTION_NOT_READ"}, "eco_reads": []}
    cached = port._cache.get("collection")
    if cached is None or port.mode_id != "material_mode":
        return result
    status, raw, _ = cached
    try:
        collection = port.collection()
        projected = port._module("new_model_display_r2.projection").project_collection(collection)
        displayed = canonical(projected)
        result["collection"] = {"status": "available", "http_status": status,
            "raw_utf8": displayed.decode("utf-8"), "projection_pin": pin(displayed),
            "source_ref": {"url": OWNER_BASE + "/current-design/collection.json", **pin(raw)}}
        for row in collection["walls"]:
            uid = row["wall_unique_id"]
            eco = port._cache.get("eco:" + uid)
            failure = port._read_failures.get("eco:" + uid)
            entry = {"wall_unique_id": uid, "status": "unavailable",
                "reason": getattr(failure, "code", str(failure)) if failure else "CURRENT_MODEL_ECO_NOT_READ"}
            if eco is not None:
                try:
                    # Preserve the existing identity, Mode and read-effect checks.
                    _, reference = port.eco(uid)
                    entry = {"wall_unique_id": uid, "status": "available", "http_status": eco[0],
                        "raw_utf8": eco[1].decode("utf-8"), "source_ref": reference}
                except Exception as error:
                    entry["reason"] = getattr(error, "code", str(error))
            result["eco_reads"].append(entry)
    except Exception as error:
        result["collection"] = {"status": "unavailable", "reason": getattr(error, "code", str(error))}
    # Saved Path B results retain their own frozen identity and publication.
    try:
        url = OWNER_BASE + "/material-pipeline/lifecycle-cost/results"
        status, raw, value = port._read("saved_lcc_results", url)
        need(status == 200 and value.get("schema_version") == "mas-lcc-results-read/1.0"
             and value.get("read_only") is True, "CURRENT_MODEL_SAVED_LCC_READ_UNAVAILABLE")
        result["lcc_results_read"] = {"status": "available", "http_status": status,
            "raw_utf8": raw.decode("utf-8"), "source_ref": {"url": url, **pin(raw)},
            "atomic_with_collection_or_ECO": False}
    except Exception as error:
        result["lcc_results_read"] = {"status": "unavailable",
            "reason": getattr(error, "code", str(error)), "atomic_with_collection_or_ECO": False}
    return result


def _run_with_port(port, *, target_tasks, context=None, project_inputs=None, execution_command=None, thickness_inputs=None):
    graph = dependency_closure(target_tasks)
    need(port.workflow_path == "path_b" or "ECO_calculation" not in graph,
         "PATH_A_OWNER_EXECUTION_REFUSED_USE_OWNING_PATH_A_ENTRY")
    with _diagnostic_phase("api.run_cycle.initial_registry"):
        registry, roles = _registry(port)
    values, nodes, batches = {}, [], []
    sorter = TopologicalSorter(graph)
    sorter.prepare()
    while sorter.is_active():
        ready = sorter.get_ready()
        batches.append(list(ready))
        for task in ready:
            with _diagnostic_phase("api.run_cycle.capability:" + task):
                blocked = [dependency for dependency in graph[task] if values[dependency].get("status") == "unavailable"]
                try:
                    # Diagnostic nodes consume partial evidence. An unavailable
                    # parent prevents only the calculation/presentation claim that
                    # actually needs it; it never starts an alternative reader.
                    if blocked and task in ("ECO_calculation", "display_identity", "component_heatmap"):
                        value = {**unavailable("OWNER_BRIDGE_REQUIRED_DEPENDENCY_UNAVAILABLE"), "blocked_dependencies": blocked}
                    elif task in CAPABILITY_TOOLS:
                        inputs = ({"execution_command": execution_command} if task == "ECO_calculation" else
                            thickness_inputs or {} if task == "thickness_applicability" else
                            {"context": context, "bundle": project_inputs} if task == "ECO_inputs" else {})
                        value = _dispatch_tool(CAPABILITY_TOOLS[task], inputs=inputs, port=port, values=values)
                    elif task == "project_context":
                        value = port.project_context()
                        if context is not None:
                            need(context == value["context"], "OWNER_BRIDGE_PROJECT_CONTEXT_OVERRIDE_REFUSED")
                        value["status"] = "ok" if value["status"] == "ready" else "partial"
                    elif task == "new_demo_context":
                        value = port.demo_context()
                        value["status"] = "ok" if value["status"] in ("saved", "restored") else "partial"
                    elif task == "site_climate_context":
                        project = port.project_context()
                        value = {"status": "partial", "location_input": project["context"].get("location"),
                            "location_source_ref": project["source_ref"],
                            "official_climate": unavailable("NO_CURRENT_LOCATION_MATCHED_CLIMATE_SOURCE_AND_OWNER_USE"),
                            "regional_context_extension": {"status": "unavailable",
                                "reason": "PARENT_REGIONAL_CONTEXT_PREPARATION_EXTENSION_NOT_BOUND",
                                "required_module": "regional_project_context_r1"}}
                    elif task == "optimisation_boundary":
                        observation, qualification = _observation(port)
                        from .api import bounds_module
                        prepared = bounds_module().prepare_optimization_interface(observation=observation, qualification=qualification)
                        value = {"status": "disabled", "reason": "FORMAL_SEARCH_RUNTIME_ENABLED_FALSE",
                            "preparation": prepared, "objective_profile": ["embodied_gwp_kgco2e_m2", "life_cycle_cost_eur_m2"],
                            "population": [], "candidate_archive": [], "pareto_front": [], "LLM_called": False,
                            "formal_search_enabled": False, "solver_executed": False}
                    elif task == "LLM_boundary":
                        value = {"status": "disabled", "reason": "LLM_EXECUTION_INTERFACE_ONLY",
                            "required_extension_module": "explanation_llm_interfaces_r1",
                            "providers": {name: {"status": "disabled_preparation_only", "account_verified": False,
                                "authentication_requested": False, "inference_requested": False}
                                for name in ("openai_responses_api", "codex_app_server")},
                            "input_reference_status": values["report_references"]["status"], "LLM_called": False}
                    else:
                        observation, qualification = _observation(port)
                        if task == "material_evidence_binding":
                            value = {"status": "partial" if observation["failures"] else "ok",
                                "members": copy.deepcopy(observation["common_base_views"]),
                                "purpose_members": copy.deepcopy(observation.get("common_base_purpose_views", {})),
                                "scope": "separate_exact_admitted_same_mode_source_diagnostics_not_new_mapping_or_calculation",
                                "new_binding_or_owner_permission_created": False, "scientific_ready": False}
                        elif task in ("ENV_read_reuse", "ECO_read_reuse"):
                            domain = "ENV" if task == "ENV_read_reuse" else "ECO"
                            value = {"status": "ok", "instances": [{"instance_id": instance["instance_id"],
                                "slots": [{"slot_id": slot["slot_id"], "result": copy.deepcopy(slot["owner_results"][domain])}
                                    for slot in instance["slot_results"]]} for instance in observation["component_instances"]],
                                "new_calculation": False, "original_store_only": True}
                        elif task == "constraint_diagnostics":
                            value = {"status": "ok", "instances": [{"instance_id": row["instance_id"],
                                "original_owner_decision": copy.deepcopy(row.get("owner_qualification")), "reason": row.get("reason"),
                                "slot_source_diagnostics": [{"slot_id": slot["slot_id"],
                                    "source_binding": copy.deepcopy(slot.get("constraint_source_binding")),
                                    "original_thickness_decision": copy.deepcopy(slot.get("thickness_applicability"))}
                                    for slot in row["slot_results"]]}
                                for row in observation["component_instances"]], "new_project_rule_decision": False}
                        elif task == "SOC_source_collection":
                            value = {"status": "partial", "instances": [{"instance_id": instance["instance_id"],
                                "slots": [{"slot_id": slot["slot_id"],
                                    "source_binding": copy.deepcopy(slot.get("social_source_binding")),
                                    "social": copy.deepcopy((slot.get("social_source_binding") or {}).get("fields", {}).get("social")),
                                    "diagnostic": copy.deepcopy(slot["owner_results"]["SOC"])} for slot in instance["slot_results"]]}
                                for instance in observation["component_instances"]], "SOC_score": None,
                                "method_status": "NO_SCOPED_SOC_OWNER_METHOD_AND_RELEVANCE_BINDING",
                                "relevance_status": "not_assessed_by_source_collection",
                                "source_collection_creates_SOC_score": False}
                        else:
                            value = {"status": "partial", "observation": observation,
                                "qualification_dependencies": qualification, "reason": "GENERIC_BOUNDS_PROJECTED_ONLY_BY_ASSESSMENT_BOUNDS_OWNER"}
                    values[task] = value
                except Exception as error:
                    values[task] = {"status": "unavailable", "reason": getattr(error, "code", str(error))}
                nodes.append({"capability": task, "role": roles.role_for_responsibility(RESPONSIBILITIES[task], registry=registry),
                    "responsibility_id": RESPONSIBILITIES[task], "dependencies": list(graph[task]),
                    "tool_name": CAPABILITY_TOOLS.get(task), "status": values[task]["status"],
                    "reason": values[task].get("reason"), "operation_invoked": not bool(blocked) or task not in
                        ("ECO_calculation", "display_identity", "component_heatmap"),
                    "registered_tool_invoked": values[task].get("registered_tool_invoked", False)})
        sorter.done(*ready)
    # One validated registry supplies both response fields before final custody replay.
    tool_registry = registry_view(port=port, capabilities=nodes)
    statuses = [values[task]["status"] for task in target_tasks]
    observed = port._cache.get("normalized_observation")
    effects = {**NO_EFFECTS, **copy.deepcopy(values.get("ECO_calculation", {}).get("effects", {}))}
    return {"schema_version": "mas-seven-role-owner-cycle/0.1-source-candidate",
        "status": "ok" if all(status in ("ok", "disabled") for status in statuses) else
            "unavailable" if all(status == "unavailable" for status in statuses) else "partial",
        "target_tasks": list(target_tasks), "dependency_graph": {key: list(value) for key, value in graph.items()},
        "ready_batches": batches, "outputs": values, "capabilities": nodes, "tool_registry": tool_registry,
        "data_access_calls": copy.deepcopy(port.calls), "effects": effects, "fixture_only": False,
        "observation": copy.deepcopy(observed[0]) if observed else None,
        "client_read": _client_read(port) if port.workflow_path == "path_a" else None,
        "qualification_dependencies": copy.deepcopy(observed[1]) if observed else None,
        "dispatch_mode": "deterministic_services_no_Agents" if port.workflow_path == "path_a" else "dependency_directed_registered_Python_tools",
        "Agent_count": 0, "LLM_count": 0, "formal_solver_run": False,
        "execution_transport_effects": copy.deepcopy(values.get("ECO_calculation", {}).get("effects")),
        "dispatch_summary": {"logical_role_count": 7, "semantic_responsibility_count": 11, "registered_tool_count": 8,
            "task_count": len(graph), "registered_tool_invocations": sum(node["registered_tool_invoked"] for node in nodes),
            "ECO_execution_requested": "ECO_calculation" in target_tasks, "LLM_count": 0},
        "scientific_ready": False, "production_bridge_bound": tool_registry["source_binding_status"]["production_bridge_bound"]}


def run_cycle(*, target_tasks, mode_id="material_mode", workflow_path="path_b", wall_unique_id=None,
              context=None, project_inputs=None, execution_command=None, thickness_inputs=None):
    port = NormalOwnerPort(mode_id=mode_id, workflow_path=workflow_path, wall_unique_id=wall_unique_id)
    try:
        result = _run_with_port(port, target_tasks=target_tasks, context=context, project_inputs=project_inputs,
            execution_command=execution_command, thickness_inputs=thickness_inputs)
        with _diagnostic_phase("api.run_cycle.finish"):
            port.finish()
        return result
    except Exception as error:
        try:
            with _diagnostic_phase("api.run_cycle.finish_after_error"):
                port.finish()
        except Exception:
            pass
        return {"schema_version": "mas-seven-role-owner-cycle/0.1-source-candidate", "status": "unavailable",
            "reason": getattr(error, "code", str(error)), "outputs": {}, "effects": dict(NO_EFFECTS),
            "Agent_count": 0, "LLM_count": 0, "formal_solver_run": False, "scientific_ready": False}
