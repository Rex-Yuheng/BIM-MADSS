"""Eight deterministic role policies; the eleven semantic owners stay intact."""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from .contracts import (POLICY_VERSION, RESULT_STATUSES, hash_required, json_clone,
    require, role_input_fingerprint, text_required, validate_result_refs,
    fingerprint_from_observation, fingerprint_semantics)
from .task_context import FrozenObject, ToolInputContext


@dataclass(frozen=True)
class RoleSpec:
    role_id: str
    responsibility_ids: tuple[str, ...]
    result_boundary: str
    policy_version: str = POLICY_VERSION


ROLE_REGISTRY = MappingProxyType({spec.role_id: spec for spec in (
    RoleSpec("project_bim_context", ("project_context_agent", "bim_agent", "site_climate_agent"), "context_and_source_evidence"),
    RoleSpec("material_component_binding", ("material_epd_mapping_agent",), "reviewed_bindings_not_objectives"),
    RoleSpec("environmental_assessment", ("environmental_performance_screening_agent",), "owner_environmental_result_refs"),
    RoleSpec("economic_assessment", ("economic_performance_screening_agent",), "owner_economic_result_refs"),
    RoleSpec("social_assessment", ("social_performance_screening_agent",), "non_aggregated_diagnostics_not_constraints"),
    RoleSpec("constraint_evidence_quality", ("constraint_agent", "data_quality_uncertainty_agent"), "separate_constraint_and_quality_evidence"),
    RoleSpec("optimisation", ("optimization_agent",), "composition_only_formal_solver_disabled"),
    RoleSpec("explanation", ("mcdm_explanation_agent",), "read_only_upstream_refs_no_ranking_or_selection"),
)})
ROLE_IDS = tuple(ROLE_REGISTRY)
ROLE_RESPONSIBILITIES = MappingProxyType({key: spec.responsibility_ids for key, spec in ROLE_REGISTRY.items()})
FORMAL_SEARCH_RUNTIME_ENABLED = False
LLM_INFERENCE_ENABLED = False


@dataclass(frozen=True)
class RoleDecision:
    action: str
    reason: str
    request_type: str | None = None


def normalize_role(role_id: str, command: dict, observation: dict, *, task_input_context=None) -> dict:
    """Snapshot normalized owner observations and verify their cache binding."""
    require(role_id in ROLE_REGISTRY, "UNKNOWN_ROLE")
    require(type(observation) is dict, "ROLE_OBSERVATION_OBJECT_REQUIRED")
    if task_input_context is None:
        value = json_clone(observation)
    else:
        require(type(task_input_context) is ToolInputContext and task_input_context.role_id == role_id
            and task_input_context.task.matches(command)
            and task_input_context.inputs == observation.get("inputs", {}), "EXACT_TASK_ROLE_INPUT_CONTEXT_REQUIRED")
        # Only inputs are shared. Readiness, owner acceptance and mutable result
        # publications keep their detached per-observation values.
        value = json_clone({key: child for key, child in observation.items() if key != "inputs"})
        value["inputs"] = task_input_context.inputs
    value.setdefault("inputs", {})
    value.setdefault("input_refs", [])
    value.setdefault("dependencies", {})
    value.setdefault("result_status", "pending")
    value.setdefault("result_refs", [])
    value.setdefault("missing_fields", [])
    value.setdefault("required", True)
    value.setdefault("tool_inputs_ready", not bool(value["missing_fields"]))
    value.setdefault("reason", None)
    require(type(value["inputs"]) is dict or type(value["inputs"]) is FrozenObject,
            "ROLE_INPUT_OBJECT_REQUIRED")
    require(type(value["input_refs"]) is list and all(type(ref) is dict and ref for ref in value["input_refs"]), "ROLE_INPUT_REFERENCES_REQUIRED")
    require(type(value["result_refs"]) is list and all(type(ref) is dict and ref for ref in value["result_refs"]), "ORIGINAL_RESULT_REFERENCES_REQUIRED")
    require(type(value["result_status"]) is str and value["result_status"] in RESULT_STATUSES, "ROLE_RESULT_STATUS")
    require(type(value["required"]) is bool, "ROLE_REQUIRED_BOOLEAN")
    require(type(value["tool_inputs_ready"]) is bool, "TOOL_INPUT_READINESS_BOOLEAN")
    require(type(value["dependencies"]) is dict, "ROLE_DEPENDENCY_MANIFEST_REQUIRED")
    for dependency, fingerprint in value["dependencies"].items():
        require(dependency in ROLE_REGISTRY and dependency != role_id, "ROLE_DEPENDENCY_IDENTITY")
        hash_required(fingerprint, "ROLE_DEPENDENCY_FINGERPRINT_REQUIRED")
    if "fingerprint_dependencies" in value:
        require(type(value["fingerprint_dependencies"]) is dict, "SCIENTIFIC_FINGERPRINT_DEPENDENCIES_REQUIRED")
        for name, fingerprint in value["fingerprint_dependencies"].items():
            text_required(name, "SCIENTIFIC_DEPENDENCY_NAME_REQUIRED")
            hash_required(fingerprint, "SCIENTIFIC_DEPENDENCY_FINGERPRINT_REQUIRED")
    semantics = fingerprint_semantics(value)
    require(value.get("fingerprint_dependency_semantics", semantics) == semantics,
            "FINGERPRINT_DEPENDENCY_SEMANTICS_MISMATCH")
    value["fingerprint_dependency_semantics"] = semantics
    require(type(value["missing_fields"]) is list, "ROLE_MISSING_FIELDS_REQUIRED")
    for missing in value["missing_fields"]:
        require(type(missing) is str and bool(missing.strip()) or type(missing) is dict and bool(missing.get("field")), "SCOPED_MISSING_FIELD_REQUIRED")
        if type(missing) is dict:
            text_required(missing["field"], "SCOPED_MISSING_FIELD_NAME_REQUIRED")
            require(missing.get("request_type", "EvidenceRequest") in {"EvidenceRequest", "ReviewRequest"}, "REQUEST_TYPE")
    identity = value.get("identity", {})
    require(type(identity) is dict, "ROLE_IDENTITY_OBJECT_REQUIRED")
    base = {**command["freeze_ref"]["identity"], "workflow_path": "path_b"}
    require(all(key not in identity or identity[key] == field for key, field in base.items()), "ROLE_SCOPE_IDENTITY_MISMATCH")
    value["identity"] = {**base, **identity}
    fingerprint = fingerprint_from_observation(role_id, command, value)
    if "input_fingerprint" in value:
        require(value["input_fingerprint"] == fingerprint, "ROLE_INPUT_FINGERPRINT_MISMATCH")
    value["input_fingerprint"] = fingerprint
    value["result_refs"] = validate_result_refs(value["result_refs"], role_id=role_id,
        command=command, fingerprint=fingerprint, responsibility_ids=ROLE_REGISTRY[role_id].responsibility_ids)
    if "accepted_result_refs" in value:
        value["accepted_result_refs"] = validate_result_refs(value["accepted_result_refs"], role_id=role_id,
            command=command, fingerprint=fingerprint, responsibility_ids=ROLE_REGISTRY[role_id].responsibility_ids)
    if "eligibility" in value:
        eligibility = value["eligibility"]
        require(type(eligibility) is dict and eligibility.get("status") in {"eligible", "unknown", "ineligible"}
                and type(eligibility.get("scopes")) is list, "ROLE_SCOPED_ELIGIBILITY_REQUIRED")
    if "adoption_dependencies" in value:
        require(type(value["adoption_dependencies"]) is list and all(type(ref) is dict and ref
                for ref in value["adoption_dependencies"]), "ADOPTION_DEPENDENCY_REFERENCES_REQUIRED")
    if value["result_status"] in {"available", "partial"}:
        require(bool(value["result_refs"]), "AVAILABLE_RESULT_REQUIRES_ORIGINAL_REFS")
    tool = value.get("tool")
    if tool is not None:
        require(type(tool) is dict, "TOOL_DESCRIPTOR_REQUIRED")
        for name in ("tool_id", "version", "responsibility_id"):
            text_required(tool.get(name), "TOOL_DESCRIPTOR_REQUIRED:" + name)
        require(tool["responsibility_id"] in ROLE_REGISTRY[role_id].responsibility_ids, "TOOL_RESPONSIBILITY_OWNER_MISMATCH")
        require(tool.get("side_effect") in {"read", "write"}, "TOOL_SIDE_EFFECT_MUST_BE_EXPLICIT")
        text_required(tool.get("kind", "deterministic"), "TOOL_KIND_REQUIRED")
    return value


def tool_disabled(tool: dict | None) -> bool:
    if tool is None:
        return False
    return tool.get("kind") in {"formal_solver", "solver", "llm", "inference", "llm_inference"} or tool.get("capability") in {"formal_search", "nsga_ii", "llm", "inference"}


def decide(role_id: str, observation: dict, roles: dict[str, dict], *, reusable: dict | None = None,
           dispatch_completed: bool = False) -> RoleDecision:
    """No fixed chain: readiness is declared per role by its exact owner port."""
    require(role_id in ROLE_REGISTRY, "UNKNOWN_ROLE")
    if not observation["required"]:
        return RoleDecision("complete", "ROLE_NOT_REQUESTED")
    if tool_disabled(observation.get("tool")):
        return RoleDecision("complete", "FORMAL_SOLVER_AND_LLM_DISABLED")
    for dependency, fingerprint in observation["dependencies"].items():
        current = roles[dependency]
        if current.get("input_fingerprint") != fingerprint or current.get("task_status") != "completed" or current.get("result_status") not in {"available", "not_applicable"}:
            return RoleDecision("wait", "DEPENDENCY_NOT_CLOSED:" + dependency)
    if observation["missing_fields"]:
        if observation.get("tool") is not None and observation["tool_inputs_ready"] and not dispatch_completed:
            return RoleDecision("invoke", "EXACT_TOOL_INPUTS_READY_OTHER_CLAIMS_REMAIN_PARTIAL")
        review = any(type(item) is dict and item.get("request_type") == "ReviewRequest" for item in observation["missing_fields"])
        return RoleDecision("request", "SCOPED_EVIDENCE_OR_REVIEW_MISSING", "ReviewRequest" if review else "EvidenceRequest")
    if observation["result_status"] == "available":
        if not observation.get("accepted_result_refs"):
            return RoleDecision("wait", "RESULT_ACCEPTANCE_UNRECORDED_OR_UNCONFIRMED")
        return RoleDecision("reuse", "CURRENT_ORIGINAL_OWNER_RESULT")
    if observation["result_status"] == "not_applicable":
        return RoleDecision("complete", observation.get("reason") or "OWNER_DECLARED_NOT_APPLICABLE")
    if observation["result_status"] == "pending" and reusable is not None:
        return RoleDecision("reuse", "MATCHING_CURRENT_DEPENDENCIES" if reusable.get("source") == "current" else "MATCHING_PREDECESSOR_DEPENDENCIES")
    if observation["result_status"] == "blocked" and role_id == "optimisation":
        return RoleDecision("complete", observation.get("reason") or "FORMAL_SEARCH_DISABLED")
    if observation["result_status"] in {"failed", "stale", "blocked"}:
        return RoleDecision("wait", observation.get("reason") or "OWNER_RESULT_" + observation["result_status"].upper())
    if observation.get("tool") is not None:
        if not observation["tool_inputs_ready"]:
            return RoleDecision("wait", "OWNING_TOOL_INPUTS_NOT_READY")
        return RoleDecision("invoke", "EXACT_ROLE_INPUTS_READY")
    return RoleDecision("wait", observation.get("reason") or "OWNING_TOOL_OR_RESULT_UNAVAILABLE")
