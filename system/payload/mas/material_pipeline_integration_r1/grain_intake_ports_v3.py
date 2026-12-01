"""Current Root ports for metadata transport on the already-open original Store.

No callback, producer flag, old reader grant or Source presence qualifies these
ports. The factory borrows the real Owner/journal/CAS/broker, reads only exact
current Root copy members, and retains its own bounded metadata descriptors.
"""
from __future__ import annotations

from dataclasses import dataclass
from contextlib import contextmanager
import copy
import hashlib
import importlib
import os
from pathlib import Path
import re
import sys
import threading

from material_pipeline_r1.contracts import FileRef, document, encoded, need, pointer
from material_pipeline_r1.custody import NativeOrigin, NativeReadLease, fingerprint, native_path, no_reparse
from material_pipeline_r1.resources import SharedResourceBroker
from .admission import MaterialPipelineAdmission
from .journal import OriginalStoreOptimizationJournal, canonical
from .intake_operations import OriginalStoreMaterialIntakeOperations

AUTHORITY_VERSION = "mas-generic-material-intake-transaction/3.0"
VALIDATOR_VERSION = "mas-material-grain-transport-validation/3.0"
TASK_ID = "MATERIAL_PIPELINE_INTAKE_OPTIMIZATION_20261015_R1"
ROLE_DOMAINS = {
    "construction_evidence_custodian": ("construction_options_library", "domain_control"),
    "construction_transport_acceptor": ("construction_options_library", "domain_control"),
    "mas_intake_implementation_validator": ("multi_agent_system", "domain_control"),
    "mas_original_store_operator": ("multi_agent_system", "domain_control"),
    "structure_transaction_authorizer": ("structure_control_plane", "root_control"),
}
_FACTORY = object()
_EXECUTING_MODULES = (__name__, "material_pipeline_r1.intake_contracts_v3", "material_pipeline_r1.transaction_owner_v3",
    "material_pipeline_r1.adapter_v3", "material_pipeline_integration_r1.intake_operations",
    "material_pipeline_integration_r1.grain_io_guard_r1", "material_pipeline_integration_r1.admission",
    "material_pipeline_integration_r1.service", "material_pipeline_integration_r1.runner")


def _contracts():
    return importlib.import_module("material_pipeline_r1.intake_contracts_v3")


def _ref(value):
    if type(value) is FileRef:
        return value
    need(type(value) is dict and set(value) == {"path", "bytes", "sha256"},
         "GRAIN_EXACT_FILE_REF_REQUIRED")
    return FileRef(**value)


def _promoted_snapshot_expectations(context, selection, request_id, raw_command):
    """Read only explicit current Root copies; expectations are not saved facts."""
    row, authority = context.row, context.authority
    need(type(raw_command) is bytes and request_id == context.request_id == selection.operation_request_id
         and len(raw_command) == context.identity["command_bytes"]
         and hashlib.sha256(raw_command).hexdigest() == context.identity["command_sha256"],
         "GRAIN_SNAPSHOT_EXACT_ORIGINAL_COMMAND_REQUIRED")
    grant = authority._grain_root_document(row.get("promoted_snapshot_read_ref"))
    need(type(grant) is dict and set(grant) == {"schema_version", "purpose", "scope", "current", "expected",
         "allowed_operations", "allowed_dispatch", "representation_only_expectations", "fixture_only"}
         and grant["schema_version"] == "mas-root-promoted-binding-snapshot-read/1.0"
         and grant["purpose"] == "read_only_exact_promoted_saved_envelope"
         and grant["allowed_operations"] == ["read_material_intake_operation"]
         and grant["allowed_dispatch"] == ["recover"]
         and grant["representation_only_expectations"] is True and grant["fixture_only"] is False,
         "GRAIN_EXACT_READ_ONLY_SNAPSHOT_GRANT_REQUIRED")
    need(grant["scope"] == {"request_id": request_id, "owner_scope": row["owner_scope"],
         "component_instance_id": row["component_instance_id"]}
         and row["owner_scope"] == context.journal.entry.project["scope"]
         and row["owner_scope"].get("mode_id") == "material_mode", "GRAIN_SNAPSHOT_CURRENT_SCOPE_CHANGED")
    ref_record = lambda value: {"path": value.path, "bytes": value.bytes, "sha256": value.sha256}
    need(grant["current"] == {"binding": authority.policy["current_binding"],
         "selection_ref": ref_record(selection.selection_ref),
         "qualification_ref": ref_record(selection.qualification_ref),
         "original_store_port": row["original_store_port"]}, "GRAIN_SNAPSHOT_CURRENT_SOURCE_OR_SELECTION_CHANGED")
    expected = grant["expected"]
    need(type(expected) is dict and set(expected) == {"input_binding_ref", "owner_binding_ref", "promoted_record_ref",
         "historical_source", "saved_revision", "previous_record_sha256"}, "GRAIN_EXACT_SNAPSHOT_EXPECTATIONS_REQUIRED")
    refs = {name: _ref(expected[name]) for name in ("input_binding_ref", "owner_binding_ref", "promoted_record_ref")}
    values = {name: authority._grain_root_document(ref_record(value)) for name, value in refs.items()}
    for name in ("input_binding_ref", "owner_binding_ref"):
        raw = canonical(values[name])
        need(len(raw) == refs[name].bytes and hashlib.sha256(raw).hexdigest() == refs[name].sha256,
             "GRAIN_SNAPSHOT_EXPECTED_BINDING_CANONICAL_NO_LF_REQUIRED")
    record = values["promoted_record_ref"]
    raw = encoded(record)
    need(len(raw) == refs["promoted_record_ref"].bytes
         and hashlib.sha256(raw).hexdigest() == refs["promoted_record_ref"].sha256,
         "GRAIN_SNAPSHOT_EXPECTED_GENERIC_JSON_LF_REQUIRED")
    old_input, old_owner = values["input_binding_ref"], values["owner_binding_ref"]
    need(type(old_input) is dict and type(old_owner) is dict and type(record) is dict
         and old_input["identity"] == context.identity == row["identity"] == record["identity"]
         and old_input["owner_scope"] == old_owner["owner_scope"] == row["owner_scope"]
         and old_input["component_instance_id"] == row["component_instance_id"]
         and old_input.get("fixture_only") is False and old_owner.get("fixture_only") is False
         and record.get("state") == "promoted" and type(record.get("promotions")) is int and record["promotions"] == 1
         and type(record.get("completed_count")) is int and record["completed_count"] == len(selection.payload_copy_grants),
         "GRAIN_SNAPSHOT_EXACT_PROMOTED_EXPECTATION_REQUIRED")
    historical = {"pipeline_policy_ref": old_owner["policy_ref"],
                  "eight_agent_policy_ref": old_owner["original_owner_binding"]["policy_ref"],
                  "intake_operations_source_ref": old_input["original_store_port"]["source_ref"]}
    need(expected["historical_source"] == historical, "GRAIN_SNAPSHOT_HISTORICAL_SOURCE_CHANGED")
    old_pipeline = authority._grain_root_document(historical["pipeline_policy_ref"])
    old_eight = authority._grain_root_document(historical["eight_agent_policy_ref"])
    original = old_owner["original_owner_binding"]
    from production_owner_bridge_r1.core import ROOT_THREAD
    issuer = {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
    need(all(item.get("issuer") == issuer and item.get("fixture_only") is False
         and item.get("formal_search_enabled") is False and item.get("LLM_execution") is False
         for item in (old_pipeline, old_eight))
         and old_pipeline.get("schema_version") == "mas-material-pipeline-owner-policy/1.0"
         and old_pipeline.get("decision") == "accepted_exact_pipeline_original_store_use"
         and old_eight.get("schema_version") == "structure-mas-eight-agent-owner-use/1.0"
         and old_eight.get("decision") == "accepted_exact_eight_agent_path_b_original_owner_use"
         and old_eight.get("mode_id") == "material_mode" and old_eight.get("workflow_path") == "path_b"
         and old_pipeline.get("original_eight_agent_policy_ref") == original["policy_ref"] == original["qualification_ref"]
         and [item for item in old_pipeline.get("accepted_material_intakes", [])
              if item.get("identity", {}).get("request_id") == request_id] == [old_input]
         and original["owner_scope"] == row["owner_scope"]
         and old_eight.get("original_store") == authority.original.policy.get("original_store") == context.journal.entry.project["store"]
         and old_eight.get("project_id") == authority.original.policy.get("project_id") == context.journal.entry.project["project_id"]
         and row["owner_scope"] in old_eight.get("owner_scopes", [old_eight.get("owner_scope")]),
         "GRAIN_SNAPSHOT_RETAINED_HISTORICAL_OWNER_SOURCE_CHANGED")
    revision, previous = expected["saved_revision"], expected["previous_record_sha256"]
    need(revision is None or (type(revision) is int and revision >= 0), "GRAIN_SNAPSHOT_EXPECTED_REVISION_TYPE_REQUIRED")
    need(previous is None or (type(previous) is str and re.fullmatch(r"[0-9a-f]{64}", previous)),
         "GRAIN_SNAPSHOT_EXPECTED_PREVIOUS_HASH_REQUIRED")
    return grant, old_input, old_owner, record


def _row(policy, request_id, scope):
    need(type(policy) is dict and type(scope) is dict and type(request_id) is str and request_id,
         "GRAIN_EXACT_CURRENT_POLICY_SCOPE_REQUEST_REQUIRED")
    need(policy.get("material_grain_intake_runtime_enabled") is True,
         "MATERIAL_GRAIN_INTAKE_RUNTIME_NOT_BOUND")
    need(policy.get("formal_search_enabled") is False and policy.get("LLM_execution") is False,
         "GRAIN_METADATA_ONLY_EXECUTION_REQUIRED")
    rows = policy.get("accepted_material_intakes", [])
    need(type(rows) is list, "GRAIN_EXACT_ROOT_TRANSACTION_ROWS_REQUIRED")
    matches = [row for row in rows
               if type(row) is dict and type(row.get("identity")) is dict
               and row["identity"].get("request_id") == request_id
               and row.get("owner_scope") == scope]
    need(len(matches) == 1, "GRAIN_EXACT_ROOT_TRANSACTION_ROW_UNBOUND")
    row = matches[0]
    need({"schema_version", "purpose", "fixture_only", "scientific_execution", "identity",
          "owner_scope", "component_instance_id", "selection_ref", "original_command_ref", "original_store_port"}
         <= set(row), "GRAIN_COMPLETE_ROOT_TRANSACTION_ROW_REQUIRED")
    need(row.get("schema_version") == "mas-original-grain-intake-owner-binding/3.0"
         and row.get("purpose") == "static_transport_only"
         and row.get("fixture_only") is False and row.get("scientific_execution") is False
         and row["identity"].get("schema_version") == "mas-generic-material-intake-command/3.0"
         and row["identity"].get("profile") == AUTHORITY_VERSION
         and row["identity"].get("mode_id") == scope.get("mode_id") == "material_mode"
         and type(row.get("component_instance_id")) is str and row["component_instance_id"],
         "GRAIN_VERSIONED_METADATA_TRANSACTION_ROW_REQUIRED")
    _ref(row["selection_ref"])
    _ref(row["original_command_ref"])
    need(type(row["original_store_port"]) is dict
         and set(row["original_store_port"]) == {"module", "symbol", "source_ref"},
         "GRAIN_EXACT_ORIGINAL_STORE_PORT_DESCRIPTOR_REQUIRED")
    _ref(row["original_store_port"]["source_ref"])
    if "continuation_only" in row:
        need(row["continuation_only"] is True, "GRAIN_EXPLICIT_CONTINUATION_ONLY_REQUIRED")
        _ref(row.get("continuation_intent_ref"))
    return copy.deepcopy(row)


def _native_origins(selection):
    origins = {(item.namespace, item.ref): item for item in selection.origins}
    need(len(origins) == len(selection.origins), "GRAIN_DUPLICATE_NATIVE_ORIGIN")
    for item in selection.origins:
        identity = item.expected_identity
        need(type(identity) is tuple and len(identity) == 5
             and all(type(part) is int for part in identity)
             and identity[0] > 0 and identity[1] > 0 and identity[2] == 1
             and identity[3] == item.ref.bytes,
             "GRAIN_INDEPENDENT_NATIVE_IDENTITY_REQUIRED")
    return origins


def _receiver_origins(origins, root, projection):
    root = native_path(root)
    for origin in origins.values():
        source = native_path(origin.source_origin)
        need(source.is_relative_to(root) and source != root,
             "GRAIN_RECEIVER_MUST_BE_INSIDE_CANONICAL_MAS_ROOT")
        relative = source.relative_to(root).as_posix()
        matches = [item for item in projection["members"]
                   if item.get("installed_relative_to_workspace") == relative
                   and item.get("bytes") == origin.ref.bytes and item.get("sha256") == origin.ref.sha256]
        need(len(matches) == 1, "GRAIN_EXPLICIT_RECEIVER_COPY_VECTOR_BINDING_REQUIRED:" + relative)


def _check_origin_graph(selection, manifest):
    origins = _native_origins(selection)
    grants = {(grant.namespace, grant.source_ref): grant for grant in selection.payload_copy_grants}
    need(len(grants) == len(selection.payload_copy_grants), "GRAIN_DUPLICATE_COPY_SOURCE_GRANT")
    targets = [grant.target_ref.path.casefold() for grant in selection.payload_copy_grants]
    need(len(set(targets)) == len(targets), "GRAIN_DUPLICATE_COPY_TARGET")
    for grant in selection.payload_copy_grants:
        need((grant.source_ref.bytes, grant.source_ref.sha256) ==
             (grant.target_ref.bytes, grant.target_ref.sha256), "GRAIN_COPY_MUST_RETAIN_ORIGINAL_BYTES")
        need((grant.namespace, grant.source_ref) in origins, "GRAIN_COPY_NATIVE_ORIGIN_UNBOUND")
    for origin in selection.allowed_value_origins:
        key = (origin.namespace, origin.selector.file)
        need(key in origins, "GRAIN_VALUE_NATIVE_ORIGIN_UNBOUND")
        need(key in grants, "GRAIN_VALUE_WHOLE_FILE_COPY_GRANT_UNBOUND")
    expected = [{"namespace": item.namespace, "source_ref": item.source_ref.record(),
                 "target_ref": item.target_ref.record()} for item in selection.payload_copy_grants]
    need(manifest["files"] == expected, "GRAIN_MANIFEST_COPY_GRANTS_CHANGED")
    need(manifest["allowed_value_origins"] == [
        {"namespace": item.namespace, "selector": {"file": item.selector.file.record(),
         "json_pointer": item.selector.json_pointer}, "origin_binding_ref": {
             "path": item.origin_binding_ref.path, "bytes": item.origin_binding_ref.bytes,
             "sha256": item.origin_binding_ref.sha256}} for item in selection.allowed_value_origins],
         "GRAIN_MANIFEST_VALUE_ORIGINS_CHANGED")
    return origins


def _credential(record, role, registry, row, binding, current_binding, root_thread):
    need(type(record) is dict and type(registry) is dict,
         "GRAIN_EXACT_TASK_CREDENTIAL_AND_REGISTRY_REQUIRED")
    need(type(current_binding) is dict
         and type(current_binding.get("state_id")) is str and bool(current_binding["state_id"]),
         "GRAIN_CURRENT_BINDING_STATE_REQUIRED")
    need(record.get("schema_version") == "mas-material-grain-task-credential/3.0"
         and record.get("issuer") == {"owner": "structure_control_plane", "role": "Root", "thread_id": root_thread}
         and record.get("task_id") == TASK_ID and record.get("role_id") == role.role_id
         and role.role_id in ROLE_DOMAINS and record.get("responsibility") == role.responsibility
         and type(role.responsibility) is str and bool(role.responsibility)
         and record.get("purpose") == "static_transport_only" and record.get("mode_id") == "material_mode"
         and record.get("current_binding") == current_binding
         and record.get("fixture_only") is False and record.get("scientific_execution") is False
         and record.get("runtime_scientific_admission_created") is False,
         "GRAIN_CURRENT_TASK_ROLE_CREDENTIAL_REQUIRED")
    need(record.get("source_state_id") == registry.get("source_state_id") == current_binding["state_id"]
         and type(record.get("source_state_id")) is str and record["source_state_id"],
         "GRAIN_ROLE_REGISTRY_STATE_CHANGED")
    session_pointer, owner_pointer = record.get("registry_session_pointer"), record.get("registry_workspace_owner_pointer")
    need(type(session_pointer) is str and re.fullmatch(r"/payload/sessions/(0|[1-9][0-9]*)", session_pointer)
         and type(owner_pointer) is str and re.fullmatch(
             r"/payload/owner_bindings/canonical_workspaces/(0|[1-9][0-9]*)", owner_pointer),
         "GRAIN_EXACT_REGISTRY_POINTERS_REQUIRED")
    session, owner = pointer(registry, session_pointer), pointer(registry, owner_pointer)
    actor = record.get("actor")
    workspace, session_role = ROLE_DOMAINS[role.role_id]
    need(type(actor) is dict and set(actor) == {"thread_id", "session_id", "session_role", "workspace_id"}
         and session.get("status") == "current" and owner.get("workspace_kind") == "canonical"
         and actor["workspace_id"] == session.get("workspace_id") == owner.get("workspace_id") == workspace
         and actor["session_role"] == session.get("role") == session_role
         and actor["session_id"] == session.get("session_id")
         and actor["thread_id"] == session.get("task_id") == owner.get("canonical_writer_thread_id")
         and type(actor["thread_id"]) is str and actor["thread_id"],
         "GRAIN_ROLE_ACTOR_OR_CANONICAL_OWNER_CHANGED")
    if role.role_id == "structure_transaction_authorizer":
        need(actor["thread_id"] == root_thread, "GRAIN_CURRENT_ROOT_ACTOR_REQUIRED")
    need(record.get("scope") == {"owner_scope": row["owner_scope"],
         "component_instance_id": row["component_instance_id"], "binding_ref": binding.binding_ref.record(),
         "collection_id": binding.collection_id, "command_sha256": row["identity"]["command_sha256"],
         "allowed_actions": list(binding.allowed_actions), "maximum_promotions": binding.maximum_promotions},
         "GRAIN_ROLE_TRANSACTION_SCOPE_CHANGED")
    snapshot = _ref(record.get("registry_snapshot_ref"))
    original = record.get("registry_original_ref")
    need(type(original) is dict and set(original) == {"path", "bytes", "sha256"}
         and type(original["path"]) is str and original["path"]
         and (original["bytes"], original["sha256"]) == (snapshot.bytes, snapshot.sha256),
         "GRAIN_ROLE_REGISTRY_SNAPSHOT_PIN_CHANGED")
    evidence = record.get("owner_evidence_refs")
    need(type(evidence) is list and evidence and len({_ref(item) for item in evidence}) == len(evidence),
         "GRAIN_ACTUAL_OWNER_EVIDENCE_REFS_REQUIRED")
    return tuple(_ref(item) for item in evidence)


def _role_set(roles):
    need(len(roles) == 5 and {role.role_id for role in roles} == set(ROLE_DOMAINS)
         and len({role.ref for role in roles}) == 5,
         "GRAIN_FIVE_DISTINCT_TASK_DUTIES_AND_CREDENTIALS_REQUIRED")


def _closed_target(target, files):
    """Visit only manifest-declared parent directories; never scan siblings."""
    expected = {"custody_proof.json", *(item.path for item in files)}
    directories = {Path(".")}
    for relative in expected:
        directories.update(Path(relative).parents)
    for relative in directories:
        directory = no_reparse(target / relative)
        need(directory.is_dir(), "GRAIN_CLOSED_TARGET_DIRECTORY_REQUIRED")
        for child in directory.iterdir():
            no_reparse(child)
            selected = child.relative_to(target)
            if child.is_dir():
                need(selected in directories, "GRAIN_UNDECLARED_TARGET_DIRECTORY")
            else:
                need(selected.as_posix() in expected and child.is_file(), "GRAIN_UNDECLARED_TARGET_FILE")


def _continuation_stage(selection, identity, intent, observation, io_scope):
    """Fresh metadata of only the closed declared stage and finite ancestors."""
    root = native_path(selection.canonical_repository_root)
    target = root / selection.collection_prefix
    stage = target.parent / (".stage-" + selection.operation_request_id + "-" + identity["command_sha256"][:16])
    relative_stage, relative_target = stage.relative_to(root).as_posix(), target.relative_to(root).as_posix()
    need(intent["relative_stage"] == relative_stage and intent["relative_target"] == relative_target
         and intent["expected_operation_checkpoint"]["stage"] == str(stage),
         "GRAIN_CONTINUATION_EXACT_STAGE_TARGET_REQUIRED")
    files = [item.target_ref.record() for item in selection.payload_copy_grants]
    expected = [{"present": False, "relative_to_stage": item["path"]} for item in files]
    expected.append({"present": False, "relative_to_stage": "custody_proof.json"})
    need(type(observation) is dict
         and observation.get("schema_version") == "structure-p2-exact-stage-native-observation/1.0"
         and observation.get("relative_stage") == relative_stage
         and observation.get("relative_target") == relative_target
         and observation.get("stage_native_identity") == intent["stage_native_identity"]
         and observation.get("payload_target_refs") == files
         and observation.get("exact_member_metadata") == expected
         and all(item["present"] is False for item in observation["exact_member_metadata"])
         and observation.get("required_declared_stage_directories") == io_scope["required_directories"]
         and observation.get("proof_relative_path") == "custody_proof.json"
         and observation.get("proof_final_bytes_and_sha256") is None
         and observation.get("fresh_runtime_original_Owner_operation_and_native_revalidation_required") is True
         and type(observation.get("target")) is dict and observation["target"].get("present") is False,
         "GRAIN_CONTINUATION_ORIGINAL_NATIVE_OBSERVATION_CHANGED")
    directories = {Path(value) for value in io_scope["required_directories"]}
    ancestors = {Path(".")}
    for directory in directories:
        ancestors.add(directory)
        ancestors.update(directory.parents)
    observed = observation.get("ancestors")
    need(type(observed) is list and len(observed) == len(ancestors)
         and {item.get("relative_to_MAS") for item in observed} == {item.as_posix() for item in ancestors},
         "GRAIN_CONTINUATION_EXACT_NATIVE_ANCESTOR_SET_REQUIRED")
    for item in observed:
        path = no_reparse(root / item["relative_to_MAS"])
        need(item.get("present") is True and item.get("directory") is True and path.is_dir()
             and type(item.get("native_identity")) is list and len(item["native_identity"]) == 3
             and all(type(value) is int and value > 0 for value in item["native_identity"])
             and fingerprint(path.stat())[:3] == tuple(item["native_identity"]),
             "GRAIN_CONTINUATION_NATIVE_ANCESTOR_DRIFT")
    no_reparse(target.parent)
    need(fingerprint(no_reparse(stage).stat())[:3] == tuple(intent["stage_native_identity"])
         and not os.path.lexists(target), "GRAIN_CONTINUATION_STAGE_OR_TARGET_DRIFT")
    for relative in directories:
        directory = no_reparse(root / relative)
        for child in directory.iterdir():
            no_reparse(child)
            need(child.is_dir() and child.relative_to(root) in directories,
                 "GRAIN_CONTINUATION_COPYING_ZERO_STAGE_NOT_EMPTY")
    return stage, target


def _continuation_source_qualification(context, selection, intent):
    from production_owner_bridge_r1.core import RUNTIME_RELATIVE
    qualification = context.authority._grain_root_document(intent["source_qualification_ref"])
    closure = context.authority._grain_root_document(selection.code_closure_ref.record())
    qualified = qualification.get("qualified_MAS_source")
    need(type(qualified) is dict and qualified == closure.get("qualified_MAS_source")
         and qualified.get("clean") is True and type(qualified.get("remote_count")) is int and qualified["remote_count"] == 0
         and type(qualified.get("commit")) is str and re.fullmatch(r"[a-f0-9]{40}", qualified["commit"])
         and type(qualified.get("tree")) is str and re.fullmatch(r"[a-f0-9]{40}", qualified["tree"])
         and type(qualified.get("finite_member_count")) is int and qualified["finite_member_count"] > 0
         and context.authority._grain_root_document(closure["source_qualification_ref"]) == qualification,
         "GRAIN_CONTINUATION_CURRENT_MAS_SOURCE_QUALIFICATION_CHANGED")
    for name in _EXECUTING_MODULES:
        path = RUNTIME_RELATIVE + "/mas/" + name.replace(".", "/") + ".py"
        declared = [row for row in context.authority.policy["source_files"] if row.get("relative_path") == path]
        closed = [row for row in closure.get("files", []) if row.get("path") == path]
        need(len(declared) == len(closed) == 1 and all(declared[0][key] == closed[0][key] for key in ("bytes", "sha256")),
             "GRAIN_CONTINUATION_CURRENT_CODE_CLOSURE_CHANGED:" + name)


class _HeldBytes:
    """Only explicit owned leases; no GC release or cache of authority results."""
    def __init__(self, broker, *, read_protected=False):
        self.broker, self.items = broker, {}
        self.read_protected = read_protected
        self.metrics = {key: 0 for key in ("opens", "closes", "bytes", "verified_reads")}
        self.closed = False

    def read(self, origin):
        need(not self.closed, "GRAIN_PORT_METADATA_CLOSED")
        key = (origin.namespace, origin.ref, str(native_path(origin.source_origin)), origin.expected_identity)
        if key in self.items:
            lease, reservation, raw = self.items[key]
            lease.replay()
            return raw
        reservation, lease = self.broker.raw_bytes(origin.ref.bytes), None
        try:
            lease = NativeReadLease(origin, self.broker, self.metrics, read_protected=self.read_protected)
            raw = lease.read()
            self.items[key] = (lease, reservation, raw)
            return raw
        except BaseException:
            if lease is not None:
                lease.close()
            reservation.close()
            raise

    def replay(self):
        need(not self.closed, "GRAIN_PORT_METADATA_CLOSED")
        for lease, _, _ in self.items.values():
            lease.replay()

    def close(self):
        failures = []
        for lease, reservation, _ in reversed(tuple(self.items.values())):
            try:
                lease.close()
            except BaseException as error:
                failures.append(error)
            finally:
                reservation.close()
        if not failures:
            self.items.clear()
            self.closed = True
        if failures:
            raise failures[0]


class _RootCopies:
    def __init__(self, root, projection, held):
        self.root, self.projection, self.held = native_path(root), copy.deepcopy(projection), held

    def read(self, reference):
        ref = _ref(reference)
        matches = [item for item in self.projection["members"]
                   if item.get("installed_relative_to_workspace") == ref.path
                   and item.get("bytes") == ref.bytes and item.get("sha256") == ref.sha256]
        need(len(matches) == 1, "GRAIN_ROOT_COPY_REF_NOT_EXACTLY_BOUND:" + ref.path)
        return self.held.read(NativeOrigin("current-Root-copy", ref, self.root / ref.path))


class _RootContext:
    def __init__(self, *, original_owner, journal, operation_port, shared_broker, request_id):
        module = sys.modules.get("eight_agent_runtime_r1.service")
        need(module is not None and type(original_owner) is vars(module).get("AgentRunOwnerService")
             and type(journal) is OriginalStoreOptimizationJournal
             and type(journal.authority) is MaterialPipelineAdmission
             and type(operation_port) is OriginalStoreMaterialIntakeOperations
             and type(shared_broker) is SharedResourceBroker
             and operation_port.journal is journal and operation_port.fixture_only is False
             and journal.fixture_only is False and journal.authority.fixture_only is False,
             "GRAIN_GENUINE_EXISTING_OWNER_JOURNAL_CAS_BROKER_REQUIRED")
        self.owner, self.journal, self.operations, self.broker = original_owner, journal, operation_port, shared_broker
        self.owner_class = type(original_owner)
        self.authority, self.request_id = journal.authority, request_id
        self.thread, self.closed = threading.get_ident(), False
        self.held = _HeldBytes(shared_broker, read_protected=True)
        self._read_batch = None
        self._read_lifetime = object()
        self.row = _row(self.authority.policy, request_id, journal.entry.project["scope"])
        self.active_continuation = None
        self._original_guard()

    def _original_guard(self):
        need(not self.closed and threading.current_thread() is threading.main_thread()
             and threading.get_ident() == self.thread, "GRAIN_CURRENT_OWNER_MAIN_THREAD_REQUIRED")
        need(type(self.owner) is self.owner_class and type(self.journal) is OriginalStoreOptimizationJournal
             and type(self.operations) is OriginalStoreMaterialIntakeOperations
             and type(self.authority) is MaterialPipelineAdmission and type(self.broker) is SharedResourceBroker
             and self.operations.fixture_only is False and self.journal.fixture_only is False
             and self.authority.fixture_only is False, "GRAIN_GENUINE_BORROWED_RESOURCES_CHANGED")
        self.owner._serial()
        self.journal._guard()
        need(self.owner.authority is self.authority.original and self.journal.authority is self.authority
             and self.operations.journal is self.journal and self.broker._closed is False,
             "GRAIN_ORIGINAL_OWNER_OR_SHARED_RESOURCES_CHANGED")
        self.journal._authorize("read_material_intake_operation")
        state = self.owner._wall_owner._walls.get(self.row["component_instance_id"])
        need(state is not None and state._entry is self.journal.entry
             and state._entry.project["scope"] == self.row["owner_scope"],
             "GRAIN_EXACT_ORIGINAL_INSTANCE_ENTRY_CHANGED")
        need(_row(self.authority.policy, self.request_id, self.journal.entry.project["scope"]) == self.row,
             "GRAIN_CURRENT_ACCEPTED_TRANSACTION_CHANGED")

    def replay(self, selection):
        self._original_guard()
        need(selection is self.selection and selection.fingerprint() == self.selection_fingerprint
             and selection.fixture_only is False, "GRAIN_EXACT_SELECTED_CONTEXT_CHANGED")
        self.held.replay()
        self.gate.authority._projection(self.projection)

    def metadata(self, ref):
        ref = _ref(ref)
        origin = self.origins.get(("metadata", ref))
        need(origin is not None, "GRAIN_EXPLICIT_METADATA_NATIVE_ORIGIN_UNBOUND:" + ref.path)
        return self.held.read(origin)

    def verify_native(self, namespace, ref):
        origin = self.origins.get((namespace, ref))
        need(origin is not None, "GRAIN_NATIVE_ORIGIN_UNBOUND")
        with NativeReadLease(origin, self.broker, self.held.metrics) as lease:
            with self.broker.raw_bytes(min(1024 * 1024, self.broker.limits.raw_cache_bytes)):
                for _ in lease.chunks(min(1024 * 1024, self.broker.limits.raw_cache_bytes)):
                    pass

    def close(self):
        need(self._read_batch is None, 'GRAIN_CONSTRUCTOR_READ_BATCH_ACTIVE_CLOSE_REFUSED')
        if not self.closed:
            self.held.close()
            self.closed = True


class _ConstructorReadBatch:
    """One synchronous metadata constructor; never a business authorization.

    Original gates run before and after. Only exact read methods accept this
    token. Every native read still runs original EOF/SHA and identity checks.
    """
    def __init__(self, context, authority, selection, owner, *, _key=None):
        from material_pipeline_r1.transaction_owner_v3 import MaterialGrainIntakeOwner
        need(_key is _FACTORY and type(context) is _RootContext
             and type(authority) is RootGrainIntakeAuthority
             and type(owner) is MaterialGrainIntakeOwner
             and owner.authority_port is authority and owner.selection is selection
             and getattr(owner, '_constructor_reading', None) is not None,
             'GRAIN_PRIVATE_CONSTRUCTOR_READ_BATCH_REQUIRED')
        self.context, self.authority, self.selection, self.owner = context, authority, selection, owner
        self.active, self.leases, self.owned = False, {}, []
        self.thread, self.lifetime = threading.get_ident(), context._read_lifetime
        self.constructor = owner._constructor_reading

    def _signature(self):
        c, s, owner = self.context, self.selection, self.owner
        return (s.fingerprint(), canonical(c.authority.policy), canonical(c.authority.policy_ref),
                canonical(c.authority.original.policy_ref), canonical(c.row), canonical(c.projection),
                canonical(c.journal.entry.project['scope']), c.selector_ref,
                type(c.owner)._serial, c.owner, c.journal, c.journal.entry, c.operations,
                c.broker, c.authority, c.held, c.gate, c.gate.authority, tuple(c.origins.items()),
                owner.broker, owner.selection,
                owner._root_identity, str(owner.repository_root), owner.scope)

    def __enter__(self):
        c = self.context
        need(c._read_batch is None, 'GRAIN_NESTED_CONSTRUCTOR_READ_BATCH_REFUSED')
        c.replay(self.selection)
        self.signature = self._signature()
        try:
            # Root-selected metadata was opened with the same strong primitive
            # at acquisition, so no original FD is exchanged or reopened.
            for lease, _, _ in c.held.items.values():
                lease.assert_read_protected()
            for origin in self.selection.origins:
                key = (origin.namespace, origin.ref, str(native_path(origin.source_origin)), origin.expected_identity)
                existing = c.held.items.get(key)
                if existing is not None:
                    lease = existing[0]
                else:
                    lease = NativeReadLease(origin, c.broker, self.owner.metrics, read_protected=True)
                    self.owned.append(lease)
                lease.assert_read_protected()
                self.leases[(origin.namespace, origin.ref)] = lease
            # Pin the actual current policies as well as the already protected
            # current selector; neither is inferred from a historical epoch.
            for reference in (c.authority.policy_ref, c.authority.original.policy_ref):
                need(type(reference) is dict and set(reference) == {'relative_path', 'bytes', 'sha256'},
                     'GRAIN_CONSTRUCTOR_EXACT_CURRENT_POLICY_REF_REQUIRED')
                ref = FileRef(reference['relative_path'], reference['bytes'], reference['sha256'])
                origin = NativeOrigin('constructor-current-policy', ref, c.authority.root / ref.path)
                lease = NativeReadLease(origin, c.broker, self.owner.metrics, read_protected=True)
                self.owned.append(lease)
                with c.broker.raw_bytes(min(1024 * 1024, c.broker.limits.raw_cache_bytes)):
                    lease.replay()
            self.protections = tuple(dict.fromkeys(
                [item[0] for item in c.held.items.values()] + list(self.leases.values()) + self.owned))
            self.protection_generation = tuple((lease, lease.fd, lease.handle, lease.origin,
                                               lease._protected_stream) for lease in self.protections)
            c._read_batch, self.active = self, True
            self.assert_current(self.authority, self.selection, self.owner)
            return self
        except BaseException:
            self._release()
            raise

    def assert_current(self, authority, selection, owner):
        c = self.context
        need(self.active and c._read_batch is self and not c.closed and not owner._closed
             and c._read_lifetime is self.lifetime and authority is self.authority
             and selection is self.selection and owner is self.owner
             and c.selection is selection and c.selection_fingerprint == selection.fingerprint()
             and owner._constructor_reading is self.constructor
             and threading.current_thread() is threading.main_thread()
             and threading.get_ident() == self.thread == c.thread,
             'GRAIN_CONSTRUCTOR_READ_BATCH_SCOPE_OR_LIFETIME_CHANGED')
        need(all(not lease.closed and stream is lease._protected_stream and not stream.closed
                 and stream.fileno() == fd == lease.fd and handle == lease.handle and origin == lease.origin
                 for lease, fd, handle, origin, stream in self.protection_generation),
             'GRAIN_CONSTRUCTOR_NATIVE_PROTECTION_GENERATION_CHANGED')
        # The original Entry/Store guard remains per read. Only its surrounding
        # nested full qualification replays move to the closed boundaries.
        c.journal._guard()
        need(type(c.owner) is c.owner_class and c.owner._thread == self.thread
             and c.owner.authority is c.authority.original
             and c.journal.authority is c.authority and c.operations.journal is c.journal
             and c.broker._closed is False and self._signature() == self.signature,
             'GRAIN_CONSTRUCTOR_READ_CURRENT_RESOURCE_CHANGED')
        state = c.owner._wall_owner._walls.get(c.row['component_instance_id'])
        need(state is not None and state._entry is c.journal.entry
             and state._entry.project['scope'] == c.row['owner_scope']
             and _row(c.authority.policy, c.request_id, c.journal.entry.project['scope']) == c.row
             and fingerprint(no_reparse(owner.repository_root).stat())[:3] == owner._root_identity,
             'GRAIN_CONSTRUCTOR_READ_CURRENT_ENTRY_OR_ROOT_CHANGED')

    def _lease(self, namespace, ref):
        self.assert_current(self.authority, self.selection, self.owner)
        lease = self.leases.get((namespace, ref))
        need(lease is not None, 'GRAIN_CONSTRUCTOR_EXACT_NATIVE_ORIGIN_REQUIRED')
        lease.assert_read_protected()
        return lease

    def verify_native(self, namespace, ref):
        lease = self._lease(namespace, ref)
        with self.context.broker.raw_bytes(min(1024 * 1024, self.context.broker.limits.raw_cache_bytes)):
            lease.replay()

    @contextmanager
    def borrow(self, namespace, ref):
        lease = self._lease(namespace, ref)
        with self.context.broker.raw_bytes(ref.bytes):
            yield lease.read()

    def _release(self):
        self.active = False
        if self.context._read_batch is self:
            self.context._read_batch = None
        failures = []
        for lease in reversed(self.owned):
            try:
                lease.close()
            except BaseException as error:
                failures.append(error)
        self.owned.clear()
        self.leases.clear()
        if failures:
            raise failures[0]

    def __exit__(self, kind, error, tb):
        try:
            first = None
            try:
                self.assert_current(self.authority, self.selection, self.owner)
                for lease in self.protections:
                    lease.assert_read_protected()
            except BaseException as changed:
                first = changed
            try:
                self.context.replay(self.selection)
            except BaseException as replay_error:
                if first is not None:
                    raise first from replay_error
                raise
            if first is not None:
                raise first
        finally:
            self._release()


class RootGrainIntakeAuthority:
    interface_version = AUTHORITY_VERSION
    fixture_only = False

    def __init__(self, context, *, _key=None):
        need(_key is _FACTORY and type(context) is _RootContext, "GRAIN_GENUINE_FACTORY_REQUIRED")
        self._context = context
        self.original_operations, self.shared_broker = context.operations, context.broker

    def assert_current(self, selection):
        need(self.original_operations is self._context.operations and self.shared_broker is self._context.broker,
             "GRAIN_PORT_RESOURCE_IDENTITY_CHANGED")
        self._context.replay(selection)

    def _constructor_read_batch(self, selection, owner):
        return _ConstructorReadBatch(self._context, self, selection, owner, _key=_FACTORY)

    def _assert_read_current(self, selection, owner, token):
        need(type(token) is _ConstructorReadBatch and token.context is self._context,
             'GRAIN_EXACT_CONSTRUCTOR_READ_TOKEN_REQUIRED')
        token.assert_current(self, selection, owner)

    def _verify_value_origin_read(self, selection, origin, token):
        self._assert_read_current(selection, getattr(token, 'owner', None), token)
        need(origin in selection.allowed_value_origins, 'GRAIN_VALUE_SELECTOR_OUTSIDE_EXACT_GRANT')
        token.verify_native(origin.namespace, origin.selector.file)

    def _verify_payload_copy_read(self, selection, namespace, source_ref, target_ref, token):
        self._assert_read_current(selection, getattr(token, 'owner', None), token)
        need(any(item.namespace == namespace and item.source_ref == source_ref and item.target_ref == target_ref
                 for item in selection.payload_copy_grants), 'GRAIN_EXACT_WHOLE_FILE_COPY_GRANT_REQUIRED')
        token.verify_native(namespace, source_ref)

    def _verify_common_owner_return_read(self, selection, common_ref, token):
        self._assert_read_current(selection, getattr(token, 'owner', None), token)
        need(common_ref == selection.common_base_owner_return_ref, 'GRAIN_COMMON_OWNER_RETURN_CHANGED')
        token.verify_native('metadata', common_ref)

    def authorize(self, selection, action, request_id):
        self.assert_current(selection)
        need(action in selection.allowed_actions and request_id == selection.operation_request_id,
             "GRAIN_EXACT_ACTION_AND_ORIGINAL_REQUEST_REQUIRED")
        if "promoted_snapshot_read_ref" in self._context.row:
            need(action == "recover", "GRAIN_PROMOTED_SNAPSHOT_READ_ONLY_ACTION_REQUIRED")
        if action == "intake":
            if self._context.row.get("continuation_only") is True:
                active = self._context.active_continuation
                need(active is not None and active[1] == selection.fingerprint()
                     and active[2] == threading.get_ident()
                     and self.shared_broker._writer_thread == threading.get_ident(),
                     "GRAIN_EXPLICIT_CONSUMED_CONTINUATION_WINDOW_REQUIRED")
            need(selection.maximum_promotions == 1, "GRAIN_EXACT_ONE_PROMOTION_REQUIRED")
            self._context.journal._authorize("commit_material_intake_operation")

    def authorize_continuation(self, selection, request_id, raw_command):
        """Read the current intent and original generic record, never consume."""
        self.assert_current(selection)
        context = self._context
        need("promoted_snapshot_read_ref" not in context.row,
             "GRAIN_PROMOTED_SNAPSHOT_READ_ONLY_CONTINUATION_REFUSED")
        need(request_id == context.request_id == selection.operation_request_id,
             "GRAIN_EXACT_CONTINUATION_REQUEST_REQUIRED")
        intent = context.authority.grain_continuation_intent(entry=context.journal.entry,
            capability=context.journal.capability, request_id=request_id, raw_command=raw_command)
        identity = _contracts().request_identity(selection,
            _contracts().IntakeRequestV3.from_bytes(raw_command), raw_command)
        need(identity == context.identity, "GRAIN_CONTINUATION_ORIGINAL_IDENTITY_CHANGED")
        _continuation_source_qualification(context, selection, intent)
        from .grain_io_guard_r1 import verify_io_scope
        from production_owner_bridge_r1.core import RUNTIME_RELATIVE
        paths = {RUNTIME_RELATIVE + "/mas/" + name for name in (
            "material_pipeline_r1/adapter_v3.py", "material_pipeline_r1/intake_contracts_v3.py",
            "material_pipeline_r1/contracts.py", "material_pipeline_integration_r1/grain_io_guard_r1.py")}
        sources = [{"path": row["relative_path"], "bytes": row["bytes"], "sha256": row["sha256"]}
                   for row in context.authority.policy["source_files"] if row["relative_path"] in paths]
        need(len(sources) == 4 and {row["path"] for row in sources} == paths,
             "GRAIN_CONTINUATION_EXACT_IO_GENERATOR_SOURCE_SET_REQUIRED")
        io_scope = context.authority._grain_root_document(intent["io_scope_ref"])
        verify_io_scope(selection, identity, context.manifest, io_scope, sorted(sources, key=lambda row: row["path"]))
        _continuation_stage(selection, identity, intent,
            context.authority._grain_root_document(intent["stage_target_evidence_ref"]), io_scope)
        operation = self.original_operations.read(request_id)
        need(type(operation) is dict and operation == intent["expected_operation_checkpoint"]
             and type(operation["completed_count"]) is int and operation["completed_count"] == 0
             and type(operation["promotions"]) is int and operation["promotions"] == 0,
             "GRAIN_CONTINUATION_REQUIRES_EXACT_KNOWN_EXISTING_OPERATION")
        from material_pipeline_r1.contracts import digest
        return {"intent_id": intent["intent_id"], "expected_operation": copy.deepcopy(operation),
                "expected_operation_sha256": digest(operation),
                "relative_stage": intent["relative_stage"], "relative_target": intent["relative_target"]}

    def consume_continuation(self, selection, request_id, raw_command, grant):
        context = self._context
        need(self.shared_broker._writer_thread == threading.get_ident()
             and context.active_continuation is None,
             "GRAIN_CONTINUATION_SINGLE_ORIGINAL_WRITER_REQUIRED")
        expected = self.authorize_continuation(selection, request_id, raw_command)
        need(type(grant) is dict and grant == expected, "GRAIN_CONTINUATION_GRANT_CHANGED")
        self.original_operations.consume_continuation(request_id, grant["expected_operation"],
            expected_operation_sha256=grant["expected_operation_sha256"],
            intent_id=grant["intent_id"], raw_command=raw_command)
        context.active_continuation = (grant["intent_id"], selection.fingerprint(), threading.get_ident())

    def finish_continuation(self, selection, request_id, grant):
        """Release only this context's active authorization, even after failure."""
        context, active = self._context, self._context.active_continuation
        if active is None:
            return
        need(selection is context.selection and request_id == context.request_id
             and type(grant) is dict and grant.get("intent_id") == active[0]
             and threading.get_ident() == active[2], "GRAIN_OWNED_CONTINUATION_CLEANUP_REQUIRED")
        context.active_continuation = None

    def authorize_saved_snapshot(self, selection, request_id, raw_command):
        self.assert_current(selection)
        self._context.journal._authorize("read_material_intake_operation")
        return _promoted_snapshot_expectations(self._context, selection, request_id, raw_command)

    def verify_saved_promoted_snapshot(self, selection, request_id, raw_command, *,
                                       saved_record, current_input_binding):
        grant, old_input, old_owner, record = self.authorize_saved_snapshot(selection, request_id, raw_command)
        need(type(saved_record) is dict and current_input_binding == self._context.row
             and saved_record.get("request_id") == request_id
             and saved_record.get("fixture_only") is False
             and canonical(saved_record.get("input_binding")) == canonical(old_input)
             and canonical(saved_record.get("owner_binding")) == canonical(old_owner)
             and canonical(saved_record.get("record")) == canonical(record), "GRAIN_SNAPSHOT_ACTUAL_SAVED_FIELDS_DIFFER_FROM_EXPECTATIONS")
        need(type(saved_record.get("revision")) is int and saved_record["revision"] >= 0
             and type(saved_record.get("previous_record_sha256")) is str
             and re.fullmatch(r"[0-9a-f]{64}", saved_record["previous_record_sha256"]),
             "GRAIN_SNAPSHOT_ACTUAL_REVISION_OR_PREVIOUS_HASH_REQUIRED")
        expected = grant["expected"]
        need((expected["saved_revision"] is None or saved_record["revision"] == expected["saved_revision"])
             and (expected["previous_record_sha256"] is None or saved_record["previous_record_sha256"] == expected["previous_record_sha256"]),
             "GRAIN_SNAPSHOT_EXPECTED_REVISION_OR_PREVIOUS_HASH_CHANGED")

    def verify_value_origin(self, selection, origin):
        self.assert_current(selection)
        need(origin in selection.allowed_value_origins, "GRAIN_VALUE_SELECTOR_OUTSIDE_EXACT_GRANT")
        self._context.verify_native(origin.namespace, origin.selector.file)

    def verify_payload_copy(self, selection, namespace, source_ref, target_ref):
        self.assert_current(selection)
        need(any(item.namespace == namespace and item.source_ref == source_ref and item.target_ref == target_ref
                 for item in selection.payload_copy_grants), "GRAIN_EXACT_WHOLE_FILE_COPY_GRANT_REQUIRED")
        self._context.verify_native(namespace, source_ref)

    def verify_common_owner_return(self, selection, common_ref):
        self.assert_current(selection)
        need(common_ref == selection.common_base_owner_return_ref, "GRAIN_COMMON_OWNER_RETURN_CHANGED")
        self._context.metadata(common_ref)


class RootGrainTransportValidator:
    interface_version = VALIDATOR_VERSION
    fixture_only = False

    def __init__(self, context, *, _key=None):
        need(_key is _FACTORY and type(context) is _RootContext, "GRAIN_GENUINE_FACTORY_REQUIRED")
        self._context, self.interface_ref = context, context.selection.validator_ref

    def _verify_collection_read(self, selection, index, collection, manifest, token):
        need(type(token) is _ConstructorReadBatch and token.context is self._context,
             'GRAIN_EXACT_CONSTRUCTOR_READ_TOKEN_REQUIRED')
        token.assert_current(token.authority, selection, token.owner)
        need(self._context is token.context and self.interface_ref == selection.validator_ref
             and index == self._context.index and collection == self._context.collection
             and manifest == self._context.manifest, 'GRAIN_ORIGINAL_TRANSPORT_DOCUMENTS_CHANGED')
        _contracts().validate_transport_documents(selection.binding, index, collection, manifest)
        _check_origin_graph(selection, manifest)

    def verify_collection(self, selection, index, collection, manifest):
        self._context.replay(selection)
        need(self.interface_ref == selection.validator_ref and index == self._context.index
             and collection == self._context.collection and manifest == self._context.manifest,
             "GRAIN_ORIGINAL_TRANSPORT_DOCUMENTS_CHANGED")
        _contracts().validate_transport_documents(selection.binding, index, collection, manifest)
        _check_origin_graph(selection, manifest)

    def verify_collection_proof(self, selection, index, target, proof):
        self.verify_collection(selection, index, self._context.collection, self._context.manifest)
        need(proof == _contracts().expected_custody_proof(selection, self._context.identity, self._context.manifest),
             "GRAIN_EXACT_CLOSED_CUSTODY_PROOF_REQUIRED")
        target = native_path(target)
        root = native_path(selection.canonical_repository_root)
        final = root / selection.collection_prefix
        stage = final.parent / (".stage-" + selection.operation_request_id + "-" + self._context.identity["command_sha256"][:16])
        need(target in (final, stage) and target.is_relative_to(root) and target != root,
             "GRAIN_EXACT_ACTUAL_PROOF_TARGET_REQUIRED")
        need(fingerprint(no_reparse(root).stat())[:3] == selection.repository_native_identity,
             "GRAIN_ACTUAL_TARGET_ROOT_IDENTITY_CHANGED")
        no_reparse(target)
        _closed_target(target, tuple(item.target_ref for item in selection.payload_copy_grants))
        expected = encoded(proof)
        proof_ref = FileRef.from_bytes("custody_proof.json", expected)
        with self._context.broker.raw_bytes(proof_ref.bytes):
            with NativeReadLease(NativeOrigin("actual-grain-proof", proof_ref, target / proof_ref.path),
                                 self._context.broker, self._context.held.metrics) as lease:
                need(lease.read() == expected, "GRAIN_ACTUAL_PROOF_BYTES_CHANGED")
        for item in selection.payload_copy_grants:
            with NativeReadLease(NativeOrigin("actual-grain-received", item.target_ref, target / item.target_ref.path),
                                 self._context.broker, self._context.held.metrics) as lease:
                with self._context.broker.raw_bytes(min(1024 * 1024, self._context.broker.limits.raw_cache_bytes)):
                    for _ in lease.chunks(min(1024 * 1024, self._context.broker.limits.raw_cache_bytes)):
                        pass
        self._context.replay(selection)


@dataclass(frozen=True)
class RootGrainIntakePorts:
    selection: object
    authority: RootGrainIntakeAuthority
    validator: RootGrainTransportValidator
    original_operations: OriginalStoreMaterialIntakeOperations

    def close(self):
        self.authority._context.close()


def _executing_sources(context):
    from production_owner_bridge_r1.core import RUNTIME_RELATIVE
    for name in _EXECUTING_MODULES:
        module = importlib.import_module(name)
        relative = RUNTIME_RELATIVE + "/mas/" + name.replace(".", "/") + ".py"
        matches = [row for row in context.authority.policy["source_files"] if row.get("relative_path") == relative]
        need(len(matches) == 1 and Path(module.__file__).resolve() == (context.authority.root / relative).resolve(),
             "GRAIN_EXECUTING_SOURCE_ORIGIN_NOT_BOUND:" + name)
        raw = context.authority.sources.raw.get(relative)
        need(type(raw) is bytes and len(raw) == matches[0]["bytes"]
             and hashlib.sha256(raw).hexdigest() == matches[0]["sha256"],
             "GRAIN_EXECUTING_SOURCE_PIN_NOT_RETAINED:" + name)


def create_root_grain_intake_ports(*, original_owner, journal, operation_port, shared_broker, request_id):
    """No Store/Owner construction, copy, operation query or write occurs here."""
    from production_owner_bridge_r1.core import RUNTIME_RELATIVE, ROOT_THREAD
    context = _RootContext(original_owner=original_owner, journal=journal, operation_port=operation_port,
                           shared_broker=shared_broker, request_id=request_id)
    try:
        _executing_sources(context)
        selector_path = context.authority.root / RUNTIME_RELATIVE / "mas/material_pipeline_integration_r1/root_binding/expected_binding.json"
        with shared_broker.raw_bytes(selector_path.stat().st_size):
            selector_raw = selector_path.read_bytes()
        selector_ref = FileRef.from_bytes(selector_path.relative_to(context.authority.root).as_posix(), selector_raw)
        context.selector_ref = selector_ref
        held_raw = context.held.read(NativeOrigin("current-pipeline-selector", selector_ref, selector_path))
        selector = document(held_raw)
        need(selector["policy_ref"] == context.authority.policy_ref, "GRAIN_CURRENT_PIPELINE_SELECTOR_CHANGED")
        context.gate = context.authority.original.port.base_gate()
        context.projection = copy.deepcopy(selector["root_source"])
        context.gate.authority._projection(context.projection)
        copies = _RootCopies(context.authority.root, context.projection, context.held)
        selected_ref = _ref(context.row.get("selection_ref"))
        selected = document(copies.read(selected_ref))
        binding_ref = _ref(selected["binding_ref"])
        binding = _contracts().TransactionBindingV3.from_bytes(copies.read(binding_ref))
        selection = _contracts().AcceptedGrainIntakeSelection.from_records(
            selected, binding=binding, selection_ref=selected_ref)
        context.selection, context.selection_fingerprint = selection, selection.fingerprint()
        need(selection.fixture_only is False, "GRAIN_PRODUCTION_FIXTURE_REFUSED")
        need(binding_ref == selection.binding_ref and selection.operation_request_id == request_id,
             "GRAIN_CURRENT_SELECTION_REQUEST_CHANGED")
        need(native_path(selection.canonical_repository_root) == native_path(context.authority.root)
             and fingerprint(no_reparse(context.authority.root).stat())[:3] == selection.repository_native_identity,
             "GRAIN_EXACT_CANONICAL_MAS_RECEIVER_ROOT_REQUIRED")
        context.origins = _native_origins(selection)
        _receiver_origins(context.origins, context.authority.root, context.projection)
        for ref in (selection.binding_ref, selection.compact_index_ref, selection.collection_ref,
                    selection.collection_manifest_ref, selection.common_base_owner_return_ref):
            need(("metadata", ref) in context.origins, "GRAIN_EXPLICIT_METADATA_NATIVE_ORIGIN_UNBOUND:" + ref.path)
        need(context.metadata(selection.binding_ref) == copies.read(binding_ref), "GRAIN_ORIGINAL_BINDING_NATIVE_COPY_CHANGED")
        context.index = document(context.metadata(selection.compact_index_ref))
        context.collection = document(context.metadata(selection.collection_ref))
        context.manifest = document(context.metadata(selection.collection_manifest_ref))
        context.metadata(selection.common_base_owner_return_ref)
        _contracts().validate_transport_documents(selection.binding, context.index, context.collection, context.manifest)
        context.origins = _check_origin_graph(selection, context.manifest)
        for field in ("qualification_ref", "validator_ref", "code_closure_ref", "adopted_selection_ref"):
            need(getattr(selection, field) is not None, "GRAIN_CURRENT_ROOT_QUALIFIER_UNBOUND:" + field)
            copies.read(getattr(selection, field))
        _role_set(selection.current_role_bindings)
        for role in selection.current_role_bindings:
            record = document(copies.read(role.ref))
            registry = document(copies.read(_ref(record["registry_snapshot_ref"])))
            for evidence in _credential(record, role, registry, context.row, selection,
                                        context.authority.policy["current_binding"], ROOT_THREAD):
                copies.read(evidence)
        descriptor = context.row["original_store_port"]
        source_ref = _ref(descriptor["source_ref"])
        source_matches = [row for row in context.authority.policy["source_files"]
                          if row.get("relative_path") == source_ref.path
                          and row.get("bytes") == source_ref.bytes and row.get("sha256") == source_ref.sha256]
        need(descriptor["module"] == "material_pipeline_integration_r1.intake_operations"
             and descriptor["symbol"] == "OriginalStoreMaterialIntakeOperations"
             and source_ref.path == RUNTIME_RELATIVE + "/mas/material_pipeline_integration_r1/intake_operations.py"
             and len(source_matches) == 1,
             "GRAIN_EXACT_CURRENT_QUALIFIED_ORIGINAL_STORE_PORT_REQUIRED")
        command_raw = copies.read(_ref(context.row["original_command_ref"]))
        request = _contracts().IntakeRequestV3.from_bytes(command_raw)
        context.identity = _contracts().request_identity(selection, request, command_raw)
        need(context.identity == context.row["identity"], "GRAIN_ROOT_ORIGINAL_MACHINE_IDENTITY_CHANGED")
        authority = RootGrainIntakeAuthority(context, _key=_FACTORY)
        validator = RootGrainTransportValidator(context, _key=_FACTORY)
        authority.assert_current(selection)
        return RootGrainIntakePorts(selection, authority, validator, operation_port)
    except BaseException:
        context.close()
        raise


# This is a separate business case on the same original queue/Entry/Store. It
# never constructs a MaterialGrainIntakeOwner or enters its copy state machine.
_EXISTING_EXECUTING_MODULES = (__name__, "material_pipeline_integration_r1.existing_custody_r1",
    "material_pipeline_integration_r1.intake_operations", "material_pipeline_integration_r1.journal",
    "material_pipeline_integration_r1.admission", "material_pipeline_integration_r1.service",
    "material_pipeline_integration_r1.compose", "material_pipeline_integration_r1.transport",
    "material_pipeline_r1.contracts", "material_pipeline_r1.custody",
    "material_pipeline_r1.resources", "material_pipeline_r1.cache")


class RootExistingCustodyStorePort:
    """Current Root-selected persistence using only borrowed original resources.

    Construction binds no package and reads/writes no Store record. Explicit
    register/recover dispatch resolves only current, exact Root copy members.
    """
    fixture_only = False

    def __init__(self, *, original_owner, journal, operation_port, shared_broker, request_id, _key=None):
        module = sys.modules.get("eight_agent_runtime_r1.service")
        need(_key is _FACTORY and module is not None
             and type(original_owner) is vars(module).get("AgentRunOwnerService")
             and type(journal) is OriginalStoreOptimizationJournal
             and type(journal.authority) is MaterialPipelineAdmission
             and type(operation_port) is OriginalStoreMaterialIntakeOperations
             and type(shared_broker) is SharedResourceBroker and operation_port.journal is journal
             and operation_port.fixture_only is False and journal.fixture_only is False
             and journal.authority.fixture_only is False,
             "EXISTING_CUSTODY_GENUINE_ORIGINAL_RESOURCES_REQUIRED")
        from .existing_custody_r1 import selected_row
        self.owner, self.journal, self.authority = original_owner, journal, journal.authority
        self._owner_class = type(original_owner)
        self.original_operations, self.shared_broker = operation_port, shared_broker
        self.request_id, self.thread, self.closed = request_id, threading.get_ident(), False
        self.row = selected_row(self.authority.policy, request_id, journal.entry.project["scope"])
        self._active_registration = None
        self._active_saved_read = None
        self._guard()

    def _guard(self):
        from .existing_custody_r1 import selected_row
        need(not self.closed and threading.current_thread() is threading.main_thread()
             and threading.get_ident() == self.thread
             and type(self.owner) is self._owner_class
             and type(self.journal) is OriginalStoreOptimizationJournal
             and type(self.authority) is MaterialPipelineAdmission
             and type(self.original_operations) is OriginalStoreMaterialIntakeOperations
             and type(self.shared_broker) is SharedResourceBroker
             and self.original_operations.journal is self.journal and self.journal.authority is self.authority
             and self.owner.authority is self.authority.original and not self.shared_broker._closed
             and self.journal.fixture_only is False and self.authority.fixture_only is False
             and self.original_operations.fixture_only is False,
             "EXISTING_CUSTODY_SAME_ORIGINAL_RESOURCES_CHANGED")
        self.owner._serial()
        self.journal._guard()
        self.journal._authorize("read_material_intake_operation")
        state = self.owner._wall_owner._walls.get(self.row["component_instance_id"])
        need(state is not None and state._entry is self.journal.entry
             and state._entry.project["scope"] == self.row["owner_scope"]
             and selected_row(self.authority.policy, self.request_id, self.journal.entry.project["scope"]) == self.row,
             "EXISTING_CUSTODY_CURRENT_INSTANCE_ENTRY_OR_ROW_CHANGED")

    def _load(self, raw_command, action):
        """Authority/projection precedes every selected DATA or receiver access."""
        from .existing_custody_r1 import ExistingCustodyRequest, SELECTION_SCHEMA, ACTIONS, validate_binding
        from production_owner_bridge_r1.core import ROOT_THREAD, RUNTIME_RELATIVE
        from types import SimpleNamespace
        self._guard()
        request = ExistingCustodyRequest.from_bytes(raw_command)
        need(request.request_id == self.request_id and request.identity(raw_command) == self.row["identity"]
             and action in self.row["allowed_actions"], "EXISTING_CUSTODY_ORIGINAL_COMMAND_IDEMPOTENCY_CONFLICT")
        read = self.authority._grain_root_document
        selected = read(self.row["selection_ref"])
        need(set(selected) == {"schema_version", "binding_ref", "qualification_ref", "validator_ref", "code_closure_ref",
             "current_role_bindings", "fixture_only"} and selected["schema_version"] == SELECTION_SCHEMA
             and selected["fixture_only"] is False and selected["binding_ref"] == request.binding_ref.record(),
             "EXISTING_CUSTODY_EXACT_ROOT_SELECTION_REQUIRED")
        binding = validate_binding(read(selected["binding_ref"]), request)
        for field in ("qualification_ref", "code_closure_ref"):
            _ref(selected[field])
        qualification = self.authority.policy.get("source_qualification_ref", {})
        need(selected["qualification_ref"] == {"path": qualification.get("relative_path", qualification.get("path")),
             "bytes": qualification.get("bytes"), "sha256": qualification.get("sha256")},
             "EXISTING_CUSTODY_CURRENT_SOURCE_QUALIFICATION_CHANGED")
        read(selected["qualification_ref"])

        # Current retained executing code, not mutable sibling code or a caller
        # callable. The validator is explicitly the new metadata-only module.
        sources = []
        for name in _EXISTING_EXECUTING_MODULES:
            module = importlib.import_module(name)
            relative = RUNTIME_RELATIVE + "/mas/" + name.replace(".", "/") + ".py"
            matches = [item for item in self.authority.policy["source_files"] if item.get("relative_path") == relative]
            need(len(matches) == 1 and Path(module.__file__).resolve() == (self.authority.root / relative).resolve(),
                 "EXISTING_CUSTODY_EXECUTING_SOURCE_ORIGIN_UNBOUND:" + name)
            raw = self.authority.sources.raw.get(relative)
            need(type(raw) is bytes and len(raw) == matches[0]["bytes"]
                 and hashlib.sha256(raw).hexdigest() == matches[0]["sha256"],
                 "EXISTING_CUSTODY_EXECUTING_SOURCE_NOT_RETAINED:" + name)
            sources.append({"path": relative, "bytes": len(raw), "sha256": matches[0]["sha256"]})
        expected_validator = next(item for item in sources if item["path"].endswith("/existing_custody_r1.py"))
        need(selected["validator_ref"] == expected_validator,
             "EXISTING_CUSTODY_EXACT_METADATA_VALIDATOR_REQUIRED")
        code = read(selected["code_closure_ref"])
        need(code == {"schema_version": "mas-existing-custody-executing-code-closure/1.0",
             "members": sorted(sources, key=lambda item: item["path"])},
             "EXISTING_CUSTODY_EXECUTING_CODE_CLOSURE_CHANGED")
        roles_raw = selected["current_role_bindings"]
        need(type(roles_raw) is list and all(type(item) is dict and set(item) == {"role_id", "responsibility", "ref"}
             for item in roles_raw), "EXISTING_CUSTODY_EXACT_FIVE_ROLE_BINDINGS_REQUIRED")
        roles = tuple(_contracts().CurrentRoleBinding(item["role_id"], item["responsibility"], _ref(item["ref"]))
                      for item in roles_raw)
        _role_set(roles)
        role_scope = SimpleNamespace(binding_ref=request.binding_ref, collection_id=request.collection_id,
            allowed_actions=self.row["allowed_actions"], maximum_promotions=0)
        for role in roles:
            record = read(role.ref.record())
            registry = read(record["registry_snapshot_ref"])
            for evidence in _credential(record, role, registry, self.row, role_scope,
                                        self.authority.policy["current_binding"], ROOT_THREAD):
                read(evidence.record())

        descriptor = self.row["original_store_port"]
        need(descriptor == {"module": "material_pipeline_integration_r1.intake_operations",
             "symbol": "OriginalStoreMaterialIntakeOperations",
             "source_ref": next(item for item in sources if item["path"].endswith("/intake_operations.py"))},
             "EXISTING_CUSTODY_ORIGINAL_STORE_PORT_SELECTION_CHANGED")
        command = _ref(self.row["original_command_ref"])
        # _grain_root_document checks exact retained bytes; identity above also
        # pins noncanonical whitespace/UTF8 without re-encoding the command.
        need(read(command.record()) == document(raw_command), "EXISTING_CUSTODY_ROOT_ORIGINAL_COMMAND_CHANGED")
        store = read(binding["original_store_binding_ref"])
        need(store.get("original_store") == self.journal.entry.project["store"]
             == self.authority.original.policy["original_store"]
             and store.get("owner_scope") == self.row["owner_scope"]
             and store.get("component_instance_id") == self.row["component_instance_id"],
             "EXISTING_CUSTODY_SAME_PHYSICAL_ORIGINAL_STORE_REQUIRED")
        # These are retained original evidence, not newly issued credentials.
        read(store["original_owner_scope_receipt_ref"])
        read(store["Root_owner_scope_qualification_ref"])
        return request, binding, read(binding["receiver_custody_ref"])

    def _verify_saved_read_bridge(self, *, raw_command, request, binding, saved_record):
        """Authenticate one original saved envelope; no historical authority."""
        from .existing_custody_r1 import validate_saved_read_bridge
        from .journal import digest, _no_fixture
        from production_owner_bridge_r1.core import ROOT_THREAD
        self._guard()
        need(self._active_saved_read == (threading.get_ident(), hashlib.sha256(raw_command).hexdigest())
             and binding == self.row and request.request_id == self.request_id
             and request.identity(raw_command) == self.row["identity"],
             "EXISTING_CUSTODY_EXACT_SAVED_READ_WINDOW_CHANGED")
        read = self.authority._grain_root_document
        value = read(_ref(self.row["exact_saved_read_bridge_ref"]).record())
        need(type(value) is dict and "expected_input_binding_ref" in value,
             "EXISTING_CUSTODY_EXACT_SAVED_READ_BRIDGE_UNAVAILABLE")
        old_input = read(_ref(value["expected_input_binding_ref"]).record())
        qualification = self.authority.policy.get("source_qualification_ref", {})
        current_qualification = {"path": qualification.get("relative_path", qualification.get("path")),
            "bytes": qualification.get("bytes"), "sha256": qualification.get("sha256")}
        fixture = self.original_operations.fixture_only
        bridge = validate_saved_read_bridge(value, row=self.row, current_qualification_ref=current_qualification,
            expected_input_binding=old_input, fixture_only=fixture)
        # Authenticate first, before using any reference inside the saved row.
        # digest uses the original canonical compact UTF8 encoder without LF.
        need(type(saved_record) is dict and digest(saved_record) == bridge["saved_envelope_sha256"]
             and saved_record.get("record_id") == bridge["record_id"]
             and type(saved_record.get("revision")) is int and saved_record["revision"] == bridge["revision"]
             and saved_record.get("previous_record_sha256") is None
             and canonical(saved_record.get("input_binding")) == canonical(old_input),
             "EXISTING_CUSTODY_EXACT_SAVED_ENVELOPE_OR_INPUT_CHANGED")
        if not fixture:
            _no_fixture(saved_record)
        owner = saved_record.get("owner_binding")
        need(type(owner) is dict and set(owner) == {"policy_ref", "owner_scope", "original_owner_binding", "fixture_only"}
             and owner["fixture_only"] is fixture and owner["owner_scope"] == self.row["owner_scope"],
             "EXISTING_CUSTODY_SAVED_READ_ORIGINAL_OWNER_CHANGED")
        original = owner["original_owner_binding"]
        need(type(original) is dict and set(original) == {"policy_ref", "qualification_ref", "owner_scope"}
             and original["owner_scope"] == self.row["owner_scope"]
             and original["qualification_ref"] == original["policy_ref"],
             "EXISTING_CUSTODY_SAVED_READ_ORIGINAL_EIGHT_BINDING_CHANGED")
        for reference in (owner["policy_ref"], original["policy_ref"]):
            need(type(reference) is dict and set(reference) == {"relative_path", "bytes", "sha256"},
                 "EXISTING_CUSTODY_SAVED_READ_EXACT_ORIGINAL_POLICY_REF_REQUIRED")
            FileRef(reference["relative_path"], reference["bytes"], reference["sha256"])
        old_pipeline, old_eight = read(owner["policy_ref"]), read(original["policy_ref"])
        issuer = {"owner": "structure_control_plane", "role": "Root", "thread_id": ROOT_THREAD}
        need(all(type(policy) is dict and policy.get("issuer") == issuer
                 and policy.get("fixture_only") is fixture and policy.get("formal_search_enabled") is False
                 and policy.get("LLM_execution") is False for policy in (old_pipeline, old_eight))
             and old_pipeline.get("schema_version") == "mas-material-pipeline-owner-policy/1.0"
             and old_pipeline.get("decision") == "accepted_exact_pipeline_original_store_use"
             and old_pipeline.get("current_binding") == old_input["current_binding"]
             and old_pipeline.get("original_eight_agent_policy_ref") == original["policy_ref"]
             and [item for item in old_pipeline.get("accepted_material_intakes", [])
                  if item.get("identity", {}).get("request_id") == self.request_id] == [old_input]
             and self.row["owner_scope"] in old_pipeline.get("owner_scopes", [])
             and "read_material_intake_operation" in old_pipeline.get("allowed_operations", [])
             and old_eight.get("schema_version") == "structure-mas-eight-agent-owner-use/1.0"
             and old_eight.get("decision") == "accepted_exact_eight_agent_path_b_original_owner_use"
             and old_eight.get("mode_id") == "material_mode" and old_eight.get("workflow_path") == "path_b"
             and old_eight.get("original_store") == self.authority.original.policy.get("original_store")
                 == self.journal.entry.project["store"]
             and old_eight.get("project_id") == self.authority.original.policy.get("project_id")
                 == self.journal.entry.project["project_id"]
             and old_eight.get("role_mapping") == self.authority.original.policy.get("role_mapping")
             and self.row["owner_scope"] in old_eight.get("owner_scopes", [old_eight.get("owner_scope")]),
             "EXISTING_CUSTODY_SAVED_READ_RETAINED_ORIGINAL_POLICY_OR_STORE_CHANGED")
        self._guard()
        return bridge, old_input

    def register(self, *, raw_command):
        need("exact_saved_read_bridge_ref" not in self.row,
             "EXISTING_CUSTODY_SAVED_READ_BRIDGE_REGISTRATION_REFUSED")
        return self.shared_broker.writer_call(self._register, raw_command)

    def _register(self, raw_command):
        from .existing_custody_r1 import ACTIONS, retained_receiver_metadata, registration_record
        from .journal import digest
        request, binding, custody = self._load(raw_command, ACTIONS[0])
        old = self.original_operations.read_existing_custody(raw_command)
        if old is not None:
            return old  # The original exact response, with no native recopy.
        need(self._active_registration is None and self.shared_broker._writer_thread == threading.get_ident(),
             "EXISTING_CUSTODY_SINGLE_ORIGINAL_WRITER_REQUIRED")
        with retained_receiver_metadata(binding=binding, custody=custody, root=self.authority.root,
                                       broker=self.shared_broker) as facts:
            record = registration_record(identity=request.identity(raw_command), binding=binding,
                                         facts=facts, fixture_only=False)
            self._guard()
            self._active_registration = (threading.get_ident(), hashlib.sha256(raw_command).hexdigest(), digest(record))
            try:
                result = self.original_operations.register_existing_custody(raw_command, record, verified_port=self)
            finally:
                self._active_registration = None
        self._guard()
        return result

    def recover(self, *, raw_command):
        """An original read only; absence never becomes permission to register."""
        from .existing_custody_r1 import ACTIONS
        self._load(raw_command, ACTIONS[1])
        need(self._active_saved_read is None, "EXISTING_CUSTODY_NESTED_SAVED_READ_REFUSED")
        bridged = "exact_saved_read_bridge_ref" in self.row
        self._active_saved_read = (threading.get_ident(), hashlib.sha256(raw_command).hexdigest()) if bridged else None
        try:
            result = self.original_operations.read_existing_custody(raw_command, verified_port=self if bridged else None)
        finally:
            self._active_saved_read = None
        self._guard()
        return result if result is not None else {"schema_version": "mas-existing-custody-store-response/1.0",
            "status": "not_recorded", "request_id": self.request_id, "owning_store": "original",
            "retry_authorized": False, "copy_count": 0, "promotions": 0,
            "scientific_ready": False, "runtime_admission_created": False, "fixture_only": False}

    def close(self):
        need(self._active_registration is None and self._active_saved_read is None,
             "EXISTING_CUSTODY_ACTIVE_WRITER_OR_SAVED_READ_CLOSE_REFUSED")
        # Retained Root metadata belongs to authority.close(), not this port.
        self.closed = True


def create_root_existing_custody_store_port(*, original_owner, journal, operation_port, shared_broker, request_id):
    return RootExistingCustodyStorePort(original_owner=original_owner, journal=journal, operation_port=operation_port,
        shared_broker=shared_broker, request_id=request_id, _key=_FACTORY)
