"""Eight existing tool identities, bound to current fixed owner seams."""
from __future__ import annotations

import copy

from .core import NO_EFFECTS, need, pin, canonical, unavailable
from .owner_port import NormalOwnerPort, PROJECT_URL
from .projection import _read_with_port

TOOL_RESPONSIBILITIES = {
    "read_current_wall_capture": "bim_agent",
    "read_accepted_owner_reports": "environmental_performance_screening_agent",
    "verify_shared_display": "bim_agent",
    "diagnose_business_quality": "data_quality_uncertainty_agent",
    "build_display_references": "mcdm_explanation_agent",
    "prepare_eco_project_inputs": "economic_performance_screening_agent",
    "execute_eco_project": "economic_performance_screening_agent",
    "assess_material_thickness_applicability": "constraint_agent",
}
NORMAL_ENTRIES = {
    "read_current_wall_capture": "GET 54949/current-design/collection.json -> original capture bytes",
    "read_accepted_owner_reports": "GET 54949/current-design/collection.json -> accepted original ENV references",
    "verify_shared_display": "GET 44919/api/current-design/collection -> same owner-byte projection",
    "diagnose_business_quality": "pure current owner/context/source dependency diagnostics",
    "build_display_references": "pure current owner/source/display references without ranking",
    "prepare_eco_project_inputs": "current project context + same-Mode retained common-base fields + owner preparation",
    "execute_eco_project": "new_model_display_r3.api.owner_eco_http -> serial original Owner and original Store",
    "assess_material_thickness_applicability": "original per-slot Owner decision; explicit DTO uses R17 thickness_applicability",
}


def _registry(port):
    port._dependencies()
    cached = port._cache.get("role_registry")
    if cached is not None:
        value, module, held = cached
        held.replay()
        return copy.deepcopy(value), module
    module = port._module("business_role_registry")
    value = module.load_role_registry(port.workspace)
    original = port._module("business_read_tools_thickness_r17")
    need(original.TOOL_RESPONSIBILITIES == TOOL_RESPONSIBILITIES, "OWNER_BRIDGE_EXISTING_TOOL_CATALOGUE_DRIFT")
    from .retained import RetainedFiles
    reference = value["source_pin"]
    held = RetainedFiles(port.workspace, [{"relative_path": reference["path"],
        **{key: reference[key] for key in ("bytes", "sha256")}}])
    held.__enter__()
    port._dependency_handles.append(held)
    port._cache["role_registry"] = (copy.deepcopy(value), module, held)
    return copy.deepcopy(value), module


def registry_view(*, port=None, capabilities=None):
    owned = port is None
    port = port or NormalOwnerPort()
    try:
        registry, role_module = _registry(port)
        activation = port.activation()
        nodes = capabilities or []
        tools = []
        for tool, responsibility in TOOL_RESPONSIBILITIES.items():
            matching = [row for row in nodes if row.get("tool_name") == tool]
            tools.append({"tool_name": tool, "responsibility_id": responsibility,
                "role_id": role_module.role_for_responsibility(responsibility, registry=registry),
                "status": matching[-1]["status"] if matching else "registered_not_requested",
                "reason": matching[-1].get("reason") if matching else None,
                "normal_entry": NORMAL_ENTRIES[tool], "fixture_entry_invoked": False,
                "production_bridge_bound": activation["production_bridge_bound"]})
        return {"schema_version": "mas-seven-role-owner-tool-registry/0.1-source-candidate",
            "status": "registered", "logical_role_count": 7, "semantic_responsibility_count": 11,
            "registered_tool_count": 8, "mapping": registry["mapping"], "source_pin": registry["source_pin"],
            "tools": tools, "source_binding_status": activation, "formal_search_enabled": False,
            "LLM_dispatch_connected": False, "calculation_qualification_created": False}
    finally:
        if owned:
            port.finish()


def _observation(port):
    if "normalized_observation" not in port._cache:
        port._cache["normalized_observation"] = _read_with_port(port)
    return port._cache["normalized_observation"]


def _tool_operation(tool, inputs, *, port, values):
    if tool == "read_current_wall_capture":
        collection = port.collection()
        rows = []
        from .projection import _original
        for row in collection["walls"]:
            transport = row["transport"]
            try:
                capture = _original(transport, "capture")
                need(capture["observation"]["wall"]["unique_id"] == row["wall_unique_id"],
                     "OWNER_BRIDGE_CAPTURE_INSTANCE_JOIN")
                rows.append({"instance_id": row["wall_unique_id"], "component_instance_scope_id": row["component_id"],
                    "capture_pin": copy.deepcopy(transport["capture_pin"]), "status": "observed",
                    "snapshot_identity": copy.deepcopy(capture["snapshot_identity"]),
                    "native_binding": copy.deepcopy(transport["preparation"]["native_binding"]),
                    "selected_slots": copy.deepcopy(transport["preparation"]["selected_slots"]),
                    "capture": capture, "scientific_admission_created": False})
            except Exception as error:
                rows.append({"instance_id": row["wall_unique_id"], **unavailable(getattr(error, "code", str(error)))})
        return {"status": "ok" if rows and all(row["status"] == "observed" for row in rows) else "partial",
            "instances": rows, "scope": "published_current_native_observations_not_new_Host_reads",
            "full_model_snapshot": False, "complete_current_wall_result": False}
    if tool == "read_accepted_owner_reports":
        observation, qualification = _observation(port)
        rows = [{"instance_id": instance["instance_id"], "slot_instance_id": slot["slot_instance_id"],
            "slot_id": slot["slot_id"], **copy.deepcopy(slot["owner_results"]["ENV"])}
            for instance in observation["component_instances"] for slot in instance["slot_results"]]
        return {"status": "ok" if rows and all(row["status"] == "available" for row in rows) else "partial",
            "results": rows, "instances": copy.deepcopy(observation["component_instances"]),
            "qualification_dependencies": copy.deepcopy(qualification),
            "scope": "exact_current_owner_accepted_material_results_per_instance", "new_ENV_execution": False}
    if tool == "verify_shared_display":
        collection = port.collection()
        status, _, actual = port._read("shared_display", "http://127.0.0.1:44919/api/current-design/collection")
        projection = port._module("new_model_display_r2.projection").project_collection(port._cache["collection"][2])
        need(actual == projection and status == 200, "OWNER_BRIDGE_DISPLAY_OWNER_PROJECTION_MISMATCH")
        return {"status": "ok", "display_owner_projection_equal": True, "display": actual,
            "native_Host_pixel_verification": "not_performed_by_read_bridge",
            "browser_pixel_verification": "not_performed_by_read_bridge", "read_starts_calculation": False}
    if tool == "prepare_eco_project_inputs":
        project = port.project_context()
        if inputs.get("context") is not None:
            need(inputs["context"] == project["context"], "OWNER_BRIDGE_PROJECT_PARAMETER_OVERRIDE_REFUSED")
        if inputs.get("bundle") is not None:
            module = port._module("eco_project_inputs")
            validation = module.validate_eco_project_inputs(inputs["bundle"])
            need(validation["valid"] is True and inputs["bundle"].get("project_context") == project["context"],
                 "OWNER_BRIDGE_PROJECT_INPUT_CONTEXT_MISMATCH")
        observation, _ = _observation(port)
        return {"status": "partial", "project_context": project, "input_persisted": False,
            "ECO_calculated": False, "instances": [{"instance_id": row["instance_id"],
                "context_binding": copy.deepcopy(row.get("context_binding")),
                "same_mode_base_binding": copy.deepcopy(row.get("base_binding")),
                "shared_replacement_schedule": copy.deepcopy(row.get("shared_replacement_schedule")),
                "scope_status": row["status"], "reason": row.get("reason"),
                "slot_source_diagnostics": [{"slot_id": slot["slot_id"],
                    "source_binding": copy.deepcopy(slot.get("economic_source_binding"))}
                    for slot in row["slot_results"]]}
                for row in observation["component_instances"]],
            "execution_command": unavailable("EXPLICIT_WALL_PREPARATION_AND_RESULT_HASH_COMMAND_REQUIRED"),
            "qualification_created_by_preparation": False}
    if tool == "execute_eco_project":
        need(type(inputs.get("execution_command")) is dict, "OWNER_BRIDGE_EXPLICIT_ECO_COMMAND_REQUIRED")
        return port.execute_eco(inputs["execution_command"])
    if tool == "assess_material_thickness_applicability":
        if inputs:
            original = port._module("business_read_tools_thickness_r17")
            result = original.assess_material_thickness_applicability(**inputs)
            need(result.get("status") == "ok", result.get("reason", "OWNER_BRIDGE_THICKNESS_INPUT_REFUSED"))
            return result["output"]
        return {"status": "ok", "instances": [{"instance_id": row["wall_unique_id"],
            "owner_qualification": copy.deepcopy(row["transport"].get("current_design_qualification")),
            "thickness_applicability": copy.deepcopy(row["transport"].get("material_thickness_applicability"))}
            for row in port.collection()["walls"]], "qualification_created": False}
    observation, _ = _observation(port)
    if tool == "diagnose_business_quality":
        return {"status": "ok", "instance_diagnostics": [{"instance_id": row["instance_id"],
            "context_binding": copy.deepcopy(row.get("context_binding")), "scope_status": row["status"],
            "reason": row.get("reason"), "owner_qualification": copy.deepcopy(row.get("owner_qualification")),
            "field_gaps": [{"slot_id": slot["slot_id"], "field": field, "status": value["status"], "reason": value.get("reason")}
                for slot in row["slot_results"]
                for field, value in (slot.get("data_quality_source_binding") or {}).get("fields", {}).items()
                if value["status"] != "source_field_observed"],
            "source_diagnostics": [{"slot_id": slot["slot_id"],
                "data_quality": copy.deepcopy(slot.get("data_quality_source_binding")),
                "constraint": copy.deepcopy(slot.get("constraint_source_binding")),
                "social_source_collection": copy.deepcopy(slot.get("social_source_binding"))}
                for slot in row["slot_results"]],
            "SOC_score": unavailable("NO_SCOPED_SOC_METHOD_AND_REVIEWED_RELEVANCE_BINDING")}
            for row in observation["component_instances"]], "data_quality_score": None,
            "field_failures_block_only_dependent_claims": True, "calculation_started": False,
            "constraints": "only_original_reviewed_owner_decisions_are_preserved"}
    if tool == "build_display_references":
        return {"status": "ok", "instances": [{"instance_id": row["instance_id"],
            "identity_binding": copy.deepcopy(row["identity_binding"]), "scope_status": row["status"],
            "reason": row.get("reason"), "slots": [{"slot_id": slot["slot_id"],
                "slot_instance_id": slot["slot_instance_id"], "result_ref": copy.deepcopy(slot["owner_results"]["ENV"].get("result_ref")),
                "value_lexeme": slot["owner_results"]["ENV"].get("value_lexeme"), "unit": "kgCO2eq",
                "module_D": copy.deepcopy(slot["owner_results"]["ENV"].get("module_D")),
                "source_refs": copy.deepcopy(slot["source_refs"]), "conclusion_ceiling": "original_supported_material_result_scope_only"}
                for slot in row["slot_results"]]} for row in observation["component_instances"]],
            "ranking": None, "recommendation": None, "selection_decision": None, "objectives_recalculated": False,
            "LLM_called": False, "claim_ceiling": "HOAI_LPH_1_3_screening_not_certification_or_selection"}
    need(False, "UNKNOWN_BUSINESS_TOOL")


def _dispatch_tool(tool, *, inputs, port, values):
    registry, role_module = _registry(port)
    responsibility = TOOL_RESPONSIBILITIES.get(tool)
    need(responsibility is not None, "UNKNOWN_BUSINESS_TOOL")
    role = role_module.role_for_responsibility(responsibility, registry=registry)
    result = {"schema_version": "mas-production-owner-business-tool/0.1-source-candidate",
        "tool": tool, "role_id": role, "responsibility_id": responsibility, "fixture_only": False,
        "scientific_ready": False, "registered_tool_invoked": True, "normal_owner_entry_invoked": False,
        "production_bridge_bound": port.activation()["production_bridge_bound"], "effects": dict(NO_EFFECTS)}
    try:
        output = _tool_operation(tool, inputs, port=port, values=values)
        effects = copy.deepcopy(output.get("effects", NO_EFFECTS)) if tool == "execute_eco_project" else dict(NO_EFFECTS)
        return {**result, "status": "ok" if output.get("status") in ("ok", "available", "reused_original_owner_result") else "partial",
            "output": output, "effects": effects, "normal_owner_entry_invoked":
                output.get("normal_owner_entry_invoked", tool in ("read_current_wall_capture", "read_accepted_owner_reports", "prepare_eco_project_inputs"))}
    except Exception as error:
        return {**result, "status": "unavailable", "reason": getattr(error, "code", str(error)),
                "continuation_policy": "continue_independent_requested_tasks"}


def dispatch_tool(tool_name, *, role_id, inputs, mode_id="material_mode", workflow_path="path_b", wall_unique_id=None):
    """Public closed dispatcher; no caller-supplied dependencies or owner port."""
    port = NormalOwnerPort(mode_id=mode_id, workflow_path=workflow_path, wall_unique_id=wall_unique_id)
    try:
        registry, roles = _registry(port)
        responsibility = TOOL_RESPONSIBILITIES.get(tool_name)
        need(responsibility is not None, "UNKNOWN_BUSINESS_TOOL")
        need(roles.role_for_responsibility(responsibility, registry=registry) == role_id, "BUSINESS_TOOL_ROLE_MISMATCH")
        need(type(inputs) is dict and not set(inputs).intersection({"workspace", "owner", "access", "fixture_only",
             "scientific_ready", "production_bridge_bound", "qualification", "owner_reports", "capture", "display"}),
             "OWNER_BRIDGE_CALLER_PORT_RESULT_OR_QUALIFICATION_OVERRIDE_REFUSED")
        allowed = ({"context", "bundle"} if tool_name == "prepare_eco_project_inputs" else
            {"execution_command"} if tool_name == "execute_eco_project" else
            {"current_thickness_m_lexeme", "material_specification", "environmental_applicability", "installed_cost_applicability"}
                if tool_name == "assess_material_thickness_applicability" else set())
        need(set(inputs).issubset(allowed), "OWNER_BRIDGE_CLOSED_TOOL_INPUT_REQUIRED")
        result = _dispatch_tool(tool_name, inputs=copy.deepcopy(inputs), port=port, values={})
        port.finish()
        return result
    except Exception as error:
        return {"tool": tool_name, "role_id": role_id, "status": "unavailable", "reason": getattr(error, "code", str(error)),
                "registered_tool_invoked": False, "effects": dict(NO_EFFECTS)}
    finally:
        try:
            port.finish()
        except Exception:
            pass
