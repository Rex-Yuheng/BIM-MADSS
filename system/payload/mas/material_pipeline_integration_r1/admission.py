"""An exact Owner policy extension, never a second authority or database.

Engineering requirements do not supply this policy. The current Root must bind
the selector, policy and executing Source before production construction.
"""
from __future__ import annotations

import copy
import hashlib
import json
import threading
from pathlib import Path


OPERATIONS = frozenset({"create_optimization_journal", "read_optimization_journal",
    "append_optimization_checkpoint", "cancel_optimization_journal",
    "save_lifecycle_diagnostic", "read_lifecycle_diagnostic",
    "read_material_intake_operation", "commit_material_intake_operation"})


class IntegrationRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def need(value, code):
    if not value:
        raise IntegrationRefusal(code)


class MaterialPipelineAdmission:
    """Retain the original EightAgent admission and a distinct scoped policy."""

    @classmethod
    def from_installed_runtime(cls, *, lifecycle_admission, ordinary_policy_ref,
                               read_exact, ordinary_source_check, run_context=None,
                               historical_predecessor_read_scope=None):
        from .installed_runtime_admission import InstalledRuntimeBinding
        need(cls is MaterialPipelineAdmission, 'INSTALLED_ORIGINAL_ADMISSION_CLASS_REQUIRED')
        value=cls.__new__(cls)
        value._installed_runtime=InstalledRuntimeBinding(value,lifecycle_admission=lifecycle_admission,
            ordinary_policy_ref=ordinary_policy_ref,read_exact=read_exact,
            ordinary_source_check=ordinary_source_check,run_context=run_context,
            historical_predecessor_read_scope=historical_predecessor_read_scope)
        return value.load()

    def __init__(self, *, existing_authority, capability):
        from eight_agent_runtime_r1.admission import EightAgentAdmission
        need(type(existing_authority) is EightAgentAdmission and
             capability is existing_authority.capability,
             "MATERIAL_PIPELINE_GENUINE_EXISTING_AUTHORITY_REQUIRED")
        existing_authority.replay()
        self.original, self.original_capability = existing_authority, capability
        self.root = existing_authority.root
        self.capability = object()
        self.policy = self.policy_ref = None
        self.held = self.sources = None
        self.root_source, self.grain_metadata = None, {}
        self._thread = threading.get_ident()
        self.fixture_only = False

    def load(self):
        if hasattr(self,'_installed_runtime'):return self._installed_runtime.load()
        from production_owner_bridge_r1.core import RUNTIME_RELATIVE, ROOT_THREAD
        from production_owner_bridge_r1.retained import RetainedFiles
        installed = self.root / RUNTIME_RELATIVE / "mas/material_pipeline_integration_r1"
        need(Path(__file__).resolve().parent == installed.resolve(),
             "MATERIAL_PIPELINE_BOUND_INSTALLATION_ORIGIN_REQUIRED")
        selector = installed / "root_binding/expected_binding.json"
        need(selector.is_file(), "MATERIAL_PIPELINE_ROOT_OWNER_POLICY_UNBOUND")
        selected = json.loads(selector.read_bytes())
        need(set(selected) == {"schema_version", "policy_ref", "root_source"} and
             selected["schema_version"] == "mas-material-pipeline-expected-binding/1.0",
             "MATERIAL_PIPELINE_EXACT_ROOT_SELECTOR_REQUIRED")
        gate = self.original.port.base_gate()
        gate.authority._projection(selected["root_source"])
        ref = selected["policy_ref"]
        need(any(row.get("installed_relative_to_workspace") == ref.get("relative_path")
                 and all(row.get(key) == ref.get(key) for key in ("bytes", "sha256"))
                 for row in selected["root_source"].get("members", [])),
             "MATERIAL_PIPELINE_POLICY_NOT_ROOT_MEMBER")
        held = RetainedFiles(self.root, [ref])
        held.__enter__()
        try:
            policy = json.loads(held.raw[ref["relative_path"]])
            need(policy.get("schema_version") == "mas-material-pipeline-owner-policy/1.0"
                 and policy.get("issuer") == {"owner": "structure_control_plane",
                     "role": "Root", "thread_id": ROOT_THREAD}
                 and policy.get("decision") == "accepted_exact_pipeline_original_store_use"
                 and policy.get("fixture_only") is False
                 and policy.get("current_binding") == gate.admission["current_binding"],
                 "MATERIAL_PIPELINE_CURRENT_ROOT_POLICY_REQUIRED")
            need(policy.get("formal_search_enabled") is False and
                 policy.get("LLM_execution") is False and
                 set(policy.get("allowed_operations", [])) == OPERATIONS,
                 "MATERIAL_PIPELINE_PREPARATION_AND_PERSISTENCE_ONLY")
            need(policy.get("original_eight_agent_policy_ref") == self.original.policy_ref,
                 "MATERIAL_PIPELINE_ORIGINAL_OWNER_LINEAGE_CHANGED")
            sources = RetainedFiles(self.root, policy["source_files"])
            sources.__enter__()
            required = {RUNTIME_RELATIVE + "/mas/material_pipeline_integration_r1/" + name
                for name in ("__init__.py", "admission.py", "journal.py", "service.py", "api.py", "transport.py", "compose.py", "intake_operations.py", "runner.py", "api_launcher.py", "owner_core.py", "diagnostic_prepare.py")}
            required |= {RUNTIME_RELATIVE + "/mas/material_pipeline_r1/" + name
                for name in ("__init__.py", "resources.py", "cache.py", "contracts.py")}
            required |= {RUNTIME_RELATIVE + "/mas/lifecycle_rules_r1/" + name
                for name in ("__init__.py", "contracts.py", "borrowed.py", "original_kernel.py",
                             "events.py", "nominal.py", "costs.py", "environment.py", "registry.py")}
            need(required <= set(sources.raw), "MATERIAL_PIPELINE_SOURCE_COVERAGE_REQUIRED")
            self.policy, self.policy_ref = policy, copy.deepcopy(ref)
            self.root_source = copy.deepcopy(selected["root_source"])
            self.held, self.sources = held, sources
            self.replay()
            return self
        except BaseException:
            held.__exit__(None, None, None)
            if "sources" in locals():
                sources.__exit__(None, None, None)
            raise

    def replay(self):
        if hasattr(self,'_installed_runtime'):return self._installed_runtime.replay()
        need(threading.get_ident() == self._thread,
             "MATERIAL_PIPELINE_ORIGINAL_OWNER_THREAD_REQUIRED")
        need(self.policy is not None, "MATERIAL_PIPELINE_ROOT_OWNER_POLICY_UNBOUND")
        self.original.replay()
        self.held.replay()
        self.sources.replay()
        need(json.loads(self.held.raw[self.policy_ref["relative_path"]]) == self.policy and
             self.policy["current_binding"] == self.original.port.base_gate().admission["current_binding"],
             "MATERIAL_PIPELINE_CURRENT_OWNER_POLICY_CHANGED")

    def receipt(self):
        need(hasattr(self,'_installed_runtime'),'MATERIAL_PIPELINE_INSTALLED_RECEIPT_NOT_SELECTED')
        return self._installed_runtime.receipt()

    def permission(self, operation, project, *, assessment_session_id):
        """New input revisions use exact current Root scope on this admission."""
        need(operation in ("read_project_context", "append_project_context", "clear_project_run_history"),
            "PROJECT_CONTEXT_OPERATION_REFUSED")
        if hasattr(self,'_installed_runtime'):self._installed_runtime.require_business()
        else:self.replay()
        scope = self.policy.get("canonical_assessment_scope") or {}
        need(type(project) is dict and project.get("scope") in self.policy.get("owner_scopes", []) and
            project.get("project_id") == scope.get("project_id") and
            type(assessment_session_id) is str and assessment_session_id == scope.get("assessment_session_id"),
            "PROJECT_CONTEXT_EXACT_CURRENT_ROOT_SCOPE_REQUIRED")
        need(operation in self.policy.get("project_context_operations", []),
            "PROJECT_CONTEXT_CURRENT_ROOT_OPERATION_NOT_SELECTED")

    def canonical_permission(self, operation, project):
        if hasattr(self,'_installed_runtime'):self._installed_runtime.require_business()
        else:self.replay()
        scope = self.policy.get("canonical_assessment_scope") or {}
        need(operation in {"capture_assessment", "analyze_assessment", "read_assessment"} and
             operation in self.policy.get("canonical_assessment_operations", []),
             "CANONICAL_ASSESSMENT_CURRENT_ROOT_OPERATION_NOT_SELECTED")
        need(project.get("scope") in self.policy.get("owner_scopes", []) and
             project.get("project_id") == scope.get("project_id") and
             type(scope.get("assessment_session_id")) is str and scope["assessment_session_id"],
             "CANONICAL_ASSESSMENT_EXACT_CURRENT_ROOT_PROJECT_SESSION_REQUIRED")

    def authorize(self, entry, operation, capability):
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with protected_admission_replay():
            if hasattr(self,'_installed_runtime'):return self._installed_runtime.authorize(entry,operation,capability)
            need(capability is self.capability and operation in OPERATIONS,
                 "MATERIAL_PIPELINE_SCOPED_CAPABILITY_REQUIRED")
            self.replay()
            entry._same_original_store()
            scope = entry.project.get("scope")
            need(scope in self.policy.get("owner_scopes", []),
                 "MATERIAL_PIPELINE_EXACT_ORIGINAL_STORE_SCOPE_REQUIRED")
            return {"policy_ref": copy.deepcopy(self.policy_ref), "owner_scope": copy.deepcopy(scope),
                "original_owner_binding": self.original.verify_agent_run_store_binding(
                    entry, self.original_capability), "fixture_only": False}

    def verify_saved_lifecycle_diagnostic_binding(self, *, entry, capability,
                                                  saved_record, record_sha256):
        """Read one exact old payload under current authority, never old authority."""
        from production_owner_bridge_r1.core import ROOT_THREAD
        from .journal import canonical, digest, require_hash, _no_fixture

        current = self.authorize(entry, "read_lifecycle_diagnostic", capability)
        need(type(saved_record) is dict and set(saved_record) == {
             "schema_version", "record_id", "input_sha256", "input_binding",
             "owner_binding", "diagnostic", "fixture_only"}
             and saved_record["schema_version"] == "mas-lifecycle-owner-diagnostic/1.0"
             and saved_record["fixture_only"] is False,
             "MATERIAL_PIPELINE_EXACT_HISTORICAL_DIAGNOSTIC_REQUIRED")
        require_hash(record_sha256)
        need(digest(saved_record) == record_sha256,
             "MATERIAL_PIPELINE_HISTORICAL_RECORD_BYTES_CHANGED")
        rows = self.policy.get("historical_lifecycle_diagnostic_bindings", [])
        need(type(rows) is list and all(type(row) is dict for row in rows),
             "MATERIAL_PIPELINE_HISTORICAL_DIAGNOSTIC_BINDING_LIST_REQUIRED")
        matches = [row for row in rows if row.get("record_id") == saved_record["record_id"]]
        need(len(matches) == 1, "MATERIAL_PIPELINE_HISTORICAL_DIAGNOSTIC_NOT_EXACTLY_GRANTED")
        grant = matches[0]
        need(set(grant) == {"schema_version", "record_id", "record_sha256", "input_sha256",
             "diagnostic_sha256", "saved_input_binding_sha256", "owner_scope",
             "component_instance_id", "saved_owner_binding", "allowed_operations"}
             and grant["schema_version"] == "mas-lifecycle-diagnostic-historical-binding/1.0"
             and grant["allowed_operations"] == ["read_lifecycle_diagnostic"],
             "MATERIAL_PIPELINE_EXACT_HISTORICAL_DIAGNOSTIC_GRANT_REQUIRED")
        for key in ("record_sha256", "input_sha256", "diagnostic_sha256", "saved_input_binding_sha256"):
            require_hash(grant[key])
        diagnostic, input_binding, owner = (saved_record[key]
            for key in ("diagnostic", "input_binding", "owner_binding"))
        scope = entry.project["scope"]
        need(type(diagnostic) is dict and type(input_binding) is dict
             and type(scope) is dict and scope.get("mode_id") == "material_mode"
             and grant["owner_scope"] == scope == current["owner_scope"]
             and grant["record_sha256"] == record_sha256
             and grant["input_sha256"] == saved_record["input_sha256"]
             and grant["diagnostic_sha256"] == digest(diagnostic)
             and grant["saved_input_binding_sha256"] == digest(input_binding)
             and saved_record["record_id"] == "mas-lifecycle-diagnostic:sha256:" + digest({
                 "input_sha256": saved_record["input_sha256"], "diagnostic": diagnostic})
             and input_binding.get("input_sha256") == diagnostic.get("input_sha256") == grant["input_sha256"]
             and input_binding.get("owner_scope") == diagnostic.get("owner_scope") == scope
             and type(grant["component_instance_id"]) is str and bool(grant["component_instance_id"])
             and input_binding.get("component_instance_id") == diagnostic.get("component_instance_id")
                 == grant["component_instance_id"]
             and diagnostic.get("scientific_ready") is False
             and diagnostic.get("project_runtime_admission_created") is False,
             "MATERIAL_PIPELINE_HISTORICAL_DIAGNOSTIC_IDENTITY_CHANGED")
        _no_fixture(saved_record)
        need(type(owner) is dict and set(owner) == {
             "policy_ref", "owner_scope", "original_owner_binding", "fixture_only"}
             and owner["fixture_only"] is False and owner["owner_scope"] == scope
             and canonical(owner) == canonical(grant["saved_owner_binding"]),
             "MATERIAL_PIPELINE_HISTORICAL_SAVED_OWNER_BINDING_CHANGED")
        original = owner["original_owner_binding"]
        need(type(original) is dict and set(original) == {"policy_ref", "qualification_ref", "owner_scope"}
             and original["owner_scope"] == scope and original["qualification_ref"] == original["policy_ref"],
             "MATERIAL_PIPELINE_HISTORICAL_ORIGINAL_OWNER_BINDING_CHANGED")

        def retained_policy(ref):
            need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}
                 and type(ref["relative_path"]) is str and bool(ref["relative_path"])
                 and not ref["relative_path"].startswith("/") and ":" not in ref["relative_path"]
                 and "\\" not in ref["relative_path"]
                 and all(part not in {"", ".", ".."} for part in ref["relative_path"].split("/"))
                 and type(ref["bytes"]) is int and ref["bytes"] > 0,
                 "MATERIAL_PIPELINE_EXACT_HISTORICAL_POLICY_REF_REQUIRED")
            require_hash(ref["sha256"])
            need(any(type(item) is dict and all(item.get(key) == ref[key]
                     for key in ("relative_path", "bytes", "sha256"))
                     for item in self.policy.get("source_files", [])),
                 "MATERIAL_PIPELINE_HISTORICAL_POLICY_NOT_CURRENTLY_RETAINED")
            raw = self.sources.raw.get(ref["relative_path"])
            need(type(raw) is bytes and len(raw) == ref["bytes"]
                 and hashlib.sha256(raw).hexdigest() == ref["sha256"],
                 "MATERIAL_PIPELINE_HISTORICAL_POLICY_BYTES_CHANGED")
            try:
                old = json.loads(raw)
            except (ValueError, UnicodeError):
                raise IntegrationRefusal("MATERIAL_PIPELINE_HISTORICAL_POLICY_JSON_REQUIRED") from None
            need(type(old) is dict and old.get("issuer") == {
                 "owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
                 and old.get("fixture_only") is False and old.get("formal_search_enabled") is False
                 and old.get("LLM_execution") is False,
                 "MATERIAL_PIPELINE_HISTORICAL_ROOT_POLICY_REQUIRED")
            return old

        old_pipeline = retained_policy(owner["policy_ref"])
        old_original = retained_policy(original["policy_ref"])
        current_original = self.original.policy
        need(old_pipeline.get("schema_version") == "mas-material-pipeline-owner-policy/1.0"
             and old_pipeline.get("decision") == "accepted_exact_pipeline_original_store_use"
             and old_pipeline.get("original_eight_agent_policy_ref") == original["policy_ref"]
             and scope in old_pipeline.get("owner_scopes", [])
             and "read_lifecycle_diagnostic" in old_pipeline.get("allowed_operations", [])
             and "read_lifecycle_diagnostic" in self.policy.get("allowed_operations", [])
             and old_original.get("schema_version") == "structure-mas-eight-agent-owner-use/1.0"
             and old_original.get("decision") == "accepted_exact_eight_agent_path_b_original_owner_use"
             and old_original.get("mode_id") == "material_mode"
             and old_original.get("workflow_path") == "path_b"
             and old_original.get("original_store") == current_original.get("original_store") == entry.project["store"]
             and old_original.get("project_id") == current_original.get("project_id") == entry.project["project_id"]
             and old_original.get("role_mapping") == current_original.get("role_mapping")
             and scope in old_original.get("owner_scopes", [old_original.get("owner_scope")]),
             "MATERIAL_PIPELINE_HISTORICAL_POLICY_SCOPE_CHANGED")
        for policy in (old_pipeline, self.policy):
            accepted = [item for item in policy.get("accepted_lifecycle_inputs", [])
                if item.get("input_sha256") == grant["input_sha256"] and item.get("owner_scope") == scope]
            need(accepted == [input_binding], "MATERIAL_PIPELINE_HISTORICAL_INPUT_BINDING_CHANGED")
        return copy.deepcopy(owner)

    def _grain_root_document(self, ref):
        """Read one explicitly current Root copy, retaining its original bytes."""
        from production_owner_bridge_r1.retained import RetainedFiles
        from material_pipeline_r1.contracts import FileRef, document
        self.replay()
        need(type(ref) is dict and set(ref) in (
             {"path", "bytes", "sha256"}, {"relative_path", "bytes", "sha256"}),
             "MATERIAL_GRAIN_EXACT_ROOT_COPY_REF_REQUIRED")
        item = FileRef(ref.get("path", ref.get("relative_path")), ref["bytes"], ref["sha256"])
        need(type(self.root_source) is dict, "MATERIAL_GRAIN_CURRENT_ROOT_PROJECTION_REQUIRED")
        self.original.port.base_gate().authority._projection(self.root_source)
        matches = [row for row in self.root_source["members"]
                   if row.get("installed_relative_to_workspace") == item.path
                   and row.get("bytes") == item.bytes and row.get("sha256") == item.sha256]
        need(len(matches) == 1, "MATERIAL_GRAIN_METADATA_NOT_CURRENT_ROOT_COPY")
        key = (item.path, item.bytes, item.sha256)
        if key not in self.grain_metadata:
            held = RetainedFiles(self.root, [{"relative_path": item.path,
                "bytes": item.bytes, "sha256": item.sha256}])
            held.__enter__()
            self.grain_metadata[key] = held
        held = self.grain_metadata[key]
        held.replay()
        return document(held.raw[item.path])

    def verify_saved_material_intake_binding(self, *, entry, capability,
                                             saved_record, current_input_binding):
        """Only the exact copying/0 old envelope may cross this version seam."""
        from .journal import canonical, digest, require_hash
        current = self.authorize(entry, "read_material_intake_operation", capability)
        fields = {"schema_version", "request_id", "revision", "record", "previous_record_sha256",
                  "input_binding", "owner_binding", "fixture_only"}
        need(type(saved_record) is dict and set(saved_record) == fields
             and saved_record["schema_version"] == "mas-original-material-intake-operation/1.0"
             and saved_record["fixture_only"] is False,
             "MATERIAL_GRAIN_EXACT_LEGACY_ENVELOPE_REQUIRED")
        binding, owner, record = (saved_record[key] for key in ("input_binding", "owner_binding", "record"))
        rows = self.policy.get("historical_material_intake_bindings", [])
        need(type(rows) is list and all(type(row) is dict for row in rows),
             "MATERIAL_GRAIN_HISTORICAL_BINDINGS_REQUIRED")
        matches = [row for row in rows if row.get("request_id") == saved_record["request_id"]]
        need(len(matches) == 1, "MATERIAL_GRAIN_EXACT_LEGACY_BINDING_UNBOUND")
        grant = matches[0]
        need(set(grant) == {"schema_version", "request_id", "command_sha256", "owner_scope",
             "component_instance_id", "saved_input_binding_sha256", "saved_owner_binding",
             "expected_operation_checkpoint", "allowed_operations"}
             and grant["schema_version"] == "mas-material-grain-saved-binding-transition/1.0"
             and grant["allowed_operations"] == ["read_material_intake_operation", "commit_material_intake_operation"],
             "MATERIAL_GRAIN_EXACT_LEGACY_TRANSITION_GRANT_REQUIRED")
        require_hash(grant["saved_input_binding_sha256"])
        require_hash(grant["command_sha256"])
        checkpoint = grant["expected_operation_checkpoint"]
        need(type(record) is dict and type(checkpoint) is dict
             and set(record) == set(checkpoint) == {"identity", "state", "stage", "completed_count", "promotions"}
             and record == checkpoint and record["state"] == "copying"
             and type(record["completed_count"]) is int and record["completed_count"] == 0
             and type(record["promotions"]) is int and record["promotions"] == 0
             and type(checkpoint["completed_count"]) is int and type(checkpoint["promotions"]) is int,
             "MATERIAL_GRAIN_EXACT_COPYING_ZERO_CHECKPOINT_REQUIRED")
        need(type(binding) is dict and type(owner) is dict and type(current_input_binding) is dict
             and current_input_binding.get("continuation_only") is True
             and digest(binding) == grant["saved_input_binding_sha256"]
             and canonical(owner) == canonical(grant["saved_owner_binding"])
             and binding["identity"] == current_input_binding["identity"] == record["identity"]
             and record["identity"]["mode_id"] == "material_mode"
             and record["identity"]["request_id"] == saved_record["request_id"] == grant["request_id"]
             and record["identity"]["command_sha256"] == grant["command_sha256"]
             and owner.get("fixture_only") is False
             and owner.get("owner_scope") == grant["owner_scope"] == current["owner_scope"]
             and binding["owner_scope"] == current_input_binding["owner_scope"] == current["owner_scope"]
             and binding["component_instance_id"] == current_input_binding["component_instance_id"] == grant["component_instance_id"]
             and binding["original_command_ref"] == current_input_binding["original_command_ref"],
             "MATERIAL_GRAIN_LEGACY_IDENTITY_OR_BINDING_CHANGED")
        old_pipeline = self._grain_root_document(owner["policy_ref"])
        original = owner.get("original_owner_binding")
        need(type(original) is dict and set(original) == {"owner_scope", "policy_ref", "qualification_ref"}
             and original["owner_scope"] == current["owner_scope"]
             and original["policy_ref"] == original["qualification_ref"],
             "MATERIAL_GRAIN_LEGACY_ORIGINAL_OWNER_CHANGED")
        old_owner = self._grain_root_document(original["policy_ref"])
        from production_owner_bridge_r1.core import ROOT_THREAD
        issuer = {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
        need(all(item.get("issuer") == issuer and item.get("fixture_only") is False
                 and item.get("formal_search_enabled") is False and item.get("LLM_execution") is False
                 for item in (old_pipeline, old_owner))
             and old_pipeline.get("schema_version") == "mas-material-pipeline-owner-policy/1.0"
             and old_pipeline.get("decision") == "accepted_exact_pipeline_original_store_use"
             and old_pipeline.get("original_eight_agent_policy_ref") == original["policy_ref"]
             and [row for row in old_pipeline.get("accepted_material_intakes", [])
                  if row.get("identity", {}).get("request_id") == grant["request_id"]] == [binding]
             and old_owner.get("schema_version") == "structure-mas-eight-agent-owner-use/1.0"
             and old_owner.get("decision") == "accepted_exact_eight_agent_path_b_original_owner_use"
             and old_owner.get("mode_id") == "material_mode" and old_owner.get("workflow_path") == "path_b"
             and old_owner.get("original_store") == self.original.policy.get("original_store") == entry.project["store"]
             and old_owner.get("project_id") == self.original.policy.get("project_id") == entry.project["project_id"]
             and current["owner_scope"] in old_owner.get("owner_scopes", [old_owner.get("owner_scope")]),
             "MATERIAL_GRAIN_RETAINED_OLD_POLICY_SCOPE_CHANGED")
        return copy.deepcopy(grant)

    def grain_continuation_intent(self, *, entry, capability, request_id, raw_command):
        """Current Root selects a separate intent; this never consumes it."""
        from .journal import digest, require_hash
        self.authorize(entry, "commit_material_intake_operation", capability)
        rows = [row for row in self.policy.get("accepted_material_intakes", [])
                if row.get("identity", {}).get("request_id") == request_id
                and row.get("owner_scope") == entry.project["scope"]]
        need(len(rows) == 1 and rows[0].get("continuation_only") is True,
             "MATERIAL_GRAIN_CONTINUATION_ONLY_ROW_REQUIRED")
        row = rows[0]
        need(type(raw_command) is bytes and len(raw_command) == row["identity"]["command_bytes"]
             and hashlib.sha256(raw_command).hexdigest() == row["identity"]["command_sha256"],
             "MATERIAL_GRAIN_ORIGINAL_CONTINUATION_COMMAND_CHANGED")
        intent = self._grain_root_document(row.get("continuation_intent_ref"))
        keys = {"schema_version", "issuer", "decision", "intent_id", "current_binding", "request_id",
                "owner_scope", "component_instance_id", "original_command_ref", "saved_input_binding_sha256",
                "saved_owner_binding_sha256", "expected_operation_checkpoint", "relative_stage", "relative_target",
                "stage_native_identity", "stage_target_evidence_ref", "source_qualification_ref",
                "original_store_binding_ref", "io_scope_ref", "maximum_total_promotions", "continuation_only",
                "original_intake_once_token_consumed_and_retained", "no_new_begin", "fixture_only",
                "scientific_execution", "formal_search_enabled", "LLM_execution"}
        from production_owner_bridge_r1.core import ROOT_THREAD
        need(type(intent) is dict and set(intent) == keys
             and intent["schema_version"] == "root-material-grain-continuation-intent/1.0"
             and intent["issuer"] == {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
             and intent["decision"] == "accepted_exact_existing_operation_continuation"
             and type(intent["intent_id"]) is str and bool(intent["intent_id"])
             and intent["current_binding"] == self.policy["current_binding"]
             and intent["request_id"] == request_id and intent["owner_scope"] == row["owner_scope"]
             and intent["component_instance_id"] == row["component_instance_id"]
             and intent["original_command_ref"] == row["original_command_ref"]
             and type(intent["maximum_total_promotions"]) is int and intent["maximum_total_promotions"] == 1
             and all(intent[key] is True for key in ("continuation_only", "original_intake_once_token_consumed_and_retained", "no_new_begin"))
             and all(intent[key] is False for key in ("fixture_only", "scientific_execution", "formal_search_enabled", "LLM_execution")),
             "MATERIAL_GRAIN_EXACT_CURRENT_ROOT_CONTINUATION_INTENT_REQUIRED")
        historical = [item for item in self.policy.get("historical_material_intake_bindings", [])
                      if item.get("request_id") == request_id]
        need(len(historical) == 1, "MATERIAL_GRAIN_EXACT_LEGACY_BINDING_UNBOUND")
        grant = historical[0]
        for key in ("saved_input_binding_sha256", "saved_owner_binding_sha256"):
            require_hash(intent[key])
        checkpoint = intent["expected_operation_checkpoint"]
        need(intent["saved_input_binding_sha256"] == grant["saved_input_binding_sha256"]
             and intent["saved_owner_binding_sha256"] == digest(grant["saved_owner_binding"])
             and type(checkpoint) is dict and checkpoint == grant["expected_operation_checkpoint"]
             and set(checkpoint) == {"identity", "state", "stage", "completed_count", "promotions"}
             and checkpoint["identity"] == row["identity"] and checkpoint["state"] == "copying"
             and type(checkpoint["completed_count"]) is int and checkpoint["completed_count"] == 0
             and type(checkpoint["promotions"]) is int and checkpoint["promotions"] == 0
             and type(grant["expected_operation_checkpoint"]["completed_count"]) is int
             and type(grant["expected_operation_checkpoint"]["promotions"]) is int,
             "MATERIAL_GRAIN_INTENT_CHECKPOINT_CHANGED")
        for key in ("relative_stage", "relative_target"):
            value = intent[key]
            need(type(value) is str and value and ":" not in value and "\\" not in value
                 and not value.startswith("/") and all(part not in ("", ".", "..") for part in value.split("/")),
                 "MATERIAL_GRAIN_INTENT_SAFE_RELATIVE_TARGET_REQUIRED")
        need(type(intent["stage_native_identity"]) is list and len(intent["stage_native_identity"]) == 3
             and all(type(item) is int and item > 0 for item in intent["stage_native_identity"]),
             "MATERIAL_GRAIN_INTENT_STAGE_NATIVE_IDENTITY_REQUIRED")
        for key in ("stage_target_evidence_ref", "source_qualification_ref", "io_scope_ref"):
            self._grain_root_document(intent[key])
        qualified_ref = self.policy.get("source_qualification_ref")
        need(type(qualified_ref) is dict and set(qualified_ref) == {"relative_path", "bytes", "sha256"}
             and intent["source_qualification_ref"] == {"path": qualified_ref["relative_path"],
                 "bytes": qualified_ref["bytes"], "sha256": qualified_ref["sha256"]},
             "MATERIAL_GRAIN_INTENT_CURRENT_SOURCE_QUALIFICATION_CHANGED")
        store = self._grain_root_document(intent["original_store_binding_ref"])
        need(type(store) is dict and store.get("schema_version") == "root-original-store-continuation-binding/1.0"
             and store.get("Root_opened_hashed_or_copied_Store") is False
             and store.get("current_owner_native_revalidation_required") is True
             and store.get("owner_scope") == row["owner_scope"]
             and store.get("component_instance_id") == row["component_instance_id"]
             and store.get("original_store") == entry.project["store"] == self.original.policy["original_store"]
             and type(store["original_store"].get("device")) is int
             and type(store["original_store"].get("inode")) is int
             and store["original_store"]["device"] > 0 and store["original_store"]["inode"] > 0,
             "MATERIAL_GRAIN_EXACT_ORIGINAL_PHYSICAL_STORE_BINDING_REQUIRED")
        self._grain_root_document(store["Root_owner_scope_qualification_ref"])
        self._grain_root_document(store["original_owner_scope_receipt_ref"])
        return copy.deepcopy(intent)

    def close(self):
        if hasattr(self,'_installed_runtime'):return self._installed_runtime.close()
        # The borrowed original authority and its Owner remain with their caller.
        for retained in (*reversed(tuple(self.grain_metadata.values())), self.sources, self.held):
            if retained is not None:
                retained.__exit__(None, None, None)
        self.grain_metadata.clear()

