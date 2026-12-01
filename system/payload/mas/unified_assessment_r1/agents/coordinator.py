"""Dependency-driven coordination on an injected, qualified original Store.

One advance performs one bounded pass over the declared role inputs. It never
polls, opens a Store, calls a Host, computes a domain value or starts a solver.
"""
from __future__ import annotations

from contextlib import nullcontext
from typing import Any

from .contracts import (DECISION_POLICY_VERSION, EVENT_SCHEMA, POLICY_VERSION, REQUEST_SCHEMA, RESULT_STATUSES,
    STATE_SCHEMA, ContractViolation, RunStore, RuntimePort, json_clone, require,
    role_input_fingerprint, sha256_json, validate_command, validate_result_refs,
    fingerprint_from_observation, fingerprint_semantics, SCIENTIFIC_FINGERPRINT_SEMANTICS,
    apply_revision_projection, diagnostic_evidence, DIAGNOSTIC_RECEIPT_FORMAT)
from .policy import (SIX_COMPLETION, SIX_DECISION_POLICY, autonomous as policy_autonomous,
                     is_six, output_roles, completion_scope)
from .owner_store import OriginalOwnerRunStore
from .roles import (ROLE_IDS, ROLE_REGISTRY, decide, normalize_role, registry_for,
    validate_accepted_outcome, validate_missing_fields)


SCREENING_COMPLETION_VERSION = "sustainability-screening-outputs/1.0"
SCREENING_AUTONOMY_COMPLETION_VERSION = "sustainability-screening-outputs/1.1"
SCREENING_OUTPUT_ROLES = tuple(role for role in ROLE_IDS if role != "optimisation")
SCREENING_REQUIRED_ROLES = tuple(role for role in SCREENING_OUTPUT_ROLES if role != "social_assessment")


def _validate_completion_scope(scope, command):
    if is_six(command):
        require(scope == completion_scope(command), "SIX_AGENT_COMPLETION_SCOPE_REQUIRED")
        return
    if policy_autonomous(command):
        require(type(scope) is dict and scope.get("status") == "specified"
            and scope.get("mapping_version") == SCREENING_AUTONOMY_COMPLETION_VERSION
            and scope.get("decision_policy_version") == DECISION_POLICY_VERSION
            and command["goals"] == ["sustainability_screening"]
            and scope.get("required_role_ids") == list(SCREENING_REQUIRED_ROLES)
            and scope.get("diagnostic_role_ids") == ["social_assessment"]
            and scope.get("requested_outputs") == list(SCREENING_OUTPUT_ROLES),
            "COMPLETION_SCOPE_MAPPING_REQUIRED")
        return
    if "mapping_version" not in scope:
        return
    required = [role for role in ROLE_IDS if role not in ("social_assessment", "optimisation")]
    require(scope.get("mapping_version") == SCREENING_COMPLETION_VERSION
        and command["goals"] == ["sustainability_screening"]
        and scope.get("status") == "specified" and scope.get("required_role_ids") == required
        and scope.get("diagnostic_role_ids") == ["social_assessment"]
        and type(scope.get("requested_outputs")) is list and len(scope["requested_outputs"]) == 7
        and all(type(value) is str and bool(value.strip()) for value in scope["requested_outputs"])
        and len(set(scope["requested_outputs"])) == 7, "COMPLETION_SCOPE_MAPPING_REQUIRED")


def _role_state(role_id: str, command: dict) -> dict:
    spec = registry_for(command)[role_id]
    return {"role_id": role_id, "responsibility_ids": list(spec.responsibility_ids),
        "policy_version": spec.policy_version, "task_status": "pending", "result_status": "pending",
        "result_refs": [], "input_fingerprint": None, "input_refs": [], "inputs": {},
        "dependencies": {}, "identity": {}, "reason": None, "decision": None,
        "dispatch": None, "reused_from": None, "required": True}


def _validated_read_state(state, run_id):
    """The original Coordinator.read state checks, shared without new meaning."""
    require(state.get("schema_version") == STATE_SCHEMA, "RUN_STATE_SCHEMA_REQUIRED")
    require(type(state.get("revision")) is int and state["revision"] >= 0, "RUN_STATE_INTEGER_REVISION_REQUIRED")
    require(state.get("run_id") == run_id, "RUN_STATE_IDENTITY_MISMATCH")
    require(type(state.get("roles")) is dict and set(state["roles"]) == set(registry_for(state["command"])), "RUN_STATE_VERSIONED_ROLES_REQUIRED")
    command=validate_command(state["command"])
    if policy_autonomous(command):
        _validate_completion_scope(state.get("completion_scope", {}), command)
    registry=registry_for(command)
    require(all(state['roles'][role].get('role_id')==role and
        state['roles'][role].get('responsibility_ids')==list(registry[role].responsibility_ids)
        for role in registry),'RUN_STATE_ROLE_CONTRACT_MISMATCH')
    return state


class Coordinator:
    def __init__(self, store: RunStore, port: RuntimePort, *, after_saved=None, after_saved_state=None):
        self.store, self.port = store, port
        self.after_saved = after_saved
        self.after_saved_state = after_saved_state

    def _task_scope(self, command):
        # Existing injected ports keep their detached-dictionary contract. The
        # original Owner port supplies a bounded immutable operation context.
        scope = getattr(self.port, "task_scope", None)
        return scope(command) if callable(scope) else nullcontext()

    def read(self, run_id: str) -> dict:
        """Read-only: GET must never advance or recover an interrupted dispatch."""
        state = json_clone(self.store.read(run_id))
        return _validated_read_state(state, run_id)

    def read_publication(self, run_id: str) -> dict:
        """Detach one coherent latest-state/event pair without advancing a run."""
        read_pair = getattr(self.store, "read_publication", None)
        if not callable(read_pair):
            # Existing injected RunStore implementations keep their old read API.
            # The genuine original Owner Store has the joint Source-bound method.
            return {"state": self.read(run_id), "events": json_clone(self.store.events(run_id))}
        pair = json_clone(read_pair(run_id))
        require(type(pair) is dict and set(pair) == {"state", "events"}, "RUN_PUBLICATION_PAIR_REQUIRED")
        _validated_read_state(pair["state"], run_id)
        require(type(pair["events"]) is list and all(type(event) is dict for event in pair["events"]),
                "RUN_PUBLICATION_EVENTS_REQUIRED")
        return pair

    def _observe(self, command: dict, *, state=None) -> dict[str, dict]:
        autonomous = policy_autonomous(command)
        if autonomous:
            adopted = {role_id: {name: role[name] for name in ("input_fingerprint", "task_status",
                "result_status", "accepted_result_refs", "adopted_result_refs", "missing_fields") if name in role}
                for role_id, role in (state or {}).get("roles", {}).items()}
            observation = self.port.observe(json_clone(command), adopted_roles=json_clone(adopted))
        else:
            observation = self.port.observe(json_clone(command))
        require(type(observation) is dict and type(observation.get("roles")) is dict, "NORMALIZED_ROLE_OBSERVATIONS_REQUIRED")
        require(set(observation["roles"]) <= set(registry_for(command)), "UNKNOWN_OBSERVED_ROLE")
        self._observed_whole_refs = json_clone(observation.get("whole_result_refs", []))
        require(type(self._observed_whole_refs) is list, "OWNER_WHOLE_RESULT_REFERENCES_REQUIRED")
        self._whole_display_observed = "whole_display_ref" in observation
        self._observed_whole_display = json_clone(observation.get("whole_display_ref"))
        require(self._observed_whole_display is None or type(self._observed_whole_display) is dict,
                "OWNER_WHOLE_DISPLAY_REFERENCE_REQUIRED")
        self._observed_completion_scope = json_clone(observation.get("completion_scope", {
            "status": "unspecified", "reason": "Requested output scope is not specified for this goal."}))
        _validate_completion_scope(self._observed_completion_scope, command)
        task = getattr(self.port, "task_context", None)
        normalized = {}
        for role_id in registry_for(command):
            value = observation["roles"].get(role_id,
                {"reason": "ROLE_NOT_OBSERVED", "result_status": "unavailable"})
            if autonomous:
                value = {**value, "required": role_id in output_roles(command)}
            context = None if task is None else task.tool_inputs(role_id, value.get("inputs", {}))
            normalized[role_id] = normalize_role(role_id, command, value, task_input_context=context)
        return normalized

    def start(self, command: dict) -> dict:
        command = validate_command(command)
        if command['schema_version']=='mas-agent-run-command/2.0':
            # Old schema is exact continuation/readback, never a new registration.
            state=self.read('mas-agent-run:sha256:'+sha256_json(command))
            require(state['command']==command,'PATH_B_ORIGINAL_COMMAND_CHANGED')
            return state
        with self._task_scope(command):
            return self._start(command)

    def _start(self, command: dict) -> dict:
        # The qualified port verifies the exact accepted freeze before a task is
        # persisted. No caller boolean or local JSON file supplies acceptance.
        observations = self._observe(command)
        predecessor = command.get("predecessor_run_id")
        if predecessor:
            previous = self.store.read(predecessor)
            require(previous["command"]["freeze_ref"]["identity"] == command["freeze_ref"]["identity"], "PREDECESSOR_SCOPE_IDENTITY_MISMATCH")
        state = {"schema_version": STATE_SCHEMA, "run_id": "mas-agent-run:sha256:" + sha256_json(command),
            "revision": 0, "command": command, "task_status": "pending",
            "roles": {role_id: _role_state(role_id, command) for role_id in registry_for(command)}, "requests": [],
            "metrics": {"registered_role_count": len(registry_for(command)), "participating_role_ids": [],
                "tool_dispatch_intents": 0, "tool_call_attempts_confirmed": 0,
                "tool_return_receipts": 0, "reconcile_calls": 0,
                "result_reuses": 0, "predecessor_result_reuses": 0,
                "LLM_calls": 0, "formal_solver_runs": 0}, "result_refs": []}
        for role_id, observation in observations.items():
            self._bind_inputs(state["roles"][role_id], observation)
            self._bind_adoption(state["roles"][role_id], observation, same_inputs=False)
        state["owner_whole_result_refs"] = self._observed_whole_refs
        if self._whole_display_observed:
            state["owner_whole_display_ref"] = self._observed_whole_display
        state["completion_scope"] = self._observed_completion_scope
        if self._observed_completion_scope.get("mapping_version") in {
                SCREENING_COMPLETION_VERSION, SCREENING_AUTONOMY_COMPLETION_VERSION, SIX_COMPLETION}:
            state["requested_outputs"] = json_clone(self._observed_completion_scope["requested_outputs"])
        apply_revision_projection(state)
        saved = json_clone(self.store.create(command, state))
        if self.after_saved is not None:self.after_saved(saved["run_id"], saved["revision"])
        if self.after_saved_state is not None:self.after_saved_state(json_clone(saved))
        return saved

    @staticmethod
    def _bind_inputs(role: dict, observation: dict) -> None:
        for name in ("inputs", "input_refs", "input_fingerprint", "dependencies", "identity", "required"):
            role[name] = json_clone(observation[name])
        role["fingerprint_dependency_semantics"] = fingerprint_semantics(observation)
        if "fingerprint_dependencies" in observation:
            role["fingerprint_dependencies"] = json_clone(observation["fingerprint_dependencies"])
        else:
            role.pop("fingerprint_dependencies", None)
        if "dependency_result_refs" in observation:
            role["dependency_result_refs"] = json_clone(observation["dependency_result_refs"])
        if 'requested_by' in observation:
            role['requested_by'] = observation['requested_by']

    @staticmethod
    def _bind_adoption(role: dict, observation: dict, *, same_inputs: bool, autonomous: bool = False) -> None:
        accepted = observation.get("accepted_result_refs", [])
        cached_read = (same_inputs and observation["result_status"] == "pending" and not accepted
            and bool(role.get("accepted_result_refs"))
            and (observation.get("tool") or {}).get("side_effect") == "read"
            and (observation.get("eligibility") or {}).get("status") == "eligible"
            and (not autonomous or observation.get("operation_outcome") != "unknown"))
        # These are current observed result facts. The retained dispatch below
        # independently describes its original operation, even if another
        # request now supplies a reusable result for the same scientific input.
        for name in ("eligibility", "adoption_dependencies", "result_acceptance", "persistence",
                     "operation_outcome", "owner_receipt", "side_effects"):
            if name in observation:
                role[name] = json_clone(observation[name])
            elif not cached_read:
                role.pop(name, None)
        if not cached_read:
            role["accepted_result_refs"] = json_clone(accepted)
        if autonomous and accepted:
            role["result_status"] = observation["result_status"]
            role["result_refs"] = json_clone(observation["result_refs"])

    def _persist(self, state: dict, event_type: str, role_id: str | None, details: dict) -> dict:
        # This snapshot, its event and its operation response are then written
        # by the existing Store transaction. No advance-wide transaction exists.
        apply_revision_projection(state)
        details = {**details, "adoption_snapshot_sha256": state["adoption_snapshot_sha256"]}
        if is_six(state['command']) and role_id is not None:
            role = state['roles'][role_id]
            details['agent_decision'] = {'policy': state['command']['decision_policy_version'],
                'input_fingerprint': role.get('input_fingerprint'), 'action': role.get('decision'),
                'reason': role.get('reason'), 'requested_by': role.get('requested_by'),
                'result_refs': json_clone(role.get('adopted_result_refs', []))}
        event = {"schema_version": EVENT_SCHEMA, "event_type": event_type, "role_id": role_id,
            "details": json_clone(details)}
        event["event_id"] = "mas-agent-event:sha256:" + sha256_json({"run_id": state["run_id"],
            "revision": state["revision"], **event})
        # The original Store detaches submitted and returned state at its boundary.
        original_store = type(self.store) is OriginalOwnerRunStore
        submitted = state if original_store else json_clone(state)
        saved = self.store.update(state["run_id"], state["revision"], submitted,
            event, "mas-agent-state:" + event["event_id"].split(":")[-1])
        if not original_store:
            saved = json_clone(saved)
        if self.after_saved is not None:self.after_saved(saved["run_id"], saved["revision"])
        if self.after_saved_state is not None:self.after_saved_state(json_clone(saved))
        return saved

    @staticmethod
    def _unfinished_dispatch(role: dict) -> bool:
        dispatch = role.get("dispatch") or {}
        return (dispatch.get("status") in {"intent", "unknown"}
            or (dispatch.get("status") == "completed" and
                (dispatch.get("tool") or {}).get("side_effect") == "write"
                and dispatch.get("operation_outcome") != "settled"))

    @staticmethod
    def _same_fingerprint_binding(role: dict, observation: dict) -> bool:
        if fingerprint_semantics(role) != fingerprint_semantics(observation):
            return False
        if fingerprint_semantics(observation) == SCIENTIFIC_FINGERPRINT_SEMANTICS:
            return role.get("fingerprint_dependencies") == observation.get("fingerprint_dependencies")
        return role.get("dependencies") == observation.get("dependencies")

    @staticmethod
    def _settle_requests(state: dict, role_id: str, fingerprint: str, *, resolved: bool) -> bool:
        changed = False
        for request in state["requests"]:
            if request["role_id"] == role_id and request["status"] == "open":
                if request["input_fingerprint"] != fingerprint:
                    request["status"] = "superseded"
                    changed = True
                elif resolved:
                    request["status"] = "resolved"
                    changed = True
        return changed

    def _request(self, state: dict, role_id: str, observation: dict, *, reason: str) -> bool:
        fields = observation["missing_fields"]
        autonomous = policy_autonomous(state["command"])
        if autonomous:
            fields = [field for field in fields if type(field) is not dict or field.get("request_required", True)]
            fields = [field for _, field in sorted({sha256_json(field): field for field in fields}.items())]
        # Distinct Evidence/Review requests preserve each field's actual scope.
        groups: dict[str, list] = {}
        for field in fields:
            kind = field.get("request_type", "EvidenceRequest") if type(field) is dict else "EvidenceRequest"
            groups.setdefault(kind, []).append(json_clone(field))
        changed = False
        desired_ids = set()
        for kind, requested in groups.items():
            request = {"schema_version": REQUEST_SCHEMA, "request_type": kind,
                "role_id": role_id, "identity": observation["identity"],
                "freeze_ref": state["command"]["freeze_ref"],
                "instance_refs": state["command"]["instance_refs"],
                "input_fingerprint": observation["input_fingerprint"],
                "requested_fields": requested, "reason": reason,
                "policy_version": state["command"]["decision_policy_version"] if autonomous else POLICY_VERSION}
            request["request_id"] = "mas-agent-request:sha256:" + sha256_json({"run_id": state["run_id"],
                **{key: value for key, value in request.items() if key != "reason"}})
            desired_ids.add(request["request_id"])
            existing = next((item for item in state["requests"] if item["request_id"] == request["request_id"]), None)
            if existing is None:
                request["status"] = "open"
                state["requests"].append(request)
                changed = True
            elif autonomous and existing["status"] != "open":
                existing["status"] = "open"
                changed = True
        for request in state["requests"]:
            if (request["role_id"] == role_id and request["status"] == "open"
                and request["input_fingerprint"] == observation["input_fingerprint"]
                and request["request_id"] not in desired_ids):
                request["status"] = "superseded"
                changed = True
        return changed

    def _reuse(self, state: dict, role_id: str, observation: dict, *, read_predecessor=None) -> dict | None:
        if observation["result_status"] != "pending" or observation["missing_fields"]:
            return None
        current = state["roles"][role_id]
        if (current.get("input_fingerprint") == observation["input_fingerprint"]
            and self._same_fingerprint_binding(current, observation)
            and current.get("task_status") == "completed" and current.get("result_status") == "available"
            and current.get("accepted_result_refs")):
            return {"role": json_clone(current), "run_id": state["run_id"], "source": "current"}
        dispatch = current.get("dispatch") or {}
        receipt = dispatch.get("receipt") or {}
        tool = observation.get("tool") or {}
        operation = "mas-agent-tool:sha256:" + sha256_json({"run_id": state["run_id"],
            "role_id": role_id, "input_fingerprint": observation["input_fingerprint"], "tool": tool})
        # Recover an exact settled read receipt after adoption metadata was lost;
        # this never retries the tool or grants a scientific write.
        if (current.get("input_fingerprint") == observation["input_fingerprint"]
            and self._same_fingerprint_binding(current, observation)
            and self._same_fingerprint_binding(dispatch, observation)
            and (observation.get("eligibility") or {}).get("status") == "eligible"
            and tool.get("side_effect") == "read" and dispatch.get("tool") == tool
            and dispatch.get("inputs") == observation["inputs"]
            and dispatch.get("input_refs") == observation["input_refs"]
            and dispatch.get("input_fingerprint") == observation["input_fingerprint"]
            and dispatch.get("operation_id") == receipt.get("operation_id") == operation
            and dispatch.get("status") == "completed" and dispatch.get("operation_outcome") == "settled"
            and receipt.get("operation_outcome") == "settled" and receipt.get("result_status") == "available"
            and (receipt.get("side_effects") or {}).get("read_only") is True
            and all((receipt.get("side_effects") or {}).get(name) is False
                for name in ("ENV_called", "ECO_called", "Store_written"))
            and not receipt.get("missing_fields") and receipt.get("accepted_result_refs")
            and all(ref in receipt.get("result_refs", []) for ref in receipt["accepted_result_refs"])):
            refs = validate_result_refs(receipt["accepted_result_refs"], role_id=role_id,
                command=state["command"], fingerprint=observation["input_fingerprint"],
                responsibility_ids=registry_for(state["command"])[role_id].responsibility_ids)
            return {"role": {**json_clone(current), "accepted_result_refs": refs},
                "run_id": state["run_id"], "source": "current"}
        previous_id = state["command"].get("predecessor_run_id")
        if not previous_id:
            return None
        previous = (self.store.read(previous_id) if read_predecessor is None else
                    read_predecessor(previous_id))
        require(previous["command"]["freeze_ref"]["identity"] == state["command"]["freeze_ref"]["identity"], "PREDECESSOR_SCOPE_IDENTITY_MISMATCH")
        role = previous["roles"][role_id]
        if policy_autonomous(state["command"]) and not (
                role.get("operation_outcome") == "settled" and (role.get("eligibility") or {}).get("status") == "eligible"
                and (observation.get("eligibility") or {}).get("status") == "eligible"):
            return None
        if (role.get("input_fingerprint") == observation["input_fingerprint"]
            and self._same_fingerprint_binding(role, observation)
            and role.get("task_status") == "completed" and role.get("result_status") == "available"
            and role.get("accepted_result_refs")):
            return {"role": json_clone(role), "run_id": previous_id}
        return None

    @staticmethod
    def _settled_read_observation(role, observation):
        dispatch = role.get("dispatch") or {}
        receipt = dispatch.get("receipt") or {}
        tool = observation.get("tool") or {}
        if (observation["result_status"] == "pending" and not observation.get("accepted_result_refs")
                and observation.get("operation_outcome") != "unknown"
                and (observation.get("eligibility") or {}).get("status") == "eligible"
                and tool.get("side_effect") == "read" and dispatch.get("tool") == tool
                and dispatch.get("status") == "completed"
                and dispatch.get("operation_id") == receipt.get("operation_id")
                and dispatch.get("operation_outcome") == receipt.get("operation_outcome") == "settled"
                and dispatch.get("input_fingerprint") == observation["input_fingerprint"]
                and dispatch.get("inputs") == observation["inputs"]
                and dispatch.get("input_refs") == observation["input_refs"]
                and dispatch.get("dependency_result_refs", {}) == observation["dependency_result_refs"]
                and all((receipt.get("side_effects") or {}).get(name) is False
                    for name in ("ENV_called", "ECO_called", "Store_written"))
                and (receipt.get("side_effects") or {}).get("read_only") is True):
            return {**observation, **{name: receipt[name] for name in (
                "result_status", "result_refs", "accepted_result_refs", "operation_outcome",
                "missing_fields", "result_acceptance", "persistence", "owner_receipt", "side_effects", "reason") if name in receipt}}
        return observation

    @staticmethod
    def _dependency_order(observations: dict[str, dict]) -> list[str]:
        remaining = {role_id: set(value["dependencies"]) for role_id, value in observations.items()}
        order = []
        while remaining:
            ready = [role_id for role_id in observations if role_id in remaining and not remaining[role_id]]
            if not ready:
                # Cycles stay waiting under the normal typed dependency policy.
                # They never dispatch merely because an iteration budget ends.
                return order + [role_id for role_id in observations if role_id in remaining]
            for role_id in ready:
                order.append(role_id)
                remaining.pop(role_id)
            for dependencies in remaining.values():
                dependencies.difference_update(ready)
        return order

    def advance(self, run_id: str) -> dict:
        """Drain the declared dependency graph without polling unchanged work.

        Each role can dispatch once in this advance. A confirmed call triggers
        a fresh owner observation for downstream projections. There are at most
        eight such activations; a changed input for an already dispatched role
        is retained as stale for a new owner event, never chased in a loop.
        """
        return self._advance(self.read(run_id))

    def _advance(self, state: dict) -> dict:
        run_id = state['run_id']
        if state["task_status"] in {"cancelled", "failed"}:
            return state
        with self._task_scope(state["command"]):
            invoked_roles: set[str] = set()
            adoption_passes = 0
            while True:
                count = len(invoked_roles)
                before_adoption = state.get("adoption_snapshot_sha256")
                state = self._advance_pass(run_id, invoked_roles, initial_state=state)
                if state["task_status"] in {"cancelled", "failed"}:
                    return state
                needs_observation = (policy_autonomous(state["command"])
                    and before_adoption != state.get("adoption_snapshot_sha256"))
                if len(invoked_roles) == count and (not needs_observation or adoption_passes >= len(state["roles"])):
                    return state
                adoption_passes += int(needs_observation and len(invoked_roles) == count)
                state = self.read(run_id)

    def _advance_pass(self, run_id: str, invoked_roles: set[str], *, initial_state=None) -> dict:
        state = self.read(run_id) if initial_state is None else initial_state
        if state["task_status"] in {"cancelled", "failed"}:
            return state
        command = validate_command(state["command"])
        autonomous = policy_autonomous(command)
        if autonomous and self._stop_requested():
            return self._stop_before_dispatch(state)
        observations = self._observe(command, state=state)
        # Qualification replaces top-level references and role fields. The
        # nested values remain untouched apart from request statuses.
        before_qualification = {**state, 'roles': {key: value.copy() for key, value in state['roles'].items()},
                                'requests': [request.copy() for request in state['requests']]}
        state["owner_whole_result_refs"] = self._observed_whole_refs
        if self._whole_display_observed or "owner_whole_display_ref" in state:
            state["owner_whole_display_ref"] = self._observed_whole_display
        # Mapping meaning is pinned at creation. Reading/recovering an old run
        # must not adopt a newly installed goal interpretation.
        saved_scope = state.get("completion_scope", {})
        _validate_completion_scope(saved_scope, command)
        if "mapping_version" in saved_scope:
            require(saved_scope == self._observed_completion_scope,
                    "COMPLETION_SCOPE_CHANGED_REQUIRES_SUCCESSOR")
        invalidated = []
        for role_id, observation in observations.items():
            role = state["roles"][role_id]
            if autonomous:
                observation = self._settled_read_observation(role, observation)
                observations[role_id] = observation
            same_inputs = role["input_fingerprint"] == observation["input_fingerprint"]
            if not same_inputs and self._unfinished_dispatch(role):
                # Keep the old intent and its complete input binding unchanged.
                # New science cannot be attached to that uncertain operation.
                role.update(pending_input_fingerprint=observation["input_fingerprint"],
                    result_status="stale", task_status="waiting", accepted_result_refs=[],
                    eligibility={"status": "unknown", "scopes": [],
                        "reason": "Current inputs differ from the saved unconfirmed operation."},
                    reason="INPUT_CHANGED_DURING_UNCONFIRMED_DISPATCH")
                continue
            if not same_inputs:
                invalidated.append({"role_id": role_id,
                    "previous_input_fingerprint": role["input_fingerprint"],
                    "input_fingerprint": observation["input_fingerprint"]})
                self._bind_inputs(role, observation)
                role.update(task_status="pending", result_status="stale", decision=None,
                    reason="DEPENDENCY_CHANGED", dispatch=None, reused_from=None)
                role.pop("pending_input_fingerprint", None)
                self._settle_requests(state, role_id, observation["input_fingerprint"], resolved=False)
            self._bind_adoption(role, observation, same_inputs=same_inputs, autonomous=autonomous)
            if autonomous:
                role["missing_fields"] = json_clone(observation["missing_fields"])
                role["dependency_result_refs"] = json_clone(observation["dependency_result_refs"])
            if ((observation.get("eligibility") or {}).get("status") == "ineligible"
                    and not observation.get("accepted_result_refs")):
                role.update(result_status="stale", reason="CURRENT_OWNING_SCOPE_NOT_ELIGIBLE")
            # Readiness may change without changing the scientific cache key.
            role["dependencies"] = json_clone(observation["dependencies"])
        if state != before_qualification:
            state = self._persist(state, "current_qualification_changed", None,
                {"reason": "Current owning qualification and adoption were refreshed.",
                 "invalidated_inputs": invalidated})
        previous_state = None

        def read_predecessor(previous_id):
            # The original Store validates this explicit predecessor once for
            # consecutive decisions on one Owner observation. This local value
            # never survives a pass or an owning tool call. Current-run writes
            # still use every original Store authorization/CAS/chain guard.
            nonlocal previous_state
            if previous_state is None:
                previous_state = self.store.read(previous_id)
            return previous_state

        for role_id in self._dependency_order(observations):
            observation = observations[role_id]
            role = state["roles"][role_id]
            if self._unfinished_dispatch(role):
                # Only explicit resume invokes reconciliation; GET and repeated
                # advance do not poll an unknown owning write or retry it.
                continue
            reusable = self._reuse(state, role_id, observation, read_predecessor=read_predecessor)
            dispatch = role.get("dispatch") or {}
            same_dispatch = dispatch.get("status") == "completed" and dispatch.get("input_fingerprint") == observation["input_fingerprint"]
            decision = decide(role_id, observation, state["roles"], reusable=reusable, dispatch_completed=same_dispatch,
                decision_policy_version=command.get("decision_policy_version"))
            if autonomous:
                require(decision.action in registry_for(command)[role_id].allowed_actions, "ROLE_ACTION_OUTSIDE_DECISION_POLICY")
            before_role = role.copy()
            metrics_changed = False
            requests_changed = False
            role["decision"], role["reason"] = decision.action, decision.reason
            if observation["required"] and role_id not in state["metrics"]["participating_role_ids"]:
                state["metrics"]["participating_role_ids"].append(role_id)
                metrics_changed = True
            if decision.action == "invoke":
                if autonomous and self._stop_requested():
                    return self._stop_before_dispatch(state)
                if role_id in invoked_roles:
                    role.update(task_status="waiting", decision="wait", reason="NEW_INPUT_AFTER_SAME_ADVANCE_DISPATCH")
                    if role != before_role or metrics_changed:
                        state = self._persist(state, "role_waiting", role_id, {"reason": role["reason"]})
                    continue
                if same_dispatch:
                    # A returned partial/unavailable outcome is a result, not
                    # permission to execute the same owner operation again.
                    role.update(task_status="waiting", decision="wait", reason="OWNER_OPERATION_ALREADY_RETURNED")
                    if role != before_role or metrics_changed:
                        state = self._persist(state, "role_waiting", role_id, {"reason": role["reason"]})
                    continue
                invoked_roles.add(role_id)
                # Confirmed and unknown tool outcomes both end this read scope.
                previous_state = None
                state = self._dispatch(state, role_id, observation)
                if state["task_status"] == "cancelled":
                    return state
                continue
            if decision.action == "reuse":
                refs = reusable["role"]["accepted_result_refs"] if decision.reason in {"MATCHING_PREDECESSOR_DEPENDENCIES", "MATCHING_CURRENT_DEPENDENCIES"} else observation["accepted_result_refs"]
                source = ({"run_id": reusable["run_id"], "role_id": role_id}
                    if decision.reason == "MATCHING_PREDECESSOR_DEPENDENCIES" else
                    role["reused_from"] if decision.reason == "MATCHING_CURRENT_DEPENDENCIES" else None)
                newly_reused = (role["result_status"] != "available" or role["result_refs"] != refs
                    or role["reused_from"] != source or (autonomous and role["task_status"] != "completed"))
                role.update(task_status="completed", result_status="available", result_refs=json_clone(refs), reused_from=source)
                role["accepted_result_refs"] = json_clone(refs)
                if autonomous and reusable and decision.reason in {"MATCHING_PREDECESSOR_DEPENDENCIES", "MATCHING_CURRENT_DEPENDENCIES"}:
                    for name in ("operation_outcome", "eligibility", "adoption_dependencies", "result_acceptance", "persistence", "side_effects"):
                        if name in reusable["role"]:
                            role[name] = json_clone(reusable["role"][name])
                requests_changed = self._settle_requests(state, role_id, observation["input_fingerprint"], resolved=True)
                if newly_reused:
                    state["metrics"]["result_reuses"] += 1
                    state["metrics"]["predecessor_result_reuses"] += int(source is not None)
                    metrics_changed = True
            elif decision.action == "complete_with_gaps":
                role.update(task_status="completed", result_status=observation["result_status"],
                    result_refs=json_clone(observation["result_refs"]), reused_from=None)
                requests_changed = self._settle_requests(state, role_id, observation["input_fingerprint"], resolved=False)
                requests_changed |= self._request(state, role_id, observation, reason=decision.reason)
            elif decision.action == "fail":
                role.update(task_status="failed", result_status="failed", result_refs=json_clone(observation["result_refs"]),
                    accepted_result_refs=[], reused_from=None)
                requests_changed = self._settle_requests(state, role_id, observation["input_fingerprint"], resolved=True)
            elif decision.action == "complete":
                status = "not_applicable" if not observation["required"] else (
                    "blocked" if decision.reason == "FORMAL_SOLVER_AND_LLM_DISABLED" else observation["result_status"])
                role.update(task_status="completed", result_status=status,
                    result_refs=json_clone(observation["result_refs"]), reused_from=None)
                requests_changed = self._settle_requests(state, role_id, observation["input_fingerprint"], resolved=True)
            elif decision.action == "request":
                # Preserve a returned partial diagnostic and its exact original
                # refs while the remaining scope waits for evidence.
                if observation["result_refs"]:
                    role["result_refs"] = json_clone(observation["result_refs"])
                    role["result_status"] = observation["result_status"]
                elif not same_dispatch:
                    role["result_status"] = observation["result_status"]
                    role["result_refs"] = []
                role["task_status"] = "waiting"
                requests_changed = self._settle_requests(state, role_id, observation["input_fingerprint"], resolved=False)
                requests_changed |= self._request(state, role_id, observation, reason=decision.reason)
            else:
                role["task_status"] = "waiting"
                if not same_dispatch:
                    role["result_status"] = observation["result_status"]
                    role["result_refs"] = json_clone(observation["result_refs"])
            if role != before_role or metrics_changed or requests_changed:
                event_type = {"reuse": "role_result", "complete": "role_result", "complete_with_gaps": "role_result",
                    "fail": "role_result", "request": "role_requested", "wait": "role_waiting"}[decision.action]
                state = self._persist(state, event_type, role_id,
                    {"decision": role["decision"], "reason": role["reason"],
                     "input_fingerprint": role["input_fingerprint"], "result_status": role["result_status"],
                     "result_refs": role["result_refs"]})
        return self._finish_pass(state)

    def _stop_requested(self):
        stop_requested = getattr(self.port, "stop_requested", None)
        return callable(stop_requested) and stop_requested()

    def _stop_before_dispatch(self, state, *, unissued_role=None):
        if unissued_role is not None:
            dispatch = state["roles"][unissued_role]["dispatch"]
            require(dispatch["status"] == "intent", "UNISSUED_DISPATCH_INTENT_REQUIRED")
            dispatch.update(status="not_started", reason="OWNER_STOP_BEFORE_TOOL_ENTRY")
        return self._cancel_state(state, "owner-stop:" + state["run_id"])

    def _dispatch(self, state: dict, role_id: str, observation: dict) -> dict:
        operation = "mas-agent-tool:sha256:" + sha256_json({"run_id": state["run_id"],
            "role_id": role_id, "input_fingerprint": observation["input_fingerprint"], "tool": observation["tool"]})
        role = state["roles"][role_id]
        dispatch = role.get("dispatch") or {}
        if dispatch.get("status") == "not_started":
            require(dispatch.get("operation_id") == operation, "RECONCILED_OPERATION_INPUT_DRIFT")
        role.update(task_status="running", decision="invoke", reason="EXACT_ROLE_INPUTS_READY")
        role["dispatch"] = {"operation_id": operation, "status": "intent",
            "tool": json_clone(observation["tool"]), "input_fingerprint": observation["input_fingerprint"],
            "inputs": json_clone(observation["inputs"]), "input_refs": json_clone(observation["input_refs"]),
            "dependencies": json_clone(observation["dependencies"])}
        role["dispatch"]["fingerprint_dependency_semantics"] = fingerprint_semantics(observation)
        if "fingerprint_dependencies" in observation:
            role["dispatch"]["fingerprint_dependencies"] = json_clone(observation["fingerprint_dependencies"])
        autonomous = policy_autonomous(state["command"])
        if autonomous:
            role["dispatch"]["dependency_result_refs"] = json_clone(observation["dependency_result_refs"])
            if "adoption_dependencies" in observation:
                role["dispatch"]["adoption_dependencies"] = json_clone(observation["adoption_dependencies"])
        bind_dispatch = getattr(self.port, "bind_dispatch", None)
        if dispatch.get("status") == "not_started" and "saved_native_binding" in dispatch:
            role["dispatch"]["saved_native_binding"] = json_clone(dispatch["saved_native_binding"])
        elif callable(bind_dispatch):
            binding = bind_dispatch(json_clone(role["dispatch"]), json_clone(state["command"]))
            if binding is not None:
                require(type(binding) is dict, "SAVED_NATIVE_OPERATION_BINDING_REQUIRED")
                role["dispatch"]["saved_native_binding"] = json_clone(binding)
        state["task_status"] = "running"
        state["metrics"]["tool_dispatch_intents"] += 1
        # A failed CAS or persistence failure raises before any owning tool call.
        state = self._persist(state, "role_dispatched", role_id,
            {"operation_id": operation, "input_fingerprint": observation["input_fingerprint"], "tool": observation["tool"]})
        if autonomous and self._stop_requested():
            return self._stop_before_dispatch(state, unissued_role=role_id)
        try:
            invoke_context = getattr(self.port, "invoke_task_context", None)
            invoke_dispatch = getattr(self.port, "invoke_dispatch", None)
            if callable(invoke_context):
                # The original port consumes immutable normalized inputs. Its
                # boundary still verifies authority and the persisted intent.
                outcome = invoke_context(state["roles"][role_id]["dispatch"], state["command"])
            elif callable(invoke_dispatch):
                outcome = invoke_dispatch(json_clone(state["roles"][role_id]["dispatch"]), json_clone(state["command"]))
            else:
                outcome = self.port.invoke(json_clone(observation["tool"]), json_clone(observation["inputs"]), operation)
        except Exception as error:
            import errno
            import sqlite3
            if ((isinstance(error, OSError) and error.errno == errno.ENOSPC)
                    or (isinstance(error, sqlite3.Error)
                        and getattr(error, 'sqlite_errorcode', None) == sqlite3.SQLITE_FULL)):
                raise
            role = state["roles"][role_id]
            role["dispatch"].update(status="unknown", error=type(error).__name__)
            role["dispatch"]["operation_outcome"] = "unknown"
            role.update(task_status="waiting", reason="OWNER_OUTCOME_UNCONFIRMED_RECONCILIATION_REQUIRED", decision="wait")
            state["metrics"]["tool_call_attempts_confirmed"] += 1
            return self._persist(state, "role_waiting", role_id,
                {"operation_id": operation, "reason": role["reason"], "exception_type": type(error).__name__})
        # If result persistence fails, the already persisted intent survives.
        # resume() reconciles it; there is deliberately no automatic retry.
        state["metrics"]["tool_call_attempts_confirmed"] += 1
        state["metrics"]["tool_return_receipts"] += 1
        return self._record_outcome(state, role_id, outcome, observation=observation)

    def _record_outcome(self, state: dict, role_id: str, outcome: dict, *, observation: dict | None = None,
                        reconciled: bool = False) -> dict:
        require(type(outcome) is dict and type(outcome.get("result_status")) is str
            and outcome["result_status"] in RESULT_STATUSES, "TOOL_RESULT_STATUS_REQUIRED")
        refs = outcome.get("result_refs", [])
        missing = outcome.get("missing_fields", [])
        require(type(refs) is list and all(type(ref) is dict and ref for ref in refs), "TOOL_ORIGINAL_RESULT_REFS_REQUIRED")
        require(type(missing) is list, "TOOL_MISSING_FIELDS_REQUIRED")
        if outcome["result_status"] in {"available", "partial"}:
            require(bool(refs), "TOOL_AVAILABLE_RESULT_REQUIRES_ORIGINAL_REFS")
        role = state["roles"][role_id]
        if "operation_id" in outcome:
            require(outcome["operation_id"] == role["dispatch"]["operation_id"], "OWNER_RESULT_OPERATION_ID_MISMATCH")
        refs = validate_result_refs(refs, role_id=role_id, command=state["command"],
            fingerprint=role["input_fingerprint"], responsibility_ids=registry_for(state["command"])[role_id].responsibility_ids)
        tool = role["dispatch"].get("tool") or {}
        if (state["command"].get("diagnostic_receipt_format") == DIAGNOSTIC_RECEIPT_FORMAT
                and (tool.get("tool_id") or "").startswith("diagnose:")
                and outcome.get("operation_outcome") == "settled"):
            require(outcome.get("operation_id") == role["dispatch"]["operation_id"]
                    and len(refs) == 1 and refs[0].get("kind") == "deterministic_diagnostic",
                    "EXACT_DIAGNOSTIC_RETURN_REFERENCE_REQUIRED")
            payload = refs[0].get("payload") or {}
            require(payload.get("schema_version") == DIAGNOSTIC_RECEIPT_FORMAT
                    and payload.get("operation_id") == outcome["operation_id"]
                    and payload.get("input_sha256") == sha256_json(role["dispatch"]["inputs"]),
                    "EXACT_DIAGNOSTIC_INPUT_REFERENCE_CHANGED")
        status = outcome["result_status"]
        settlement = outcome.get("operation_outcome")
        require(settlement is None or settlement in {"settled", "unknown", "unrecorded"}, "OPERATION_OUTCOME_REQUIRED")
        role["dispatch"]["receipt"] = json_clone(outcome)
        for name in ("operation_outcome", "owner_receipt", "persistence", "side_effects",
                     "result_acceptance", "saved_native_binding"):
            if name in outcome:
                if name == "operation_outcome" and settlement == "unrecorded":
                    continue  # A presentation fact does not fill old metadata.
                if name == "saved_native_binding" and name in role["dispatch"]:
                    require(role["dispatch"][name] == outcome[name], "ORIGINAL_SAVED_NATIVE_BINDING_CHANGED")
                role["dispatch"][name] = json_clone(outcome[name])
        settled = settlement == "settled"
        role["dispatch"]["status"] = "completed" if settled else "unknown"
        accepted = validate_result_refs(outcome.get("accepted_result_refs", []), role_id=role_id,
            command=state["command"], fingerprint=role["input_fingerprint"],
            responsibility_ids=registry_for(state["command"])[role_id].responsibility_ids)
        autonomous = policy_autonomous(state["command"])
        if autonomous:
            validate_missing_fields(missing, state["command"])
            validate_accepted_outcome(outcome)
            role["missing_fields"] = json_clone(missing)
            if "adoption_dependencies" in role["dispatch"]:
                role["adoption_dependencies"] = json_clone(role["dispatch"]["adoption_dependencies"])
        # Returned raw science and settlement remain separate. Only an explicit
        # settled qualified return can newly adopt this operation's references.
        role["accepted_result_refs"] = json_clone(accepted if settled else [])
        for name in ("eligibility", "result_acceptance", "persistence", "operation_outcome",
                     "owner_receipt", "side_effects"):
            if name in outcome:
                role[name] = json_clone(outcome[name])
        role.update(result_status=status, result_refs=json_clone(refs),
            task_status=("cancelled" if state["task_status"] == "cancelled" else
                "completed" if settled and (accepted or status == "not_applicable") and not missing else "waiting"),
            reason=outcome.get("reason") if settled else "OWNER_OUTCOME_UNCONFIRMED_RECONCILIATION_REQUIRED",
            decision="complete" if settled else "wait", reused_from=None)
        if autonomous and state["task_status"] != "cancelled":
            if settled and status == "failed":
                role.update(task_status="failed", decision="fail", reason=outcome.get("reason") or "OWNER_RESULT_FAILED")
            elif settled and missing and (status == "unavailable" or (status == "partial" and accepted)):
                role.update(task_status="completed", decision="complete_with_gaps", reason=outcome.get("reason") or "SETTLED_SCOPED_GAPS")
            elif settled and status in {"available", "not_applicable"}:
                role["reason"] = outcome.get("reason") or (
                    "OWNER_TOOL_RESULT_SETTLED" if status == "available" else "OWNER_DECLARED_NOT_APPLICABLE")
        source = observation or {"identity": role["identity"], "missing_fields": missing,
            "input_fingerprint": role["input_fingerprint"]}
        source = {**source, "missing_fields": missing}
        self._settle_requests(state, role_id, role["input_fingerprint"],
            resolved=settled and not missing and bool(accepted or status == "not_applicable"))
        if missing and state["task_status"] != "cancelled" and (not autonomous or settled and status != "failed"):
            self._request(state, role_id, source, reason=outcome.get("reason") or "OWNER_RETURNED_PARTIAL_SCOPE")
        return self._persist(state, "dispatch_reconciled" if reconciled else "role_result", role_id,
            {"operation_id": role["dispatch"]["operation_id"], "input_fingerprint": role["input_fingerprint"],
             "result_status": status, "result_refs": refs, "missing_fields": missing,
             "operation_outcome": settlement or "unrecorded",
             "accepted_result_refs": role["accepted_result_refs"]})

    @staticmethod
    def _diagnostic_delivered(role):
        dispatch = role.get("dispatch") or {}
        receipt = dispatch.get("receipt") or {}
        tool = dispatch.get("tool") or {}
        if not (role.get("result_status") in ("available", "partial")
                and (role.get("eligibility") or {}).get("status") == "eligible"
                and dispatch.get("status") == "completed"
                and dispatch.get("operation_outcome") == receipt.get("operation_outcome") == "settled"
                and dispatch.get("input_fingerprint") == role.get("input_fingerprint")
                and tool.get("tool_id") == "diagnose:social_assessment" and tool.get("side_effect") == "read"):
            return False
        for reference in role.get("accepted_result_refs", []):
            payload = reference.get("payload") or {}
            if (reference in receipt.get("accepted_result_refs", [])
                    and reference.get("kind") == "deterministic_diagnostic"
                    and payload.get("schema_version") in ("mas-agent-diagnostic/1.0", DIAGNOSTIC_RECEIPT_FORMAT)
                    and payload.get("role_id") == "social_assessment"
                    and "SOC_score" in payload and payload["SOC_score"] is None
                    and payload.get("scientific_result_created") is False and payload.get("LLM_calls") == 0
                    and payload.get("input_sha256") == sha256_json(role.get("inputs"))
                    and diagnostic_evidence(role, reference) == role.get("inputs")):
                return True
        return False

    def _finish_pass(self, state: dict) -> dict:
        before = {**state, 'roles': {key: value.copy() for key, value in state['roles'].items()}}
        scope = state.get("completion_scope", {})
        required = scope.get("required_role_ids")
        specified = (scope.get("status") == "specified" and type(required) is list and bool(required)
            and all(role_id in state["roles"] for role_id in required))
        completed = specified and all(state["roles"][role_id]["task_status"] == "completed"
            and state["roles"][role_id]["result_status"] in {"available", "not_applicable"}
            and (state["roles"][role_id].get("accepted_result_refs")
                 or state["roles"][role_id]["result_status"] == "not_applicable") for role_id in required)
        completed = completed and not any(request["status"] == "open" and request["role_id"] in required
                                          for request in state["requests"])
        if scope.get("mapping_version") == SCREENING_COMPLETION_VERSION:
            completed = completed and self._diagnostic_delivered(state["roles"]["social_assessment"])
        state["task_status"] = "completed" if completed else "waiting"
        if policy_autonomous(state["command"]):
            requested = [state["roles"][role_id] for role_id in output_roles(state["command"])]
            terminal = all(role["task_status"] in {"completed", "failed"} and not self._unfinished_dispatch(role)
                           for role in requested)
            failed = any(role["task_status"] == "failed" for role in requested)
            gaps = any(role["decision"] == "complete_with_gaps" for role in requested)
            state["task_status"] = ("failed" if failed else "completed") if terminal else "waiting"
            state["completion_status"] = ("failed" if failed else "completed_with_gaps" if gaps else "completed") if terminal else "waiting"
        apply_revision_projection(state)
        if state != before:
            state = self._persist(state, {"completed": "run_completed", "failed": "run_failed", "waiting": "run_waiting"}[state["task_status"]], None,
                {"task_status": state["task_status"], "open_request_ids": [item["request_id"] for item in state["requests"] if item["status"] == "open"]})
        return state

    def resume(self, run_id: str) -> dict:
        state = self.read(run_id)
        if state["task_status"] == "failed":
            return state
        if state["task_status"] == "cancelled" and not any(
                self._unfinished_dispatch(role) for role in state["roles"].values()):
            return state
        # Re-enter through the original frozen-input read after restart or a
        # prior observation timeout; no in-process view is trusted across calls.
        with self._task_scope(state["command"]):
            return self._resume(state)

    def _resume(self, state: dict) -> dict:
        run_id = state["run_id"]
        cancelled = state["task_status"] == "cancelled"
        reconciled = False
        for role_id in registry_for(state["command"]):
            role = state["roles"][role_id]
            if not self._unfinished_dispatch(role):
                continue
            reconciled = True
            dispatch = role["dispatch"]
            # Frozen input bytes must still match the dispatch intent before
            # any reconciliation result may be attached to their identity.
            expected = fingerprint_from_observation(role_id, state["command"], dispatch)
            require(expected == dispatch["input_fingerprint"] == role["input_fingerprint"], "DISPATCH_INPUT_FINGERPRINT_DRIFT")
            try:
                reconcile_dispatch = getattr(self.port, "reconcile_dispatch", None)
                if callable(reconcile_dispatch):
                    outcome = reconcile_dispatch(json_clone(dispatch), json_clone(state["command"]))
                else:
                    outcome = self.port.reconcile(dispatch["operation_id"])
            except Exception as error:
                import errno
                import sqlite3
                if ((isinstance(error, OSError) and error.errno == errno.ENOSPC)
                        or (isinstance(error, sqlite3.Error)
                            and getattr(error, 'sqlite_errorcode', None) == sqlite3.SQLITE_FULL)):
                    raise
                outcome = {"status": "unknown", "reason": type(error).__name__}
            require(type(outcome) is dict and type(outcome.get("status")) is str
                and outcome["status"] in {"completed", "not_started", "unknown"}, "RECONCILIATION_STATUS_REQUIRED")
            if "operation_id" in outcome:
                require(outcome["operation_id"] == dispatch["operation_id"], "RECONCILIATION_OPERATION_ID_MISMATCH")
            if (policy_autonomous(state["command"])
                    and outcome["status"] == "unknown"):
                if type(outcome.get("result")) is dict:
                    unchanged = dispatch.get("receipt") == outcome["result"]
                else:
                    unchanged = dispatch.get("reconciliation_receipt") == outcome
                if unchanged:
                    continue
            state["metrics"]["reconcile_calls"] += 1
            if outcome["status"] == "completed":
                result = outcome.get("result", outcome)
                state = self._record_outcome(state, role_id, result, reconciled=True)
            elif outcome["status"] == "unknown" and type(outcome.get("result")) is dict:
                # A denied or unconfirmed read may still carry the original
                # receipt and persistence facts. Retain them without adopting.
                require(outcome["result"].get("operation_outcome") != "settled",
                        "UNKNOWN_RECONCILIATION_CANNOT_SETTLE_OPERATION")
                state = self._record_outcome(state, role_id, outcome["result"], reconciled=True)
            else:
                role["dispatch"]["reconciliation_receipt"] = json_clone(outcome)
                supplied_binding = outcome.get("saved_native_binding")
                if supplied_binding is not None and "saved_native_binding" in role["dispatch"]:
                    require(supplied_binding == role["dispatch"]["saved_native_binding"],
                            "ORIGINAL_SAVED_NATIVE_BINDING_CHANGED")
                role["dispatch"]["status"] = outcome["status"]
                role.update(task_status="cancelled" if cancelled else "pending" if outcome["status"] == "not_started" else "waiting",
                    reason=outcome.get("reason") or "OWNER_OUTCOME_UNCONFIRMED_RECONCILIATION_REQUIRED", decision="wait")
                state = self._persist(state, "dispatch_reconciled", role_id,
                    {"operation_id": dispatch["operation_id"], "status": outcome["status"], "reason": role["reason"]})
        if cancelled:
            return state
        return self.advance(run_id) if reconciled else self._advance(state)

    def cancel(self, run_id: str, request_id: str) -> dict:
        require(type(request_id) is str and bool(request_id.strip()), "CANCEL_REQUEST_ID_REQUIRED")
        state = self.read(run_id)
        if state["task_status"] == "cancelled":
            require(state.get("cancel_request_id") == request_id, "CANCEL_REQUEST_ID_CONFLICT")
            return state
        return self._cancel_state(state, request_id)

    def _cancel_state(self, state, request_id):
        state["task_status"], state["cancel_request_id"] = "cancelled", request_id
        state["cancellation_status"] = "cancelled"
        if policy_autonomous(state["command"]):
            state["completion_status"] = "cancelled"
        for role in state["roles"].values():
            if role["task_status"] != "completed":
                role["task_status"] = "cancelled"
        # Cancellation prevents future work; it never asserts that a dispatched
        # external side effect was rolled back or did not happen.
        return self._persist(state, "run_cancelled", None,
            {"request_id": request_id, "unconfirmed_operation_ids": [role["dispatch"]["operation_id"]
                for role in state["roles"].values() if self._unfinished_dispatch(role)]})
