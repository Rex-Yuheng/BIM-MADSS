"""Task-versioned Agent registries; historical role identities remain exact."""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from .contracts import (DECISION_POLICY_VERSION, POLICY_VERSION, RESULT_STATUSES, hash_required, json_clone,
    require, role_input_fingerprint, text_required, validate_result_refs,
    fingerprint_from_observation, fingerprint_semantics)
from .policy import SIX_POLICY, SIX_DECISION_POLICY, SIX_ROLE_IDS, is_six, autonomous
from .task_context import FrozenObject, ToolInputContext


@dataclass(frozen=True)
class RoleSpec:
    role_id: str
    responsibility_ids: tuple[str, ...]
    result_boundary: str
    policy_version: str = POLICY_VERSION

    @property
    def allowed_actions(self) -> frozenset[str]:
        if self.role_id == "optimisation" and self.policy_version != SIX_POLICY:
            return frozenset({"complete"})  # Explicit search has its own command and Owner.
        return frozenset({"wait", "request", "reuse", "invoke", "complete", "complete_with_gaps", "fail"})


ROLE_REGISTRY = MappingProxyType({role: RoleSpec(role, (role,), boundary) for role, boundary in (
    ("project_bim_context", "context_and_source_evidence"),
    ("material_component_binding", "reviewed_bindings_not_objectives"),
    ("environmental_assessment", "owner_environmental_result_refs"),
    ("economic_assessment", "owner_economic_result_refs"),
    ("social_assessment", "non_aggregated_diagnostics_not_constraints"),
    ("constraint_evidence_quality", "separate_constraint_and_quality_evidence"),
    ("optimisation", "composition_only_formal_solver_disabled"),
    ("explanation", "read_only_upstream_refs_no_ranking_or_selection"),
)})


SIX_ROLE_REGISTRY = MappingProxyType({role: RoleSpec(role, (role,), boundary, SIX_POLICY) for role, boundary in (
    ("project_bim_context", "exact_context_bindings_and_scoped_input_requests"),
    ("environmental_assessment", "owner_environmental_result_refs"),
    ("economic_assessment", "owner_lifecycle_and_initial_cost_result_refs"),
    ("social_assessment", "source_performance_applicability_and_coverage"),
    ("optimisation", "bounded_original_component_search"),
    ("explanation", "bounded_decision_analysis_and_evidence_requests"),
)})


def registry_for(command):
    if is_six(command):
        return SIX_ROLE_REGISTRY
    if command['schema_version'] == 'mas-agent-run-command/2.0':
        from .legacy_responsibilities import REGISTRY
        return REGISTRY
    require(command['schema_version'] == 'mas-agent-run-command/2.1', 'AGENT_COMMAND_SCHEMA')
    return ROLE_REGISTRY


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
    require(role_id in registry_for(command), "UNKNOWN_ROLE")
    require(type(observation) is dict, "ROLE_OBSERVATION_OBJECT_REQUIRED")
    require(observation.get('requested_by') is None or observation['requested_by'] in registry_for(command),
            'REQUESTING_AGENT_IDENTITY_REQUIRED')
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
        require(dependency in registry_for(command) and dependency != role_id, "ROLE_DEPENDENCY_IDENTITY")
        hash_required(fingerprint, "ROLE_DEPENDENCY_FINGERPRINT_REQUIRED")
    if autonomous(command):
        dependencies = value.get("dependency_result_refs", {})
        require(type(dependencies) is dict and dependencies.keys() <= value["dependencies"].keys(),
                "EXACT_ACCEPTED_DEPENDENCY_ROLE_REQUIRED")
        for owner, refs in dependencies.items():
            require(bool(refs), "EXACT_ACCEPTED_DEPENDENCY_REFS_REQUIRED")
            validate_result_refs(refs, role_id=owner, command=command,
                fingerprint=value["dependencies"][owner], responsibility_ids=registry_for(command)[owner].responsibility_ids)
        value["dependency_result_refs"] = dependencies
        require(value.get("operation_outcome") in (None, "unrecorded", "settled", "unknown"), "OPERATION_OUTCOME_REQUIRED")
    if "fingerprint_dependencies" in value:
        require(type(value["fingerprint_dependencies"]) is dict, "SCIENTIFIC_FINGERPRINT_DEPENDENCIES_REQUIRED")
        for name, fingerprint in value["fingerprint_dependencies"].items():
            text_required(name, "SCIENTIFIC_DEPENDENCY_NAME_REQUIRED")
            hash_required(fingerprint, "SCIENTIFIC_DEPENDENCY_FINGERPRINT_REQUIRED")
    semantics = fingerprint_semantics(value)
    require(value.get("fingerprint_dependency_semantics", semantics) == semantics,
            "FINGERPRINT_DEPENDENCY_SEMANTICS_MISMATCH")
    value["fingerprint_dependency_semantics"] = semantics
    validate_missing_fields(value["missing_fields"], command)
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
        command=command, fingerprint=fingerprint, responsibility_ids=registry_for(command)[role_id].responsibility_ids)
    if "accepted_result_refs" in value:
        value["accepted_result_refs"] = validate_result_refs(value["accepted_result_refs"], role_id=role_id,
            command=command, fingerprint=fingerprint, responsibility_ids=registry_for(command)[role_id].responsibility_ids)
    if "eligibility" in value:
        eligibility = value["eligibility"]
        require(type(eligibility) is dict and eligibility.get("status") in {"eligible", "unknown", "ineligible"}
                and type(eligibility.get("scopes")) is list, "ROLE_SCOPED_ELIGIBILITY_REQUIRED")
    if autonomous(command):
        validate_accepted_outcome(value)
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
        require(tool["responsibility_id"] in registry_for(command)[role_id].responsibility_ids, "TOOL_RESPONSIBILITY_OWNER_MISMATCH")
        require(tool.get("side_effect") in {"read", "write"}, "TOOL_SIDE_EFFECT_MUST_BE_EXPLICIT")
        text_required(tool.get("kind", "deterministic"), "TOOL_KIND_REQUIRED")
    return value


def validate_missing_fields(fields, command):
    require(type(fields) is list, "ROLE_MISSING_FIELDS_REQUIRED")
    for missing in fields:
        require(type(missing) is str and bool(missing.strip()) or type(missing) is dict and bool(missing.get("field")), "SCOPED_MISSING_FIELD_REQUIRED")
        if type(missing) is dict:
            text_required(missing["field"], "SCOPED_MISSING_FIELD_NAME_REQUIRED")
            require(missing.get("request_type", "EvidenceRequest") in {"EvidenceRequest", "ReviewRequest"}, "REQUEST_TYPE")
            if autonomous(command):
                text_required(missing.get("reason"), "SCOPED_MISSING_FIELD_REASON_REQUIRED")
                require(type(missing.get("request_required", True)) is bool, "SCOPED_REQUEST_REQUIREMENT_BOOLEAN")


def validate_accepted_outcome(outcome):
    accepted = outcome.get("accepted_result_refs", [])
    if accepted:
        eligibility = outcome.get("eligibility")
        require(outcome.get("operation_outcome") == "settled"
            and type(eligibility) is dict and eligibility.get("status") == "eligible" and type(eligibility.get("scopes")) is list
            and outcome["result_status"] in {"available", "partial"}
            and all(ref in outcome.get("result_refs", []) for ref in accepted),
            "EXACT_SETTLED_ELIGIBLE_ACCEPTANCE_REQUIRED")


def tool_disabled(tool: dict | None) -> bool:
    if tool is None:
        return False
    return tool.get("kind") in {"formal_solver", "solver", "llm", "inference", "llm_inference"} or tool.get("capability") in {"formal_search", "nsga_ii", "llm", "inference"}


def decide(role_id: str, observation: dict, roles: dict[str, dict], *, reusable: dict | None = None,
           dispatch_completed: bool = False, decision_policy_version: str | None = None) -> RoleDecision:
    """No fixed chain: readiness is declared per role by its exact owner port."""
    require(role_id in (SIX_ROLE_REGISTRY if decision_policy_version == SIX_DECISION_POLICY else ROLE_REGISTRY), "UNKNOWN_ROLE")
    if decision_policy_version in (DECISION_POLICY_VERSION, SIX_DECISION_POLICY):
        return _decide_autonomous(role_id, observation, roles, reusable, dispatch_completed)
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


def _decide_autonomous(role_id, observation, roles, reusable, dispatch_completed):
    if not observation["required"]:
        return RoleDecision("complete", "OPTIMISATION_NOT_REQUESTED" if role_id == "optimisation" else "ROLE_NOT_REQUESTED")
    if tool_disabled(observation.get("tool")):
        return RoleDecision("wait", "TOOL_CAPABILITY_DISABLED")
    if observation.get("operation_outcome") == "unknown":
        return RoleDecision("wait", observation.get("reason") or "OWNER_OUTCOME_UNCONFIRMED_RECONCILIATION_REQUIRED")
    if (observation.get("eligibility") or {}).get("status") == "ineligible":
        return RoleDecision("wait", observation.get("reason") or "CURRENT_OWNING_SCOPE_NOT_ELIGIBLE")
    for dependency, fingerprint in observation["dependencies"].items():
        current = roles[dependency]
        if current.get("input_fingerprint") == fingerprint and current.get("task_status") == "failed":
            return RoleDecision("fail", "DEPENDENCY_FAILED:" + dependency)
        if not dependency_ready(current, fingerprint, observation["dependency_result_refs"].get(dependency)):
            return RoleDecision("wait", "DEPENDENCY_NOT_CLOSED:" + dependency)
    status = observation["result_status"]
    accepted = observation.get("accepted_result_refs")
    missing = observation["missing_fields"]
    if observation.get("operation_outcome") == "settled":
        if status == "failed":
            return RoleDecision("fail", observation.get("reason") or "OWNER_RESULT_FAILED")
        if status == "not_applicable":
            return RoleDecision("complete", observation.get("reason") or "OWNER_DECLARED_NOT_APPLICABLE")
        if status == "available" and accepted and not missing:
            if dispatch_completed:
                return RoleDecision("complete", observation.get("reason") or "OWNER_TOOL_RESULT_SETTLED")
            return RoleDecision("reuse", "CURRENT_ORIGINAL_OWNER_RESULT")
        if missing and (status == "unavailable" or (status == "partial" and accepted)):
            return RoleDecision("complete_with_gaps", observation.get("reason") or "SETTLED_SCOPED_GAPS")
    if status in {"available", "partial"}:
        return RoleDecision("wait", "RESULT_ACCEPTANCE_UNRECORDED_OR_UNCONFIRMED")
    if status == "pending" and reusable is not None:
        return RoleDecision("reuse", "MATCHING_CURRENT_DEPENDENCIES" if reusable.get("source") == "current" else "MATCHING_PREDECESSOR_DEPENDENCIES")
    if status in {"pending", "unavailable"} and observation.get("tool") and observation["tool_inputs_ready"]:
        if dispatch_completed:
            return RoleDecision("wait", "OWNER_OPERATION_ALREADY_RETURNED")
        return RoleDecision("invoke", "EXACT_ROLE_INPUTS_READY")
    if missing:
        return RoleDecision("request", "SCOPED_EVIDENCE_OR_REVIEW_MISSING")
    return RoleDecision("wait", observation.get("reason") or "OWNING_TOOL_OR_RESULT_UNAVAILABLE")


def dependency_ready(role, fingerprint, required_refs):
    if (role.get("input_fingerprint") != fingerprint or role.get("operation_outcome") != "settled"
            or role.get("task_status") in {"failed", "cancelled"}
            or (role.get("dispatch") or {}).get("status") in {"intent", "unknown"}):
        return False
    status = role.get("result_status")
    if status == "not_applicable":
        return role.get("task_status") == "completed" and not required_refs
    accepted = role.get("accepted_result_refs", [])
    if (role.get("eligibility") or {}).get("status") != "eligible":
        return False
    if required_refs:
        return status in {"available", "partial"} and all(ref in accepted for ref in required_refs)
    return role.get("task_status") == "completed" and status == "available" and bool(accepted)
