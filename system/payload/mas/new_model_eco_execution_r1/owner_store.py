"""Immutable current-design ECO observations on the existing original Store.

The old R5 persistence entry's resource borrowing, original identity, mutex and
transaction are reused. Only the A observation grammar changes: it binds native
capture/preparation/original owning result instead of manufacturing a B freeze.
There is no Store constructor, connection, DDL, worker or calculation here.
"""
import copy

from eco_result_persistence_r1.owner_store import LocalProjectECOResultEntry
from eco_result_persistence_r1.contracts import b64, unb64, no_fixture, effects
from .inputs import canonical, document, need, pin

RESULT_KIND = "eco_current_design_original_observation"
RUN_KIND = "eco_current_design_original_input_binding"
OPERATION = "eco_current_design_original_observation_save"
RESULT_STATE = "IMMUTABLE_PARTIAL_CURRENT_DESIGN_ECO_OBSERVATION"
RUN_STATE = "IMMUTABLE_CURRENT_DESIGN_ECO_INPUT_BINDING"


def binding_for(*, wall_unique_id, component_id, capture_pin, preparation_sha256, current_design_result_sha256, policy_ref):
    return {"wall_unique_id": wall_unique_id, "component_id": component_id, "capture_pin": copy.deepcopy(capture_pin),
        "preparation_sha256": preparation_sha256, "current_design_result_sha256": current_design_result_sha256,
        "policy_ref": copy.deepcopy(policy_ref)}


class _CurrentDesignECOResultEntry(LocalProjectECOResultEntry):
    def __init__(self, *, existing_original_entry, admission):
        from .admission import CurrentDesignECOAdmission
        need(type(admission) is CurrentDesignECOAdmission, "CURRENT_DESIGN_ECO_EXACT_STORE_USE_OWNER_REQUIRED")
        admission.replay()
        permission = admission.policy.get("persistence")
        need(type(permission) is dict, "CURRENT_DESIGN_ECO_STORE_OBSERVATION_USE_NOT_BOUND")
        self._initialize(existing_original_entry, fixture_only=False)
        self._admission = admission
        self._permission("read_original_current_design_ECO_observation")

    def _permission(self, operation):
        self._admission.replay()
        value = self._admission.policy.get("persistence")
        need(type(value) is dict and operation in value["allowed_operations"] and
             value["original_store"] == self._admission.current.policy["original_store"], "CURRENT_DESIGN_ECO_STORE_OBSERVATION_USE_NOT_BOUND")
        need(self.project == self._admission.current.project_for_scope(self.project["scope"]) and
             self.project["store"] == value["original_store"]["store"], "CURRENT_DESIGN_ECO_ORIGINAL_STORE_OR_COMPONENT_CHANGED")
        self._same_owner()

    def _read_dto(self, result_raw, record_raw, *, wrote=False, replay=False):
        record = document(record_raw)
        return {"schema_version": "mas-current-design-eco-original-observation-read/0.1-source", "status": "saved", "reason": None,
            "result_id": pin(result_raw)["sha256"], "result_sha256": pin(result_raw)["sha256"], "stored_bytes": len(result_raw),
            "original_result_raw_utf8": result_raw.decode("utf-8"), "saved_record_sha256": pin(record_raw)["sha256"],
            "binding": record["binding"], "owner_store_identity": self._identity(), "fixture_only": False,
            "scientific_ready": False, "scientific_admission_created": False,
            "persistence_qualification_ref": copy.deepcopy(self._admission.delivery["policy_ref"]),
            "idempotent_replay": replay, "effects": effects(record=wrote, run=wrote, operation=wrote,
                read_only=not wrote, store_accessed=True)}

    def _load_current(self, binding):
        key = pin(canonical(binding))["sha256"]
        run = self.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                              (self.scope, RUN_KIND, key)).fetchone()
        if run is None:
            return None
        need(type(run[0]) is bytes and run[1] == RUN_STATE, "CURRENT_DESIGN_ECO_SAVED_INPUT_BINDING_INTEGRITY")
        link = document(run[0])
        need(set(link) == {"result_id", "record_sha256"}, "CURRENT_DESIGN_ECO_SAVED_INPUT_BINDING_INTEGRITY")
        row = self.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                              (self.scope, RESULT_KIND, link["result_id"])).fetchone()
        need(row is not None and type(row[0]) is bytes and row[1] == RESULT_STATE and
             pin(row[0])["sha256"] == link["record_sha256"], "CURRENT_DESIGN_ECO_SAVED_ORIGINAL_RECORD_INTEGRITY")
        record = document(row[0])
        need(set(record) == {"schema_version", "result_id", "binding", "original_result_raw_base64", "originating_command_raw_base64",
             "owner_store_identity", "fixture_only", "scientific_admission_created"} and
             record["schema_version"] == "mas-current-design-eco-original-observation-record/0.1-source" and
             record["fixture_only"] is False and record["scientific_admission_created"] is False and
             record["binding"] == binding and record["owner_store_identity"] == self._identity(),
             "CURRENT_DESIGN_ECO_SAVED_SCOPE_OR_RECORD_CHANGED")
        raw, command_raw = unb64(record["original_result_raw_base64"]), unb64(record["originating_command_raw_base64"])
        result = document(raw)
        no_fixture(result)
        need(record["result_id"] == link["result_id"] == pin(raw)["sha256"], "CURRENT_DESIGN_ECO_SAVED_ORIGINAL_HASH_CHANGED")
        from .owner import validate_command
        command = validate_command(command_raw)
        self._result_binding(result, command, binding)
        operation = self.db.execute("SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?",
                                    (self.scope, OPERATION, command["request_id"])).fetchone()
        need(operation is not None and operation[0] == command_raw and operation[1] == canonical(link),
             "CURRENT_DESIGN_ECO_SAVED_ORIGINAL_OPERATION_INTEGRITY")
        return raw, row[0], command_raw

    def _result_binding(self, result, command, binding):
        from .owner import SCHEMA
        from path_b_start_freeze_r1.inputs import task_bound_project_input, validate_prepared_project_context
        if task_bound_project_input(self._admission.policy):
            # The result names its original publication. Reconciliation may
            # read it after another task changed the live project form or wall.
            # Retain that same publication/preparation, never a current head.
            archive = self._admission.current.archive
            publication = document(archive.read(result["current_design_publication_ref"]))
            prepared_raw = archive.read(publication["prepared_ref"])
            prepared = document(prepared_raw)
            original = copy.deepcopy(prepared)
            preparation_sha256 = original.pop("preparation_sha256")
            need(prepared_raw == canonical(prepared) and pin(canonical(original))["sha256"] == preparation_sha256 and
                 preparation_sha256 == binding["preparation_sha256"] and
                 publication.get("schema_version") == "mas-current-design-component-publication/0.1-source" and
                 publication.get("fixture_only") is False and
                 publication["component_id"] == binding["component_id"] and
                 publication["wall_unique_id"] == binding["wall_unique_id"] and
                 publication["policy_sha256"] == self._admission.current.delivery["policy_ref"]["sha256"] and
                 {key: publication["capture_ref"][key] for key in ("bytes", "sha256")} == binding["capture_pin"] and
                 publication["owner_ref"]["sha256"] == binding["current_design_result_sha256"] and
                 prepared["fixture_only"] is False and prepared["owner_scope"] == self.project["scope"] and
                 prepared["native_binding"]["wall"]["unique_id"] == binding["wall_unique_id"] and
                 prepared["base_binding"] == self._admission.policy["common_base_binding"] and
                 validate_prepared_project_context(prepared, self._admission.policy,
                     reason="CURRENT_DESIGN_ECO_SAVED_TASK_CONTEXT_CHANGED"),
                 "CURRENT_DESIGN_ECO_SAVED_TASK_CONTEXT_CHANGED")
            context = {"context": prepared["project_context"], "context_id": prepared["project_context_id"]}
        else:
            context = document(self._admission.read(self._admission.policy["project_context_ref"]))
        need(result.get("schema_version") == SCHEMA and result.get("fixture_only") is False and
             result.get("scientific_ready") is False and result.get("request_id") == command["request_id"] and
             result.get("owning_use", {}).get("policy_ref") == self._admission.delivery["policy_ref"] and
             result.get("owner_scope") == self.project["scope"] and
             result.get("project_context") == context["context"] and result.get("project_context_id") == context["context_id"] and
             result.get("base_binding") == self._admission.policy["common_base_binding"] and
             all(result.get(key) == binding[key] for key in ("wall_unique_id", "component_id", "capture_pin", "preparation_sha256", "current_design_result_sha256")) and
             command["wall_unique_id"] == binding["wall_unique_id"] and
             command["expected_preparation_sha256"] == binding["preparation_sha256"] and
             command["expected_current_design_result_sha256"] == binding["current_design_result_sha256"] and
             binding["component_id"] == self.project["scope"]["component_id"] and
             binding["policy_ref"] == self._admission.delivery["policy_ref"], "CURRENT_DESIGN_ECO_SAVED_NATIVE_OWNER_BINDING_CHANGED")

    def restore_original(self, *, binding):
        """Original owner SELECT-only; HTTP threads read its published cache."""
        self._permission("read_original_current_design_ECO_observation")
        with self.mutex:
            self._same_owner()
            loaded = self._load_current(binding)
            self._admission.replay()
            self._same_owner()
        if loaded is None:
            return None
        return {"result": document(loaded[0]), "original_result_raw": loaded[0], "command_raw": loaded[2],
                "persistence": self._read_dto(loaded[0], loaded[1], replay=True)}

    def append_original(self, *, command, result_raw, binding):
        """Three existing-table inserts, or an exact immutable zero-write replay."""
        self._permission("append_original_current_design_ECO_observation")
        from .owner import validate_command
        command = validate_command(command)
        command_raw = canonical(command)
        result = document(result_raw)
        no_fixture(result)
        self._result_binding(result, command, binding)
        result_id, key = pin(result_raw)["sha256"], pin(canonical(binding))["sha256"]
        record = {"schema_version": "mas-current-design-eco-original-observation-record/0.1-source", "result_id": result_id,
            "binding": copy.deepcopy(binding), "original_result_raw_base64": b64(result_raw), "originating_command_raw_base64": b64(command_raw),
            "owner_store_identity": self._identity(), "fixture_only": False, "scientific_admission_created": False}
        record_raw = canonical(record)
        link = {"result_id": result_id, "record_sha256": pin(record_raw)["sha256"]}
        with self.mutex:
            self._same_owner()
            old_op = self.db.execute("SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?",
                                     (self.scope, OPERATION, command["request_id"])).fetchone()
            if old_op is not None:
                need(old_op[0] == command_raw and old_op[1] == canonical(link), "CURRENT_DESIGN_ECO_STORE_REQUEST_BYTES_CONFLICT")
                loaded = self._load_current(binding)
                need(loaded is not None and loaded[0] == result_raw, "CURRENT_DESIGN_ECO_IMMUTABLE_RESULT_CONFLICT")
                self._admission.replay()
                return self._read_dto(loaded[0], loaded[1], replay=True)
            from eco_cost_execution_r7.adapter import nonadditive_boundary
            eco = result.get("eco") or {}
            need(eco.get("cost_aggregation") == nonadditive_boundary()
                 and eco.get("ECO_value") is None and eco.get("ECO_NPV_value") is None
                 and eco.get("ECO_calculated") is False,
                 "CURRENT_DESIGN_ECO_NEW_RESULT_NONADDITIVE_BOUNDARY_REQUIRED")
            need(self._load_current(binding) is None, "CURRENT_DESIGN_ECO_IMMUTABLE_CURRENT_INPUT_RESULT_CONFLICT")
            with self.owner._transaction():
                self._admission.replay()
                self.db.execute("INSERT INTO records(scope,kind,id,payload,state) VALUES(?,?,?,?,?)",
                    (self.scope, RESULT_KIND, result_id, record_raw, RESULT_STATE))
                self.db.execute("INSERT INTO records(scope,kind,id,payload,state) VALUES(?,?,?,?,?)",
                    (self.scope, RUN_KIND, key, canonical(link), RUN_STATE))
                self.db.execute("INSERT INTO operations(scope,op,key,request,response) VALUES(?,?,?,?,?)",
                    (self.scope, OPERATION, command["request_id"], command_raw, canonical(link)))
                self._admission.replay()
            loaded = self._load_current(binding)
            need(loaded is not None and loaded[0] == result_raw, "CURRENT_DESIGN_ECO_ORIGINAL_STORE_READBACK_MISMATCH")
            self._same_owner()
        return self._read_dto(loaded[0], loaded[1], wrote=True)
