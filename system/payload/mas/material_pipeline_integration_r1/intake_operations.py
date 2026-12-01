"""Generic intake CAS through the same already-open original Store.

The adapter already holds the one shared writer reservation. This port uses
the original mutex/transaction directly and never recursively reserves it.
Operation versions live in the original records/operations tables.
"""
from contextlib import contextmanager, nullcontext
import hashlib
import threading

from .admission import need
from .journal import OriginalStoreOptimizationJournal, canonical, digest, require_hash, _document, _no_fixture
from material_pipeline_r1.contracts import digest as intake_record_digest, encoded as intake_record_encoded

KIND = "material_pipeline_r1_generic_intake_revision"
OP = "material_pipeline_r1_generic_intake_cas"
STATES = frozenset({"copying", "validated", "promoting", "promoted"})


class OriginalStoreMaterialIntakeOperations:
    def __init__(self, *, journal):
        need(type(journal) is OriginalStoreOptimizationJournal,
             "MATERIAL_PIPELINE_EXISTING_ORIGINAL_JOURNAL_REQUIRED")
        journal._guard()
        self.journal, self.fixture_only = journal, journal.fixture_only
        self._continuation_migration = None
        self._snapshot_read_context = None

    def _binding(self, request_id):
        need(type(request_id) is str and bool(request_id),
             "MATERIAL_PIPELINE_EXACT_MATERIAL_INTAKE_REQUEST_REQUIRED")
        journal = self.journal
        rows = [row for row in journal.authority.policy.get("accepted_material_intakes", [])
            if row.get("owner_scope") == journal.entry.project["scope"] and
               type(row.get("identity")) is dict and row["identity"].get("request_id") == request_id]
        need(len(rows) == 1 and rows[0]["identity"].get("mode_id") == "material_mode",
             "MATERIAL_PIPELINE_EXACT_MATERIAL_INTAKE_UNBOUND")
        return _document(canonical(rows[0]))

    def _latest(self, request_id, binding, *, snapshot_read=False, with_payload=False):
        journal = self.journal
        kind = KIND + ":" + request_id
        row = journal.db.execute("SELECT id,payload FROM records WHERE scope=? AND kind=? ORDER BY length(id) DESC,id DESC LIMIT 1",
            (journal._scope, kind)).fetchone()
        if row is None:
            return None
        value = _document(row[1])
        need(value.get("schema_version") == "mas-original-material-intake-operation/1.0" and
             value.get("request_id") == request_id and
             value.get("record", {}).get("identity") == binding["identity"] and
             type(value.get("revision")) is int and value["revision"] >= 0 and row[0] == str(value["revision"]),
             "MATERIAL_PIPELINE_SAVED_MATERIAL_INTAKE_BINDING_CHANGED")
        if value.get("input_binding") != binding or value.get("owner_binding") != journal._owner_binding:
            if snapshot_read and self._snapshot_read_context is not None:
                self._verify_snapshot_read(request_id, value, binding)
            else:
                verify = getattr(journal.authority, "verify_saved_material_intake_binding", None)
                need(callable(verify), "MATERIAL_PIPELINE_SAVED_MATERIAL_INTAKE_BINDING_CHANGED")
                verify(entry=journal.entry,
                    capability=journal.capability, saved_record=value, current_input_binding=binding)
        return (value, row[1]) if with_payload else value

    def _snapshot_context(self, request_id):
        context = self._snapshot_read_context
        need(context is not None and context[0] == threading.get_ident() and context[1] == request_id,
             "MATERIAL_GRAIN_EXACT_ACTIVE_SNAPSHOT_READ_SCOPE_REQUIRED")
        return context

    def _verify_snapshot_read(self, request_id, saved, binding):
        _, _, authority, selection, raw = self._snapshot_context(request_id)
        authority.verify_saved_promoted_snapshot(selection, request_id, raw,
            saved_record=saved, current_input_binding=binding)

    @contextmanager
    def promoted_snapshot_read_scope(self, request_id, *, authority, selection, raw_command):
        """One existing mutex acquisition, never a writer or a new Store.

        Both recover's read() and read_saved_snapshot() reuse this owned lock.
        They do not recursively acquire it, even for a non-reentrant mutex.
        """
        from .grain_intake_ports_v3 import RootGrainIntakeAuthority
        need((self.fixture_only is True and getattr(authority, "fixture_only", None) is True)
             or (self.fixture_only is False and type(authority) is RootGrainIntakeAuthority
                 and authority.fixture_only is False), "MATERIAL_GRAIN_GENUINE_SNAPSHOT_READ_AUTHORITY_REQUIRED")
        need(authority.original_operations is self and self._snapshot_read_context is None
             and type(raw_command) is bytes, "MATERIAL_GRAIN_SAME_ORIGINAL_SNAPSHOT_PORT_REQUIRED")
        with self.journal.mutex:
            self.journal._authorize("read_material_intake_operation")
            authority.authorize_saved_snapshot(selection, request_id, raw_command)
            self._snapshot_read_context = (threading.get_ident(), request_id, authority, selection, raw_command)
            try:
                yield
            finally:
                self._snapshot_read_context = None

    def read(self, request_id):
        journal = self.journal
        active = self._snapshot_read_context is not None
        if active:
            self._snapshot_context(request_id)
        with (nullcontext() if active else journal.mutex):
            journal._authorize("read_material_intake_operation")
            value = self._latest(request_id, self._binding(request_id), snapshot_read=active)
            return None if value is None else _document(canonical(value["record"]))

    def read_saved_snapshot(self, request_id):
        """Direct saved fields, detached under the same explicit read scope.

        Only the envelope payload hash observes returned original Store bytes.
        Nested-field hashes explicitly encode fields read from that payload;
        they do not claim independently stored or signed field files.
        """
        self._snapshot_context(request_id)
        journal = self.journal
        journal._authorize("read_material_intake_operation")
        binding = self._binding(request_id)
        latest = self._latest(request_id, binding, snapshot_read=True, with_payload=True)
        need(latest is not None, "MATERIAL_GRAIN_PROMOTED_SNAPSHOT_OPERATION_MISSING")
        value, original_payload = latest
        self._verify_snapshot_read(request_id, value, binding)
        need(type(original_payload) in (bytes, str), "MATERIAL_GRAIN_ORIGINAL_SAVED_PAYLOAD_TYPE_REQUIRED")
        raw = original_payload if type(original_payload) is bytes else original_payload.encode("utf-8")
        need(raw == canonical(value), "MATERIAL_GRAIN_ORIGINAL_SAVED_CANONICAL_PAYLOAD_CHANGED")

        def observation(payload, encoder, origin):
            return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
                    "encoder": encoder, "origin": origin}

        actual = {key: _document(canonical(value[key])) for key in ("input_binding", "owner_binding", "record")}
        fields = {key: observation(canonical(actual[key]),
                  "material_pipeline_integration_r1.journal.canonical: UTF8 finite sorted compact JSON, no LF",
                  "Derived field encoding from directly read saved envelope; not a separate stored or signed original file")
                  for key in ("input_binding", "owner_binding")}
        fields["record"] = observation(intake_record_encoded(actual["record"]),
            "material_pipeline_r1.contracts.encoded: UTF8 finite sorted compact JSON plus LF",
            "Generic record CAS representation derived from directly read saved record")
        return _document(canonical({"schema_version": "mas-original-promoted-intake-saved-snapshot/1.0",
            "request_id": request_id, "saved_revision": value["revision"],
            "previous_record_sha256": value["previous_record_sha256"], "actual_saved": actual,
            "current_bindings": {"input_binding": binding, "owner_binding": journal._owner_binding},
            "encoding_observations": {"saved_envelope": observation(raw,
                "Original records.payload bytes" if type(original_payload) is bytes else "UTF8 encoding of original records.payload SQL text",
                "Exact payload selected by existing _latest query under the same original mutex; canonical-noLF equality verified"),
                "saved_fields": fields, "outer_response_hash": "Observed separately by the authorized HTTP receiver"},
            "read_only": True, "compatibility_used": value["input_binding"] != binding or value["owner_binding"] != journal._owner_binding,
            "fixture_only": self.fixture_only, "scientific_ready": False, "runtime_admission_created": False}))

    def _reject_snapshot_mutation(self, request_id):
        need(self._snapshot_read_context is None, "MATERIAL_GRAIN_SNAPSHOT_READ_SCOPE_MUTATION_REFUSED")
        need("promoted_snapshot_read_ref" not in self._binding(request_id),
             "MATERIAL_GRAIN_SNAPSHOT_READ_ONLY_REQUEST_MUTATION_REFUSED")

    def _existing_custody_binding(self, raw_command):
        from .existing_custody_r1 import ExistingCustodyRequest, selected_row
        request = ExistingCustodyRequest.from_bytes(raw_command)
        journal = self.journal
        binding = selected_row(journal.authority.policy, request.request_id,
            journal.entry.project["scope"], fixture_only=self.fixture_only)
        need(request.identity(raw_command) == binding["identity"],
             "EXISTING_CUSTODY_ORIGINAL_COMMAND_IDEMPOTENCY_CONFLICT")
        return request, binding

    def _existing_custody_latest(self, request, binding, raw_command, *, verified_read_port=None):
        """A distinct record kind, leaving the original copying CAS unchanged."""
        from .existing_custody_r1 import validate_registration
        journal = self.journal
        row = journal.db.execute("SELECT payload FROM records WHERE scope=? AND kind=? AND id=?",
            (journal._scope, "material_pipeline_r1_existing_custody_registration:" + request.request_id, "0")).fetchone()
        operation = journal._operation("material_pipeline_r1_existing_custody_register", request.request_id)
        need((row is None) == (operation is None), "EXISTING_CUSTODY_ORIGINAL_TRANSACTION_INCOMPLETE")
        if row is None:
            return None
        need(operation[0] == raw_command, "EXISTING_CUSTODY_ORIGINAL_COMMAND_IDEMPOTENCY_CONFLICT")
        saved = _document(row[0])
        need(set(saved) == {"schema_version", "record_id", "request_id", "revision", "previous_record_sha256",
             "record", "input_binding", "owner_binding", "fixture_only"}
             and saved["schema_version"] == "mas-original-existing-custody-registration/1.0"
             and saved["request_id"] == request.request_id and type(saved["revision"]) is int and saved["revision"] == 0
             and saved["previous_record_sha256"] is None and saved["fixture_only"] is self.fixture_only,
             "EXISTING_CUSTODY_SAVED_ORIGINAL_BINDING_CHANGED")
        if "exact_saved_read_bridge_ref" in binding:
            from .grain_intake_ports_v3 import RootExistingCustodyStorePort
            need(type(verified_read_port) is RootExistingCustodyStorePort
                 and verified_read_port.original_operations is self and verified_read_port.journal is journal
                 and verified_read_port.row == binding
                 and verified_read_port._active_saved_read ==
                     (threading.get_ident(), hashlib.sha256(raw_command).hexdigest()),
                 "EXISTING_CUSTODY_GENUINE_EXACT_SAVED_READ_WINDOW_REQUIRED")
            bridge, old_input = verified_read_port._verify_saved_read_bridge(
                raw_command=raw_command, request=request, binding=binding, saved_record=saved)
            # The original port authenticates the entire actual canonical
            # envelope, including its old owner binding, under this same mutex.
            need(digest(saved) == bridge["saved_envelope_sha256"]
                 and saved["record_id"] == bridge["record_id"] and saved["revision"] == bridge["revision"]
                 and canonical(saved["input_binding"]) == canonical(old_input),
                 "EXISTING_CUSTODY_EXACT_SAVED_ENVELOPE_OR_INPUT_CHANGED")
        else:
            need(saved["input_binding"] == binding and saved["owner_binding"] == journal._owner_binding,
                 "EXISTING_CUSTODY_SAVED_ORIGINAL_BINDING_CHANGED")
        validate_registration(saved["record"], binding["identity"], fixture_only=self.fixture_only)
        expected_id = "mas-existing-custody-registration:sha256:" + digest({"identity": binding["identity"],
            "owner_scope": binding["owner_scope"], "component_instance_id": binding["component_instance_id"]})
        response = _document(operation[1])
        need(saved["record_id"] == expected_id and response == self._existing_custody_response(saved),
             "EXISTING_CUSTODY_SAVED_RECORD_OR_RESPONSE_CHANGED")
        return response

    @staticmethod
    def _existing_custody_response(saved):
        return {"schema_version": "mas-existing-custody-store-response/1.0",
            "status": "recorded_existing_custody", "request_id": saved["request_id"],
            "record_id": saved["record_id"], "revision": saved["revision"],
            "record_sha256": digest(saved), "record": saved["record"],
            "owning_store": "original", "copy_count": 0, "promotions": 0,
            "retry_authorized": False, "scientific_ready": False, "runtime_admission_created": False,
            "fixture_only": saved["fixture_only"]}

    def read_existing_custody(self, raw_command, *, verified_port=None):
        """Explicit original read/recover; never begins, copies or promotes."""
        journal = self.journal
        with journal.mutex:
            journal._authorize("read_material_intake_operation")
            request, binding = self._existing_custody_binding(raw_command)
            result = self._existing_custody_latest(request, binding, raw_command, verified_read_port=verified_port)
            journal._guard()
            return result

    def register_existing_custody(self, raw_command, record, *, verified_port=None):
        """One immutable registration through the same original two tables.

        The genuine Root-selected port verifies existing custody before calling
        this method inside the single shared writer. The original mutex and
        transaction atomically store the record and its idempotency response.
        """
        from .existing_custody_r1 import validate_registration
        journal = self.journal
        if not self.fixture_only:
            from .grain_intake_ports_v3 import RootExistingCustodyStorePort
            need(type(verified_port) is RootExistingCustodyStorePort
                 and verified_port.original_operations is self
                 and verified_port._active_registration == (threading.get_ident(), hashlib.sha256(raw_command).hexdigest(), digest(record))
                 and verified_port.shared_broker._writer_thread == threading.get_ident(),
                 "EXISTING_CUSTODY_GENUINE_VERIFIED_WRITER_WINDOW_REQUIRED")
            verified_port._guard()
        with journal.mutex:
            journal._authorize("commit_material_intake_operation")
            request, binding = self._existing_custody_binding(raw_command)
            need("exact_saved_read_bridge_ref" not in binding
                 and "register_existing_custody" in binding["allowed_actions"],
                 "EXISTING_CUSTODY_SAVED_READ_BRIDGE_REGISTRATION_REFUSED")
            old = self._existing_custody_latest(request, binding, raw_command)
            if old is not None:
                return old
            record = validate_registration(record, binding["identity"], fixture_only=self.fixture_only)
            if not self.fixture_only:
                _no_fixture(record)
            record_id = "mas-existing-custody-registration:sha256:" + digest({"identity": binding["identity"],
                "owner_scope": binding["owner_scope"], "component_instance_id": binding["component_instance_id"]})
            saved = {"schema_version": "mas-original-existing-custody-registration/1.0", "record_id": record_id,
                "request_id": request.request_id, "revision": 0, "previous_record_sha256": None,
                "record": record, "input_binding": binding, "owner_binding": journal._owner_binding,
                "fixture_only": self.fixture_only}
            response = self._existing_custody_response(saved)
            with journal._transaction(journal.owner):
                journal._insert("material_pipeline_r1_existing_custody_registration:" + request.request_id,
                    "0", canonical(saved), "IMMUTABLE_EXISTING_CUSTODY_REGISTRATION")
                journal.db.execute("INSERT INTO operations(scope,op,key,request,response) VALUES(?,?,?,?,?)",
                    (journal._scope, "material_pipeline_r1_existing_custody_register", request.request_id,
                     raw_command, canonical(response)))
            journal._guard()
            return _document(canonical(response))

    def consume_continuation(self, request_id, expected_record, *,
                             expected_operation_sha256, intent_id, raw_command):
        """Append current bindings once, on the existing operation and mutex.

        Its generic record and JSON+LF digest do not change. The current-bound
        envelope is the durable consumed marker; reading it grants no retry.
        """
        self._reject_snapshot_mutation(request_id)
        journal = self.journal
        require_hash(expected_operation_sha256)
        with journal.mutex:
            journal._authorize("commit_material_intake_operation")
            binding = self._binding(request_id)
            current = self._latest(request_id, binding)
            need(current is not None, "MATERIAL_GRAIN_CONTINUATION_REQUIRES_EXISTING_OPERATION")
            need(current["input_binding"] != binding or current["owner_binding"] != journal._owner_binding,
                 "MATERIAL_GRAIN_CONTINUATION_INTENT_ALREADY_CONSUMED")
            need(type(expected_record) is dict and current["record"] == expected_record
                 and intake_record_digest(current["record"]) == expected_operation_sha256,
                 "MATERIAL_GRAIN_CONTINUATION_GENERIC_RECORD_CHANGED")
            intent = journal.authority.grain_continuation_intent(entry=journal.entry,
                capability=journal.capability, request_id=request_id, raw_command=raw_command)
            need(intent["intent_id"] == intent_id and intent["expected_operation_checkpoint"] == expected_record
                 and self._continuation_migration is None,
                 "MATERIAL_GRAIN_EXACT_CONTINUATION_CONSUMPTION_REQUIRED")
            previous_revision = current["revision"]
            self._continuation_migration = (request_id, expected_operation_sha256, intent_id)
            try:
                self.compare_and_set(request_id, expected_operation_sha256, expected_record)
            finally:
                self._continuation_migration = None
            observed = self._latest(request_id, binding)
            need(observed["revision"] == previous_revision + 1
                 and observed["record"] == expected_record
                 and observed["input_binding"] == binding and observed["owner_binding"] == journal._owner_binding
                 and observed.get("continuation_intent_id") == intent_id
                 and observed["previous_record_sha256"] == expected_operation_sha256,
                 "MATERIAL_GRAIN_DURABLE_CONTINUATION_CONSUMPTION_UNCONFIRMED")

    def compare_and_set(self, request_id, previous_hash, record):
        self._reject_snapshot_mutation(request_id)
        journal = self.journal
        need(previous_hash is None or type(previous_hash) is str,
             "MATERIAL_PIPELINE_EXACT_PREVIOUS_INTAKE_HASH_REQUIRED")
        if previous_hash is not None:
            require_hash(previous_hash)
        need(type(record) is dict and record.get("state") in STATES,
             "MATERIAL_PIPELINE_VERSIONED_INTAKE_STATE_REQUIRED")
        need(record.get("scientific_ready", False) is False and
             record.get("runtime_admission_created", False) is False,
             "MATERIAL_PIPELINE_INTAKE_IS_NOT_SCIENTIFIC_ADMISSION")
        if not self.fixture_only:
            _no_fixture(record)
        record = _document(canonical(record))
        request = canonical({"request_id": request_id, "previous_record_sha256": previous_hash, "record": record})
        operation_id = "material-intake-cas:sha256:" + digest(_document(request))
        with journal.mutex:
            journal._authorize("commit_material_intake_operation")
            binding = self._binding(request_id)
            need(record.get("identity") == binding["identity"],
                 "MATERIAL_PIPELINE_MATERIAL_INTAKE_IDENTITY_CONFLICT")
            current = self._latest(request_id, binding)
            migration = current is not None and (current["input_binding"] != binding
                or current["owner_binding"] != journal._owner_binding)
            if migration:
                need(self._continuation_migration is not None
                     and self._continuation_migration[:2] == (request_id, previous_hash)
                     and current["record"] == record,
                     "MATERIAL_GRAIN_OLD_BINDING_COMMIT_REQUIRES_EXPLICIT_CONSUMPTION")
            old = journal._operation(OP, operation_id)
            if old is not None:
                need(not migration, "MATERIAL_GRAIN_CONTINUATION_CAS_ALREADY_EXISTS")
                need(old[0] == request, "MATERIAL_PIPELINE_MATERIAL_INTAKE_CAS_CONFLICT")
                return None
            # The generic-N wire encoder ends its JSON record with LF. This is
            # its record CAS hash, distinct from the original Store envelope's
            # canonical bytes and the journal's internal operation hash.
            need((None if current is None else intake_record_digest(current["record"])) == previous_hash,
                 "MATERIAL_PIPELINE_MATERIAL_INTAKE_REVISION_CONFLICT")
            if current is not None and current["record"] == record and not migration:
                return None
            prior = None if current is None else current["record"]
            transitions = {None: {"copying"}, "copying": {"copying", "validated"},
                "validated": {"promoting"}, "promoting": {"promoted"}, "promoted": set()}
            need(record["state"] in transitions[None if prior is None else prior["state"]],
                 "MATERIAL_PIPELINE_MATERIAL_INTAKE_STATE_REGRESSION")
            count = record.get("completed_count")
            need(type(count) is int and count >= (0 if prior is None else prior["completed_count"]),
                 "MATERIAL_PIPELINE_MATERIAL_INTAKE_PROGRESS_CHANGED")
            need(type(record.get("promotions", 0)) is int and
                 record.get("promotions", 0) == (1 if record["state"] == "promoted" else 0),
                 "MATERIAL_PIPELINE_MATERIAL_INTAKE_PROMOTION_COUNT_CHANGED")
            revision = 0 if current is None else current["revision"] + 1
            envelope = {"schema_version": "mas-original-material-intake-operation/1.0",
                "request_id": request_id, "revision": revision, "record": record,
                "previous_record_sha256": previous_hash, "input_binding": binding,
                "owner_binding": journal._owner_binding, "fixture_only": self.fixture_only}
            if migration:
                envelope["continuation_intent_id"] = self._continuation_migration[2]
            payload = canonical(envelope)
            with journal._transaction(journal.owner):
                journal._insert(KIND + ":" + request_id, str(revision), payload, "IMMUTABLE_MATERIAL_INTAKE_OPERATION")
                journal.db.execute("INSERT INTO operations(scope,op,key,request,response) VALUES(?,?,?,?,?)",
                    (journal._scope, OP, operation_id, request, canonical({"revision": revision,
                        "record_sha256": intake_record_digest(record)})))
            journal._guard()
