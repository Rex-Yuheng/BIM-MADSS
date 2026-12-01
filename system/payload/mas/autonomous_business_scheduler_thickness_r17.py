"""Dependency-directed Python reads and an explicitly requested ECO owner call.

Uses Python graphlib.TopologicalSorter, not a fixed seven-agent chain. Every
cycle owns only transient outputs. No provider, Store, ENV kernel, Host,
search executor, scientific re-seal or background process is imported or called.

Standard interfaces: https://docs.python.org/3.13/library/graphlib.html and
https://github.com/python/cpython/blob/3.13/Lib/graphlib.py . HTTP/JSON handling
is provided by business_read_tools using the Python standard library.
"""
from __future__ import annotations

import copy
from decimal import Decimal, localcontext, ROUND_HALF_UP
from graphlib import TopologicalSorter
import hashlib
import json
import math
from pathlib import Path

import business_read_tools_thickness_r17 as reads
from business_role_registry import load_role_registry, role_for_responsibility
from eco_preparation_status import read_eco_preparation


# These are capability dependencies. Role names do not determine ordering.
DEPENDENCIES = {
    "current_wall": (),
    "project_context": (),
    "original_ENV_reports": (),
    "material_evidence_binding": ("current_wall", "original_ENV_reports"),
    "display_identity": ("original_ENV_reports",),
    "ENV_read_reuse": ("project_context", "original_ENV_reports"),
    "ECO_inputs": ("project_context",),
    "ECO_calculation": ("project_context", "ECO_inputs"),
    "constraint_diagnostics": ("project_context", "material_evidence_binding"),
    "thickness_applicability": (),
    "SOC_source_collection": ("project_context", "original_ENV_reports"),
    "quality_diagnostics": ("current_wall", "original_ENV_reports", "display_identity", "ECO_calculation"),
    "optimisation_boundary": (),
    "component_heatmap": ("project_context", "material_evidence_binding", "display_identity"),
    "report_references": ("current_wall", "original_ENV_reports", "display_identity"),
}
RESPONSIBILITIES = {
    "current_wall": "bim_agent", "project_context": "project_context_agent",
    "original_ENV_reports": "environmental_performance_screening_agent",
    "material_evidence_binding": "material_epd_mapping_agent", "display_identity": "bim_agent",
    "ENV_read_reuse": "environmental_performance_screening_agent",
    "ECO_inputs": "economic_performance_screening_agent",
    "ECO_calculation": "economic_performance_screening_agent", "constraint_diagnostics": "constraint_agent",
    "SOC_source_collection": "social_performance_screening_agent",
    "thickness_applicability": "constraint_agent",
    "quality_diagnostics": "data_quality_uncertainty_agent", "optimisation_boundary": "optimization_agent",
    "component_heatmap": "mcdm_explanation_agent", "report_references": "mcdm_explanation_agent",
}
CAPABILITY_TOOLS = {
    "current_wall": "read_current_wall_capture",
    "original_ENV_reports": "read_accepted_owner_reports",
    "display_identity": "verify_shared_display",
    "ECO_inputs": "prepare_eco_project_inputs",
    "ECO_calculation": "execute_eco_project",
    "quality_diagnostics": "diagnose_business_quality",
    "report_references": "build_display_references",
    "thickness_applicability": "assess_material_thickness_applicability",
}


def eco_not_executed(reason="ECO_EXECUTION_NOT_REQUESTED", *, requested=False):
    """A calculation state, separate from any valid prepared input scopes."""
    return {"schema_version": "mas-eco-dispatch-state/1.0",
        "status": "unavailable" if requested else "not_requested",
        "reason": reason, "blocking_reasons": [reason], "ECO_calculated": False,
        "ECO_value": None, "unit": "EUR", "execution_requested": requested,
        "normal_owner_entry_invoked": False, "fixture_entry_invoked": False,
        "scope_results": {scope: {"status": "unavailable", "reason": reason,
            "ECO_calculated": False, "value": None, "unit": "EUR"} for scope in
            ("scaffolding", "whole_wall_demolition", "maintenance")},
        "effects": {**reads.NO_NEW_EFFECTS, "ECO_called": False}}


def _context(context):
    """Preserve supplied project parameters without inventing defaults or a grant."""
    requested = copy.deepcopy(context) if type(context) is dict else None
    phase_weeks = ("scaffold_installation_weeks", "scaffold_replacement_weeks")
    required = ("location", *phase_weeks)
    missing = [key for key in required if requested is None or requested.get(key) is None]
    invalid = []
    if requested is not None:
        location = requested.get("location")
        if set(requested) != set(required):
            invalid.append("context_revision")
        if location is not None and (type(location) is not str or not location.strip()):
            invalid.append("location")
        for key in phase_weeks:
            weeks = requested.get(key)
            if weeks is not None and (type(weeks) is not int or weeks < 0):
                invalid.append(key)
    ready = not missing and not invalid
    raw = json.dumps(requested, sort_keys=True, ensure_ascii=False, allow_nan=False,
                     separators=(",", ":")).encode("utf-8") if requested is not None else None
    return {"status": "ok" if ready else "pending", "context_ready": ready,
        "provided_context": requested, "provided_context_sha256": hashlib.sha256(raw).hexdigest() if raw is not None else None,
        "missing_fields": missing, "invalid_fields": invalid,
        "reason": None if ready else "NEW_TWO_PHASE_CONTEXT_REVISION_REQUIRED" if "context_revision" in invalid else "EXPLICIT_PROJECT_CONTEXT_REQUIRED",
        "scope": "caller_supplied_project_parameters_not_a_new_scientific_context_binding",
        "original_ENV_contexts_rebound": False, "scientific_qualification_created": False}


def _material_binding(capture, owner_reports):
    cap = reads._output(capture, "read_current_wall_capture")
    owner = reads._output(owner_reports, "read_accepted_owner_reports")
    observed = cap["capture"]["observation"]
    quantities = observed.get("nonpaint_material_quantities", {}).get("items", [])
    material_ids = {item.get("material", {}).get("unique_id") for item in quantities}
    document_id, wall_id = observed["document"]["unique_id"], observed["wall"]["unique_id"]
    bindings = []
    for row in owner["results"]:
        native = row["native_identity"]
        reads._need(native["document_id"] == document_id and native["element_id"] == wall_id,
                    "BUSINESS_MATERIAL_NATIVE_WALL_IDENTITY_MISMATCH")
        bindings.append({"role": row["role"], "native_identity": copy.deepcopy(native),
            "reference": copy.deepcopy(row["reference"]), "original_result": copy.deepcopy(row["original_result"]),
            "snapshot_id": row["input_context"]["snapshot_id"],
            "current_capture_material_observed": native["material_id"] in material_ids,
            "result_snapshot_is_current_capture": row["input_context"]["snapshot_id"] == "sha256:" + cap["capture_pin"]["sha256"],
            "source_mapping": "preserved_original_accepted_material_identity",
            "new_mapping_or_admission_created": False})
    return {"status": "ok", "bindings": bindings, "capture_pin": copy.deepcopy(cap["capture_pin"]),
        "scope": "original_result_identity_and_evidence_join_no_current_quantity_rebind",
        "complete_current_wall_result": False}


def _ENV_read_reuse(project_context, owner_reports):
    owner = reads._output(owner_reports, "read_accepted_owner_reports")
    return {"status": "ok", "operation": "reuse_original_accepted_ENV_readbacks",
        "context_ready": project_context["context_ready"], "results": copy.deepcopy(owner["results"]),
        "read_admission_scope": "published_current_owner_acceptance_for_original_results",
        "scientific_scope": "original_separately_bound_material_snapshots_and_contexts",
        "requested_context_bound_to_original_results": False,
        "new_assessment": {"status": "pending", "reason": "NO_NEW_OWNER_BOUND_ASSESSMENT_REQUEST",
                           "missing_context_fields": list(project_context["missing_fields"])},
        "new_ENV_execution": False, "complete_current_wall_result": False}


def _ECO_inputs(project_context, prepared=None):
    preparation = read_eco_preparation(context=project_context["provided_context"])
    if prepared is None:
        prepared = reads.prepare_eco_project_inputs(context=project_context["provided_context"])
    project_inputs = (reads._output(prepared, "prepare_eco_project_inputs")
                      if prepared.get("status") == "ok" else
                      {"status": "unavailable", "reason": prepared.get("reason")})
    return {**preparation,
        "project_input_preparation": project_inputs,
        "context_ready": project_context["context_ready"],
        "project_parameters": copy.deepcopy(project_context["provided_context"]),
        "input_scopes": {scope: {"status": "unavailable", "reason": "OWNING_LIBRARY_REVIEWED_SERVICE_RELEASE_REQUIRED"}
            for scope in ("scaffolding", "whole_component_removal_disposal", "maintenance")},
        "original_SIRADOS_cost_transferred": False, "ECO_value": None,
        "blocking_scope": "economic_assessment_only", "independent_ENV_reads_may_continue": True}


def _constraints(project_context, material_binding):
    reads._need(material_binding.get("status") == "ok", "BUSINESS_MATERIAL_BINDING_DEPENDENCY_UNAVAILABLE")
    findings = [{"role": row["role"], "status": "observed_bound_original_identity",
        "source_reference": copy.deepcopy(row["reference"]),
        "current_capture_material_observed": row["current_capture_material_observed"],
        "original_snapshot_preserved": True, "current_snapshot_result": row["result_snapshot_is_current_capture"]}
        for row in material_binding["bindings"]]
    return {"status": "ok", "context_ready": project_context["context_ready"], "findings": findings,
        "constraints": {"assessment_grain": "per_instance_wall_material_aggregate",
            "module_D_netted_into_total": False, "complete_current_wall_result": False,
            "candidate_comparability": {"status": "unavailable", "reason": "NO_ACCEPTED_COMPLETE_COMPARABLE_CANDIDATE_LH"},
            "context_assessment": {"status": "pending", "reason": "NO_NEW_COMPLETE_COMPONENT_INPUT_BINDING"}},
        "new_engineering_approval": False, "source": "actual_read_inputs_and_original_owner_reports"}


def _SOC_source_collection(project_context, owner_reports):
    owner = reads._output(owner_reports, "read_accepted_owner_reports")
    fields = {
        "evidence_requests": "/carrier/result/facts/ENV_result/objects/0/evidence_requests",
        "scenario_interpretation": "/carrier/result/facts/ENV_result/objects/0/scenario_interpretation",
        "project_use_conditions": "/carrier/result/facts/ENV_result/objects/0/input_context/project_use_conditions",
        "source_joins": "/carrier/result/facts/source_joins",
        "claim_scope": "/carrier/result/facts/owner_execution/claim_scope",
    }
    inputs = []
    for row in owner["reports"]:
        if row["consuming_path"] != "path_b":
            continue
        inputs.append({"role": row["role"], "consuming_path": "path_b",
            "original_report": copy.deepcopy(row["original_report"]), "reference": copy.deepcopy(row["reference"]),
            "published_read_admission": copy.deepcopy(row["published_current_read_admission"]),
            "fields": [{"pointer": pointer, "status": "available" if row["source_fields"].get(key) is not None else "not_declared",
                        "value": copy.deepcopy(row["source_fields"].get(key))} for key, pointer in fields.items()]})
    reads._need(len(inputs) == 4, "BUSINESS_FOUR_LOCKED_PATH_B_INPUTS_REQUIRED")
    return {"status": "ok", "operation": "collect_actual_locked_Path_B_source_fields", "input_count": len(inputs),
        "inputs": inputs, "context_ready": project_context["context_ready"],
        "new_SOC_assessment": {"status": "pending", "reason": "NO_SCOPED_SOC_INDICATOR_METHOD_AND_ACCEPTED_INPUT_BINDING"},
        "SOC_score": None, "ENV_values_used_as_SOC_score": False, "source_fields_modified": False}


def _optimisation_boundary():
    return {"status": "disabled", "formal_search_enabled": False, "search_executed": False,
        "factory_configuration_owner": "business_runtime", "factory_invoked": False,
        "candidate_search_results": None, "reason": "FORMAL_SEARCH_RUNTIME_ENABLED_FALSE"}


def _component_heatmap(project_context, material_binding, display):
    value = {"status": "unavailable", "reasons": [], "context_ready": project_context["context_ready"],
        "value_lexeme": None, "display_value": None, "candidate_LH": None,
        "complete_current_wall_result": False, "original_four_material_values_summed": False,
        "current_context_snapshot_rebinding": False, "new_scientific_result_issued": False,
        "scope": "display_sum_of_four_original_values_with_separate_original_contexts"}
    if material_binding.get("status") != "ok" or display.get("status") != "ok":
        value["reasons"] = ["ORIGINAL_MATERIAL_BINDING_OR_SHARED_DISPLAY_UNAVAILABLE"]
        return value
    rows = reads._output(display, "verify_shared_display").get("rows", [])
    roles = ("CORE", "EXTF", "INSL", "INTF")
    if len(rows) != 4 or any(sum(row.get("role") == role for row in rows) != 1 for role in roles):
        value["reasons"] = ["COMPLETE_FOUR_ORIGINAL_SLOTS_REQUIRED"]
        return value
    selected = [next(row for row in rows if row["role"] == role) for role in roles]
    if not all(row.get("unit") == "kgCO2eq" and row.get("status") == "accepted_original_result"
            and type(row.get("value_lexeme")) is str and row.get("reference", {}).get("result_id")
            for row in selected):
        value["reasons"] = ["COMPLETE_ORIGINAL_VALUES_REQUIRED"]
        return value
    with localcontext() as arithmetic:
        arithmetic.prec = sum(len(row["value_lexeme"]) for row in selected) + 16
        total = sum((Decimal(row["value_lexeme"]) for row in selected), Decimal(0))
        if not total.is_finite():
            value["reasons"] = ["COMPLETE_ORIGINAL_FINITE_VALUES_REQUIRED"]
            return value
        value.update(status="partial", value_lexeme=format(total, "f"),
            display_value=format(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), "f"),
            original_four_material_values_summed=True,
            reasons=["NO_COMPLETE_COMPARABLE_CANDIDATE_LH"],
            contributions=[{key: copy.deepcopy(row.get(key)) for key in
                ("role", "value_lexeme", "unit", "reference", "context", "module_scope")} for row in selected])
    from component_display_ranges import component_range_collection
    component = next(row for row in component_range_collection(display=display)["components"]
                     if row["component_id"] == "external_wall")
    if component["status"] == "complete":
        reads._need(component["V"] == value["value_lexeme"], "COMPONENT_DISPLAY_SUM_RANGE_JOIN")
        value.update(status="ok", reasons=[],
            candidate_LH={"low_lexeme": component["L"], "high_lexeme": component["H"],
                          "midpoint_lexeme": component["midpoint"]},
            color=component["color"], candidate_bounds_complete=True,
            range_scope="complete_selected_package_display_range_not_scientific_comparability_admission")
    return value


def run_autonomous_read_cycle(*, workspace: Path, display_url: str, projection_sha256: str,
                              context=None, dispatch=None, execute_eco=False,
                              project_inputs=None, thickness_inputs=None) -> dict:
    """Run available capabilities; explicit ECO requests cross the owner seam.

    Failure is local to its capability. Completed unavailable nodes release
    dependent diagnostics, which report their actual missing inputs. ECO pending
    and formal-search disabled do not suppress independent ENV/report reads.
    """
    try:
        registry = load_role_registry(Path(workspace))
    except Exception as error:
        return {"operation": "autonomous_business_read_cycle", "status": "unavailable",
            "reason": getattr(error, "code", str(error)), "blocking_scope": "exact_role_registry",
            "effects": dict(reads.NO_NEW_EFFECTS), "LLM_run": False}
    values, nodes, batches, tool_results, tool_attempts = {}, [], [], {}, set()

    def read_tool(tool_name, inputs):
        responsibility = reads.TOOL_RESPONSIBILITIES[tool_name]
        # Validate the exact registered responsibility before crossing either
        # the business runtime dispatcher or the direct ordinary Python seam.
        role_for_responsibility(responsibility, registry=registry)
        tool_attempts.add(tool_name)
        if dispatch is not None:
            reads._need(callable(dispatch), "BUSINESS_REGISTERED_DISPATCH_CALLABLE_REQUIRED")
            result = dispatch(tool_name=tool_name, responsibility_id=responsibility, inputs=inputs)
        else:
            arguments = dict(inputs)
            if tool_name in ("read_current_wall_capture", "read_accepted_owner_reports", "verify_shared_display"):
                arguments["workspace"] = workspace
            result = getattr(reads, tool_name)(**arguments)
        tool_results[tool_name] = result if type(result) is dict else {}
        reads._need(type(result) is dict and result.get("tool") == tool_name
                    and result.get("responsibility_id") == responsibility
                    and result.get("status") in ("ok", "unavailable")
                    and reads.business_effects_valid(tool_name, result.get("effects")),
                    "BUSINESS_REGISTERED_READ_RESULT_BOUNDARY")
        return result

    def eco_calculation():
        if type(execute_eco) is not bool:
            return eco_not_executed("ECO_EXECUTION_REQUEST_FLAG_INVALID", requested=True)
        if not execute_eco:
            return eco_not_executed()
        context_value = values["project_context"]
        if not context_value["context_ready"]:
            return {**eco_not_executed("EXPLICIT_PROJECT_CONTEXT_REQUIRED", requested=True),
                "missing_context_fields": context_value["missing_fields"],
                "invalid_context_fields": context_value["invalid_fields"]}
        bundle = project_inputs
        if bundle is None:
            prepared = values["ECO_inputs"].get("project_input_preparation", {})
            bundle = prepared.get("bundle")
        result = read_tool("execute_eco_project", {
            "context": context_value["provided_context"], "project_inputs": bundle})
        if result["status"] != "ok":
            return {**eco_not_executed(result.get("reason", "ECO_REGISTERED_TOOL_UNAVAILABLE"), requested=True),
                "effects": copy.deepcopy(result["effects"]),
                "registered_execution": {key: copy.deepcopy(result.get(key)) for key in
                    ("tool", "role_id", "registered_tool_invoked", "responsibility_id", "exception_type")}}
        return {**reads._output(result, "execute_eco_project"), "execution_requested": True,
            "registered_execution": {key: copy.deepcopy(result.get(key)) for key in
                ("tool", "role_id", "registered_tool_invoked", "responsibility_id")}}

    def economic_quality_status():
        result = values["ECO_calculation"]
        scopes = result.get("scope_results", {})
        return {"status": result.get("status"), "reason": result.get("reason"),
            "blocking_reasons": copy.deepcopy(result.get("blocking_reasons", [])),
            "ECO_called": result.get("effects", {}).get("ECO_called") is True,
            "ECO_calculated": result.get("ECO_calculated") is True,
            "calculated_scopes": [name for name, scope in scopes.items() if scope.get("calculated") is True],
            "scope_statuses": {name: scope.get("status") for name, scope in scopes.items()},
            "current_project_binding_verified": result.get("current_project_binding_verified") is True}

    def thickness_applicability():
        reads._need(type(thickness_inputs) is dict, "THICKNESS_APPLICABILITY_INPUTS_REQUIRED")
        return read_tool("assess_material_thickness_applicability", thickness_inputs)

    operations = {
        "current_wall": lambda: read_tool("read_current_wall_capture", {}),
        "project_context": lambda: _context(context),
        "original_ENV_reports": lambda: read_tool("read_accepted_owner_reports", {}),
        "material_evidence_binding": lambda: _material_binding(values["current_wall"], values["original_ENV_reports"]),
        "display_identity": lambda: read_tool("verify_shared_display", {"display_url": display_url,
            "projection_sha256": projection_sha256, "owner_reports": values["original_ENV_reports"]}),
        "ENV_read_reuse": lambda: _ENV_read_reuse(values["project_context"], values["original_ENV_reports"]),
        "ECO_inputs": lambda: _ECO_inputs(values["project_context"], read_tool(
            "prepare_eco_project_inputs", {"context": values["project_context"]["provided_context"]})),
        "ECO_calculation": eco_calculation,
        "constraint_diagnostics": lambda: _constraints(values["project_context"], values["material_evidence_binding"]),
        "thickness_applicability": thickness_applicability,
        "SOC_source_collection": lambda: _SOC_source_collection(values["project_context"], values["original_ENV_reports"]),
        "quality_diagnostics": lambda: read_tool("diagnose_business_quality", {"capture": values["current_wall"],
            "owner_reports": values["original_ENV_reports"], "display": values["display_identity"],
            "economic_execution": economic_quality_status()}),
        "optimisation_boundary": _optimisation_boundary,
        "component_heatmap": lambda: _component_heatmap(values["project_context"], values["material_evidence_binding"], values["display_identity"]),
        "report_references": lambda: read_tool("build_display_references", {"capture": values["current_wall"],
            "owner_reports": values["original_ENV_reports"], "display": values["display_identity"]}),
    }
    # The pure thickness check joins only an explicitly supplied closed bundle.
    # Ordinary cycles retain their existing tasks when that bundle is absent.
    graph = {name: dependencies for name, dependencies in DEPENDENCIES.items()
             if name != "thickness_applicability" or thickness_inputs is not None}
    sorter = TopologicalSorter(graph)
    sorter.prepare()
    while sorter.is_active():
        ready = sorter.get_ready()
        batches.append(list(ready))
        for name in ready:
            responsibility = RESPONSIBILITIES[name]
            operation_invoked = False
            try:
                role = role_for_responsibility(responsibility, registry=registry)
                operation_invoked = True
                value = operations[name]()
            except Exception as error:
                role = next((role for role, owners in registry["mapping"].items() if responsibility in owners), None)
                value = {"status": "unavailable", "reason": getattr(error, "code", str(error)), "blocking_scope": name}
            values[name] = value
            tool_name = CAPABILITY_TOOLS.get(name)
            tool_result = tool_results.get(tool_name)
            nodes.append({"capability": name, "role": role, "responsibility_id": responsibility,
                "dependencies": list(graph[name]), "status": value.get("status", "unavailable"),
                "reason": value.get("reason"),
                "effects": dict(tool_result.get("effects", reads.NO_NEW_EFFECTS)) if tool_result is not None else
                    dict(value.get("effects", reads.NO_NEW_EFFECTS)) if name == "ECO_calculation" else dict(reads.NO_NEW_EFFECTS),
                "tool_name": tool_name, "operation_invoked": operation_invoked,
                "dispatch_attempted": tool_name in tool_attempts,
                "tool_invoked": bool(tool_result is not None and (dispatch is None or
                    tool_result.get("registered_tool_invoked") is True)),
                "registered_tool_invoked": bool(tool_result and tool_result.get("registered_tool_invoked") is True),
                "tool_status": tool_result.get("status") if tool_result is not None else None,
                "dispatch_route": ("registered_business_tool" if dispatch is not None else
                    "exact_role_checked_ordinary_python_tool") if tool_result is not None else
                    "not_requested" if name == "ECO_calculation" and not execute_eco else
                    "exact_role_checked_ordinary_python_capability"})
        sorter.done(*ready)
    roles = [{"role": role, "responsibility_ids": list(owners),
        "capabilities": [row for row in nodes if row["role"] == role],
        "execution_kind": "ordinary_python_capabilities_no_independent_agent_process_or_LLM"}
        for role, owners in registry["mapping"].items()]
    return {"operation": "autonomous_business_read_cycle", "status": "completed_with_pending_scopes",
        "scheduler": "python_graphlib_dependency_readiness", "ready_batches": batches,
        "seven_role_mapping": registry["mapping"], "role_source_pin": registry["source_pin"],
        "roles": roles, "capabilities": nodes, "outputs": values,
        "dispatch_summary": {"logical_role_count": len(registry["mapping"]),
            "semantic_responsibility_count": sum(len(owners) for owners in registry["mapping"].values()),
            "task_count": len(graph), "registered_tool_count": len(reads.TOOL_RESPONSIBILITIES),
            "registered_tool_invocations": sum(row["registered_tool_invoked"] for row in nodes),
            "registered_tool_attempts": len(tool_attempts) if dispatch is not None else 0,
            "python_capability_invocations": sum(row["operation_invoked"] and row["tool_name"] is None for row in nodes),
            "ECO_execution_requested": execute_eco is True,
            "ECO_called": values["ECO_calculation"].get("effects", {}).get("ECO_called") is True,
            "ECO_calculated": values["ECO_calculation"].get("ECO_calculated") is True},
        "eco_calculation": values["ECO_calculation"],
        "context_ready": values["project_context"].get("context_ready", False),
        "component_heatmap": values["component_heatmap"],
        "effects": {**reads.NO_NEW_EFFECTS,
            "ECO_called": values["ECO_calculation"].get("effects", {}).get("ECO_called") is True,
            "original_owner_method_called": values["ECO_calculation"].get("effects", {}).get("original_owner_method_called") is True},
        "LLM": {"run": False, "provider_configuration_owner": "business_runtime",
                "reason": "USER_REQUESTED_CONFIGURED_NO_RUN"},
        "new_scientific_context_binding_created": False, "complete_current_wall_result": False,
        "runtime_scope": "one_dependency_cycle_with_optional_owner_qualified_ECO_not_a_continuous_live_model_loop"}


__all__ = ["run_autonomous_read_cycle", "eco_not_executed"]
