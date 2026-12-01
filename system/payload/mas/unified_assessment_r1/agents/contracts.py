"""Pure, versioned contracts for the authored eight-role Path B successor.

These contracts do not qualify a freeze, a release, an owning Agent or a Store.
The injected port must resolve and verify those facts at their owning seams.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Protocol

from .policy import (SIX_COMMAND_SCHEMA, SIX_DECISION_POLICY, SIX_POLICY, is_six, autonomous, validate_task)
from .task_context import (FrozenArray, FrozenObject, JsonValueError, detached_json,
    json_default)

COMMAND_SCHEMA = "mas-agent-run-command/2.1"
LEGACY_COMMAND_SCHEMA = "mas-agent-run-command/2.0"
STATE_SCHEMA = "mas-agent-run-state/1.0"
EVENT_SCHEMA = "mas-agent-run-event/1.0"
REQUEST_SCHEMA = "mas-agent-request/1.0"
POLICY_VERSION = "eight-agent-policy/1.0"
DECISION_POLICY_VERSION = "eight-agent-decision-policy/1.1"
DIAGNOSTIC_RECEIPT_FORMAT = "mas-agent-diagnostic/1.1"
RUN_STATUSES = frozenset({"pending", "running", "waiting", "completed", "cancelled", "failed"})
RESULT_STATUSES = frozenset({"available", "partial", "pending", "unavailable", "not_applicable", "blocked", "failed", "stale"})
SHA256 = re.compile(r"^[0-9a-f]{64}$")
LEGACY_FINGERPRINT_SEMANTICS = "readiness-dependencies/1.0"
SCIENTIFIC_FINGERPRINT_SEMANTICS = "scientific-dependencies/1.0"
REVISION_PROJECTION_SEMANTICS = "accepted-adoption/1.0"
_ABSENT_FINGERPRINT_DEPENDENCIES = object()


class ContractViolation(ValueError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def require(condition: bool, code: str) -> None:
    if not condition:
        raise ContractViolation(code)


def canonical_json(value: Any) -> str:
    """Canonical JSON; reject non-JSON values and non-finite numbers."""
    def inspect(item: Any) -> None:
        if isinstance(item, (dict, FrozenObject)):
            require(all(type(key) is str for key in item), "JSON_OBJECT_KEYS_MUST_BE_STRINGS")
            for child in item.values():
                inspect(child)
        elif isinstance(item, (list, FrozenArray)):
            for child in item:
                inspect(child)
        else:
            require(item is None or type(item) in (str, bool, int, float), "JSON_VALUE_REQUIRED")
    inspect(value)
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
            allow_nan=False, default=json_default)
    except (TypeError, ValueError) as error:
        raise ContractViolation("CANONICAL_JSON_REQUIRED") from error


def json_clone(value: Any) -> Any:
    # In-process isolation needs a mutable copy, not another JSON parse. Hashes
    # and actual transport/persistence serialization still use canonical_json.
    try:
        return detached_json(value)
    except JsonValueError as error:
        raise ContractViolation(str(error)) from error


def sha256_json(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def text_required(value: Any, code: str) -> None:
    require(type(value) is str and bool(value.strip()), code)


def hash_required(value: Any, code: str) -> None:
    require(type(value) is str and SHA256.fullmatch(value) is not None, code)


def validate_command(command: dict[str, Any]) -> dict[str, Any]:
    require(type(command) is dict, "AGENT_COMMAND_OBJECT_REQUIRED")
    required = {"schema_version", "request_id", "workflow_path", "freeze_ref", "instance_refs", "goals"}
    require(required <= set(command) <= required | {"predecessor_run_id", "decision_policy_version",
                                                    "diagnostic_receipt_format", "task_scope"}, "AGENT_COMMAND_FIELDS")
    require(command["schema_version"] in (COMMAND_SCHEMA, LEGACY_COMMAND_SCHEMA, SIX_COMMAND_SCHEMA), "AGENT_COMMAND_SCHEMA")
    if "decision_policy_version" in command:
        require(command["schema_version"] in (COMMAND_SCHEMA, SIX_COMMAND_SCHEMA)
                and command["decision_policy_version"] == (SIX_DECISION_POLICY if is_six(command) else DECISION_POLICY_VERSION),
                "AGENT_DECISION_POLICY_VERSION_REQUIRED")
    if "diagnostic_receipt_format" in command:
        require(command["diagnostic_receipt_format"] == DIAGNOSTIC_RECEIPT_FORMAT
                and autonomous(command)
                and "predecessor_run_id" not in command, "AGENT_DIAGNOSTIC_RECEIPT_FORMAT_REQUIRED")
    if is_six(command):
        require(command.get("decision_policy_version") == SIX_DECISION_POLICY, "SIX_AGENT_DECISION_POLICY_REQUIRED")
        validate_task(command.get("task_scope"))
    else:
        require("task_scope" not in command, "LEGACY_COMMAND_TASK_SCOPE_FORBIDDEN")
    text_required(command["request_id"], "AGENT_REQUEST_ID_REQUIRED")
    require(command["workflow_path"] == "path_b", "PATH_A_DISPATCHES_ZERO_AGENTS")
    freeze = command["freeze_ref"]
    require(type(freeze) is dict and set(freeze) == {"freeze_id", "sha256", "record_sha256", "identity"}, "EXACT_FREEZE_REFERENCE_REQUIRED")
    for name in ("freeze_id", "sha256", "record_sha256"):
        hash_required(freeze[name], "FREEZE_REFERENCE_HASH_REQUIRED:" + name)
    identity = freeze["identity"]
    require(type(identity) is dict and set(identity) == {"project_id", "assessment_session_id", "snapshot_id", "catalogue_ref"}, "FREEZE_IDENTITY_REQUIRED")
    for name in ("project_id", "assessment_session_id", "snapshot_id"):
        text_required(identity[name], "FREEZE_IDENTITY_REQUIRED:" + name)
    require(type(identity["catalogue_ref"]) is dict and bool(identity["catalogue_ref"]), "FREEZE_CATALOGUE_REFERENCE_REQUIRED")
    from ..catalogue.canonical_identity import validate_active_payload
    validate_active_payload(command)
    instances = command["instance_refs"]
    require(type(instances) is list and bool(instances), "EXACT_INSTANCE_REFERENCES_REQUIRED")
    seen = set()
    binding_names = {"document_id", "element_unique_id", "element_type_id", "version_id", "design_option_id", "design_variant_id"}
    for instance in instances:
        require(type(instance) is dict and set(instance) == {"component_id", "instance_id", "identity_binding"}, "INSTANCE_REFERENCE_FIELDS")
        for name in ("component_id", "instance_id"):
            text_required(instance[name], "INSTANCE_IDENTITY_REQUIRED:" + name)
        binding = instance["identity_binding"]
        require(type(binding) is dict and set(binding) == binding_names, "EXACT_INSTANCE_BINDING_REQUIRED")
        for name in binding_names - {"design_option_id", "design_variant_id"}:
            text_required(binding[name], "INSTANCE_BINDING_REQUIRED:" + name)
        for name in ("design_option_id", "design_variant_id"):
            require(binding[name] is None or type(binding[name]) is str and bool(binding[name].strip()), "INSTANCE_OPTION_IDENTITY_REQUIRED:" + name)
        key = (instance["component_id"], instance["instance_id"])
        require(key not in seen, "DUPLICATE_INSTANCE_REFERENCE")
        seen.add(key)
    require(type(command["goals"]) is list and bool(command["goals"]), "AGENT_GOALS_REQUIRED")
    for goal in command["goals"]:
        text_required(goal, "AGENT_GOAL_NAME_REQUIRED")
    require(len(command["goals"]) == len(set(command["goals"])), "AGENT_GOALS_DUPLICATED")
    if "decision_policy_version" in command:
        require(command["goals"] == ["sustainability_screening"], "AUTONOMOUS_SCREENING_GOAL_REQUIRED")
    if "predecessor_run_id" in command:
        text_required(command["predecessor_run_id"], "PREDECESSOR_RUN_ID_REQUIRED")
    return json_clone(command)


def validate_result_refs(refs: Any, *, role_id: str, command: dict,
                         fingerprint: str, responsibility_ids: tuple[str, ...]) -> list[dict]:
    """Validate normalized references without reissuing original owner claims."""
    require(type(refs) is list, "ORIGINAL_RESULT_REFERENCES_REQUIRED")
    from .roles import registry_for
    expected=registry_for(command)[role_id].responsibility_ids
    require(tuple(responsibility_ids)==expected,'RESULT_REFERENCE_ROLE_CONTRACT_MISMATCH')
    # Scientific producer identity is immutable evidence, not a runtime Agent.
    from .legacy_responsibilities import REGISTRY as original_producers
    result_owners=set(expected)|set(original_producers[role_id].responsibility_ids)
    hashes = {"sha256", "result_sha256", "payload_sha256", "payload_hash", "content_sha256", "record_sha256"}
    for ref in refs:
        require(type(ref) is dict and bool(ref), "ORIGINAL_RESULT_REFERENCE_OBJECT_REQUIRED")
        present = hashes & set(ref)
        require(bool(present), "ORIGINAL_RESULT_REFERENCE_HASH_REQUIRED")
        for name in present:
            hash_required(ref[name], "ORIGINAL_RESULT_REFERENCE_HASH_INVALID:" + name)
        if "role_id" in ref:
            require(ref["role_id"] == role_id, "ORIGINAL_RESULT_REFERENCE_ROLE_MISMATCH")
        if "owner_id" in ref:
            require(ref["owner_id"] in result_owners, "ORIGINAL_RESULT_REFERENCE_OWNER_MISMATCH")
        if "role_input_fingerprint" in ref:
            require(ref["role_input_fingerprint"] == fingerprint, "ORIGINAL_RESULT_REFERENCE_INPUT_MISMATCH")
        for name in ("result_id", "record_id"):
            if name in ref:
                text_required(ref[name], "ORIGINAL_RESULT_REFERENCE_ID_REQUIRED:" + name)
        if "payload" in ref and "payload_sha256" in ref:
            require(sha256_json(ref["payload"]) == ref["payload_sha256"], "ORIGINAL_RESULT_REFERENCE_PAYLOAD_HASH_MISMATCH")
        if ref.get("kind") == "deterministic_diagnostic" and "payload" in ref:
            require(sha256_json(ref["payload"]) == ref.get("sha256"), "DIAGNOSTIC_REFERENCE_PAYLOAD_HASH_MISMATCH")
            payload = ref["payload"]
            if type(payload) is dict and payload.get("schema_version") == DIAGNOSTIC_RECEIPT_FORMAT:
                require(command.get("diagnostic_receipt_format") == DIAGNOSTIC_RECEIPT_FORMAT
                        and set(payload) == {"schema_version","role_id","input_sha256","operation_id",
                                             "SOC_score","LLM_calls","scientific_result_created"}
                        and payload["role_id"] == role_id and payload["SOC_score"] is None
                        and type(payload["LLM_calls"]) is int and payload["LLM_calls"] == 0
                        and payload["scientific_result_created"] is False,
                        "EXACT_DIAGNOSTIC_INPUT_REFERENCE_REQUIRED")
                hash_required(payload["input_sha256"], "DIAGNOSTIC_INPUT_HASH_REQUIRED")
                text_required(payload["operation_id"], "DIAGNOSTIC_OPERATION_ID_REQUIRED")
    return json_clone(refs)


def diagnostic_evidence(role, reference):
    """Read the exact already persisted diagnostic operands for one adopted result."""
    payload = reference.get("payload") or {}
    if reference.get("kind") != "deterministic_diagnostic":
        return None
    if payload.get("schema_version") == "mas-agent-diagnostic/1.0":
        return payload.get("evidence")
    if payload.get("schema_version") != DIAGNOSTIC_RECEIPT_FORMAT:
        return None
    dispatch = role.get("dispatch") or {}
    receipt = dispatch.get("receipt") or {}
    tool = dispatch.get("tool") or {}
    inputs = dispatch.get("inputs")
    require(type(inputs) is dict and payload.get("role_id") == role.get("role_id")
            and dispatch.get("status") == "completed"
            and dispatch.get("operation_outcome") == receipt.get("operation_outcome") == "settled"
            and tool.get("side_effect") == "read" and tool.get("tool_id") == "diagnose:" + role["role_id"]
            and dispatch.get("input_fingerprint") == role.get("input_fingerprint")
            and dispatch.get("operation_id") == receipt.get("operation_id") == payload.get("operation_id")
            and reference in receipt.get("accepted_result_refs", ())
            and reference in receipt.get("result_refs", ())
            and sha256_json(payload) == reference.get("sha256")
            and sha256_json(inputs) == payload.get("input_sha256"), "EXACT_DIAGNOSTIC_INPUT_REFERENCE_CHANGED")
    return inputs


def role_input_fingerprint(role_id: str, command: dict[str, Any], inputs: dict[str, Any],
                           input_refs: list[dict[str, Any]], dependencies: dict[str, str] | None = None,
                           *, fingerprint_dependencies: Any = _ABSENT_FINGERPRINT_DEPENDENCIES,
                           dependency_result_refs: dict | None = None) -> str:
    """Hash only scoped scientific dependencies, never request/event timestamps.

    The owner supplies every applicable version, method, profile, unit and full
    source identity in inputs/refs. Freeze acceptance is separately verified by
    observe(). Its whole-record hash is deliberately not a global cache key:
    a cost-only change need not invalidate unchanged Environmental evidence.
    """
    value = {"policy_version": SIX_POLICY if is_six(command) else POLICY_VERSION, "role_id": role_id,
        "identity": {**command["freeze_ref"]["identity"], "workflow_path": command["workflow_path"]},
        "instance_refs": sorted(command["instance_refs"], key=canonical_json),
        "inputs": inputs, "input_refs": input_refs, "dependencies": dependencies or {}}
    if fingerprint_dependencies is not _ABSENT_FINGERPRINT_DEPENDENCIES:
        require(type(fingerprint_dependencies) is dict, "SCIENTIFIC_FINGERPRINT_DEPENDENCIES_REQUIRED")
        for name, fingerprint in fingerprint_dependencies.items():
            text_required(name, "SCIENTIFIC_DEPENDENCY_NAME_REQUIRED")
            hash_required(fingerprint, "SCIENTIFIC_DEPENDENCY_FINGERPRINT_REQUIRED")
        value["dependencies"] = fingerprint_dependencies
        value["fingerprint_dependency_semantics"] = SCIENTIFIC_FINGERPRINT_SEMANTICS
    if autonomous(command) and dependency_result_refs:
        value["dependency_result_refs"] = {role: sorted(refs, key=canonical_json)
                                           for role, refs in dependency_result_refs.items()}
    # Absence keeps the exact original payload and hash, including its old
    # dependencies behaviour. Explicit {} selects and records the new meaning.
    return sha256_json(value)


def fingerprint_from_observation(role_id: str, command: dict, value: dict) -> str:
    options = ({"fingerprint_dependencies": value["fingerprint_dependencies"]}
               if "fingerprint_dependencies" in value else {})
    return role_input_fingerprint(role_id, command, value["inputs"], value["input_refs"],
                                  value["dependencies"], dependency_result_refs=value.get("dependency_result_refs"), **options)


def fingerprint_semantics(value: dict) -> str:
    return (SCIENTIFIC_FINGERPRINT_SEMANTICS if "fingerprint_dependencies" in value
            else LEGACY_FINGERPRINT_SEMANTICS)


def revision_projection(state: dict) -> dict:
    """Project current accepted references without computing scientific values.

    accepted_result_refs is the owning port's already qualified scope list.
    result_refs remains the returned/history facts on each role. A whole ref
    needs its exact accepted contribution references; no sum is reconstructed.
    """
    is_autonomous = autonomous(state["command"])
    adopted_by_role = {}
    # Canonical role-key order keeps the projection stable across Owner JSON.
    for role_id in sorted(state["roles"]):
        role = state["roles"][role_id]
        refs = role.get("accepted_result_refs", [])
        require(type(refs) is list, "ACCEPTED_RESULT_REFERENCES_REQUIRED")
        eligibility = role.get("eligibility")
        permitted = type(eligibility) is dict and eligibility.get("status") != "ineligible"
        if is_autonomous:
            permitted = (permitted and eligibility.get("status") == "eligible" and role.get("operation_outcome") == "settled"
                         and role.get("result_status") in {"available", "partial"})
        adopted_by_role[role_id] = json_clone(refs if permitted else [])
    ordinary = []
    seen = set()
    for role_id, refs in adopted_by_role.items():
        if role_id == "explanation":
            continue
        for ref in refs:
            key = sha256_json(ref)
            if key not in seen:
                ordinary.append(ref)
                seen.add(key)
    whole = []
    for ref in state.get("owner_whole_result_refs", []):
        required = ref.get("required_contribution_refs")
        if type(required) is list and required and all(sha256_json(row) in seen for row in required):
            whole.append(json_clone(ref))
    permitted_refs = seen | {sha256_json(ref) for ref in whole}
    display = state.get("owner_whole_display_ref")
    required = display.get("required_contribution_refs") if type(display) is dict else None
    pin = display.get("owner_package_pin") if type(display) is dict else None
    valid_display = (type(display) is dict and display.get("kind") == "original_owner_whole_display"
        and display.get("representation_only") is True and display.get("scientific_whole_result") is False
        and display.get("new_scientific_result_issued") is False
        and display.get("instance_refs") == state["command"]["instance_refs"]
        and display.get("freeze_ref") == state["command"]["freeze_ref"]
        and display.get("json_pointer") == "/candidate_ranges/component"
        and type(pin) is dict and type(pin.get("bytes")) is int and pin["bytes"] > 0
        and type(pin.get("sha256")) is str and SHA256.fullmatch(pin["sha256"]) is not None
        and display.get("bytes") == pin["bytes"] and display.get("sha256") == pin["sha256"]
        and type(display.get("context_binding")) is dict and bool(display["context_binding"])
        and type(required) is list and bool(required)
        and all(type(ref) is dict and sha256_json(ref) in seen for ref in required))
    display = json_clone(display) if valid_display else None
    if display is not None:
        permitted_refs.add(sha256_json(display))
    explanation = state["roles"].get("explanation", {})
    required = explanation.get("adoption_dependencies")
    explanation_refs = adopted_by_role.get("explanation", [])
    # New explanations are bound to the exact accepted facts they consume.
    # Legacy opaque payloads remain history, with coverage unrecorded.
    if (state["task_status"] == "cancelled" or type(required) is not list
            or not all(sha256_json(ref) in permitted_refs for ref in required)):
        explanation_refs = []
    if is_autonomous and explanation_refs:
        owners = (("environmental_assessment", "economic_assessment", "social_assessment")
                  if is_six(state['command']) else ("environmental_assessment", "economic_assessment"))
        domains = {sha256_json(ref) for role in owners
                   for ref in adopted_by_role.get(role, [])}
        if not domains or {sha256_json(ref) for ref in required} != domains:
            explanation_refs = []
    adopted_by_role["explanation"] = json_clone(explanation_refs)
    current = list(ordinary)
    for ref in whole + explanation_refs:
        key = sha256_json(ref)
        if key not in seen:
            current.append(ref)
            seen.add(key)
    projection = {"revision_projection_semantics": REVISION_PROJECTION_SEMANTICS,
        "adopted_result_refs": json_clone(current), "result_refs": json_clone(current),
        "whole_result_refs": whole, "explanation_result_refs": json_clone(explanation_refs),
        "aggregate_status": "partial" if current else "unavailable",
        "downstream_enabled": state["task_status"] not in {"cancelled", "failed"},
        "role_adopted_result_refs": adopted_by_role}
    if "owner_whole_display_ref" in state or "whole_display_ref" in state:
        # Representation-only Owner display provenance never enters any
        # scientific result list or substitutes for an issued whole result.
        projection["whole_display_ref"] = display
    projection["adoption_snapshot_sha256"] = sha256_json(projection)
    return projection


def apply_revision_projection(state: dict) -> dict:
    projection = revision_projection(state)
    roles = projection.pop("role_adopted_result_refs")
    for role_id, refs in roles.items():
        state["roles"][role_id]["adopted_result_refs"] = refs
    state.update(projection)
    return state


def validate_revision_projection(state: dict) -> None:
    if "revision_projection_semantics" not in state:
        return  # Historical revisions retain their original bytes and rules.
    require(state["revision_projection_semantics"] == REVISION_PROJECTION_SEMANTICS,
            "REVISION_PROJECTION_SEMANTICS_REQUIRED")
    expected = revision_projection(state)
    roles = expected.pop("role_adopted_result_refs")
    require(all(state.get(key) == value for key, value in expected.items())
            and all(state["roles"][role_id].get("adopted_result_refs") == refs
                    for role_id, refs in roles.items()), "COHERENT_ACCEPTED_REVISION_REQUIRED")


class RunStore(Protocol):
    def create(self, command: dict, initial_state: dict) -> dict: ...
    def read(self, run_id: str) -> dict: ...
    def events(self, run_id: str) -> list[dict]: ...
    def update(self, run_id: str, expected_revision: int, new_state: dict, event: dict, operation_id: str) -> dict: ...
    def list_active(self) -> list[dict]: ...


class RuntimePort(Protocol):
    def observe(self, command: dict) -> dict: ...
    def invoke(self, tool: dict, inputs: dict, operation_id: str) -> dict: ...
    def reconcile(self, operation_id: str) -> dict: ...
