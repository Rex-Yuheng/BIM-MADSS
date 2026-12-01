"""Owner operation recovery in the original Store's transaction and record tables."""
from hashlib import sha256
from threading import get_ident

from standalone_r1 import runtime_state
from standalone_r1.standalone_core import canonical, need


RUN_HISTORY_OPERATIONS = frozenset(('unified_assessment_analyze', 'unified_assessment_report',
    'external_wall_example_command', 'canonical_optimization_assess_batch', 'agent_start'))

def unknown_assessments(db, project_id, session_id):
    """List actual original requests eligible for individually confirmed retirement."""
    from .owner_activity import _decode
    found = []
    for kind, key in db.execute("SELECT kind,id FROM records WHERE scope=? AND kind GLOB 'handoff_operation:*' "
            "AND json_extract(payload,'$.operation')='unified_assessment_analyze' "
            "AND json_extract(payload,'$.disposition')='unknown'", (runtime_state._STATE_SCOPE,)):
        row = runtime_state._read(db,kind,key)
        encoded = runtime_state._read(db,'handoff_content',row['command'],expected_sha256=row['command'])
        command = _decode(encoded)
        scope = (command.get('accepted_model_ref') or {}).get('scope') or command.get('scope') or {}
        if scope.get('project_id') == project_id and scope.get('assessment_session_id') == session_id:
            need(row['command']==row['command_sha256'] and SqliteBusinessHandoff._operation_key(row,encoded)==key,
                 'RUN_HISTORY_HANDOFF_KEY_CHANGED')
            found.append({'request_id':command['request_id'],'command_sha256':row['command'],'operation_key':key})
    return found


def settled_capture_observation(db, ref):
    """Read the original native observation for a retired accepted snapshot."""
    from .owner_activity import _decode
    scope = ref['scope']
    snapshot = scope['snapshot_id']
    # Prefer the exact acceptance readback. Older ordinary captures may have
    # only their settled request. In either case verify the native snapshot hash.
    operations = """SELECT op.kind,op.id FROM records op JOIN records doc
      ON doc.scope=op.scope AND doc.kind='handoff_content' AND doc.id=json_extract(op.payload,?)
      WHERE op.scope=? AND op.kind GLOB 'handoff_operation:*'
      AND json_extract(op.payload,'$.operation')='unified_assessment_capture'
      AND json_extract(op.payload,'$.disposition')='settled' AND json_extract(doc.payload,?)=?"""
    for link, path, expected in (
            ('$.readback_outcome', '$.capture_recovery.accepted_model_ref.input_sha256', ref['input_sha256']),
            ('$.command', '$.value.snapshot_identity.value.snapshot_id.value', snapshot)):
        for kind, key in db.execute(operations, (link, runtime_state._STATE_SCOPE, path, expected)):
            row = runtime_state._read(db, kind, key)
            pin = row['command_sha256']
            encoded = runtime_state._read(db, 'handoff_content', row['command'], expected_sha256=pin)
            need(SqliteBusinessHandoff._operation_key(row, encoded) == key and row['command'] == pin,
                 'LCC_CAPTURE_OPERATION_BINDING_CHANGED')
            packet = _decode(encoded)
            if link == '$.readback_outcome':
                receipt = runtime_state._read(db, 'handoff_content', row['readback_outcome'],
                                              expected_sha256=row['readback_outcome'])['capture_recovery']
                need(receipt['accepted_model_ref'] == ref and receipt['immutable_model_readback_verified']
                     and receipt['original_command_sha256'] == sha256(canonical(packet)).hexdigest(),
                     'LCC_CAPTURE_ORIGINAL_ACCEPTANCE_CHANGED')
            submitted = packet['assessment_scope']
            if {**submitted, 'snapshot_id':packet['snapshot_identity']['snapshot_id']} != scope:
                continue
            observation = packet['observation']
            semantic = {k:v for k,v in observation.items() if k != 'observed_at_utc'}
            need('canonical-model-observation-sha256:' + sha256(canonical(semantic)).hexdigest() == snapshot,
                 'LCC_CAPTURE_NATIVE_OBSERVATION_CHANGED')
            return observation
    return None


class SqliteBusinessHandoff:
    def __init__(self, owner, binding, startup_operation_id, *, previous_attempts=()):
        self.owner = owner
        self.binding = binding
        self.startup = startup_operation_id
        self.thread = get_ident()
        self.kind = 'handoff_operation:' + sha256(canonical(binding)).hexdigest()
        self.previous_attempts = frozenset(previous_attempts)
        self._head = None
        self._rows = {}
        self._content = {}

    @property
    def db(self):
        need(get_ident() == self.thread, 'SQLITE_HANDOFF_ORIGINAL_SERIAL_THREAD_REQUIRED')
        db = self.owner._db
        need(db is not None, 'SQLITE_HANDOFF_ORIGINAL_STORE_CLOSED')
        return db

    def _retain_bytes(self, value, next_content):
        existing = self._content.get(id(value))
        if existing is not None and existing[0] is value:
            next_content[id(value)] = existing
            return existing[1]
        raw = canonical(value)
        pin = sha256(raw).hexdigest()
        # Lookup only the key. The unchanged large BLOB never traverses Python/SQLite.
        key = (runtime_state._STATE_SCOPE, 'handoff_content', pin)
        if self.db.execute('SELECT 1 FROM records WHERE scope=? AND kind=? AND id=?', key).fetchone() is None:
            self.db.execute('INSERT INTO records VALUES (?,?,?,?,?)', (*key, raw, pin))
        next_content[id(value)] = (value, pin)
        return pin

    def _load_bytes(self, pin):
        return runtime_state._read(self.db, 'handoff_content', pin, expected_sha256=pin)

    def retired_run_requests(self):
        return frozenset((operation, request) for operation, request in self.db.execute(
            "SELECT json_extract(payload,'$.operation'),json_extract(payload,'$.request_id') "
            "FROM records WHERE scope=? AND kind='cleared_run_handoff'", (runtime_state._STATE_SCOPE,))
            if isinstance(request,str))

    def _read_original_run_disposition(self, service, row, command):
        """Resolve a historic returned command by reading its exact owning journal."""
        import json
        from .owner_activity import _decode
        from .operation_settlement import settled
        if service is None or row['outcome']['status'] != 'returned':
            return None
        status, raw = _decode(self._load_bytes(row['outcome']['response']))
        response = json.loads(raw)
        if not settled(service, row['operation'], command, response, http_status=status):
            return None
        pipeline = getattr(service, 'pipeline_publication_service', service)
        if row['operation'] == 'external_wall_example_command':
            journal = pipeline.external_wall_example.journal
            saved = (journal.read_created_request(command['request_id']) if command['action'] == 'start'
                     else journal.read(command['run_id']))
            if saved is None or saved['run_id'] != response.get('run_id'):
                return None
            return {'run_id': saved['run_id'], 'revision': saved['revision'],
                    'checkpoint_sha256': saved['checkpoint_record_sha256'],
                    'run_status': saved['checkpoint']['status'], 'operation_status': 'settled'}
        from discrete_optimization_r1.contracts import OptimizationInputBundle
        saved = pipeline.canonical_optimization_batch.read_completed(batch_id=command['request_id'],
            input_bundle=OptimizationInputBundle(command['input_bundle']), candidates=command['candidates'])
        if saved['status'] not in ('completed','terminal_no_result','terminal_partial','refused_before_claim'):
            return None
        return {'batch_id': command['request_id'], 'status': saved['status'],
                'reason_code': saved.get('reason_code'), 'completed_candidates': len(saved.get('assessments', [])),
                'readback_sha256': sha256(canonical(saved)).hexdigest()}

    def retire_run_history_in_transaction(self, clear_id, selected, project_id, session_id, service, current_owner):
        """Remove settled/explicitly retired run envelopes across this Store's project bindings.

        Must be called under the Owner's exclusive idle clear. Returns the new
        head for adoption in memory only after the surrounding transaction commits.
        """
        from .owner_activity import _decode
        db = self.db
        need(db.in_transaction, 'RUN_HISTORY_ORIGINAL_TRANSACTION_REQUIRED')
        if selected is not None:
            need(unknown_assessments(db,project_id,session_id).count(selected) == 1,'RUN_HISTORY_UNCONFIRMED_SELECTION_CHANGED')
        scope = runtime_state._STATE_SCOPE
        heads, removals, discarded, keep = {}, {}, set(), set()
        for kind, key in db.execute("SELECT kind,id FROM records WHERE scope=? "
                                    "AND kind GLOB 'handoff_operation:*'", (scope,)):
            row = runtime_state._read(db, kind, key)
            if key == 'head':
                heads[kind] = row
                continue
            if ':model_stop' in kind:
                continue  # A stop intent contains just a command hash.
            refs = {row['command']}
            if row['outcome']['status'] == 'returned':
                refs.add(row['outcome']['response'])
            if 'readback_outcome' in row:
                refs.add(row['readback_outcome'])
            if row['operation'] not in RUN_HISTORY_OPERATIONS:
                keep.update(refs)
                continue
            encoded = self._load_bytes(row['command'])
            command = _decode(encoded)
            need(self._operation_key(row, encoded) == key and row['command'] == row['command_sha256'],
                 'RUN_HISTORY_HANDOFF_KEY_CHANGED')
            settlement = None
            if row['disposition'] != 'settled':
                reference = {'request_id': command.get('request_id'), 'operation_key': key,
                             'command_sha256': row['command_sha256']}
                if row['operation'] == 'unified_assessment_analyze' and reference == selected:
                    settlement = 'explicit_original_assessment_retirement'
                elif row['operation'] in ('canonical_optimization_assess_batch', 'external_wall_example_command'):
                    origin = row['origin']
                    historic_return = (isinstance(origin, dict) and set(origin) == set(current_owner)
                        and isinstance(origin['transport_instance_id'], str) and bool(origin['transport_instance_id'])
                        and type(origin['owner_pid']) is int and origin['owner_pid'] > 0
                        and origin['transport_instance_id'] != current_owner['transport_instance_id']
                        and row['disposition'] == 'unknown' and row['outcome']['status'] == 'returned')
                    if historic_return:
                        # The all-project clear retires historical results and their recovery.
                        # Keep the recorded outcome and its original unknown disposition.
                        settlement = 'retired_by_all_project_clear_with_original_disposition'
                    else:
                        settlement = self._read_original_run_disposition(service, row, command)
                if settlement is None:
                    # Its live recovery may depend on the very ledgers being cleared.
                    # Raising inside the original transaction preserves that entire dependency chain.
                    raise ValueError('RUN_HISTORY_ORIGINAL_READBACK_PENDING:' + str(reference['request_id']))
            receipt = {'schema_version':'mas-cleared-run-handoff/1.0', 'clear_request_id':clear_id,
                'operation':row['operation'], 'origin':row['origin'], 'scope':row['scope'],
                'original_disposition':row['disposition'], 'settlement':settlement, 'command_sha256':row['command'],
                'request_id':command.get('request_id') if isinstance(command,dict) else None,
                'outcome':row['outcome'], 'readback_sha256':row.get('readback_outcome')}
            runtime_state._write(db, 'cleared_run_handoff', sha256(canonical([kind,key])).hexdigest(), receipt)
            removals.setdefault(kind,set()).add(key)
            discarded.update(refs)
        for kind, keys in removals.items():
            head = heads[kind]
            if kind == self.kind:
                need(head == self._head, 'SQLITE_HANDOFF_HEAD_CHANGED')
            head = {**head,'operations':[key for key in head['operations'] if key not in keys]}
            runtime_state._write(db,kind,'head',head)
            heads[kind] = head
            db.executemany('DELETE FROM records WHERE scope=? AND kind=? AND id=?',
                           ((scope,kind,key) for key in keys))
        unused = discarded - keep
        removed = db.executemany("DELETE FROM records WHERE scope=? AND kind='handoff_content' AND id=?",
                                 ((scope,pin) for pin in unused)).rowcount
        need(removed == len(unused), 'RUN_HISTORY_HANDOFF_CONTENT_MISSING')
        return heads.get(self.kind), {'handoff_receipts':sum(map(len,removals.values())),
                                      'handoff_payloads_removed':removed}

    def restore(self):
        with self.owner._mutex:
            db = self.db
            runtime_state.enabled(db, self.owner.initialization_receipt, required=True)
            head = runtime_state._read(db, self.kind, 'head')
            if head is None:
                return None
            need(head['startup_operation_id'] in self.previous_attempts,
                 'SQLITE_HANDOFF_ORIGINAL_ATTEMPT_REQUIRED')
            rows = {}
            operations = []
            for key in head['operations']:
                saved = runtime_state._read(db, self.kind, key)
                need(saved is not None, 'SQLITE_HANDOFF_OPERATION_ROW_MISSING')
                outcome = saved['outcome']
                row = {**saved, 'command': self._load_bytes(saved['command']),
                       'outcome': ({'status': 'returned', 'response': self._load_bytes(outcome['response'])}
                                   if outcome['status'] == 'returned' else outcome)}
                if 'readback_outcome' in saved:
                    row['readback_outcome'] = self._load_bytes(saved['readback_outcome'])
                need(row['command'] is not None and key not in rows,
                     'SQLITE_HANDOFF_OPERATION_INDEX_CHANGED')
                operations.append(row)
                rows[key] = saved
            self._rows = rows
            self._head = head
            return {'schema_version': 'mas-original-owner-business-handoff/1.0', 'binding': self.binding,
                    'publisher': head['publisher'], 'operations': operations,
                    'opaque_unknown_groups': head['opaque_unknown_groups'],
                    'read_replay_authorized': False, 'business_completion_inferred': False}

    @staticmethod
    def _operation_key(row, command):
        value = command.get('value', {}) if command.get('type') == 'dict' else {}
        request = value.get('request_id', {}).get('value')
        return sha256(canonical([row['origin'], row['operation'], row['scope'],
                                request if request is not None else row['command_sha256']])).hexdigest()

    def checkpoint(self, handoff):
        need(handoff['binding'] == self.binding, 'SQLITE_HANDOFF_ORIGINAL_SCOPE_CHANGED')
        db = self.db
        next_content, rows = {}, {}
        with self.owner._transaction():
            runtime_state.enabled(db, self.owner.initialization_receipt, required=True)
            need(runtime_state._read(db, self.kind, 'head') == self._head, 'SQLITE_HANDOFF_HEAD_CHANGED')
            for row in handoff['operations']:
                command = row['command']
                key = self._operation_key(row, command)
                saved = {**row, 'command': self._retain_bytes(command, next_content)}
                need(saved['command'] == row['command_sha256'] and key not in rows,
                     'SQLITE_HANDOFF_COMMAND_CHANGED')
                if row['outcome']['status'] == 'returned':
                    saved['outcome'] = {'status': 'returned',
                        'response': self._retain_bytes(row['outcome']['response'], next_content)}
                if 'readback_outcome' in row:
                    saved['readback_outcome'] = self._retain_bytes(row['readback_outcome'], next_content)
                prior = self._rows.get(key)
                if prior is None:
                    prior = runtime_state._read(db, self.kind, key)
                need(prior is None or prior['command'] == saved['command'],
                     'SQLITE_HANDOFF_REQUEST_CONTENT_CONFLICT')
                if prior != saved:
                    runtime_state._write(db, self.kind, key, saved)
                rows[key] = saved
            head = {'startup_operation_id': self.startup, 'publisher': handoff['publisher'],
                    'operations': list(rows), 'opaque_unknown_groups': handoff['opaque_unknown_groups']}
            if head != self._head:
                runtime_state._write(db, self.kind, 'head', head)
        self._head, self._rows, self._content = head, rows, next_content

    def register_model_stop(self, encoded_command, origin, request_id):
        db = self.db
        key = sha256(canonical([origin, request_id])).hexdigest()
        intent = {'command_sha256': sha256(canonical(encoded_command)).hexdigest()}
        with self.owner._transaction():
            prior = runtime_state._read(db, self.kind + ':model_stop', key)
            need(prior is None or prior == intent, 'SQLITE_HANDOFF_STOP_REQUEST_CHANGED')
            if prior is None:
                runtime_state._write(db, self.kind + ':model_stop', key, intent)
