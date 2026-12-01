"""Versioned checkpoints and derived revision indexes on the original Store.

The authority only permits persistence. An accepted checkpoint does not make
its inputs eligible for ENV, ECO, Admission or a formal solver.
"""
from __future__ import annotations

import hashlib
from copy import deepcopy
import json
import sys
import threading

from .admission import IntegrationRefusal, MaterialPipelineAdmission, need

RUN_KIND = "material_pipeline_r1_optimization_binding"
REVISION_KIND = "material_pipeline_r1_optimization_revision"
EVENT_KIND = "material_pipeline_r1_optimization_event"
DIAGNOSTIC_KIND = "material_pipeline_r1_lifecycle_diagnostic"
CREATE_OP = "material_pipeline_r1_optimization_create"
APPEND_OP = "material_pipeline_r1_optimization_append"
APPEND_REFERENCE_FORMAT = "mas-optimization-append-references/1.0"
CHECKPOINT_CONTENT_FORMAT = "mas-optimization-checkpoint-content-refs/1.0"
CHECKPOINT_RECORD_SCHEMA = "mas-optimization-owner-checkpoint/1.0"
MAX_CHECKPOINT_TIP_BYTES = 16 * 1024 * 1024


def canonical(value):
    try:
        return json.dumps(value, sort_keys=True, ensure_ascii=False,
            separators=(",", ":"), allow_nan=False).encode("utf-8")
    except (ValueError, TypeError) as error:
        raise IntegrationRefusal("MATERIAL_PIPELINE_FINITE_JSON_REQUIRED") from error


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def require_hash(value):
    need(type(value) is str and len(value) == 64 and
         all(c in "0123456789abcdef" for c in value),
         "MATERIAL_PIPELINE_EXACT_INPUT_HASH_REQUIRED")


def _document(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "MATERIAL_PIPELINE_DUPLICATE_SAVED_JSON_KEY")
            result[key] = value
        return result

    def invalid(value):
        raise IntegrationRefusal("MATERIAL_PIPELINE_NONFINITE_SAVED_JSON")

    value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid)
    need(canonical(value) == raw, "MATERIAL_PIPELINE_SAVED_CANONICAL_BYTES_CHANGED")
    return value


def _no_fixture(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if key in {"fixture_only", "test_only", "synthetic_fixture", "is_fixture"}:
                need(child is False, "MATERIAL_PIPELINE_PRODUCTION_FIXTURE_REFUSED")
            _no_fixture(child)
    elif isinstance(value, list):
        for child in value:
            _no_fixture(child)


class OriginalStoreOptimizationJournal:
    """JournalPort borrowed from one current entry and its original transaction."""

    def __init__(self, *, existing_original_entry, authority, capability):
        need(type(authority) is MaterialPipelineAdmission,
             "MATERIAL_PIPELINE_EXACT_OWNER_ADMISSION_REQUIRED")
        entry_module = sys.modules.get("mas_installed_product.local_entry")
        store_module = sys.modules.get("mas_installed_product.backend.application")
        need(entry_module is not None and store_module is not None and
             type(existing_original_entry) is vars(entry_module).get("LocalProjectBaselineEntry") and
             type(existing_original_entry.owner) is vars(store_module).get("Store"),
             "MATERIAL_PIPELINE_GENUINE_EXISTING_ORIGINAL_ENTRY_REQUIRED")
        self._initialize(existing_original_entry, authority, capability, fixture=False)

    @classmethod
    def _fixture(cls, *, existing_original_entry, authority, capability):
        need(getattr(existing_original_entry, "fixture_only", False) is True and
             getattr(existing_original_entry.owner, "fixture_only", False) is True and
             getattr(authority, "fixture_only", False) is True,
             "MATERIAL_PIPELINE_EXPLICIT_EXISTING_FIXTURE_REQUIRED")
        value = object.__new__(cls)
        value._initialize(existing_original_entry, authority, capability, fixture=True)
        return value

    def _initialize(self, entry, authority, capability, *, fixture):
        need(threading.current_thread() is threading.main_thread(),
             "MATERIAL_PIPELINE_OWNER_MAIN_THREAD_REQUIRED")
        need(capability is authority.capability, "MATERIAL_PIPELINE_OWNED_CAPABILITY_REQUIRED")
        self.entry, self.owner, self.authority = entry, entry.owner, authority
        self.db, self.mutex, self.capability = entry.db, entry.mutex, capability
        self._thread, self.fixture_only = threading.get_ident(), fixture
        self._entry_class, self._entry_guard = type(entry), type(entry)._same_original_store
        self._owner_class = type(self.owner)
        self._transaction = type(self.owner)._transaction
        self._authority_class, self._authorize_method = type(authority), type(authority).authorize
        self._project_scope_raw = entry.project_scope_raw
        self._scope = canonical(entry.project["scope"]).decode("utf-8")
        self._guard()
        self._owner_binding = self._authorize("read_optimization_journal")

    def _guard(self):
        need(threading.current_thread() is threading.main_thread() and
             threading.get_ident() == self._thread, "MATERIAL_PIPELINE_OWNER_MAIN_THREAD_REQUIRED")
        need(type(self.entry) is self._entry_class and
             type(self.entry)._same_original_store is self._entry_guard and
             type(self.owner) is self._owner_class and
             type(self.owner)._transaction is self._transaction and
             type(self.authority) is self._authority_class and
             type(self.authority).authorize is self._authorize_method and
             self.entry.db is self.db and self.entry.owner is self.owner and
             self.entry.mutex is self.mutex and self.entry.project_scope_raw == self._project_scope_raw and
             canonical(self.entry.project["scope"]).decode("utf-8") == self._scope,
             "MATERIAL_PIPELINE_ORIGINAL_OWNER_RESOURCE_CHANGED")
        self._entry_guard(self.entry)

    def _authorize(self, operation):
        self._guard()
        binding = self._authorize_method(self.authority, self.entry, operation, self.capability)
        need(type(binding) is dict and binding.get("fixture_only") is self.fixture_only,
             "MATERIAL_PIPELINE_OWNER_BINDING_REQUIRED")
        if hasattr(self, "_owner_binding"):
            need(canonical(binding) == canonical(self._owner_binding),
                 "MATERIAL_PIPELINE_OWNER_QUALIFICATION_CHANGED")
        return _document(canonical(binding))

    def _validate_input(self, input_sha256):
        require_hash(input_sha256)
        policy = self.authority.policy
        matches = [row for row in policy.get("accepted_optimization_inputs", [])
            if row.get("input_sha256") == input_sha256 and
               row.get("owner_scope") == self.entry.project["scope"]]
        if not matches and not self.fixture_only:
            from unified_assessment_r1.external_wall_example import read_input_binding
            return read_input_binding(self, input_sha256)
        need(len(matches) == 1, "MATERIAL_PIPELINE_EXACT_FROZEN_OPTIMIZATION_INPUT_UNBOUND")
        return _document(canonical(matches[0]))

    def _checkpoint(self, value):
        need(type(value) is dict and type(value.get("schema_version")) is str,
             "MATERIAL_PIPELINE_VERSIONED_CHECKPOINT_REQUIRED")
        if not self.fixture_only:
            _no_fixture(value)
        return _document(canonical(value))

    def _operation(self, operation, key, *, verified_revision=None):
        row = self.db.execute("SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?",
            (self._scope, operation, key)).fetchone()
        if row is None and operation in (CREATE_OP, APPEND_OP):
            from mas_installed_product.backend.reviewed_material_store import _require_online_archive_identity
            kind = 'optimization_create' if operation == CREATE_OP else 'optimization_append'
            _require_online_archive_identity(self.db, kind, key, scope=self._scope)
        if row is None or operation != APPEND_OP:
            return row
        reference = _document(row[0])
        if reference.get("schema_version") != APPEND_REFERENCE_FORMAT:
            need(_document(row[1]).get("schema_version") != APPEND_REFERENCE_FORMAT,
                 "MATERIAL_PIPELINE_APPEND_REFERENCE_CHANGED")
            return row
        need(self._append_references_enabled(), "MATERIAL_PIPELINE_APPEND_REFERENCE_READER_REQUIRED")
        need(set(reference) == {"schema_version", "run_id", "revision", "checkpoint_record_sha256",
                               "request_sha256", "response_sha256"}
             and type(reference["revision"]) is int and reference["revision"] > 0
             and type(reference["run_id"]) is str and bool(reference["run_id"])
             and row[0] == row[1], "MATERIAL_PIPELINE_APPEND_REFERENCE_CHANGED")
        run_id, revision = reference["run_id"], reference["revision"]
        selected = verified_revision
        if selected is None:
            for value, logical_sha, event_value in self.logical_revisions(run_id, through=revision):
                if value['revision'] == revision:
                    selected = (value, logical_sha, event_value)
        need(selected is not None, "MATERIAL_PIPELINE_APPEND_REFERENCE_CHECKPOINT_CHANGED")
        value, logical_sha, event_value = selected
        need(value['run_id'] == run_id and value['revision'] == revision
             and logical_sha == reference['checkpoint_record_sha256'],
             "MATERIAL_PIPELINE_APPEND_REFERENCE_CHECKPOINT_CHANGED")
        request = canonical({"run_id": run_id, "expected_revision": revision - 1,
                             "checkpoint": value["checkpoint"], "event": event_value["event"]})
        response = canonical({"run_id": run_id, "revision": revision, "checkpoint": value["checkpoint"],
                              "checkpoint_record_sha256": reference["checkpoint_record_sha256"]})
        need(hashlib.sha256(request).hexdigest() == reference["request_sha256"]
             and key == "optimization-checkpoint:sha256:" + reference["request_sha256"]
             and hashlib.sha256(response).hexdigest() == reference["response_sha256"],
             "MATERIAL_PIPELINE_APPEND_REFERENCE_OPERATION_CHANGED")
        return request, response

    def _append_references_enabled(self):
        from .installed_runtime_admission import InstalledRuntimeBinding
        runtime = getattr(self.authority, "_installed_runtime", None)
        return (type(runtime) is InstalledRuntimeBinding
                and APPEND_REFERENCE_FORMAT in runtime.lifecycle.record.get("minimum_store_reader", ()))

    def _append_operation_bytes(self, request, response):
        raw = canonical(response)
        if not self._append_references_enabled():
            return request, raw
        reference = canonical({"schema_version": APPEND_REFERENCE_FORMAT,
            "run_id": response["run_id"], "revision": response["revision"],
            "checkpoint_record_sha256": response["checkpoint_record_sha256"],
            "request_sha256": hashlib.sha256(request).hexdigest(),
            "response_sha256": hashlib.sha256(raw).hexdigest()})
        return reference, reference

    def _insert(self, kind, record_id, payload, state):
        self.db.execute("INSERT INTO records (scope,kind,id,payload,state) VALUES (?,?,?,?,?)",
            (self._scope, kind, record_id, payload, state))

    def _checkpoint_refs_enabled(self):
        from .installed_runtime_admission import InstalledRuntimeBinding
        runtime = getattr(self.authority, "_installed_runtime", None)
        return (type(runtime) is InstalledRuntimeBinding
                and CHECKPOINT_CONTENT_FORMAT in runtime.lifecycle.record.get("minimum_store_reader", ()))

    def _revision_index_enabled(self):
        runtime = getattr(self.authority, '_installed_runtime', None)
        return runtime is not None and runtime.lifecycle.sqlite_state

    def _revision_rows(self, run_id, after=-1, through=None):
        revision_kind = REVISION_KIND + ':' + run_id
        event_kind = EVENT_KIND + ':' + run_id
        if through is not None:
            need(type(through) is int and through >= 0, 'MATERIAL_PIPELINE_CHECKPOINT_REVISION_REQUIRED')
        if self._revision_index_enabled():
            upper = '' if through is None else ' AND i.revision<=?'
            args = () if through is None else (through,)
            return self.db.execute(
                'SELECT r.id,r.payload,r.state,e.payload,e.state FROM mas_optimization_revisions_v1 i '
                'LEFT JOIN records r ON r.scope=i.scope AND r.kind=? AND r.id=CAST(i.revision AS TEXT) '
                'LEFT JOIN records e ON e.scope=i.scope AND e.kind=? AND e.id=CAST(i.revision AS TEXT) '
                'WHERE i.scope=? AND i.run_id=? AND i.revision>?'+upper+' ORDER BY i.revision',
                (revision_kind, event_kind, self._scope, run_id, after, *args))
        where, args = '', ()
        if after >= 0:
            where, args = ' AND (length(r.id),r.id)>(?,?)', (len(str(after)), str(after))
        if through is not None:
            where += ' AND (length(r.id),r.id)<=(?,?)'
            args += (len(str(through)), str(through))
        return self.db.execute(
            'SELECT r.id,r.payload,r.state,e.payload,e.state FROM records r LEFT JOIN records e '
            'ON e.scope=r.scope AND e.kind=? AND e.id=r.id WHERE r.scope=? AND r.kind=?' + where
            + ' ORDER BY length(r.id),r.id', (event_kind, self._scope, revision_kind, *args))

    def _revision_row(self, run_id, revision):
        return self.db.execute('SELECT r.id,r.payload,r.state,e.payload,e.state FROM records r LEFT JOIN records e '
            'ON e.scope=r.scope AND e.kind=? AND e.id=r.id WHERE r.scope=? AND r.kind=? AND r.id=?',
            (EVENT_KIND + ':' + run_id, self._scope, REVISION_KIND + ':' + run_id, str(revision))).fetchone()

    def _decode_revision(self, run_id, revision, row, previous, prior_checkpoint):
        number, raw, state, event_raw, event_state = row
        code = 'MATERIAL_PIPELINE_CHECKPOINT_CHAIN_CHANGED'
        need(number == str(revision) and state == 'IMMUTABLE_OPTIMIZATION_CHECKPOINT'
             and event_state == 'IMMUTABLE_OPTIMIZATION_EVENT', code)
        physical = _document(raw)
        if physical.get('schema_version') == CHECKPOINT_CONTENT_FORMAT:
            need(self._checkpoint_refs_enabled(), 'MATERIAL_PIPELINE_CHECKPOINT_CONTENT_READER_REQUIRED')
            need(revision > 0 and prior_checkpoint is not None
                 and set(physical) == {'schema_version','header','checkpoint','input_bundle_sha256',
                     'archive_added','archive_entered_search','logical_sha256'}, code)
            header, body = physical['header'], physical['checkpoint']
            bundle, archive = prior_checkpoint['input_bundle'], prior_checkpoint['archive']
            additions, entered = physical['archive_added'], physical['archive_entered_search']
            need(type(header) is dict and set(header) == {'run_id','revision','previous_sha256','event_sha256'}
                 and type(body) is dict and not {'input_bundle','archive'}.intersection(body)
                 and body.get('input_sha256') == physical['input_bundle_sha256'] == prior_checkpoint['input_sha256']
                 and type(additions) is dict and not additions.keys() & archive.keys()
                 and type(entered) is list and all(type(key) is str for key in entered)
                 and entered == sorted(set(entered)) and all(key in archive and type(archive[key]) is dict
                     and archive[key].get('entered_search') is False for key in entered), code)
            if previous is not None and previous[1] is not None:
                need(previous[1] == physical['input_bundle_sha256'], code)
            else:
                need(digest(bundle) == physical['input_bundle_sha256'], code)
            body = {**body, 'input_bundle': bundle, 'archive': {**archive, **additions}}
            for key in entered:
                body['archive'][key] = {**body['archive'][key], 'entered_search': True}
            logical = {'schema_version': CHECKPOINT_RECORD_SCHEMA, **header, 'checkpoint': body}
            logical_raw = canonical(logical)
            logical_sha = hashlib.sha256(logical_raw).hexdigest()
            need(logical_sha == physical['logical_sha256'], 'MATERIAL_PIPELINE_CHECKPOINT_LOGICAL_SHA_CHANGED')
            bundle_sha = physical['input_bundle_sha256']
        else:
            logical, logical_sha, logical_raw = physical, hashlib.sha256(raw).hexdigest(), raw
            bundle_sha = None
        need(set(logical) == {'schema_version','run_id','revision','previous_sha256','event_sha256','checkpoint'}
             and logical['schema_version'] == CHECKPOINT_RECORD_SCHEMA and logical['run_id'] == run_id
             and type(logical['revision']) is int and logical['revision'] == revision
             and logical['previous_sha256'] == (previous[0] if previous else None), code)
        event = _document(event_raw)
        need(event.get('schema_version') == 'mas-optimization-owner-event/1.0' and event['run_id'] == run_id
             and event['revision'] == revision and digest(event) == logical['event_sha256'],
             'MATERIAL_PIPELINE_CHECKPOINT_EVENT_CHANGED')
        return logical, (logical_sha, bundle_sha), event, len(logical_raw)

    def logical_revisions(self, run_id, through=None):
        """Existing Owner/held archive transaction only. Reconstruct a verified chain once."""
        previous = checkpoint = None
        for revision, row in enumerate(self._revision_rows(run_id, through=through)):
            logical, previous, event, _ = self._decode_revision(run_id, revision, row, previous, checkpoint)
            checkpoint = logical['checkpoint']
            yield logical, previous[0], event

    def read_checkpoint_identity(self, run_id, revision):
        """Read the exact historical revision SHA without mutating its run."""
        with self.mutex:
            self._authorize('read_optimization_journal')
            selected = None
            for logical, logical_sha, _ in self.logical_revisions(run_id, through=revision):
                if logical['revision'] == revision:
                    selected = logical_sha
            return selected

    def _read_tip(self, run_id, header_raw):
        # One verified run tip per original journal. The original single writer
        # appends immutable revisions. External commits invalidate the cache.
        generation, = self.db.execute('PRAGMA data_version').fetchone()
        writing = self.db.in_transaction
        indexed_tip = None
        if self._revision_index_enabled():
            from standalone_r1 import runtime_state
            indexed_tip = runtime_state.checkpoint_tip(self.db, self._scope, run_id)
            latest, = self.db.execute('SELECT MAX(revision) FROM mas_optimization_revisions_v1 '
                'WHERE scope=? AND run_id=?', (self._scope, run_id)).fetchone()
            need(indexed_tip is not None and indexed_tip['revision'] == latest,
                 'MATERIAL_PIPELINE_CHECKPOINT_TIP_INDEX_CHANGED')
        cached = getattr(self, '_verified_checkpoint_tip', None)
        previous = last = None
        base = -1
        if (cached is not None and cached[:3] == (run_id, header_raw, generation)
                and (cached[4][1] is None or self._checkpoint_refs_enabled())):
            _, _, _, candidate, pin, cached_raw, cached_event = cached
            base_row = self._revision_row(run_id, candidate['revision'])
            if base_row == (str(candidate['revision']), cached_raw, 'IMMUTABLE_OPTIMIZATION_CHECKPOINT',
                            cached_event, 'IMMUTABLE_OPTIMIZATION_EVENT'):
                previous, last, base = pin, candidate, candidate['revision']
                if indexed_tip is not None and indexed_tip == {'revision':base, 'sha256':pin[0]}:
                    return last, previous[0]
                if indexed_tip is None:
                    tip_row = self.db.execute('SELECT id FROM records WHERE scope=? AND kind=? '
                        'ORDER BY length(id) DESC,id DESC LIMIT 1',
                        (self._scope, REVISION_KIND + ':' + run_id)).fetchone()
                    if tip_row == (str(base),):
                        return last, previous[0]
            else:
                self._verified_checkpoint_tip = None
        tip_row = None
        for revision, row in enumerate(self._revision_rows(run_id, after=base), base + 1):
            last, previous, _, size = self._decode_revision(run_id, revision, row, previous,
                None if last is None else last['checkpoint'])
            tip_row = row
        need(last is not None, 'MATERIAL_PIPELINE_CHECKPOINT_CHAIN_MISSING')
        if indexed_tip is not None:
            need(indexed_tip == {'revision':last['revision'], 'sha256':previous[0]},
                 'MATERIAL_PIPELINE_CHECKPOINT_TIP_INDEX_CHANGED')
        if tip_row is not None:
            self._verified_checkpoint_tip = ((run_id, header_raw, generation, last, previous, tip_row[1], tip_row[3])
                if not writing and size + len(tip_row[1]) + len(tip_row[3]) <= MAX_CHECKPOINT_TIP_BYTES else None)
        return last, previous[0]

    def _checkpoint_physical_bytes(self, logical, raw, checkpoint_sha, previous_checkpoint):
        if previous_checkpoint is None or not self._checkpoint_refs_enabled():
            return raw
        current = logical['checkpoint']
        old_archive, archive = previous_checkpoint.get('archive'), current.get('archive')
        code = 'MATERIAL_PIPELINE_CHECKPOINT_ARCHIVE_NOT_APPEND_ONLY'
        # Historical unscoped journal clients can continue using the original encoding.
        if 'input_bundle' not in current and 'input_bundle' not in previous_checkpoint:
            return raw
        need(type(old_archive) is dict and type(archive) is dict and old_archive.keys() <= archive.keys(), code)
        frozen = current.get('input_sha256')
        need(frozen == previous_checkpoint.get('input_sha256') and current['input_bundle'] == previous_checkpoint['input_bundle']
             and digest(current['input_bundle']) == frozen, 'MATERIAL_PIPELINE_CHECKPOINT_FROZEN_INPUT_CHANGED')
        changed = [key for key in old_archive if old_archive[key] != archive[key]]
        need(all(type(old_archive[key]) is dict and old_archive[key].get('entered_search') is False
                 and {**old_archive[key], 'entered_search': True} == archive[key] for key in changed), code)
        return canonical({'schema_version': CHECKPOINT_CONTENT_FORMAT,
            'header': {key: logical[key] for key in ('run_id','revision','previous_sha256','event_sha256')},
            'checkpoint': {key: value for key, value in current.items() if key not in ('input_bundle','archive')},
            'input_bundle_sha256': frozen, 'archive_added': {key: archive[key] for key in archive.keys() - old_archive.keys()},
            'archive_entered_search': sorted(changed), 'logical_sha256': checkpoint_sha})



    def _load(self, run_id, *, allow_store_continuation=False):
        header = self.db.execute("SELECT payload FROM records WHERE scope=? AND kind=? AND id=?",
            (self._scope, RUN_KIND, run_id)).fetchone()
        if header is None:
            from mas_installed_product.backend.reviewed_material_store import _require_online_archive_identity
            _require_online_archive_identity(self.db, 'optimization_run', run_id, scope=self._scope)
        need(header is not None, "MATERIAL_PIPELINE_OPTIMIZATION_RUN_NOT_FOUND")
        header_raw = header[0]
        header = _document(header_raw)

        need(self._validate_input(header["input_sha256"]) == header["input_binding"],
             "MATERIAL_PIPELINE_SAVED_FROZEN_INPUT_BINDING_CHANGED")
        last, previous = self._read_tip(run_id, header_raw)
        if header['owner_binding']!=self._owner_binding:
            runtime=getattr(self.authority,'_installed_runtime',None)
            need(not self.fixture_only and runtime is not None,
                'MATERIAL_PIPELINE_SAVED_OWNER_BINDING_CHANGED')
            operation=self._operation(CREATE_OP,header['request_id'])
            need(operation is not None,'MATERIAL_PIPELINE_ORIGINAL_OPTIMIZATION_CREATION_REQUIRED')
            request,response=map(_document,operation)
            need(request['request_id']==header['request_id'] and request['input_sha256']==header['input_sha256']
                and 'mas-optimization-run:sha256:'+digest(request)==header['run_id']
                and response['run_id']==header['run_id'] and response['revision']==0
                and request['initial_checkpoint']['input_bundle']==last['checkpoint']['input_bundle'],
                'MATERIAL_PIPELINE_ORIGINAL_OPTIMIZATION_CREATION_CHANGED')
            runtime.verify_saved_optimization_binding(entry=self.entry,capability=self.capability,
                header=header,checkpoint=last['checkpoint'],allow_store_continuation=allow_store_continuation)
        return header, last, previous

    def _append(self, run_id, revision, checkpoint, event, previous, previous_checkpoint=None):
        event_raw = canonical({"schema_version": "mas-optimization-owner-event/1.0",
            "run_id": run_id, "revision": revision, "event": event})
        logical = {"schema_version": CHECKPOINT_RECORD_SCHEMA,
            "run_id": run_id, "revision": revision, "checkpoint": checkpoint,
            "previous_sha256": previous, "event_sha256": hashlib.sha256(event_raw).hexdigest()}
        raw = canonical(logical)
        logical_sha = hashlib.sha256(raw).hexdigest()
        physical = self._checkpoint_physical_bytes(logical, raw, logical_sha, previous_checkpoint)
        self._insert(REVISION_KIND + ":" + run_id, str(revision), physical, "IMMUTABLE_OPTIMIZATION_CHECKPOINT")
        self._insert(EVENT_KIND + ":" + run_id, str(revision), event_raw, "IMMUTABLE_OPTIMIZATION_EVENT")
        if self._revision_index_enabled():
            from standalone_r1 import runtime_state
            self.db.execute('INSERT INTO mas_optimization_revisions_v1 VALUES (?,?,?)',
                            (self._scope, run_id, revision))
            runtime_state.checkpoint_tip(self.db, self._scope, run_id,
                                         advance={'revision':revision, 'sha256':logical_sha})
        return {"run_id": run_id, "revision": revision, "checkpoint": checkpoint,
            "checkpoint_record_sha256": logical_sha}

    def read_created_request(self, request_id):
        """Recover the same saved creation before any new input preparation."""
        with self.mutex:
            self._authorize("read_optimization_journal")
            existing=self._operation(CREATE_OP,request_id)
            if existing is None:return None
            request,response=map(_document,existing)
            saved=self.read(response['run_id'])
            need(request['initial_checkpoint'].get('input_bundle',{}).get('execution_scope') in ('external_wall_example','component'),
                'EXACT_EXTERNAL_WALL_EXAMPLE_CREATION_REQUIRED')
            return saved

    def create_once(self, request_id, input_sha256, checkpoint):
        need(type(request_id) is str and bool(request_id), "MATERIAL_PIPELINE_EXPLICIT_RUN_REQUEST_REQUIRED")
        checkpoint = self._checkpoint(checkpoint)
        need("input_sha256" not in checkpoint or checkpoint["input_sha256"] == input_sha256,
             "MATERIAL_PIPELINE_CHECKPOINT_INPUT_BINDING_CHANGED")
        with self.mutex:
            self._authorize("create_optimization_journal")
            input_binding = self._validate_input(input_sha256)
            request = canonical({"request_id": request_id, "input_sha256": input_sha256,
                "initial_checkpoint": checkpoint})
            existing = self._operation(CREATE_OP, request_id)
            if existing is not None:
                need(existing[0] == request, "MATERIAL_PIPELINE_CREATE_IDEMPOTENCY_CONFLICT")
                response = _document(existing[1])
                self._load(response["run_id"])
                return response
            run_id = "mas-optimization-run:sha256:" + hashlib.sha256(request).hexdigest()
            with self._transaction(self.owner):
                self._insert(RUN_KIND, run_id, canonical({"schema_version": "mas-optimization-owner-binding/1.0",
                    "run_id": run_id, "input_sha256": input_sha256, "input_binding": input_binding,
                    "owner_binding": self._owner_binding, "request_id": request_id,
                    "fixture_only": self.fixture_only}), "IMMUTABLE_OPTIMIZATION_BINDING")
                response = self._append(run_id, 0, checkpoint, {"event_type": "optimization_created"}, None)
                self.db.execute("INSERT INTO operations (scope,op,key,request,response) VALUES (?,?,?,?,?)",
                    (self._scope, CREATE_OP, request_id, request, canonical(response)))
            self._guard()
            return response

    def read(self, run_id):
        with self.mutex:
            self._authorize("read_optimization_journal")
            _, last, record_hash = self._load(run_id, allow_store_continuation=True)
            return {"run_id": run_id, "revision": last["revision"], "checkpoint": deepcopy(last["checkpoint"]),
                "checkpoint_record_sha256": record_hash}

    def saved_publication_ids(self, input_sha256):
        """Read saved IDs at startup, confined to the current Owner/input binding.

        This queries only this extension's immutable kinds on the already-open
        Store. It neither constructs a Store nor runs/retries a saved operation.
        Every returned ID is replayed through its normal qualified read path.
        """
        require_hash(input_sha256)
        with self.mutex:
            self._guard()
            policy = self.authority.policy
            matches = {}
            for name in ("accepted_lifecycle_inputs", "accepted_optimization_inputs"):
                rows = [row for row in policy.get(name, [])
                    if row.get("input_sha256") == input_sha256 and
                       row.get("owner_scope") == self.entry.project["scope"]]
                need(len(rows) <= 1, "MATERIAL_PIPELINE_AMBIGUOUS_RESTORE_INPUT_BINDING")
                matches[name] = bool(rows)
            need(any(matches.values()), "MATERIAL_PIPELINE_EXACT_RESTORE_INPUT_UNBOUND")
            result = {"lifecycle_record_ids": [], "optimization_run_ids": []}
            for policy_name, kind, operation, field in (
                ("accepted_lifecycle_inputs", DIAGNOSTIC_KIND, "read_lifecycle_diagnostic", "lifecycle_record_ids"),
                ("accepted_optimization_inputs", RUN_KIND, "read_optimization_journal", "optimization_run_ids")):
                if not matches[policy_name]:
                    continue
                self._authorize(operation)
                rows = self.db.execute("SELECT id,payload FROM records WHERE scope=? AND kind=? ORDER BY id",
                    (self._scope, kind)).fetchall()
                for record_id, raw in rows:
                    header = _document(raw)
                    if header.get("input_sha256") != input_sha256:
                        continue
                    if kind == DIAGNOSTIC_KIND:
                        self.read_lifecycle_diagnostic(record_id)
                    else:
                        self.read(record_id)
                    result[field].append(record_id)
            # One input cannot silently pick between different report contents.
            need(len(result["lifecycle_record_ids"]) <= 1,
                 "MATERIAL_PIPELINE_MULTIPLE_SAVED_DIAGNOSTICS_REQUIRE_NEW_INPUT_VERSION")
            self._guard()
            return result

    def append(self, run_id, expected_revision, checkpoint, event):
        checkpoint = self._checkpoint(checkpoint)
        need(type(event) is dict and type(event.get("event_type")) is str,
             "MATERIAL_PIPELINE_EXPLICIT_VERSIONED_EVENT_REQUIRED")
        need(type(expected_revision) is int and expected_revision >= 0,
             "MATERIAL_PIPELINE_EXPECTED_REVISION_REQUIRED")
        if not self.fixture_only:
            _no_fixture(event)
        request = canonical({"run_id": run_id, "expected_revision": expected_revision,
            "checkpoint": checkpoint, "event": event})
        operation_id = "optimization-checkpoint:sha256:" + hashlib.sha256(request).hexdigest()
        with self.mutex:
            operation = "cancel_optimization_journal" if event["event_type"] == "optimization_cancelled" else "append_optimization_checkpoint"
            self._authorize(operation)
            # Original Owner and predecessor admission require a connection outside a transaction.
            generation = self.db.execute('PRAGMA data_version').fetchone()
            header, qualified, previous = self._load(run_id)
            header_raw = canonical(header)
            with self._transaction(self.owner):
                need(self.db.execute('PRAGMA data_version').fetchone() == generation,
                     'MATERIAL_PIPELINE_CHECKPOINT_REVISION_CONFLICT')
                saved_header = self.db.execute('SELECT payload FROM records WHERE scope=? AND kind=? AND id=?',
                    (self._scope, RUN_KIND, run_id)).fetchone()
                need(saved_header == (header_raw,), 'MATERIAL_PIPELINE_CHECKPOINT_REVISION_CONFLICT')
                current, current_sha = self._read_tip(run_id, header_raw)
                need(current['revision'] == qualified['revision'] and current_sha == previous,
                     'MATERIAL_PIPELINE_CHECKPOINT_REVISION_CONFLICT')
                need("input_sha256" not in checkpoint or checkpoint["input_sha256"] == header["input_sha256"],
                     "MATERIAL_PIPELINE_CHECKPOINT_INPUT_BINDING_CHANGED")
                need("input_sha256" not in event or event["input_sha256"] == header["input_sha256"],
                     "MATERIAL_PIPELINE_EVENT_INPUT_BINDING_CHANGED")
                existing = self._operation(APPEND_OP, operation_id)
                if existing is not None:
                    need(existing[0] == request, "MATERIAL_PIPELINE_APPEND_IDEMPOTENCY_CONFLICT")
                    return _document(existing[1])
                need(current["revision"] == expected_revision, "MATERIAL_PIPELINE_CHECKPOINT_REVISION_CONFLICT")
                response = self._append(run_id, expected_revision + 1, checkpoint, event, previous, current["checkpoint"])
                stored_request, stored_response = self._append_operation_bytes(request, response)
                self.db.execute("INSERT INTO operations (scope,op,key,request,response) VALUES (?,?,?,?,?)",
                    (self._scope, APPEND_OP, operation_id, stored_request, stored_response))
            self._guard()
            return response

    def save_lifecycle_diagnostic(self, input_sha256, diagnostic, operation_id):
        """Persist one explicitly bound report without calculating or admitting."""
        require_hash(input_sha256)
        diagnostic = self._checkpoint(diagnostic)
        need(diagnostic.get("scientific_ready") is False and
             diagnostic.get("project_runtime_admission_created") is False,
             "MATERIAL_PIPELINE_DIAGNOSTIC_NOT_SCIENTIFIC_ADMISSION")
        need(type(operation_id) is str and bool(operation_id),
             "MATERIAL_PIPELINE_EXPLICIT_DIAGNOSTIC_OPERATION_REQUIRED")
        request = canonical({"input_sha256": input_sha256, "diagnostic": diagnostic})
        with self.mutex:
            self._authorize("save_lifecycle_diagnostic")
            rows = [row for row in self.authority.policy.get("accepted_lifecycle_inputs", [])
                if row.get("input_sha256") == input_sha256 and
                   row.get("owner_scope") == self.entry.project["scope"]]
            need(len(rows) == 1, "MATERIAL_PIPELINE_EXACT_LIFECYCLE_INPUT_UNBOUND")
            old = self._operation("material_pipeline_r1_save_diagnostic", operation_id)
            if old is not None:
                need(old[0] == request, "MATERIAL_PIPELINE_DIAGNOSTIC_IDEMPOTENCY_CONFLICT")
                return _document(old[1])
            record_id = "mas-lifecycle-diagnostic:sha256:" + hashlib.sha256(request).hexdigest()
            payload = canonical({"schema_version": "mas-lifecycle-owner-diagnostic/1.0",
                "record_id": record_id, "input_sha256": input_sha256,
                "input_binding": rows[0], "owner_binding": self._owner_binding,
                "diagnostic": diagnostic, "fixture_only": self.fixture_only})
            response = {"record_id": record_id, "record_sha256": hashlib.sha256(payload).hexdigest(),
                "input_sha256": input_sha256, "owning_store": "original",
                "scientific_ready": False, "project_runtime_admission_created": False}
            with self._transaction(self.owner):
                existing = self.db.execute("SELECT payload FROM records WHERE scope=? AND kind=? AND id=?",
                    (self._scope, DIAGNOSTIC_KIND, record_id)).fetchone()
                need(existing is None or existing[0] == payload,
                     "MATERIAL_PIPELINE_IMMUTABLE_DIAGNOSTIC_CONFLICT")
                if existing is None:
                    self._insert(DIAGNOSTIC_KIND, record_id, payload, "IMMUTABLE_LIFECYCLE_DIAGNOSTIC")
                self.db.execute("INSERT INTO operations (scope,op,key,request,response) VALUES (?,?,?,?,?)",
                    (self._scope, "material_pipeline_r1_save_diagnostic", operation_id, request, canonical(response)))
            self._guard()
            return response

    def read_lifecycle_diagnostic(self, record_id):
        with self.mutex:
            self._authorize("read_lifecycle_diagnostic")
            row = self.db.execute("SELECT payload FROM records WHERE scope=? AND kind=? AND id=?",
                (self._scope, DIAGNOSTIC_KIND, record_id)).fetchone()
            need(row is not None, "MATERIAL_PIPELINE_DIAGNOSTIC_NOT_FOUND")
            value = _document(row[0])
            if value["owner_binding"] != self._owner_binding:
                self.authority.verify_saved_lifecycle_diagnostic_binding(
                    entry=self.entry, capability=self.capability, saved_record=value,
                    record_sha256=hashlib.sha256(row[0]).hexdigest())
            require_hash(value["input_sha256"])
            current = [item for item in self.authority.policy.get("accepted_lifecycle_inputs", [])
                if item.get("input_sha256") == value["input_sha256"] and
                   item.get("owner_scope") == self.entry.project["scope"]]
            need(current == [value["input_binding"]],
                 "MATERIAL_PIPELINE_DIAGNOSTIC_INPUT_BINDING_CHANGED")
            return {**value, "record_sha256": hashlib.sha256(row[0]).hexdigest()}

    def read_lifecycle_operation(self, operation_id, input_sha256, diagnostic_sha256):
        """Resolve an uncertain original response without repeating its write."""
        need(type(operation_id) is str and bool(operation_id),
             "MATERIAL_PIPELINE_EXPLICIT_DIAGNOSTIC_OPERATION_REQUIRED")
        require_hash(input_sha256)
        require_hash(diagnostic_sha256)
        with self.mutex:
            self._authorize("read_lifecycle_diagnostic")
            row = self._operation("material_pipeline_r1_save_diagnostic", operation_id)
            if row is None:
                return {"status": "unknown", "retry_authorized": False}
            request, response = _document(row[0]), _document(row[1])
            need(request.get("input_sha256") == input_sha256 and
                 digest(request.get("diagnostic")) == diagnostic_sha256,
                 "MATERIAL_PIPELINE_DIAGNOSTIC_OPERATION_CONTENT_CONFLICT")
            saved = self.read_lifecycle_diagnostic(response["record_id"])
            need(saved["record_sha256"] == response["record_sha256"] and
                 saved["input_sha256"] == input_sha256 and
                 digest(saved["diagnostic"]) == diagnostic_sha256,
                 "MATERIAL_PIPELINE_DIAGNOSTIC_OPERATION_RESULT_CHANGED")
            return {"status": "recorded", "retry_authorized": False, "result": response}

