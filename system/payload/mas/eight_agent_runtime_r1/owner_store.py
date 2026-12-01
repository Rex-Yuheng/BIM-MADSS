"""Append-only agent runs on the already-open original Owner connection.

This module opens no connection and creates no table. Production construction
requires the exact owning admission class, its object capability and the genuine
existing baseline entry. Persistence permission is not scientific qualification.
The serial Owner thread retains every original resource and transaction.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import sqlite3
import sys
import threading

from .contracts import (ContractViolation, EVENT_SCHEMA, RUN_STATUSES, STATE_SCHEMA,
    canonical_json, hash_required, json_clone, text_required, validate_command,
    validate_revision_projection)
from .roles import ROLE_IDS


RUN_KIND = "eight_agent_runtime_r1_run_binding"
REVISION_KIND = "eight_agent_runtime_r1_run_revision"
EVENT_KIND = "eight_agent_runtime_r1_run_event"
CREATE_OPERATION = "eight_agent_runtime_r1_create"
UPDATE_OPERATION = "eight_agent_runtime_r1_append"
RUN_RECORD_SCHEMA = "mas-agent-run-owner-binding/1.0"
REVISION_SCHEMA = "mas-agent-run-owner-revision/1.0"
EVENT_RECORD_SCHEMA = "mas-agent-run-owner-event/1.0"
RUN_RECORD_STATE = "IMMUTABLE_AGENT_RUN_BINDING"
REVISION_STATE = "IMMUTABLE_AGENT_RUN_REVISION"
EVENT_STATE = "IMMUTABLE_AGENT_RUN_EVENT"
ACTIVE_STATUSES = frozenset({"pending", "running", "waiting"})
CONTEXT_FIELDS = frozenset({"context_id", "context_ref", "context_sha256",
    "assessment_context_id", "assessment_context_ref", "assessment_context_sha256",
    "project_context_id", "project_context_ref", "input_sha256", "freeze_id",
    "freeze_ref", "mode_id", "workflow_path", "instance_refs"})


class OwnerStoreError(ContractViolation):
    """Typed persistence refusal, without repairing authority or saved history."""


def _need(condition, code):
    if not condition:
        raise OwnerStoreError(code)


def _canonical(value):
    try:
        return canonical_json(value).encode("utf-8")
    except UnicodeError as error:
        raise OwnerStoreError("EIGHT_AGENT_UTF8_JSON_REQUIRED") from error


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _document(raw, *, canonical=False):
    _need(type(raw) is bytes and bool(raw), "EIGHT_AGENT_SAVED_JSON_BYTES_REQUIRED")

    def pairs(items):
        result = {}
        for key, value in items:
            _need(key not in result, "EIGHT_AGENT_DUPLICATE_JSON_KEY")
            result[key] = value
        return result

    def invalid(_):
        raise OwnerStoreError("EIGHT_AGENT_NONFINITE_JSON_NUMBER")

    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise OwnerStoreError("EIGHT_AGENT_SAVED_JSON_INVALID") from error
    encoded = _canonical(value)
    _need(not canonical or encoded == raw, "EIGHT_AGENT_SAVED_CANONICAL_BYTES_CHANGED")
    return value


def _pin(value):
    _need(type(value) is dict and set(value) == {"relative_path", "bytes", "sha256"},
          "EIGHT_AGENT_EXACT_OWNER_REFERENCE_REQUIRED")
    path = value["relative_path"]
    _need(type(path) is str and bool(path) and "\\" not in path and
          not path.startswith("/") and ":" not in path and
          all(part not in {"", ".", ".."} for part in path.split("/")),
          "EIGHT_AGENT_OWNER_RELATIVE_REFERENCE_REQUIRED")
    _need(type(value["bytes"]) is int and value["bytes"] > 0,
          "EIGHT_AGENT_OWNER_REFERENCE_BYTE_COUNT_REQUIRED")
    hash_required(value["sha256"], "EIGHT_AGENT_OWNER_REFERENCE_HASH_REQUIRED")


def _no_fixture(value):
    if type(value) is dict:
        for key, child in value.items():
            if key in {"fixture_only", "test_only", "synthetic_fixture", "is_fixture"}:
                _need(child is False, "EIGHT_AGENT_PRODUCTION_FIXTURE_REFUSED")
            if key in {"evidence_class", "schema_version"} and type(child) is str:
                _need("fixture" not in child.lower() and "synthetic" not in child.lower(),
                      "EIGHT_AGENT_PRODUCTION_FIXTURE_REFUSED")
            _no_fixture(child)
    elif type(value) is list:
        for child in value:
            _no_fixture(child)


def _run_kind(prefix, run_id):
    return prefix + ":" + _sha(_canonical(run_id))


def _context(state):
    return {key: state[key] for key in CONTEXT_FIELDS if key in state}


class OriginalOwnerRunStore:
    """RunStore protocol borrowing the exact original Owner and freeze entry.

    Each revision, event and idempotency response is immutable. Reads validate
    the complete contiguous chain; recovery does not append or repair anything.
    The owning lifespan explicitly decides when the coordinator may resume.
    """

    def __init__(self, *, existing_original_entry, owner_authority, capability,
                 existing_freeze_entry=None):
        from .admission import EightAgentAdmission
        _need(type(owner_authority) is EightAgentAdmission,
              "EIGHT_AGENT_EXACT_OWNER_AUTHORITY_REQUIRED")
        _need(type(capability) is object and capability is owner_authority.capability,
              "EIGHT_AGENT_OWNED_CAPABILITY_REQUIRED")
        entry_module = sys.modules.get("mas_installed_product.local_entry")
        store_module = sys.modules.get("mas_installed_product.backend.application")
        _need(entry_module is not None and store_module is not None and
              type(existing_original_entry) is vars(entry_module).get("LocalProjectBaselineEntry") and
              type(existing_original_entry.owner) is vars(store_module).get("Store"),
              "EIGHT_AGENT_GENUINE_EXISTING_ORIGINAL_ENTRY_REQUIRED")
        from path_b_start_freeze_r1.owner_store import LocalProjectPathBFreezeEntry
        freeze = existing_freeze_entry
        if freeze is None:
            freeze = LocalProjectPathBFreezeEntry(existing_original_entry=existing_original_entry)
        _need(type(freeze) is LocalProjectPathBFreezeEntry and freeze._fixture_only is False,
              "EIGHT_AGENT_GENUINE_ORIGINAL_FREEZE_ENTRY_REQUIRED")
        self._initialize(existing_original_entry, freeze, owner_authority, capability, fixture_only=False)

    @classmethod
    def _fixture(cls, *, existing_original_entry, existing_freeze_entry,
                 owner_authority, capability):
        """Explicit mechanism-only API; the caller retains an external test DB."""
        _need(getattr(existing_original_entry, "fixture_only", False) is True and
              getattr(existing_original_entry.owner, "fixture_only", False) is True and
              getattr(existing_freeze_entry, "_fixture_only", False) is True and
              getattr(owner_authority, "fixture_only", False) is True,
              "EIGHT_AGENT_EXPLICIT_FIXTURE_RESOURCES_REQUIRED")
        result = object.__new__(cls)
        result._initialize(existing_original_entry, existing_freeze_entry,
                           owner_authority, capability, fixture_only=True)
        return result

    def _initialize(self, entry, freeze, authority, capability, *, fixture_only):
        _need(threading.current_thread() is threading.main_thread(),
              "EIGHT_AGENT_ORIGINAL_OWNER_MAIN_THREAD_REQUIRED")
        _need(type(capability) is object and capability is authority.capability,
              "EIGHT_AGENT_OWNED_CAPABILITY_REQUIRED")
        self.entry, self.owner, self.freeze = entry, entry.owner, freeze
        self.db, self.mutex, self.lock = entry.db, entry.mutex, entry.lock
        self.project_scope_raw = entry.project_scope_raw
        _need(type(self.project_scope_raw) is bytes,
              "EIGHT_AGENT_ORIGINAL_SCOPE_BYTES_REQUIRED")
        self.project = _document(_canonical(entry.project))
        scope = self.project.get("scope", {})
        _need(type(scope) is dict and set(scope) ==
              {"case_id", "mode_session_id", "component_id", "mode_id", "path_id"} and
              all(type(value) is str and bool(value.strip()) for value in scope.values()) and
              scope["mode_id"] == "material_mode" and scope["path_id"] == "Path_A",
              "EIGHT_AGENT_ORIGINAL_MATERIAL_PATH_A_OWNER_REQUIRED")
        self.scope = _canonical(scope).decode("utf-8")
        self._authority, self._capability = authority, capability
        self._fixture_only, self._thread = fixture_only, threading.get_ident()
        self._entry_class, self._entry_guard = type(entry), type(entry)._same_original_store
        self._owner_class, self._transaction_guard = type(self.owner), type(self.owner)._transaction
        self._freeze_class = type(freeze)
        self._freeze_guard, self._freeze_read = type(freeze)._same_original_store, type(freeze).read_freeze
        self._authority_class = type(authority)
        self._verify_store = type(authority).verify_agent_run_store_binding
        self._verify_command = type(authority).verify_agent_run_command
        self._verify_saved = getattr(type(authority), "verify_saved_agent_run_binding", None)
        self._verify_start_read = getattr(type(authority), "verify_agent_start_disposition_grant", None)
        self._validated_chain = None
        with self.mutex:
            self._same_original_store()
            self._owner_binding = self._store_binding()
            self._same_original_store()

    def _same_original_store(self):
        _need(threading.current_thread() is threading.main_thread() and
              threading.get_ident() == self._thread,
              "EIGHT_AGENT_ORIGINAL_OWNER_MAIN_THREAD_REQUIRED")
        _need(type(self.entry) is self._entry_class and
              type(self.entry)._same_original_store is self._entry_guard and
              type(self.owner) is self._owner_class and
              type(self.owner)._transaction is self._transaction_guard and
              self.entry.owner is self.owner and self.entry.db is self.db and
              self.entry.mutex is self.mutex and self.entry.lock is self.lock and
              self.owner._db is self.db and self.owner._mutex is self.mutex and
              self.owner._lock is self.lock and
              self.entry.project_scope_raw == self.project_scope_raw and self.entry.project == self.project,
              "EIGHT_AGENT_ORIGINAL_ENTRY_OR_RESOURCES_CHANGED")
        _need("_same_original_store" not in vars(self.entry) and
              "_transaction" not in vars(self.owner) and
              "_same_original_store" not in vars(self.freeze) and "read_freeze" not in vars(self.freeze) and
              "verify_agent_run_store_binding" not in vars(self._authority) and
              "verify_agent_run_command" not in vars(self._authority) and
              "verify_saved_agent_run_binding" not in vars(self._authority),
              "EIGHT_AGENT_ORIGINAL_BOUND_METHOD_CHANGED")
        _need(type(self.freeze) is self._freeze_class and
              type(self.freeze)._same_original_store is self._freeze_guard and
              type(self.freeze).read_freeze is self._freeze_read and
              self.freeze.entry is self.entry and self.freeze.owner is self.owner and
              self.freeze.db is self.db and self.freeze.mutex is self.mutex and
              self.freeze.lock is self.lock,
              "EIGHT_AGENT_ORIGINAL_FREEZE_ENTRY_CHANGED")
        _need(type(self._authority) is self._authority_class and
              type(self._authority).verify_agent_run_store_binding is self._verify_store and
              type(self._authority).verify_agent_run_command is self._verify_command and
              getattr(type(self._authority), "verify_saved_agent_run_binding", None) is self._verify_saved and
              self._authority.capability is self._capability,
              "EIGHT_AGENT_OWNER_AUTHORITY_OR_CAPABILITY_CHANGED")
        self._entry_guard(self.entry)
        self._freeze_guard(self.freeze)

    def _binding(self, value, *, command=None):
        expected = {"owner_scope", "policy_ref", "qualification_ref"}
        if command is not None:
            expected.add("freeze_ref")
        _need(type(value) is dict and set(value) == expected and
              value["owner_scope"] == self.project["scope"],
              "EIGHT_AGENT_EXACT_OWNER_SCOPE_BINDING_REQUIRED")
        _pin(value["policy_ref"])
        _pin(value["qualification_ref"])
        if command is not None:
            _need(value["freeze_ref"] == command["freeze_ref"],
                  "EIGHT_AGENT_COMMAND_QUALIFICATION_BINDING_MISMATCH")
        return _document(_canonical(value))

    def _store_binding(self):
        return self._binding(self._verify_store(self._authority, self.entry, self._capability))

    def _authorize(self):
        self._same_original_store()
        _need(self._store_binding() == self._owner_binding,
              "EIGHT_AGENT_OWNER_POLICY_OR_QUALIFICATION_CHANGED")

    def _command_binding(self, command, *, assessment_binding_sink=None):
        scope, ref = self.project["scope"], command["freeze_ref"]
        _need(command["mode_id"] == scope["mode_id"] and ref["identity"] ==
              {key: scope[key] for key in ("mode_id", "case_id", "mode_session_id")},
              "EIGHT_AGENT_COMMAND_OWNER_SCOPE_MISMATCH")
        freeze = self._freeze_read(self.freeze, freeze_id=ref["freeze_id"])
        _need(type(freeze) is dict and freeze.get("fixture_only") is self._fixture_only and
              freeze.get("accepted_saved_by_original_owner") is (not self._fixture_only),
              "EIGHT_AGENT_ORIGINAL_FREEZE_ACCEPTANCE_REQUIRED")
        raw = freeze.get("original_saved_raw")
        _need(type(raw) is bytes and _sha(raw) == ref["record_sha256"] == freeze.get("saved_record_sha256"),
              "EIGHT_AGENT_ORIGINAL_FREEZE_BYTES_MISMATCH")
        frozen = _document(raw)
        inputs = frozen.get("actual_inputs") if type(frozen) is dict else None
        _need(type(inputs) is dict and inputs == freeze.get("actual_inputs") and
              _sha(_canonical(inputs)) == ref["sha256"] == ref["freeze_id"] ==
              freeze.get("freeze_id") == freeze.get("input_sha256") and
              inputs.get("path_id") == "Path_B" and all(inputs.get(key) == scope[key] for key in
              ("mode_id", "case_id", "component_id", "mode_session_id")),
              "EIGHT_AGENT_EXACT_FROZEN_INPUT_IDENTITY_MISMATCH")
        # The canonical component category (for example external_wall) is not
        # the original Store's scientific component UUID. Each retains its own
        # exact identity: category/native refs in the freeze, UUID in its scope.
        _need(_canonical(inputs.get("instance_refs")) == _canonical(command["instance_refs"]),
              "EIGHT_AGENT_EXACT_FROZEN_INSTANCE_BINDING_MISMATCH")
        assessed = None
        if inputs.get("schema_version") == "mas-eight-agent-frozen-inputs/1.0":
            from .freeze_operation_read import validate_assessment_binding
            assessed = validate_assessment_binding(command, inputs)
        if not self._fixture_only:
            _no_fixture(command)
            _no_fixture(inputs)
        value = self._binding(self._verify_command(self._authority, command, freeze,
                                                   self._capability), command=command)
        _need({key: value[key] for key in self._owner_binding} == self._owner_binding,
              "EIGHT_AGENT_COMMAND_OWNER_POLICY_MISMATCH")
        if assessment_binding_sink is not None and assessed is not None:
            assessment_binding_sink.append(assessed)
        return value

    def _state(self, state, command, run_id, revision, *, identity=None):
        _need(type(state) is dict and state.get("schema_version") == STATE_SCHEMA and
              state.get("run_id") == run_id and type(state.get("revision")) is int and
              state["revision"] == revision and _canonical(state.get("command")) == _canonical(command),
              "EIGHT_AGENT_RUN_STATE_IDENTITY_OR_REVISION_MISMATCH")
        _need(state.get("task_status") in RUN_STATUSES and type(state.get("roles")) is dict and
              set(state["roles"]) == set(ROLE_IDS) and
              all(type(value) is dict for value in state["roles"].values()) and
              type(state.get("requests")) is list and type(state.get("metrics")) is dict and
              type(state.get("result_refs")) is list,
              "EIGHT_AGENT_COMPLETE_RUN_STATE_REQUIRED")
        if identity is not None:
            _need(_canonical(_context(state)) == _canonical(identity), "EIGHT_AGENT_IMMUTABLE_CONTEXT_CHANGED")
        validate_revision_projection(state)
        if not self._fixture_only:
            _no_fixture(state)
        return _document(_canonical(state))

    def _event(self, event, run_id, revision):
        _need(type(event) is dict and event.get("schema_version") == EVENT_SCHEMA,
              "EIGHT_AGENT_EVENT_SCHEMA_REQUIRED")
        text_required(event.get("event_id"), "EIGHT_AGENT_EVENT_ID_REQUIRED")
        text_required(event.get("event_type"), "EIGHT_AGENT_EVENT_TYPE_REQUIRED")
        _need(event.get("run_id", run_id) == run_id and event.get("revision", revision) == revision,
              "EIGHT_AGENT_EVENT_RUN_OR_REVISION_MISMATCH")
        _need("revision" not in event or type(event["revision"]) is int,
              "EIGHT_AGENT_EVENT_RUN_OR_REVISION_MISMATCH")
        if not self._fixture_only:
            _no_fixture(event)
        return _document(_canonical(event))

    def _operation(self, operation, key):
        return self.db.execute("SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?",
                               (self.scope, operation, key)).fetchone()

    @staticmethod
    def _response(run_id, revision, raw, state=None):
        value = {"run_id": run_id, "revision": revision, "state_record_sha256": _sha(raw)}
        if state is not None and "revision_projection_semantics" in state:
            value["adoption_snapshot_sha256"] = state["adoption_snapshot_sha256"]
        return _canonical(value)

    @staticmethod
    def _coherent_event(state, event):
        if "revision_projection_semantics" in state:
            _need((event.get("details") or {}).get("adoption_snapshot_sha256") ==
                  state["adoption_snapshot_sha256"], "EIGHT_AGENT_EVENT_ADOPTION_SNAPSHOT_MISMATCH")

    def _record(self, kind, record_id, raw, state):
        self.db.execute("INSERT INTO records (scope,kind,id,payload,state) VALUES (?,?,?,?,?)",
                        (self.scope, kind, record_id, raw, state))

    def _append(self, run_id, state, event, operation_id, previous_raw):
        self._coherent_event(state, event)
        revision = state["revision"]
        event_raw = _canonical({"schema_version": EVENT_RECORD_SCHEMA, "run_id": run_id,
                                "revision": revision, "event": event})
        raw = _canonical({"schema_version": REVISION_SCHEMA, "run_id": run_id, "revision": revision,
            "state": state, "previous_sha256": None if previous_raw is None else _sha(previous_raw),
            "event_sha256": _sha(event_raw), "operation_id": operation_id})
        self._record(_run_kind(REVISION_KIND, run_id), str(revision), raw, REVISION_STATE)
        self._record(_run_kind(EVENT_KIND, run_id), str(revision), event_raw, EVENT_STATE)
        return raw

    def _chain_epoch(self):
        """Reuse only this connection's committed, unchanged parsed records.

        Never retain transaction reads: total_changes also counts rolled-back
        writes, but it cannot identify a rollback followed by another BEGIN.
        """
        db = self.db
        if not isinstance(db, sqlite3.Connection) or db.in_transaction:
            return None
        changes = db.total_changes
        data = db.execute("PRAGMA data_version").fetchone()[0]
        schema = db.execute("PRAGMA schema_version").fetchone()[0]
        if db.in_transaction or db.total_changes != changes:
            return None
        methods = tuple(getattr(getattr(self, name), "__func__", getattr(self, name)) for name in
            ("_state", "_event", "_operation", "_response", "_coherent_event", "_creation_event"))
        return (db, self.scope, self.project_scope_raw, self._fixture_only, data, schema, changes,
                methods, _document, _canonical, _sha, validate_command, validate_revision_projection)

    @contextmanager
    def _recovery_publication_handoff(self):
        """Only this recovery call owns detached publication bytes; no early read."""
        _need(getattr(self, "_recovery_publications", None) is None,
              "EIGHT_AGENT_RECOVERY_PUBLICATION_SCOPE_ALREADY_ACTIVE")
        scope = {"store": self, "entry": self.entry, "db": self.db, "scope": self.scope,
                 "project_scope_raw": self.project_scope_raw, "thread": threading.get_ident(),
                 "owner_binding": _canonical(self._owner_binding), "rows": {}, "disabled": False}
        self._recovery_publications = scope

        def discard():
            scope["disabled"] = True
            scope["rows"].clear()
        try:
            yield discard
        finally:
            discard()
            self._recovery_publications = None

    def _retain_recovery_publication(self, run_id, loaded):
        scope = getattr(self, "_recovery_publications", None)
        if scope is None or scope["disabled"]:
            return
        cached = self._validated_chain
        if cached is None or cached[0][0] != run_id or cached[1] is not loaded or cached[0][2] is None:
            scope["disabled"] = True
            scope["rows"].clear()
            return
        # The original _load just checked this epoch; no extra read or permission.
        raw = _canonical({"state": loaded[0][-1], "events": loaded[1]})
        scope["rows"][run_id] = (cached[0][1], cached[0][2], raw, _sha(raw))

    def _read_recovery_publication(self, run_id, header_raw, epoch):
        scope = getattr(self, "_recovery_publications", None)
        if scope is None or scope["disabled"]:
            return None
        _need(scope["store"] is self and scope["entry"] is self.entry and scope["db"] is self.db
              and scope["scope"] == self.scope and scope["project_scope_raw"] == self.project_scope_raw
              and scope["thread"] == threading.get_ident()
              and scope["owner_binding"] == _canonical(self._owner_binding),
              "EIGHT_AGENT_RECOVERY_PUBLICATION_SCOPE_CHANGED")
        retained = scope["rows"].get(run_id)
        if retained is None:
            return None
        if epoch is None or retained[0] != header_raw or retained[1] != epoch:
            scope["disabled"] = True
            scope["rows"].clear()
            return None
        _need(type(retained[2]) is bytes and _sha(retained[2]) == retained[3],
              "EIGHT_AGENT_RECOVERY_PUBLICATION_BYTES_CHANGED")
        publication = _document(retained[2])
        _need(type(publication) is dict and set(publication) == {"state", "events"}
              and publication["state"].get("run_id") == run_id
              and type(publication["events"]) is list
              and all(event.get("run_id") == run_id for event in publication["events"]),
              "EIGHT_AGENT_RECOVERY_PUBLICATION_IDENTITY_CHANGED")
        # This partial chain is returned only to read_publication, never cached.
        return [publication["state"]], publication["events"], None

    def _load(self, run_id, *, operation="read_agent_run", assessment_binding_sink=None, publication_only=False):
        epoch = self._chain_epoch()
        binding_operation = operation
        row = self.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                              (self.scope, RUN_KIND, run_id)).fetchone()
        _need(row is not None, "EIGHT_AGENT_RUN_NOT_FOUND")
        _need(type(row[0]) is bytes and row[1] == RUN_RECORD_STATE,
              "EIGHT_AGENT_RUN_BINDING_INTEGRITY")
        header = _document(row[0], canonical=True)
        _need(type(header) is dict and set(header) == {"schema_version", "run_id", "create_request",
              "owner_binding", "command_binding", "project_scope_sha256", "fixture_only"} and
              header["schema_version"] == RUN_RECORD_SCHEMA and header["run_id"] == run_id and
              header["project_scope_sha256"] == _sha(self.project_scope_raw) and
              header["fixture_only"] is self._fixture_only,
              "EIGHT_AGENT_RUN_BINDING_IDENTITY_MISMATCH")
        creation = header["create_request"]
        _need(type(creation) is dict and set(creation) == {"command", "initial_state"},
              "EIGHT_AGENT_CREATE_OPERATION_INTEGRITY")
        command = validate_command(creation["command"])
        if not self._fixture_only:
            self._authority.verify_observed_software_header(self, run_id,
                {"bytes": len(row[0]), "sha256": _sha(row[0])}, self._capability)
        # Current code, authority, scope and exact freeze always validate first.
        # A historical declaration can only name an existing saved header.
        current_command_binding = (self._command_binding(command) if assessment_binding_sink is None else
            self._command_binding(command, assessment_binding_sink=assessment_binding_sink))
        saved_owner = self._binding(header["owner_binding"])
        saved_command = self._binding(header["command_binding"], command=command)
        _need({key: saved_command[key] for key in saved_owner} == saved_owner,
              "EIGHT_AGENT_SAVED_COMMAND_OWNER_BINDING_MISMATCH")
        if saved_owner != self._owner_binding or saved_command != current_command_binding:
            _need(self._verify_saved is not None, "EIGHT_AGENT_SAVED_RUN_NOT_EXACTLY_QUALIFIED")
            accepted = self._verify_saved(self._authority, self.entry, run_id, command,
                saved_owner, saved_command, operation, self._capability)
            _need(accepted == {"owner_binding": saved_owner, "command_binding": saved_command},
                  "EIGHT_AGENT_EXACT_SAVED_RUN_BINDING_REQUIRED")
        # Header, current freeze, authority and operation-specific permissions
        # above always replay. Only the unchanged immutable chain is reused.
        if publication_only and assessment_binding_sink is not None and operation == "read_agent_run":
            recovered = self._read_recovery_publication(run_id, row[0], epoch)
            if recovered is not None:
                if not self._fixture_only:
                    self._authority.record_software_chain_match(self, run_id,
                        {"bytes": len(row[0]), "sha256": _sha(row[0])}, binding_operation, self._capability)
                _need(self._chain_epoch() == epoch, "EIGHT_AGENT_STORE_CHANGED_DURING_CHAIN_READ")
                return recovered
        cached = getattr(self, "_validated_chain", None)
        key = (run_id, row[0], epoch)
        if epoch is not None and cached is not None and cached[0] == key and self._chain_epoch() == epoch:
            if not self._fixture_only:
                self._authority.record_software_chain_match(self, run_id,
                    {"bytes": len(row[0]), "sha256": _sha(row[0])}, binding_operation, self._capability)
            unchanged = self._chain_epoch() == epoch
            if not unchanged:
                self._validated_chain = None
            _need(unchanged, "EIGHT_AGENT_STORE_CHANGED_DURING_CHAIN_READ")
            # These private views never escape: public methods detach their
            # selected state/events, rather than cloning every old snapshot.
            return cached[1]
        self._validated_chain = None
        identity = _context(creation["initial_state"])
        revisions = self.db.execute("SELECT id,payload,state FROM records WHERE scope=? AND kind=? ORDER BY length(id),id",
                                    (self.scope, _run_kind(REVISION_KIND, run_id))).fetchall()
        event_rows = self.db.execute("SELECT id,payload,state FROM records WHERE scope=? AND kind=? ORDER BY length(id),id",
                                    (self.scope, _run_kind(EVENT_KIND, run_id))).fetchall()
        _need(bool(revisions) and len(revisions) == len(event_rows),
              "EIGHT_AGENT_STATE_EVENT_CHAIN_INCOMPLETE")
        previous, states, events, seen_events = None, [], [], set()
        for index, (revision_row, event_row) in enumerate(zip(revisions, event_rows)):
            _need(revision_row[0] == event_row[0] == str(index) and
                  revision_row[2] == REVISION_STATE and event_row[2] == EVENT_STATE,
                  "EIGHT_AGENT_REVISION_SEQUENCE_OR_STATE_INTEGRITY")
            snapshot = _document(revision_row[1], canonical=True)
            event_doc = _document(event_row[1], canonical=True)
            _need(type(snapshot) is dict and set(snapshot) == {"schema_version", "run_id", "revision",
                  "state", "previous_sha256", "event_sha256", "operation_id"} and
                  snapshot["schema_version"] == REVISION_SCHEMA and snapshot["run_id"] == run_id and
                  snapshot["revision"] == index and type(snapshot["revision"]) is int and
                  snapshot["previous_sha256"] == (None if previous is None else _sha(previous)) and
                  snapshot["event_sha256"] == _sha(event_row[1]),
                  "EIGHT_AGENT_REVISION_HASH_CHAIN_INTEGRITY")
            _need(type(event_doc) is dict and set(event_doc) == {"schema_version", "run_id", "revision", "event"}
                  and event_doc["schema_version"] == EVENT_RECORD_SCHEMA and event_doc["run_id"] == run_id and
                  type(event_doc["revision"]) is int and event_doc["revision"] == index,
                  "EIGHT_AGENT_EVENT_RECORD_INTEGRITY")
            state = self._state(snapshot["state"], command, run_id, index, identity=identity)
            event = self._event(event_doc["event"], run_id, index)
            self._coherent_event(state, event)
            _need(event["event_id"] not in seen_events, "EIGHT_AGENT_EVENT_ID_CONFLICT")
            seen_events.add(event["event_id"])
            if index == 0:
                _need(state == creation["initial_state"] and snapshot["operation_id"] == command["request_id"] and
                      event == self._creation_event(command, run_id, state), "EIGHT_AGENT_CREATE_RECORD_INTEGRITY")
                request, op = _canonical(creation), CREATE_OPERATION
            else:
                requested_state = dict(state, revision=index - 1)
                request = _canonical({"run_id": run_id, "expected_revision": index - 1,
                                      "new_state": requested_state, "event": event})
                op = UPDATE_OPERATION
            operation = self._operation(op, snapshot["operation_id"])
            _need(operation is not None and operation[0] == request and
                  operation[1] == self._response(run_id, index, revision_row[1], state),
                  "EIGHT_AGENT_OPERATION_REQUEST_OR_RESPONSE_INTEGRITY")
            states.append(state)
            events.append(dict(event, run_id=run_id, revision=index))
            previous = revision_row[1]
        if not self._fixture_only:
            self._authority.record_software_chain_match(self, run_id,
                {"bytes": len(row[0]), "sha256": _sha(row[0])}, binding_operation, self._capability)
        result = states, events, previous
        if epoch is not None:
            _need(self._chain_epoch() == epoch, "EIGHT_AGENT_STORE_CHANGED_DURING_CHAIN_READ")
            self._validated_chain = key, result
        return result

    @staticmethod
    def _creation_event(command, run_id, state=None):
        details = {"request_id": command["request_id"]}
        if state is not None and "revision_projection_semantics" in state:
            details["adoption_snapshot_sha256"] = state["adoption_snapshot_sha256"]
        return {"schema_version": EVENT_SCHEMA, "run_id": run_id, "event_type": "run_created",
                "event_id": _sha(_canonical({"run_id": run_id, "event_type": "run_created", "details": details})),
                "details": details}

    def create(self, command, initial_state):
        command = validate_command(command)
        _need(type(initial_state) is dict, "EIGHT_AGENT_INITIAL_STATE_REQUIRED")
        state = _document(_canonical(initial_state))
        run_id = state.setdefault("run_id", "mas-agent-run:sha256:" + _sha(_canonical(command)))
        text_required(run_id, "EIGHT_AGENT_RUN_ID_REQUIRED")
        state.setdefault("revision", 0)
        state = self._state(state, command, run_id, 0)
        request = _canonical({"command": command, "initial_state": state})
        with self.mutex:
            self._authorize()
            command_binding = self._command_binding(command)
            old = self._operation(CREATE_OPERATION, command["request_id"])
            if old is not None:
                saved_request = _document(old[0], canonical=True)
                _need(type(saved_request) is dict and set(saved_request) == {"command", "initial_state"}
                      and _canonical(saved_request["command"]) == _canonical(command)
                      and type(saved_request["initial_state"]) is dict
                      and saved_request["initial_state"].get("run_id") == run_id,
                      "EIGHT_AGENT_CREATE_IDEMPOTENCY_CONFLICT")
                # initial_state is derived observation metadata, not a second
                # command. Reuse the original saved creation and checked chain.
                states, _, _ = self._load(run_id, operation="create_agent_run")
                result = states[-1]
            else:
                with self._transaction_guard(self.owner):
                    _need(self.db.execute("SELECT 1 FROM records WHERE scope=? AND kind=? AND id=?",
                          (self.scope, RUN_KIND, run_id)).fetchone() is None,
                          "EIGHT_AGENT_IMMUTABLE_RUN_ID_CONFLICT")
                    header = {"schema_version": RUN_RECORD_SCHEMA, "run_id": run_id,
                        "create_request": _document(request), "owner_binding": self._owner_binding,
                        "command_binding": command_binding, "project_scope_sha256": _sha(self.project_scope_raw),
                        "fixture_only": self._fixture_only}
                    self._record(RUN_KIND, run_id, _canonical(header), RUN_RECORD_STATE)
                    raw = self._append(run_id, state, self._creation_event(command, run_id, state), command["request_id"], None)
                    self.db.execute("INSERT INTO operations (scope,op,key,request,response) VALUES (?,?,?,?,?)",
                        (self.scope, CREATE_OPERATION, command["request_id"], request, self._response(run_id, 0, raw, state)))
                result = self._load(run_id, operation="create_agent_run")[0][-1]
            self._same_original_store()
            return json_clone(result)

    def read_exact_saved_header_diagnostic(self):
        """Root-selected metadata observation, never recovery or a tool call."""
        predicate = self._authority.software_header_predicate()
        if predicate is None:
            return None
        result = {"schema_version": "mas-exact-saved-run-binding-diagnostic/1.0",
                  "run_id": predicate["run_id"], "request_id": predicate["request_id"],
                  "status": "unknown", "diagnostic_only": True,
                  "recovery_qualified": False, "retry_authorized": False}
        try:
            return self._authority.observe_exact_saved_header(self, self._capability)
        except (ValueError, KeyError, TypeError, RuntimeError, OSError) as error:
            result["reason"] = str(error)
            return result

    def _read_exact_saved_header(self, predicate):
        """Called only by the fixed current admission on original serial resources."""
        _need(threading.get_ident() == self._thread and not self._fixture_only,
              "EIGHT_AGENT_ORIGINAL_SERIAL_HEADER_READER_REQUIRED")
        with self.mutex:
            self._authorize()
            identity = {"project_id": self.project["project_id"], **self.project["store"],
                        "owner_scope": self.project["scope"], "project_scope_sha256": _sha(self.project_scope_raw)}
            _need(identity == predicate["owner_store_identity"] and
                  predicate["actual_project_scope_sha256"] == identity["project_scope_sha256"] and
                  predicate["owner_scope"] == self.project["scope"] and
                  predicate["header_kind"] == RUN_KIND and predicate["header_state"] == RUN_RECORD_STATE,
                  "EIGHT_AGENT_EXACT_HEADER_STORE_SCOPE_MISMATCH")
            run_id = predicate["run_id"]
            row = self.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                                  (self.scope, RUN_KIND, run_id)).fetchone()
            _need(row is not None, "EIGHT_AGENT_RUN_NOT_FOUND")
            _need(type(row[0]) is bytes and row[1] == RUN_RECORD_STATE, "EIGHT_AGENT_RUN_BINDING_INTEGRITY")
            header = _document(row[0], canonical=True)
            _need(type(header) is dict and set(header) == {"schema_version", "run_id", "create_request",
                  "owner_binding", "command_binding", "project_scope_sha256", "fixture_only"} and
                  header["schema_version"] == RUN_RECORD_SCHEMA and header["run_id"] == run_id and
                  header["project_scope_sha256"] == identity["project_scope_sha256"] and header["fixture_only"] is False,
                  "EIGHT_AGENT_RUN_BINDING_IDENTITY_MISMATCH")
            _no_fixture(header)
            creation = header["create_request"]
            _need(type(creation) is dict and set(creation) == {"command", "initial_state"},
                  "EIGHT_AGENT_CREATE_OPERATION_INTEGRITY")
            command = validate_command(creation["command"])
            digest = _sha(_canonical(command))
            _need(command == predicate["exact_original_command"] and digest == predicate["canonical_command_sha256"]
                  and run_id == "mas-agent-run:sha256:" + digest and command["request_id"] == predicate["request_id"]
                  and command["freeze_ref"] == predicate["freeze_ref"], "EIGHT_AGENT_EXACT_HEADER_COMMAND_MISMATCH")
            owner = self._binding(header["owner_binding"])
            binding = self._binding(header["command_binding"], command=command)
            _need({key: binding[key] for key in owner} == owner, "EIGHT_AGENT_SAVED_COMMAND_OWNER_BINDING_MISMATCH")
            self._same_original_store()
            return {"schema_version": "mas-exact-saved-run-binding-diagnostic/1.0", "status": "observed",
                    "run_id": run_id, "request_id": command["request_id"], "diagnostic_only": True,
                    "recovery_qualified": False, "retry_authorized": False,
                    "original_header_pin": {"bytes": len(row[0]), "sha256": _sha(row[0])},
                    "saved_owner_binding": owner, "saved_command_binding": binding,
                    "stored_command_sha256": digest, "freeze_ref": json_clone(command["freeze_ref"]),
                    "owner_store_identity": identity, "current_policy_ref": json_clone(self._owner_binding["policy_ref"]),
                    "effects": {"original_Store_metadata_read": True, "Store_written": False,
                                "new_Store_connection": False, "resume_called": False, "tool_called": False}}

    def read_start_disposition(self, command):
        """Read one Root-granted request on these already-open Owner resources.

        Absence describes committed records at this read, not an inferred
        historical rollback, queue settlement or permission to retry a write.
        """
        result = {"schema_version": "mas-agent-start-disposition/1.0", "status": "unknown",
            "disposition": "unknown", "read_only": True, "fixture_only": self._fixture_only,
            "retry_authorized": False, "queue_settlement": "unrecorded"}
        try:
            command = validate_command(command)
            command_hash = _sha(_canonical(command))
            run_id = "mas-agent-run:sha256:" + command_hash
            result.update(request_id=command["request_id"], run_id=run_id, command_sha256=command_hash)
            with self.mutex:
                self._authorize()
                _need(self._verify_start_read is not None and
                      getattr(type(self._authority), "verify_agent_start_disposition_grant", None) is self._verify_start_read,
                      "EIGHT_AGENT_START_READ_AUTHORITY_REQUIRED")
                grant = self._verify_start_read(self._authority, self.entry, command, self._capability)
                _need(type(grant) is dict and grant.get("schema_version") == "mas-agent-start-disposition-grant/1.0"
                      and grant.get("request_id") == command["request_id"] and grant.get("run_id") == run_id
                      and grant.get("command_sha256") == command_hash and grant.get("owner_scope") == self.project["scope"]
                      and grant.get("freeze_ref") == command["freeze_ref"], "EIGHT_AGENT_START_READ_GRANT_MISMATCH")
                _pin(grant["command_ref"])
                binding = self._command_binding(command)
                result.update(command_ref=json_clone(grant["command_ref"]),
                    owner_binding=json_clone(self._owner_binding), command_binding=binding)
                operation = self._operation(CREATE_OPERATION, command["request_id"])
                header = self.db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                    (self.scope, RUN_KIND, run_id)).fetchone()
                chain_count = self.db.execute("SELECT COUNT(*) FROM records WHERE scope=? AND kind IN (?,?)",
                    (self.scope, _run_kind(REVISION_KIND, run_id), _run_kind(EVENT_KIND, run_id))).fetchone()[0]
                if operation is None and header is None and chain_count == 0:
                    result.update(status="available", disposition="absent", create_operation_present=False,
                        run_header_present=False, revision_event_records=0,
                        settlement="no_committed_create_or_run_records_at_this_owner_read")
                else:
                    _need(operation is not None and header is not None, "EIGHT_AGENT_START_READ_PARTIAL_RECORDS")
                    saved_request = _document(operation[0], canonical=True)
                    _need(type(saved_request) is dict and set(saved_request) == {"command", "initial_state"}
                          and _canonical(saved_request["command"]) == _canonical(command),
                          "EIGHT_AGENT_START_READ_REQUEST_CONFLICT")
                    states, events, state_raw = self._load(run_id)
                    result.update(status="available", disposition="recorded", settlement="committed_original_create",
                        create_operation_present=True, run_header_present=True, revision=states[-1]["revision"],
                        revision_event_records=chain_count, event_count=len(events),
                        original_request_pin={"bytes": len(operation[0]), "sha256": _sha(operation[0])},
                        original_response_pin={"bytes": len(operation[1]), "sha256": _sha(operation[1])},
                        original_response_utf8=operation[1].decode("utf-8"),
                        original_run_header_pin={"bytes": len(header[0]), "sha256": _sha(header[0])},
                        original_state_record_pin={"bytes": len(state_raw), "sha256": _sha(state_raw)},
                        saved_command_sha256=_sha(_canonical(saved_request["command"])))
                self._same_original_store()
                return json_clone(result)
        except (ValueError, KeyError, TypeError, RuntimeError, OSError) as error:
            result.update(status="unknown", disposition="unknown", reason=str(error))
            return json_clone(result)

    def read(self, run_id):
        text_required(run_id, "EIGHT_AGENT_RUN_ID_REQUIRED")
        with self.mutex:
            self._authorize()
            result = self._load(run_id)[0][-1]
            self._same_original_store()
            return json_clone(result)

    def read_publication(self, run_id):
        """One fully validated read pair; no snapshot survives this call.

        Recovery inventory still uses its separate recover_agent_runs gate.
        This publication uses the unchanged read_agent_run chain validation,
        under the same original mutex, with current authorization at both ends.
        """
        text_required(run_id, "EIGHT_AGENT_RUN_ID_REQUIRED")
        with self.mutex:
            self._authorize()
            assessment_bindings = []  # This call only; no retained cache or new Store read.
            loaded = self._load(run_id, assessment_binding_sink=assessment_bindings, publication_only=True)
            result = {"state": dict(loaded[0][-1]), "events": loaded[1]}
            if assessment_bindings:
                _need(len(assessment_bindings) == 1, "EIGHT_AGENT_EXACT_PUBLICATION_ASSESSMENT_BINDING_REQUIRED")
                result["state"]["assessment_mapping_binding"] = assessment_bindings[0]
            # Release other full historical snapshots before detaching the pair.
            loaded = None
            self._authorize()
            return json_clone(result)

    def events(self, run_id):
        text_required(run_id, "EIGHT_AGENT_RUN_ID_REQUIRED")
        with self.mutex:
            self._authorize()
            result = self._load(run_id)[1]
            self._same_original_store()
            return json_clone(result)

    def update(self, run_id, expected_revision, new_state, event, operation_id):
        text_required(run_id, "EIGHT_AGENT_RUN_ID_REQUIRED")
        text_required(operation_id, "EIGHT_AGENT_OPERATION_ID_REQUIRED")
        _need(type(expected_revision) is int and expected_revision >= 0,
              "EIGHT_AGENT_EXPECTED_REVISION_REQUIRED")
        submitted = _document(_canonical(new_state))
        event = self._event(event, run_id, expected_revision + 1)
        operation = "cancel_agent_run" if event["event_type"] == "run_cancelled" else "append_agent_run_event"
        request = _canonical({"run_id": run_id, "expected_revision": expected_revision,
                              "new_state": submitted, "event": event})
        with self.mutex:
            self._authorize()
            states, events, previous_raw = self._load(run_id, operation=operation)
            old = self._operation(UPDATE_OPERATION, operation_id)
            if old is not None:
                _need(old[0] == request, "EIGHT_AGENT_OPERATION_IDEMPOTENCY_CONFLICT")
                response = _document(old[1], canonical=True)
                _need(response.get("run_id") == run_id and response.get("revision") == expected_revision + 1
                      and expected_revision + 1 < len(states), "EIGHT_AGENT_OPERATION_RESPONSE_INTEGRITY")
                result = states[expected_revision + 1]
            else:
                current = states[-1]
                _need(current["revision"] == expected_revision, "EIGHT_AGENT_REVISION_CONFLICT")
                self._state(submitted, current["command"], run_id, expected_revision,
                            identity=_context(states[0]))
                _need(event["event_id"] not in {item["event_id"] for item in events},
                      "EIGHT_AGENT_EVENT_ID_CONFLICT")
                result = dict(submitted, revision=expected_revision + 1)
                with self._transaction_guard(self.owner):
                    # Recheck under the original Owner's transaction as well as its mutex.
                    latest = self.db.execute("SELECT payload FROM records WHERE scope=? AND kind=? ORDER BY length(id) DESC,id DESC LIMIT 1",
                        (self.scope, _run_kind(REVISION_KIND, run_id))).fetchone()
                    _need(latest is not None and latest[0] == previous_raw, "EIGHT_AGENT_REVISION_CONFLICT")
                    raw = self._append(run_id, result, event, operation_id, previous_raw)
                    self.db.execute("INSERT INTO operations (scope,op,key,request,response) VALUES (?,?,?,?,?)",
                        (self.scope, UPDATE_OPERATION, operation_id, request,
                         self._response(run_id, expected_revision + 1, raw, result)))
                result = self._load(run_id, operation=operation)[0][-1]
            self._same_original_store()
            return json_clone(result)

    def list_active(self):
        """SELECT-only recovery inventory; does not dispatch or append events."""
        with self.mutex:
            self._authorize()
            rows = self.db.execute("SELECT id FROM records WHERE scope=? AND kind=? ORDER BY id",
                                   (self.scope, RUN_KIND)).fetchall()
            result = []
            for row in rows:
                state = self._load(row[0], operation="recover_agent_runs")[0][-1]
                if state["task_status"] in ACTIVE_STATUSES:
                    result.append(state)
            self._same_original_store()
            return json_clone(result)

    def list_runs(self, *, exclude_read_only_start_grants=False):
        """Read historical and active runs so completed runs survive restart."""
        _need(type(exclude_read_only_start_grants) is bool,
              "EIGHT_AGENT_SCOPED_READ_ONLY_INVENTORY_FLAG_REQUIRED")
        with self.mutex:
            self._authorize()
            excluded = {row["run_id"] for row in self._authority.policy.get("pending_start_disposition_reads", [])
                        if row["owner_scope"] == self.project["scope"]} if exclude_read_only_start_grants else set()
            rows = self.db.execute("SELECT id FROM records WHERE scope=? AND kind=? ORDER BY id",
                                   (self.scope, RUN_KIND)).fetchall()
            result = []
            for row in rows:
                if row[0] in excluded:
                    continue
                loaded = self._load(row[0], operation="recover_agent_runs")
                result.append(loaded[0][-1])
                self._retain_recovery_publication(row[0], loaded)
                loaded = None
            self._same_original_store()
            return json_clone(result)


# Descriptive alias for the installed original-entry extensions.
LocalProjectAgentRunEntry = OriginalOwnerRunStore
AgentRunOwnerStore = OriginalOwnerRunStore
