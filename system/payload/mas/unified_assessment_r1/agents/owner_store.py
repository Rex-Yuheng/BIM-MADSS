"""Append-only agent runs on the already-open original Owner connection.

This module opens no connection and creates no table. Production construction
requires the exact owning admission class, its object capability and the genuine
existing baseline entry. Persistence permission is not scientific qualification.
The serial Owner thread retains every original resource and transaction.
"""
from __future__ import annotations
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
import hashlib
import json
import sqlite3
import sys
import threading
from .contracts import DECISION_POLICY_VERSION, ContractViolation, EVENT_SCHEMA, RUN_STATUSES, STATE_SCHEMA, canonical_json, hash_required, json_clone, text_required, validate_command, validate_revision_projection
from .roles import ROLE_IDS, registry_for
from .policy import autonomous, is_six
RUN_KIND = 'eight_agent_runtime_r1_run_binding'
REVISION_KIND = 'eight_agent_runtime_r1_run_revision'
EVENT_KIND = 'eight_agent_runtime_r1_run_event'
PUBLICATION_TAIL_KIND = 'eight_agent_runtime_r1_publication_tail'
PUBLICATION_TAIL_SCHEMA = 'mas-agent-run-publication-tail/1.0'
RETIRED_PUBLICATION_SCHEMA = 'mas-retired-canonical-role-publication/1.0'
WORKFLOW_REFERENCE = 'mas-canonical-path-b-workflow-reference/1.0'
ROLE_DISPLAY_FIELDS = ('task_status', 'result_status', 'decision', 'reason', 'dependencies', 'input_fingerprint')
ROLE_STATE_FIELDS = ('schema_version', 'run_id', 'revision', 'task_status', 'metrics', 'requests')
DISPLAY_DIAGNOSTIC_ROLES = ('social_assessment', 'constraint_evidence_quality', 'explanation')
COMPACT_DIAGNOSTIC_SCHEMA = 'mas-agent-diagnostic/1.1'
CREATE_OPERATION = 'eight_agent_runtime_r1_create'
UPDATE_OPERATION = 'eight_agent_runtime_r1_append'
RUN_RECORD_SCHEMA = 'mas-agent-run-owner-binding/1.0'
DELTA_RUN_RECORD_SCHEMA = 'mas-agent-run-owner-binding/1.1'
REVISION_SCHEMA = 'mas-agent-run-owner-revision/1.0'
DELTA_REVISION_SCHEMA = 'mas-agent-run-owner-revision-delta/1.0'
CHECKPOINT_INTERVAL = 32
TERMINAL_STATUSES = frozenset({'completed', 'cancelled', 'failed'})
EVENT_RECORD_SCHEMA = 'mas-agent-run-owner-event/1.0'
APPEND_REQUEST_SCHEMA = 'mas-agent-run-owner-append-request-ref/1.0'
LEGACY_APPEND_REQUEST_SCHEMA = 'mas-agent-run-owner-legacy-append-request-ref/1.0'
RUN_RECORD_STATE = 'IMMUTABLE_AGENT_RUN_BINDING'
REVISION_STATE = 'IMMUTABLE_AGENT_RUN_REVISION'
EVENT_STATE = 'IMMUTABLE_AGENT_RUN_EVENT'
ACTIVE_STATUSES = frozenset({'pending', 'running', 'waiting'})
CONTEXT_FIELDS = frozenset({'context_id', 'context_ref', 'context_sha256', 'assessment_context_id', 'assessment_context_ref', 'assessment_context_sha256', 'project_context_id', 'project_context_ref', 'input_sha256', 'freeze_id', 'freeze_ref', 'assessment_session_id', 'workflow_path', 'instance_refs'})

class OwnerStoreError(ContractViolation):
    """Typed persistence refusal, without repairing authority or saved history."""

class LegacyAppendCellBudget(OwnerStoreError):
    """An exact run exceeds the selected maintenance materialization budget."""

def _need(condition, code):
    if not condition:
        raise OwnerStoreError(code)

def _canonical(value):
    try:
        return canonical_json(value).encode('utf-8')
    except UnicodeError as error:
        raise OwnerStoreError('EIGHT_AGENT_UTF8_JSON_REQUIRED') from error

def _sha(raw):
    return hashlib.sha256(raw).hexdigest()

def _encode_saved_json(value):
    # SQLite rows have already been decoded to plain JSON, including delta operands.
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')

def _document(raw, *, canonical=False):
    _need(type(raw) is bytes and bool(raw), 'EIGHT_AGENT_SAVED_JSON_BYTES_REQUIRED')
    if canonical:
        try:
            value = json.loads(raw.decode('utf-8'))
            if _encode_saved_json(value) == raw:
                return value  # A canonical round trip also excludes duplicate keys.
        except ValueError:
            pass  # The strict decoder below reports the original refusal code.

    def pairs(items):
        result = {}
        for key, value in items:
            _need(key not in result, 'EIGHT_AGENT_DUPLICATE_JSON_KEY')
            result[key] = value
        return result

    def invalid(_):
        raise OwnerStoreError('EIGHT_AGENT_NONFINITE_JSON_NUMBER')
    try:
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=pairs, parse_constant=invalid)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise OwnerStoreError('EIGHT_AGENT_SAVED_JSON_INVALID') from error
    encoded = _canonical(value)
    _need(not canonical or encoded == raw, 'EIGHT_AGENT_SAVED_CANONICAL_BYTES_CHANGED')
    return value

def _pin(value):
    _need(type(value) is dict and set(value) == {'relative_path', 'bytes', 'sha256'}, 'EIGHT_AGENT_EXACT_OWNER_REFERENCE_REQUIRED')
    path = value['relative_path']
    _need(type(path) is str and bool(path) and ('\\' not in path) and (not path.startswith('/')) and (':' not in path) and all((part not in {'', '.', '..'} for part in path.split('/'))), 'EIGHT_AGENT_OWNER_RELATIVE_REFERENCE_REQUIRED')
    _need(type(value['bytes']) is int and value['bytes'] > 0, 'EIGHT_AGENT_OWNER_REFERENCE_BYTE_COUNT_REQUIRED')
    hash_required(value['sha256'], 'EIGHT_AGENT_OWNER_REFERENCE_HASH_REQUIRED')

def _no_fixture(value):
    if type(value) is dict:
        for key, child in value.items():
            if key in {'fixture_only', 'test_only', 'synthetic_fixture', 'is_fixture'}:
                _need(child is False, 'EIGHT_AGENT_PRODUCTION_FIXTURE_REFUSED')
            if key in {'evidence_class', 'schema_version'} and type(child) is str:
                _need('fixture' not in child.lower() and 'synthetic' not in child.lower(), 'EIGHT_AGENT_PRODUCTION_FIXTURE_REFUSED')
            _no_fixture(child)
    elif type(value) is list:
        for child in value:
            _no_fixture(child)

def _run_kind(prefix, run_id):
    return prefix + ':' + _sha(_canonical(run_id))

def _context(state):
    return {key: state[key] for key in CONTEXT_FIELDS if key in state}

def _append_request_ref(request, run_id, expected_revision, operation_id, revision_raw, event_sha256,
                        *, schema=APPEND_REQUEST_SCHEMA):
    """Pin the logical request while its full state and event stay in the audit chain."""
    return _canonical({'schema_version': schema, 'run_id': run_id,
        'expected_revision': expected_revision, 'operation_id': operation_id, 'request_sha256': _sha(request),
        'state_record_sha256': _sha(revision_raw), 'event_record_sha256': event_sha256})


def _publication_tail_payload(run_id, revision, raw):
    return _canonical({'schema_version': PUBLICATION_TAIL_SCHEMA, 'run_id': run_id,
                       'revision': revision, 'state_record_sha256': _sha(raw)})


def workflow_reference(state):
    return {'schema_version': WORKFLOW_REFERENCE, 'run_id': state['run_id'], 'revision': state['revision'],
            'command_sha256': _sha(_canonical(state['command'])), 'state_sha256': _sha(_canonical(state))}


def _retired_role_projection(state, *, verifying=False):
    fields = ROLE_STATE_FIELDS + (('completion_status',) if 'completion_status' in state else ())
    roles = {role_id: {key: role[key] for key in ROLE_DISPLAY_FIELDS if key in role}
             for role_id, role in state['roles'].items()}
    diagnostic_roles = (('project_bim_context', 'social_assessment', 'explanation')
                        if is_six(state['command']) else DISPLAY_DIAGNOSTIC_ROLES)
    for role_id in diagnostic_roles:
        role = state['roles'][role_id]
        selected = next((ref for ref in role.get('adopted_result_refs', ())
                         if ref.get('kind') == 'deterministic_diagnostic'), None)
        if selected is not None:
            payload = selected.get('payload') or {}
            _need(type(payload) is dict and _sha(_canonical(payload)) == selected.get('sha256'),
                  'EIGHT_AGENT_RETIRED_DIAGNOSTIC_REFERENCE_REQUIRED')
            if payload.get('schema_version') == COMPACT_DIAGNOSTIC_SCHEMA:
                if verifying:
                    evidence = role.get('retained_diagnostic_evidence')
                else:
                    from .contracts import diagnostic_evidence
                    evidence = diagnostic_evidence(role, selected)
                _need(type(evidence) is dict and _sha(_canonical(evidence)) == payload.get('input_sha256'),
                      'EIGHT_AGENT_RETIRED_DIAGNOSTIC_EVIDENCE_REQUIRED')
                roles[role_id]['retained_diagnostic_evidence'] = evidence
            else:
                _need(type(payload.get('evidence')) is dict,
                      'EIGHT_AGENT_RETIRED_DIAGNOSTIC_EVIDENCE_REQUIRED')
            roles[role_id]['adopted_result_refs'] = [selected]
    return {**{key: state[key] for key in fields}, 'command': state['command'], 'roles': roles}


def _same_value(old, new):
    if old is new:
        return True
    if type(old) is not type(new):
        return False
    if type(new) is dict:
        return old.keys() == new.keys() and all(_same_value(old[key], new[key]) for key in new)
    if type(new) is list:
        return len(old) == len(new) and all(_same_value(a, b) for a, b in zip(old, new))
    # JSON preserves the sign of zero and the exact numeric type.
    return old == new and (type(new) is not float or new != 0 or repr(old) == repr(new))

def _delta(old, new):
    changes = {key: ['remove'] for key in old.keys() - new.keys()}
    for key, value in new.items():
        if key not in old:
            changes[key] = ['set', value]
        elif type(value) is dict and type(old[key]) is dict:
            nested = _delta(old[key], value)
            if nested:
                changes[key] = ['object', nested]
        elif not _same_value(old[key], value):
            changes[key] = ['set', value]
    return changes

def _apply_delta(previous, changes):
    _need(type(previous) is dict and type(changes) is dict and bool(changes), 'EIGHT_AGENT_REVISION_DELTA_INTEGRITY')
    result = dict(previous)
    for key, change in changes.items():
        _need(type(change) is list and bool(change), 'EIGHT_AGENT_REVISION_DELTA_INTEGRITY')
        if change == ['remove'] and key in previous:
            result.pop(key)
        elif len(change) == 2 and change[0] == 'set':
            _need(key not in previous or (not _same_value(previous[key], change[1])
                and not (type(previous[key]) is dict and type(change[1]) is dict)), 'EIGHT_AGENT_REVISION_DELTA_INTEGRITY')
            result[key] = change[1]
        elif len(change) == 2 and change[0] == 'object':
            result[key] = _apply_delta(previous.get(key), change[1])
        else:
            raise OwnerStoreError('EIGHT_AGENT_REVISION_DELTA_INTEGRITY')
    return result

def _checkpoint(state):
    return state['revision'] % CHECKPOINT_INTERVAL == 0 or state['task_status'] in TERMINAL_STATUSES


@dataclass
class _ValidatedChain:
    latest: dict
    identity: dict
    event_ids: set
    last_raw: bytes


class OriginalOwnerRunStore:
    """RunStore protocol borrowing the exact original Owner and freeze entry.

    Each revision, event and idempotency response is immutable. Reads validate
    the complete contiguous chain; recovery does not append or repair anything.
    The owning lifespan explicitly decides when the coordinator may resume.
    """

    def _validate_state(self, state, command, run_id, revision, *, identity=None):
        _need(type(state) is dict and state.get('schema_version') == STATE_SCHEMA and (state.get('run_id') == run_id) and (type(state.get('revision')) is int) and (state['revision'] == revision) and (_canonical(state.get('command')) == _canonical(command)), 'EIGHT_AGENT_RUN_STATE_IDENTITY_OR_REVISION_MISMATCH')
        _need(state.get('task_status') in RUN_STATUSES and type(state.get('roles')) is dict and (set(state['roles']) == set(registry_for(state['command']))) and all((type(value) is dict for value in state['roles'].values())) and (type(state.get('requests')) is list) and (type(state.get('metrics')) is dict) and (type(state.get('result_refs')) is list), 'EIGHT_AGENT_COMPLETE_RUN_STATE_REQUIRED')
        if identity is not None:
            _need(_canonical(_context(state)) == _canonical(identity), 'EIGHT_AGENT_IMMUTABLE_CONTEXT_CHANGED')
        registry=registry_for(command)
        _need(all(state['roles'][role].get('role_id')==role and
            state['roles'][role].get('responsibility_ids')==list(registry[role].responsibility_ids)
            for role in registry),'EIGHT_AGENT_ROLE_CONTRACT_MISMATCH')
        validate_revision_projection(state)
        if not self._fixture_only:
            _no_fixture(state)

    def _event(self, event, run_id, revision):
        _need(type(event) is dict and event.get('schema_version') == EVENT_SCHEMA, 'EIGHT_AGENT_EVENT_SCHEMA_REQUIRED')
        text_required(event.get('event_id'), 'EIGHT_AGENT_EVENT_ID_REQUIRED')
        text_required(event.get('event_type'), 'EIGHT_AGENT_EVENT_TYPE_REQUIRED')
        _need(event.get('run_id', run_id) == run_id and event.get('revision', revision) == revision, 'EIGHT_AGENT_EVENT_RUN_OR_REVISION_MISMATCH')
        _need('revision' not in event or type(event['revision']) is int, 'EIGHT_AGENT_EVENT_RUN_OR_REVISION_MISMATCH')
        if not self._fixture_only:
            _no_fixture(event)

    def _operation(self, operation, key):
        limit = getattr(self,'_legacy_append_cell_limit',None)
        if limit is not None:
            sizes = self.db.execute('SELECT length(request),length(response) FROM operations '
                'WHERE scope=? AND op=? AND key=?',(self.scope,operation,key)).fetchone()
            if sizes is not None and max(size or 0 for size in sizes) > limit:
                raise LegacyAppendCellBudget('LEGACY_SUCCESSOR_ORIGINAL_OPERATION_CELL_BUDGET')
        row = self.db.execute('SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?', (self.scope, operation, key)).fetchone()
        if row is None:
            self._require_online_archive_identity('role_create' if operation == CREATE_OPERATION else 'role_append', key)
        return row

    def _require_online_archive_identity(self, kind, identity):
        if getattr(self,'_audit_boundary',None) is not None:
            # A missing original role member cannot establish a complete migration chain.
            raise OwnerStoreError('EIGHT_AGENT_HISTORICAL_AUDIT_ORIGINAL_MEMBER_MISSING')
        self.entry.namespace.require_online_archive_identity(kind, identity, scope=self.scope)

    @property
    def archived_restore_error(self):
        return self.entry.namespace.archived_restore_error

    @staticmethod
    def _response(run_id, revision, raw, state=None):
        value = {'run_id': run_id, 'revision': revision, 'state_record_sha256': _sha(raw)}
        if state is not None and 'revision_projection_semantics' in state:
            value['adoption_snapshot_sha256'] = state['adoption_snapshot_sha256']
        return _canonical(value)

    @staticmethod
    def _coherent_event(state, event):
        if 'revision_projection_semantics' in state:
            _need((event.get('details') or {}).get('adoption_snapshot_sha256') == state['adoption_snapshot_sha256'], 'EIGHT_AGENT_EVENT_ADOPTION_SNAPSHOT_MISMATCH')

    def _record(self, kind, record_id, raw, state):
        self.db.execute('INSERT INTO records (scope,kind,id,payload,state) VALUES (?,?,?,?,?)', (self.scope, kind, record_id, raw, state))

    @staticmethod
    def _changes_model_display(state, event, previous):
        # Running progress remains available through the original run read and
        # progress observer. A model fragment represents a saved display revision.
        if previous is None:
            # A selected generation replaces any prior result shown during a genuine miss.
            return (':generation:' in state['command']['request_id']
                    or state['task_status'] != 'pending' or bool(state['result_refs'] or state['requests'])
                    or any(role.get('result_refs') for role in state['roles'].values()))
        if ('adoption_snapshot_sha256' not in state or 'adoption_snapshot_sha256' not in previous
                or event['event_type'] not in {'current_qualification_changed', 'role_dispatched',
                    'role_result', 'role_requested', 'role_waiting'}):
            return True
        terminal = TERMINAL_STATUSES
        return (state['task_status'] in terminal or previous['task_status'] in terminal
                or state['adoption_snapshot_sha256'] != previous['adoption_snapshot_sha256']
                or state['result_refs'] != previous['result_refs'] or state['requests'] != previous['requests']
                or any(role.get('result_refs') != old.get('result_refs')
                       or (role.get('task_status') != old.get('task_status')
                           and (role.get('task_status') in terminal or old.get('task_status') in terminal))
                       or ((role.get('dispatch') or {}).get('status') == 'unknown')
                           != ((old.get('dispatch') or {}).get('status') == 'unknown')
                       for role, old in ((state['roles'][role_id], previous['roles'][role_id]) for role_id in state['roles'])))

    def _append(self, run_id, state, event, operation_id, previous_raw, *, previous=None, delta_run=False):
        self._coherent_event(state, event)
        revision = state['revision']
        event_raw = _canonical({'schema_version': EVENT_RECORD_SCHEMA, 'run_id': run_id, 'revision': revision, 'event': event})
        event_sha256 = _sha(event_raw)
        identity = {'run_id': run_id, 'revision': revision, 'previous_sha256': None if previous_raw is None else _sha(previous_raw),
                    'event_sha256': event_sha256, 'operation_id': operation_id}
        if delta_run and not _checkpoint(state):
            raw = _canonical({**identity, 'schema_version': DELTA_REVISION_SCHEMA, 'changes': _delta(previous, state)})
        else:
            raw = _canonical({**identity, 'schema_version': REVISION_SCHEMA, 'state': state})
        self._record(_run_kind(REVISION_KIND, run_id), str(revision), raw, REVISION_STATE)
        self._record(_run_kind(EVENT_KIND, run_id), str(revision), event_raw, EVENT_STATE)
        self._write_publication_tail(run_id, revision, raw)
        marked = 0
        if not self._fixture_only and self._changes_model_display(state, event, previous):
            uid = state['command']['instance_refs'][0]['instance_id']
            marked = self.entry.namespace.mark_model_publication_change(self.project['scope'], uid)
        return raw, event_sha256, marked

    def _write_publication_tail(self, run_id, revision, raw):
        _need(self.db.in_transaction, 'EIGHT_AGENT_PUBLICATION_TAIL_ORIGINAL_TRANSACTION_REQUIRED')
        value = _publication_tail_payload(run_id, revision, raw)
        self.db.execute('INSERT INTO records VALUES (?,?,?,?,?) ON CONFLICT(scope,kind,id) '
                        'DO UPDATE SET payload=excluded.payload',
                        (self.scope, PUBLICATION_TAIL_KIND, run_id, value, 'CURRENT'))

    def _publication_tail(self, run_id, command, creation, delta_run):
        row = self._chain_member(PUBLICATION_TAIL_KIND, run_id)
        if row is None:
            return None
        value = _document(row[0], canonical=True)
        _need(row[1] == 'CURRENT' and type(value) is dict
              and set(value) == {'schema_version', 'run_id', 'revision', 'state_record_sha256'}
              and value['schema_version'] == PUBLICATION_TAIL_SCHEMA and value['run_id'] == run_id
              and type(value['revision']) is int and value['revision'] >= 0,
              'EIGHT_AGENT_PUBLICATION_TAIL_INTEGRITY')
        revision = value['revision']
        kind = _run_kind(REVISION_KIND, run_id)
        # This index-only count detects a stale pointer or a missing row,
        # independently of the point checks over the selected payload suffix.
        _need(self._chain_size(kind) == revision + 1, 'EIGHT_AGENT_PUBLICATION_TAIL_STALE')
        suffix = []
        expected = value['state_record_sha256']
        for index in range(revision, max(-1, revision - CHECKPOINT_INTERVAL), -1):
            member = self._chain_member(kind, index)
            _need(member is not None and member[1] == REVISION_STATE and _sha(member[0]) == expected,
                  'EIGHT_AGENT_PUBLICATION_TAIL_REVISION_INTEGRITY')
            snapshot = _document(member[0], canonical=True)
            is_delta = snapshot.get('schema_version') == DELTA_REVISION_SCHEMA
            field = 'changes' if is_delta else 'state'
            _need(set(snapshot) == {'schema_version', 'run_id', 'revision', field, 'previous_sha256',
                                   'event_sha256', 'operation_id'} and snapshot['run_id'] == run_id
                  and snapshot['revision'] == index and type(snapshot['revision']) is int
                  and (delta_run and is_delta or snapshot['schema_version'] == REVISION_SCHEMA),
                  'EIGHT_AGENT_PUBLICATION_TAIL_REVISION_INTEGRITY')
            suffix.append((index, member[0], snapshot, field))
            if not is_delta:
                break
            expected = snapshot['previous_sha256']
        _need(suffix[-1][3] == 'state', 'EIGHT_AGENT_PUBLICATION_TAIL_CHECKPOINT_REQUIRED')
        state = None
        identity = _context(creation['initial_state'])
        for index, raw, snapshot, field in reversed(suffix):
            state = _apply_delta(state, snapshot[field]) if field == 'changes' else snapshot[field]
            self._validate_state(state, command, run_id, index, identity=identity)
            _need(not delta_run or ((field == 'state') == _checkpoint(state)),
                  'EIGHT_AGENT_REVISION_CHECKPOINT_REQUIRED')
            operation = CREATE_OPERATION if index == 0 else UPDATE_OPERATION
            receipt = self.db.execute('SELECT response FROM operations WHERE scope=? AND op=? AND key=?',
                                      (self.scope, operation, snapshot['operation_id'])).fetchone()
            _need(receipt == (self._response(run_id, index, raw, state),),
                  'EIGHT_AGENT_PUBLICATION_TAIL_RECEIPT_INTEGRITY')
            if index == 0:
                _need(state == creation['initial_state'] and snapshot['operation_id'] == command['request_id']
                      and snapshot['previous_sha256'] is None, 'EIGHT_AGENT_CREATE_RECORD_INTEGRITY')
        return state

    def _chain_epoch(self):
        """Reuse only this connection's committed, unchanged parsed records.

        Never retain transaction reads: total_changes also counts rolled-back
        writes, but it cannot identify a rollback followed by another BEGIN.
        """
        db = self.db
        if not isinstance(db, sqlite3.Connection) or db.in_transaction:
            return None
        changes = db.total_changes
        data = db.execute('PRAGMA data_version').fetchone()[0]
        schema = db.execute('PRAGMA schema_version').fetchone()[0]
        if db.in_transaction or db.total_changes != changes:
            return None
        methods = tuple((getattr(getattr(self, name), '__func__', getattr(self, name)) for name in ('_validate_state', '_event', '_operation', '_response', '_coherent_event', '_creation_event')))
        return (db, self.scope, self.project_scope_raw, self._fixture_only, data, schema, changes, methods, _document, _canonical, _sha, validate_command, validate_revision_projection, _append_request_ref, _apply_delta, _same_value, _checkpoint, self._legacy_append_request_format())

    def _legacy_append_request_format(self):
        if getattr(self, '_audit_boundary', None) is not None:
            return self._audit_append_request_format
        installed = getattr(self._authority, '_installed_runtime', None)
        if installed is None:
            return None
        from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding
        _need(type(installed) is InstalledRuntimeBinding, 'EIGHT_AGENT_LEGACY_APPEND_GENUINE_INSTALLED_READER_REQUIRED')
        return installed.legacy_append_request_format(self)

    def _append_request_schema(self, command):
        if autonomous(command):
            return APPEND_REQUEST_SCHEMA
        return self._legacy_append_request_format()

    @contextmanager
    def _recovery_publication_handoff(self):
        """Only this recovery call owns detached publication bytes; no early read."""
        _need(getattr(self, '_recovery_publications', None) is None, 'EIGHT_AGENT_RECOVERY_PUBLICATION_SCOPE_ALREADY_ACTIVE')
        scope = {'store': self, 'entry': self.entry, 'db': self.db, 'scope': self.scope, 'project_scope_raw': self.project_scope_raw, 'thread': threading.get_ident(), 'owner_binding': _canonical(self._owner_binding), 'rows': {}, 'disabled': False}
        self._recovery_publications = scope

        def discard():
            scope['disabled'] = True
            scope['rows'].clear()
        try:
            yield discard
        finally:
            discard()
            self._recovery_publications = None

    def _retain_recovery_publication(self, run_id, loaded, events):
        scope = getattr(self, '_recovery_publications', None)
        if scope is None or scope['disabled']:
            return
        cached = self._validated_chain
        if cached is None or cached[0][0] != run_id or cached[1] is not loaded or (cached[0][2] is None):
            scope['disabled'] = True
            scope['rows'].clear()
            return
        raw = _canonical({'state': loaded.latest, 'events': events})
        # Never accumulate every run's full publication in a recovery scope.
        scope['rows'].clear()
        scope['rows'][run_id] = (cached[0][1], cached[0][2], raw, _sha(raw))

    def _read_recovery_publication(self, run_id, header_raw, epoch):
        scope = getattr(self, '_recovery_publications', None)
        if scope is None or scope['disabled']:
            return None
        _need(scope['store'] is self and scope['entry'] is self.entry and (scope['db'] is self.db) and (scope['scope'] == self.scope) and (scope['project_scope_raw'] == self.project_scope_raw) and (scope['thread'] == threading.get_ident()) and (scope['owner_binding'] == _canonical(self._owner_binding)), 'EIGHT_AGENT_RECOVERY_PUBLICATION_SCOPE_CHANGED')
        retained = scope['rows'].get(run_id)
        if retained is None:
            return None
        if epoch is None or retained[0] != header_raw or retained[1] != epoch:
            scope['disabled'] = True
            scope['rows'].clear()
            return None
        _need(type(retained[2]) is bytes and _sha(retained[2]) == retained[3], 'EIGHT_AGENT_RECOVERY_PUBLICATION_BYTES_CHANGED')
        publication = _document(retained[2])
        _need(type(publication) is dict and set(publication) == {'state', 'events'} and (publication['state'].get('run_id') == run_id) and (type(publication['events']) is list) and all((event.get('run_id') == run_id for event in publication['events'])), 'EIGHT_AGENT_RECOVERY_PUBLICATION_IDENTITY_CHANGED')
        return publication['state'], publication['events']

    def _chain_member(self, kind, revision):
        limit = getattr(self, '_legacy_append_cell_limit', None)
        if limit is not None:
            size = self.db.execute('SELECT length(payload) FROM records WHERE scope=? AND kind=? AND id=?',
                                   (self.scope, kind, str(revision))).fetchone()
            if size is not None and size[0] > limit:
                raise LegacyAppendCellBudget('LEGACY_SUCCESSOR_ORIGINAL_REVISION_CELL_BUDGET')
        return self.db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                               (self.scope, kind, str(revision))).fetchone()

    def _chain_size(self, kind):
        return self.db.execute('SELECT count(*) FROM records WHERE scope=? AND kind=?',
                               (self.scope, kind)).fetchone()[0]

    def _database_version(self):
        return (self.db.execute('PRAGMA data_version').fetchone()[0],
                self.db.execute('PRAGMA schema_version').fetchone()[0])

    def _event_member(self, run_id, index, row):
        _need(row is not None and row[1] == EVENT_STATE, 'EIGHT_AGENT_REVISION_SEQUENCE_OR_STATE_INTEGRITY')
        event_doc = _document(row[0], canonical=True)
        _need(type(event_doc) is dict and set(event_doc) == {'schema_version', 'run_id', 'revision', 'event'}
              and event_doc['schema_version'] == EVENT_RECORD_SCHEMA and event_doc['run_id'] == run_id
              and type(event_doc['revision']) is int and event_doc['revision'] == index,
              'EIGHT_AGENT_EVENT_RECORD_INTEGRITY')
        return event_doc['event']

    def _publication_events(self, run_id, kind, revision):
        # Full events are materialized only for the caller who requested them.
        return [dict(self._event_member(run_id, index, self._chain_member(kind, index)),
                     run_id=run_id, revision=index) for index in range(revision + 1)]

    def _load(self, run_id, *, operation='read_agent_run', assessment_binding_sink=None,
              owner_binding_sink=None, publication_only=False, committed_prefix=None,
              storage_schema_sink=None, revision=None, include_events=False, replay_operation=False,
              legacy_append_sink=None, publication_state_only=False, maintenance_tail=False,
              archived_publication_sink=None):
        from contextlib import nullcontext
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        installed = getattr(self._authority, "_installed_runtime", None)
        read_scope = installed.library_read_scope() if installed is not None and getattr(installed, "_library_read_scope", None) is None else nullcontext()
        with protected_admission_replay(), read_scope:
            epoch = self._chain_epoch()
            row = self.db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?', (self.scope, RUN_KIND, run_id)).fetchone()
            if row is None:
                if archived_publication_sink is None:
                    self._require_online_archive_identity('role_run', run_id)
                else:
                    # A verified cold alias is an ordinary publication outcome.
                    # Let the held Source checks exit normally before reporting it.
                    try:
                        self._require_online_archive_identity('role_run', run_id)
                    except self.archived_restore_error as error:
                        archived_publication_sink.append(error.with_traceback(None))
                if publication_only:
                    return None
            _need(row is not None, 'EIGHT_AGENT_RUN_NOT_FOUND')
            _need(type(row[0]) is bytes and row[1] == RUN_RECORD_STATE, 'EIGHT_AGENT_RUN_BINDING_INTEGRITY')
            header = _document(row[0], canonical=True)
            _need(type(header) is dict and set(header) == {'schema_version', 'run_id', 'create_request', 'owner_binding', 'command_binding', 'project_scope_sha256', 'fixture_only'} and (header['schema_version'] in (RUN_RECORD_SCHEMA, DELTA_RUN_RECORD_SCHEMA)) and (header['run_id'] == run_id) and (header['project_scope_sha256'] == _sha(self.project_scope_raw)) and (header['fixture_only'] is self._fixture_only), 'EIGHT_AGENT_RUN_BINDING_IDENTITY_MISMATCH')
            creation = header['create_request']
            _need(type(creation) is dict and set(creation) == {'command', 'initial_state'}, 'EIGHT_AGENT_CREATE_OPERATION_INTEGRITY')
            command = validate_command(creation['command'])
            compact_appends = autonomous(command)
            append_schema = self._append_request_schema(command)
            delta_run = header['schema_version'] == DELTA_RUN_RECORD_SCHEMA
            _need(not delta_run or compact_appends, 'EIGHT_AGENT_RUN_DELTA_POLICY_REQUIRED')
            _need(legacy_append_sink is None or not compact_appends and not delta_run,
                  'EIGHT_AGENT_LEGACY_APPEND_PROOF_REQUIRES_ORIGINAL_POLICY')
            if not self._fixture_only:
                self._authorize()
            current_command_binding = self._command_binding(command) if assessment_binding_sink is None else self._command_binding(command, assessment_binding_sink=assessment_binding_sink)
            historical_publication = (publication_only and assessment_binding_sink is not None and operation=='read_agent_run'
                and (header['owner_binding']!=self._owner_binding or header['command_binding']!=current_command_binding))
            if historical_publication:
                accepted=self._historical_publication_bindings(run_id,command,header['owner_binding'],header['command_binding'],current_command_binding)
                saved_owner,saved_command=accepted['owner_binding'],accepted['command_binding']
            else:
                saved_owner = self._binding(header['owner_binding'])
                saved_command = self._binding(header['command_binding'], command=command)
            _need({key: saved_command[key] for key in saved_owner} == saved_owner, 'EIGHT_AGENT_SAVED_COMMAND_OWNER_BINDING_MISMATCH')
            if not historical_publication and (saved_owner != self._owner_binding or saved_command != current_command_binding):
                _need(self._verify_saved is not None, 'EIGHT_AGENT_SAVED_RUN_NOT_EXACTLY_QUALIFIED')
                accepted = self._verify_saved(self._authority, self.entry, run_id, command, saved_owner, saved_command, operation, self._capability)
                _need(accepted == {'owner_binding': saved_owner, 'command_binding': saved_command}, 'EIGHT_AGENT_EXACT_SAVED_RUN_BINDING_REQUIRED')
            if owner_binding_sink is not None:
                owner_binding_sink.append(saved_owner)
            if storage_schema_sink is not None:
                storage_schema_sink.append(header['schema_version'])
            if publication_state_only:
                state = self._publication_tail(run_id, command, creation, delta_run)
                if state is not None:
                    self._authorize()
                    _need(epoch is not None and self._chain_epoch() == epoch,
                          'EIGHT_AGENT_STORE_CHANGED_DURING_CHAIN_READ')
                    return None, state, None
                _need(installed is None, 'EIGHT_AGENT_PUBLICATION_TAIL_REQUIRED')
            if legacy_append_sink is None and not maintenance_tail and revision is None and not historical_publication and publication_only and assessment_binding_sink is not None and (operation == 'read_agent_run'):
                recovered = self._read_recovery_publication(run_id, row[0], epoch)
                if recovered is not None:
                    if not self._fixture_only:
                        self._authorize()
                    _need(self._chain_epoch() == epoch, 'EIGHT_AGENT_STORE_CHANGED_DURING_CHAIN_READ')
                    return None, *recovered
            cached = getattr(self, '_validated_chain', None)
            key = (run_id, row[0], epoch)
            revision_kind, event_kind = _run_kind(REVISION_KIND, run_id), _run_kind(EVENT_KIND, run_id)
            if (legacy_append_sink is None and not maintenance_tail and not historical_publication and epoch is not None and cached is not None and cached[0] == key
                    and (revision is None or cached[1].latest['revision'] == revision) and self._chain_epoch() == epoch):
                chain = cached[1]
                events = self._publication_events(run_id, event_kind, chain.latest['revision']) if include_events else None
                if not self._fixture_only:
                    self._authorize()
                unchanged = self._chain_epoch() == epoch
                if not unchanged:
                    self._validated_chain = None
                _need(unchanged, 'EIGHT_AGENT_STORE_CHANGED_DURING_CHAIN_READ')
                return chain, chain.latest, events
            self._validated_chain = None
            identity = _context(creation['initial_state'])
            previous, state, selected = None, None, None
            events, seen_events = ([] if include_events else None), set()
            # Only our committed three-row append can extend a validated prefix.
            incremental = (legacy_append_sink is None and not historical_publication and not include_events and revision is None
                           and committed_prefix is not None and committed_prefix[0] == key)
            if incremental:
                prefix = committed_prefix[1]
                previous, state, seen_events = prefix.last_raw, prefix.latest, prefix.event_ids
                start = state['revision'] + 1
                stop = start + 1
            else:
                start, stop = 0, self._chain_size(revision_kind)
                _need(stop and stop == self._chain_size(event_kind), 'EIGHT_AGENT_STATE_EVENT_CHAIN_INCOMPLETE')
                _need(revision is None or revision < stop, 'EIGHT_AGENT_OPERATION_RESPONSE_INTEGRITY'
                      if replay_operation else 'EIGHT_AGENT_PUBLICATION_REVISION_NOT_FOUND')
            for index in range(start, stop):
                revision_row = self._chain_member(revision_kind, index)
                event_row = self._chain_member(event_kind, index)
                _need(revision_row is not None and revision_row[1] == REVISION_STATE,
                      'EIGHT_AGENT_REVISION_SEQUENCE_OR_STATE_INTEGRITY')
                event = self._event_member(run_id, index, event_row)
                snapshot = _document(revision_row[0], canonical=True)
                _need(type(snapshot) is dict, 'EIGHT_AGENT_REVISION_HASH_CHAIN_INTEGRITY')
                delta = snapshot.get('schema_version') == DELTA_REVISION_SCHEMA
                field = 'changes' if delta else 'state'
                _need(set(snapshot) == {'schema_version', 'run_id', 'revision', field, 'previous_sha256', 'event_sha256', 'operation_id'} and (delta_run and delta and state is not None or snapshot['schema_version'] == REVISION_SCHEMA) and (snapshot['run_id'] == run_id) and (snapshot['revision'] == index) and (type(snapshot['revision']) is int) and (snapshot['previous_sha256'] == (None if previous is None else _sha(previous))) and (snapshot['event_sha256'] == _sha(event_row[0])), 'EIGHT_AGENT_REVISION_HASH_CHAIN_INTEGRITY')
                state = _apply_delta(state, snapshot[field]) if delta else snapshot[field]
                self._validate_state(state, command, run_id, index, identity=identity)
                if delta_run:
                    _need(delta == (not _checkpoint(state)), 'EIGHT_AGENT_REVISION_CHECKPOINT_REQUIRED')
                self._event(event, run_id, index)
                self._coherent_event(state, event)
                _need(event['event_id'] not in seen_events, 'EIGHT_AGENT_EVENT_ID_CONFLICT')
                if not incremental:
                    seen_events.add(event['event_id'])
                if index == 0:
                    _need(state == creation['initial_state'] and snapshot['operation_id'] == command['request_id'] and (event == self._creation_event(command, run_id, state)), 'EIGHT_AGENT_CREATE_RECORD_INTEGRITY')
                    request, op = (_encode_saved_json(creation), CREATE_OPERATION)
                else:
                    requested_state = dict(state, revision=index - 1)
                    request = _encode_saved_json({'run_id': run_id, 'expected_revision': index - 1,
                                                  'new_state': requested_state, 'event': event})
                    op = UPDATE_OPERATION
                operation = self._operation(op, snapshot['operation_id'])
                request_matches = operation is not None and operation[0] == request
                if append_schema is not None and operation is not None and index > 0 and not request_matches:
                    request_matches = operation[0] == _append_request_ref(request, run_id, index - 1,
                        snapshot['operation_id'], revision_row[0], snapshot['event_sha256'], schema=append_schema)
                _need(request_matches and operation[1] == self._response(run_id, index, revision_row[0], state),
                      'EIGHT_AGENT_OPERATION_REQUEST_OR_RESPONSE_INTEGRITY')
                if legacy_append_sink is not None and index > 0:
                    reference = _append_request_ref(request, run_id, index - 1, snapshot['operation_id'],
                        revision_row[0], snapshot['event_sha256'], schema=LEGACY_APPEND_REQUEST_SCHEMA)
                    legacy_append_sink(snapshot['operation_id'], request, reference, operation[0] == request)
                if index == revision:
                    selected = state
                if events is not None and (revision is None or index <= revision):
                    events.append(dict(event, run_id=run_id, revision=index))
                previous = revision_row[0]
            if not self._fixture_only:
                self._authorize()
            if epoch is not None:
                _need(self._chain_epoch() == epoch, 'EIGHT_AGENT_STORE_CHANGED_DURING_CHAIN_READ')
            if incremental:
                seen_events.add(event['event_id'])
            chain = _ValidatedChain(state, identity, seen_events, previous)
            if epoch is not None and not maintenance_tail:
                self._validated_chain = (key, chain)
            return chain, state if revision is None else selected, events

    @staticmethod
    def _creation_event(command, run_id, state=None):
        details = {'request_id': command['request_id']}
        if state is not None and 'revision_projection_semantics' in state:
            details['adoption_snapshot_sha256'] = state['adoption_snapshot_sha256']
        return {'schema_version': EVENT_SCHEMA, 'run_id': run_id, 'event_type': 'run_created', 'event_id': _sha(_canonical({'run_id': run_id, 'event_type': 'run_created', 'details': details})), 'details': details}

    def create(self, command, initial_state):
        self.controller._permission("analyze_assessment")
        command = validate_command(command)
        _need(type(initial_state) is dict, 'EIGHT_AGENT_INITIAL_STATE_REQUIRED')
        state = json_clone(initial_state)
        run_id = state.setdefault('run_id', 'mas-agent-run:sha256:' + _sha(_canonical(command)))
        text_required(run_id, 'EIGHT_AGENT_RUN_ID_REQUIRED')
        state.setdefault('revision', 0)
        self._validate_state(state, command, run_id, 0)
        creation = {'command': command, 'initial_state': state}
        request = _canonical(creation)
        with self.mutex:
            self._authorize()
            command_binding = self._command_binding(command)
            old = self._operation(CREATE_OPERATION, command['request_id'])
            if old is not None:
                saved_request = _document(old[0], canonical=True)
                _need(type(saved_request) is dict and set(saved_request) == {'command', 'initial_state'} and (_canonical(saved_request['command']) == _canonical(command)) and (type(saved_request['initial_state']) is dict) and (saved_request['initial_state'].get('run_id') == run_id), 'EIGHT_AGENT_CREATE_IDEMPOTENCY_CONFLICT')
                _, result, _ = self._load(run_id, operation='create_agent_run')
            else:
                from .contracts import COMMAND_SCHEMA
                _need(command['schema_version']==COMMAND_SCHEMA or is_six(command),'LEGACY_AGENT_COMMAND_RECOVERY_ONLY')
                with self._transaction_guard(self.owner):
                    self._require_online_archive_identity('role_create', command['request_id'])
                    self._require_online_archive_identity('role_run', run_id)
                    _need(self.db.execute('SELECT 1 FROM records WHERE scope=? AND kind=? AND id=?', (self.scope, RUN_KIND, run_id)).fetchone() is None, 'EIGHT_AGENT_IMMUTABLE_RUN_ID_CONFLICT')
                    schema = DELTA_RUN_RECORD_SCHEMA if autonomous(command) else RUN_RECORD_SCHEMA
                    header = {'schema_version': schema, 'run_id': run_id, 'create_request': creation, 'owner_binding': self._owner_binding, 'command_binding': command_binding, 'project_scope_sha256': _sha(self.project_scope_raw), 'fixture_only': self._fixture_only}
                    self._record(RUN_KIND, run_id, _canonical(header), RUN_RECORD_STATE)
                    raw, _, _ = self._append(run_id, state, self._creation_event(command, run_id, state), command['request_id'], None)
                    self.db.execute('INSERT INTO operations (scope,op,key,request,response) VALUES (?,?,?,?,?)', (self.scope, CREATE_OPERATION, command['request_id'], request, self._response(run_id, 0, raw, state)))
                result = self._load(run_id, operation='create_agent_run')[1]
            self._same_original_store()
            return json_clone(result)

    def read(self, run_id):
        text_required(run_id, 'EIGHT_AGENT_RUN_ID_REQUIRED')
        with self.mutex:
            self._authorize()
            result = self._load(run_id)[1]
            self._same_original_store()
            return json_clone(result)

    def _inspect_legacy_append_requests(self, run_id, sink, *, max_cell_bytes):
        """Selected closed-copy maintenance: validate one historical chain, without dispatch."""
        text_required(run_id, 'EIGHT_AGENT_RUN_ID_REQUIRED')
        _need(type(max_cell_bytes) is int and 0 < max_cell_bytes <= 32*1024**2,
              'EIGHT_AGENT_MAINTENANCE_CELL_BOUND_REQUIRED')
        _need(self.db.execute('PRAGMA query_only').fetchone() == (1,), 'EIGHT_AGENT_MAINTENANCE_READ_ONLY_REQUIRED')
        with self.mutex:
            self._authorize()
            _need(getattr(self, '_publication_read_context', None) is None,
                  'CANONICAL_ROLE_PUBLICATION_CONTEXT_ALREADY_ACTIVE')
            self._publication_read_context = (threading.get_ident(), self.db, self.mutex, self.scope)
            self._legacy_append_cell_limit = max_cell_bytes
            try:
                _, state, _ = self._load(run_id, publication_only=True, assessment_binding_sink=[],
                                         legacy_append_sink=sink)
                _need(state is not None, 'EIGHT_AGENT_RUN_NOT_FOUND')
            finally:
                self._publication_read_context = None
                self._legacy_append_cell_limit = None
            self._authorize()

    @contextmanager
    def _maintenance_publication(self, run_id, max_cell_bytes):
        text_required(run_id, 'EIGHT_AGENT_RUN_ID_REQUIRED')
        _need(getattr(self, '_audit_boundary', None) is not None
              and self.db.execute('PRAGMA query_only').fetchone() == (1,),
              'EIGHT_AGENT_MAINTENANCE_READ_ONLY_REQUIRED')
        _need(type(max_cell_bytes) is int and 0 < max_cell_bytes <= 512*1024**2,
              'EIGHT_AGENT_MAINTENANCE_CELL_BOUND_REQUIRED')
        with self.mutex:
            self._authorize()
            _need(getattr(self, '_publication_read_context', None) is None,
                  'CANONICAL_ROLE_PUBLICATION_CONTEXT_ALREADY_ACTIVE')
            self._publication_read_context = (threading.get_ident(), self.db, self.mutex, self.scope)
            self._legacy_append_cell_limit = max_cell_bytes
            try:
                bindings = []
                chain, state, _ = self._load(run_id, publication_only=True, assessment_binding_sink=[],
                                             owner_binding_sink=bindings, maintenance_tail=True)
                _need(chain is not None and len(bindings) == 1, 'EIGHT_AGENT_RUN_NOT_FOUND')
                yield chain, state, bindings[0]
            finally:
                self._publication_read_context = None
                self._legacy_append_cell_limit = None
                self._authorize()

    def _inspect_publication_tail(self, run_id, *, max_cell_bytes):
        """One selected original run on a held closed maintenance source."""
        with self._maintenance_publication(run_id, max_cell_bytes) as (chain, state, _):
            return (self.scope, PUBLICATION_TAIL_KIND, run_id,
                    _publication_tail_payload(run_id, state['revision'], chain.last_raw), 'CURRENT')

    def _inspect_retired_publication(self, run_id, *, max_cell_bytes, abandoned_state_sha256=None, rejected=None, original_state_sink=None):
        """Derive exact display operands from a fully verified original chain.

        Original Owner attaches the archive reference after sealing the manifest.
        """
        from .coordinator import Coordinator
        with self._maintenance_publication(run_id, max_cell_bytes) as (chain, state, owner_binding):
            settled = state['task_status'] in TERMINAL_STATUSES
            original = workflow_reference(state)
            abandoned = (abandoned_state_sha256 is not None and state['task_status'] in ('waiting','running','pending')
                         and original['state_sha256'] == abandoned_state_sha256)
            if state['task_status'] == 'waiting' and not abandoned:
                from unified_assessment_r1.path_b import _path_b_settled
                from mas_installed_product.backend.reviewed_material_store import ReviewedMaterialStore
                from types import SimpleNamespace
                scope = state['command']['freeze_ref']['identity']
                pin = state['command']['freeze_ref']['sha256']
                preparation = 'canonical-assessment-preparation:' + pin
                row = self.db.execute('SELECT scope FROM reviewed_material_preparations WHERE id=? AND input_sha=?',
                                      (preparation,pin)).fetchone()
                _need(row is not None, 'EIGHT_AGENT_RETIRED_PUBLICATION_WHOLE_REQUIRED')
                original_scope = _document(row[0], canonical=True)
                _need(all(original_scope.get(key) == value for key,value in scope.items()),
                      'EIGHT_AGENT_RETIRED_PUBLICATION_WHOLE_SCOPE_CHANGED')
                namespace = object.__new__(ReviewedMaterialStore)
                namespace.owner = SimpleNamespace(_db=self.db,_mutex=self.mutex)
                whole = namespace.assessment_operation_state({'preparation_id':preparation,'scope':original_scope,'input_sha256':pin})
                settled = _path_b_settled(state,whole)
            unfinished = [role_id for role_id, role in state['roles'].items() if Coordinator._unfinished_dispatch(role)]
            if rejected is not None and (not (settled or abandoned) or unfinished):
                rejected(state, chain.last_raw, unfinished)
            _need((settled or abandoned) and not unfinished,
                  'EIGHT_AGENT_RETIRED_PUBLICATION_TERMINAL_REQUIRED')
            if original_state_sink is not None:
                original_state_sink.append(state)
            terminal = _document(chain.last_raw, canonical=True)
            response = self._response(run_id, state['revision'], chain.last_raw, state)
            return json_clone({'schema_version': RETIRED_PUBLICATION_SCHEMA, 'scope': self.scope,
                'owner_binding': owner_binding,
                'command_binding': {**owner_binding, 'freeze_ref': state['command']['freeze_ref']},
                'agent_run_ref': workflow_reference(state), 'terminal_revision_sha256': _sha(chain.last_raw),
                'terminal_operation_id': terminal['operation_id'], 'terminal_response_sha256': _sha(response),
                'projection': _retired_role_projection(state)})

    def read_retired_publication(self, run_id, *, archive_ref):
        """Read display evidence only. Never supplies a run, event or retry."""
        text_required(run_id, 'EIGHT_AGENT_RUN_ID_REQUIRED')
        _need(type(archive_ref) is dict and set(archive_ref) == {'group_id', 'manifest_sha256'},
              'EIGHT_AGENT_RETIRED_PUBLICATION_ARCHIVE_REQUIRED')
        text_required(archive_ref['group_id'], 'EIGHT_AGENT_RETIRED_PUBLICATION_GROUP_REQUIRED')
        hash_required(archive_ref['manifest_sha256'], 'EIGHT_AGENT_RETIRED_PUBLICATION_MANIFEST_REQUIRED')
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        installed = getattr(self._authority, '_installed_runtime', None)
        scope = (installed.library_read_scope() if installed is not None
                 and getattr(installed, '_library_read_scope', None) is None else nullcontext())
        with self.mutex, protected_admission_replay(), scope:
            self._authorize()
            namespace = self.entry.namespace
            reader = getattr(namespace, 'read_retired_role_publication', None)
            if reader is None:
                return None
            witness = reader(self.scope, run_id, archive_ref=archive_ref)
            if witness is not None:
                self._validate_retired_publication(witness, run_id, archive_ref)
            self._authorize()
            return witness

    def _validate_retired_publication(self, witness, run_id, archive_ref):
        code = 'EIGHT_AGENT_EXACT_RETIRED_PUBLICATION_REQUIRED'
        _need(type(witness) is dict and set(witness) == {
            'schema_version', 'scope', 'owner_binding', 'command_binding', 'agent_run_ref',
            'terminal_revision_sha256', 'terminal_operation_id', 'terminal_response_sha256',
            'archive_ref', 'projection'} and witness['schema_version'] == RETIRED_PUBLICATION_SCHEMA
            and witness['scope'] == self.scope and witness['archive_ref'] == archive_ref, code)
        state = witness['projection']
        ref = witness['agent_run_ref']
        owner = witness['owner_binding']
        _need(type(state) is dict and type(ref) is dict and set(ref) == {
            'schema_version', 'run_id', 'revision', 'command_sha256', 'state_sha256'}
            and ref['schema_version'] == WORKFLOW_REFERENCE
            and ref['run_id'] == state['run_id'] == run_id
            and type(state['revision']) is int and state['revision'] >= 0
            and type(ref['revision']) is int and ref['revision'] == state['revision']
            and state['schema_version'] == STATE_SCHEMA and state['task_status'] in RUN_STATUSES
            and type(state['roles']) is dict and set(state['roles']) == set(registry_for(state['command']))
            and _same_value(_retired_role_projection(state, verifying=True), state)
            and type(owner) is dict and set(owner) == set(self._owner_binding)
            and owner['schema_version'] == self._owner_binding['schema_version']
            and owner['owner_scope'] == self._owner_binding['owner_scope'], code)
        _pin(owner['pipeline_policy_ref'])
        for value in (ref['state_sha256'], witness['terminal_revision_sha256'], witness['terminal_response_sha256']):
            hash_required(value, code)
        text_required(witness['terminal_operation_id'], code)
        command = validate_command(state['command'])
        _need(ref['command_sha256'] == _sha(_canonical(command))
              and run_id == 'mas-agent-run:sha256:' + ref['command_sha256']
              and witness['command_binding'] == {**owner, 'freeze_ref': command['freeze_ref']}, code)
        self._command_binding(command)

    @contextmanager
    def publication_lookup_scope(self):
        """Hold the original read scope across the exact lookup and hit reads."""
        from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        installed = getattr(self._authority, '_installed_runtime', None)
        if installed is not None:
            _need(type(installed) is InstalledRuntimeBinding, 'CANONICAL_ROLE_GENUINE_CURRENT_INSTALLED_AUTHORITY_REQUIRED')
        read_scope = (installed.library_read_scope() if installed is not None
                      and getattr(installed, '_library_read_scope', None) is None else nullcontext())
        with self.mutex, protected_admission_replay(), read_scope:
            self._authorize()
            yield installed.canonical_role_predecessor_policy_hashes() if installed is not None else ()
            self._authorize()

    def present_publication_ids(self, run_ids):
        """Index only exact candidate IDs; read_publication qualifies each hit."""
        with self.mutex:
            self._authorize()
            # The IN subquery uses the existing primary index on scope/kind/id.
            encoded = _canonical(run_ids).decode('utf-8')
            return self.entry.namespace.present_role_run_ids(self.scope, RUN_KIND, encoded)

    def read_publication(self, run_id, *, revision=None, owner_binding_sink=None, latest_state_sink=None,
                         state_only=False):
        """Read original events or the receipt-backed current display state.

        Recovery inventory still uses its separate recover_agent_runs gate.
        Both forms hold the original mutex and authorize at both ends.
        """
        text_required(run_id, 'EIGHT_AGENT_RUN_ID_REQUIRED')
        _need(revision is None or type(revision) is int and revision >= 0, 'EIGHT_AGENT_PUBLICATION_REVISION_REQUIRED')
        _need(latest_state_sink is None or revision is not None, 'EIGHT_AGENT_PUBLICATION_REVISION_REQUIRED')
        _need(type(state_only) is bool and (not state_only or revision is None),
              'EIGHT_AGENT_CURRENT_PUBLICATION_STATE_REQUIRED')
        from contextlib import nullcontext
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        installed = getattr(self._authority, "_installed_runtime", None)
        read_scope = installed.library_read_scope() if installed is not None and getattr(installed, "_library_read_scope", None) is None else nullcontext()
        archived = []
        with self.mutex, protected_admission_replay(), read_scope:
            self._authorize()
            assessment_bindings = []
            saved_bindings = [] if owner_binding_sink is not None else None
            _need(getattr(self,'_publication_read_context',None) is None,'CANONICAL_ROLE_PUBLICATION_CONTEXT_ALREADY_ACTIVE')
            self._publication_read_context=(threading.get_ident(),self.db,self.mutex,self.scope)
            try:loaded = self._load(run_id, assessment_binding_sink=assessment_bindings,
                                    owner_binding_sink=saved_bindings, publication_only=True,
                                    revision=revision, include_events=not state_only,
                                    publication_state_only=state_only, archived_publication_sink=archived)
            finally:self._publication_read_context=None
            result = None
            if loaded is not None:
                detached = loaded[0] is None
                result = {'state': dict(loaded[1])}
                if not state_only:
                    result['events'] = loaded[2]
                latest = dict(loaded[0].latest) if latest_state_sink is not None else None
                if assessment_bindings:
                    _need(len(assessment_bindings) == 1, 'EIGHT_AGENT_EXACT_PUBLICATION_ASSESSMENT_BINDING_REQUIRED')
                    result['state']['assessment_mapping_binding'] = assessment_bindings[0]
                    if latest is not None:
                        latest['assessment_mapping_binding'] = assessment_bindings[0]
                loaded = None
            self._authorize()
            if result is not None:
                if not state_only or not detached:
                    result = json_clone(result)
                if latest_state_sink is not None:
                    latest_state_sink.append(json_clone(latest))
                if owner_binding_sink is not None:
                    _need(len(saved_bindings) == 1, 'EIGHT_AGENT_EXACT_PUBLICATION_OWNER_BINDING_REQUIRED')
                    owner_binding_sink.append(saved_bindings[0])
                return result
        if archived:
            raise archived[0]
        # An optional missing role publication is a normal authorized Store read.
        raise OwnerStoreError('EIGHT_AGENT_RUN_NOT_FOUND')

    def events(self, run_id):
        text_required(run_id, 'EIGHT_AGENT_RUN_ID_REQUIRED')
        with self.mutex:
            self._authorize()
            result = self._load(run_id, include_events=True)[2]
            self._same_original_store()
            return json_clone(result)

    def update(self, run_id, expected_revision, new_state, event, operation_id):
        self.controller._permission("analyze_assessment")
        text_required(run_id, 'EIGHT_AGENT_RUN_ID_REQUIRED')
        text_required(operation_id, 'EIGHT_AGENT_OPERATION_ID_REQUIRED')
        _need(type(expected_revision) is int and expected_revision >= 0, 'EIGHT_AGENT_EXPECTED_REVISION_REQUIRED')
        submitted = json_clone(new_state)
        event = json_clone(event)
        self._event(event, run_id, expected_revision + 1)
        operation = 'cancel_agent_run' if event['event_type'] == 'run_cancelled' else 'append_agent_run_event'
        request = _canonical({'run_id': run_id, 'expected_revision': expected_revision, 'new_state': submitted, 'event': event})
        with self.mutex:
            self._authorize()
            storage_schema = []
            old = self._operation(UPDATE_OPERATION, operation_id)
            revision = expected_revision + 1
            chain, result, _ = self._load(run_id, operation=operation, storage_schema_sink=storage_schema,
                revision=revision if old is not None else None, replay_operation=old is not None)
            current, previous_raw = chain.latest, chain.last_raw
            compact_appends = autonomous(current['command'])
            if old is not None:
                if old[0] != request:
                    append_schema = self._append_request_schema(current['command'])
                    _need(append_schema is not None, 'EIGHT_AGENT_OPERATION_IDEMPOTENCY_CONFLICT')
                    row = self.db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                        (self.scope, _run_kind(REVISION_KIND, run_id), str(revision))).fetchone()
                    _need(row is not None and row[1] == REVISION_STATE, 'EIGHT_AGENT_OPERATION_RESPONSE_INTEGRITY')
                    saved = _document(row[0], canonical=True)
                    # Confirm the operation ID belongs to this exact chain member.
                    _need(saved['operation_id'] == operation_id and old[0] == _append_request_ref(request, run_id,
                        expected_revision, operation_id, row[0], saved['event_sha256'], schema=append_schema),
                        'EIGHT_AGENT_OPERATION_IDEMPOTENCY_CONFLICT')
                    _need(old[1] == self._response(run_id, revision, row[0], result),
                          'EIGHT_AGENT_OPERATION_RESPONSE_INTEGRITY')
                else:
                    response = _document(old[1], canonical=True)
                    _need(response.get('run_id') == run_id and response.get('revision') == revision,
                          'EIGHT_AGENT_OPERATION_RESPONSE_INTEGRITY')
            else:
                _need(current['revision'] == expected_revision, 'EIGHT_AGENT_REVISION_CONFLICT')
                self._validate_state(submitted, current['command'], run_id, expected_revision, identity=chain.identity)
                _need(event['event_id'] not in chain.event_ids, 'EIGHT_AGENT_EVENT_ID_CONFLICT')
                result = dict(submitted, revision=expected_revision + 1)
                prefix = self._validated_chain
                before = self._chain_epoch()
                with self._transaction_guard(self.owner):
                    self._require_online_archive_identity('role_append', operation_id)
                    revision_kind = _run_kind(REVISION_KIND, run_id)
                    latest = self._chain_member(revision_kind, expected_revision)
                    unchanged = (self.db.total_changes == before[6] and self._database_version() == before[4:6]
                                 if before is not None else self._chain_size(revision_kind) == revision)
                    _need(latest == (previous_raw, REVISION_STATE) and unchanged, 'EIGHT_AGENT_REVISION_CONFLICT')
                    raw, event_sha256, marked = self._append(run_id, result, event, operation_id, previous_raw,
                        previous=current, delta_run=storage_schema[0] == DELTA_RUN_RECORD_SCHEMA)
                    stored_request = (_append_request_ref(request, run_id, expected_revision, operation_id, raw, event_sha256)
                                      if compact_appends else request)
                    self.db.execute('INSERT INTO operations (scope,op,key,request,response) VALUES (?,?,?,?,?)', (self.scope, UPDATE_OPERATION, operation_id, stored_request, self._response(run_id, expected_revision + 1, raw, result)))
                after = self._chain_epoch()
                committed = None
                if (prefix is not None and before is not None and after is not None
                        and prefix[0][0] == run_id and prefix[0][2] == before
                        and after[:6] == before[:6] and after[7:] == before[7:]
                        and after[6] == before[6] + 4 + marked):
                    committed = ((run_id, prefix[0][1], after), prefix[1])
                    freeze = self._validated_freeze
                    if freeze is not None and freeze[0] == before:
                        self._validated_freeze = (after, *freeze[1:])
                result = self._load(run_id, operation=operation, committed_prefix=committed)[1]
            self._same_original_store()
            return json_clone(result)

    def list_active(self):
        """SELECT-only recovery inventory; does not dispatch or append events."""
        with self.mutex:
            self._authorize()
            rows = self.db.execute('SELECT id FROM records WHERE scope=? AND kind=? ORDER BY id', (self.scope, RUN_KIND)).fetchall()
            result = []
            for row in rows:
                state = self._load(row[0], operation='recover_agent_runs')[1]
                if state['task_status'] in ACTIVE_STATUSES:
                    result.append(state)
            self._same_original_store()
            return json_clone(result)

    def list_runs(self, *, exclude_read_only_start_grants=False):
        """Read historical and active runs so completed runs survive restart."""
        _need(type(exclude_read_only_start_grants) is bool, 'EIGHT_AGENT_SCOPED_READ_ONLY_INVENTORY_FLAG_REQUIRED')
        with self.mutex:
            self._authorize()
            excluded = {row['run_id'] for row in self._authority.policy.get('pending_start_disposition_reads', []) if row['owner_scope'] == self.project['scope']} if exclude_read_only_start_grants else set()
            rows = self.db.execute('SELECT id FROM records WHERE scope=? AND kind=? ORDER BY id', (self.scope, RUN_KIND)).fetchall()
            result = []
            for row in rows:
                if row[0] in excluded:
                    continue
                handoff = getattr(self, '_recovery_publications', None)
                chain, state, events = self._load(row[0], operation='recover_agent_runs',
                    include_events=handoff is not None and not handoff['disabled'])
                result.append(state)
                self._retain_recovery_publication(row[0], chain, events)
            self._same_original_store()
            return json_clone(result)

    def __init__(self, controller):
        from ..canonical_owner import CanonicalAssessmentOwner
        _need(type(controller) is CanonicalAssessmentOwner, 'CANONICAL_GENUINE_ASSESSMENT_OWNER_REQUIRED')
        self._initialize_canonical(controller, fixture=False)

    @classmethod
    def _fixture(cls, controller):
        _need(getattr(controller, 'fixture_only', False) is True and getattr(controller.entry.owner, 'fixture_only', False) is True, 'CANONICAL_EXPLICIT_RUN_STORE_FIXTURE_REQUIRED')
        value = object.__new__(cls)
        value._initialize_canonical(controller, fixture=True)
        return value

    @classmethod
    def _original_historical_audit(cls, source, scope, policy_ref, authorize, verify_saved_binding, *,
                                   legacy_append_request_format=None):
        """Borrow only the selected closed-copy read context from the Original Owner."""
        from threading import RLock
        from types import SimpleNamespace
        _pin(policy_ref)
        _need(type(source) is sqlite3.Connection and source.execute('PRAGMA query_only').fetchone() == (1,)
              and callable(authorize) and callable(verify_saved_binding), 'EIGHT_AGENT_EXACT_HISTORICAL_AUDIT_REQUIRED')
        _need(type(scope) is dict and set(scope) == {'project_id','assessment_session_id','catalogue_ref'},
              'EIGHT_AGENT_EXACT_HISTORICAL_AUDIT_SCOPE_REQUIRED')
        _need(legacy_append_request_format in (None, LEGACY_APPEND_REQUEST_SCHEMA),
              'EIGHT_AGENT_EXACT_HISTORICAL_AUDIT_FORMAT_REQUIRED')
        authorize(scope)
        value = object.__new__(cls)
        value.db, value.mutex, value._fixture_only = source, RLock(), False
        value._thread = threading.get_ident()
        value.project = {'scope':json_clone(scope)}
        value.project_scope_raw = _canonical(value.project)
        value.scope = 'canonical-agent-session:' + _sha(value.project_scope_raw)
        value._owner_binding = {'schema_version':'mas-canonical-agent-owner-binding/1.0',
                                'owner_scope':json_clone(scope), 'pipeline_policy_ref':json_clone(policy_ref)}
        value._authority = SimpleNamespace(policy_ref=json_clone(policy_ref))
        value._validated_chain = value._validated_freeze = None
        value._audit_append_request_format = legacy_append_request_format
        value._audit_boundary = (source, authorize, verify_saved_binding)
        return value

    def _initialize_canonical(self, controller, *, fixture):
        self.controller = controller
        self.entry = controller.entry
        self.owner, self.db, self.mutex, self.lock = (self.entry.owner, self.entry.db, self.entry.mutex, self.entry.lock)
        self._authority = controller.service.pipeline_authority
        self._capability = self._authority.capability
        self._fixture_only, self._thread = (fixture, threading.get_ident())
        self.project = {'scope': controller._session()}
        self.project_scope_raw = _canonical(self.project)
        self.scope = 'canonical-agent-session:' + _sha(self.project_scope_raw)
        self._transaction_guard = type(self.owner)._transaction
        self._validated_chain = None
        self._validated_freeze = None
        self._verify_saved = None
        self._owner_binding = {'schema_version': 'mas-canonical-agent-owner-binding/1.0', 'owner_scope': controller._session(), 'pipeline_policy_ref': json_clone(self._authority.policy_ref)}
        self._authorize()

    def _same_original_store(self):
        audit = getattr(self,'_audit_boundary',None)
        if audit is not None:
            _need(audit[0] is self.db and threading.get_ident() == self._thread
                  and self.db.execute('PRAGMA query_only').fetchone() == (1,),
                  'EIGHT_AGENT_EXACT_HISTORICAL_AUDIT_REQUIRED')
            audit[1](self.project['scope'])
            return
        _need(threading.get_ident() == self._thread and self.entry.owner is self.owner and (self.entry.db is self.db) and (self.entry.mutex is self.mutex) and (self.entry.lock is self.lock) and (self.owner._db is self.db) and (self.owner._mutex is self.mutex) and (type(self.owner)._transaction is self._transaction_guard), 'CANONICAL_AGENT_SAME_ORIGINAL_RESOURCES_REQUIRED')
        self.entry._same_original_store()

    def _authorize(self):
        self._same_original_store()
        if getattr(self,'_audit_boundary',None) is None:
            self.controller._permission('read_assessment')
        _need(self._owner_binding['pipeline_policy_ref'] == self._authority.policy_ref, 'CANONICAL_AGENT_OWNER_POLICY_CHANGED')

    def _historical_publication_bindings(self,run_id,command,saved_owner,saved_command,current_command):
        # This context is set only by read_publication under its original mutex.
        _need(getattr(self,'_publication_read_context',None)==(threading.get_ident(),self.db,self.mutex,self.scope),
              'CANONICAL_ROLE_GENUINE_PUBLICATION_CONTEXT_REQUIRED')
        from .contracts import sha256_json
        _need(run_id=='mas-agent-run:sha256:'+sha256_json(command),'CANONICAL_ROLE_ORIGINAL_RUN_COMMAND_IDENTITY_REQUIRED')
        self._authorize()
        audit = getattr(self,'_audit_boundary',None)
        if audit is not None:
            try:
                accepted = audit[2](self.project['scope'],saved_owner=saved_owner,
                                    saved_command=saved_command,current_command=current_command)
            except ValueError as error:
                raise OwnerStoreError(str(error)) from error
            _need(accepted == {'owner_binding':saved_owner,'command_binding':saved_command},
                  'CANONICAL_ROLE_ORIGINAL_BINDINGS_MUST_BE_PRESERVED')
            self._authorize()
            return json_clone(accepted)
        if self._fixture_only:
            verify=getattr(self._authority,'_fixture_verify_historical_publication',None)
        else:
            from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding
            installed=getattr(self._authority,'_installed_runtime',None)
            _need(type(installed) is InstalledRuntimeBinding,'CANONICAL_ROLE_GENUINE_CURRENT_INSTALLED_AUTHORITY_REQUIRED')
            verify=installed.verify_canonical_role_publication
        _need(callable(verify),'CANONICAL_ROLE_PUBLICATION_HISTORY_NOT_QUALIFIED')
        accepted=verify(entry=self.entry,capability=self._capability,saved_owner=saved_owner,
            saved_command=saved_command,current_command=current_command)
        _need(accepted=={'owner_binding':saved_owner,'command_binding':saved_command},'CANONICAL_ROLE_ORIGINAL_BINDINGS_MUST_BE_PRESERVED')
        self._authorize()
        return json_clone(accepted)

    def _binding(self, value, *, command=None):
        expected = dict(self._owner_binding)
        if command is not None:
            expected['freeze_ref'] = command['freeze_ref']
        _need(value == expected, 'CANONICAL_AGENT_EXACT_OWNER_COMMAND_BINDING_REQUIRED')
        return json_clone(value)

    def _command_binding(self, command, *, assessment_binding_sink=None):
        self._authorize()
        ref = command['freeze_ref']
        epoch = self._chain_epoch()
        audit = getattr(self,'_audit_boundary',None)
        namespace = self.entry.namespace if audit is None else None
        reader = namespace.preparation if namespace is not None else self._audit_preparation
        reader_identity = getattr(reader, '__func__', reader)
        key = _canonical(command)
        cached = self._validated_freeze
        if (epoch is not None and cached is not None and cached[0] == epoch and cached[1] == key
                and cached[2] is namespace and cached[3] is reader_identity):
            return {**json_clone(self._owner_binding), 'freeze_ref': json_clone(ref)}
        self._validated_freeze = None
        preparation_id = 'canonical-assessment-preparation:' + ref['freeze_id']
        limit = getattr(self,'_legacy_append_cell_limit',None)
        if limit is not None:
            sizes = self.db.execute('SELECT length(scope),length(payload) FROM reviewed_material_preparations '
                                    'WHERE id=?',(preparation_id,)).fetchone()
            if sizes is not None and max(size or 0 for size in sizes) > limit:
                raise LegacyAppendCellBudget('LEGACY_SUCCESSOR_ORIGINAL_FREEZE_CELL_BUDGET')
        prepared = reader(preparation_id, {**ref['identity'], 'schema_version': 'mas-canonical-assessment-scope/1.0', 'component_instance_id': command['instance_refs'][0]['instance_id'], 'component_category': command['instance_refs'][0]['component_id'], 'native_document_unique_id': command['instance_refs'][0]['identity_binding']['document_id']}, ref['sha256'])
        _need(_sha(_canonical(prepared)) == ref['freeze_id'] == ref['sha256'] == ref['record_sha256'], 'CANONICAL_AGENT_ORIGINAL_FREEZE_HASH')
        _need(all((prepared['scope'].get(key) == value for key, value in ref['identity'].items())), 'CANONICAL_AGENT_FREEZE_SCOPE')
        if not self._fixture_only:
            _no_fixture(command)
            _no_fixture(prepared)
        if epoch is not None:
            _need(self._chain_epoch() == epoch, 'EIGHT_AGENT_STORE_CHANGED_DURING_FREEZE_READ')
            # Retain proof only, never preparation bytes or an authorization.
            self._validated_freeze = (epoch, key, namespace, reader_identity)
        return {**json_clone(self._owner_binding), 'freeze_ref': json_clone(ref)}

    def _audit_preparation(self, preparation_id, scope, input_sha):
        from types import SimpleNamespace
        from mas_installed_product.backend.reviewed_material_store import ReviewedMaterialStore

        audit = object.__new__(ReviewedMaterialStore)
        audit.owner = SimpleNamespace(_db=self.db, _mutex=self.mutex)
        prepared = audit.preparation(preparation_id, scope, input_sha)
        limit = getattr(self, '_legacy_append_cell_limit', None)
        if limit is not None and len(_canonical(prepared)) > limit:
            raise LegacyAppendCellBudget('LEGACY_SUCCESSOR_ORIGINAL_FREEZE_CELL_BUDGET')
        return prepared

LocalProjectAgentRunEntry = OriginalOwnerRunStore
AgentRunOwnerStore = OriginalOwnerRunStore
