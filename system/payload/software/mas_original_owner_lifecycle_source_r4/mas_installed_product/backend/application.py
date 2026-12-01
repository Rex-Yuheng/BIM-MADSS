"""Original single Store with fixed local bootstrap retention; SOURCE_PROPOSED.

Original records, namespace, SQLite/mutex, transactions and error ledgers remain.
No live Structure/Construction/MTW authority lookup is a product dependency.
A production constructor requires the genuine pre-Store local owning verification.
"""
import json
import hashlib
import os
from pathlib import Path
import sqlite3
import threading
from contextlib import contextmanager

from .path_a import encode, digest, identity, sha, keys, require, MODES, METHOD, load, CEILING


# Source-derived owned layout expectations, not an accepted persistent receipt.
_CLOSED_STORE_REQUIRED_LAYOUT = (
    ("records", "CREATE TABLE records (scope TEXT, kind TEXT, id TEXT, payload BLOB, state TEXT, PRIMARY KEY(scope,kind,id))"),
    ("operations", "CREATE TABLE operations (scope TEXT, op TEXT, key TEXT, request BLOB, response BLOB, PRIMARY KEY(scope,op,key))"),
    ("results", "CREATE TABLE results (scope TEXT, job_id TEXT, input_sha TEXT, candidate TEXT, payload BLOB, sha256 TEXT, PRIMARY KEY(scope,job_id))"),
    ("prepared_inputs", "CREATE TABLE prepared_inputs (scope TEXT, preparation_id TEXT, candidate TEXT, input_sha TEXT, payload BLOB, PRIMARY KEY(scope,preparation_id))"),
    ("path_a_v2_preparations", "CREATE TABLE path_a_v2_preparations (id TEXT PRIMARY KEY, scope BLOB NOT NULL, payload BLOB NOT NULL, sha TEXT NOT NULL, registry_sha TEXT NOT NULL)"),
    ("path_a_v2_jobs", "CREATE TABLE path_a_v2_jobs (id TEXT PRIMARY KEY, preparation_id TEXT NOT NULL UNIQUE, state TEXT NOT NULL, result_id TEXT, payload BLOB, sha TEXT)"),
    ("path_a_v2_operations", "CREATE TABLE path_a_v2_operations (id TEXT PRIMARY KEY, request BLOB NOT NULL, job_id TEXT NOT NULL)"),
    ("reviewed_material_preparations", "CREATE TABLE reviewed_material_preparations (id TEXT PRIMARY KEY, scope BLOB NOT NULL, input_sha TEXT NOT NULL, payload BLOB NOT NULL, payload_sha TEXT NOT NULL)"),
    ("reviewed_material_jobs", "CREATE TABLE reviewed_material_jobs (id TEXT PRIMARY KEY, prep TEXT NOT NULL UNIQUE, state TEXT NOT NULL, result_id TEXT UNIQUE, payload BLOB, sha TEXT)"),
    ("reviewed_material_operations", "CREATE TABLE reviewed_material_operations (id TEXT PRIMARY KEY, request BLOB NOT NULL, job TEXT NOT NULL)"),
    ("first_wall_custody_heads", "CREATE TABLE first_wall_custody_heads(scope_key TEXT PRIMARY KEY,raw BLOB NOT NULL,sha TEXT NOT NULL)"),
    ("first_wall_custody_journal", "CREATE TABLE first_wall_custody_journal(event_id TEXT PRIMARY KEY,scope_key TEXT NOT NULL,kind TEXT NOT NULL,sequence INTEGER,raw BLOB NOT NULL,sha TEXT NOT NULL,UNIQUE(scope_key,kind,sequence))"),
)
_CLOSED_STORE_OPTIONAL_SELECTED_LAYOUT = (
    ("selected_material_v13_preparations", "CREATE TABLE selected_material_v13_preparations (id TEXT PRIMARY KEY, scope BLOB NOT NULL, input_sha TEXT NOT NULL, payload BLOB NOT NULL, payload_sha TEXT NOT NULL)"),
    ("selected_material_v13_jobs", "CREATE TABLE selected_material_v13_jobs (id TEXT PRIMARY KEY, prep TEXT NOT NULL UNIQUE, state TEXT NOT NULL, result_id TEXT UNIQUE, payload BLOB, sha TEXT)"),
    ("selected_material_v13_operations", "CREATE TABLE selected_material_v13_operations (id TEXT PRIMARY KEY, request BLOB NOT NULL, job TEXT NOT NULL)"),
)

class Store:
    """Single cooperating MAS owner; SQLite transactions end after each operation."""

    def __init__(self, directory, *, production_custody=None,
            original_existing_store_migration_inputs=None, local_project_scope_raw=None,
            local_installation_creation=None, local_database_observer=None):
        if production_custody is not None:
            from ..local_entry import retain_local_partial_store_before_resources_v1
            require(retain_local_partial_store_before_resources_v1(self) is None,
                    "ORIGINAL_PARTIAL_OWNER_RETAIN_NONE_OR_RAISE")
        import msvcrt
        self._mutex = threading.RLock()
        self._db = None
        self._lock = None
        self._owned_resource_closes = [
            {"resource": None, "enter_consumed": False, "returned": False, "unknown": False, "error": None},
            {"resource": None, "enter_consumed": False, "returned": False, "unknown": False, "error": None}]
        self._close_consumed = self._close_returned = self._close_unknown = False
        self._close_first_error, self._close_secondary_errors = None, []
        self._ordinary_transaction_errors = []
        root = Path(directory).absolute()
        require(".." not in root.parts, "TRAVERSAL_REFUSED")
        if local_installation_creation is not None:
            require(production_custody is None and original_existing_store_migration_inputs is None
                    and local_project_scope_raw is None, 'INSTALLATION_PROFILE_EXCLUSIVE')
            self._open_local_installation(root, local_installation_creation, local_database_observer)
            return
        if local_project_scope_raw is not None:
            require(production_custody is None and original_existing_store_migration_inputs is None,
                    "LOCAL_PROJECT_PROFILE_EXCLUSIVE")
            self._open_local_project_existing_only(root, local_project_scope_raw)
            return
        product = Path(__file__).resolve().parents[1]
        allowed = (product / "fixtures" / "product_successor",
                   product / "dev_notes" / "mas_product_entry_followup_20260915_r1")
        self._production_custody = None
        if original_existing_store_migration_inputs is not None:
            require(production_custody is not None, "MIGRATION_PRODUCTION_POLICY_REQUIRED")
            self._migration_lock_entered = self._migration_lock_returned = False
            self._migration_connect_entered = self._migration_connect_returned = False
            self._migration_original_connection = None
            self._migration_native_close_consumed = self._migration_native_close_returned = False
            self._migrate_closed_existing_custody_only(
                root, production_custody, original_existing_store_migration_inputs)
            return
        if production_custody is None:
            require(any(root.is_relative_to(p) and root != p for p in allowed), "SYNTHETIC_STORE_ROOT_REQUIRED")
        else:
            from .production_custody import ProductionCustodyPolicy
            require(type(production_custody) is ProductionCustodyPolicy, "OWNER_CUSTODY_POLICY_REQUIRED")
            try:
                self._production_custody = production_custody.validate_root(root)
            except (FileNotFoundError, ValueError) as original_missing:
                declared = production_custody.document()
                binding = declared["existing_store_binding"]
                missing_identity = (
                    declared["initialization"] == "existing_only" and
                    declared["root"] == root.as_posix() and
                    (not (root / "store_identity.json").exists() or
                     type(binding) is dict and type(binding.get("files")) is dict and
                     binding["files"].get("store_identity.json") is None))
                if (missing_identity and (type(original_missing) is FileNotFoundError or
                        type(original_missing) is ValueError and
                        str(original_missing) == "EXISTING_IDENTITY_AND_DATABASE_REQUIRED")):
                    from ..local_entry import LocalInstallationQualificationUnavailable
                    raise LocalInstallationQualificationUnavailable(
                        "CLOSED_EXISTING_ORIGINAL_IDENTITY_INPUT_NOT_DELIVERED") from original_missing
                raise

        require(not any(p.is_symlink() or p.is_junction() for p in (root, *root.parents)), "REPARSE_REFUSED")
        if (self._production_custody is not None and
                self._production_custody["initialization"] == "existing_only"):
            try:
                self._open_closed_existing_no_ddl(root, production_custody)
                from ..local_entry import retain_local_completed_store_namespace_v1
                require(retain_local_completed_store_namespace_v1(self) is None,
                        "LOCAL_ORIGINAL_NAMESPACE_RETAIN_NONE_OR_RAISE")
            except BaseException as first:
                self._close_owned_resources(original_first_cause=first)
                raise
            return

        root.mkdir(parents=True, exist_ok=True)
        self.path = root / "application.sqlite3"
        lockpath = root / "application.sqlite3.owner"
        for p in (self.path, lockpath, root / "application.sqlite3-journal",
                  root / "application.sqlite3-wal", root / "application.sqlite3-shm"):
            require(not p.is_symlink() and not p.is_junction(), "REPARSE_REFUSED")
            require(not p.exists() or p.stat().st_nlink == 1, "HARDLINK_REFUSED")
        try:
            original_lock = lockpath.open("a+b")
            self._owned_resource_closes[1]["resource"] = original_lock
            self._lock = original_lock
            self._lock.seek(0)
            try:
                msvcrt.locking(self._lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise ValueError("STORE_OWNER_CONFLICT") from exc
            if production_custody is not None:
                production_custody.before_database_open(root)
            original_db = sqlite3.connect(self.path, timeout=1, isolation_level=None, check_same_thread=False)
            self._owned_resource_closes[0]["resource"] = original_db
            self._db = original_db
            self._db.execute("PRAGMA busy_timeout=1000")
            # PERSIST avoids journal deletion; no cleanup is performed by this seam.
            self._db.execute("PRAGMA journal_mode=PERSIST")
            self._db.execute("PRAGMA synchronous=FULL")
            with self._transaction():
                self._db.execute("CREATE TABLE IF NOT EXISTS records (scope TEXT, kind TEXT, id TEXT, payload BLOB, state TEXT, PRIMARY KEY(scope,kind,id))")
                self._db.execute("CREATE TABLE IF NOT EXISTS operations (scope TEXT, op TEXT, key TEXT, request BLOB, response BLOB, PRIMARY KEY(scope,op,key))")
                self._db.execute("CREATE TABLE IF NOT EXISTS results (scope TEXT, job_id TEXT, input_sha TEXT, candidate TEXT, payload BLOB, sha256 TEXT, PRIMARY KEY(scope,job_id))")
                self._db.execute("CREATE TABLE IF NOT EXISTS prepared_inputs (scope TEXT, preparation_id TEXT, candidate TEXT, input_sha TEXT, payload BLOB, PRIMARY KEY(scope,preparation_id))")
                self._db.execute("UPDATE records SET state='INTERRUPTED' WHERE kind='job' AND state='RUNNING'")
            # Same owner connection/lock. Recover the new namespace exactly once
            # at startup, not lazily when a later request first accesses it.
            self.path_a_assessment_namespace()
            from .reviewed_material_store import namespace as initialize_reviewed_namespace
            initialize_reviewed_namespace(self)
            if production_custody is not None:
                from ..local_entry import retain_local_completed_store_namespace_v1
                require(retain_local_completed_store_namespace_v1(self) is None,
                        "LOCAL_ORIGINAL_NAMESPACE_RETAIN_NONE_OR_RAISE")
            from .seven_v1_3.store import attach_existing as attach_selected
            attach_selected(self)
        except BaseException as first:
            self._close_owned_resources(original_first_cause=first)
            raise



    def _open_local_installation(self, root, creation, observe_database):
        """Original writer initialization; called only by the qualified installer route."""
        import msvcrt
        from .reviewed_material_store import ReviewedMaterialStore
        require(type(creation) is dict and set(creation) - {'historical_native_database'} == {
            'schema_version', 'operation_id', 'installation_id', 'store_id',
            'root_identity', 'native_database', 'allow_initialize'}, 'INSTALLATION_CREATION_SHAPE')
        require(creation['schema_version'] == 'mas-original-store-initialization/1.0'
                and type(creation['allow_initialize']) is bool, 'INSTALLATION_CREATION_VERSION')
        if 'historical_native_database' in creation:
            require(not creation['allow_initialize'] and type(creation['native_database']) is dict
                    and type(creation['historical_native_database']) is dict
                    and creation['historical_native_database'] != creation['native_database']
                    and creation['historical_native_database']['database_path']
                        == creation['native_database']['database_path'],
                    'INSTALLATION_HISTORICAL_STORE_BINDING_REQUIRED')
        for key in ('operation_id', 'store_id'):
            self._local_operation_id(creation[key])
        require(type(creation['installation_id']) is str and creation['installation_id'],
                'INSTALLATION_ID_REQUIRED')
        require(not any(p.is_symlink() or p.is_junction() for p in (root, *root.parents)),
                'INSTALLATION_STORE_REPARSE')
        expected_root = creation['root_identity']
        actual_root = root.stat()
        require(expected_root == {'path': root.as_posix(), 'device': actual_root.st_dev,
                                  'inode': actual_root.st_ino}, 'INSTALLATION_STORE_ROOT_CHANGED')
        self._production_custody = None
        self.path = root / 'application.sqlite3'
        lockpath = root / 'application.sqlite3.owner'
        for path in (self.path, lockpath, root / 'application.sqlite3-journal',
                     root / 'application.sqlite3-wal', root / 'application.sqlite3-shm'):
            require(not path.is_symlink() and not path.is_junction() and
                    (not path.exists() or path.stat().st_nlink == 1), 'INSTALLATION_STORE_FILE_IDENTITY')
        try:
            # Runtime recovery retains the existing lock; only the explicit
            # initializer may create a previously absent lock file.
            lock_mode = 'x+b' if creation['allow_initialize'] and not lockpath.exists() else 'r+b'
            self._lock = lockpath.open(lock_mode)
            self._owned_resource_closes[1]['resource'] = self._lock
            self._lock.seek(0)
            try:
                msvcrt.locking(self._lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise ValueError('STORE_OWNER_CONFLICT') from error
            native = creation['native_database']
            if native is None:
                require(creation['allow_initialize'], 'EXISTING_INSTALLATION_RECEIPT_REQUIRED')
                if not self.path.exists():
                    with self.path.open('xb') as empty:
                        empty.flush()
                        os.fsync(empty.fileno())
                # The only unobserved resumable pre-SQL state is the claimed empty file.
                require(self.path.stat().st_size == 0, 'UNOBSERVED_NONEMPTY_STORE_REFUSED')
                info = self.path.stat()
                native = {'database_path': self.path.as_posix(), 'device': info.st_dev, 'inode': info.st_ino}
                require(observe_database(native) == native, 'STORE_DATABASE_OBSERVATION_NOT_PERSISTED')
            def same_database():
                info = self.path.stat()
                require(info.st_nlink == 1 and native == {
                    'database_path': self.path.as_posix(), 'device': info.st_dev, 'inode': info.st_ino},
                    'INSTALLATION_DATABASE_IDENTITY_CHANGED')
            same_database()
            # With the original lock and native database identity retained,
            # SQLite owns crash recovery of its journal. A hot journal is not
            # a reason to require a separate per-crash authorization.
            self._db = sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True,
                timeout=1, isolation_level=None, check_same_thread=False)
            self._owned_resource_closes[0]['resource'] = self._db
            self._db.execute('PRAGMA journal_mode=PERSIST')
            self._db.execute('PRAGMA synchronous=FULL')
            self._db.execute('PRAGMA busy_timeout=1000')
            same_database()
            expected = dict(_CLOSED_STORE_REQUIRED_LAYOUT)
            actual = dict(self._db.execute("SELECT name,sql FROM sqlite_master WHERE type='table'").fetchall())
            command = {key: creation[key] for key in ('schema_version', 'operation_id', 'installation_id',
                                                       'store_id', 'root_identity')}
            request_raw = encode(command)
            namespace = 'MAS_INSTALLATION_LIFECYCLE_V1'
            if not actual:
                require(creation['allow_initialize'], 'EXISTING_INSTALLATION_SCHEMA_REQUIRED')
                result = {'schema_version': 'mas-original-store-initialization-receipt/1.0',
                          'operation_id': creation['operation_id'], 'installation_id': creation['installation_id'],
                          'store_id': creation['store_id'], 'store': native,
                          'model_snapshots_created': 0, 'scientific_results_created': 0}
                with self._transaction():
                    for sql in expected.values():
                        self._db.execute(sql)
                    self._db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                        (namespace, 'installation', creation['installation_id'], encode(result), 'CREATED'))
                    self._db.execute('INSERT INTO operations VALUES (?,?,?,?,?)',
                        (namespace, 'initialize', creation['operation_id'], request_raw, encode(result)))
            else:
                require(all(actual.get(name) == sql for name, sql in expected.items()),
                        'INSTALLATION_ORIGINAL_SCHEMA_MISMATCH')
                row = self._db.execute('SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?',
                    (namespace, 'initialize', creation['operation_id'])).fetchone()
                require(row is not None and row[0] == request_raw, 'INSTALLATION_ORIGINAL_OPERATION_REQUIRED')
                result = json.loads(row[1])
                require(result['store'] == creation.get('historical_native_database', native),
                        'INSTALLATION_SAVED_DATABASE_IDENTITY_CHANGED')
                if 'historical_native_database' in creation:
                    historical = self._db.execute(
                        'SELECT payload FROM records WHERE scope=? AND kind=? AND id=?',
                        (namespace, 'installation', creation['installation_id'])).fetchone()
                    require(historical == (row[1],) and result['store_id'] == creation['store_id']
                            and result['installation_id'] == creation['installation_id']
                            and result['operation_id'] == creation['operation_id'],
                            'INSTALLATION_HISTORICAL_STORE_RECEIPT_CHANGED')
            self._reviewed_material_namespace = ReviewedMaterialStore(self, existing=True)
            self.initialization_receipt = result
            self.active_native_database = native
            same_database()
        except BaseException as first:
            self._close_owned_resources(original_first_cause=first)
            raise

    def create_local_project(self, command, *, expected_project_id=None):
        """Create an empty project/session using this writer and its original operation table."""
        import uuid
        from standalone_r1 import runtime_state
        require(type(command) is dict and set(command) == {
            'schema_version', 'action', 'request_id', 'project_name', 'catalogue_ref'}, 'PROJECT_CREATION_SHAPE')
        require(command['schema_version'] == 'mas-installation-lifecycle-command/1.0'
                and command['action'] == 'create_new_project', 'PROJECT_CREATION_ACTION')
        self._local_operation_id(command['request_id'])
        require(type(command['project_name']) is str and 0 < len(command['project_name'].strip()) <= 200,
                'PROJECT_NAME_REQUIRED')
        require(type(command['catalogue_ref']) is dict and command['catalogue_ref'], 'PROJECT_CATALOGUE_REQUIRED')
        require(type(getattr(self, 'initialization_receipt', None)) is dict,
                'ORIGINAL_INITIALIZED_INSTALLATION_REQUIRED')
        namespace = 'MAS_INSTALLATION_LIFECYCLE_V1'
        def create():
            sqlite_state = runtime_state.enabled(self._db, self.initialization_receipt)
            if sqlite_state and expected_project_id is not None:
                head = runtime_state.selection_head(self._db, self.initialization_receipt)
                require(head['project_id'] == expected_project_id, 'PROJECT_SELECTION_CURRENT_PROJECT_CHANGED')
            project_id, session_id = uuid.uuid4().hex, uuid.uuid4().hex
            scope = {'project_id': project_id, 'assessment_session_id': session_id,
                     'catalogue_ref': command['catalogue_ref']}
            project = {'schema_version': 'mas-local-project-scope/1.1', 'project_id': project_id,
                       'scope': scope, 'store': getattr(self, 'active_native_database', self.initialization_receipt['store'])}
            result = {'schema_version': 'mas-project-creation-receipt/1.0', 'request_id': command['request_id'],
                      'project_name': command['project_name'], 'local_project_scope': project,
                      'store_id': self.initialization_receipt['store_id'],
                      'installation_id': self.initialization_receipt['installation_id'],
                      'model_snapshots_created': 0, 'scientific_results_created': 0}
            self._db.execute('INSERT INTO records VALUES (?,?,?,?,?)',
                (namespace, 'project', project_id, encode(result), 'CREATED'))
            if sqlite_state:
                runtime_state.register_project(self._db, self.initialization_receipt, result)
                runtime_state.elect(self._db, self.initialization_receipt, result, 'create_project', command)
            return result
        return self._operation(namespace, 'create_project', command['request_id'], command, create)

    def select_local_project(self, command, *, verify_project):
        from standalone_r1 import runtime_state
        require(type(command) is dict and set(command) == {
            'schema_version', 'action', 'request_id', 'project_id',
            'expected_project_id', 'project_creation_request_id'}
            and command['schema_version'] == 'mas-installation-lifecycle-command/1.0'
            and command['action'] == 'select_existing_project', 'PROJECT_SELECTION_SHAPE')
        for key in ('request_id', 'project_id', 'expected_project_id', 'project_creation_request_id'):
            self._local_operation_id(command[key])
        identity_ = self.initialization_receipt

        def select_project():
            head, _, _ = runtime_state.selection(self._db, identity_)
            require(head['project_id'] == command['expected_project_id'], 'PROJECT_SELECTION_CURRENT_PROJECT_CHANGED')
            target = runtime_state.project(self._db, identity_, command['project_id'])
            require(target['request_id'] == command['project_creation_request_id'], 'PROJECT_SELECTION_RECEIPT_IDENTITY_CHANGED')
            verify_project(target)
            runtime_state.elect(self._db, identity_, target, 'select_project', command)
            return target

        return self._operation(runtime_state.LIFECYCLE_SCOPE, 'select_project',
                               command['request_id'], command, select_project)

    def enable_runtime_state(self):
        from standalone_r1 import runtime_state
        with self._transaction():
            runtime_state.enable(self._db, self.initialization_receipt)

    def read_active_local_project(self, *, head_only=False):
        from standalone_r1 import runtime_state
        with self._mutex:
            require(self._db is not None, 'STORE_CLOSED')
            if head_only:
                return runtime_state.selection_head(self._db, self.initialization_receipt)
            return runtime_state.selection(self._db, self.initialization_receipt)

    def read_local_project_creation(self, request_id):
        self._local_operation_id(request_id)
        with self._mutex:
            require(self._db is not None, 'STORE_CLOSED')
            row = self._db.execute('SELECT response FROM operations WHERE scope=? AND op=? AND key=?',
                ('MAS_INSTALLATION_LIFECYCLE_V1', 'create_project', request_id)).fetchone()
            require(row is not None, 'PROJECT_CREATION_OPERATION_NOT_FOUND')
            return json.loads(row[0])

    @staticmethod
    def _local_operation_id(value):
        require(type(value) is str and len(value) == 32 and
                all(c in '0123456789abcdef' for c in value), 'LOCAL_OPERATION_ID_REQUIRED')


    def _open_local_project_existing_only(self, root, project_scope_raw):
        """Standard existing-only local owner; no private bootstrap or schema DDL."""
        import msvcrt
        from ..local_entry import inspect_local_project_scope_v1
        from .reviewed_material_store import ReviewedMaterialStore, TABLES
        scope = inspect_local_project_scope_v1(project_scope_raw)
        self._production_custody = None
        self.path = root / 'application.sqlite3'
        expected = scope['store']
        require(self.path == Path(expected['database_path']), 'LOCAL_PROJECT_EXACT_EXISTING_DATABASE')
        require(not any(p.is_symlink() or p.is_junction() for p in (root, *root.parents)),
                'LOCAL_PROJECT_EXISTING_ROOT_REPARSE')
        lockpath = root / 'application.sqlite3.owner'

        def identity():
            require(not self.path.is_symlink() and not self.path.is_junction(),
                    'LOCAL_PROJECT_EXISTING_DATABASE_REPARSE')
            observed = self.path.stat()
            require(observed.st_nlink == 1 and observed.st_dev == expected['device'] and
                    observed.st_ino == expected['inode'], 'LOCAL_PROJECT_EXISTING_DATABASE_IDENTITY')

        identity()
        require(lockpath.is_file() and not lockpath.is_symlink() and not lockpath.is_junction() and
                lockpath.stat().st_nlink == 1, 'LOCAL_PROJECT_EXISTING_OWNER_LOCK')
        for name in ('application.sqlite3-journal', 'application.sqlite3-wal', 'application.sqlite3-shm'):
            member = root / name
            require(not member.is_symlink() and not member.is_junction() and
                    (not member.exists() or member.stat().st_nlink == 1), 'LOCAL_PROJECT_SIDECAR_IDENTITY')
        try:
            self._lock = lockpath.open('r+b')
            self._owned_resource_closes[1]['resource'] = self._lock
            self._lock.seek(0)
            try:
                msvcrt.locking(self._lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as error:
                raise ValueError('STORE_OWNER_CONFLICT') from error
            identity()
            # A retained zero header is normal PERSIST history, not a blocker.
            # A hot/unknown header needs a separately deliberate SQLite recovery:
            # initial default DELETE recovery must not remove a retained journal.
            journal = root / 'application.sqlite3-journal'
            if journal.exists():
                with journal.open('rb') as stream:
                    header = stream.read(8)
                require(not any(header), 'LOCAL_PROJECT_HOT_OR_UNKNOWN_JOURNAL_RECOVERY_REQUIRED')
            wal = root / 'application.sqlite3-wal'
            require(not wal.exists() or wal.stat().st_size == 0,
                    'LOCAL_PROJECT_EXISTING_WAL_REQUIRES_OWNING_RECOVERY')
            self._db = sqlite3.connect(self.path.as_uri() + '?mode=rw', uri=True,
                timeout=1, isolation_level=None, check_same_thread=False)
            self._owned_resource_closes[0]['resource'] = self._db
            require(self._db.execute('PRAGMA journal_mode=PERSIST').fetchone() == ('persist',),
                    'LOCAL_PROJECT_PERSIST_JOURNAL_REQUIRED')
            self._db.execute('PRAGMA synchronous=FULL')
            self._db.execute('PRAGMA busy_timeout=1000')
            identity()
            expected_layout = dict(_CLOSED_STORE_REQUIRED_LAYOUT[:10])
            actual = dict(self._db.execute(
                "SELECT name,sql FROM sqlite_master WHERE type='table'").fetchall())
            require(all(actual.get(name) == sql for name, sql in expected_layout.items()),
                    'LOCAL_PROJECT_EXISTING_BUSINESS_TABLE_LAYOUT')
            # Existing ordinary namespace uses this exact DB, lock and RLock.
            # Its restart UPDATE marks old RUNNING jobs INTERRUPTED, never retries.
            self._reviewed_material_namespace = ReviewedMaterialStore(self, existing=True)
            self._local_project_scope_raw = project_scope_raw
            identity()
        except BaseException as first:
            self._close_owned_resources(original_first_cause=first)
            raise

    def _closed_existing_migration_source_gate(self, *, stage, original_observation=None):
        import sys
        from ..local_entry import assert_original_closed_store_migration_source_v1
        require(type(self) is Store, "MIGRATION_ORIGINAL_OWNER_CLASS")
        frame = sys._getframe(1)
        require(frame.f_code is Store._migrate_closed_existing_custody_only.__code__
                and frame.f_globals is globals(), "MIGRATION_FIXED_OWNER_CALLER")
        return assert_original_closed_store_migration_source_v1(self,
            stage=stage, original_observation=original_observation)

    @staticmethod
    def _migration_typed_cell(value):
        import struct
        if value is None:
            return ("null", b"")
        if type(value) is int:
            return ("integer", str(value).encode("ascii"))
        if type(value) is float:
            return ("real_ieee754_binary64", struct.pack(">d", value))
        if type(value) is str:
            return ("text_sqlite_decoded_utf8", value.encode("utf-8", errors="strict"))
        if type(value) is bytes:
            return ("blob", value)
        raise ValueError("MIGRATION_UNEXPECTED_ACTUAL_API_CELL")

    @staticmethod
    def _migration_row_key(row):
        pieces = []
        for kind, raw in row:
            encoded = kind.encode("ascii")
            pieces += [len(encoded).to_bytes(4, "big"), encoded,
                       len(raw).to_bytes(8, "big"), raw]
        return b"".join(pieces)

    def _migration_full_api_inventory(self):
        """Read on the real owner's current transaction; no independent acceptance."""
        import re
        import sys
        frame = sys._getframe(1)
        require(type(self) is Store and
                frame.f_code is Store._migrate_closed_existing_custody_only.__code__
                and frame.f_globals is globals() and self._db is not None,
                "MIGRATION_INVENTORY_FIXED_ORIGINAL_OWNER")
        schema = self._db.execute(
            "SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall()
        require(type(schema) is list and all(type(row) is tuple and len(row) == 4
                and all(type(row[i]) is str for i in (0, 1, 2))
                and (row[3] is None or type(row[3]) is str) for row in schema),
                "MIGRATION_ACTUAL_FULL_SCHEMA")
        tables = []
        for kind, name, table, sql in schema:
            if kind != "table":
                continue
            require(type(sql) is str and re.match(r"CREATE\s+TABLE\b", sql, re.IGNORECASE)
                    is not None, "MIGRATION_VIRTUAL_TABLE_UNSUPPORTED")
            quote = '"' + name.replace('"', '""') + '"'
            columns = self._db.execute("PRAGMA table_info(" + quote + ")").fetchall()
            require(type(columns) is list and bool(columns) and
                    all(type(column) is tuple and len(column) == 6
                        and type(column[1]) is str for column in columns),
                    "MIGRATION_ACTUAL_COLUMNS")
            names = tuple(column[1] for column in columns)
            require(len(set(names)) == len(names), "MIGRATION_DISTINCT_ACTUAL_COLUMNS")
            selected = ",".join('"' + column.replace('"', '""') + '"' for column in names)
            rows = self._db.execute("SELECT " + selected + " FROM " + quote).fetchall()
            require(type(rows) is list and all(type(row) is tuple and
                    len(row) == len(names) for row in rows), "MIGRATION_FULL_ACTUAL_ROWS")
            typed = tuple(sorted((tuple(self._migration_typed_cell(cell) for cell in row)
                                  for row in rows), key=self._migration_row_key))
            tables.append((name, tuple(columns), typed))
        return tuple(schema), tuple(tables)

    def _migrate_closed_existing_custody_only(self, root, original_policy, original_inputs):
        """Opt-in original partial-owner mechanics; independent owner inputs required.

        This is a partial original owner, never a completed Scope. There are no
        injected callbacks. Protected Source/native gates must return normally
        before acquisition/write. Role/runtime/write qualification stays independent.
        """
        import sys
        import msvcrt
        from .production_custody import ProductionCustodyPolicy
        frame = sys._getframe(1)
        require(type(self) is Store and frame.f_code is Store.__init__.__code__
                and frame.f_globals is globals() and
                type(original_policy) is ProductionCustodyPolicy,
                "MIGRATION_FIXED_ORIGINAL_CONSTRUCTOR_POLICY")
        effect = {"status": "ORIGINAL_MIGRATION_NOT_ACCEPTED",
            "backup_files": [], "begin_returned": False, "DDL_returned": [],
            "commit_entered": False, "commit_returned": False,
            "rollback_entered": False, "rollback_returned": False,
            "journal_setup_entered": False, "journal_setup_returned": False,
            "identity_create_entered": False, "identity_created": False,
            "uncommitted_post_DDL_api": None, "postimage_snapshot_begin_returned": False,
            "postimage_snapshot_end_returned": False, "postimage_api": None, "postimage_file_custody": None,
            "first_cause": None, "secondary_causes": [], "closed": False}
        self._closed_existing_migration_outcome = effect
        first, pending_rollback = None, False
        try:
            # Uses the genuine _PRE_STORE action. It does not call the old hook
            # that needs an accepted postimage before these two tables exist.
            effect["native_acquisition_gate_entered"] = True
            self._closed_existing_migration_source_gate(stage="before_resources")
            effect["native_acquisition_gate_returned"] = True
            face = self._closed_existing_migration_face
            action = face["action"]
            require(root.as_posix() == action["root"] and root.is_dir()
                    and original_inputs is not None, "MIGRATION_SAME_ACTUAL_DIRECTORY")
            self._production_custody = original_policy.document()
            require(self._production_custody["initialization"] == "existing_only",
                    "MIGRATION_NO_NEW_STORE_POLICY")
            backup = Path(action["backup_directory"])
            require(backup.is_absolute() and backup.is_dir() and backup != root
                    and not backup.is_relative_to(root)
                    and not any(path.is_symlink() or path.is_junction()
                                for path in (root, *root.parents, backup, *backup.parents)),
                    "MIGRATION_OWNER_SELECTED_EXISTING_BACKUP_ROOT")
            require(not (root / "store_identity.json").exists()
                    and not (root / "application.sqlite3-wal").exists()
                    and not (root / "application.sqlite3-shm").exists(),
                    "MIGRATION_EXACT_ABSENT_ORIGINAL_SIDECARS")
            self.path = root / "application.sqlite3"
            lockpath = root / "application.sqlite3.owner"
            original_lock = lockpath.open("r+b")
            self._owned_resource_closes[1]["resource"] = original_lock
            self._lock = original_lock
            self._lock.seek(0)
            self._migration_lock_entered = effect["lock_entered"] = True
            msvcrt.locking(self._lock.fileno(), msvcrt.LK_NBLCK, 1)
            self._migration_lock_returned = effect["lock_returned"] = True
            # The native owning ABI must bind these actual resources and original
            # handles, not a status or serialized old Source1 receipt.
            self._closed_existing_migration_source_gate(stage="before_write")
            for name, accepted_raw in face["original_preimage_files"]:
                path, target = root / name, backup / name
                require(path.is_file() and path.stat().st_nlink == 1
                        and not path.is_symlink() and not path.is_junction(),
                        "MIGRATION_ORIGINAL_PREIMAGE_FILE")
                with path.open("rb") as original:
                    before = os.fstat(original.fileno())
                    observed = original.read()
                    require(original.read(1) == b"" and original.read(1) == b""
                            and observed == accepted_raw, "MIGRATION_CURRENT_FULL_PREIMAGE_RAW")
                    original.seek(0)
                    require(original.read() == accepted_raw and original.read(1) == b""
                            and original.read(1) == b"", "MIGRATION_CURRENT_PREIMAGE_REPLAY")
                    after = os.fstat(original.fileno())
                    require((before.st_dev, before.st_ino, before.st_nlink, before.st_size,
                             before.st_mtime_ns) ==
                            (after.st_dev, after.st_ino, after.st_nlink, after.st_size,
                             after.st_mtime_ns), "MIGRATION_ORIGINAL_PREIMAGE_FD_DRIFT")
                    backup_record = {"name": name, "CreateNew_entered": True,
                                     "written": False, "flushed": False, "replayed": False}
                    effect["backup_files"].append(backup_record)
                    with target.open("xb") as copied:
                        require(copied.write(accepted_raw) == len(accepted_raw),
                                "MIGRATION_BACKUP_SHORT_WRITE")
                        backup_record["written"] = True
                        copied.flush()
                        os.fsync(copied.fileno())
                        self._closed_existing_migration_source_gate(stage="backup_created",
                            original_observation=(name, copied))
                        backup_record["original_native_creator_join_returned"] = True
                        backup_record["flushed"] = True
                    with target.open("rb") as copied:
                        require(copied.read() == accepted_raw and copied.read(1) == b""
                                and copied.read(1) == b"", "MIGRATION_BACKUP_FULL_RAW_REPLAY")
                    backup_record["replayed"] = True
            require(len(effect["backup_files"]) == 3
                    and all(record["replayed"] for record in effect["backup_files"]),
                    "MIGRATION_ALL_THREE_CREATE_NEW_BACKUPS")
            # Same original lock held. Cold-journal/native runtime qualification
            # is checked by the fixed original before-write native ABI, before this connect.
            self._migration_connect_entered = effect["connect_entered"] = True
            original_db = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True,
                timeout=1, isolation_level=None, check_same_thread=False)
            self._owned_resource_closes[0]["resource"] = original_db
            self._db = self._migration_original_connection = original_db
            self._migration_connect_returned = effect["connect_returned"] = True
            self._closed_existing_migration_source_gate(stage="before_write")
            with self._mutex:
                # Explicit original PERSIST protection, included in the exact
                # action package. It may be a partial effect before SQL BEGIN.
                effect["journal_setup_entered"] = True
                mode = self._db.execute("PRAGMA journal_mode=PERSIST").fetchone()
                require(type(mode) is tuple and len(mode) == 1 and
                        type(mode[0]) is str and mode[0].lower() == "persist",
                        "MIGRATION_ORIGINAL_JOURNAL_PERSIST")
                effect["journal_setup_returned"] = True
                effect["begin_entered"], pending_rollback = True, True
                self._db.execute("BEGIN IMMEDIATE")
                effect["begin_returned"] = True
                before_schema, before_tables = self._migration_full_api_inventory()
                require((before_schema, before_tables) == face["expected_preimage_api"],
                        "MIGRATION_ACTUAL_PREIMAGE_ALL_SCHEMA_COLUMNS_MULTISET")
                old_names = {row[0] for row in before_tables}
                require("first_wall_custody_heads" not in old_names
                        and "first_wall_custody_journal" not in old_names
                        and len(before_tables) == 26 and
                        sum(len(row[2]) for row in before_tables) == 45,
                        "MIGRATION_EXACT_PREIMAGE_ABSENT_TWO_TABLES")
                ddl = dict(_CLOSED_STORE_REQUIRED_LAYOUT)
                for name in ("first_wall_custody_heads", "first_wall_custody_journal"):
                    self._db.execute(ddl[name])
                    effect["DDL_returned"].append(name)
                after_schema, after_tables = self._migration_full_api_inventory()
                after_by_name = {row[0]: row for row in after_tables}
                require(all(after_by_name.get(row[0]) == row for row in before_tables),
                        "MIGRATION_ALL_26_ORIGINAL_TABLES_COLUMNS_DUPLICATES_UNCHANGED")
                require(set(after_by_name) == old_names | {
                        "first_wall_custody_heads", "first_wall_custody_journal"}
                        and all(after_by_name[name][2] == () for name in
                            ("first_wall_custody_heads", "first_wall_custody_journal")),
                        "MIGRATION_ONLY_TWO_EMPTY_NEW_TABLES")
                old_objects = {(row[0], row[1]): row for row in before_schema}
                actual_objects = {(row[0], row[1]): row for row in after_schema}
                require(all(actual_objects.get(key) == row for key, row in old_objects.items()),
                        "MIGRATION_ALL_60_ORIGINAL_SCHEMA_OBJECTS_UNCHANGED")
                added = [row for key, row in actual_objects.items() if key not in old_objects]
                require(all(row[2] in ("first_wall_custody_heads", "first_wall_custody_journal")
                            and row[0] in ("table", "index") for row in added),
                        "MIGRATION_ONLY_DECLARED_TABLES_AND_CONSTRAINT_INDEXES")
                for name in ("first_wall_custody_heads", "first_wall_custody_journal"):
                    require(actual_objects[("table", name)][3].split() == ddl[name].split(),
                            "MIGRATION_EXACT_NEW_SOURCE_DDL")
                expected_new_columns = {
                    "first_wall_custody_heads": (
                        (0, "scope_key", "TEXT", 0, None, 1),
                        (1, "raw", "BLOB", 1, None, 0), (2, "sha", "TEXT", 1, None, 0)),
                    "first_wall_custody_journal": (
                        (0, "event_id", "TEXT", 0, None, 1),
                        (1, "scope_key", "TEXT", 1, None, 0),
                        (2, "kind", "TEXT", 1, None, 0),
                        (3, "sequence", "INTEGER", 0, None, 0),
                        (4, "raw", "BLOB", 1, None, 0), (5, "sha", "TEXT", 1, None, 0)),
                }
                require(all(after_by_name[name][1] == columns for name, columns
                            in expected_new_columns.items()), "MIGRATION_EXACT_NEW_COLUMN_LAYOUTS")
                require({(row[0], row[1]) for row in added} == {
                    ("table", "first_wall_custody_heads"),
                    ("table", "first_wall_custody_journal"),
                    ("index", "sqlite_autoindex_first_wall_custody_heads_1"),
                    ("index", "sqlite_autoindex_first_wall_custody_journal_1"),
                    ("index", "sqlite_autoindex_first_wall_custody_journal_2")},
                    "MIGRATION_ONLY_EXACT_DDL_GENERATED_INDEXES")
                require(all(row[3] is None for row in added if row[0] == "index"),
                        "MIGRATION_CONSTRAINT_INDEXES_ONLY")
                effect["uncommitted_post_DDL_api"] = (after_schema, after_tables)
                effect["commit_entered"] = True
                self._db.execute("COMMIT")
                effect["commit_returned"], pending_rollback = True, False
                effect["postimage_snapshot_begin_entered"], pending_rollback = True, True
                self._db.execute("BEGIN")
                effect["postimage_snapshot_begin_returned"] = True
                postimage = self._migration_full_api_inventory()
                require(postimage == (after_schema, after_tables),
                        "MIGRATION_ACTUAL_POSTCOMMIT_API_REPLAY")
                self._db.execute("ROLLBACK")
                effect["postimage_snapshot_end_returned"], pending_rollback = True, False
                effect["postimage_api"] = postimage
            # Exact independent raw only, no locally issued identifier/signature.
            effect["identity_create_entered"] = True
            with (root / "store_identity.json").open("xb") as identity_file:
                effect["identity_created"] = True
                raw = face["original_identity_raw"]
                require(identity_file.write(raw) == len(raw), "MIGRATION_IDENTITY_SHORT_WRITE")
                identity_file.flush()
                os.fsync(identity_file.fileno())
                self._closed_existing_migration_source_gate(stage="identity_created",
                    original_observation=("store_identity.json", identity_file))
            self._closed_existing_migration_source_gate(stage="after_commit",
                original_observation=effect["postimage_api"])
            effect["status"] = "ACTUAL_PARTIAL_MIGRATION_DATA_PENDING_INDEPENDENT_POSTIMAGE"
        except BaseException as error:
            first = effect["first_cause"] = error
            self._retain_close_error(error)
        finally:
            if pending_rollback and self._db is not None:
                effect["rollback_entered"] = True
                try:
                    self._db.execute("ROLLBACK")
                    effect["rollback_returned"] = True
                except BaseException as error:
                    self._retain_close_error(error)
            try:
                self._close_owned_resources(original_first_cause=first)
            except BaseException as error:
                if first is None:
                    first = effect["first_cause"] = error
                elif error is not first:
                    effect["secondary_causes"].append(error)
            # Original ledger preserves rollback then DB then lock failures,
            # including repeated original B objects at separate actual events.
            effect["secondary_causes"] = list(self._close_secondary_errors)
            effect["closed"] = (self._close_consumed is True
                and self._close_returned is True and self._close_unknown is False
                and self._db is None and self._lock is None and self._migration_native_close_returned is True)
        if first is not None:
            raise first
        require(effect["closed"], "MIGRATION_NORMAL_ORIGINAL_RESOURCE_RETURN_UNKNOWN")
        # No automatic restore/delete, no Scope/namespace publication and no
        # independent API checkpoint or physical file custody claim.

    def _closed_existing_owner_source_gate(self, *, stage, original_observation=None):
        """Independent original PRE_STORE checkpoint gate on this constructor only."""
        import sys
        from ..local_entry import assert_original_closed_existing_store_checkpoint_v1
        require(type(self) is Store, "CLOSED_EXISTING_ORIGINAL_OWNER_CLASS")
        frame = sys._getframe(1)
        require(frame.f_code is Store._open_closed_existing_no_ddl.__code__ and
                frame.f_globals is globals() and type(stage) is str and
                stage in ("before_resources", "after_readback"),
                "CLOSED_EXISTING_FIXED_CONSTRUCTOR_GATE_CALLER")
        require(self._production_custody is not None and
                self._production_custody["initialization"] == "existing_only",
                "CLOSED_EXISTING_VALIDATED_ROOT_RESULT_REQUIRED")
        return assert_original_closed_existing_store_checkpoint_v1(self,
            stage=stage, original_observation=original_observation)
    def _closed_existing_read_layout_and_checkpoint(self):
        """Read actual schema/opaque checkpoint candidates on this one DB.

        Source-derived table declarations are a mechanical correspondence check.
        The independent owning Source must validate the complete schema/history
        and map the accepted checkpoint before attachment or qualification.
        """
        import sys
        require(type(self) is Store, "CLOSED_EXISTING_ORIGINAL_OWNER_CLASS")
        frame = sys._getframe(1)
        require(frame.f_code is Store._open_closed_existing_no_ddl.__code__ and
                frame.f_globals is globals(),
                "CLOSED_EXISTING_FIXED_CONSTRUCTOR_READ_CALLER")
        require(self._db is not None and self._lock is not None and
                self._owned_resource_closes[0]["resource"] is self._db and
                self._owned_resource_closes[1]["resource"] is self._lock,
                "CLOSED_EXISTING_SAME_ORIGINAL_RESOURCE_REFS")
        with self._mutex:
            schema = self._db.execute(
                "SELECT type,name,tbl_name,sql FROM sqlite_master "
                "WHERE name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()
            require(type(schema) is list and all(type(row) is tuple and
                    len(row) == 4 for row in schema),
                    "CLOSED_EXISTING_ORIGINAL_SCHEMA_ROWS")
            tables = {row[1]: row[3] for row in schema if row[0] == "table"}
            for name, declared_sql in _CLOSED_STORE_REQUIRED_LAYOUT:
                require(type(tables.get(name)) is str and
                        tables[name].split() == declared_sql.split(),
                        "CLOSED_EXISTING_SOURCE_LAYOUT_MISSING_OR_CONFLICT")
            selected = tuple(name for name, _ in _CLOSED_STORE_OPTIONAL_SELECTED_LAYOUT
                             if name in tables)
            require(not selected or len(selected) == 3,
                    "CLOSED_EXISTING_SELECTED_LAYOUT_PARTIAL")
            if selected:
                for name, declared_sql in _CLOSED_STORE_OPTIONAL_SELECTED_LAYOUT:
                    require(type(tables.get(name)) is str and
                            tables[name].split() == declared_sql.split(),
                            "CLOSED_EXISTING_SELECTED_LAYOUT_CONFLICT")
            heads = self._db.execute(
                "SELECT scope_key,raw,sha FROM first_wall_custody_heads "
                "ORDER BY scope_key").fetchall()
            journal = self._db.execute(
                "SELECT event_id,scope_key,kind,sequence,raw,sha "
                "FROM first_wall_custody_journal ORDER BY event_id").fetchall()
            require(type(heads) is list and all(type(row) is tuple and len(row) == 3 and
                    type(row[0]) is str and type(row[1]) is bytes and row[1] and
                    type(row[2]) is str and hashlib.sha256(row[1]).hexdigest() == row[2]
                    for row in heads), "CLOSED_EXISTING_ORIGINAL_HEAD_RAW_HASH")
            require(type(journal) is list and all(type(row) is tuple and len(row) == 6 and
                    all(type(row[index]) is str for index in (0, 1, 2, 5)) and
                    (row[3] is None or type(row[3]) is int) and
                    type(row[4]) is bytes and row[4] and
                    hashlib.sha256(row[4]).hexdigest() == row[5] for row in journal),
                    "CLOSED_EXISTING_ORIGINAL_JOURNAL_RAW_HASH")
            # Immutable mechanical observations only. Do not parse an unknown
            # independent checkpoint body or turn a matching digest into authority.
            from ..local_entry import original_closed_existing_store_inventory_function_v1
            function = original_closed_existing_store_inventory_function_v1(self)
            full_inventory = function(original_store=self)
            return (tuple(schema), tuple(heads), tuple(journal), selected, full_inventory)

    def _open_closed_existing_no_ddl(self, root, original_policy):
        """Protected constructor mechanics for the same durable existing DB."""
        import sys
        import msvcrt
        from .production_custody import ProductionCustodyPolicy
        require(type(self) is Store, "CLOSED_EXISTING_ORIGINAL_OWNER_CLASS")
        frame = sys._getframe(1)
        require(frame.f_code is Store.__init__.__code__ and frame.f_globals is globals(),
                "CLOSED_EXISTING_FIXED_ORIGINAL_CONSTRUCTOR_CALLER")
        require(type(original_policy) is ProductionCustodyPolicy and
                type(self._production_custody) is dict and
                self._production_custody["initialization"] == "existing_only" and
                root.as_posix() == self._production_custody["root"],
                "CLOSED_EXISTING_VALIDATED_ROOT_RESULT_REQUIRED")
        # Exact missing owner input/Source stops this affected route before the
        # filesystem lock, SQLite connection or any metadata/write operation.
        self._closed_existing_owner_source_gate(stage="before_resources")
        require(root.is_dir(), "CLOSED_EXISTING_ORIGINAL_DIRECTORY_REQUIRED")
        self.path = root / "application.sqlite3"
        lockpath = root / "application.sqlite3.owner"
        require(self.path.is_file() and lockpath.is_file(),
                "CLOSED_EXISTING_ORIGINAL_DATABASE_AND_OWNER_REQUIRED")
        for p in (self.path, lockpath, root / "application.sqlite3-journal",
                  root / "application.sqlite3-wal", root / "application.sqlite3-shm"):
            require(not p.is_symlink() and not p.is_junction(), "REPARSE_REFUSED")
            require(not p.exists() or p.stat().st_nlink == 1, "HARDLINK_REFUSED")
        original_lock = lockpath.open("r+b")
        self._owned_resource_closes[1]["resource"] = original_lock
        self._lock = original_lock
        self._lock.seek(0)
        try:
            msvcrt.locking(self._lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise ValueError("STORE_OWNER_CONFLICT") from exc
        original_policy.before_database_open(root)
        # rw refuses to create a missing DB. No journal/synchronous mode setter,
        # transaction initialization, CREATE, UPDATE or identity creation occurs.
        original_db = sqlite3.connect(
            self.path.as_uri() + "?mode=rw", uri=True, timeout=1,
            isolation_level=None, check_same_thread=False)
        self._owned_resource_closes[0]["resource"] = original_db
        self._db = original_db
        observed = self._closed_existing_read_layout_and_checkpoint()
        self._closed_existing_owner_source_gate(
            stage="after_readback", original_observation=observed)
        self._closed_existing_no_ddl_resources = (
            self._db, self._mutex, self._lock, self._production_custody, observed)
        from .path_a_assessment_store import _attach_closed_existing_no_ddl as attach_path_a
        from .reviewed_material_store import _attach_closed_existing_no_ddl as attach_reviewed
        from .seven_v1_3.store import _attach_closed_existing_no_ddl as attach_selected
        attach_path_a(self)
        attach_reviewed(self)
        attach_selected(self)


    @contextmanager
    def _transaction(self, *, first_wall_operation=None):
        if first_wall_operation is None:
            with self._mutex:
                original_db = self._db
                require(original_db is not None, "STORE_CLOSED")
                record = {"db": original_db, "first_error": None, "secondary_errors": [],
                          "begin_returned": False, "rollback_enter_consumed": False,
                          "rollback_returned": False, "unknown": False}
                self._ordinary_transaction_errors.append(record)
                try:
                    original_db.execute("BEGIN IMMEDIATE")
                    record["begin_returned"] = True
                    yield
                    original_db.execute("COMMIT")
                except BaseException as first:
                    record["first_error"], record["unknown"] = first, True
                    if record["begin_returned"] is True:
                        record["rollback_enter_consumed"] = True
                        try:
                            original_db.execute("ROLLBACK")
                            record["rollback_returned"] = True
                        except BaseException as secondary:
                            record["secondary_errors"].append(secondary)
                    raise first
            return
        require(type(first_wall_operation) is _FirstWallOperation,
                "FW_OPERATION")
        op = first_wall_operation
        require(op.owner is self and op.db is self._db and op.mutex is self._mutex,
                "FW_TX_REFS")
        require(op.enter_consumed is False, "FW_TX_ONCE")
        op.enter_consumed = True
        with self._mutex:
            require(self._db is not None, "STORE_CLOSED")
            try:
                self._db.execute("BEGIN IMMEDIATE")
            except BaseException as first:
                op.fail(first)
                raise
            try:
                yield
                self._db.execute("COMMIT")
                op.commit_returned = True
            except BaseException as first:
                op.fail(first)
                op.rollback_consumed = True
                try:
                    self._db.execute("ROLLBACK")
                    op.rollback_returned = True
                except BaseException as secondary:
                    op.fail(secondary)
                raise

    def _retain_close_error(self, error):
        if self._close_first_error is None:
            self._close_first_error = error
        elif error is not self._close_first_error:
            self._close_secondary_errors.append(error)

    def _close_owned_resources(self, *, original_first_cause=None):
        if original_first_cause is not None:
            self._retain_close_error(original_first_cause)
        if self._close_consumed is False:
            self._close_consumed = True
            try:
                with self._mutex:
                    # DB then lock, using only actual objects returned to this constructor.
                    for record in self._owned_resource_closes:
                        if record is self._owned_resource_closes[1] and (
                                "_closed_existing_migration_outcome" in vars(self)) and (
                                self._migration_native_close_consumed is False):
                            self._migration_native_close_consumed = True
                            try:
                                from ..local_entry import close_original_closed_store_migration_native_source_v1
                                errors = close_original_closed_store_migration_native_source_v1(self)
                                self._migration_native_close_returned = True
                                for error in errors:
                                    self._close_unknown = True
                                    self._retain_close_error(error)
                            except BaseException as error:
                                self._close_unknown = True
                                self._retain_close_error(error)
                        original = record["resource"]
                        if original is None or record["enter_consumed"] is True:
                            continue
                        record["enter_consumed"] = True
                        try:
                            original.close()
                            record["returned"] = True
                            if self._db is original:
                                self._db = None
                            if self._lock is original:
                                self._lock = None
                        except BaseException as error:
                            record["error"] = error
                            record["unknown"] = self._close_unknown = True
                            self._retain_close_error(error)
                self._close_returned = True
            except BaseException as error:
                self._close_unknown = True
                self._retain_close_error(error)
        if self._close_first_error is not None:
            raise self._close_first_error

    def close(self):
        self._close_owned_resources()

    @staticmethod
    def _scope(scope):
        keys(scope, "project_id mode_id session_id")
        identity(scope["project_id"])
        identity(scope["session_id"])
        require(scope["mode_id"] in MODES, "MODE_INVALID")
        return encode(scope).decode("utf-8")

    def _get(self, scope, kind, rid):
        identity(rid)
        row = self._db.execute("SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?",
                               (scope, kind, rid)).fetchone()
        require(row is not None, "NOT_FOUND_IN_SCOPE")
        return json.loads(row[0]), row[1]

    @staticmethod
    def _response(scope, kind, rid, binding, state):
        return {"schema_version": "mas-synthetic-application/1.0", "scope": json.loads(scope),
                "kind": kind, "id": rid, "binding": binding, "binding_sha256": digest(binding),
                "state": state, "synthetic": True, "runtime_agent_invocations": 0,
                "llm_invocations": 0, "formal_consumption_allowed": False}

    def register(self, scope, reference_id, binding):
        scope = self._scope(scope)
        identity(reference_id)
        keys(binding, "project_version_id snapshot_id context_id source_a_sha256 snapshot_sha256 context_sha256 method_id evidence_version")
        for k, v in binding.items():
            (sha if k.endswith("sha256") else identity)(v)
        require(binding["method_id"] == METHOD, "METHOD_UNSUPPORTED")
        raw = encode(binding)
        with self._transaction():
            row = self._db.execute("SELECT payload FROM records WHERE scope=? AND kind='reference' AND id=?",
                                   (scope, reference_id)).fetchone()
            require(row is None or row[0] == raw, "IMMUTABLE_REFERENCE_CONFLICT")
            if row is None:
                self._db.execute("INSERT INTO records VALUES (?,'reference',?,?, 'REGISTERED')",
                                 (scope, reference_id, raw))
            return self._response(scope, "reference", reference_id, binding, "REGISTERED")

    def _operation(self, scope, op, key, request, create):
        if scope == 'MAS_INSTALLATION_LIFECYCLE_V1' and op in ('create_project', 'select_project'):
            self._local_operation_id(key)
        else:
            identity(key)
        raw = encode(request)
        with self._transaction():
            prior = self._db.execute("SELECT request,response FROM operations WHERE scope=? AND op=? AND key=?",
                                     (scope, op, key)).fetchone()
            if prior is not None:
                require(prior[0] == raw, "IDEMPOTENCY_CONFLICT")
                return json.loads(prior[1])
            response = create()
            self._db.execute("INSERT INTO operations VALUES (?,?,?,?,?)", (scope, op, key, raw, encode(response)))
            return response

    def prepare(self, scope, reference_id, key, raw=None, candidate=None):
        scope = self._scope(scope)
        def create():
            binding, _ = self._get(scope, "reference", reference_id)
            rid = "VERIFY_SYNTHETIC_" + digest([scope, "prepare", key]).upper()
            frozen = {"reference_id": reference_id, "reference": binding}
            self._db.execute("INSERT INTO records VALUES (?,'preparation',?,?, 'PREPARATION')", (scope, rid, encode(frozen)))
            if raw is not None:
                from .candidate_semantics import STATE
                require(candidate == STATE and type(raw) is bytes, "PREPARED_INPUT_CONTRACT")
                request = load(raw)
                require({k: request["current"][k] for k in json.loads(scope)} == json.loads(scope), "INPUT_SCOPE")
                require(hashlib.sha256(raw).hexdigest() == binding["source_a_sha256"], "INPUT_HASH")
                self._db.execute("INSERT INTO prepared_inputs VALUES (?,?,?,?,?)",
                                 (scope, rid, candidate, binding["source_a_sha256"], raw))
            return self._response(scope, "preparation", rid, frozen, "PREPARATION")
        request = {"reference_id": reference_id}
        if raw is not None:
            request.update(candidate=candidate, input_sha=hashlib.sha256(raw).hexdigest())
        return self._operation(scope, "prepare", key, request, create)

    def preparation(self, scope, preparation_id, input_sha, candidate):
        """Public exact persisted-input query, never calculates or repairs old rows."""
        scope_text = self._scope(scope)
        sha(input_sha)
        with self._mutex:
            binding, state = self._get(scope_text, "preparation", preparation_id)
            row = self._db.execute("SELECT candidate,input_sha,payload FROM prepared_inputs WHERE scope=? AND preparation_id=?",
                                   (scope_text, preparation_id)).fetchone()
            require(row is not None, "PREPARED_INPUT_UNAVAILABLE")
            require(row[0] == candidate and row[1] == input_sha and
                    binding["reference"]["source_a_sha256"] == input_sha, "PREPARED_INPUT_BINDING")
            require(type(row[2]) is bytes and hashlib.sha256(row[2]).hexdigest() == input_sha,
                    "PREPARED_INPUT_CORRUPT")
            request = load(row[2])
            require({k: request["current"][k] for k in scope} == scope, "INPUT_SCOPE")
            return self._response(scope_text, "preparation", preparation_id, binding, state)

    def claim_prepared_input(self, scope, job_id, candidate):
        """Claim exactly once before assess; no DB transaction held during calculation."""
        scope_text = self._scope(scope)
        with self._transaction():
            binding, state = self._get(scope_text, "job", job_id)
            require(state == "QUEUED", "NO_AUTOMATIC_REEXECUTION")
            preparation_id = binding["preparation_id"]
            self.preparation(scope, preparation_id, binding["preparation"]["reference"]["source_a_sha256"], candidate)
            raw = self._db.execute("SELECT payload FROM prepared_inputs WHERE scope=? AND preparation_id=?",
                                   (scope_text, preparation_id)).fetchone()[0]
            self._db.execute("UPDATE records SET state='RUNNING' WHERE scope=? AND kind='job' AND id=?",
                             (scope_text, job_id))
            return raw

    def resolve_start(self, scope, preparation_id, key):
        """Lookup only: absent key is not permission to Start or recompute."""
        scope_text = self._scope(scope)
        identity(key)
        with self._mutex:
            row = self._db.execute("SELECT request,response FROM operations WHERE scope=? AND op='start' AND key=?",
                                   (scope_text, key)).fetchone()
            require(row is not None, "START_NOT_RECORDED")
            require(row[0] == encode({"preparation_id": preparation_id}), "IDEMPOTENCY_CONFLICT")
            original = load(row[1])
            return self.status(scope, original["id"])

    def start(self, scope, preparation_id, key):
        scope = self._scope(scope)
        def create():
            binding, _ = self._get(scope, "preparation", preparation_id)
            rid = "VERIFY_SYNTHETIC_" + digest([scope, "job", preparation_id]).upper()
            frozen = {"preparation_id": preparation_id, "preparation": binding}
            self._db.execute("INSERT OR IGNORE INTO records VALUES (?,'job',?,?, 'QUEUED')", (scope, rid, encode(frozen)))
            actual, state = self._get(scope, "job", rid)
            require(actual == frozen, "IMMUTABLE_JOB_CONFLICT")
            return self._response(scope, "job", rid, frozen, state)
        return self._operation(scope, "start", key, {"preparation_id": preparation_id}, create)

    def status(self, scope, job_id):
        scope = self._scope(scope)
        with self._mutex:
            require(self._db is not None, "STORE_CLOSED")
            binding, state = self._get(scope, "job", job_id)
            return self._response(scope, "job", job_id, binding, state)

    def transition(self, scope, job_id, action):
        require(action != "complete", "DURABLE_RESULT_REQUIRED")
        scope = self._scope(scope)
        require(action in ("mark_running", "complete", "cancel"), "ACTION_INVALID")
        with self._transaction():
            binding, state = self._get(scope, "job", job_id)
            if action == "cancel" and state == "CANCELLED":
                return self._response(scope, "job", job_id, binding, state)
            allowed = {"mark_running": ("QUEUED",), "complete": ("RUNNING",), "cancel": ("QUEUED", "RUNNING")}
            require(state in allowed[action], "INVALID_STATE_TRANSITION")
            target = {"mark_running": "RUNNING", "complete": "COMPLETED", "cancel": "CANCELLED"}[action]
            self._db.execute("UPDATE records SET state=? WHERE scope=? AND kind='job' AND id=?", (target, scope, job_id))
            return self._response(scope, "job", job_id, binding, target)

    def _validate_reply(self, scope, job_id, binding, candidate, raw):
        from .candidate_semantics import STATE
        require(candidate == STATE, "CANDIDATE_STATE_MISMATCH")
        reply = load(raw)
        keys(reply, "schema_version candidate_state_id job result result_sha256 qualification")
        require(reply["schema_version"] == "mas-offline-client-reply/1.0" and
                reply["qualification"] == "OFFLINE_SYNTHETIC_ONLY" and
                reply["candidate_state_id"] == candidate, "REPLY_CONTRACT")
        require(reply["job"] == self._response(scope, "job", job_id, binding, "COMPLETED"),
                "RESULT_JOB_BINDING")
        result = reply["result"]
        reference = binding["preparation"]["reference"]
        require(digest(result) == reply["result_sha256"], "RESULT_HASH")
        require({k: result[k] for k in json.loads(scope)} == json.loads(scope), "RESULT_SCOPE")
        for result_key, reference_key in (
                ("input_sha256", "source_a_sha256"), ("snapshot_id", "snapshot_id"),
                ("snapshot_sha256", "snapshot_sha256"), ("context_id", "context_id"),
                ("source_method_id", "method_id"), ("source_evidence_version", "evidence_version")):
            require(result[result_key] == reference[reference_key], "RESULT_INPUT_BINDING")
        require(result["schema_version"] == "mas-synthetic-path-a-result/1.0" and
                result["evidence_class"] == "VERIFY_SYNTHETIC" and result["method_id"] == METHOD and
                result["formal_consumption_allowed"] is False and result["claim_ceiling"] == CEILING,
                "RESULT_CEILING")
        return reference["source_a_sha256"]

    def complete_result(self, scope, job_id, candidate, result_raw):
        """Seal reply and COMPLETED together. Identical replay never recomputes."""
        scope = self._scope(scope)
        with self._transaction():
            binding, state = self._get(scope, "job", job_id)
            result = load(result_raw)
            raw = encode({"schema_version": "mas-offline-client-reply/1.0",
                          "candidate_state_id": candidate,
                          "job": self._response(scope, "job", job_id, binding, "COMPLETED"),
                          "result": result, "result_sha256": digest(result),
                          "qualification": "OFFLINE_SYNTHETIC_ONLY"})
            input_sha = self._validate_reply(scope, job_id, binding, candidate, raw)
            if state == "COMPLETED":
                prior = self.read_result(json.loads(scope), job_id, input_sha, candidate)
                require(prior == raw, "IMMUTABLE_RESULT_CONFLICT")
                return prior
            require(state == "RUNNING", "INVALID_STATE_TRANSITION")
            require(self._db.execute("SELECT 1 FROM results WHERE scope=? AND job_id=?",
                                     (scope, job_id)).fetchone() is None, "ORPHAN_RESULT")
            self._db.execute("INSERT INTO results VALUES (?,?,?,?,?,?)",
                             (scope, job_id, input_sha, candidate, raw, hashlib.sha256(raw).hexdigest()))
            self._db.execute("UPDATE records SET state='COMPLETED' WHERE scope=? AND kind='job' AND id=?",
                             (scope, job_id))
        # Returning happens only after successful COMMIT.
        return raw

    def read_result(self, scope, job_id, input_sha, candidate):
        scope = self._scope(scope)
        sha(input_sha)
        with self._mutex:
            require(self._db is not None, "STORE_CLOSED")
            binding, state = self._get(scope, "job", job_id)
            require(state == "COMPLETED", "RESULT_NOT_COMPLETED")
            row = self._db.execute("SELECT input_sha,candidate,payload,sha256 FROM results WHERE scope=? AND job_id=?",
                                   (scope, job_id)).fetchone()
            require(row is not None, "RESULT_UNAVAILABLE")
            require(row[0] == input_sha and row[1] == candidate, "RESULT_REQUEST_BINDING")
            require(type(row[2]) is bytes and hashlib.sha256(row[2]).hexdigest() == row[3],
                    "STORED_RESULT_CORRUPT")
            require(self._validate_reply(scope, job_id, binding, candidate, row[2]) == input_sha,
                    "RESULT_INPUT_BINDING")
            return row[2]

    def path_a_assessment_namespace(self):
        """Versioned tables on this existing writer; never opens a second DB."""
        from .path_a_assessment_store import AssessmentStore
        with self._mutex:
            require(self._db is not None, "STORE_CLOSED")
            if not hasattr(self, "_path_a_namespace"):
                self._path_a_namespace = AssessmentStore(self)
            return self._path_a_namespace

class _FirstWallOperation:
    def __init__(self, owner, phase):
        self.owner,self.db,self.mutex,self.phase = owner,owner._db,owner._mutex,phase
        self.first_error,self.secondary_errors = None,[]
        self.enter_consumed=self.rollback_consumed=self.rollback_returned=False
        self.commit_returned=self.committed_readback=False
        self.custody_readback=self.business_readback=None
        self.unknown=False
    def fail(self, error):
        if self.first_error is None:
            self.first_error=error
        elif error is not self.first_error and all(error is not e for e in self.secondary_errors):
            self.secondary_errors.append(error)
        self.unknown=True

class _FirstWallStoreBridge:
    def __init__(self, existing_namespace, original_lease, phase):
        from .reviewed_material_store import ReviewedMaterialStore
        require(type(existing_namespace) is ReviewedMaterialStore,"FW_NS_TYPE")
        owner=existing_namespace.owner
        require(type(owner) is Store and owner._db is not None,"FW_OWNER")
        require(owner.__dict__.get("_reviewed_material_namespace") is existing_namespace,"FW_NS_REF")
        require(type(phase) is str and phase in ("PREPARE","EXPLICIT_START","READ_ONLY_RESULT","FIRST_ANCHOR"),"FW_PHASE")
        self.namespace,self.owner,self.lease,self.phase=existing_namespace,owner,original_lease,phase
        self.db,self.mutex=owner._db,owner._mutex
        self.operations=[]
        self.first_error,self.secondary_errors=None,[]
        self.unknown=self.settle_consumed=self.read_entered=self.read_returned=False
    def fail(self, error):
        if self.first_error is None:
            self.first_error=error
        elif error is not self.first_error and all(error is not e for e in self.secondary_errors):
            self.secondary_errors.append(error)
        self.unknown=True
    def _same(self):
        require(self.unknown is False and not self.settle_consumed and self.namespace.owner is self.owner and
                self.owner._db is self.db and self.owner._mutex is self.mutex and
                self.owner.__dict__.get("_reviewed_material_namespace") is self.namespace,"FW_CHANGED")
    def replay_original(self, *, original_evidence_raw, request_sha256, release_input_refs):
        self.lease.replay_first_wall_custody(phase=self.phase,
            original_evidence_raw=original_evidence_raw,request_sha256=request_sha256,
            release_input_refs=release_input_refs)
    def _layout(self):
        from ..local_entry import LAYOUT,HEAD_TABLE,JOURNAL_TABLE
        rows=self.db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name IN (?,?)",
            (HEAD_TABLE,JOURNAL_TABLE)).fetchall()
        require(type(rows) is list and len(rows)==2 and
                all(type(r) is tuple and len(r)==2 and type(r[0]) is str and
                    type(r[1]) is str for r in rows),"FW_LAYOUT")
        require(len({r[0] for r in rows})==2 and dict(rows)==dict(LAYOUT),"FW_MIGRATION")
    def _cas(self, frame):
        require(type(frame) is tuple and len(frame)==5,"FW_OWNED_CAS_FRAME")
        key,event,sequence,previous,new=frame
        require(type(key) is str and key and type(event) is str and event and
                type(sequence) is int and 1<=sequence<=64 and
                (previous is None or (type(previous) is bytes and 0<len(previous)<=32768)) and
                type(new) is bytes and 0<len(new)<=32768,"FW_CAS_TYPES")
        self._layout()
        old=self.db.execute("SELECT raw,sha FROM first_wall_custody_heads WHERE scope_key=?",(key,)).fetchone()
        require(old is None or (type(old) is tuple and len(old)==2 and
                type(old[0]) is bytes and type(old[1]) is str and
                hashlib.sha256(old[0]).hexdigest()==old[1]),"FW_PREIMAGE")
        require((old is None and previous is None) or
                (old is not None and old[0]==previous),"FW_CAS_CONFLICT")
        require(self.db.execute("SELECT event_id FROM first_wall_custody_journal WHERE event_id=?",
            (event,)).fetchone() is None,"FW_CAS_ONCE")
        lineage=self.db.execute("SELECT sequence,raw,sha FROM first_wall_custody_journal WHERE scope_key=? AND kind='HEAD' ORDER BY sequence",
            (key,)).fetchall()
        require(type(lineage) is list and len(lineage)==sequence-1,"FW_CAS_SEQUENCE")
        for index,item in enumerate(lineage,1):
            require(type(item) is tuple and len(item)==3 and type(item[0]) is int and
                    item[0]==index and type(item[1]) is bytes and type(item[2]) is str and
                    hashlib.sha256(item[1]).hexdigest()==item[2],"FW_LINEAGE")
        require((old is None and not lineage) or
                (old is not None and lineage and lineage[-1][1:]==old),"FW_OLD_HEAD")
        value_sha=hashlib.sha256(new).hexdigest()
        if previous is None:
            cursor=self.db.execute("INSERT INTO first_wall_custody_heads(scope_key,raw,sha) VALUES (?,?,?)",
                (key,new,value_sha))
        else:
            cursor=self.db.execute("UPDATE first_wall_custody_heads SET raw=?,sha=? WHERE scope_key=? AND raw=? AND sha=?",
                (new,value_sha,key,previous,hashlib.sha256(previous).hexdigest()))
        require(type(cursor.rowcount) is int and cursor.rowcount==1,"FW_CAS_ROWCOUNT")
        cursor=self.db.execute("INSERT INTO first_wall_custody_journal(event_id,scope_key,kind,sequence,raw,sha) VALUES (?,?,'HEAD',?,?,?)",
            (event,key,sequence,new,value_sha))
        require(type(cursor.rowcount) is int and cursor.rowcount==1,"FW_JOURNAL_ROWS")
        return key,event,sequence,new,value_sha
    def _cas_readback(self, expected):
        key,event,sequence,raw,value_sha=expected
        head=self.db.execute("SELECT raw,sha FROM first_wall_custody_heads WHERE scope_key=?",(key,)).fetchone()
        row=self.db.execute("SELECT scope_key,kind,sequence,raw,sha FROM first_wall_custody_journal WHERE event_id=?",
            (event,)).fetchone()
        require(type(head) is tuple and head==(raw,value_sha) and type(row) is tuple and
                row==(key,"HEAD",sequence,raw,value_sha),"FW_CAS_READBACK")
        lineage=self.db.execute("SELECT sequence,raw,sha FROM first_wall_custody_journal WHERE scope_key=? AND kind='HEAD' ORDER BY sequence",
            (key,)).fetchall()
        require(type(lineage) is list and len(lineage)==sequence,"FW_COUNT")
        for index,item in enumerate(lineage,1):
            require(type(item) is tuple and len(item)==3 and type(item[0]) is int and
                    item[0]==index and type(item[1]) is bytes and type(item[2]) is str and
                    hashlib.sha256(item[1]).hexdigest()==item[2],"FW_LINEAGE_HASH")
        require(lineage[-1]==(sequence,raw,value_sha),"FW_HEAD")
        return head,row,tuple(lineage)
    def commit_owned_business(self, *, operation, arguments, owned_cas_frame,
            original_evidence_raw, request_sha256, release_input_refs):
        op=None
        try:
            self._same()
            allowed={"PREPARE":("prepare","prepare_original_raw"),"EXPLICIT_START":("claim","seal","terminal"),
                     "READ_ONLY_RESULT":(),"FIRST_ANCHOR":()}
            require(type(operation) is str and operation in allowed[self.phase] and
                    type(arguments) is tuple and len(arguments)==4,"FW_ARGS")
            require(self.lease.require_original_business_cas(
                operation=operation,frame=owned_cas_frame,bridge=self) is None,
                "FW_OWNED_CAS_NOT_ORIGINAL")
            op=_FirstWallOperation(self.owner,self.phase)
            op.business=operation
            self.operations.append(op)
            self.replay_original(original_evidence_raw=original_evidence_raw,
                request_sha256=request_sha256,release_input_refs=release_input_refs)
            with self.mutex:
                self._same()
                with self.owner._transaction(first_wall_operation=op):
                    from ..core.area_fixed_spec import canonical
                    previous=self.namespace._first_wall_new_business(operation,arguments)
                    if operation=="prepare":
                        request,scope,input_sha,bundle=arguments
                        self.namespace._prepare_in_original_transaction(
                            request,scope,input_sha,canonical(bundle))
                        target=request,scope,input_sha
                    elif operation=="prepare_original_raw":
                        request,scope,input_sha,raw=arguments
                        self.namespace._prepare_original_raw_in_original_transaction(
                            request,scope,input_sha,raw)
                        target=request,scope,input_sha
                    elif operation=="claim":
                        preparation,action,scope,input_sha=arguments
                        pair=self.namespace._claim_in_original_transaction(
                            preparation,action,scope,input_sha,
                            canonical([preparation,scope,input_sha]))
                        require(pair[1] is True,"FW_START_REPLAY")
                        target=pair,scope,input_sha
                    elif operation=="seal":
                        job,scope,input_sha,result=arguments
                        self.namespace._seal_in_original_transaction(
                            job,scope,input_sha,result,canonical(result))
                        target=job,scope,input_sha
                    else:
                        job,scope,input_sha,state=arguments
                        require(type(state) is str and state in ("FAILED","INTERRUPTED"),"FW_TERMINAL")
                        self.namespace._terminal_in_original_transaction(job,scope,input_sha,state)
                        target=job,scope,input_sha
                    expected=self._cas(owned_cas_frame)
                require(op.commit_returned is True,"FW_COMMIT")
                self._same()
                op.custody_readback=self._cas_readback(expected)
                op.business_readback=self.namespace._first_wall_business_readback(
                    operation,arguments,target,previous)
                if operation=="prepare":
                    result=self.namespace.preparation(*target)
                elif operation=="prepare_original_raw":
                    result=self.namespace.preparation_original_raw(*target)
                    require(result==arguments[3],"FW_ORIGINAL_RAW_PREPARE_READBACK")
                elif operation=="claim":
                    pair,scope,input_sha=target
                    result=pair,self.namespace.status(pair[0],scope,input_sha)
                else:
                    result=self.namespace.status(*target)
                op.committed_readback=True
                require(self.lease.acknowledge_original_business_cas(
                    operation=operation,frame=owned_cas_frame,bridge=self,
                    owned_operation=op) is None,"FW_ORIGINAL_BUSINESS_ACK")
                return result,op
        except BaseException as error:
            if op is None:
                self.fail(error)
            else:
                op.fail(error)
                self.fail(op.first_error)
                for secondary in op.secondary_errors:
                    self.fail(secondary)
            raise
    def read_original_result(self, result_id, expected_sha, scope, *,
            original_evidence_raw, request_sha256, release_input_refs):
        try:
            self._same()
            require(self.phase=="READ_ONLY_RESULT","FW_READ_PHASE")
            self.replay_original(original_evidence_raw=original_evidence_raw,
                request_sha256=request_sha256,release_input_refs=release_input_refs)
            with self.mutex:
                self._same()
                self.read_entered=True
                result=self.namespace.read_result(result_id,expected_sha,scope)
                self.read_returned=True
                return result
        except BaseException as error:
            self.fail(error)
            raise

    def read_original_result_with_original_parent_member_v1(self,
            result_id, expected_sha, scope, *, original_evidence_raw,
            request_sha256, release_input_refs):
        """One original namespace READ; return the exact carrier/raw/ledger tuple."""
        import sys
        import types
        from ..local_entry import LocalOwnerLease, _LEASES, _SCOPES, _export
        try:
            require(type(self) is _FirstWallStoreBridge and
                type(self.lease) is LocalOwnerLease and
                _LEASES.get(self.lease) is not None and
                _LEASES[self.lease]["bridge"] is self,
                "FW_ORIGINAL_PARENT_MEMBER_SAME_LEASE_BRIDGE")
            original_lease = self.lease
            caller = sys._getframe(1)
            lease_function = vars(LocalOwnerLease).get(
                "read_original_business_result_with_original_parent_member_v1")
            require(type(lease_function) is types.FunctionType and
                caller.f_code is lease_function.__code__ and
                caller.f_globals is lease_function.__globals__ and
                caller.f_locals.get("self") is original_lease,
                "FW_ORIGINAL_PARENT_MEMBER_FIXED_LEASE_CALLER")
            self._same()
            require(self.phase == "READ_ONLY_RESULT" and not self.read_entered,
                "FW_ORIGINAL_PARENT_MEMBER_READ_ONCE_PHASE")
            self.replay_original(original_evidence_raw=original_evidence_raw,
                request_sha256=request_sha256, release_input_refs=release_input_refs)
            installation = original_lease.installation_scope
            state = _SCOPES[installation]
            module = installation.original_business_modules["reviewed_material_store"]
            namespace_class = _export(installation.custody,
                state["namespace_member"], module, "ReviewedMaterialStore")
            function = vars(namespace_class).get(
                "read_result_with_original_parent_member_v1")
            require(type(function) is types.FunctionType,
                "FW_ORIGINAL_PARENT_MEMBER_SOURCE6_ABI_UNAVAILABLE_BEFORE_READ")
            require(type(self.namespace) is namespace_class and
                function.__globals__ is vars(module) and
                type(function.__code__) is types.CodeType,
                "FW_ORIGINAL_PARENT_MEMBER_SOURCE6_FUNCTION")
            with self.mutex:
                self._same()
                installation.require_original_owner(self.owner, self.namespace)
                require(_export(installation.custody, state["namespace_member"],
                    module, "ReviewedMaterialStore") is namespace_class and
                    vars(namespace_class).get(
                        "read_result_with_original_parent_member_v1") is function,
                    "FW_ORIGINAL_PARENT_MEMBER_SOURCE6_BEFORE_READ_DRIFT")
                self.read_entered = True
                original = function(self.namespace, result_id, expected_sha, scope)
                self.read_returned = True
                # Source6 owns row/hash/scope/provenance validation. This fixed
                # bridge does not reserialize raw, construct a ledger/member,
                # open another lease or issue another result SELECT.
                require(type(original) is tuple and len(original) == 3 and
                    type(original[0]) is dict and type(original[1]) is bytes and
                    type(original[2]) is types.MappingProxyType,
                    "FW_ORIGINAL_PARENT_MEMBER_SOURCE6_RETURN_TUPLE")
                return original
        except BaseException as error:
            self.fail(error)
            raise

    def settle_original_phase(self, *, outcome, original_first_cause):
        require(self.settle_consumed is False,"FW_SETTLE")
        original_lease=self.lease
        self.settle_consumed=True
        settlement_outcome=outcome
        settlement_cause=original_first_cause
        first_to_raise=None
        result=None
        try:
            require(type(outcome) is str and outcome in (
                "REFUSED_BEFORE_BUSINESS_EFFECT","BUSINESS_FAILED","BUSINESS_RETURNED"),"FW_SETTLE")
            require(original_first_cause is None or isinstance(original_first_cause,BaseException),"FW_CAUSE_TYPE")
            require(self.first_error is None or original_first_cause is self.first_error,"FW_CAUSE")
            if original_first_cause is not None:
                self.fail(original_first_cause)
            if outcome=="REFUSED_BEFORE_BUSINESS_EFFECT":
                require(not self.read_entered and not any(op.enter_consumed for op in self.operations),"FW_REFUSED_EFFECT")
            if outcome=="BUSINESS_RETURNED":
                require(self.first_error is None and all(op.committed_readback for op in self.operations)
                    and ((self.phase=="PREPARE" and any(op.business=="prepare" for op in self.operations))
                      or (self.phase=="EXPLICIT_START" and any(op.business=="seal" for op in self.operations))
                      or (self.phase=="READ_ONLY_RESULT" and self.read_returned)),"FW_INCOMPLETE")
            elif outcome=="BUSINESS_FAILED":
                require(self.first_error is original_first_cause and original_first_cause is not None,"FW_FIRST_CAUSE")
        except BaseException as error:
            self.fail(error)
            first_to_raise=self.first_error
            settlement_outcome="BUSINESS_FAILED"
            settlement_cause=first_to_raise
        finally:
            try:
                result=original_lease.settle_first_wall_custody(
                    phase=self.phase,outcome=settlement_outcome,original_first_cause=settlement_cause)
            except BaseException as error:
                self.fail(error)
                if first_to_raise is None:
                    first_to_raise=self.first_error
            if first_to_raise is not None:
                raise first_to_raise
        return result

def acquire_original_first_wall_store_bridge(*, original_scope,
        expected_custody_head_raw, phase):
    from ..local_entry import acquire_local_first_wall_store_bridge_v1
    original=acquire_local_first_wall_store_bridge_v1(original_scope=original_scope,
        expected_custody_head_raw=expected_custody_head_raw,phase=phase)
    require(original.bridge.owner is original.owner and
            original.bridge.namespace is original._original_store_namespace and
            original.bridge.lease is original and original.bridge.phase == phase,
            "FW_ACQUIRED_ORIGINAL_BRIDGE")
    return original.bridge


def assert_original_live_store_continuity_binding_v1(*, original_owner_resources,
        original_custody, original_scope5, original_owner_acquisition_ref,
        original_owner_acquisition_raw, original_accepted_continuity_ref,
        original_accepted_continuity_raw):
    """Existing original PRE_STORE ownership, not JSON/raw/hash qualification."""
    import types
    import sys
    from ..local_entry import assert_original_existing_store_live_binding_v1
    require(type(original_owner_resources) is tuple and len(original_owner_resources) == 8,
            "LIVE_CONTINUITY_ORIGINAL_RESOURCE_TUPLE8")
    owner, namespace, db, mutex, lock, path, ledger, policy = original_owner_resources
    require(type(owner) is Store and vars(owner).get("_reviewed_material_namespace") is namespace
            and vars(owner).get("_db") is db and vars(owner).get("_mutex") is mutex
            and vars(owner).get("_lock") is lock and vars(owner).get("path") is path
            and vars(owner).get("_owned_resource_closes") is ledger
            and vars(owner).get("_production_custody") is policy
            and vars(owner).get("_close_consumed") is False,
            "LIVE_CONTINUITY_SAME_ORIGINAL_OPEN_DB_LOCK_GRAPH")
    return assert_original_existing_store_live_binding_v1(
        original_owner_resources=original_owner_resources, original_custody=original_custody,
        original_scope5=original_scope5, original_owner_acquisition_ref=original_owner_acquisition_ref,
        original_owner_acquisition_raw=original_owner_acquisition_raw,
        original_accepted_continuity_ref=original_accepted_continuity_ref,
        original_accepted_continuity_raw=original_accepted_continuity_raw)
