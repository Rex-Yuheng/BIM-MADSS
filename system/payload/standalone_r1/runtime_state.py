"""Versioned runtime records in the original project Store."""
from hashlib import sha256

from .standalone_core import canonical, document, need

READER = 'mas-sqlite-runtime-state/1.0'
LIFECYCLE_SCOPE = 'MAS_INSTALLATION_LIFECYCLE_V1'
_STATE_SCOPE = 'MAS_SQLITE_RUNTIME_STATE_V1'
CONTEXT_PREPARATIONS = {
    'project-building-quantity:': 'mas-building-quantity-publication/1.0',
    'project-assessment-scenario:': 'mas-project-assessment-scenario-adoption-view/1.0',
}


def selected(record):
    return READER in record.get('minimum_store_reader', ())


def _read(db, kind, key, *, expected_sha256=None):
    row = db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                     (_STATE_SCOPE, kind, key)).fetchone()
    if row is None:
        need(expected_sha256 is None, 'SQLITE_RUNTIME_REFERENCED_RECORD_MISSING')
        return None
    raw, pin = row
    need(type(raw) is bytes and (expected_sha256 is None or expected_sha256 == pin)
         and sha256(raw).hexdigest() == pin, 'SQLITE_RUNTIME_RECORD_INTEGRITY')
    return document(raw)


def _write(db, kind, key, value):
    need(db.in_transaction, 'SQLITE_RUNTIME_ORIGINAL_TRANSACTION_REQUIRED')
    raw = canonical(value)
    db.execute('INSERT INTO records VALUES (?,?,?,?,?) ON CONFLICT(scope,kind,id) DO UPDATE '
               'SET payload=excluded.payload,state=excluded.state',
               (_STATE_SCOPE, kind, key, raw, sha256(raw).hexdigest()))


def enabled(db, identity, *, required=False):
    format_ = _read(db, 'format', 'current')
    if format_ is None and not required:
        return False
    need(format_ == {'schema_version': READER, 'installation_id': identity['installation_id'],
                     'store_id': identity['store_id']}, 'SQLITE_RUNTIME_STORE_BINDING_REQUIRED')
    return True


def enable(db, identity):
    if not enabled(db, identity):
        db.execute('CREATE TABLE mas_optimization_revisions_v1 ('
                   'scope TEXT NOT NULL, run_id TEXT NOT NULL, revision INTEGER NOT NULL, '
                   'PRIMARY KEY(scope,run_id,revision), CHECK(revision >= 0)) WITHOUT ROWID')
        _write(db, 'format', 'current', {'schema_version': READER,
              'installation_id': identity['installation_id'], 'store_id': identity['store_id']})


def check_project_command(db, identity, command):
    enabled(db, identity, required=True)
    request_id = command['request_id']
    pin = sha256(canonical(command)).hexdigest()
    prior = _read(db, 'project_command', request_id)
    need(prior is None or prior == pin, 'IDEMPOTENCY_CONFLICT')
    if prior is None:
        _write(db, 'project_command', request_id, pin)


def _original_operation(db, operation, request_id):
    row = db.execute('SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?',
                     (LIFECYCLE_SCOPE, operation, request_id)).fetchone()
    need(row is not None, 'SQLITE_RUNTIME_ORIGINAL_OPERATION_REQUIRED')
    return document(row[0]), document(row[1])


def register_project(db, identity, receipt):
    enabled(db, identity, required=True)
    need(all(receipt[key] == identity[key] for key in ('installation_id','store_id')),
         'SQLITE_RUNTIME_PROJECT_STORE_CHANGED')
    project_id = receipt['local_project_scope']['project_id']
    index = {'project_id': project_id, 'request_id': receipt['request_id'],
             'sha256': sha256(canonical(receipt)).hexdigest()}
    existing = _read(db, 'project', project_id)
    need(existing is None or existing == index, 'SQLITE_RUNTIME_PROJECT_DIRECTORY_CONFLICT')
    if existing is None:
        _write(db, 'project', project_id, index)


def project(db, identity, project_id):
    enabled(db, identity, required=True)
    index = _read(db, 'project', project_id)
    need(index is not None and index['project_id'] == project_id, 'SQLITE_RUNTIME_PROJECT_REQUIRED')
    _, receipt = _original_operation(db, 'create_project', index['request_id'])
    need(receipt['request_id'] == index['request_id'] and
         receipt['local_project_scope']['project_id'] == project_id and
         all(receipt[key] == identity[key] for key in ('installation_id','store_id')) and
         sha256(canonical(receipt)).hexdigest() == index['sha256'], 'SQLITE_RUNTIME_PROJECT_RECEIPT_CHANGED')
    return receipt


def projects(db, identity):
    enabled(db, identity, required=True)
    ids = db.execute('SELECT id FROM records WHERE scope=? AND kind=? ORDER BY id', (_STATE_SCOPE, 'project'))
    return [project(db, identity, project_id) for (project_id,) in ids]


def elect(db, identity, receipt, operation, command):
    check_project_command(db, identity, command)
    _write(db, 'selection', 'current', {
        'project_id': receipt['local_project_scope']['project_id'],
        'operation': operation, 'request_id': command['request_id'],
        'command_sha256': sha256(canonical(command)).hexdigest(),
    })


def selection_head(db, identity):
    enabled(db, identity, required=True)
    head = _read(db, 'selection', 'current')
    need(head is not None and head['operation'] in ('create_project','select_project'),
         'SQLITE_RUNTIME_ACTIVE_PROJECT_REQUIRED')
    return head


def selection(db, identity):
    head = selection_head(db, identity)
    command, selected_receipt = _original_operation(db, head['operation'], head['request_id'])
    receipt = project(db, identity, head['project_id'])
    need(command['request_id'] == head['request_id'] and selected_receipt == receipt
         and sha256(canonical(command)).hexdigest() == head['command_sha256'],
         'SQLITE_RUNTIME_SELECTION_RECEIPT_CHANGED')
    return head, command, receipt


def set_context_preparation(db, scope, prefix, request_id, input_sha):
    key = sha256(canonical([scope, prefix])).hexdigest()
    _write(db, 'context_preparation', key, {'id': request_id, 'input_sha': input_sha})


def context_preparation(db, scope, prefix):
    key = sha256(canonical([scope, prefix])).hexdigest()
    ref = _read(db, 'context_preparation', key)
    if ref is None:
        return None
    need(ref['id'] == prefix + ref['input_sha'], 'SQLITE_RUNTIME_CONTEXT_PREPARATION_CHANGED')
    return ref['id'], ref['input_sha']


def checkpoint_tip(db, scope, run_id, *, advance=None):
    key = sha256(canonical([scope, run_id])).hexdigest()
    if advance is not None:
        _write(db, 'optimization_tip', key, advance)
    return _read(db, 'optimization_tip', key)


def backfill_legacy_project_directory(db, identity, current, *, selection_observation):
    """Index verified original creation operations in an explicitly selected Store copy."""
    need(db.in_transaction and not enabled(db, identity), 'SQLITE_RUNTIME_MIGRATION_REQUIRES_ORIGINAL_LEGACY_TRANSACTION')
    enable(db, identity)
    selected_command = None
    rows = db.execute("SELECT id,payload FROM records WHERE scope=? AND kind='project'",
                      (LIFECYCLE_SCOPE,))
    for project_id, raw in rows:
        receipt = document(raw)
        command, original = _original_operation(db, 'create_project', receipt['request_id'])
        need(receipt == original and project_id == receipt['local_project_scope']['project_id'],
             'SQLITE_RUNTIME_MIGRATION_PROJECT_RECEIPT_CHANGED')
        register_project(db, identity, receipt)
        check_project_command(db, identity, command)
        if receipt == current:
            selected_command = command
    need(selected_command is not None, 'SQLITE_RUNTIME_MIGRATION_EXACT_SELECTION_UNAVAILABLE')
    elect(db, identity, current, 'create_project', selected_command)
    _write(db, 'migration', 'original_selection', selection_observation)

    for prefix, schema in CONTEXT_PREPARATIONS.items():
        seen = set()
        rows = db.execute("SELECT id,scope,input_sha,payload,payload_sha FROM reviewed_material_preparations "
                          "WHERE id LIKE ? ORDER BY rowid DESC", (prefix + '%',))
        for request_id, scope_raw, pin, raw, stored_pin in rows:
            if scope_raw in seen:
                continue
            scope, value = document(scope_raw), document(raw)
            need(set(scope) == {'project_id', 'assessment_session_id'} and value['schema_version'] == schema
                 and all(value['scope'].get(name) == part for name, part in scope.items())
                 and request_id == prefix + pin and sha256(raw).hexdigest() == stored_pin == pin,
                 'SQLITE_RUNTIME_MIGRATION_CONTEXT_PREPARATION_CHANGED')
            set_context_preparation(db, scope, prefix, request_id, pin)
            seen.add(scope_raw)

    kind_prefix = 'material_pipeline_r1_optimization_revision:'
    rows = db.execute("SELECT scope,kind,id FROM records WHERE kind LIKE ?",
                      (kind_prefix + '%',))
    for scope, kind, revision in rows:
        need(revision.isascii() and revision.isdecimal() and str(int(revision)) == revision
             and kind.startswith(kind_prefix), 'SQLITE_RUNTIME_MIGRATION_INVALID_REVISION')
        db.execute('INSERT INTO mas_optimization_revisions_v1 VALUES (?,?,?)',
                   (scope, kind[len(kind_prefix):], int(revision)))
    for scope, run_id, revision in db.execute(
            'SELECT scope,run_id,MAX(revision) FROM mas_optimization_revisions_v1 GROUP BY scope,run_id'):
        raw, = db.execute('SELECT payload FROM records WHERE scope=? AND kind=? AND id=?',
                          (scope, kind_prefix + run_id, str(revision))).fetchone()
        body = document(raw)
        key = body['logical_sha256'] if body.get('schema_version') == 'mas-optimization-checkpoint-content-refs/1.0' else sha256(raw).hexdigest()
        checkpoint_tip(db, scope, run_id, advance={'revision': revision, 'sha256': key})
