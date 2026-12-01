"""Frozen observations and existing tools, borrowed on the serial original owner."""
from __future__ import annotations
from contextlib import contextmanager
import copy
import hashlib
import json
from .admission import need
from .outcomes import (eco_acceptance, eco_tool_outcome, operation_outcome, frozen_input_compatibility,
    owner_whole_display_reference)
from .contracts import canonical_json, json_clone
from .task_context import TaskInputContext, detached_json


def canonical(value):
    return canonical_json(value).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def _screening_completion_scope(command):
    need(command["goals"] == ["sustainability_screening"], "EIGHT_AGENT_SUPPORTED_GOAL_REQUIRED")
    return {"status": "specified", "mapping_version": "sustainability-screening-outputs/1.0",
        "required_role_ids": ["project_bim_context", "material_component_binding", "environmental_assessment",
            "economic_assessment", "constraint_evidence_quality", "explanation"],
        "diagnostic_role_ids": ["social_assessment"],
        "requested_outputs": ["Project, BIM and source evidence", "Reviewed material/component bindings",
            "Accepted scoped ENV result references", "Accepted scoped ECO result references",
            "Non-aggregated SOC source diagnostics", "Separate constraint and data-quality evidence",
            "Read-only explanation of accepted references"]}


class OriginalAssessmentPort:
    def __init__(self, *, original_service, freeze_entry, authority):
        self.original, self.freeze_entry, self.authority = original_service, freeze_entry, authority
        self.last_command = None
        self._frozen_five_view_reads = {}
        self._verified_five_view_freeze = None
        self._task_context = self._task_record = None

    @property
    def task_context(self):
        return self._task_context

    @contextmanager
    def task_scope(self, command):
        """Borrow one exact immutable freeze for an original Owner operation.

        The original SELECT/readback and assessment checks run at entry. Every
        later consumer still verifies current Owner authority. Original Store
        writes retain their own guards; this scope performs none. It cannot
        survive an operation return, failure, new input or process restart.
        """
        if self._task_context is not None:
            need(self._task_context.matches(command), "EIGHT_AGENT_CROSS_TASK_CONTEXT_REFUSED")
            yield self._task_context
            return
        try:
            value = self._freeze(command)
            record = self._verified_five_view_freeze
            context = TaskInputContext(command=command, actual_inputs=value, original_owner=self.original)
            self._task_record, self._task_context = record, context
            yield context
        finally:
            self._task_record = self._task_context = self._verified_five_view_freeze = None

    def _freeze(self, command):
        if self._task_context is not None:
            need(self._task_context.matches(command), "EIGHT_AGENT_CROSS_TASK_CONTEXT_REFUSED")
            frozen = self._task_record
        else:
            frozen = self.freeze_entry.read_freeze(freeze_id=command["freeze_ref"]["freeze_id"])
        self.authority.verify_agent_run_command(command, frozen, self.authority.capability)
        value = frozen["actual_inputs"]
        need(value.get("schema_version") == "mas-eight-agent-frozen-inputs/1.0"
             and value["instance_refs"] == command["instance_refs"], "EIGHT_AGENT_FROZEN_INSTANCE_MISMATCH")
        if self._task_context is None:
            from .freeze_operation_read import validate_assessment_binding
            validate_assessment_binding(command, value)
        self._verified_five_view_freeze = frozen
        return value

    def continuation_compatibility(self, command, current_inputs):
        return frozen_input_compatibility(self._freeze(command), current_inputs)

    def observe(self, command):
        with self.task_scope(command):
            return self._observe_frozen(command)

    def _observe_frozen(self, command):
        from production_owner_bridge_r1.owner_port import NormalOwnerPort
        from production_owner_bridge_r1.projection import _read_with_port
        from .roles import ROLE_REGISTRY
        value = self._freeze(command)
        self.last_command = copy.deepcopy(command)
        original = self.original
        instance = command["instance_refs"][0]
        wall = instance["instance_id"]
        economic_view = original.read_eco(wall)
        # The frozen collection is read-only. Only this shallow overlay's walls
        # member may change when a matching already-published result arrives.
        collection = dict(value["collection"])
        frozen_transport = collection["walls"][0]["transport"]
        if (economic_view.get("preparation_sha256") != value["preparation_sha256"] or
                economic_view.get("capture_pin") != frozen_transport.get("capture_pin") or
                economic_view.get("current_design_result_sha256") != frozen_transport.get("current_design_result_sha256")):
            # A viewed old freeze may use only a matching already-published
            # original receipt. Reading does not restore, recompute or rebind.
            if hasattr(original, "read_eco_for_binding"):
                economic_view = original.read_eco_for_binding(wall_unique_id=wall,
                    capture_pin=frozen_transport.get("capture_pin"), preparation_sha256=value["preparation_sha256"],
                    current_design_result_sha256=frozen_transport.get("current_design_result_sha256"))
        current_rows = [item for item in original.read_collection()["walls"] if item["wall_unique_id"] == wall]
        if len(current_rows) == 1 and current_rows[0]["transport"].get("preparation", {}).get("preparation_sha256") == value["preparation_sha256"]:
            # A newly accepted result for these exact prepared operands may be
            # appended to a waiting task. Changed model/material/context inputs
            # never replace the original frozen transport.
            collection["walls"] = current_rows

        class FrozenReadPort(NormalOwnerPort):
            def collection(self):
                projected = copy.deepcopy(collection)
                if "status" not in projected:
                    # Older accepted freezes retained the rows but omitted the
                    # aggregate status. Adapt only this read copy; partial is
                    # conservative and grants no availability or new evidence.
                    projected["status"] = "partial"
                return projected

            def project_context(self):
                return copy.deepcopy(value["project_context"])

            def demo_context(self):
                return copy.deepcopy(value["demo_context"])

            def eco(self, uid):
                need(uid == wall, "EIGHT_AGENT_CROSS_INSTANCE_ECO_REFUSED")
                observed = copy.deepcopy(economic_view)
                return observed, {"kind": "original_owner_ECO_read", "sha256": digest(observed)}

        reader = FrozenReadPort(mode_id=command["mode_id"], workflow_path="path_b", wall_unique_id=wall)
        try:
            observed, qualification = _read_with_port(reader)
        finally:
            reader.finish()
        instances = observed.get("component_instances", [])
        need(len(instances) == 1 and instances[0]["instance_id"] == wall, "EIGHT_AGENT_EXACT_FROZEN_OBSERVATION_REQUIRED")
        row = instances[0]
        join_failures = [failure for failure in observed.get("failures", [])
                         if failure.get("instance_id") == wall and failure.get("domain") == "owner_join"]
        need(not join_failures, "EIGHT_AGENT_OWNER_PROJECTION_JOIN_FAILED:" +
             ";".join(str(failure.get("reason")) for failure in join_failures))
        slots = row["slot_results"]
        need(type(slots) is list and bool(slots), "EIGHT_AGENT_NONEMPTY_OWNER_SLOT_PROJECTION_REQUIRED")
        projection_status = {"status": observed["status"],
            "collection_status_basis": ("original_frozen_collection_status" if "status" in collection else
                "derived_partial_legacy_frozen_collection_missing_status"),
            "representation_only": True, "frozen_collection_modified": False}
        source = {"kind": "original_snapshot_reference", "snapshot": value["snapshot"],
                  "identity_binding": instance["identity_binding"]}
        roles = {}

        def diagnostic(role, inputs, refs=None, missing=None):
            roles[role] = {"inputs": inputs, "input_refs": refs or [], "result_status": "pending",
                "result_refs": [], "missing_fields": missing or [], "required": True,
                "accepted_result_refs": [], "eligibility": {"status": "eligible", "scopes": [{
                    "scope_name": "read_only_diagnosis", "status": "eligible", "scientific_result_created": False}]},
                "tool": {"tool_id": "diagnose:" + role, "version": "1.0",
                         "responsibility_id": ROLE_REGISTRY[role].responsibility_ids[0], "side_effect": "read"}}

        diagnostic("project_bim_context", {"project_context": value["project_context"], "snapshot": value["snapshot"],
            "instance": instance}, [source])
        diagnostic("material_component_binding", {"slots": value["slots"], "instance": instance}, [source])
        diagnostic("constraint_evidence_quality", {"owner_qualification": row.get("owner_qualification"),
            "owner_projection_status": copy.deepcopy(projection_status),
            "slots": [{"slot_id": s["slot_id"], "thickness": s.get("thickness_applicability"),
                      "constraint": s.get("constraint_source_binding"), "quality": s.get("data_quality_source_binding")}
                      for s in slots]}, [source])
        social_gaps = []
        for slot in slots:
            binding = slot.get("social_source_binding") or {}
            fields = binding.get("fields") or {}
            gaps = [(name, field.get("reason") or "SOC_SOURCE_FIELD_NOT_OBSERVED")
                    for name, field in fields.items() if field.get("status") not in ("source_field_observed", "not_applicable")]
            if binding.get("status") != "source_diagnostics_observed" or not fields:
                gaps = [("source_binding", binding.get("reason") or "SOC_SOURCE_FIELDS_UNAVAILABLE")]
            social_gaps.extend({"field": "SOC." + name, "slot_id": slot["slot_id"], "instance_id": wall,
                "option_identity": copy.deepcopy(slot.get("option_identity")), "purpose": "SOC_qualitative_source_diagnosis",
                "affected_task": "social_assessment", "reason": reason} for name, reason in gaps)
        diagnostic("social_assessment", {"slots": [{"slot_id": s["slot_id"], "source": s.get("social_source_binding"),
            "diagnostic": s["owner_results"].get("SOC")} for s in slots],
            "scoring_enabled": False, "missing_fields": social_gaps}, [source], social_gaps)
        roles["social_assessment"]["tool_inputs_ready"] = True
        # ENV and ECO consume the same exact slot operands. Their differing
        # scenario/project fields below define field-specific invalidation.
        scientific_slots = [{key: slot[key] for key in ("canonical_slot_id", "current_slot_instance_id",
            "slot_instance_id", "role", "library_identity", "member_record_id", "native_material_unique_id",
            "native_layer_id", "native_layer_index", "project_quantity", "release_binding") if key in slot}
            for slot in value["slots"]]
        for domain, role in (("ENV", "environmental_assessment"), ("ECO", "economic_assessment")):
            results = [{"slot_id": s["slot_id"], **copy.deepcopy(s["owner_results"][domain])} for s in slots]
            identities = {s["slot_id"]: copy.deepcopy(s.get("option_identity")) for s in slots}
            missing = [{"field": domain + "." + r["slot_id"], "slot_id": r["slot_id"], "instance_id": wall,
                "option_identity": identities[r["slot_id"]], "purpose": domain + "_scoped_assessment",
                "affected_task": role, "reason": r.get("reason", "OWNER_RESULT_UNAVAILABLE"), "required_role": role}
                for r in results if r.get("status") != "available"]
            refs = [r["result_ref"] for r in results if r.get("status") == "available" and r.get("result_ref")]
            accepted_refs = copy.deepcopy(refs)
            eligibility = [{"indicator": domain, "slot_id": r["slot_id"], "instance_id": wall,
                "status": "eligible" if r.get("status") == "available" and r.get("result_ref") else "unknown",
                "reason": r.get("reason")} for r in results]
            if domain == "ECO":
                eco = economic_view.get("eco") or {}
                if eco.get("ECO_NPV_value") is None:
                    missing.append({"field": "ECO.complete_lifecycle_cost", "instance_id": wall,
                        "reason": eco.get("ECO_NPV_reason") or "COMPLETE_LCC_NOT_AVAILABLE", "required_role": role})
                original_pin = economic_view.get("original_eco_result_pin")
                if original_pin and economic_view.get("preparation_sha256") == value["preparation_sha256"]:
                    refs.append({"kind": "original_ECO_scoped_result", **copy.deepcopy(original_pin),
                                 "scope_status": {name: entry.get("status") for name, entry in eco.get("scope_results", {}).items() if type(entry) is dict}})
                acceptance = eco_acceptance(economic_view)
                accepted_refs = (accepted_refs + copy.deepcopy(acceptance["accepted_result_refs"]) if
                    acceptance["persistence_confirmed"] and acceptance["operation_outcome"] == "settled" else [])
                if not accepted_refs:
                    for item in eligibility:
                        item["status"] = "unknown"
                eligibility.extend({**copy.deepcopy(item), "status": "eligible" if item["status"] == "accepted" else "unknown"}
                    for item in acceptance["scopes"])
                if not accepted_refs and refs:
                    missing.append({"field": "ECO.operation_settlement", "instance_id": wall,
                        "reason": "OPERATION_SETTLEMENT_UNRECORDED" if operation_outcome(economic_view) == "unrecorded" else
                                  "ORIGINAL_OWNER_PERSISTENCE_OR_SETTLEMENT_NOT_CONFIRMED", "required_role": role})
            # Human labels and post-result quality/cost metadata are not
            # operands. Exact source identity, native quantity and method stay.
            roles[role] = {"inputs": {"instance": instance, "slots": scientific_slots,
                "project_context": value["project_context"] if domain == "ECO" else value["scenario"],
                "shared_replacement_schedule": value["shared_replacement_schedule"]},
                "input_refs": [source], "result_refs": refs, "accepted_result_refs": accepted_refs,
                "eligibility": {"status": "eligible" if accepted_refs else "unknown", "scopes": eligibility},
                "whole_result_refs": [], "fingerprint_dependencies": {},
                "result_status": "available" if not missing and accepted_refs else "partial" if accepted_refs else "unavailable",
                "missing_fields": missing, "required": True}
            if domain == "ECO":
                roles[role].update(operation_outcome=operation_outcome(economic_view),
                    result_acceptance=acceptance, persistence=copy.deepcopy(economic_view.get("persistence", {"status": "unrecorded"})),
                    side_effects=copy.deepcopy(eco.get("effects", {})))
            # Missing scientific inputs remain requests. A task cannot turn an A
            # command into new B calculation merely by changing its role label.
            if missing and role in self.authority.policy.get("qualified_calculation_tools", {}):
                tool = self.authority.policy["qualified_calculation_tools"][role]
                roles[role]["tool"] = copy.deepcopy(tool)
                current = self.original.read_transport(wall)
                frozen_transport = value["collection"]["walls"][0]["transport"]
                roles[role]["tool_inputs_ready"] = bool(role == "economic_assessment"
                    and tool.get("tool_id") == "execute_eco_project"
                    and economic_view.get("original_eco_result_pin") is None
                    and getattr(self.original, "eco", None) is not None
                    and current.get("preparation", {}).get("preparation_sha256") == frozen_transport["preparation"]["preparation_sha256"]
                    and current.get("current_design_result_sha256") == frozen_transport.get("current_design_result_sha256"))
        lcc_tool = self.authority.policy.get("qualified_calculation_tools", {}).get("economic_assessment", {})
        if lcc_tool.get("tool_id") == "execute_lcc_service_cashflow":
            # A separate qualified name selects the new Path B method. Its
            # saved event/profile inputs never reinterpret the old ECO result.
            controller = self._lcc_owner()
            roles["economic_assessment"] = controller.observe_agent(command, roles["economic_assessment"])
            roles["economic_assessment"]["tool"] = copy.deepcopy(lcc_tool)
        whole_display = owner_whole_display_reference(command, {**value, "collection": collection}, row)
        self._publish_frozen_five_views(command, row, whole_display)
        roles["optimisation"] = {"inputs": {"objectives": ["embodied_gwp_kgco2e_m2", "life_cycle_cost_eur_m2"]},
            "input_refs": [], "result_refs": [], "result_status": "unavailable", "required": False,
            "missing_fields": [], "reason": "FORMAL_SEARCH_RUNTIME_ENABLED_FALSE"}
        diagnostic("explanation", {"instance": instance, "pillar_results": {d: [s["owner_results"][d] for s in slots]
            for d in ("ENV", "ECO", "SOC")}, "qualification": qualification,
            "owner_projection_status": copy.deepcopy(projection_status),
            "whole_display_evidence": ({key: copy.deepcopy(whole_display[key]) for key in
                ("owner_package_pin", "json_pointer", "preparation_sha256", "snapshot_id", "context_binding",
                 "required_contribution_refs", "value_lexeme", "unit")} if whole_display else None),
            "claim_scope": "HOAI_LPH_1_3", "LLM_execution": False}, [source])
        roles["explanation"]["adoption_dependencies"] = [copy.deepcopy(ref) for role in
            ("environmental_assessment", "economic_assessment") for ref in roles[role]["accepted_result_refs"]]
        # Input fingerprints, rather than class order, define exact handoffs.
        from .contracts import role_input_fingerprint
        dependencies = {
            "project_bim_context": (),
            "material_component_binding": (),
            "constraint_evidence_quality": ("material_component_binding",),
            "environmental_assessment": ("constraint_evidence_quality",),
            "economic_assessment": ("constraint_evidence_quality", "project_bim_context"),
            "social_assessment": ("material_component_binding",),
            "optimisation": (),
            "explanation": ("constraint_evidence_quality", "project_bim_context"),
        }
        fingerprints = {}
        for role, parents in dependencies.items():
            item = roles[role]
            # Tools share the operation's immutable normalized view. Result
            # publications may change; they do not rewrite these input views.
            self._task_context.tool_inputs(role, item["inputs"])
            item["dependencies"] = {parent: fingerprints[parent] for parent in parents}
            if "fingerprint_dependencies" in item:
                fingerprints[role] = role_input_fingerprint(role, command, item["inputs"], item["input_refs"],
                    item["dependencies"], fingerprint_dependencies=item["fingerprint_dependencies"])
            else:
                fingerprints[role] = role_input_fingerprint(role, command, item["inputs"], item["input_refs"], item["dependencies"])
        return {"roles": roles, "fixture_only": False, "whole_result_refs": [], "whole_display_ref": whole_display,
            "completion_scope": _screening_completion_scope(command)}

    def _publish_frozen_five_views(self, command, projected, whole_display_ref):
        """Copy this original verified read, not another Store read or task."""
        from .five_view_read import project_original_frozen_five_views, unavailable
        try:
            value = project_original_frozen_five_views(command, self._verified_five_view_freeze,
                projected, whole_display_ref)
        except (ValueError, KeyError, TypeError, UnicodeError, OverflowError) as error:
            value = unavailable(error)
        finally:
            self._verified_five_view_freeze = None
        self._frozen_five_view_reads[digest(command)] = value

    def cached_frozen_five_views(self, command):
        """No verify/resume/read/calculate: only this port's exact command cache."""
        from .five_view_read import unavailable
        return copy.deepcopy(self._frozen_five_view_reads.get(digest(command),
            unavailable("ORIGINAL_FROZEN_FIVE_VIEW_READ_NOT_PUBLISHED")))

    def _lcc_owner(self):
        from material_pipeline_integration_r1.lcc_owner_r1 import LifecycleCostOwner
        controller=vars(self.original).get("_lcc_service_cashflow_owner")
        need(type(controller) is LifecycleCostOwner and controller.assessment_service is self.original,
             "EIGHT_AGENT_GENUINE_SAME_LCC_ORIGINAL_OWNER_REQUIRED")
        return controller

    @staticmethod
    def _eco_command(command, frozen, operation_id):
        transport = frozen["collection"]["walls"][0]["transport"]
        from new_model_eco_execution_r1.owner import validate_command
        return validate_command({"request_id": operation_id,
            "wall_unique_id": command["instance_refs"][0]["instance_id"],
            "expected_preparation_sha256": frozen["preparation_sha256"],
            "expected_current_design_result_sha256": transport.get("current_design_result_sha256")})

    @staticmethod
    def _check_saved_binding(saved, command, frozen, operation_id):
        from new_model_eco_execution_r1.owner import validate_saved_native_binding
        saved = validate_saved_native_binding(saved)
        transport = frozen["collection"]["walls"][0]["transport"]
        scope = transport["preparation"]["owner_scope"]
        need(saved["command"] == OriginalAssessmentPort._eco_command(command, frozen, operation_id) and
             saved["binding"]["capture_pin"] == transport["capture_pin"] and
             saved["binding"]["component_id"] == scope["component_id"],
             "EIGHT_AGENT_SAVED_NATIVE_BINDING_FREEZE_MISMATCH")
        return saved

    def bind_dispatch(self, dispatch, command):
        self.authority.replay()
        tool = dispatch["tool"]
        if tool["tool_id"].startswith("diagnose:") and tool["side_effect"] == "read":
            return None
        if tool["tool_id"] == "execute_lcc_service_cashflow":
            need(tool == self.authority.policy.get("qualified_calculation_tools", {}).get("economic_assessment"),
                 "EIGHT_AGENT_NEW_LCC_TOOL_NOT_QUALIFIED")
            self._freeze(command)
            return self._lcc_owner().bind_agent(command, dispatch)
        need(tool in self.authority.policy.get("qualified_calculation_tools", {}).values() and
             tool["tool_id"] == "execute_eco_project", "EIGHT_AGENT_TOOL_NOT_QUALIFIED")
        frozen = self._freeze(command)
        original_command = self._eco_command(command, frozen, dispatch["operation_id"])
        saved = self.original.bind_eco_operation(original_command)
        return self._check_saved_binding(saved, command, frozen, dispatch["operation_id"])

    def invoke_dispatch(self, dispatch, command):
        self.last_command = copy.deepcopy(command)
        return self._invoke(dispatch["tool"], copy.deepcopy(dispatch["inputs"]), dispatch["operation_id"],
            saved_native_binding=dispatch.get("saved_native_binding"))

    def invoke_task_context(self, dispatch, command):
        """Original serial Coordinator seam; no mutable input copy in transit."""
        need(self._task_context is not None and self._task_context.matches(command),
             "EIGHT_AGENT_EXACT_TASK_CONTEXT_REQUIRED")
        tool = dispatch["tool"]
        if tool["tool_id"].startswith("diagnose:"):
            role = tool["tool_id"].split(":", 1)[1]
        else:
            matches = [role for role, item in self.authority.policy.get("qualified_calculation_tools", {}).items()
                       if item == tool]
            need(len(matches) == 1, "EIGHT_AGENT_TOOL_NOT_QUALIFIED")
            role = matches[0]
        self._task_context.borrow_tool_inputs(role, dispatch["inputs"])
        self.last_command = json_clone(self._task_context.command)
        return self._invoke(tool, dispatch["inputs"], dispatch["operation_id"],
            saved_native_binding=dispatch.get("saved_native_binding"))

    def invoke(self, tool, inputs, operation_id):
        return self._invoke(tool, inputs, operation_id)

    def _invoke(self, tool, inputs, operation_id, *, saved_native_binding=None):
        self.authority.replay()
        tool_id = tool["tool_id"]
        if tool_id.startswith("diagnose:"):
            role = tool_id.split(":", 1)[1]
            from .roles import ROLE_REGISTRY
            need(role in ROLE_REGISTRY and tool["side_effect"] == "read", "EIGHT_AGENT_DIAGNOSTIC_ROLE_REQUIRED")
            if self._task_context is not None:
                inputs = self._task_context.borrow_tool_inputs(role, inputs).inputs
            output = {"schema_version": "mas-agent-diagnostic/1.0", "role_id": role,
                "input_sha256": digest(inputs), "evidence": detached_json(inputs),
                "SOC_score": None, "LLM_calls": 0, "scientific_result_created": False}
            gaps = inputs.get("missing_fields", [])
            refs = [{"kind": "deterministic_diagnostic", "sha256": digest(output), "payload": output}]
            return {"result_status": "partial" if gaps else "available", "result_refs": refs,
                "accepted_result_refs": copy.deepcopy(refs), "whole_result_refs": [],
                "eligibility": {"status": "eligible", "scopes": [{"scope_name": "read_only_diagnosis",
                    "status": "eligible", "scientific_result_created": False}]},
                "operation_outcome": "settled", "persistence": {"status": "not_applicable", "Store_written": False},
                "side_effects": {"read_only": True, "ECO_called": False, "ENV_called": False, "Store_written": False},
                "missing_fields": detached_json(gaps)}
        # Calculation is delegated only through exact currently qualified names.
        spec = self.authority.policy.get("qualified_calculation_tools", {})
        matches = [role for role, item in spec.items() if item == tool]
        if tool_id == "execute_lcc_service_cashflow":
            need(matches == ["economic_assessment"], "EIGHT_AGENT_NEW_LCC_TOOL_NOT_QUALIFIED")
            self._freeze(self.last_command)
            saved=(saved_native_binding if saved_native_binding is not None else
                self._lcc_owner().bind_agent(self.last_command,{"operation_id":operation_id,"inputs":inputs}))
            return self._lcc_owner().invoke_agent(saved,self.last_command,operation_id)
        need(len(matches) == 1 and tool_id == "execute_eco_project", "EIGHT_AGENT_TOOL_NOT_QUALIFIED")
        frozen = self._freeze(self.last_command)
        command = self._eco_command(self.last_command, frozen, operation_id)
        saved = (self._check_saved_binding(saved_native_binding, self.last_command, frozen, operation_id)
                 if saved_native_binding is not None else self.original.bind_eco_operation(command))
        status, raw = self.original.handle("eco_execute", command)
        from new_model_eco_execution_r1.inputs import document
        result = document(raw)
        return eco_tool_outcome(result, owner_http_status=status, saved_native_binding=saved)

    def reconcile(self, operation_id):
        self.authority.replay()
        if hasattr(self.original, "read_path_b_agent_operation"):
            return self.original.read_path_b_agent_operation(operation_id)
        return {"status": "unknown", "operation_outcome": "unknown", "reason": "ORIGINAL_OPERATION_STATUS_NOT_PUBLISHED"}

    def reconcile_dispatch(self, dispatch, command):
        """Recover using saved inputs and the permitted original Owner reader."""
        self.authority.replay()
        frozen = self._freeze(command)
        operation_id, tool = dispatch["operation_id"], dispatch["tool"]
        if tool["tool_id"].startswith("diagnose:") and tool["side_effect"] == "read":
            if self._task_context is not None:
                # Coordinator.resume has already validated this persisted
                # dispatch's fingerprint. Reconstruct that exact diagnostic
                # view without observing or replaying a scientific operation.
                self._task_context.tool_inputs(tool["tool_id"].split(":", 1)[1], dispatch["inputs"])
            outcome = self.invoke(tool, copy.deepcopy(dispatch["inputs"]), operation_id)
            return {"status": "completed", "operation_id": operation_id, "result": outcome,
                    "operation_outcome": "settled",
                    "recovery_method": "deterministic_read_result_reconstructed_from_persisted_inputs"}
        accepted = self.authority.policy.get("qualified_calculation_tools", {})
        need(tool in accepted.values(), "EIGHT_AGENT_RECOVERY_TOOL_NOT_QUALIFIED")
        if tool["tool_id"] == "execute_lcc_service_cashflow":
            need(tool == accepted.get("economic_assessment"), "EIGHT_AGENT_NEW_LCC_RECOVERY_TOOL_NOT_QUALIFIED")
            return self._lcc_owner().recover_agent(dispatch.get("saved_native_binding"),command,operation_id)
        need(tool["tool_id"] == "execute_eco_project", "EIGHT_AGENT_RECOVERY_TOOL_NOT_QUALIFIED")
        original_command = self._eco_command(command, frozen, operation_id)
        saved = dispatch.get("saved_native_binding")
        receipt = (dispatch.get("receipt") or {}).get("owner_receipt")
        prior = getattr(getattr(self.original, "eco", None), "operations", {}).get(operation_id)
        if prior is not None:
            from new_model_eco_execution_r1.inputs import document
            need(document(prior[0]) == original_command, "EIGHT_AGENT_RECOVERY_ORIGINAL_OPERATION_CONFLICT")
            receipt = copy.deepcopy(prior[1])
            if saved is None:
                saved = receipt.get("saved_native_binding")
                # This is an original Owner-published Store read receipt, never
                # a guessed current binding or an arbitrary database query.
                if saved is None and type((receipt.get("persistence") or {}).get("binding")) is dict:
                    from new_model_eco_execution_r1.owner import _operation_binding
                    saved = _operation_binding(original_command, receipt["persistence"]["binding"])
        try:
            if saved is not None:
                saved = self._check_saved_binding(saved, command, frozen, operation_id)
            value = self.original.reconcile_eco_operation(saved_native_binding=saved, owner_receipt=receipt,
                original_command=original_command)
            result = eco_tool_outcome(value, saved_native_binding=saved)
            return {"status": "completed" if result["operation_outcome"] == "settled" else "unknown",
                "operation_id": operation_id, "operation_outcome": result["operation_outcome"], "result": result,
                "reason": value.get("operation_recovery_reason"),
                "recovery_method": "permitted_original_owner_exact_saved_binding_read" if saved is not None else
                    "legacy_binding_unrecorded_no_scientific_probe"}
        except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
            return {"status": "unknown", "operation_id": operation_id, "operation_outcome": "unknown",
                "reason": str(error), "saved_native_binding": copy.deepcopy(saved),
                "original_owner_receipt": copy.deepcopy(receipt)}
