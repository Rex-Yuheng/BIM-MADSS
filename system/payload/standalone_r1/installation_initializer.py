"""Explicit installation/project lifecycle over the original pool and Store writers.

Software installation precedes this entry. Runtime receipts live in the selected
data root; neither a failed recovery nor a missing receipt starts a new install.
"""
from pathlib import Path
import hashlib
import sys
import uuid

from .standalone_core import backed_write, canonical, document, no_reparse, need
from . import runtime_state, store_continuity


def _command(value, action):
    fields = {'schema_version', 'action', 'request_id'}
    if action == 'select_existing_project':
        fields |= {'project_id', 'project_creation_request_id', 'expected_project_id'}
    elif action not in ('recover_existing', 'initialize_library_pool'):
        fields |= {'project_name', 'catalogue_ref'}
    need(type(value) is dict and set(value) == fields and
         value['schema_version'] == 'mas-installation-lifecycle-command/1.0' and
         value['action'] == action, 'INSTALLATION_LIFECYCLE_COMMAND')
    need(type(value['request_id']) is str and len(value['request_id']) == 32 and
         all(c in '0123456789abcdef' for c in value['request_id']), 'INSTALLATION_REQUEST_ID')
    if action == 'select_existing_project':
        for key in ('project_id', 'project_creation_request_id', 'expected_project_id'):
            need(type(value[key]) is str and len(value[key]) == 32 and
                 all(c in '0123456789abcdef' for c in value[key]), 'PROJECT_SELECTION_EXACT_ID_REQUIRED')


def _read(path):
    path = no_reparse(path)
    need(path.is_file() and path.stat().st_nlink == 1, 'INSTALLATION_STATE_FILE_REQUIRED')
    return document(path.read_bytes())


def _publish(path, value):
    backed_write(path, canonical(value))
    raw = path.read_bytes()
    need(document(raw) == value, 'INSTALLATION_STATE_READBACK_CHANGED')
    return {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def _exact(reference, data_root):
    path = no_reparse(reference['path'])
    need(path.is_relative_to(data_root) and path.stat().st_nlink == 1,
         'INSTALLATION_RECEIPT_OUTSIDE_DATA_ROOT_OR_LINKED')
    raw = path.read_bytes()
    need(len(raw) == reference['bytes'] and hashlib.sha256(raw).hexdigest() == reference['sha256'],
         'INSTALLATION_RECEIPT_CHANGED')
    return document(raw)


def _close_owner(owner):
    primary = sys.exc_info()[1]
    try:
        owner.close()
    except BaseException as close_error:
        if primary is not None:
            raise BaseExceptionGroup('Installation operation and original Store close failed', [primary, close_error])
        raise


def _root_identity(path):
    path = no_reparse(path)
    info = path.stat()
    need(path.is_dir() and info.st_ino != 0, 'INSTALLATION_NATIVE_ROOT_REQUIRED')
    return {'path': path.as_posix(), 'device': info.st_dev, 'inode': info.st_ino}


def _pin_directory(path):
    """BIM-MAS speed-up: hold the data root open with list access and no delete sharing.
    While held, neither the root nor any ancestor can be renamed, deleted or re-pointed,
    so its checked path identity stays exact; files inside it remain fully writable."""
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    # FILE_LIST_DIRECTORY|FILE_READ_ATTRIBUTES, share READ|WRITE, OPEN_EXISTING,
    # FILE_FLAG_BACKUP_SEMANTICS|FILE_FLAG_OPEN_REPARSE_POINT.
    handle = kernel.CreateFileW(str(path), 0x81, 3, None, 3, 0x02000000 | 0x00200000, None)
    if handle in (None, ctypes.c_void_p(-1).value):
        return None
    return kernel, handle


def _open_store(intent, operation_dir, original_store_class, *, allow_initialize, before_store_constructor=None,
                continuity=None):
    root = no_reparse(intent['store_root'])
    root_state = operation_dir / 'store-root.json'
    if root_state.exists():
        native_root = _read(root_state)
        need(_root_identity(root) == native_root, 'INSTALLATION_STORE_DIRECTORY_CHANGED')
    else:
        need(allow_initialize and not root.exists(), 'INSTALLATION_STORE_ROOT_PREIMAGE_REQUIRED')
        root.mkdir()
        native_root = _root_identity(root)
        _publish(root_state, native_root)
    database_state = operation_dir / 'store-database.json'
    native_database = _read(database_state) if database_state.exists() else None
    def observed(value):
        if database_state.exists():
            need(_read(database_state) == value, 'INSTALLATION_DATABASE_OBSERVATION_CONFLICT')
        else:
            _publish(database_state, value)
        return _read(database_state)
    creation = {
        'schema_version': 'mas-original-store-initialization/1.0',
        'operation_id': intent['command']['request_id'], 'installation_id': intent['installation_id'],
        'store_id': intent['store_id'], 'root_identity': native_root,
        'native_database': native_database, 'allow_initialize': allow_initialize}
    if continuity is not None:
        original_before = store_continuity.historical_before(continuity)
        need(not allow_initialize and native_database == original_before
             and intent['store_id'] == continuity['store_id']
             and intent['installation_id'] == continuity['installation_id']
             and store_continuity.native_database(root / 'application.sqlite3') == continuity['after'],
             'STORE_SUCCESSOR_OPEN_BINDING_CHANGED')
        creation['native_database'] = continuity['after']
        creation['historical_native_database'] = original_before
    if before_store_constructor is not None:
        before_store_constructor()
    return original_store_class(root, local_installation_creation=creation,
        local_database_observer=observed)


def _project_command(command):
    return {**command, 'action': 'create_new_project'}


def _read_pending_file(data_root):
    path = no_reparse(data_root) / 'installation' / 'pending-lifecycle.json'
    if not path.exists():
        return None
    value = _read(path)
    need(value.get('schema_version') == 'mas-installation-lifecycle-pending/1.0' and
         value.get('status') in ('PENDING', 'COMPLETED'), 'INSTALLATION_PENDING_LOCATOR_INVALID')
    _command(value['command'], value['command']['action'])
    return value


def _project_receipt_ref(data_root, project):
    raw = canonical(project)
    return {'path': str(data_root / 'projects' / project['local_project_scope']['project_id'] / 'creation.json'),
            'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read_project_selection(data_root, initialized=None, *, continuity=None, sqlite_state=False):
    data_root = no_reparse(data_root)
    initialized = initialized if initialized is not None else _read(data_root / 'installation/initialized.json')
    if sqlite_state:
        with store_continuity.read_project_store(data_root, initialized, continuity) as db:
            head, command, project = runtime_state.selection(db, initialized['original_store'])
        selector = {'schema_version': 'mas-active-project-selection/1.0',
                    'installation_id': initialized['installation_id'],
                    'project_creation_receipt_ref': _project_receipt_ref(data_root, project)}
        return selector, project, head, command
    selector = _read(data_root / 'installation/active-project.json')
    return selector, _exact(selector['project_creation_receipt_ref'], data_root), None, None


def read_pending_lifecycle(data_root, *, continuity=None, sqlite_state=False):
    """Join the Store commit with the original physical close evidence."""
    data_root = no_reparse(data_root)
    receipt = data_root / 'installation/initialized.json'
    if not sqlite_state or not receipt.exists():
        return _read_pending_file(data_root)
    initialized = _read(receipt)
    selector, _, _, command = read_project_selection(data_root, initialized, continuity=continuity,
                                                     sqlite_state=True)
    ledger = _read(data_root / 'work/runtime/owner-lifecycle.json')
    operation = ledger.get('project_operation')
    if operation is None or operation['status'] != 'PENDING':
        return None
    original = operation['command']
    committed = command == original
    return {'schema_version': 'mas-installation-lifecycle-pending/1.0',
            'status': 'COMPLETED' if committed else 'PENDING', 'command': original,
            'terminal_receipt_ref': selector['project_creation_receipt_ref'] if committed else None}


def _begin_lifecycle(data_root, command):
    previous = _read_pending_file(data_root)
    if previous is not None:
        if previous['command']['request_id'] == command['request_id']:
            need(previous['command'] == command, 'INSTALLATION_PENDING_COMMAND_CONFLICT')
            return
        need(previous['status'] == 'COMPLETED', 'ORIGINAL_INSTALLATION_COMMAND_STILL_PENDING')
    _publish(data_root / 'installation' / 'pending-lifecycle.json', {
        'schema_version': 'mas-installation-lifecycle-pending/1.0',
        'command': command, 'status': 'PENDING', 'terminal_receipt_ref': None})


def _finish_lifecycle(data_root, command, receipt_ref):
    previous = _read_pending_file(data_root)
    if previous is not None and previous['command'] == command and previous['status'] == 'PENDING':
        _publish(data_root / 'installation' / 'pending-lifecycle.json', {
            **previous, 'status': 'COMPLETED', 'terminal_receipt_ref': receipt_ref})


def _existing_intent(receipt, data_root):
    operation_dir = data_root / 'installation' / 'operations' / receipt['request_id']
    intent = _read(operation_dir / 'request.json')
    store = receipt['original_store']
    need(intent['installation_id'] == receipt['installation_id'] and
         intent['command']['request_id'] == receipt['request_id'] and
         intent['store_id'] == store['store_id'] and
         no_reparse(intent['store_root']) == no_reparse(store['store']['database_path']).parent and
         intent['data_root_identity'] == receipt['data_root_identity'],
         'EXISTING_STORE_INTENT_RECEIPT_MISMATCH')
    return operation_dir, intent


def _save_project(data_root, result, *, sqlite_state=False):
    project_id = result['local_project_scope']['project_id']
    path = data_root / 'projects' / project_id / 'creation.json'
    if path.exists():
        need(_read(path) == result, 'PROJECT_RECEIPT_CONFLICT')
        raw = path.read_bytes()
        reference = {'path': str(path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    else:
        reference = _publish(path, result)
    if not sqlite_state:
        _publish(data_root / 'installation' / 'active-project.json', {
            'schema_version': 'mas-active-project-selection/1.0',
            'installation_id': result['installation_id'], 'project_creation_receipt_ref': reference})
    return reference


def _prepare_pool(command, *, installation_id, data_root, initialize_pool, source_check, existing=None):
    request_id = existing['operation_id'] if existing is not None else command['request_id']
    operation_dir = data_root / 'installation' / 'operations' / request_id
    pool_path, native_path = operation_dir / 'pool.json', operation_dir / 'pool-native.json'
    original = _read(pool_path) if pool_path.exists() else existing
    if existing is not None:
        need(original == existing, 'ORIGINAL_POOL_READBACK_RECEIPT_CHANGED')
    def record_native(value):
        if native_path.exists():
            need(_read(native_path) == value, 'POOL_NATIVE_OBSERVATION_CONFLICT')
        else:
            _publish(native_path, value)
        return _read(native_path)
    pool = initialize_pool(installation_id=installation_id, request_id=request_id,
        data_root=data_root, source_check=source_check, record_native=record_native,
        resume_native=_read(native_path) if native_path.exists() else None, existing_receipt=original)
    if original is None:
        _publish(pool_path, pool)
    else:
        need(pool == original, 'ORIGINAL_POOL_READBACK_RECEIPT_CHANGED')
    return pool


def initialize_library_pool(command, *, installation_id, data_root, work_root, initialize_pool, source_check):
    """Original installer creates only the shared pool, without a project or Store."""
    _command(command, 'initialize_library_pool')
    source_check()
    data_root, work_root = no_reparse(data_root), no_reparse(work_root)
    data_identity = _root_identity(data_root)
    need(work_root.is_relative_to(data_root), 'INSTALLATION_WORK_ROOT_OUTSIDE_DATA_ROOT')
    receipt_path = data_root / 'installation/initialized-pool.json'
    request_path = data_root / 'installation/operations' / command['request_id'] / 'library-request.json'
    intent = dict(schema_version='mas-installation-library-pool-intent/1.0', command=command,
                  installation_id=installation_id, data_root_identity=data_identity)
    if request_path.exists():
        need(_read(request_path) == intent, 'INSTALLATION_REQUEST_CONFLICT')
    else:
        need(not receipt_path.exists() and not (data_root / 'installation/initialized.json').exists()
             and not (data_root / 'reference_pool').exists(), 'NEW_LIBRARY_POOL_ABSENT_PREIMAGE_REQUIRED')
        _publish(request_path, intent)
    _begin_lifecycle(data_root, command)
    previous = _read(receipt_path) if receipt_path.exists() else None
    if previous is not None:
        need(previous['request_id'] == command['request_id'] and previous['installation_id'] == installation_id
             and previous['data_root_identity'] == data_identity, 'LIBRARY_POOL_ORIGINAL_RECEIPT_CHANGED')
    pool = _prepare_pool(command, installation_id=installation_id, data_root=data_root,
        initialize_pool=initialize_pool, source_check=source_check, existing=previous['pool'] if previous else None)
    receipt = dict(schema_version='mas-installation-library-pool-receipt/1.0', request_id=command['request_id'],
                   installation_id=installation_id, data_root_identity=data_identity, pool=pool)
    need(previous is None or previous == receipt, 'LIBRARY_POOL_ORIGINAL_RECEIPT_CHANGED')
    source_check()
    reference = _publish(receipt_path, receipt) if previous is None else dict(path=str(receipt_path),
        bytes=len(receipt_path.read_bytes()), sha256=hashlib.sha256(receipt_path.read_bytes()).hexdigest())
    _finish_lifecycle(data_root, command, reference)
    return dict(status='LIBRARY_READY', receipt=receipt, receipt_ref=reference,
                project_Store_opened=False, project_created=False, calculation_executed=False)


def initialize_new_installation(command, *, installation_id, data_root, work_root,
                                original_store_class, initialize_pool, initialize_runtime_genesis,
                                lifecycle_profile_ref, source_check, sqlite_state=False):
    _command(command, 'initialize_new_installation')
    source_check()
    data_root, work_root = no_reparse(data_root), no_reparse(work_root)
    data_identity = _root_identity(data_root)
    need(work_root.is_relative_to(data_root), 'INSTALLATION_WORK_ROOT_OUTSIDE_DATA_ROOT')
    state = data_root / 'installation'
    pool_only = _read(state / 'initialized-pool.json') if (state / 'initialized-pool.json').exists() else None
    if pool_only is not None:
        need(pool_only['schema_version'] == 'mas-installation-library-pool-receipt/1.0'
             and pool_only['installation_id'] == installation_id and pool_only['data_root_identity'] == data_identity,
             'LIBRARY_POOL_ORIGINAL_RECEIPT_CHANGED')
    operation_dir = state / 'operations' / command['request_id']
    request_path, receipt_path = operation_dir / 'request.json', state / 'initialized.json'
    if receipt_path.exists():
        receipt = _read(receipt_path)
        need(receipt['request_id'] == command['request_id'] and receipt['installation_id'] == installation_id,
             'INSTALLATION_ALREADY_INITIALIZED')
    if request_path.exists():
        intent = _read(request_path)
        need(intent['command'] == command and intent['installation_id'] == installation_id and
             intent['data_root_identity'] == data_identity, 'INSTALLATION_REQUEST_CONFLICT')
    else:
        need(not receipt_path.exists() and not (data_root / 'store').exists()
             and (pool_only is not None or not (data_root / 'reference_pool').exists()), 'NEW_INSTALLATION_ABSENT_PREIMAGE_REQUIRED')
        intent = {'schema_version': 'mas-installation-initialization-intent/1.0', 'command': command,
                  'installation_id': installation_id, 'data_root_identity': data_identity,
                  'store_id': uuid.uuid4().hex, 'store_root': str(data_root / 'store')}
        _publish(request_path, intent)
    if receipt_path.exists():
        existing = recover_existing({'schema_version': command['schema_version'],
            'action': 'recover_existing', 'request_id': command['request_id']},
            installation_id=installation_id, data_root=data_root, work_root=work_root,
            original_store_class=original_store_class, source_check=source_check, sqlite_state=sqlite_state)
        _close_owner(existing['owner'])
        raw = receipt_path.read_bytes()
        reference = {'path': str(receipt_path), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        _finish_lifecycle(data_root, command, reference)
        return {'status': 'INITIALIZED', 'receipt': document(raw), 'receipt_ref': reference}
    source_check()
    _begin_lifecycle(data_root, command)
    pool = _prepare_pool(command, installation_id=installation_id, data_root=data_root,
        initialize_pool=initialize_pool, source_check=source_check, existing=pool_only['pool'] if pool_only else None)
    builtin_path = operation_dir / 'builtin-data.json'
    # Preserve an already committed legacy receipt when resuming that operation.
    # New installations never seed or select service data.
    builtin = _read(builtin_path) if builtin_path.exists() else None
    owner = _open_store(intent, operation_dir, original_store_class, allow_initialize=True)
    try:
        source_check()
        if sqlite_state:
            owner.enable_runtime_state()
        project = owner.create_local_project(_project_command(command))
        project_ref = _save_project(data_root, project, sqlite_state=sqlite_state)
        genesis = initialize_runtime_genesis(installation_id=installation_id,
            project_receipt_ref=project_ref, lifecycle_profile_ref=lifecycle_profile_ref,
            source_check=source_check)
        receipt = {'schema_version': 'mas-installation-initialization-receipt/1.0',
                   'request_id': command['request_id'], 'installation_id': installation_id,
                   'data_root_identity': data_identity, 'pool': pool,
                   **({'builtin_reference_data': builtin} if builtin is not None else {}),
                   'original_store': owner.initialization_receipt,
                   'runtime_genesis': genesis,
                   'first_project_creation_receipt_ref': project_ref}
        source_check()
        reference = _publish(receipt_path, receipt)
        _finish_lifecycle(data_root, command, reference)
        return {'status': 'INITIALIZED', 'receipt': receipt, 'receipt_ref': reference}
    finally:
        _close_owner(owner)


def create_new_project(command, *, original_store, source_check, sqlite_state=False, expected_project_id=None):
    _command(command, 'create_new_project')
    source_check()
    data_root = no_reparse(original_store.path.parent.parent)
    if not sqlite_state:
        _begin_lifecycle(data_root, command)
    result = (original_store.create_local_project(command, expected_project_id=expected_project_id)
              if sqlite_state else original_store.create_local_project(command))
    source_check()
    reference = _save_project(data_root, result, sqlite_state=sqlite_state)
    if not sqlite_state:
        _finish_lifecycle(data_root, command, reference)
    return {'status': 'CREATED', 'receipt': result, 'receipt_ref': reference}


def existing_project_choices(data_root, *, installation_id, continuity=None, sqlite_state=False):
    """Read the original creation receipts; selection verifies the Store record."""
    data_root = no_reparse(data_root)
    initialized = _read(data_root / 'installation/initialized.json')
    need(initialized['installation_id'] == installation_id, 'EXISTING_INSTALLATION_IDENTITY_CHANGED')
    if sqlite_state:
        identity = initialized['original_store']
        with store_continuity.read_project_store(data_root, initialized, continuity) as db:
            head, _, _ = runtime_state.selection(db, identity)
            rows = runtime_state.projects(db, identity)
        choices = [{'project_id': store_continuity.project_scope(row, initialized, continuity)['project_id'],
                    'project_name': row['project_name'], 'project_creation_request_id': row['request_id']}
                   for row in rows]
        return {'current_project_id': head['project_id'], 'projects': choices}
    selected = _read(data_root / 'installation/active-project.json')
    need(selected['installation_id'] == installation_id, 'ACTIVE_PROJECT_INSTALLATION_CHANGED')
    current = _exact(selected['project_creation_receipt_ref'], data_root)
    choices = []
    root = no_reparse(data_root / 'projects')
    for folder in sorted(root.iterdir()):
        if not folder.is_dir(): continue
        path = folder / 'creation.json'
        if not path.exists(): continue
        row = _read(path)
        scope = store_continuity.project_scope(row, initialized, continuity)
        need(row['installation_id'] == installation_id and row['store_id'] == initialized['original_store']['store_id']
             and folder.name == scope['project_id'],
             'PROJECT_SELECTION_RECEIPT_IDENTITY_CHANGED')
        choices.append({'project_id':scope['project_id'], 'project_name':row['project_name'],
                        'project_creation_request_id':row['request_id']})
    return {'current_project_id':current['local_project_scope']['project_id'], 'projects':choices}


def select_existing_project(command, *, original_store, source_check, continuity=None, sqlite_state=False):
    """Select an existing original project without creating a session or result."""
    _command(command, 'select_existing_project')
    source_check()
    data_root = no_reparse(original_store.path.parent.parent)
    initialized = _read(data_root / 'installation/initialized.json')
    need(original_store.initialization_receipt == initialized['original_store'], 'EXISTING_STORE_RECEIPT_CHANGED')
    if sqlite_state:
        def verify_target(target):
            scope = store_continuity.project_scope(target, initialized, continuity)
            need(scope['store'] == original_store.active_native_database, 'PROJECT_SELECTION_WRITER_CHANGED')
            source_check()

        target = original_store.select_local_project(command, verify_project=verify_target)
        verify_target(target)
        source_check()
        reference = _save_project(data_root, target, sqlite_state=True)
        return {'status':'SELECTED', 'receipt':target, 'receipt_ref':reference,
                'new_project_created':False, 'calculation_executed':False}
    selected = _read(data_root / 'installation/active-project.json')
    need(selected['installation_id'] == initialized['installation_id'], 'ACTIVE_PROJECT_INSTALLATION_CHANGED')
    current = _exact(selected['project_creation_receipt_ref'], data_root)
    pending = read_pending_lifecycle(data_root)
    same_request = pending is not None and pending['command'] == command
    current_id = current['local_project_scope']['project_id']
    need(current_id == command['expected_project_id'] or same_request and current_id == command['project_id'],
         'PROJECT_SELECTION_CURRENT_PROJECT_CHANGED')
    target = _read(data_root / 'projects' / command['project_id'] / 'creation.json')
    scope = store_continuity.project_scope(target, initialized, continuity)
    need(target['request_id'] == command['project_creation_request_id'] and
         target['local_project_scope']['project_id'] == command['project_id'] and
         target['installation_id'] == initialized['installation_id'] and
         target['store_id'] == initialized['original_store']['store_id'] and
         scope['store'] == getattr(original_store, 'active_native_database', initialized['original_store']['store']),
         'PROJECT_SELECTION_RECEIPT_IDENTITY_CHANGED')
    need(original_store.read_local_project_creation(target['request_id']) == target,
         'PROJECT_SELECTION_ORIGINAL_STORE_MISMATCH')
    _begin_lifecycle(data_root, command)
    source_check()
    reference = _save_project(data_root, target)
    _finish_lifecycle(data_root, command, reference)
    return {'status':'SELECTED', 'receipt':target, 'receipt_ref':reference,
            'new_project_created':False, 'calculation_executed':False}


def recover_existing(command, *, installation_id, data_root, work_root,
                     original_store_class, source_check, continuity=None, sqlite_state=False):
    _command(command, 'recover_existing')
    source_check()
    data_root = no_reparse(data_root)
    receipt = _read(data_root / 'installation' / 'initialized.json')
    need(receipt['installation_id'] == installation_id and receipt['data_root_identity'] == _root_identity(data_root),
         'EXISTING_INSTALLATION_IDENTITY_CHANGED')
    if sqlite_state:
        selector, project, head, _ = read_project_selection(data_root, receipt, continuity=continuity,
                                                           sqlite_state=True)
    else:
        selector = _read(data_root / 'installation' / 'active-project.json')
        project = _exact(selector['project_creation_receipt_ref'], data_root)
    need(selector['installation_id'] == installation_id, 'ACTIVE_PROJECT_INSTALLATION_CHANGED')
    store_continuity.project_scope(project, receipt, continuity)
    operation_dir, intent = _existing_intent(receipt, data_root)
    owner = _open_store(intent, operation_dir, original_store_class, allow_initialize=False,
                        continuity=continuity)
    try:
        need(owner.initialization_receipt == receipt['original_store'], 'EXISTING_STORE_RECEIPT_CHANGED')
        if sqlite_state:
            current, _, selected = owner.read_active_local_project()
            need(current == head and selected == project, 'ACTIVE_PROJECT_CHANGED_DURING_STORE_OPEN')
        else:
            need(_read(data_root / 'installation/active-project.json') == selector
                 and _exact(selector['project_creation_receipt_ref'], data_root) == project,
                 'ACTIVE_PROJECT_CHANGED_DURING_STORE_OPEN')
        stored = owner.read_local_project_creation(project['request_id'])
        need(stored == project, 'ACTIVE_PROJECT_ORIGINAL_STORE_MISMATCH')
        source_check()
        return {'owner': owner, 'project': project, 'initialization_receipt': receipt}
    except BaseException:
        _close_owner(owner)
        raise


def validate_closed_store_backup_capability(profile):
    """Optional closed-copy capability bound to one independently selected plan."""
    if 'closed_store_backup' not in profile:
        return False
    value = profile['closed_store_backup']
    need(type(value) is dict and set(value) == {
        'schema_version', 'action', 'source_mode', 'activation_allowed', 'selected_plan_ref'}
        and {key: value[key] for key in value if key != 'selected_plan_ref'} == {
        'schema_version': 'mas-closed-store-backup-capability/1.0',
        'action': 'closed_store_backup', 'source_mode': 'normal_closed_read_only',
        'activation_allowed': False} and value.get('activation_allowed') is False,
        'INSTALLATION_CLOSED_STORE_BACKUP_CAPABILITY_REQUIRED')
    reference = value['selected_plan_ref']
    need(type(reference) is dict and set(reference) == {'path', 'bytes', 'sha256'}
        and type(reference['path']) is str and bool(reference['path'])
        and type(reference['bytes']) is int and 0 < reference['bytes'] <= 65536
        and type(reference['sha256']) is str and len(reference['sha256']) == 64
        and all(char in '0123456789abcdef' for char in reference['sha256']),
        'INSTALLATION_CLOSED_STORE_BACKUP_CAPABILITY_REQUIRED')
    return True


def read_lifecycle_profile(config, *, installation_record, read_exact, source_check):
    """Read the independently selected creator profile through existing custody."""
    source_check()
    binding = config['owner_cold_start_binding']
    need(binding['schema_version'] == 'mas-owner-cold-start-binding/1.2', 'INSTALLATION_RUNTIME_BINDING_VERSION')
    reference = binding['lifecycle_profile_ref']
    selected = installation_record['configuration_refs']['lifecycle_profile']
    need(all(reference[key] == selected[key] for key in ('bytes', 'sha256')),
         'INDEPENDENT_INSTALLED_LIFECYCLE_PROFILE_REQUIRED')
    raw = read_exact(reference)
    profile = document(raw)
    need(profile.get('schema_version') == 'mas-qualified-installation-lifecycle/1.0'
         and profile.get('decision') == 'accepted_parameterized_original_installation_lifecycle'
         and profile.get('owner') == 'multi_agent_system'
         and profile.get('fixture_only') is False
         and set(profile.get('actions', [])) in ({
             'initialize_new_installation', 'create_new_project', 'recover_existing'}, {
             'initialize_new_installation', 'create_new_project', 'recover_existing', 'select_existing_project'}, {
             'initialize_new_installation', 'initialize_library_pool', 'create_new_project', 'recover_existing', 'select_existing_project'}),
         'QUALIFIED_ORIGINAL_INSTALLER_LIFECYCLE_PROFILE_REQUIRED')
    validate_closed_store_backup_capability(profile)
    return reference, raw, profile


def installed_store_continuity(ports):
    record = ports['installation_record']
    _, _, profile = read_lifecycle_profile(ports['profile'], installation_record=record,
        read_exact=ports['read_exact'], source_check=ports['source_check'])
    return store_continuity.select(ports['layout']['data_root'], record, profile.get(store_continuity.SELECTION))


class InstallationRuntimeAdmission:
    """Read-held installation/project admission, followed by original Store readback."""
    def __init__(self, config, installation_record, layout, read_exact, source_check, *, library_only=False):
        self.config, self.record, self.layout = config, installation_record, layout
        self.read_exact, self.source_check = read_exact, source_check
        self.closed = False
        self.store_verified = False
        self.sqlite_state = runtime_state.selected(installation_record)
        self.original_writer = None
        self.original_open_pending = False
        need(type(library_only) is bool, 'INSTALLATION_LIBRARY_CONTEXT_REQUIRED')
        self.library_only = library_only
        binding = config['owner_cold_start_binding']
        self.profile_ref, self.profile_raw, self.profile = read_lifecycle_profile(config,
            installation_record=installation_record, read_exact=read_exact, source_check=source_check)
        self.data_root = no_reparse(layout['data_root'])
        self.data_identity = _root_identity(self.data_root)
        self.store_continuity = store_continuity.select(
            self.data_root, self.record, self.profile.get(store_continuity.SELECTION))
        need(binding['initialization_receipt_locator'] == 'installation/initialized.json'
             and binding['active_project_locator'] == 'installation/active-project.json',
             'INSTALLATION_FIXED_STATE_LOCATORS_REQUIRED')
        self.receipt_path = self.data_root / binding['initialization_receipt_locator']
        if library_only:
            pool_receipt = self.data_root / 'installation/initialized-pool.json'
            if pool_receipt.exists():
                self.receipt_path = pool_receipt
            self.initialization = _read(self.receipt_path)
            need(self.initialization.get('schema_version') in (
                'mas-installation-library-pool-receipt/1.0', 'mas-installation-initialization-receipt/1.0'),
                'INSTALLATION_LIBRARY_RECEIPT_SCHEMA_REQUIRED')
            self.original_project_scope = None
            self.policy = {}
            self.admission_pin = self.profile_ref['sha256']
            self.receipt = dict(schema_version='mas-installed-library-runtime-admission/1.0',
                installation_id=self.initialization['installation_id'], lifecycle_profile_ref=self.profile_ref,
                project_Store_opened=False, project_created=False)
            self.replay()
            return
        self.selector_path = self.data_root / binding['active_project_locator']
        self.initialization = _read(self.receipt_path)
        if self.sqlite_state:
            native = (self.initialization['original_store']['store'] if self.store_continuity is None
                      else self.store_continuity['after'])
            self.database_path = no_reparse(native['database_path'])
            self.preopen_stamp = self._database_stamp()
        self.selector, self.project, self.selection_head, _ = read_project_selection(
            self.data_root, self.initialization, continuity=self.store_continuity, sqlite_state=self.sqlite_state)
        if self.sqlite_state:
            need(self._database_stamp() == self.preopen_stamp, 'INSTALLATION_SQLITE_SELECTION_CHANGED_DURING_READ')
        self.original_project_scope = store_continuity.project_scope(
            self.project, self.initialization, self.store_continuity)
        self.original_project_scope_raw = canonical(self.original_project_scope)
        self.policy = {'original_store': self.original_project_scope}
        self.database_path = Path(self.original_project_scope['store']['database_path'])
        self.admission_pin = self.profile_ref['sha256']
        self.receipt = {'schema_version': 'mas-installed-project-runtime-admission/1.0',
                        'installation_id': self.initialization['installation_id'],
                        'project_id': self.original_project_scope['project_id'],
                        'lifecycle_profile_ref': self.profile_ref,
                        'project_creation_receipt_ref': self.selector['project_creation_receipt_ref'],
                        'original_store_verified': False, 'snapshot_required_for_startup': False}
        self.replay()

    def replay(self):
        need(not self.closed, 'INSTALLATION_RUNTIME_ADMISSION_CLOSED')
        self.source_check()
        need(self.read_exact(self.profile_ref) == self.profile_raw, 'INSTALLED_LIFECYCLE_PROFILE_CHANGED')
        self.replay_identity()

    def _database_stamp(self):
        path = no_reparse(self.database_path)
        info = path.stat()
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns

    def prepare_original_writer_open(self):
        self.replay()
        self.original_open_pending = True

    def replay_identity(self):
        """Keep native installation/project/Store checks fresh inside a protected read."""
        need(not self.closed, 'INSTALLATION_RUNTIME_ADMISSION_CLOSED')
        if self.__dict__.get('_bim_mas_root_pin') is None:
            # Pin first, then check, so the checked identity is the one that stays held.
            pin = _pin_directory(self.data_root)
            need(_root_identity(self.data_root) == self.data_identity == self.initialization['data_root_identity'],
                 'INSTALLATION_RUNTIME_DATA_ROOT_CHANGED')
            if pin is not None:
                import weakref
                self._bim_mas_root_pin = pin
                # Released with the admission even on paths that never call close().
                self._bim_mas_root_pin_release = weakref.finalize(self, pin[0].CloseHandle, pin[1])
        need(self.data_identity == self.initialization['data_root_identity'], 'INSTALLATION_RUNTIME_DATA_ROOT_CHANGED')
        if self.library_only:
            need(_read(self.receipt_path) == self.initialization
                 and self.initialization['installation_id'] == self.record['installation_id'],
                 'INSTALLATION_LIBRARY_RECEIPT_CHANGED')
            pool = self.initialization['pool']
            need(pool['installation_id'] == self.record['installation_id']
                 and pool['operation_id'] == pool['creator']['operation_id']
                 and pool['project_Store_opened'] is False and pool['scientific_admission_created'] is False,
                 'INSTALLATION_LIBRARY_POOL_RECEIPT_JOIN')
            if self.initialization['schema_version'] == 'mas-installation-library-pool-receipt/1.0':
                need(pool['operation_id'] == self.initialization['request_id'], 'INSTALLATION_LIBRARY_POOL_OPERATION_CHANGED')
                full_path = self.data_root / 'installation/initialized.json'
                if full_path.exists():
                    full = _read(full_path)
                    need(full['installation_id'] == self.record['installation_id'] and full['pool'] == pool,
                         'INSTALLATION_LIBRARY_PROJECT_POOL_DIVERGED')
            return
        # BIM-MAS speed-up: re-read and compare the receipt only when its file stamp changed.
        info = self.receipt_path.stat()
        stamp = (info.st_ino, info.st_size, info.st_mtime_ns)
        if self.__dict__.get('_bim_mas_receipt_stamp') != stamp:
            need(_read(self.receipt_path) == self.initialization, 'INSTALLATION_OR_PROJECT_SELECTION_CHANGED')
            self._bim_mas_receipt_stamp = stamp
        if self.sqlite_state:
            if self.original_writer is None:
                stamp = self._database_stamp()
                if stamp != self.preopen_stamp:
                    # The guarded Owner open permits only its original Store connection.
                    need(not self.original_open_pending, 'INSTALLATION_SQLITE_SELECTION_CHANGED_BEFORE_OPEN')
                    selector, project, head, _ = read_project_selection(self.data_root, self.initialization,
                        continuity=self.store_continuity, sqlite_state=True)
                    need((selector, project, head) == (self.selector, self.project, self.selection_head),
                         'INSTALLATION_OR_PROJECT_SELECTION_CHANGED')
                    # Retain the stamp from before the read so a concurrent write is rechecked.
                    self.preopen_stamp = stamp
            else:
                need(self.original_writer.read_active_local_project(head_only=True) == self.selection_head,
                     'INSTALLATION_OR_PROJECT_SELECTION_CHANGED')
        else:
            need(_read(self.selector_path) == self.selector, 'INSTALLATION_OR_PROJECT_SELECTION_CHANGED')
        if not self.sqlite_state and self.store_continuity is not None:
            need(_exact(self.selector['project_creation_receipt_ref'], self.data_root) == self.project,
                 'INSTALLATION_SELECTED_PROJECT_RECEIPT_CHANGED')
        installation_id = self.record['installation_id']
        need(self.initialization['installation_id'] == self.selector['installation_id'] ==
             self.project['installation_id'] == installation_id, 'INSTALLATION_PROJECT_RECEIPT_JOIN')
        need(self.project['store_id'] == self.initialization['original_store']['store_id'] and
             self.original_project_scope['schema_version'] == 'mas-local-project-scope/1.1',
             'INSTALLATION_PROJECT_STORE_SCOPE_JOIN')
        expected = self.original_project_scope['store']
        path = no_reparse(self.database_path)
        info = path.stat()
        need(path.is_relative_to(self.data_root) and info.st_nlink == 1 and
             expected == {'database_path': path.as_posix(), 'device': info.st_dev, 'inode': info.st_ino},
             'INSTALLATION_RUNTIME_STORE_IDENTITY_CHANGED')

    def verify_open_store(self, owner):
        new_writer = self.sqlite_state and self.original_writer is not owner
        if not new_writer:
            self.replay()
        result = self._verify_original_writer(owner)
        if new_writer:
            self.replay()
        return result

    def _verify_original_writer(self, owner):
        """Writer readback; callers retain fresh installation and source admission."""
        need(owner.initialization_receipt == self.initialization['original_store'] and
             getattr(owner, 'active_native_database', owner.initialization_receipt['store'])
                 == self.original_project_scope['store'],
             'INSTALLED_PROJECT_ORIGINAL_WRITER_READBACK_REQUIRED')
        if not self.sqlite_state or self.original_writer is not owner:
            need(owner.read_local_project_creation(self.project['request_id']) == self.project,
                 'INSTALLED_PROJECT_ORIGINAL_WRITER_READBACK_REQUIRED')
        if self.sqlite_state and self.original_writer is not owner:
            head, _, project = owner.read_active_local_project()
            need(head == self.selection_head and project == self.project,
                 'INSTALLATION_SQLITE_SELECTION_CHANGED_DURING_WRITER_OPEN')
            self.original_writer = owner
        self.store_verified = True
        self.receipt['original_store_verified'] = True
        return self.original_project_scope

    def verify_store_successor_for_reader(self, owner, *, format, continuity_ref):
        self.replay_identity()
        value = self.store_continuity
        selected = self.profile.get(store_continuity.SELECTION)
        need(value is not None and value['format'] == format
             and owner.initialization_receipt == self.initialization['original_store']
             and owner.active_native_database == value['after']
             and all(selected[k] == continuity_ref[k] for k in ('bytes', 'sha256')),
             'STORE_SUCCESSOR_READER_CONTINUITY_NOT_SELECTED')
        return {'store_id': value['store_id'], 'native_database': value['after'],
                'continuity_ref': continuity_ref}

    def close(self):
        # The original caller owns read_exact's Source/native lifetime.
        self.closed = True
        self.original_writer = None
        self.__dict__.pop('_bim_mas_root_pin', None)
        release = self.__dict__.pop('_bim_mas_root_pin_release', None)
        if release is not None:
            release()


def bind_runtime_profile(config, *, installation_record, layout, read_exact, source_check, library_only=False):
    return InstallationRuntimeAdmission(config, installation_record, layout, read_exact, source_check, library_only=library_only)


def open_initialized_project(admission, *, original_store_class, original_entry_class,
                             before_store_constructor=None):
    """Bind the original runtime entry without creating a snapshot or running science."""
    admission.replay()
    operation_dir, intent = _existing_intent(admission.initialization, admission.data_root)
    owner = _open_store(intent, operation_dir, original_store_class, allow_initialize=False,
                        before_store_constructor=before_store_constructor, continuity=admission.store_continuity)
    try:
        admission.verify_open_store(owner)
        entry = original_entry_class(original_store=owner,
                                     project_scope_raw=admission.original_project_scope_raw)
        admission.replay()
        return owner, entry
    except BaseException:
        _close_owner(owner)
        raise
