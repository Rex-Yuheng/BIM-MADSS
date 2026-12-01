"""LCC records on the already-open Original Store, records and operations.

There is no constructor, connection, DDL, replacement transaction or recovery
probe here. The same journal guards identity and the same broker owns writes.
"""
from __future__ import annotations
import copy
import hashlib
import threading

from .admission import need
from .journal import OriginalStoreOptimizationJournal, canonical, digest, _document

KIND="material_pipeline_lcc_v1"
OP="material_pipeline_lcc_v1_operation"
STATE="IMMUTABLE_LCC_ORIGINAL_OWNER_RECORD"
RUNTIME_INPUTS="mas-lcc-original-owner-runtime-inputs/1.0"
RUNTIME_INPUTS_V2="mas-lcc-original-owner-runtime-inputs/2.0"


class OriginalStoreLCCOperations:
    def __init__(self, *, controller, journal):
        from .lcc_owner_r1 import LifecycleCostOwner
        from .user_data_packages_r1 import _VerifiedOriginalOwnerSessionJournal
        need(type(controller) is LifecycleCostOwner and type(journal) in (
            OriginalStoreOptimizationJournal,_VerifiedOriginalOwnerSessionJournal),
            "LCC_GENUINE_EXISTING_ORIGINAL_JOURNAL_REQUIRED")
        self.controller,self.journal=controller,journal
        self._guard("read_project_events")

    def _guard(self, action):
        self.journal._guard()
        self.controller.authorize(action,self.journal)

    def _load(self, record_id):
        row=self.journal.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
            (self.journal._scope,KIND,record_id)).fetchone()
        if row is None:return None
        raw,state=row
        need(type(raw) is bytes and state==STATE,"LCC_SAVED_RECORD_INTEGRITY_REQUIRED")
        value=_document(raw)
        need(record_id=="mas-lcc-record:sha256:"+hashlib.sha256(raw).hexdigest()
             and value.get("schema_version")=="mas-lcc-original-owner-record/1.0"
             and value.get("owner_scope")==self.journal.entry.project["scope"]
             and value.get("fixture_only") is self.journal.fixture_only,
             "LCC_SAVED_RECORD_OWNER_OR_BYTES_CHANGED")
        return {"record_id":record_id,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"record":value}

    def read_operation(self, request_id, *, command=None, intent=False):
        self._guard("recover_lcc_operation")
        journal=self.journal
        with journal.mutex:
            journal._authorize("read_material_intake_operation")
            row=journal._operation(OP+"_intent" if intent else OP,request_id)
            if row is None:return None
            original,link=row
            if command is not None:need(original==canonical(command),"LCC_OPERATION_IDEMPOTENCY_CONFLICT")
            need(type(original) is bytes,"LCC_ORIGINAL_COMMAND_BYTES_REQUIRED")
            request=_document(original);link=_document(link)
            value=self._load(link["record_id"])
            need(value is not None and value["sha256"]==link["record_sha256"],"LCC_ORIGINAL_OPERATION_RESULT_MISSING")
            self._guard("recover_lcc_operation")
            return {**value,"original_command":request}

    def read_record(self,ref):
        self._guard("read_project_events")
        need(type(ref) is dict and set(ref)=={"record_id","sha256"},"LCC_EXACT_ORIGINAL_RECORD_REF_REQUIRED")
        with self.journal.mutex:
            self.journal._authorize("read_material_intake_operation")
            value=self._load(ref["record_id"])
            need(value is not None and value["sha256"]==ref["sha256"],"LCC_ORIGINAL_RECORD_REF_CHANGED")
            return value

    def read_runtime_inputs(self, ref, *, command):
        """Resolve only an exact event record admitted by this original Owner.

        A client supplies neither this document nor a Store/file path. Old
        event records have no capsule and retain their historical read path.
        """
        value=self.read_record(ref)
        record=value["record"]
        need(record["record_type"]=="events","LCC_RUNTIME_INPUTS_ORIGINAL_EVENT_RECORD_REQUIRED")
        inputs=record["input_binding"].get("runtime_inputs")
        if inputs is None:return None
        from standard_sensitivity_r1.contracts import RELATIVE_METHOD
        from standard_sensitivity_r1.relative import CLOCK,validate_relative_events
        fields={"schema_version","mode_id","workflow_path","owner_scope","freeze_ref","instance_refs",
                "study_clock","method_id","method_qualification_ref","project_context"}
        version=inputs.get("schema_version") if type(inputs) is dict else None
        need(type(inputs) is dict and version in (RUNTIME_INPUTS,RUNTIME_INPUTS_V2)
             and set(inputs)==fields|({"project_join"} if version==RUNTIME_INPUTS_V2 else set())
             and inputs["mode_id"]=="material_mode"
             and inputs["workflow_path"]=="path_b" and inputs["method_id"]==RELATIVE_METHOD,
             "LCC_RUNTIME_INPUTS_CLOSED_VERSION_AND_METHOD_REQUIRED")
        need(inputs["owner_scope"]==self.journal.entry.project["scope"]
             and inputs["freeze_ref"]==command["freeze_ref"]
             and inputs["instance_refs"]==command["instance_refs"]
             and command.get("mode_id")=="material_mode" and command.get("workflow_path")=="path_b"
             and record["input_binding"]["freeze_ref"]==command["freeze_ref"],
             "LCC_RUNTIME_INPUTS_EXACT_ORIGINAL_MODE_SESSION_FREEZE_INSTANCES_REQUIRED")
        validate_relative_events(record["payload"]["event_set"],user_input=True)
        need(inputs["study_clock"]==CLOCK,"LCC_RUNTIME_INPUTS_SAVED_RELATIVE_CLOCK_CHANGED")
        cap=self.controller._cap()
        method=self.controller._primary_method(cap)
        need(method["method_id"]==inputs["method_id"]
             and method["method_use_ref"]==inputs["method_qualification_ref"],
             "LCC_RUNTIME_INPUTS_CURRENT_STATIC_METHOD_QUALIFICATION_CHANGED")
        # Context persistence records planning facts, not monetary eligibility.
        # The immutable event record retains the exact detached readback.
        context=inputs["project_context"]
        need(type(context) is dict and context.get("status") in ("saved_original_owner_context","unavailable"),
             "LCC_RUNTIME_INPUTS_ORIGINAL_CONTEXT_STATE_REQUIRED")
        if version==RUNTIME_INPUTS_V2:
            join=inputs["project_join"]
            need(type(join) is dict and set(join)=={"schema_version","context_freeze_binding","event_set_sha256",
                 "project_evidence","project_qualification","monetary_scope"}
                 and join["schema_version"]=="mas-lcc-owner-project-join/1.0"
                 and join["event_set_sha256"]==digest(record["payload"]["event_set"]),
                 "LCC_SAVED_PROJECT_JOIN_EVENT_BYTES_CHANGED")
            expected_context={"project_context_id":"project-context-demo-sha256:"+digest(context["revision"]["project_context"]),
                "freeze_ref":command["freeze_ref"],"instance_refs":command["instance_refs"]}
            need(join["context_freeze_binding"]==expected_context,
                 "LCC_SAVED_PROJECT_JOIN_CONTEXT_CHANGED")
            data,qualified=join["project_evidence"],join["project_qualification"]
            need(type(data) is dict and type(qualified) is dict
                 and data.get("freeze_ref")==qualified.get("freeze_ref")==command["freeze_ref"]
                 and data.get("instance_refs")==command["instance_refs"]
                 and data.get("context_freeze_binding")==qualified.get("context_freeze_binding")==join["context_freeze_binding"]
                 and qualified.get("data_sha256")==digest(data)
                 and qualified.get("event_set_sha256")==join["event_set_sha256"]
                 and qualified.get("decision")=="accepted_exact_frozen_project_measurement"
                 and qualified.get("issuer")=="original_MAS_project_owner"
                 and type(cap.get("primary_maintenance",{}).get("monetary_scope")) is dict
                 and qualified.get("static_method_selector")==cap["primary_maintenance"]["monetary_scope"],
                 "LCC_SAVED_ORIGINAL_OWNER_PROJECT_JOIN_CHANGED")
            if data.get("project_accounting") is not None:
                need(qualified.get("project_accounting_decision")=="accepted_exact_new_context_frozen_project_accounting_assumption"
                     and qualified.get("project_accounting_policy_ref")==cap["primary_maintenance"].get("project_accounting_policy_ref")
                     and data["project_accounting"].get("context_freeze_binding")==expected_context,
                     "LCC_SAVED_PROJECT_ACCOUNTING_POLICY_CHANGED")
        return {**copy.deepcopy(inputs),"record_ref":copy.deepcopy(ref),
            **({"record_bytes":value["bytes"]} if version==RUNTIME_INPUTS_V2 else {})}

    def unsettled_for_binding(self,input_binding):
        """Only this namespace/session's saved original execution intents."""
        self._guard("recover_lcc_operation")
        # An evaluator upgrade never grants a retry of an unknown operation.
        business={key:value for key,value in input_binding.items() if key!="implementation_refs"}
        with self.journal.mutex:
            self.journal._authorize("read_material_intake_operation")
            rows=self.journal.db.execute("SELECT key,request FROM operations WHERE scope=? AND op=?",
                (self.journal._scope,OP+"_intent")).fetchall()
            for request_id,raw in rows:
                command=_document(raw);intent=self.read_operation(request_id,command=command,intent=True)
                original={key:value for key,value in intent["record"]["input_binding"].items() if key!="implementation_refs"}
                if original==business and self.read_operation(request_id,command=command) is None:
                    return request_id
        return None

    def persist(self, *, command, record_type, input_binding, payload, expected_revision=None):
        action="save_project_events" if record_type=="events" else "execute_lcc"
        self._guard(action)
        need(self.controller.service.shared_broker._writer_thread==threading.get_ident(),
             "LCC_EXISTING_SHARED_SINGLE_WRITER_REQUIRED")
        journal=self.journal
        with journal.mutex:
            need(record_type in ("events","intent","result","failure"),"LCC_CLOSED_ORIGINAL_RECORD_TYPE_REQUIRED")
            prior=self.read_operation(command["request_id"],command=command,intent=record_type=="intent")
            if prior is not None:return {**prior,"idempotent_replay":True}
            if record_type=="events":
                rows=self.records("events")
                heads=[row for row in rows if row["record"]["input_binding"]["freeze_token"]==input_binding["freeze_token"]]
                current=None if not heads else heads[-1]["record"]["payload"]["event_revision_token"]
                need(current==expected_revision,"LCC_EVENT_REVISION_PREDECESSOR_CHANGED")
            if record_type in ("result","failure"):
                intent=self.read_operation(command["request_id"],command=command,intent=True)
                need(intent is not None and intent["record"]["input_binding"]==input_binding,
                     "LCC_ORIGINAL_EXECUTION_INTENT_AND_FINAL_OPERANDS_MUST_MATCH")
            record={"schema_version":"mas-lcc-original-owner-record/1.0","record_type":record_type,
                "owner_scope":copy.deepcopy(journal.entry.project["scope"]),
                "owning_use_ref":copy.deepcopy(self.controller.capability_ref()),
                "input_binding":copy.deepcopy(input_binding),"payload":copy.deepcopy(payload),
                "fixture_only":journal.fixture_only}
            raw=canonical(record);record_id="mas-lcc-record:sha256:"+hashlib.sha256(raw).hexdigest()
            # Reusing identical immutable result bytes is allowed. A new
            # request still receives its own original operations link.
            existing=self._load(record_id)
            if existing is not None:need(canonical(existing["record"])==raw,"LCC_IMMUTABLE_RECORD_CONFLICT")
            # The original Entry guard requires an idle connection; authorize
            # under the same mutex before the owned transaction begins.
            journal._authorize("commit_material_intake_operation");self._guard(action)
            with journal._transaction(journal.owner):
                if existing is None:journal._insert(KIND,record_id,raw,STATE)
                journal.db.execute("INSERT INTO operations(scope,op,key,request,response) VALUES(?,?,?,?,?)",
                    (journal._scope,OP+"_intent" if record_type=="intent" else OP,command["request_id"],canonical(command),canonical({
                        "record_id":record_id,"record_sha256":hashlib.sha256(raw).hexdigest()})))
                # Replay current protected policy before COMMIT without the
                # idle-only Entry guard inside this original owned transaction.
                journal.authority.replay()
            saved=self.read_operation(command["request_id"],command=command,intent=record_type=="intent")
            need(saved is not None and canonical(saved["record"])==raw,"LCC_ORIGINAL_STORE_INDEPENDENT_READBACK_REQUIRED")
            return {**saved,"idempotent_replay":False}

    def records(self, record_type):
        self._guard("read_project_events" if record_type=="events" else "read_lcc_result")
        journal=self.journal
        with journal.mutex:
            journal._authorize("read_material_intake_operation")
            rows=journal.db.execute("SELECT id FROM records WHERE scope=? AND kind=? ORDER BY rowid",
                (journal._scope,KIND)).fetchall()
            values=[self._load(row[0]) for row in rows]
            return [value for value in values if value["record"]["record_type"]==record_type]
