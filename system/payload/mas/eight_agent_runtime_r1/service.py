"""Eight-agent commands on the retained original owner's serial execution seam."""
from __future__ import annotations
from contextlib import ExitStack
import copy
import json
import threading
from .admission import need
from .owner_port import OriginalAssessmentPort, canonical, digest


def public(value):
    if isinstance(value, dict):
        return {k: public(v) for k, v in value.items() if not isinstance(v, bytes)}
    if isinstance(value, list):
        return [public(v) for v in value]
    return value



def published_version_bindings(command, assessment_binding=None):
    """Owner-published provenance; HTTP GET still copies the original cache.

    Runtime corrections do not rewrite a freeze, fingerprints or saved tasks.
    The original run command names the exact assessment used by all roles.
    """
    from .freeze_operation_read import assessment_freeze_reference
    assessment = assessment_freeze_reference(command)
    if assessment_binding is not None:
        need(assessment_binding.get("freeze_ref") == command["freeze_ref"]
             and assessment_binding.get("instance_refs") == command["instance_refs"],
             "EIGHT_AGENT_PUBLICATION_ASSESSMENT_BINDING_MISMATCH")
        assessment = copy.deepcopy(assessment_binding)
    try:
        from normal_entry_pool_bridge_r1 import selected_runtime_build_view
        view = selected_runtime_build_view()
        runtime = {"status": "selected_original_pool_build", "source_identity": dict(view.source_identity),
                   "context_identity": dict(view.context_identity)}
    except (ImportError, ValueError, RuntimeError) as error:
        # A diagnostic read does not repair admission, select a fallback build
        # or turn an unavailable runtime association into execution permission.
        runtime = {"status": "unavailable", "reason": str(error)}
    return {"runtime_build": runtime, "assessment": assessment,
            "material_release_and_mapping_source": "assessment.freeze_ref:/slots",
            "scientific_result_reuse_basis": "original_frozen_operands_and_role_fingerprints",
            "representation_only": True, "new_release_or_freeze_created": False}

def _original_wall_owner(original):
    """Borrow the existing wall entries without bypassing public wrappers."""
    from project_demo_context_r1.service import DemoContextOwnerService
    from new_model_eco_execution_r1.service import _MultiWallECOOwnerService
    current = original
    for wrapper in (DemoContextOwnerService, _MultiWallECOOwnerService):
        if type(current) is wrapper:
            current = vars(current)["original"]
    need(type(vars(current).get("_walls")) is dict, "EIGHT_AGENT_ORIGINAL_WALL_ENTRIES_REQUIRED")
    return current


class UnavailableAgentRunOwnerService:
    """Keep the already-created old service when the new layer cannot recover."""
    def __init__(self, *, original, reason, binding_diagnostics=None):
        self.original, self.authority, self.reason = original, None, reason
        self.public_runs, self.public_events, self.public_preparations = {}, {}, {}
        self.public_start_dispositions = {}
        self.public_binding_diagnostics = copy.deepcopy(binding_diagnostics or {})

    def __getattr__(self, name):
        return getattr(self.original, name)

    def handle(self, operation, payload):
        need(not operation.startswith("agent_"), self.reason)
        return self.original.handle(operation, payload)


class AgentRunOwnerService:
    def __init__(self, *, original, authority=None, unavailable_reason=None, binding_diagnostics=None, history_only=False):
        self.original, self.authority = original, authority
        self.history_only = history_only
        self.reason = unavailable_reason or "EIGHT_AGENT_OWNER_BINDING_REQUIRED"
        self._thread = threading.get_ident()
        self.coordinators, self.run_wall = {}, {}
        self.historical_start_reads = {}
        self.historical_public_runs, self.historical_public_events = {}, {}
        self.continuation_errors = {}
        self.public_runs, self.public_events, self.public_preparations = {}, {}, {}
        self.public_start_dispositions = {}
        self.public_binding_diagnostics = {} if binding_diagnostics is None else binding_diagnostics
        if authority is not None:
            self._wall_owner = _original_wall_owner(original)
            if not history_only:
                self._observe_exact_saved_header()
                self.recover()

    def _observe_exact_saved_header(self):
        predicate = self.authority.software_header_predicate()
        if predicate is None:
            return
        run_id = predicate["run_id"]
        try:
            entry = self._wall_owner._views.for_scope(predicate["owner_scope"])
            from .owner_store import AgentRunOwnerStore
            store = AgentRunOwnerStore(existing_original_entry=entry, owner_authority=self.authority,
                                       capability=self.authority.capability)
            self.public_binding_diagnostics[run_id] = store.read_exact_saved_header_diagnostic()
        except (ValueError, KeyError, TypeError, RuntimeError, OSError) as error:
            self.public_binding_diagnostics[run_id] = {"status": "unknown", "run_id": run_id,
                "request_id": predicate["request_id"], "reason": str(error), "diagnostic_only": True,
                "recovery_qualified": False, "retry_authorized": False}

    def __getattr__(self, name):
        return getattr(self.original, name)

    def _serial(self):
        need(threading.get_ident() == self._thread, "EIGHT_AGENT_ORIGINAL_OWNER_THREAD_REQUIRED")
        need(self.authority is not None, self.reason)
        self.authority.replay()

    def _coordinator(self, wall):
        self._serial()
        if wall not in self.coordinators:
            from .coordinator import Coordinator
            from .owner_store import AgentRunOwnerStore
            state = self._wall_owner._walls.get(wall)
            need(state is not None, "EIGHT_AGENT_INSTANCE_NOT_OBSERVED")
            store = AgentRunOwnerStore(existing_original_entry=state._entry, owner_authority=self.authority,
                capability=self.authority.capability, existing_freeze_entry=state._freeze_entry)
            port = OriginalAssessmentPort(original_service=self.original, freeze_entry=state._freeze_entry, authority=self.authority)
            self.coordinators[wall] = Coordinator(store, port)
        return self.coordinators[wall]

    def _freeze_inputs(self, wall):
        self._serial()
        state = self._wall_owner._walls.get(wall)
        need(state is not None and state.prepared is not None, "EIGHT_AGENT_CURRENT_PREPARATION_REQUIRED")
        prepared = state.prepared
        scopes = [v for v in self.authority.policy["instance_scopes"] if v["instance_id"] == wall]
        need(len(scopes) == 1, "EIGHT_AGENT_EXACT_INSTANCE_SCOPE_REQUIRED")
        capture = json.loads(state.capture_raw)
        native = prepared["native_binding"]
        need(scopes[0]["document_id"] == native["document"]["unique_id"],
             "EIGHT_AGENT_NATIVE_INSTANCE_IDENTITY_CHANGED")
        binding = {"document_id": native["document"]["unique_id"], "element_unique_id": wall,
            "element_type_id": native["native_association"]["wall_type_unique_id"],
            "version_id": capture["observation"]["wall"]["version_guid"],
            "design_option_id": None, "design_variant_id": None}
        # Non-main-model options need the qualified Host's exact identity fields.
        need(native["model_scope"]["design_option"]["status"] == "main_model", "EIGHT_AGENT_DESIGN_OPTION_IDENTITY_REQUIRED")
        instances = [{"component_id": scopes[0]["component_id"], "instance_id": wall, "identity_binding": binding}]
        rows = [row for row in self.original.read_collection()["walls"] if row["wall_unique_id"] == wall]
        need(len(rows) == 1, "EIGHT_AGENT_CURRENT_ROW_REQUIRED")
        inputs = {**copy.deepcopy(prepared["owner_scope"]), "path_id": "Path_B",
            "schema_version": "mas-eight-agent-frozen-inputs/1.0", "instance_refs": copy.deepcopy(instances),
            "preparation_sha256": prepared["preparation_sha256"], "snapshot": copy.deepcopy(prepared["snapshot_identity"]),
            "slots": copy.deepcopy(prepared["selected_slots"]),
            "project_context": {"status": "ready", "context": copy.deepcopy(prepared["project_context"]),
                "context_id": prepared["project_context_id"], "source_ref": {"kind": "original_preparation_context",
                "sha256": prepared["preparation_sha256"]}},
            "demo_context": copy.deepcopy(getattr(self.original, "context_value", {})),
            "scenario": {"study_period_years": 50},
            "shared_replacement_schedule": copy.deepcopy(prepared["shared_replacement_schedule"]),
            "collection": {"schema_version": "mas-current-design-collection-read/0.1-source", "walls": rows},
            "formal_search_runtime_enabled": False, "LLM_execution": False}
        # No accepted ENV result is required to preserve real input identity.
        return state, inputs

    def _compatible_restored_freeze(self, wall, state, inputs):
        """Reuse one verified original freeze; never rewrite its saved inputs."""
        from .outcomes import frozen_input_compatibility
        from .freeze_operation_read import read_original_saved_freeze_operations
        matches, commands, historical = {}, {}, set()
        for run_id, run_wall in self.run_wall.items():
            if run_wall != wall:
                continue
            run = self.public_runs.get(run_id)
            if not run:
                continue
            command = run["command"]
            key = digest(command["freeze_ref"])
            if run_id in self.historical_start_reads:
                historical.add(key)
            elif run.get("task_status") in ("pending", "running", "waiting"):
                commands[key] = command
        self.authority.verify_agent_run_store_binding(state._entry, self.authority.capability)
        for receipt in read_original_saved_freeze_operations(existing_freeze_entry=state._freeze_entry,
                wall_unique_id=wall, expected_instance_refs=inputs["instance_refs"]):
            ref = receipt["freeze_ref"]
            key = digest(ref)
            if key not in historical:
                commands.setdefault(key, {"schema_version": "mas-agent-run-command/1.0",
                    "mode_id": inputs["mode_id"], "workflow_path": "path_b", "freeze_ref": ref,
                    "instance_refs": inputs["instance_refs"], "goals": ["sustainability_screening"]})
        for command in commands.values():
            ref = command["freeze_ref"]
            frozen = state._freeze_entry.read_freeze(freeze_id=ref["freeze_id"])
            self.authority.verify_agent_run_command(command, frozen, self.authority.capability)
            need(frozen.get("accepted_saved_by_original_owner") is True,
                 "EIGHT_AGENT_ORIGINAL_COMPATIBLE_FREEZE_REQUIRED")
            if (frozen["actual_inputs"].get("schema_version") == inputs["schema_version"] and
                    frozen_input_compatibility(frozen["actual_inputs"], inputs)["compatible"]):
                matches[digest(ref)] = frozen
        need(len(matches) <= 1, "EIGHT_AGENT_AMBIGUOUS_COMPATIBLE_ORIGINAL_FREEZE")
        return next(iter(matches.values()), None)

    def preparation(self, wall):
        from .freeze_operation_read import freeze_binding, read_original_freeze_operations
        state, inputs = self._freeze_inputs(wall)
        current_input_sha = freeze_id = digest(inputs)
        try:
            frozen = state._freeze_entry.read_freeze(freeze_id=freeze_id)
        except ValueError as error:
            if str(error) != "PATH_B_FREEZE_NOT_FOUND_IN_ORIGINAL_SCOPE":
                raise
            frozen = None
        binding_inputs = inputs
        if not frozen or not frozen.get("accepted_saved_by_original_owner"):
            frozen = self._compatible_restored_freeze(wall, state, inputs)
            if frozen is not None:
                binding_inputs = frozen["actual_inputs"]
                freeze_id = frozen["input_sha256"]
        result = {"schema_version": "mas-agent-run-preparation/1.0", "preparation_sha256": inputs["preparation_sha256"],
                  "input_sha256": freeze_id, "freeze_binding": freeze_binding(binding_inputs)}
        if freeze_id != current_input_sha:
            result["current_input_sha256"] = current_input_sha
            result["input_compatibility"] = {"status": "same_scientific_inputs_original_freeze_retained",
                "original_freeze_modified": False, "current_packet_is_original_freeze": False,
                "scientific_readiness_granted": False}
        # Publication happens on the same qualified Owner thread. HTTP GET only
        # copies this cache; it never opens/queries the Store or executes a task.
        self.authority.verify_agent_run_store_binding(state._entry, self.authority.capability)
        try:
            result["freeze_operation_receipts"] = read_original_freeze_operations(
                existing_freeze_entry=state._freeze_entry, wall_unique_id=wall,
                expected_input_sha256=freeze_id, expected_instance_refs=inputs["instance_refs"])
            result["freeze_operation_read"] = {"status": "published", "read_only": True}
        except ValueError as error:
            result["freeze_operation_receipts"] = []
            result["freeze_operation_read"] = {"status": "unavailable", "reason": str(error), "read_only": True}
        if not frozen or not frozen.get("accepted_saved_by_original_owner"):
            return {**result, "status": "freeze_required", "freeze_command": {
                "schema_version": "mas-agent-freeze-command/1.0", "wall_unique_id": wall,
                "expected_preparation_sha256": inputs["preparation_sha256"], "expected_input_sha256": freeze_id}}
        ref = {"freeze_id": freeze_id, "sha256": frozen["input_sha256"], "record_sha256": frozen["saved_record_sha256"],
               "identity": {key: inputs[key] for key in ("mode_id", "case_id", "mode_session_id")}}
        return {**result, "status": "available", "command": {"schema_version": "mas-agent-run-command/1.0",
            "mode_id": "material_mode", "workflow_path": "path_b", "freeze_ref": ref,
            "instance_refs": inputs["instance_refs"], "goals": ["sustainability_screening"]}}

    def freeze(self, command):
        need(set(command) == {"schema_version", "request_id", "wall_unique_id", "expected_preparation_sha256", "expected_input_sha256"}
             and command["schema_version"] == "mas-agent-freeze-command/1.0"
             and type(command["request_id"]) is str and bool(command["request_id"].strip()), "EIGHT_AGENT_FREEZE_COMMAND_SCHEMA")
        state, inputs = self._freeze_inputs(command["wall_unique_id"])
        self.authority.verify_agent_run_store_binding(state._entry, self.authority.capability)
        need(command["expected_preparation_sha256"] == inputs["preparation_sha256"]
             and command["expected_input_sha256"] == digest(inputs), "EIGHT_AGENT_NEW_VERSION_CONFIRMATION_REQUIRED")
        saved = state._freeze_entry.accept_start(request_raw=canonical({"schema_version": "mas-path-b-actual-input-freeze/1.0",
            "request_id": command["request_id"], "actual_inputs": inputs}))
        view = self.preparation(command["wall_unique_id"])
        need(view["status"] == "available", "EIGHT_AGENT_FROZEN_INPUT_READBACK_REQUIRED")
        return {"schema_version": "mas-agent-freeze-response/1.0", "status": "reused" if saved.get("idempotent_replay") else "saved",
                "freeze_ref": view["command"]["freeze_ref"], "preparation_sha256": inputs["preparation_sha256"],
                "input_sha256": digest(inputs)}

    def _restore_granted_start_reads(self):
        """Borrow original resources for Root's exact historical read grants."""
        self._serial()
        try:
            commands = self.authority.pending_start_disposition_commands()
        except (ValueError, KeyError, TypeError, RuntimeError, OSError) as error:
            for grant in self.authority.policy.get("pending_start_disposition_reads", []):
                self.historical_start_reads.setdefault(grant["run_id"], {"reason": str(error)})
            return
        for item in commands:
            grant, command = item["grant"], item["command"]
            run_id = grant["run_id"]
            try:
                entry = self._wall_owner._views.for_scope(grant["owner_scope"])
                need(self.authority.verify_agent_start_disposition_grant(
                    entry, command, self.authority.capability) == grant,
                    "EIGHT_AGENT_HISTORICAL_START_READ_GRANT_MISMATCH")
                retained = self.historical_start_reads.get(run_id)
                if retained is not None:
                    need(retained.get("grant") == grant
                         and canonical(retained.get("command")) == canonical(command)
                         and retained["coordinator"].store.entry is entry,
                         "EIGHT_AGENT_HISTORICAL_START_READ_IDENTITY_CHANGED")
                    continue
                from .coordinator import Coordinator
                from .owner_store import AgentRunOwnerStore
                store = AgentRunOwnerStore(existing_original_entry=entry,
                    owner_authority=self.authority, capability=self.authority.capability)
                port = OriginalAssessmentPort(original_service=self.original,
                    freeze_entry=store.freeze, authority=self.authority)
                self.historical_start_reads[run_id] = {"grant": copy.deepcopy(grant),
                    "command": copy.deepcopy(command), "coordinator": Coordinator(store, port)}
            except (ValueError, KeyError, TypeError, RuntimeError, OSError) as error:
                self.historical_start_reads[run_id] = {"reason": str(error)}

    def recover(self):
        self._restore_granted_start_reads()
        with ExitStack() as reads:
            discard_reads, resumed = [], False
            for wall in self._wall_owner._walls:
                coordinator = self._coordinator(wall)
                handoff = getattr(coordinator.store, "_recovery_publication_handoff", None)
                if callable(handoff):
                    discard = reads.enter_context(handoff())
                    discard_reads.append(discard)
                    if resumed:
                        discard()
                recovered = coordinator.store.list_runs(exclude_read_only_start_grants=True)
                for state in recovered:
                    self.run_wall[state["run_id"]] = wall
                    # A settled input wait has no new work merely because the
                    # process restarted. Accepted input events still advance it via
                    # _continue_accepted_inputs; unfinished dispatches reconcile.
                    unfinished = any(coordinator._unfinished_dispatch(role) for role in state["roles"].values())
                    if state["task_status"] in ("pending", "running") or (
                        state["task_status"] != "failed" and unfinished):
                        resumed = True
                        for discard in discard_reads:
                            discard()
                        coordinator.resume(state["run_id"])
            self.publish()

    def publish_completed_agent_operation(self, operation, command, completion):
        """Late Future outcome plus exact original read; no advance or retry."""
        self._serial()
        if operation == "agent_start":
            run_id = "mas-agent-run:sha256:" + digest(command)
            wall = command["instance_refs"][0]["instance_id"]
            matching = [item for item in self.authority.pending_start_disposition_commands()
                        if item["grant"]["run_id"] == run_id and canonical(item["command"]) == canonical(command)]
            if len(matching) != 1:
                if matching or completion.get("outcome") != "returned":
                    return "EIGHT_AGENT_START_READ_NOT_EXACTLY_GRANTED"
                # A returned normal start publishes the original stored run.
                # Raw start-disposition proof keeps its separate exact grant.
                need(completion.get("operation") == operation
                     and completion.get("request_id") == command["request_id"]
                     and completion.get("command_sha256") == digest(command)
                     and completion.get("run_id") == run_id
                     and completion.get("phase") == "completed"
                     and completion.get("retry_authorized") is False
                     and completion.get("completion_persistence") == "original_Future_owner_lifetime_only"
                     and type(completion.get("original_http_status")) is int
                     and 200 <= completion["original_http_status"] < 300,
                     "EIGHT_AGENT_COMPLETED_START_IDENTITY_MISMATCH")
                need(self.run_wall.get(run_id) == wall,
                     "EIGHT_AGENT_COMPLETED_START_CURRENT_RUN_REQUIRED")
                coordinator = self.coordinators.get(wall)
                need(coordinator is not None, "EIGHT_AGENT_START_READ_EXISTING_COORDINATOR_REQUIRED")
                publication = coordinator.read_publication(run_id)
                state = publication["state"]
                need(state.get("run_id") == run_id and canonical(state.get("command")) == canonical(command),
                     "EIGHT_AGENT_COMPLETED_START_PUBLICATION_MISMATCH")
                self.public_runs[run_id] = self._published_run(state)
                self.public_events[run_id] = public(publication["events"])
                return None
            coordinator = self.coordinators.get(wall)
            need(coordinator is not None, "EIGHT_AGENT_START_READ_EXISTING_COORDINATOR_REQUIRED")
            observed = coordinator.store.read_start_disposition(command)
            view = copy.deepcopy(observed)
            if completion.get("outcome") != "returned" or observed.get("disposition") != "recorded":
                view.update(status="unknown", disposition="unknown", original_owner_read=copy.deepcopy(observed),
                    reason=completion.get("reason") or observed.get("reason") or "ORIGINAL_OPERATION_NOT_CONFIRMED_AS_A_RUN")
            self.public_start_dispositions[run_id] = public(view)
            if observed.get("disposition") == "recorded":
                self.run_wall[run_id] = wall
                publication = coordinator.read_publication(run_id)
                self.public_runs[run_id] = self._published_run(publication["state"])
                self.public_events[run_id] = public(publication["events"])
            return observed.get("reason") if observed.get("disposition") == "unknown" else None
        if operation in ("agent_resume", "agent_cancel"):
            run_id = command["run_id"]
            need(run_id in self.run_wall, "EIGHT_AGENT_RUN_NOT_FOUND")
            coordinator = self.coordinators[self.run_wall[run_id]]
            publication = coordinator.read_publication(run_id)
            self.public_runs[run_id] = self._published_run(publication["state"])
            self.public_events[run_id] = public(publication["events"])
        # Freeze keeps its existing preparation/operation-receipt publisher.
        # Completion capture does not cause another freeze or task dispatch.
        return None

    def _publish_start_dispositions(self):
        """Publish exact historical reads on the Owner thread; GET uses cache."""
        rows = self.authority.policy.get("pending_start_disposition_reads", [])
        for run_id in self.historical_public_runs:
            self.public_runs.pop(run_id, None)
            self.public_events.pop(run_id, None)
        self.historical_public_runs, self.historical_public_events = {}, {}
        self.public_start_dispositions = {}
        if not rows:
            return
        errors = {}
        try:
            self._serial()
            commands = self.authority.pending_start_disposition_commands()
        except (ValueError, KeyError, TypeError, RuntimeError, OSError) as error:
            commands = []
            errors = {grant["run_id"]: str(error) for grant in rows}
        for item in commands:
            grant, command = item["grant"], item["command"]
            run_id = grant["run_id"]
            try:
                retained = self.historical_start_reads.get(run_id, {})
                need(retained.get("grant") == grant
                     and canonical(retained.get("command")) == canonical(command),
                     retained.get("reason") or "EIGHT_AGENT_START_READ_EXISTING_HISTORICAL_COORDINATOR_REQUIRED")
                coordinator = retained["coordinator"]
                observed = coordinator.store.read_start_disposition(command)
                if observed.get("disposition") == "recorded":
                    publication = coordinator.read_publication(run_id)
                    state = publication["state"]
                    need(state.get("run_id") == run_id
                         and canonical(state.get("command")) == canonical(command),
                         "EIGHT_AGENT_HISTORICAL_START_PUBLICATION_MISMATCH")
                    view = self._published_run(state)
                    view["historical_read_only"] = True
                    self.historical_public_runs[run_id] = view
                    self.historical_public_events[run_id] = public(publication["events"])
                self.public_start_dispositions[run_id] = public(observed)
            except (ValueError, KeyError, TypeError, RuntimeError, OSError) as error:
                errors[run_id] = str(error)
        for grant in rows:
            if grant["run_id"] not in self.public_start_dispositions:
                self.public_start_dispositions[grant["run_id"]] = {
                    "schema_version": "mas-agent-start-disposition/1.0", "status": "unknown",
                    "disposition": "unknown", "request_id": grant["request_id"], "run_id": grant["run_id"],
                    "command_sha256": grant["command_sha256"], "read_only": True,
                    "fixture_only": getattr(self.authority, "fixture_only", False) is True,
                    "reason": errors.get(grant["run_id"], "EIGHT_AGENT_EXACT_START_READ_COMMAND_REQUIRED"),
                    "retry_authorized": False, "queue_settlement": "unrecorded"}
        self.public_runs.update(self.historical_public_runs)
        self.public_events.update(self.historical_public_events)

    def _published_run(self, state):
        result = public(state)
        result["version_bindings"] = published_version_bindings(state["command"], result.pop("assessment_mapping_binding", None))
        match = self.authority.software_match_provenance(state["run_id"])
        if match is not None:
            result["saved_software_match_provenance"] = match
        from .five_view_read import unavailable
        # Historical grant reads remain historical. Never call observe/_freeze,
        # verify a new command, resume a task or open Store while publishing.
        result["frozen_five_view_read"] = unavailable("ORIGINAL_FROZEN_FIVE_VIEW_READ_NOT_PUBLISHED")
        if state["run_id"] not in self.historical_start_reads:
            wall = self.run_wall.get(state["run_id"])
            coordinator = self.coordinators.get(wall)
            if coordinator is not None:
                try:
                    result["frozen_five_view_read"] = coordinator.port.cached_frozen_five_views(state["command"])
                except (ValueError, KeyError, TypeError, AttributeError) as error:
                    result["frozen_five_view_read"] = unavailable(error)
        return result

    def publish(self, *, affected_walls=None, affected_runs=None, include_historical=True):
        """Publish changed dependencies; recovery explicitly retains a full read."""
        if self.authority is None:
            return
        for wall in self._wall_owner._walls:
            if affected_walls is not None and wall not in affected_walls:
                continue
            try:
                self.public_preparations[wall] = self.preparation(wall)
            except (ValueError, KeyError) as error:
                self.public_preparations[wall] = {"schema_version": "mas-agent-run-preparation/1.0", "status": "unavailable", "reason": str(error)}
        for run_id, wall in self.run_wall.items():
            if affected_runs is not None and run_id not in affected_runs:
                continue
            coordinator = self.coordinators[wall]
            publication = coordinator.read_publication(run_id)
            self.public_runs[run_id] = self._published_run(publication["state"])
            if run_id in self.continuation_errors:
                self.public_runs[run_id]["continuation_warning"] = self.continuation_errors[run_id]
            self.public_events[run_id] = public(publication["events"])
        if include_historical:
            self._publish_start_dispositions()

    def _continue_accepted_inputs(self, affected_wall):
        """A successful owner event may add results, never adopt new inputs."""
        self._serial()
        keys = ("instance_refs", "preparation_sha256", "snapshot", "slots", "project_context",
                "demo_context", "scenario", "shared_replacement_schedule")
        for run_id, wall in tuple(self.run_wall.items()):
            if wall != affected_wall:
                continue
            coordinator = self.coordinators[wall]
            run = coordinator.read(run_id)
            if run["task_status"] not in ("pending", "running", "waiting"):
                continue
            try:
                state, current = self._freeze_inputs(wall)
                compatibility = getattr(coordinator.port, "continuation_compatibility", None)
                if callable(compatibility):
                    compatible = compatibility(run["command"], current)
                    need(type(compatible) is dict and type(compatible.get("compatible")) is bool,
                         "EIGHT_AGENT_FROZEN_INPUT_COMPATIBILITY_REQUIRED")
                    same_inputs = compatible["compatible"]
                else:
                    frozen = state._freeze_entry.read_freeze(freeze_id=run["command"]["freeze_ref"]["freeze_id"])["actual_inputs"]
                    same_inputs = all(current[key] == frozen[key] for key in keys)
                if not same_inputs:
                    self.continuation_errors[run_id] = "Scientific inputs changed. Create and confirm a successor freeze."
                    continue
                # advance reconciles/retains an existing uncertain dispatch;
                # an incoming event is not permission to retry an unknown write.
                coordinator.advance(run_id)
                self.continuation_errors.pop(run_id, None)
            except (ValueError, KeyError, RuntimeError, OSError) as error:
                # Preserve the successful original operation's response even if
                # a dependent task fails. No additional owner write is retried.
                self.continuation_errors[run_id] = str(error)

    def handle(self, operation, payload):
        if self.history_only:
            if operation.startswith("agent_"):
                raise ValueError("LEGACY_AGENT_MUTATION_IS_EXPLICIT_HISTORY_ONLY")
            return self.original.handle(operation, payload)
        if not operation.startswith("agent_"):
            response = self.original.handle(operation, payload)
            affected_wall = None
            if self.authority is not None and response[0] == 200 and operation in ("capture", "execute", "eco_execute"):
                if operation == "capture":
                    capture = payload if type(payload) is dict else json.loads(payload)
                    wall = capture["observation"]["wall"]["unique_id"]
                else:
                    wall = payload["wall_unique_id"]
                self._continue_accepted_inputs(affected_wall=wall)
                affected_wall = wall
            if affected_wall is not None:
                runs = {run_id for run_id, run_wall in self.run_wall.items() if run_wall == affected_wall}
                self.publish(affected_walls={affected_wall}, affected_runs=runs,
                             include_historical=bool(runs.intersection(self.historical_start_reads)))
            elif response[0] == 200 and operation == "demo_context_save":
                # A new project context changes current preparations. Frozen
                # run inputs/results are immutable until an explicit successor.
                self.publish(affected_runs=set(), include_historical=False)
            else:
                # An unclassified or unsuccessful original operation may have
                # effects not captured by the known dependency mapping.
                self.publish()
            return response
        self._serial()
        if operation == "agent_freeze":
            result = self.freeze(payload)
            wall, affected_runs = payload["wall_unique_id"], set()
        elif operation == "agent_start":
            wall = payload["instance_refs"][0]["instance_id"]
            coordinator = self._coordinator(wall)
            result = coordinator.start(payload)
            self.run_wall[result["run_id"]] = wall
            result = coordinator.advance(result["run_id"])
            affected_runs = {result["run_id"]}
        elif operation in ("agent_resume", "agent_cancel"):
            run_id = payload["run_id"]
            need(run_id in self.run_wall, "EIGHT_AGENT_RUN_NOT_FOUND")
            coordinator = self.coordinators[self.run_wall[run_id]]
            result = coordinator.resume(run_id) if operation == "agent_resume" else coordinator.cancel(run_id, payload["request_id"])
            wall, affected_runs = self.run_wall[run_id], {run_id}
        else:
            raise ValueError("EIGHT_AGENT_UNKNOWN_OPERATION")
        self.publish(affected_walls={wall}, affected_runs=affected_runs,
                     include_historical=bool(affected_runs.intersection(self.historical_start_reads)))
        return 200, canonical(public(result))
