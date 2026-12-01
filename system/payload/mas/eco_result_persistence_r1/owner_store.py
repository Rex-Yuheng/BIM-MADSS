"""Immutable ECO observations using the genuine, already-open owner resources.

No constructor, connection, DDL, worker or cost calculation is present here.
Production writes and reads run on the original owner's main thread. Root
qualification is resolved internally at fixed paths, never supplied by callers.
"""
from __future__ import annotations

import threading

from path_b_start_freeze_r1.owner_store import LocalProjectPathBFreezeEntry
from .contracts import (RECORD_SCHEMA, READ_SCHEMA, SAVE_OPERATION, READ_OPERATION,
    b64, canonical, command, digest, document, effects, need, pin, result_identity, sha, unb64)

RESULT_KIND = "eco_original_observation"
RUN_KIND = "eco_original_observation_run_binding"
RESULT_STATE = "IMMUTABLE_PARTIAL_ECO_OBSERVATION"
RUN_STATE = "IMMUTABLE_ECO_RUN_RESULT_BINDING"
STORE_OPERATION = "eco_original_observation_save"


class LocalProjectECOResultEntry:
    def __init__(self, *, existing_original_entry, admission=None):
        self._initialize(existing_original_entry, fixture_only=False)
        self._admission = admission
        if admission is not None:
            from .admission import PersistenceAdmission
            need(type(admission) is PersistenceAdmission, "ECO_PERSISTENCE_FIXED_ADMISSION_CLASS_REQUIRED")
            admission.replay()

    @classmethod
    def _source_fixture(cls, *, existing_original_entry, fixture_root):
        """Called only by the repository-external public fixture harness."""
        result = object.__new__(cls)
        result._initialize(existing_original_entry, fixture_only=True)
        result._fixture_root = fixture_root
        return result

    def _initialize(self, entry, *, fixture_only):
        need(threading.current_thread() is threading.main_thread(),
             "ECO_PERSISTENCE_ORIGINAL_OWNER_MAIN_THREAD_REQUIRED")
        self.freeze = (LocalProjectPathBFreezeEntry._fixture(existing_original_entry=entry)
                       if fixture_only else LocalProjectPathBFreezeEntry(existing_original_entry=entry))
        self.entry, self.owner = entry, self.freeze.owner
        self.db, self.mutex, self.lock = self.freeze.db, self.freeze.mutex, self.freeze.lock
        self.scope, self.project = self.freeze.scope, self.freeze.project
        self.project_scope_raw = self.freeze.project_scope_raw
        self._fixture_only = fixture_only
        self._main_thread = threading.get_ident()

    def _same_owner(self):
        need(threading.current_thread() is threading.main_thread() and threading.get_ident() == self._main_thread,
             "ECO_PERSISTENCE_ORIGINAL_OWNER_MAIN_THREAD_REQUIRED")
        self.freeze._same_original_store()
        need(self.entry is self.freeze.entry and self.owner is self.freeze.owner and
             self.db is self.freeze.db and self.mutex is self.freeze.mutex and self.lock is self.freeze.lock,
             "ECO_PERSISTENCE_ORIGINAL_RESOURCES_CHANGED")

    def _identity(self):
        return {"project_id": self.project["project_id"], "owner_scope": self.project["scope"],
                "project_scope_sha256": sha(self.project_scope_raw),
                "database_path": self.project["store"]["database_path"],
                "device": self.project["store"]["device"], "inode": self.project["store"]["inode"]}

    def _unavailable(self, reason, *, freeze_id=None, result_id=None, not_saved=False):
        return {"schema_version": READ_SCHEMA, "status": "not_saved" if not_saved else "unavailable",
                "reason": reason, "freeze_id": freeze_id, "project_context_id": None,
                "result_id": result_id, "result_sha256": result_id, "stored_bytes": None,
                "original_result_raw_utf8": None, "fixture_only": self._fixture_only,
                "scientific_ready": False, "accepted_saved_by_original_owner": False,
                "owner_store_identity": self._identity(), "persistence_qualification_ref": None,
                "effects": effects(store_accessed=not_saved)}

    def _operation(self, key):
        return self.db.execute("SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?",
                               (self.scope, STORE_OPERATION, key)).fetchone()

    @staticmethod
    def _run_key(record):
        return sha(canonical({key: record[key] for key in ("freeze_id", "project_context_id", "run_id")}))

    @staticmethod
    def _response(command_raw, record_raw):
        cmd, record = command(command_raw), document(record_raw)
        return {"request_id": cmd["request_id"], "request_sha256": sha(command_raw),
                "result_id": record["result_id"], "result_sha256": record["result_id"],
                "record_sha256": sha(record_raw), "freeze_id": record["freeze_id"],
                "project_context_id": record["project_context_id"]}

    def _parse_record(self, raw, result_id):
        record = document(raw)
        need(type(record) is dict and set(record) == {"schema_version", "result_id", "freeze_id",
             "saved_freeze_record_sha256", "project_context_id", "run_id", "observed_at", "result_status",
             "claim_ceiling", "project_context_raw_base64", "original_result_raw_base64", "source_refs",
             "owner_store_identity", "persistence_qualification_ref", "root_registration_ref",
             "originating_command_raw_base64", "fixture_only", "scientific_admission_created"} and
             record["schema_version"] == RECORD_SCHEMA and record["fixture_only"] is self._fixture_only and
             record["scientific_admission_created"] is False,
             "ECO_PERSISTENCE_SAVED_RECORD_INTEGRITY")
        result_raw = unb64(record["original_result_raw_base64"])
        context_raw = unb64(record["project_context_raw_base64"])
        identity = result_identity(result_raw, context_raw, fixture_only=self._fixture_only)
        need(result_id == record["result_id"] == sha(result_raw) and
             all(record[key] == identity[key] for key in ("run_id", "observed_at", "project_context_id", "result_status", "claim_ceiling")) and
             record["owner_store_identity"] == self._identity(), "ECO_PERSISTENCE_SAVED_IDENTITY_MISMATCH")
        frozen_raw = self.freeze._load_freeze(digest(record["freeze_id"]))
        need(sha(frozen_raw) == record["saved_freeze_record_sha256"], "ECO_PERSISTENCE_SAVED_FREEZE_MISMATCH")
        cmd_raw = unb64(record["originating_command_raw_base64"])
        cmd = command(cmd_raw)
        need(cmd["expected_freeze_id"] == record["freeze_id"] and cmd["expected_result_sha256"] == result_id,
             "ECO_PERSISTENCE_SAVED_COMMAND_MISMATCH")
        return record, result_raw, context_raw, cmd_raw

    def _load(self, result_id):
        row = self.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                              (self.scope, RESULT_KIND, result_id)).fetchone()
        if row is None:
            return None
        need(type(row[0]) is bytes and row[1] == RESULT_STATE, "ECO_PERSISTENCE_SAVED_RECORD_INTEGRITY")
        record, result_raw, context_raw, cmd_raw = self._parse_record(row[0], result_id)
        operation = self._operation(command(cmd_raw)["request_id"])
        need(operation is not None and operation[0] == cmd_raw and
             operation[1] == canonical(self._response(cmd_raw, row[0])),
             "ECO_PERSISTENCE_ORIGINAL_OPERATION_INTEGRITY")
        run_row = self.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                                  (self.scope, RUN_KIND, self._run_key(record))).fetchone()
        need(run_row is not None and run_row[0] == canonical({"result_id": result_id, "record_sha256": sha(row[0])}) and
             run_row[1] == RUN_STATE, "ECO_PERSISTENCE_RUN_BINDING_INTEGRITY")
        return row[0], record, result_raw, context_raw

    def _readback(self, loaded, *, replay=False, record=False, run=False, operation=False):
        record_raw, value, result_raw, context_raw = loaded
        return {"schema_version": READ_SCHEMA, "status": "saved", "reason": None,
                "freeze_id": value["freeze_id"], "project_context_id": value["project_context_id"],
                "run_id": value["run_id"], "observed_at": value["observed_at"],
                "result_id": value["result_id"], "result_sha256": value["result_id"],
                "stored_bytes": len(result_raw), "saved_record_sha256": sha(record_raw),
                "original_result_raw_utf8": result_raw.decode("utf-8"),
                "project_context_raw_utf8": context_raw.decode("utf-8"),
                "original_status": value["result_status"], "claim_ceiling": value["claim_ceiling"],
                "fixture_only": self._fixture_only, "scientific_ready": False,
                "accepted_saved_by_original_owner": not self._fixture_only,
                "idempotent_replay": replay, "owner_store_identity": value["owner_store_identity"],
                "persistence_qualification_ref": value["persistence_qualification_ref"],
                "root_registration_ref": value["root_registration_ref"], "source_refs": value["source_refs"],
                "current_scientific_use_qualified": False,
                "effects": effects(record=record, run=run, operation=operation, store_accessed=True,
                                   read_only=not (record or run or operation))}

    def _save(self, command_raw, qualification):
        cmd = command(command_raw)
        qualification.replay()
        result_raw, context_raw = qualification.result_raw, qualification.context_raw
        identity = result_identity(result_raw, context_raw, fixture_only=self._fixture_only)
        need(sha(result_raw) == cmd["expected_result_sha256"], "ECO_PERSISTENCE_EXPECTED_RESULT_HASH_MISMATCH")
        with self.mutex:
            self._same_owner()
            frozen_raw = self.freeze._load_freeze(cmd["expected_freeze_id"])
            qualification.validate(self, cmd, identity, frozen_raw)
            old = self._operation(cmd["request_id"])
            if old is not None:
                need(old[0] == command_raw, "ECO_PERSISTENCE_IDEMPOTENCY_CONFLICT")
                loaded = self._load(cmd["expected_result_sha256"])
                need(loaded is not None and old[1] == canonical(self._response(command_raw, loaded[0])),
                     "ECO_PERSISTENCE_ORIGINAL_OPERATION_INTEGRITY")
                need(loaded[2] == result_raw and loaded[3] == context_raw,
                     "ECO_PERSISTENCE_IMMUTABLE_RESULT_CONFLICT")
                qualification.validate_restored(self, loaded[1], loaded[2], loaded[3])
                qualification.replay()
                self._same_owner()
                return self._readback(loaded, replay=True)
            candidate = {"schema_version": RECORD_SCHEMA, "result_id": sha(result_raw),
                "freeze_id": cmd["expected_freeze_id"], "saved_freeze_record_sha256": sha(frozen_raw),
                **{key: identity[key] for key in ("run_id", "observed_at", "project_context_id", "result_status", "claim_ceiling")},
                "project_context_raw_base64": b64(context_raw), "original_result_raw_base64": b64(result_raw),
                "source_refs": qualification.source_refs, "owner_store_identity": self._identity(),
                "persistence_qualification_ref": qualification.admission_ref,
                "root_registration_ref": qualification.root_registration_ref,
                "originating_command_raw_base64": b64(command_raw), "fixture_only": self._fixture_only,
                "scientific_admission_created": False}
            candidate_raw = canonical(candidate)
            created = False
            with self.owner._transaction():
                qualification.replay()
                run = self.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                                      (self.scope, RUN_KIND, self._run_key(candidate))).fetchone()
                existing = self._load(candidate["result_id"])
                if existing is None:
                    need(run is None, "ECO_PERSISTENCE_IMMUTABLE_RUN_RESULT_CONFLICT")
                    self.db.execute("INSERT INTO records(scope,kind,id,payload,state) VALUES(?,?,?,?,?)",
                        (self.scope, RESULT_KIND, candidate["result_id"], candidate_raw, RESULT_STATE))
                    self.db.execute("INSERT INTO records(scope,kind,id,payload,state) VALUES(?,?,?,?,?)",
                        (self.scope, RUN_KIND, self._run_key(candidate), canonical({"result_id": candidate["result_id"],
                          "record_sha256": sha(candidate_raw)}), RUN_STATE))
                    saved_raw, created = candidate_raw, True
                else:
                    saved_raw = existing[0]
                    saved = dict(existing[1]); proposed = dict(candidate)
                    saved.pop("originating_command_raw_base64"); proposed.pop("originating_command_raw_base64")
                    if saved != proposed and not self._fixture_only:
                        qualification.validate_existing_record(self, existing[1], candidate, result_raw, context_raw)
                    else:
                        need(saved == proposed, "ECO_PERSISTENCE_IMMUTABLE_RESULT_CONFLICT")
                self.db.execute("INSERT INTO operations(scope,op,key,request,response) VALUES(?,?,?,?,?)",
                    (self.scope, STORE_OPERATION, cmd["request_id"], command_raw,
                     canonical(self._response(command_raw, saved_raw))))
                qualification.replay()
            self._same_owner()
            loaded = self._load(candidate["result_id"])
            qualification.replay()
            self._same_owner()
            return self._readback(loaded, record=created, run=created, operation=True)

    def save_original_result(self, *, command_raw):
        """Identity-only production command, invoked by original owner main loop."""
        need(not self._fixture_only, "ECO_PERSISTENCE_USE_EXPLICIT_FIXTURE_API")
        cmd = command(command_raw)
        with self.mutex:
            self._same_owner()
        from .admission import RootPersistenceQualification, PersistenceNotBound
        try:
            with RootPersistenceQualification(self, cmd, operation=SAVE_OPERATION, admission=self._admission) as qualified:
                return self._save(command_raw, qualified)
        except PersistenceNotBound as error:
            return self._unavailable(str(error), freeze_id=cmd["expected_freeze_id"], result_id=cmd["expected_result_sha256"])

    def read_original_result(self, *, result_id, expected_freeze_id):
        """SELECT-only recovery; the original HTTP source file is not reread."""
        digest(result_id); digest(expected_freeze_id)
        need(not self._fixture_only, "ECO_PERSISTENCE_USE_EXPLICIT_FIXTURE_API")
        from .admission import RootPersistenceQualification, PersistenceNotBound
        cmd = {"request_id": "read-original-eco:" + result_id,
               "expected_result_sha256": result_id, "expected_freeze_id": expected_freeze_id}
        try:
            with RootPersistenceQualification(self, cmd, operation=READ_OPERATION, admission=self._admission) as qualified:
                return self._read(result_id, expected_freeze_id, qualified)
        except PersistenceNotBound as error:
            return self._unavailable(str(error), freeze_id=expected_freeze_id, result_id=result_id)

    def _read(self, result_id, expected_freeze_id, qualification):
        with self.mutex:
            self._same_owner()
            qualification.replay()
            loaded = self._load(result_id)
            if loaded is None:
                return self._unavailable("ECO_ORIGINAL_RESULT_NOT_SAVED", freeze_id=expected_freeze_id,
                                         result_id=result_id, not_saved=True)
            need(loaded[1]["freeze_id"] == expected_freeze_id, "ECO_PERSISTENCE_EXPECTED_FREEZE_MISMATCH")
            qualification.validate_restored(self, loaded[1], loaded[2], loaded[3])
            qualification.replay()
            self._same_owner()
            return self._readback(loaded)
