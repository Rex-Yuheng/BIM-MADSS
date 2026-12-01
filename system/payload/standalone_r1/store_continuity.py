"""Select a staged Store replacement through exact Original Owner evidence."""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import stat

from .standalone_core import canonical, document, need, no_reparse


FORMAT = 'mas-agent-run-owner-legacy-append-request-ref/1.0'
ARCHIVE_ALIAS_READER = 'mas-original-archive-alias/1.0'
SELECTION = 'store_successor_ref'
OPERATION = 'mas-original-store-successor-operation/1.0'
BUILD = 'mas-original-store-successor-build/1.0'
ACTIVATION = 'mas-original-store-successor-activation/1.0'
RETIREMENT_BUILD = 'mas-original-store-successor-build/2.0'
RETIREMENT_ACTIVATION = 'mas-original-store-successor-activation/2.0'
BUILD_FIELDS = {'schema_version', 'operation_id', 'format', 'installation_id', 'store_id',
                'before', 'after', 'before_snapshot', 'after_snapshot', 'checkpoint_refs', 'verification'}
FIELDS = {
    'schema_version', 'operation_id', 'installation_id', 'store_id', 'format',
    'before', 'after', 'initialization_ref', 'projects', 'close_attempt_id',
    'before_snapshot', 'after_snapshot', 'build_ref', 'checkpoint_refs',
}
RETIREMENT_FIELDS = {'predecessor_activation_ref', 'original_before', 'archive_manifest_ref'}


def exact_bytes(data_root, ref):
    need(type(ref) is dict and set(ref) == {'path', 'bytes', 'sha256'}
         and type(ref['bytes']) is int and 0 < ref['bytes'] <= 64 * 1024 * 1024
         and type(ref['sha256']) is str and re.fullmatch('[0-9a-f]{64}', ref['sha256']),
         'STORE_SUCCESSOR_EXACT_REFERENCE_REQUIRED')
    path = no_reparse(ref['path'])
    need(path.is_relative_to(data_root) and path.is_file() and path.stat().st_nlink == 1,
         'STORE_SUCCESSOR_REFERENCE_OUTSIDE_CUSTODY')
    with path.open('rb') as stream:
        raw = stream.read(ref['bytes'] + 1)
    need(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
         'STORE_SUCCESSOR_REFERENCE_CHANGED')
    return raw


def verify_reference(data_root, ref):
    path = no_reparse(ref['path'])
    need(path.is_relative_to(data_root) and path.is_file() and path.stat().st_nlink == 1,
         'STORE_SUCCESSOR_REFERENCE_OUTSIDE_CUSTODY')
    from explicit_source_pool_r1 import _open_read_locked_source
    with _open_read_locked_source(path) as stream:
        before = os.fstat(stream.fileno())
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        after = path.stat()
    need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
         and before.st_size == ref['bytes'] and digest == ref['sha256'],
         'STORE_SUCCESSOR_REFERENCE_CHANGED')
    return path


def _windows_file_identity(stream):
    import ctypes
    from ctypes import wintypes
    import msvcrt

    class FileIdInfo(ctypes.Structure):
        _fields_ = (('volume_serial', ctypes.c_uint64), ('file_id', ctypes.c_ubyte * 16))

    # Dynamo's Python 3.9 reports only the low 32 bits of the volume serial in
    # os.stat. Read the full identity used by the original Owner's Python.
    get_file_information = ctypes.WinDLL('kernel32', use_last_error=True).GetFileInformationByHandleEx
    get_file_information.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD)
    get_file_information.restype = wintypes.BOOL
    info = FileIdInfo()
    file_id_info = 18  # FILE_INFO_BY_HANDLE_CLASS.FileIdInfo
    if not get_file_information(msvcrt.get_osfhandle(stream.fileno()),
                                file_id_info, ctypes.byref(info), ctypes.sizeof(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    return info.volume_serial, int.from_bytes(bytes(info.file_id), 'little')


def native_database(path):
    path = no_reparse(path)
    if os.name == 'nt':
        with path.open('rb') as stream:
            info = os.fstat(stream.fileno())
            device, inode = _windows_file_identity(stream)
    else:
        info = path.stat()
        device, inode = info.st_dev, info.st_ino
    need(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and inode,
         'STORE_SUCCESSOR_NATIVE_FILE_REQUIRED')
    return {'database_path': path.as_posix(), 'device': device, 'inode': inode}


@contextmanager
def read_project_store(data_root, initialized, continuity=None):
    """Read project metadata from one transaction in the pinned original Store."""
    store = initialized['original_store']['store'] if continuity is None else continuity['after']
    path = no_reparse(store['database_path'])
    need(path == no_reparse(data_root / 'store/application.sqlite3')
         and native_database(path) == store, 'SQLITE_RUNTIME_ORIGINAL_STORE_CHANGED')
    db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=1)
    try:
        db.execute('BEGIN')
        yield db
        need(native_database(path) == store, 'SQLITE_RUNTIME_ORIGINAL_STORE_CHANGED')
    finally:
        db.close()


def _verify_commit(operation, reference):
    committed = operation / 'committed.json'
    need(not (operation / 'rollback-intent.json').exists(), 'STORE_SUCCESSOR_ROLLBACK_IN_PROGRESS_OR_COMPLETE')
    need(no_reparse(committed).is_file() and committed.stat().st_nlink == 1,
         'STORE_SUCCESSOR_ACTIVATION_NOT_COMMITTED')
    marker = document(committed.read_bytes())
    intent = no_reparse(operation / 'publication-intent.json')
    need(type(marker) is dict and set(marker) == {'schema_version', 'activation_ref', 'compatible_source_origin'}
         and marker['schema_version'] == OPERATION and marker['activation_ref'] == reference
         and intent.is_file() and intent.stat().st_nlink == 1 and intent.read_bytes() == canonical(marker),
         'STORE_SUCCESSOR_ACTIVATION_NOT_COMMITTED')


def historical_before(continuity):
    return continuity.get('original_before', continuity['before'])


class _SelectedContinuity(dict):
    """Exact receipt fields with the verified native history kept in memory."""

    def __init__(self, receipt, historical_stores):
        super().__init__(receipt)
        self.historical_stores = historical_stores


def historical_project_stores(continuity, created_on):
    history = (continuity.historical_stores if isinstance(continuity, _SelectedContinuity)
               else (historical_before(continuity), continuity['before']))
    if created_on not in history:
        return ()
    if history[0] == history[-1]:
        return (dict(created_on),)
    return tuple(dict(store) for store in history[history.index(created_on):])


def activation_action(receipt):
    if receipt['schema_version'] == RETIREMENT_ACTIVATION:
        return 'activate_group_retirement_successor'
    return 'activate_legacy_append_successor'


def select(data_root, record, reference, *, require_active=True):
    """A caller can select only the receipt pinned in its qualified lifecycle profile."""
    floor = record.get('minimum_store_reader', ())
    need((reference is not None) == (FORMAT in floor), 'STORE_SUCCESSOR_READER_FLOOR_JOIN')
    if reference is None:
        return None
    receipt = _select(data_root, record, reference, require_active=require_active)
    need((ARCHIVE_ALIAS_READER in floor) == (receipt['schema_version'] == RETIREMENT_ACTIVATION),
         'STORE_SUCCESSOR_ARCHIVE_READER_FLOOR_JOIN')
    return receipt


def _read_hop(data_root, record, reference, *, require_committed):
    receipt = document(exact_bytes(data_root, reference))
    retirement = type(receipt) is dict and receipt.get('schema_version') == RETIREMENT_ACTIVATION
    need(type(receipt) is dict
         and set(receipt) == (FIELDS | RETIREMENT_FIELDS if retirement else FIELDS)
         and receipt['schema_version'] == (RETIREMENT_ACTIVATION if retirement else ACTIVATION)
         and receipt['format'] == FORMAT
         and receipt['installation_id'] == record['installation_id']
         and type(receipt['operation_id']) is str and re.fullmatch('[0-9a-f]{32}', receipt['operation_id']),
         'STORE_SUCCESSOR_ACTIVATION_SHAPE')
    operation = data_root / 'installation/store-successors' / receipt['operation_id']
    need(no_reparse(reference['path']) == operation / 'activation.json'
         and no_reparse(receipt['build_ref']['path']) == operation / 'build.json',
         'STORE_SUCCESSOR_FIXED_OPERATION_PATH')
    before, after = receipt['before'], receipt['after']
    path = (data_root / 'store/application.sqlite3').as_posix()
    need(all(type(identity) is dict and set(identity) == {'database_path', 'device', 'inode'}
             and identity['database_path'] == path and type(identity['device']) is int
             and type(identity['inode']) is int and identity['inode'] > 0
             for identity in (before, after))
         and before['device'] == after['device'] and before['inode'] != after['inode'],
         'STORE_SUCCESSOR_EXACT_NATIVE_TRANSITION')
    projects = receipt['projects']
    need(type(projects) is dict and bool(projects), 'STORE_SUCCESSOR_PROJECT_ROSTER_REQUIRED')
    if retirement:
        need(no_reparse(receipt['archive_manifest_ref']['path']) == operation / 'archive-manifest.json',
             'STORE_SUCCESSOR_COMMITTED_PREDECESSOR_JOIN')
    build = document(exact_bytes(data_root, receipt['build_ref']))
    build_fields = BUILD_FIELDS | {'archive_manifest_ref'} if retirement else BUILD_FIELDS
    need(type(build) is dict and set(build) == build_fields
         and build['schema_version'] == (RETIREMENT_BUILD if retirement else BUILD)
         and build['operation_id'] == receipt['operation_id']
         and build['installation_id'] == receipt['installation_id']
         and build['store_id'] == receipt['store_id'] and build['format'] == FORMAT
         and build['before_snapshot'] == receipt['before_snapshot']
         and build['after_snapshot'] == receipt['after_snapshot']
         and build['before'] == before and build['after'] == after,
         'STORE_SUCCESSOR_BUILD_ACTIVATION_JOIN')
    verification = build['verification']
    compact = verification.get('reviewed_legacy_view_reference_conversion') if isinstance(verification, dict) else None
    if compact is not None:
        need(compact.get('reader_capability') == 'mas-reviewed-legacy-result-view-refs/1.0'
             and compact['reader_capability'] in record.get('minimum_store_reader', ()),
             'STORE_SUCCESSOR_LEGACY_RESULT_READER_REQUIRED')
    need(type(verification) is dict, 'STORE_SUCCESSOR_BUILD_LOGICAL_EQUIVALENCE_REQUIRED')
    required_formats = verification.get('reviewed_preparation_reader_capabilities', [])
    need(type(required_formats) is list and set(required_formats) <= {'mas-reviewed-lcc-operands-ref/1.0', 'mas-reviewed-eco-preparation-parent-ref/1.0', 'mas-original-optimization-archive-alias/1.0', 'mas-original-historical-head-archive-alias/1.0'}
         and set(required_formats) <= set(record.get('minimum_store_reader', ())),
         'STORE_SUCCESSOR_PREPARATION_READER_REQUIRED')
    if retirement:
        need(build['archive_manifest_ref'] == receipt['archive_manifest_ref']
             and verification.get('survivor_rows_equal') is True
             and all(type(verification.get(key)) is int and verification[key] > 0
                     for key in ('archived_rows', 'archived_groups'))
             and verification['archived_rows'] >= verification['archived_groups'],
             'STORE_SUCCESSOR_BUILD_ARCHIVE_EQUIVALENCE_REQUIRED')
    else:
        need(verification.get('logical_rows_equal') is True and verification.get('converted_requests', 0) > 0,
             'STORE_SUCCESSOR_BUILD_LOGICAL_EQUIVALENCE_REQUIRED')
    need(type(receipt['checkpoint_refs']) is list and receipt['checkpoint_refs']
         and build['checkpoint_refs'] == receipt['checkpoint_refs']
         and len({ref['path'] for ref in receipt['checkpoint_refs']}) == len(receipt['checkpoint_refs']),
         'STORE_SUCCESSOR_CHECKPOINT_ROSTER_REQUIRED')
    if require_committed:
        _verify_commit(operation, reference)
    return receipt, operation


def _select(data_root, record, reference, *, require_active):
    receipt, operation = _read_hop(data_root, record, reference, require_committed=require_active)
    child = receipt
    history = [receipt['before']]
    operations = {receipt['operation_id']}
    inodes = {receipt['before']['inode'], receipt['after']['inode']}
    while child['schema_version'] == RETIREMENT_ACTIVATION:
        previous, _ = _read_hop(data_root, record, child['predecessor_activation_ref'], require_committed=True)
        need(previous['operation_id'] not in operations and previous['before']['inode'] not in inodes
             and child['original_before'] == historical_before(previous) and child['before'] == previous['after']
             and child['store_id'] == previous['store_id'] and child['initialization_ref'] == previous['initialization_ref']
             and all(child['projects'].get(key) == ref for key, ref in previous['projects'].items()),
             'STORE_SUCCESSOR_COMMITTED_PREDECESSOR_JOIN')
        operations.add(previous['operation_id'])
        inodes.add(previous['before']['inode'])
        history.append(previous['before'])
        child = previous
    history.reverse()
    initialized = document(exact_bytes(data_root, receipt['initialization_ref']))
    need(no_reparse(receipt['initialization_ref']['path']) == data_root / 'installation/initialized.json'
         and initialized['installation_id'] == receipt['installation_id']
         and initialized['original_store']['store_id'] == receipt['store_id']
         and initialized['original_store']['store'] == historical_before(receipt),
         'STORE_SUCCESSOR_HISTORICAL_INSTALLATION_JOIN')
    projects = receipt['projects']
    for project_id, ref in projects.items():
        need(re.fullmatch('[0-9a-f]{32}', project_id)
             and no_reparse(ref['path']) == data_root / 'projects' / project_id / 'creation.json',
             'STORE_SUCCESSOR_EXACT_PROJECT_PATH')
        project = document(exact_bytes(data_root, ref))
        need(project['installation_id'] == receipt['installation_id'] and project['store_id'] == receipt['store_id']
             and project['local_project_scope']['project_id'] == project_id
             and project['local_project_scope']['store'] in history,
             'STORE_SUCCESSOR_HISTORICAL_PROJECT_JOIN')
    if not require_active and not (operation / 'committed.json').exists():
        projects_root = no_reparse(data_root / 'projects')
        actual_projects = {item.name for item in projects_root.iterdir()
                           if item.is_dir() and no_reparse(item / 'creation.json').is_file()}
        need(actual_projects == set(projects), 'STORE_SUCCESSOR_PROJECT_ROSTER_INCOMPLETE')
    if require_active:
        after = receipt['after']
        need(native_database(after['database_path']) == after, 'STORE_SUCCESSOR_ACTIVE_NATIVE_IDENTITY_CHANGED')
    return _SelectedContinuity(receipt, tuple(history))


def project_scope(project, initialized, continuity):
    """Resolve effective native identity without rewriting the historical project."""
    scope = project['local_project_scope']
    store = initialized['original_store']
    need(project['store_id'] == store['store_id'], 'INSTALLATION_PROJECT_STORE_SCOPE_JOIN')
    if continuity is None:
        need(scope['store'] == store['store'], 'INSTALLATION_PROJECT_STORE_SCOPE_JOIN')
        return scope
    if scope['store'] == continuity['after'] and scope['project_id'] not in continuity['projects']:
        return scope
    need(historical_project_stores(continuity, scope['store'])
         and scope['project_id'] in continuity['projects']
         and hashlib.sha256(canonical(project)).hexdigest() == continuity['projects'][scope['project_id']]['sha256'],
         'STORE_SUCCESSOR_PROJECT_NOT_SELECTED')
    return {**scope, 'store': continuity['after']}


def closed_snapshot(continuity, attempt, snapshot):
    if continuity is None or attempt is None or attempt['attempt_id'] != continuity['close_attempt_id']:
        return snapshot
    need(snapshot == continuity['before_snapshot'], 'STORE_SUCCESSOR_CLOSE_PREIMAGE_CHANGED')
    return continuity['after_snapshot']


def business_store(config):
    """The original handoff namespace keeps its historical Store identity."""
    store = config['original_store']
    continuity = config.get('_store_continuity')
    if continuity is None:
        return store
    before = historical_before(continuity)
    return {**store, 'device': before['device'], 'inode': before['inode']}


def _commit_once(path, value):
    raw = canonical(value)
    if path.exists():
        need(path.read_bytes() == raw, 'STORE_SUCCESSOR_OPERATION_REPLAY_CONFLICT')
        return
    staged = path.with_suffix('.stage')
    if staged.exists():
        need(staged.read_bytes() == raw, 'STORE_SUCCESSOR_OPERATION_STAGE_CONFLICT')
    else:
        with staged.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    # Windows rename fails when the destination already exists.
    staged.rename(path)
    need(path.read_bytes() == raw, 'STORE_SUCCESSOR_OPERATION_READBACK_CHANGED')


def replace_native(staged, live, retained):
    import ctypes
    from ctypes import wintypes
    native = ctypes.WinDLL('kernel32', use_last_error=True).ReplaceFileW
    native.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR,
                       wintypes.DWORD, wintypes.LPVOID, wintypes.LPVOID)
    native.restype = wintypes.BOOL
    if not native(str(live), str(staged), str(retained), 0, None, None):
        raise ctypes.WinError(ctypes.get_last_error())


def activate(data_root, record, reference, *, lock, writer, verify_closed, replace, verify_staged):
    """Original actor supplies held locks, exact close checks and native replacement."""
    receipt = select(data_root, record, reference, require_active=False)
    need(receipt is not None, 'STORE_SUCCESSOR_SELECTION_REQUIRED')
    operation = no_reparse(reference['path']).parent
    live = no_reparse(receipt['before']['database_path'])
    staged = live.parent / ('application.sqlite3.successor-' + receipt['operation_id'])
    retained = live.parent / ('application.sqlite3.preimage-' + receipt['operation_id'])
    from standalone_core import LifetimeLock
    need(type(lock) is LifetimeLock and lock.path == data_root / 'work/runtime/supervisor.lock'
         and lock.stream is not None and not lock.stream.closed and not writer.closed,
         'STORE_SUCCESSOR_ORIGINAL_LOCKS_REQUIRED')
    owner_path = live.with_suffix('.sqlite3.owner')
    named, held = owner_path.stat(), os.fstat(writer.fileno())
    need((named.st_dev, named.st_ino, named.st_nlink) == (held.st_dev, held.st_ino, 1),
         'STORE_SUCCESSOR_ORIGINAL_WRITER_HANDLE_CHANGED')
    for suffix in ('-wal', '-shm', '-journal'):
        sidecar = no_reparse(str(live) + suffix)
        if sidecar.exists():
            need(suffix == '-journal', 'STORE_SUCCESSOR_SQLITE_RECOVERY_REQUIRED')
            with sidecar.open('rb') as stream:
                need(not any(stream.read(8)), 'STORE_SUCCESSOR_SQLITE_RECOVERY_REQUIRED')
    def at(path, expected):
        return path.exists() and native_database(path) == {**expected, 'database_path': path.as_posix()}
    if (operation / 'committed.json').exists():
        select(data_root, record, reference)
        need(at(retained, receipt['before']), 'STORE_SUCCESSOR_RETAINED_PREIMAGE_REQUIRED')
        return receipt
    verify_closed(receipt)
    if receipt['schema_version'] == RETIREMENT_ACTIVATION:
        manifest = document(exact_bytes(data_root, receipt['archive_manifest_ref']))
        verification = document(exact_bytes(data_root, receipt['build_ref']))['verification']
        groups = manifest['groups']
        schema = manifest.get('schema_version')
        abandoned = [group for group in groups if 'abandonment_ref' in group]
        need(schema in ('mas-original-store-group-archive/1.0', 'mas-original-store-group-archive/2.0')
             and bool(abandoned) == (schema == 'mas-original-store-group-archive/2.0')
             and len(groups) == verification['archived_groups']
             and sum(len(group['rows']) for group in groups) == verification['archived_rows']
             and manifest['source_ref'] == receipt['before_snapshot']['store']
             and manifest['source_native'] == [receipt['before']['device'], receipt['before']['inode']],
             'STORE_SUCCESSOR_ARCHIVE_MANIFEST_CHANGED')
        if abandoned:
            ref = abandoned[0]['abandonment_ref']
            fields = ('group_id', 'kind', 'scope', 'identity', 'state_sha256')
            expected = [{key: group[key] for key in fields} for group in abandoned]
            need(Path(ref['path']) == operation / 'abandonment.json'
                 and all(group['abandonment_ref'] == ref for group in abandoned),
                 'STORE_SUCCESSOR_ABANDONED_GROUP_PROOF_PATH_CHANGED')
            decision = document(exact_bytes(data_root, ref))
            need(decision['schema_version'] == 'mas-original-owner-abandoned-store-groups/1.0'
                 and decision['disposition'] == 'user_abandoned' and decision['historical_only'] is True
                 and decision['source_ref'] == receipt['before_snapshot']['store']
                 and decision['groups'] == expected, 'STORE_SUCCESSOR_ABANDONED_GROUP_PROOF_CHANGED')
    for ref in receipt['checkpoint_refs']:
        path = no_reparse(ref['path'])
        need(path.parent == data_root / 'work/runtime'
             and re.fullmatch(r'business-handoff\.current\.[0-9a-f]{32}\.json', path.name),
             'STORE_SUCCESSOR_CHECKPOINT_SCOPE_CHANGED')
        verify_reference(data_root, ref)
    intent = {'schema_version': OPERATION, 'activation_ref': reference,
              'compatible_source_origin': record['source_origin']}
    if at(live, receipt['before']):
        need(at(staged, receipt['after']) and not retained.exists(), 'STORE_SUCCESSOR_STAGED_IDENTITY_REQUIRED')
        verify_staged(receipt, staged)
        _commit_once(operation / 'publication-intent.json', intent)
        replace(staged, live, retained)
    else:
        need((operation / 'publication-intent.json').is_file()
             and document((operation / 'publication-intent.json').read_bytes()) == intent,
             'STORE_SUCCESSOR_ORIGINAL_PUBLICATION_INTENT_REQUIRED')
    need(at(live, receipt['after']) and at(retained, receipt['before']) and not staged.exists(),
         'STORE_SUCCESSOR_PUBLICATION_NATIVE_READBACK_CHANGED')
    verify_staged(receipt, live)
    _commit_once(operation / 'committed.json', intent)
    return select(data_root, record, reference)


def rollback_before_use(data_root, record, reference, *, lock, writer, verify_unused):
    """Restore the old file under the same activation operation and retain both files."""
    from standalone_core import LifetimeLock
    receipt = select(data_root, record, reference, require_active=False)
    need(receipt is not None and type(lock) is LifetimeLock
         and lock.path == data_root / 'work/runtime/supervisor.lock'
         and lock.stream is not None and not lock.stream.closed and not writer.closed,
         'STORE_SUCCESSOR_ROLLBACK_ORIGINAL_LOCKS_REQUIRED')
    operation = no_reparse(reference['path']).parent
    live = no_reparse(receipt['after']['database_path'])
    retained = live.parent / ('application.sqlite3.preimage-' + receipt['operation_id'])
    parked = live.parent / ('application.sqlite3.rollback-' + receipt['operation_id'])
    named, held = live.with_suffix('.sqlite3.owner').stat(), os.fstat(writer.fileno())
    need((named.st_dev, named.st_ino, named.st_nlink) == (held.st_dev, held.st_ino, 1),
         'STORE_SUCCESSOR_ORIGINAL_WRITER_HANDLE_CHANGED')
    intent = {'schema_version': OPERATION, 'activation_ref': reference, 'action': 'rollback_before_use'}
    before, after = receipt['before'], receipt['after']
    if native_database(live) == after:
        need((operation / 'committed.json').is_file()
             and native_database(retained) == {**before, 'database_path': retained.as_posix()}
             and not parked.exists(), 'STORE_SUCCESSOR_ROLLBACK_PREIMAGE_CHANGED')
        verify_unused(receipt)
        _commit_once(operation / 'rollback-intent.json', intent)
        replace_native(retained, live, parked)
    else:
        need((operation / 'rollback-intent.json').is_file()
             and document((operation / 'rollback-intent.json').read_bytes()) == intent,
             'STORE_SUCCESSOR_ORIGINAL_ROLLBACK_INTENT_REQUIRED')
    need(native_database(live) == before
         and native_database(parked) == {**after, 'database_path': parked.as_posix()},
         'STORE_SUCCESSOR_ROLLBACK_READBACK_CHANGED')
    _commit_once(operation / 'rollback-file-restored.json', intent)
    return {'status': 'original_store_restored_compatible_app_restore_pending',
            'operation_id': receipt['operation_id']}
