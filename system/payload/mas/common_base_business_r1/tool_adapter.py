"""Registered Tool owners, with one local port and a pure thickness check.

Positive execution here is an explicit synthetic input-consumption mechanism.
It never invokes an alternative owner or turns a fixture into an ECO result.
"""
from __future__ import annotations

import copy
import inspect

import business_read_tools_thickness_r17 as original
from business_role_registry import load_role_registry, role_for_responsibility
from autonomous_business_scheduler_thickness_r17 import CAPABILITY_TOOLS
from common_base_read_r1.contracts import canonical, sha, need
from .data_access import checked_access, numeric_lexeme


TOOL_TASK = {tool: task for task, tool in CAPABILITY_TOOLS.items()}


def _effects(tool):
    return {**original.NO_NEW_EFFECTS, **({"ECO_called": False} if tool == "execute_eco_project" else {})}


def _cost_field(view):
    # A synthetic fixture shape only. Formal COL schema/use still awaits its owner.
    cost = view["fields"]["initial_installed_service_cost"]["value"]
    need(type(cost) is dict and cost.get("fixture_only") is True and cost.get("amount_field") == "Mittel"
         and cost.get("amount_origin") == "original_full_installed_service_Mittel_no_EP_reconstruction"
         and cost.get("currency") == "EUR" and cost.get("tax_basis") == "net_excluding_MwSt",
         "COMMON_BUSINESS_FIXTURE_MITTEL_BOUNDARY_REQUIRED")
    numeric_lexeme(cost.get("amount_lexeme"))
    need(cost.get("native_unit") == view["quantity_binding"]["unit"], "COMMON_BUSINESS_NATIVE_QUANTITY_UNIT_MISMATCH")
    return copy.deepcopy(cost)


def _bound_parameters(view, arguments, *, execute=False):
    parameters = view["payloads"]["parameters"]
    context = arguments.get("context")
    supplied = arguments.get("project_inputs") if execute else arguments.get("bundle")
    if not execute:
        need(context is None or supplied is None, "ECO_PROJECT_TEMPLATE_OR_BUNDLE_REQUIRED")
    if context is not None:
        need(context == parameters["project_context"], "COMMON_BUSINESS_PROJECT_PARAMETER_OVERRIDE_REFUSED")
    bundle = parameters["eco_project_inputs"] if supplied is None else supplied
    need(type(bundle) is dict and bundle == parameters["eco_project_inputs"],
         "COMMON_BUSINESS_BOUND_PROJECT_INPUT_OR_QUANTITY_OVERRIDE_REFUSED")
    from eco_project_inputs import validate_eco_project_inputs
    validation = validate_eco_project_inputs(bundle)
    need(validation["valid"] is True, "COMMON_BUSINESS_PROJECT_INPUT_SCHEMA_INVALID")
    need(bundle["project_context"] == parameters["project_context"], "COMMON_BUSINESS_PROJECT_CONTEXT_MISMATCH")
    cost = _cost_field(view)
    inputs = {"project_context": copy.deepcopy(parameters["project_context"]),
        "quantity_binding": copy.deepcopy(parameters["quantity_binding"]),
        "initial_installed_service_cost": cost,
        "initial_cost_source": copy.deepcopy(view["fields"]["initial_installed_service_cost"]["source_ref"]),
        "initial_cost_pointer": view["fields"]["initial_installed_service_cost"]["json_pointer"],
        "independent_service_refs": copy.deepcopy(parameters["independent_service_refs"]),
        "fixture_only": True, "scientific_ready": False}
    return copy.deepcopy(bundle), validation, inputs


def _operation(tool, arguments, access, view):
    need(view["fixture_only"] is True and access.fixture_only is True,
         "CURRENT_COMMON_BASE_BUSINESS_OWNER_BRIDGE_NOT_BOUND")
    identity = view["fields"]["identity"]["value"]
    if tool == "read_current_wall_capture":
        payload = copy.deepcopy(view["payloads"]["capture"])
        need(payload["object_identity"] == identity and payload["quantity_binding"] == view["quantity_binding"],
             "COMMON_BUSINESS_CAPTURE_QUANTITY_OR_IDENTITY_MISMATCH")
        need(view["fields"]["physical"]["value"]["native_quantity_unit"] == payload["quantity_binding"]["unit"],
             "COMMON_BUSINESS_CAPTURE_NATIVE_UNIT_MISMATCH")
        return payload
    if tool == "read_accepted_owner_reports":
        payload = copy.deepcopy(view["payloads"]["reports"])
        need(payload["object_identity"] == identity and payload["environment_basis"] == view["fields"]["environment"]["value"]
             and payload["service_life_basis"] == view["fields"]["service_life"]["value"],
             "COMMON_BUSINESS_ORIGINAL_REPORT_COMMON_SOURCE_JOIN_MISMATCH")
        return payload
    if tool == "verify_shared_display":
        owner = access.require_result(arguments["owner_reports"], "read_accepted_owner_reports")
        shown = copy.deepcopy(view["payloads"]["display"])
        need(shown["object_identity"] == identity and
             arguments["display_url"].rstrip("/") == shown["display_origin"] and
             arguments["projection_sha256"] == shown["numeric_projection_sha256"],
             "COMMON_BUSINESS_DISPLAY_PARAMETER_OR_IDENTITY_MISMATCH")
        need(all(any(row["reference"] == original_row["reference"] and row["value_lexeme"] == original_row["value_lexeme"]
                     for original_row in owner["results"]) for row in shown["rows"]),
             "COMMON_BUSINESS_DISPLAY_ORIGINAL_RESULT_MISMATCH")
        return shown
    if tool == "prepare_eco_project_inputs":
        bundle, validation, inputs = _bound_parameters(view, arguments)
        return {"bundle": bundle, "validation": validation, "bound_candidate_inputs": inputs,
            "operation": "validate_supplied_bundle" if arguments.get("bundle") is not None else "prepare_template",
            "input_persisted": False, "ECO_calculated": False, "owner_qualification_created": False,
            "owning_execution": {"status": "unavailable", "reason": "FIXTURE_DOES_NOT_SUPPLY_ECONOMIC_OWNER_QUALIFICATION"}}
    if tool == "execute_eco_project":
        bundle, validation, inputs = _bound_parameters(view, arguments, execute=True)
        return {"schema_version": "mas-common-base-eco-input-consumption/0.1-explicit-fixture",
            "status": "fixture_inputs_consumed_not_owner_executed", "ECO_calculated": False,
            "ECO_value": None, "unit": "EUR", "prepared_owner_request": inputs,
            "prepared_owner_request_sha256": sha(canonical(inputs)), "bundle": bundle,
            "validation": validation, "blocking_reasons": ["FIXTURE_DOES_NOT_SUPPLY_ECONOMIC_OWNER_QUALIFICATION"],
            "scope_results": {name: {"status": "unavailable", "value": None,
                "reason": "FIXTURE_DOES_NOT_ISSUE_SCIENTIFIC_RESULT"} for name in
                ("scaffolding", "whole_wall_demolition", "maintenance")},
            "normal_owner_entry_invoked": False, "fixture_arithmetic_ran": False,
            "current_project_binding_verified": False, "effects": _effects(tool)}
    if tool in ("diagnose_business_quality", "build_display_references"):
        for key, expected in (("capture", "read_current_wall_capture"),
                ("owner_reports", "read_accepted_owner_reports"), ("display", "verify_shared_display")):
            payload = access.require_result(arguments[key], expected)
            need(payload["object_identity"] == identity, "COMMON_BUSINESS_DEPENDENCY_COMMON_IDENTITY_MISMATCH")
        # Both old implementations are pure transformations of these arguments.
        # No legacy reader is called behind the unified port.
        pure = getattr(original, tool)(**arguments)
        need(pure["status"] == "ok", pure.get("reason", "COMMON_BUSINESS_PURE_TOOL_INPUT_REJECTED"))
        output = pure["output"]
        output["common_identity_checked"] = copy.deepcopy(identity)
        return output
    need(False, "UNKNOWN_BUSINESS_TOOL")


def dispatch_tool(tool_name, *, role_id, inputs, access):
    """Reuse the exact existing catalogue/ownership, never register new owners."""
    access = checked_access(access)
    responsibility = original.TOOL_RESPONSIBILITIES.get(tool_name)
    result = {"tool": tool_name, "role_id": role_id, "responsibility_id": responsibility,
        "schema_version": "mas-common-base-business-tool/0.1-source-candidate",
        "fixture_only": access.fixture_only, "scientific_ready": False,
        "production_bridge_bound": False, "registration_scope": "existing_catalogue_ownership_only",
        "registered_tool_invoked": False, "candidate_tool_invoked": False,
        "data_access_consumed": False, "normal_owner_entry_invoked": False,
        "effects": _effects(tool_name)}
    try:
        registry = load_role_registry(access.workspace)
        need(tool_name in original.TOOL_RESPONSIBILITIES, "UNKNOWN_BUSINESS_TOOL")
        need(role_for_responsibility(responsibility, registry=registry) == role_id, "BUSINESS_TOOL_ROLE_MISMATCH")
        need(type(inputs) is dict and "workspace" not in inputs, "CALLER_WORKSPACE_OR_TOOL_INPUT_OVERRIDE_REFUSED")
        arguments = copy.deepcopy(inputs)
        signature = inspect.signature(getattr(original, tool_name))
        if "workspace" in signature.parameters:
            arguments["workspace"] = access.workspace
        signature.bind(**arguments)
        arguments.pop("workspace", None)
        result.update(registered_tool_invoked=True, candidate_tool_invoked=True)
        if tool_name == "assess_material_thickness_applicability":
            # This is a pure check of an explicitly supplied owner-normalized DTO.
            # It reads no common-base member and creates no owner qualification.
            pure = getattr(original, tool_name)(**arguments)
            need(pure.get("tool") == tool_name and pure.get("responsibility_id") == responsibility
                 and pure.get("status") in ("ok", "unavailable"), "BUSINESS_TOOL_OUTPUT_IDENTITY_MISMATCH")
            need(original.business_effects_valid(tool_name, pure.get("effects")), "BUSINESS_TOOL_EFFECT_BOUNDARY_MISMATCH")
            result.update(status=pure["status"], reason=pure.get("reason"),
                          output=copy.deepcopy(pure.get("output")), effects=copy.deepcopy(pure["effects"]))
            return access.remember(result)
        view = access.read_task(TOOL_TASK[tool_name])
        if view["status"] != "ok":
            return {**result, "status": "unavailable", "reason": view["reason"],
                    "data_access_status": copy.deepcopy(view)}
        output = _operation(tool_name, arguments, access, view)
        result.update(status="ok", reason=None, output=output, data_access_consumed=True,
                      view_receipt=copy.deepcopy(view["receipt"]))
        need(original.business_effects_valid(tool_name, result["effects"]), "BUSINESS_TOOL_EFFECT_BOUNDARY_MISMATCH")
        return access.remember(result)
    except Exception as error:
        return {**result, "status": "unavailable", "reason": getattr(error, "code", str(error)),
                "exception_type": type(error).__name__}
