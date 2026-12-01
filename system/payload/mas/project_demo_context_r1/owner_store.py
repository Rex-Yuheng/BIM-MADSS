"""Input revisions on the already-open original Store; no connection or DDL."""
from __future__ import annotations
import copy
from pathlib import Path
from eco_result_persistence_r1.owner_store import LocalProjectECOResultEntry
from regional_project_context_r1 import prepare_project_context_revision, current_scaffold_phase_weeks
from regional_price_runtime_r1 import owner_regional_price_context
from .admission import DemoContextAdmission
from .contracts import CONTEXT_SCHEMA, READ_SCHEMA, NO_EFFECTS, canonical, command, document, sha, need

KIND, STATE, OPERATION = "project_demo_context_revision", "IMMUTABLE_DEMO_PROJECT_INPUT", "project_demo_context_save"
BINDING_DIAGNOSTIC_SCHEMA = "mas-project-context-saved-record-binding-diagnostic/1.0"


class DemoContextEntry(LocalProjectECOResultEntry):
    def __init__(self, *, existing_original_entry, admission):
        need(type(admission) is DemoContextAdmission, "DEMO_CONTEXT_EXACT_ADMISSION_CLASS_REQUIRED")
        admission.replay()
        self._initialize(existing_original_entry, fixture_only=False)
        self.admission = admission
        self._permission("read_demo_project_context")

    @classmethod
    def _source_fixture(cls, *, existing_original_entry, external_root):
        """Explicit external mechanism fixture; never a production admission."""
        from production_owner_bridge_r1.core import workspace
        root = Path(external_root).resolve()
        need(not root.is_relative_to(workspace()), "DEMO_CONTEXT_EXTERNAL_FIXTURE_REQUIRED")
        result = object.__new__(cls)
        result._initialize(existing_original_entry, fixture_only=True)
        result.admission = _FixtureContextUse(root, result.project)
        result._permission("read_demo_project_context")
        return result

    def _permission(self, operation):
        self._same_owner()
        self.admission.permission(operation, self.project)

    @staticmethod
    def _record_identity_field(record, name):
        if name not in record:
            return {"status": "unknown", "field_state": "not_recorded"}
        value = record[name]
        if value is None:
            return {"status": "recorded", "field_state": "explicit_null", "value": None}
        if type(value) is str and value:
            return {"status": "recorded", "field_state": "present", "value": value}
        return {"status": "unknown", "field_state": "unsupported_type",
                "source_type": type(value).__name__}

    def _capture_saved_record_binding(self, raw, record):
        """Only called after the same row's original integrity/Store checks."""
        policy = record.get("policy_ref")
        exact_policy = (type(policy) is dict and set(policy) == {"relative_path", "bytes", "sha256"}
            and type(policy["relative_path"]) is str and bool(policy["relative_path"])
            and type(policy["bytes"]) is int and policy["bytes"] > 0
            and type(policy["sha256"]) is str and len(policy["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in policy["sha256"]))
        revision = record["revision"]
        self._saved_record_binding_diagnostic = {
            "schema_version": BINDING_DIAGNOSTIC_SCHEMA,
            "status": "verified_historical_record_binding",
            "purpose": "original_saved_context_dependency_diagnostic_only",
            "record_policy_ref": {"status": "recorded", "value": copy.deepcopy(policy)}
                if exact_policy else {"status": "unknown", "reason": "EXACT_SAVED_POLICY_FILEREF_NOT_RECORDED"},
            "revision_identity": {
                "project_context_revision_id": revision["project_context_revision_id"],
                "project_context_revision_hash": revision["project_context_revision_hash"]},
            "original_record_content": {"bytes": len(raw), "sha256": sha(raw),
                "hash_basis": "exact_original_Store_record_payload_bytes"},
            "owner_store_identity": copy.deepcopy(record["owner_store_identity"]),
            "fixture_only": record["fixture_only"],
            "request_identity": self._record_identity_field(record, "request_id"),
            "predecessor_identity": self._record_identity_field(record, "previous_revision_id"),
            "current_context_claimed": False, "compatibility_granted": False,
            "scientific_ready": False, "raw_record_included": False}

    def cached_saved_record_binding_diagnostic(self):
        """Detach metadata already captured by restore; no Owner/Store read."""
        return copy.deepcopy(getattr(self, "_saved_record_binding_diagnostic", None))

    @staticmethod
    def _saved_record_predicate(record, diagnostic):
        revision = record["revision"]
        identity = revision.get("identity")
        identity_fields = {"context_revision", "mode", "project_id", "session_id", "workflow_path"}
        closed_identity = (type(identity) is dict and set(identity) == identity_fields
                           and all(type(value) is str for value in identity.values()))
        policy = diagnostic["record_policy_ref"]
        return {"record_policy_ref": copy.deepcopy(policy.get("value")) if policy["status"] == "recorded" else None,
            "context_id": "project-context-demo-sha256:" + sha(canonical(revision["project_context"]))
                if type(revision.get("project_context")) is dict else None,
            "context_revision_id": revision["project_context_revision_id"],
            "context_revision_hash": revision["project_context_revision_hash"],
            "revision_identity": copy.deepcopy(identity) if closed_identity else None,
            "owner_store_identity": copy.deepcopy(record["owner_store_identity"]), "fixture_only": record["fixture_only"]}

    def _restore_with_selected_binding_transition(self, record):
        """Same validated row only; selection remains the current Root's decision."""
        transition = self.admission.saved_record_binding_transition
        actual = self._saved_record_predicate(record, self._saved_record_binding_diagnostic)
        control = {"schema_version": "mas-demo-context-exact-binding-transition-check/1.0",
            "transition_ref": copy.deepcopy(self.admission.saved_record_binding_transition_ref),
            "status": "unavailable", "actual_record_predicate": actual,
            "unknown_fields": sorted(key for key, value in actual.items() if value is None),
            # Equality results are diagnostics, not production fixture flags.
            "predicate_matches": {("fixture_only_matches" if key == "fixture_only" else key):
                canonical(actual[key]) == canonical(transition["record_predicate"][key]) for key in actual},
            "current_binding": copy.deepcopy(self.admission.policy["current_binding"]),
            "historical_binding": copy.deepcopy(transition["historical_binding"]), "compatibility_granted_by_diagnostic": False}
        self._saved_record_binding_diagnostic["exact_binding_transition"] = control
        try:
            self.admission.restore_qualification(record["policy_ref"], self.project, saved_record_binding=actual,
                saved_record_content=self._saved_record_binding_diagnostic["original_record_content"])
        except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
            control["reason"] = str(error)
            raise
        control["status"] = "accepted_by_existing_current_Root_restore_gate"
        control["reason"] = None

    def _read(self, row, *, capture_binding_diagnostic=False):
        if row is None:
            return None
        raw, state = row
        need(type(raw) is bytes and state == STATE, "DEMO_CONTEXT_ORIGINAL_RECORD_INTEGRITY")
        record = document(raw)
        revision = record["revision"]
        digest = revision["project_context_revision_hash"]
        preimage = {key: value for key, value in revision.items()
                    if key not in {"project_context_revision_hash", "project_context_revision_id"}}
        need(sha(canonical(preimage)) == digest and revision["project_context_revision_id"] == "project-context:sha256:" + digest
             and record["owner_store_identity"] == self._identity() and record["fixture_only"] is self._fixture_only, "DEMO_CONTEXT_ORIGINAL_RECORD_BINDING_CHANGED")
        if capture_binding_diagnostic:
            self._capture_saved_record_binding(raw, record)
        successor = getattr(self.admission, "saved_record_software_successor", None)
        if successor is not None and record["policy_ref"] == successor["saved_literal_policy_ref"]:
            if not capture_binding_diagnostic:
                self._capture_saved_record_binding(raw, record)
            actual = self._saved_record_predicate(record, self._saved_record_binding_diagnostic)
            self.admission.restore_qualification(record["policy_ref"], self.project, saved_record_binding=actual,
                saved_record_content=self._saved_record_binding_diagnostic["original_record_content"])
        elif (capture_binding_diagnostic and getattr(self.admission, "saved_record_binding_transition", None) is not None
                and record["policy_ref"] != self.admission.policy_ref
                and record["policy_ref"] not in self.admission.compatible_saved_record_policy_refs):
            self._restore_with_selected_binding_transition(record)
        else:
            self.admission.restore_qualification(record["policy_ref"], self.project)
        return record

    def restore(self):
        self._saved_record_binding_diagnostic = None
        self._permission("read_demo_project_context")
        with self.mutex:
            row = self.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? ORDER BY rowid DESC LIMIT 1",
                                  (self.scope, KIND)).fetchone()
            record = self._read(row, capture_binding_diagnostic=True)
            self._permission("read_demo_project_context")
        return self._view(record, status="restored") if record else {
            "schema_version": READ_SCHEMA, "status": "pending", "context": None, "context_id": None,
            "context_revision_id": None, "complete": False, "missing_fields": [], "files": [],
            "original_store_persisted": False, "scientific_ready": False, "read_starts_calculation": False,
            "effects": dict(NO_EFFECTS)}

    def _view(self, record, *, status, wrote=False, replay=False):
        revision, context = record["revision"], record["revision"]["project_context"]
        current = revision.get("schema_version") == CONTEXT_SCHEMA
        if current:
            current_scaffold_phase_weeks(context)
        return {"schema_version": READ_SCHEMA, "status": status, "context": copy.deepcopy(context),
            "context_id": "project-context-demo-sha256:" + sha(canonical(context)),
            "context_revision_id": revision["project_context_revision_id"], "revision": copy.deepcopy(revision),
            "complete": current, "new_cost_execution_eligible": current,
            "context_schema_version": revision.get("schema_version"),
            "reason": None if current else "NEW_TWO_PHASE_CONTEXT_REVISION_REQUIRED",
            "historical_context_preserved": not current,
            "missing_fields": [], "files": [], "original_store_persisted": True,
            "fixture_only": self._fixture_only, "accepted_saved_by_original_owner": not self._fixture_only,
            "owner_store_identity": self._identity(), "persistence_qualification_ref": copy.deepcopy(record["policy_ref"]),
            "current_runtime_policy_ref": copy.deepcopy(self.admission.policy_ref),
            "historical_policy_compatibility_used": record["policy_ref"] != self.admission.policy_ref,
            "idempotent_replay": replay, "read_starts_calculation": False, "scientific_ready": False,
            "effects": {**NO_EFFECTS, "Store_written": wrote, "Store_accessed": True}}

    def save(self, raw):
        self._permission("append_demo_project_context")
        cmd = command(raw)
        cmd_raw = canonical(cmd)
        with self.mutex:
            old = self.db.execute("SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?",
                                  (self.scope, OPERATION, cmd["request_id"])).fetchone()
            if old is not None:
                need(old[0] == cmd_raw, "DEMO_CONTEXT_REQUEST_ID_BYTES_CONFLICT")
                link = document(old[1])
                record = self._read(self.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                    (self.scope, KIND, link["revision_id"])).fetchone())
                need(record is not None, "DEMO_CONTEXT_OPERATION_RECORD_MISSING")
                return self._view(record, status="saved", replay=True)
            previous = self.restore()
            need(previous.get("context_revision_id") == cmd["expected_context_revision_id"], "DEMO_CONTEXT_PREDECESSOR_CHANGED")
            scope = self.project["scope"]
            identity = {"mode": scope["mode_id"], "project_id": self.project["project_id"],
                "session_id": scope["mode_session_id"], "context_revision": "context-input:sha256:" + sha(cmd_raw),
                "workflow_path": self.admission.policy["workflow_path"]}
            regional = {**identity, "selection": copy.deepcopy(cmd["regional_price_selection"])}
            with owner_regional_price_context(admission=self.admission, server_identity=identity):
                revision = prepare_project_context_revision(identity=identity, base_context=cmd["context"], regional_price_request=regional)
            revision_id = revision["project_context_revision_id"]
            record = {"schema_version": "mas-original-store-demo-context-record/1.0", "revision": revision,
                "previous_revision_id": cmd["expected_context_revision_id"], "request_id": cmd["request_id"],
                "owner_store_identity": self._identity(), "policy_ref": copy.deepcopy(self.admission.policy_ref), "fixture_only": self._fixture_only}
            record_raw = canonical(record)
            with self.owner._transaction():
                self.admission.permission("append_demo_project_context", self.project)
                self.db.execute("INSERT INTO records(scope,kind,id,payload,state) VALUES(?,?,?,?,?)",
                                (self.scope, KIND, revision_id, record_raw, STATE))
                self.db.execute("INSERT INTO operations(scope,op,key,request,response) VALUES(?,?,?,?,?)",
                    (self.scope, OPERATION, cmd["request_id"], cmd_raw, canonical({"revision_id": revision_id})))
                self.admission.permission("append_demo_project_context", self.project)
            self._same_owner()
            loaded = self._read(self.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                                              (self.scope, KIND, revision_id)).fetchone())
            need(canonical(loaded) == record_raw, "DEMO_CONTEXT_ORIGINAL_STORE_READBACK_CHANGED")
            return self._view(loaded, status="saved", wrote=True)


class _FixtureContextUse:
    def __init__(self, root, project):
        self.root, self.project = root, copy.deepcopy(project)
        self.policy = {"workflow_path": "path_a_quick_feedback"}
        self.policy_ref = {"record_id": "FIXTURE_ONLY_NOT_ROOT_QUALIFICATION", "sha256": "0" * 64}

    def restore_qualification(self, record_policy_ref, project):
        need(record_policy_ref == self.policy_ref, "DEMO_CONTEXT_FIXTURE_POLICY_REF_CHANGED")
        return {"current_runtime_policy_ref": copy.deepcopy(self.policy_ref), "historical_policy_compatibility_used": False}

    def permission(self, operation, project):
        need(self.root.is_dir() and project == self.project and operation in (
            "read_demo_project_context", "append_demo_project_context"), "DEMO_CONTEXT_FIXTURE_SCOPE_CHANGED")
