"""Immutable Path B input events on an already-open original owner.

This extension creates no Store, SQLite connection, table, worker, or scientific
result. The original LocalProjectBaselineEntry keeps its Path_A identity;
Path_B identifies the event's purpose. Input persistence is not qualification.
"""
from __future__ import annotations

import hashlib
import json
import sys


REQUEST_SCHEMA = "mas-path-b-actual-input-freeze/1.0"
READ_SCHEMA = "mas-path-b-actual-input-freeze-read/1.0"
REFERENCE_SCHEMA = "mas-path-b-result-references/1.0"
FREEZE_KIND = "path_b_actual_input_freeze"
REFERENCE_KIND = "path_b_actual_input_freeze_result_references"
START_OPERATION = "path_b_actual_input_freeze_accept_start"
REFERENCE_OPERATION = "path_b_actual_input_freeze_attach_result_references"
FROZEN_STATE = "FROZEN_ACTUAL_INPUTS"
REFERENCE_STATE = "IMMUTABLE_RESULT_REFERENCE_LINKS"


class PathBFreezeError(ValueError):
    """A typed refusal; no input or scientific status is repaired."""


def _need(condition, reason):
    if not condition:
        raise PathBFreezeError(reason)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical_json_bytes(value):
    """The owner/Web agreed canonical encoding; original bytes stay separate."""
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False,
                          allow_nan=False, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError, UnicodeError) as error:
        raise PathBFreezeError("PATH_B_FREEZE_CANONICAL_JSON_REQUIRED") from error


def _document(raw):
    _need(type(raw) is bytes and bool(raw), "PATH_B_FREEZE_ORIGINAL_JSON_BYTES_REQUIRED")

    def pairs(items):
        result = {}
        for key, value in items:
            _need(key not in result, "PATH_B_FREEZE_DUPLICATE_JSON_KEY")
            result[key] = value
        return result

    def nonfinite(_):
        raise PathBFreezeError("PATH_B_FREEZE_NONFINITE_JSON_NUMBER")

    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                           parse_constant=nonfinite)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise PathBFreezeError("PATH_B_FREEZE_VALID_UTF8_JSON_REQUIRED") from error
    canonical_json_bytes(value)  # Also rejects numeric overflow and lone surrogates.
    return value


def _identity(value, reason):
    _need(type(value) is str and bool(value.strip()), reason)


def _hash(value, reason):
    _need(type(value) is str and len(value) == 64 and
          all(char in "0123456789abcdef" for char in value), reason)


def _no_fixture_markers(value):
    if type(value) is dict:
        for key, item in value.items():
            if key in {"fixture_only", "test_only", "synthetic_fixture", "is_fixture"}:
                _need(item is False, "PATH_B_FREEZE_PRODUCTION_FIXTURE_REFUSED")
            if key in {"evidence_class", "schema_version"} and type(item) is str:
                _need("fixture" not in item.lower() and "synthetic" not in item.lower(),
                      "PATH_B_FREEZE_PRODUCTION_FIXTURE_REFUSED")
            _no_fixture_markers(item)
    elif type(value) is list:
        for item in value:
            _no_fixture_markers(item)


def _start_request(raw, *, fixture_only):
    value = _document(raw)
    _need(type(value) is dict and set(value) ==
          {"schema_version", "request_id", "actual_inputs"} and
          value["schema_version"] == REQUEST_SCHEMA,
          "PATH_B_FREEZE_CLOSED_REQUEST_SCHEMA")
    _identity(value["request_id"], "PATH_B_FREEZE_REQUEST_ID_REQUIRED")
    inputs = value["actual_inputs"]
    _need(type(inputs) is dict and type(inputs.get("slots")) is list and
          bool(inputs["slots"]) and all(type(slot) is dict and bool(slot)
                                      for slot in inputs["slots"]),
          "PATH_B_FREEZE_ACTUAL_INPUT_SLOTS_REQUIRED")
    if not fixture_only:
        _no_fixture_markers(inputs)
    return value


def _reference_request(raw, *, fixture_only):
    value = _document(raw)
    _need(type(value) is dict and set(value) ==
          {"schema_version", "request_id", "freeze_id", "input_sha256", "result_references"}
          and value["schema_version"] == REFERENCE_SCHEMA,
          "PATH_B_FREEZE_CLOSED_REFERENCE_SCHEMA")
    _identity(value["request_id"], "PATH_B_FREEZE_REQUEST_ID_REQUIRED")
    _hash(value["freeze_id"], "PATH_B_FREEZE_ID_REQUIRED")
    _need(value["input_sha256"] == value["freeze_id"],
          "PATH_B_FREEZE_REFERENCE_INPUT_MISMATCH")
    refs = value["result_references"]
    _need(type(refs) is list and bool(refs) and
          all(type(ref) is dict and bool(ref) for ref in refs),
          "PATH_B_FREEZE_NONEMPTY_RESULT_REFERENCES_REQUIRED")
    _need(len({canonical_json_bytes(ref) for ref in refs}) == len(refs),
          "PATH_B_FREEZE_DUPLICATE_RESULT_REFERENCE")
    if not fixture_only:
        _no_fixture_markers(refs)
    return value


class LocalProjectPathBFreezeEntry:
    """An owning-application extension retaining the original entry/resources.

    ``accept_start`` saves two existing-table rows for a new input/request.
    Identical input under another request saves only its operation association.
    ``read_freeze`` is SELECT-only. Reference links are a separate immutable
    record; their scientific matching remains the owning matcher's decision.
    """

    def __init__(self, *, existing_original_entry):
        self._initialize(existing_original_entry, fixture_only=False)

    @classmethod
    def _fixture(cls, *, existing_original_entry):
        """Explicit mechanism-test API; never claims original-owner acceptance."""
        result = object.__new__(cls)
        result._initialize(existing_original_entry, fixture_only=True)
        return result

    def _initialize(self, entry, *, fixture_only):
        if not fixture_only:
            entry_module = sys.modules.get("mas_installed_product.local_entry")
            store_module = sys.modules.get("mas_installed_product.backend.application")
            _need(entry_module is not None and store_module is not None and
                  type(entry) is vars(entry_module).get("LocalProjectBaselineEntry") and
                  type(entry.owner) is vars(store_module).get("Store"),
                  "PATH_B_FREEZE_GENUINE_EXISTING_ORIGINAL_ENTRY_REQUIRED")
        self.entry = entry
        self.owner = entry.owner
        self.db, self.mutex, self.lock = entry.db, entry.mutex, entry.lock
        self.project_scope_raw = entry.project_scope_raw
        _need(type(self.project_scope_raw) is bytes,
              "PATH_B_FREEZE_ORIGINAL_PROJECT_SCOPE_BYTES_REQUIRED")
        self.project = _document(canonical_json_bytes(entry.project))
        scope = self.project.get("scope") if type(self.project) is dict else None
        if self.project.get("schema_version") == "mas-local-project-scope/1.1":
            _need(type(scope) is dict and set(scope) == {"project_id", "assessment_session_id", "catalogue_ref"}
                  and scope["project_id"] == self.project.get("project_id")
                  and all(type(scope[key]) is str and scope[key] for key in ("project_id", "assessment_session_id"))
                  and type(scope["catalogue_ref"]) is dict and scope["catalogue_ref"],
                  "PATH_B_RESOURCE_CURRENT_ORIGINAL_PROJECT_SESSION_REQUIRED")
        else:
            _need(type(scope) is dict and set(scope) ==
              {"case_id", "mode_session_id", "component_id", "mode_id", "path_id"}
              and all(type(item) is str and bool(item) for item in scope.values())
              and scope["mode_id"] == "material_mode" and scope["path_id"] == "Path_A",
              "PATH_B_FREEZE_ORIGINAL_MATERIAL_PATH_A_OWNER_SCOPE_REQUIRED")
        self.scope = canonical_json_bytes(scope).decode("utf-8")
        self._fixture_only = fixture_only
        self._entry_class = type(entry)
        self._entry_guard = type(entry)._same_original_store
        with self.mutex:
            self._same_original_store()

    def _same_original_store(self):
        _need(type(self.entry) is self._entry_class and
              type(self.entry)._same_original_store is self._entry_guard and
              self.entry.owner is self.owner and self.entry.db is self.db and
              self.entry.mutex is self.mutex and self.entry.lock is self.lock and
              self.owner._db is self.db and self.owner._mutex is self.mutex and
              self.owner._lock is self.lock and
              self.entry.project_scope_raw == self.project_scope_raw and
              self.entry.project == self.project,
              "PATH_B_FREEZE_ORIGINAL_ENTRY_OR_RESOURCES_CHANGED")
        self._entry_guard(self.entry)

    def _require_actual_input_owner_scope(self, actual_inputs):
        _need(self.project.get("schema_version") != "mas-local-project-scope/1.1",
              "LEGACY_FREEZE_OPERATION_NOT_SELECTED_FOR_CURRENT_PROJECT")
        owner_scope = self.project["scope"]
        _need(all(actual_inputs.get(key) == owner_scope[key] for key in
                  ("mode_id", "case_id", "component_id", "mode_session_id")),
              "PATH_B_FREEZE_ACTUAL_INPUT_OWNER_SCOPE_MISMATCH")
        _need(actual_inputs.get("path_id") == "Path_B",
              "PATH_B_FREEZE_ACTUAL_INPUT_EVENT_PATH_B_REQUIRED")

    def _acceptance(self):
        return {"accepted_saved_by_original_owner": not self._fixture_only,
                "acceptance_kind": "input_persistence_only",
                "owner_scope": _document(self.scope.encode("utf-8")),
                "project_scope_raw_sha256": sha256(self.project_scope_raw),
                "fixture_only": self._fixture_only,
                "scientificReady": False}

    def _operation_response(self, submitted_raw, saved_raw, *, references=False):
        submitted = _document(submitted_raw)
        saved = _document(saved_raw)
        freeze_id = (saved["freeze_id"] if references else
                     sha256(canonical_json_bytes(saved["actual_inputs"])))
        return {"freeze_id": freeze_id, "input_sha256": freeze_id,
                "request_id": submitted["request_id"],
                "request_sha256": sha256(submitted_raw),
                "saved_request_id": saved["request_id"],
                "saved_record_sha256": sha256(saved_raw),
                "event_path_id": "Path_B", "owner_acceptance": self._acceptance()}

    def _operation(self, operation, key):
        return self.db.execute(
            "SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?",
            (self.scope, operation, key)).fetchone()

    def _load_freeze(self, freeze_id):
        row = self.db.execute(
            "SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
            (self.scope, FREEZE_KIND, freeze_id)).fetchone()
        _need(row is not None, "PATH_B_FREEZE_NOT_FOUND_IN_ORIGINAL_SCOPE")
        _need(type(row[0]) is bytes and row[1] == FROZEN_STATE,
              "PATH_B_FREEZE_SAVED_RECORD_INTEGRITY")
        request = _start_request(row[0], fixture_only=self._fixture_only)
        self._require_actual_input_owner_scope(request["actual_inputs"])
        _need(sha256(canonical_json_bytes(request["actual_inputs"])) == freeze_id,
              "PATH_B_FREEZE_SAVED_INPUT_HASH_MISMATCH")
        operation = self._operation(START_OPERATION, request["request_id"])
        _need(operation is not None and operation[0] == row[0] and
              operation[1] == canonical_json_bytes(self._operation_response(row[0], row[0])),
              "PATH_B_FREEZE_ORIGINAL_OPERATION_INTEGRITY")
        return row[0]

    def _load_references(self, freeze_id):
        row = self.db.execute(
            "SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
            (self.scope, REFERENCE_KIND, freeze_id)).fetchone()
        if row is None:
            return None
        _need(type(row[0]) is bytes and row[1] == REFERENCE_STATE,
              "PATH_B_FREEZE_REFERENCE_RECORD_INTEGRITY")
        request = _reference_request(row[0], fixture_only=self._fixture_only)
        _need(request["freeze_id"] == freeze_id,
              "PATH_B_FREEZE_REFERENCE_INPUT_MISMATCH")
        operation = self._operation(REFERENCE_OPERATION, request["request_id"])
        _need(operation is not None and operation[0] == row[0] and operation[1] ==
              canonical_json_bytes(self._operation_response(row[0], row[0], references=True)),
              "PATH_B_FREEZE_REFERENCE_OPERATION_INTEGRITY")
        return row[0]

    def _readback(self, saved_raw, *, submitted_raw=None, record_created=False,
                  operation_created=False, replay=False, reference_record_created=False):
        result = self._operation_response(submitted_raw or saved_raw, saved_raw)
        request = _start_request(saved_raw, fixture_only=self._fixture_only)
        references_raw = self._load_references(result["freeze_id"])
        refs = None if references_raw is None else _document(references_raw)["result_references"]
        result.update({"schema_version": READ_SCHEMA, "status": "actual_inputs_frozen",
            "actual_inputs": request["actual_inputs"], "result_references": refs,
            "reference_attachment_status": "pending" if refs is None else "immutable_links_recorded",
            "result_references_qualified": False,
            "component": {"status": "unavailable", "value": None,
                          "reason": "QUALIFIED_RESULT_DISPLAY_OWNED_BY_MATCHER"},
            "original_saved_raw": saved_raw, "original_request_raw": saved_raw,
            "actual_inputs_canonical_raw": canonical_json_bytes(request["actual_inputs"]),
            "original_reference_record_raw": references_raw,
            "reference_record_sha256": None if references_raw is None else sha256(references_raw),
            "accepted_saved_by_original_owner": not self._fixture_only,
            "scientificReady": False, "fixture_only": self._fixture_only,
            "idempotent_replay": replay,
            "effects": {"Store_written": record_created or operation_created or reference_record_created,
                        "freeze_record_created": record_created,
                        "operation_record_created": operation_created,
                        "reference_record_created": reference_record_created,
                        "ENV_called": False, "Host_called": False,
                        "formal_search_enabled": False}})
        return result

    def accept_start(self, *, request_raw):
        """Freeze actual input bytes once; the original owner transaction saves it."""
        request = _start_request(request_raw, fixture_only=self._fixture_only)
        freeze_id = sha256(canonical_json_bytes(request["actual_inputs"]))
        with self.mutex:
            self._same_original_store()
            self._require_actual_input_owner_scope(request["actual_inputs"])
            old = self._operation(START_OPERATION, request["request_id"])
            if old is not None:
                _need(old[0] == request_raw, "PATH_B_FREEZE_IDEMPOTENCY_CONFLICT")
                saved_raw = self._load_freeze(freeze_id)
                _need(old[1] == canonical_json_bytes(self._operation_response(request_raw, saved_raw)),
                      "PATH_B_FREEZE_OPERATION_RESPONSE_INTEGRITY")
                result = self._readback(saved_raw, submitted_raw=request_raw, replay=True)
            else:
                created = False
                with self.owner._transaction():
                    row = self.db.execute(
                        "SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                        (self.scope, FREEZE_KIND, freeze_id)).fetchone()
                    if row is None:
                        saved_raw, created = request_raw, True
                        self.db.execute("INSERT INTO records (scope,kind,id,payload,state) VALUES (?,?,?,?,?)",
                                        (self.scope, FREEZE_KIND, freeze_id, saved_raw, FROZEN_STATE))
                    else:
                        saved_raw = self._load_freeze(freeze_id)
                        _need(canonical_json_bytes(_document(saved_raw)["actual_inputs"]) ==
                              canonical_json_bytes(request["actual_inputs"]),
                              "PATH_B_FREEZE_IMMUTABLE_INPUT_CONFLICT")
                    self.db.execute("INSERT INTO operations (scope,op,key,request,response) VALUES (?,?,?,?,?)",
                        (self.scope, START_OPERATION, request["request_id"], request_raw,
                         canonical_json_bytes(self._operation_response(request_raw, saved_raw))))
                result = self._readback(saved_raw, submitted_raw=request_raw,
                                        record_created=created, operation_created=True)
            self._same_original_store()
            return result

    def read_freeze(self, *, freeze_id):
        """Read exact persisted bytes with SELECTs; no transaction or calculation."""
        _hash(freeze_id, "PATH_B_FREEZE_ID_REQUIRED")
        with self.mutex:
            self._same_original_store()
            result = self._readback(self._load_freeze(freeze_id))
            self._same_original_store()
            return result

    def attach_result_references(self, *, request_raw):
        """Append immutable links after owning matching, without editing inputs.

        This persistence API makes no scientific matching/approval claim. The
        owning application supplies nonempty references after its full match.
        """
        request = _reference_request(request_raw, fixture_only=self._fixture_only)
        freeze_id = request["freeze_id"]
        with self.mutex:
            self._same_original_store()
            saved_raw = self._load_freeze(freeze_id)
            old = self._operation(REFERENCE_OPERATION, request["request_id"])
            if old is not None:
                _need(old[0] == request_raw, "PATH_B_FREEZE_IDEMPOTENCY_CONFLICT")
                reference_raw = self._load_references(freeze_id)
                _need(reference_raw is not None and old[1] == canonical_json_bytes(
                    self._operation_response(request_raw, reference_raw, references=True)),
                    "PATH_B_FREEZE_REFERENCE_OPERATION_INTEGRITY")
                result = self._readback(saved_raw, replay=True)
            else:
                created = False
                with self.owner._transaction():
                    reference_raw = self._load_references(freeze_id)
                    if reference_raw is None:
                        reference_raw, created = request_raw, True
                        self.db.execute("INSERT INTO records (scope,kind,id,payload,state) VALUES (?,?,?,?,?)",
                            (self.scope, REFERENCE_KIND, freeze_id, reference_raw, REFERENCE_STATE))
                    else:
                        _need(canonical_json_bytes(_document(reference_raw)["result_references"]) ==
                              canonical_json_bytes(request["result_references"]),
                              "PATH_B_FREEZE_IMMUTABLE_REFERENCE_CONFLICT")
                    self.db.execute("INSERT INTO operations (scope,op,key,request,response) VALUES (?,?,?,?,?)",
                        (self.scope, REFERENCE_OPERATION, request["request_id"], request_raw,
                         canonical_json_bytes(self._operation_response(request_raw, reference_raw, references=True))))
                result = self._readback(saved_raw, operation_created=True,
                                        reference_record_created=created)
            self._same_original_store()
            return result
