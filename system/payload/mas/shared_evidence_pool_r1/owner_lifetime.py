"""One installer-bound pool lifetime on the existing serial pipeline Owner.

This module opens only the separate shared-evidence SQLite, never a project
Store. Existing native directory/HANDLE and original LifetimeLock primitives
retain identity; static import is transport/domain validation, not Use admission.
"""
from contextlib import ExitStack, contextmanager
import copy
import hashlib
import importlib
import os
from pathlib import Path
import threading

from .batch_contract import canonical, document, need, sha, parse_batch
from .shared_pool import PoolReader, PoolWriter
from .canonical_material_input_r1 import CanonicalMaterialInput
from .material_static_provider_r1 import MaterialStaticProvider

BINDING = "mas-shared-evidence-owner-binding/1.0"
PROFILE = "mas-shared-evidence-pool-profile/1.0"
STATIC_RULE = "mas-original-shared-evidence-import-static/1.0"
INSTALLED_POOL = 'mas-installed-original-pool-binding/1.0'
_POOL_IO = threading.local()
BATCH_FAMILIES = ({"producer_domain": "construction_options_library", "source_schema_version": "mas-lcc-service-price-fact/1.0"},
                  {"producer_domain": "user_provided", "source_schema_version": "mas-user-material-normalized-record/1.0"},
                  {"producer_domain": "construction_options_library", "source_schema_version": "mas-lcc-service-use/1.1"},
                  {"producer_domain": "construction_options_library", "source_schema_version": "mas-scaffold-study-kit/1.0"},
                  {"producer_domain": "construction_options_library", "source_schema_version": "col-material-static-normalized-record/1.0"})


def _batch_families(binding, *, fixture):
    rows = binding["allowed_batch_sources"]
    need(type(rows) is list and len({canonical(row) for row in rows}) == len(rows)
         and all(type(row) is dict and set(row) == {"producer_domain", "source_schema_version"} for row in rows),
         "SHARED_POOL_EXPLICIT_SCHEMA_FAMILIES_REQUIRED")
    if not fixture:
        need(all(row in BATCH_FAMILIES for row in rows), "SHARED_POOL_UNSUPPORTED_BATCH_SCHEMA_FAMILY")


def _object(info):
    return {key: info[key] for key in ("volume_serial", "file_index", "nlink", "attributes")}


def _check_pool_io_native(window):
    for path, expected in ((window["database"], window["database_object"]),
                           (window["lock"], window["lock_object"])):
        window["native"].no_reparse(path)
        need(_object(window["native"]._named_information(path)) == expected,
             "SHARED_POOL_IO_SELECTED_NATIVE_OBJECT_CHANGED")


@contextmanager
def _pool_io_window(lifetime, purpose):
    """One original pool open under the existing project audit guard."""
    need(purpose in ("lock", "writer", "reader") and not lifetime.closed,
         "SHARED_POOL_IO_OPEN_PURPOSE_REQUIRED")
    if type(lifetime) is SharedPoolLifetime:
        lifetime.service._serial()
        if lifetime.installed_strategy is not None:
            lifetime._installed_pool_current()
        else:
            need(lifetime.authority.policy.get("shared_evidence_pool") == lifetime.binding and
                 lifetime.authority.sources.raw.get(lifetime.binding["config_ref"]["relative_path"]) == lifetime.config_raw,
                 "SHARED_POOL_IO_ORIGINAL_BINDING_CHANGED")
        need(lifetime.service.pipeline_authority is lifetime.authority and
             lifetime.service.shared_broker is lifetime.broker,
             "SHARED_POOL_IO_ORIGINAL_BINDING_CHANGED")
    else:
        from .bootstrap import EarlyPoolLifetime
        need(type(lifetime) is EarlyPoolLifetime and purpose == "reader",
             "SHARED_POOL_IO_ORIGINAL_LIFETIME_REQUIRED")
        lifetime.replay("read_shared_evidence")
    custody = getattr(lifetime, "custody", None)
    native = custody.native if custody is not None else lifetime._pool_io_native
    selected = ({"database_object": custody.database_object, "importer_lock_object": custody.lock_object}
                if custody is not None else lifetime._pool_io_native_binding["native"])
    root = Path(lifetime.config["data_root"]).resolve()
    window = {"database": root / lifetime.config["database_name"], "lock": root / "supervisor.lock",
              "native": native, "database_object": selected["database_object"],
              "lock_object": selected["importer_lock_object"], "purpose": purpose,
              "opened": False, "connected": False, "handle": False}
    need(getattr(_POOL_IO, "window", None) is None, "SHARED_POOL_IO_NESTED_WINDOW_REFUSED")
    _check_pool_io_native(window)
    _POOL_IO.window = window
    try:
        yield
    finally:
        _POOL_IO.window = None


def pool_allows_event(event, args):
    """Permit only the selected lifetime's lock or one exact SQLite open."""
    window = getattr(_POOL_IO, "window", None)
    if window is None:
        return False
    if event == "sqlite3.connect" and window["purpose"] in ("writer", "reader"):
        mode = "rw" if window["purpose"] == "writer" else "ro"
        if args != (window["database"].as_uri() + "?mode=" + mode,):
            return False
        need(not window["connected"], "SHARED_POOL_IO_SECOND_CONNECTION_REFUSED")
        _check_pool_io_native(window)
        window["connected"] = True
        return window["purpose"]
    if event == "sqlite3.connect/handle" and window["purpose"] in ("writer", "reader"):
        need(window["connected"] and not window["handle"] and len(args) == 1,
             "SHARED_POOL_IO_CONNECTION_HANDLE_UNBOUND")
        window["handle"] = True
        return "handle"
    if event != "open" or window["purpose"] != "lock" or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
        return False
    path = Path(os.path.abspath(os.fsdecode(args[0])))
    mode, flags = args[1], args[2] if len(args) > 2 and type(args[2]) is int else 0
    if path != window["lock"] or not (flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)):
        return False
    need(not window["opened"] and mode == "a+" and
         flags & (os.O_RDWR | os.O_CREAT | os.O_APPEND) == (os.O_RDWR | os.O_CREAT | os.O_APPEND) and
         not flags & (os.O_WRONLY | os.O_TRUNC | os.O_EXCL | getattr(os, "O_TEMPORARY", 0)) and
         path.stat().st_size > 0, "SHARED_POOL_IO_EXISTING_LOCK_OPEN_REQUIRED")
    _check_pool_io_native(window)
    window["opened"] = True
    return "lock"


class OriginalNativePoolCustody:
    def __init__(self, *, config, binding, broker, native, lock_type):
        self.native, self.resources, self.closed = native, ExitStack(), False
        self.root = Path(config["data_root"]).resolve()
        self.database = self.root / config["database_name"]
        selected = binding["native"]
        try:
            self.resources.enter_context(broker.file_lease())
            self.directory = native.HeldDirectory(self.root)
            self.resources.callback(self.directory.close)
            need(_object(self.directory.native_identity) == selected["directory_object"], "SHARED_POOL_SELECTED_DIRECTORY_CHANGED")
            lock_ref = selected["importer_lock_ref"]
            need(set(lock_ref) == {"relative_path", "bytes", "sha256"} and lock_ref["relative_path"] == "supervisor.lock"
                 and type(lock_ref["bytes"]) is int and lock_ref["bytes"] > 0, "SHARED_POOL_NONEMPTY_ORIGINAL_IMPORTER_LOCK_REQUIRED")
            lock_path = self.root / "supervisor.lock"
            need(lock_path.is_file() and self.database.is_file(), "SHARED_POOL_INSTALLER_CREATED_DATABASE_AND_LOCK_REQUIRED")
            # Existing immutable-byte primitive verifies the preselected lock
            # before the original lifetime-lock class is allowed to acquire it.
            with ExitStack() as check:
                original = native.HeldFile(lock_path, {"bytes": lock_ref["bytes"], "sha256": lock_ref["sha256"]}, create=False)
                check.callback(original.close)
                original.replay()
            self.resources.enter_context(broker.file_lease())
            self.lock = lock_type(self.root)
            need(self.lock.acquire(), "SHARED_POOL_ORIGINAL_IMPORTER_ALREADY_OWNED")
            self.resources.callback(self.lock.close)
            self.lock_ref, self.lock_object = copy.deepcopy(lock_ref), copy.deepcopy(selected["importer_lock_object"])
            self.resources.enter_context(broker.file_lease())
            self.handle = native._open_handle(self.database, share=3, create=False)
            self.resources.callback(native._close_handle, self.handle)
            self.database_object = copy.deepcopy(selected["database_object"])
            self.replay()
        except BaseException:
            self.resources.close()
            raise

    def replay(self):
        need(not self.closed, "SHARED_POOL_NATIVE_LIFETIME_CLOSED")
        native = self.native
        if self.__dict__.get("_bim_mas_pinned"):
            # BIM-MAS speed-up. After one full named replay, the retained database handle
            # (read access, no delete sharing) keeps the database name and every ancestor,
            # including the pool root, from being renamed or deleted, and the original lock
            # stream does the same for the lock name. So the named lookups cannot observe a
            # different object; the retained handles, link counts and lock bytes are rechecked.
            need(_object(native._information(self.directory.handle)) == _object(self.directory.native_identity),
                 "RETAINED_DIRECTORY_CHANGED")
            actual = _object(native._information(self.handle))
            need(actual == self.database_object and actual["nlink"] == 1, "SHARED_POOL_RETAINED_DATABASE_OBJECT_CHANGED")
            stream = self.lock.stream
            need(stream is not None and not stream.closed, "SHARED_POOL_ORIGINAL_IMPORTER_LOCK_CLOSED")
            import msvcrt
            lock_object = _object(native._information(msvcrt.get_osfhandle(stream.fileno())))
            need(lock_object == self.lock_object and lock_object["nlink"] == 1, "SHARED_POOL_ORIGINAL_IMPORTER_LOCK_REBOUND")
            stream.seek(0)
            raw = stream.read(self.lock_ref["bytes"] + 1)
            need(len(raw) == self.lock_ref["bytes"] and sha(raw) == self.lock_ref["sha256"], "SHARED_POOL_ORIGINAL_LOCK_BYTES_CHANGED")
            return
        self.directory.replay()
        native.no_reparse(self.database)
        actual = _object(native._information(self.handle))
        need(actual == self.database_object and actual["nlink"] == 1 and
             _object(native._named_information(self.database)) == actual, "SHARED_POOL_RETAINED_DATABASE_OBJECT_CHANGED")
        stream = self.lock.stream
        need(stream is not None and not stream.closed, "SHARED_POOL_ORIGINAL_IMPORTER_LOCK_CLOSED")
        import msvcrt
        handle = msvcrt.get_osfhandle(stream.fileno())
        lock_object = _object(native._information(handle))
        need(lock_object == self.lock_object and lock_object["nlink"] == 1 and
             _object(native._named_information(self.lock.path)) == lock_object, "SHARED_POOL_ORIGINAL_IMPORTER_LOCK_REBOUND")
        # Read through the same original locked stream, not another pathname.
        stream.seek(0)
        raw = stream.read(self.lock_ref["bytes"] + 1)
        need(len(raw) == self.lock_ref["bytes"] and sha(raw) == self.lock_ref["sha256"], "SHARED_POOL_ORIGINAL_LOCK_BYTES_CHANGED")
        self._bim_mas_pinned = True

    def close(self):
        if not self.closed:
            self.closed = True
            self.resources.close()


def _fixed_native_ports(service):
    authority = service.pipeline_authority
    runtime = Path(__file__).resolve().parents[2]
    selected = (("portable_transfer_native_r1", runtime / "mas/portable_transfer_native_r1.py"),
                ("standalone_core", runtime / "standalone_r1/standalone_core.py"))
    modules = []
    for name, path in selected:
        logical = path.relative_to(authority.root).as_posix()
        rows = [row for row in authority.policy["source_files"] if row.get("relative_path") == logical]
        raw = authority.sources.raw.get(logical)
        need(len(rows) == 1 and type(raw) is bytes and len(raw) == rows[0]["bytes"] and
             sha(raw) == rows[0]["sha256"], "SHARED_POOL_ORIGINAL_NATIVE_CODE_NOT_RETAINED")
        module = importlib.import_module(name)
        need(Path(module.__file__).resolve() == path, "SHARED_POOL_FIXED_ORIGINAL_NATIVE_MODULE_REQUIRED")
        modules.append(module)
    return modules[0], modules[1].LifetimeLock


def _executing_pool_source(service):
    authority = service.pipeline_authority
    directory = Path(__file__).resolve().parent
    for name in ("__init__.py", "batch_contract.py", "shared_pool.py", "equivalence.py", "owner_lifetime.py", "original_custody.py", "bootstrap.py",
                 "canonical_material_input_r1.py", "material_static_provider_r1.py", "material_static_reader_r1.py",
                 "normal3_codec_r1.py", "normal3_material_package_r1.py", "normal3_index_r1.py", "normal3_library_r1.py", "normal3_source_facts_r1.py", "portable_source_resources_r1.py", "user_material_package_r1.py", "uploaded_service_package_r1.py"):
        path = directory / name
        logical = path.relative_to(authority.root).as_posix()
        rows = [row for row in authority.policy["source_files"] if row.get("relative_path") == logical]
        raw = authority.sources.raw.get(logical)
        need(len(rows) == 1 and type(raw) is bytes and len(raw) == rows[0]["bytes"] and sha(raw) == rows[0]["sha256"],
             "SHARED_POOL_EXECUTING_SOURCE_NOT_CURRENTLY_RETAINED")


class GuardedPoolReader:
    def __init__(self, lifetime, mode_id):
        self.lifetime, self.mode_id, self.pool_id = lifetime, mode_id, lifetime.config["pool_id"]
        self.rule_version = lifetime.binding["static_validation_rule"]
        self.reservation = lifetime.broker.file_lease()
        try:
            with _pool_io_window(lifetime, "reader"):
                self.reader = PoolReader(lifetime.config, mode_id=mode_id)
        except BaseException:
            self.reservation.close()
            raise

    def __getattr__(self, name):
        need(name in ("get_record", "get_member", "get_attachment", "get_package_attachment", "get_validity", "get_revision", "recover_import",
                      "resolve_registered_record", "registered_record_ref", "source_record_ref", "resolve_source_member", "lookup"), "SHARED_POOL_READER_METHOD_NOT_EXPOSED")
        method = getattr(self.reader, name)
        def read(*args, **kwargs):
            self.lifetime.replay("read_shared_evidence", self.mode_id)
            result = method(*args, **kwargs)
            self.lifetime.custody.replay()
            return result
        return read

    def close(self):
        try:
            self.reader.close()
        finally:
            self.reservation.close()


class SharedPoolLifetime:
    def __init__(self, *, service, profile_binding, native_ports=None, early_lifetime=None, canonical_material=None, user_material=None):
        self.service, self.authority, self.broker = service, service.pipeline_authority, service.shared_broker
        self.resources, self.readers, self.closed = ExitStack(), {}, False
        self.profile_binding = copy.deepcopy(profile_binding)
        self.early_lifetime = early_lifetime
        self.canonical_material = canonical_material
        from .user_material_package_r1 import UserMaterialInput,PRODUCER,RULE
        need(user_material is None or type(user_material) is UserMaterialInput,'SHARED_POOL_ORIGINAL_USER_INPUT_REQUIRED')
        self.user_material=user_material
        service._serial()
        binding = self.authority.policy.get("shared_evidence_pool")
        self.installed_strategy=copy.deepcopy(binding) if type(binding) is dict and binding.get('schema_version')==INSTALLED_POOL else None
        if self.installed_strategy is not None:
            from material_pipeline_integration_r1.admission import MaterialPipelineAdmission
            from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding,POOL_PORTS
            admission=getattr(self.authority,'_installed_runtime',None)
            need(type(self.authority) is MaterialPipelineAdmission and type(admission) is InstalledRuntimeBinding,
                 'SHARED_POOL_ORIGINAL_INSTALLED_ADMISSION_REQUIRED')
            need(set(binding)=={'schema_version','record_collections','allowed_batch_sources','static_validation_rule','allowed_actions'}
                 and profile_binding==binding and binding['record_collections'] in (
                     ['canonical_material'], ['canonical_material', 'uploaded_service_package'])
                 and binding['static_validation_rule']==STATIC_RULE and type(binding['allowed_actions']) is list
                 and bool(binding['allowed_actions']) and len(set(binding['allowed_actions']))==len(binding['allowed_actions'])
                 and set(binding['allowed_actions'])<=POOL_PORTS
                 and set(binding['allowed_actions'])<=set(admission.profile['ordinary_runtime_ports']),
                 'SHARED_POOL_QUALIFIED_INSTALLED_STRATEGY_REQUIRED')
            self.installed_admission=admission;self.installed_receipt=admission.original_pool_receipt()
            pool=self.installed_receipt;creator=pool['creator'];self.config=copy.deepcopy(pool['config'])
            need(pool['status'] in ('CREATED_EMPTY','RECOVERED_ORIGINAL_POOL_READ_ONLY')
                 and pool['installation_id']==admission.context['installation_id']
                 and pool['operation_id']==creator['operation_id']==admission.lifecycle.initialization['pool']['operation_id']
                 and pool['project_Store_opened'] is False and pool['scientific_admission_created'] is False
                 and creator['schema_version']=='mas-original-installer-shared-evidence-bootstrap-receipt/1.0'
                 and self.config['schema_version']=='mas-shared-evidence-pool-config/1.0'
                 and self.config['pool_id']==creator['pool_id']
                 and sha(canonical(self.config))==creator['config_sha256'] and pool['native']==creator['native']
                 and Path(self.config['data_root']).resolve()==admission.lifecycle.data_root/'reference_pool',
                 'SHARED_POOL_ACTUAL_INITIALIZED_CREATOR_CONFIG_NATIVE_JOIN_REQUIRED')
            binding=dict(schema_version='mas-shared-evidence-owner-binding/1.1',pool_id=self.config['pool_id'],native=copy.deepcopy(creator['native']),
                **{k:copy.deepcopy(self.installed_strategy[k]) for k in ('record_collections','allowed_batch_sources','static_validation_rule')})
        else:
            need(type(binding) is dict and set(binding) == {"schema_version", "pool_id", "config_ref", "native", ("record_collections" if "record_collections" in binding else "mode_ids"),
             "allowed_batch_sources", "static_validation_rule"} and binding["schema_version"] == BINDING
             and binding["static_validation_rule"] == STATIC_RULE, "SHARED_POOL_CURRENT_OWNER_BINDING_REQUIRED")
            need(type(profile_binding) is dict and set(profile_binding) == {"schema_version", "pool_id", "config_ref"}
             and profile_binding["schema_version"] == PROFILE and profile_binding["pool_id"] == binding["pool_id"]
             and profile_binding["config_ref"] == binding["config_ref"], "SHARED_POOL_INSTALLER_PROFILE_AND_OWNER_BINDING_CONFLICT")
        self.binding = copy.deepcopy(binding)
        _batch_families(binding, fixture=service.fixture_only)
        if user_material is not None:
            need({'producer_domain':PRODUCER,'source_schema_version':RULE} in binding['allowed_batch_sources'],
                 'SHARED_POOL_USER_MATERIAL_FAMILY_NOT_SELECTED')
        material_selected = BATCH_FAMILIES[-1] in binding["allowed_batch_sources"]
        need((material_selected and type(canonical_material) is CanonicalMaterialInput)
             or (self.installed_strategy is not None and canonical_material is None)
             or (not material_selected and canonical_material is None),
             "SHARED_POOL_SELECTED_CANONICAL_OWNER_PORTS_REQUIRED")
        if canonical_material is not None:
            canonical_material.replay_current()
        if self.installed_strategy is not None:self.config_raw=canonical(self.config)
        else:
            ref = binding["config_ref"]
            need(type(ref) is dict and set(ref) == {"relative_path", "bytes", "sha256"}, "SHARED_POOL_EXACT_CONFIG_REF_REQUIRED")
            raw = self.authority.sources.raw.get(ref["relative_path"])
            need(type(raw) is bytes and len(raw) == ref["bytes"] and sha(raw) == ref["sha256"], "SHARED_POOL_CONFIG_NOT_RETAINED")
            self.config_raw, self.config = raw, document(raw)
        import_capability = self.authority.policy.get("user_data_package_import")
        if "record_collections" in binding:
            from .canonical_material_collection_r1 import validate_collection_binding
            validate_collection_binding(self.config, binding, import_capability)
        else:
            need(self.config["pool_id"] == binding["pool_id"] and type(binding["mode_ids"]) is list
                 and binding["mode_ids"] and len(set(binding["mode_ids"])) == len(binding["mode_ids"])
                 and set(binding["mode_ids"]) <= {"material_mode", "component_mode"}, "SHARED_POOL_EXACT_MODE_AND_POOL_ID_REQUIRED")
            need(type(import_capability) is dict and import_capability.get("enabled") is True
                 and set(binding["mode_ids"]) <= set(import_capability.get("mode_ids", [])),
                 "SHARED_POOL_ORIGINAL_UPLOAD_CAPABILITY_REQUIRED")
        if native_ports is not None:
            need(service.fixture_only is True, "SHARED_POOL_NATIVE_PORT_INJECTION_IS_FIXTURE_ONLY")
        else:
            _executing_pool_source(service)
        native, lock_type = native_ports if native_ports is not None else _fixed_native_ports(service)
        try:
            from .canonical_instance_binding_r1 import resolve_native_binding
            if self.installed_strategy is not None:native_binding,self._canonical_instance_replay=binding,None
            else:
                native_binding, self._canonical_instance_replay = resolve_native_binding(binding=binding, profile=profile_binding, config=self.config,
                    root=self.authority.root, native=native, broker=self.broker, resources=self.resources)
            self._pool_io_native, self._pool_io_native_binding = native, native_binding
            if early_lifetime is None:
                with _pool_io_window(self, "lock"):
                    self.custody = OriginalNativePoolCustody(config=self.config, binding=native_binding, broker=self.broker, native=native, lock_type=lock_type)
                self.resources.callback(self.custody.close)
            else:
                from .bootstrap import EarlyPoolLifetime
                need(type(early_lifetime) is EarlyPoolLifetime and type(early_lifetime.custody) is OriginalNativePoolCustody,
                     "SHARED_POOL_GENUINE_ORIGINAL_EARLY_KEEPER_REQUIRED")
                selected_native = native_binding["native"]
                retained = early_lifetime.custody
                need(early_lifetime.broker is self.broker and early_lifetime.binding == binding
                     and early_lifetime.config == self.config and retained.root == Path(self.config["data_root"]).resolve()
                     and retained.database_object == selected_native["database_object"]
                     and retained.lock_object == selected_native["importer_lock_object"]
                     and retained.lock_ref == selected_native["importer_lock_ref"]
                     and _object(retained.directory.native_identity) == selected_native["directory_object"],
                     "SHARED_POOL_EARLY_RETAINED_NATIVE_BINDING_CHANGED")
                early_lifetime.attach(service)
                self.custody = early_lifetime.custody
            if self.installed_strategy is not None:
                with self.broker.file_lease(),_pool_io_window(self,'reader'):
                    metadata=PoolReader.metadata(self.config)
                    try:need(metadata.recover_installer_bootstrap(self.installed_receipt['creator']['operation_id'])==self.installed_receipt['creator'],
                             'SHARED_POOL_ORIGINAL_CREATOR_READBACK_CHANGED')
                    finally:metadata.close()
            self.resources.enter_context(self.broker.file_lease())
            with _pool_io_window(self, "writer"):
                self.writer = self.broker.writer_call(PoolWriter, self.config, shared_broker=self.broker,
                                                    authorize=self._writer_guard, create=False)
            self.resources.callback(self.broker.writer_call, self.writer.close)
        except BaseException:
            self.resources.close()
            raise

    def replay(self, action, mode_id=None):
        need(not self.closed, "SHARED_POOL_OWNER_LIFETIME_CLOSED")
        self.service._serial()
        if self.installed_strategy is not None:
            self._installed_pool_current()
            need(action in self.installed_strategy['allowed_actions'],'SHARED_POOL_INSTALLED_ACTION_NOT_SELECTED')
        else:
            need(self.authority.policy.get("shared_evidence_pool") == self.binding
                 and self.authority.sources.raw.get(self.binding["config_ref"]["relative_path"]) == self.config_raw,
                 'SHARED_POOL_ORIGINAL_OWNER_OR_CONFIG_BINDING_CHANGED')
        need(self.service.pipeline_authority is self.authority and self.service.shared_broker is self.broker,
             "SHARED_POOL_ORIGINAL_OWNER_OR_CONFIG_BINDING_CHANGED")
        if mode_id is not None:
            need("mode_ids" in self.binding and mode_id in self.binding["mode_ids"], "HISTORICAL_POOL_MODE_ROUTE_NOT_SELECTED")
        if self._canonical_instance_replay is not None:
            self._canonical_instance_replay()
        self.custody.replay()

    def _installed_pool_current(self):
        need(self.authority.policy.get('shared_evidence_pool')==self.installed_strategy
             and self.installed_admission.original_pool_receipt()==self.installed_receipt
             and canonical(self.installed_receipt['config'])==self.config_raw,
             'SHARED_POOL_ACTUAL_INSTALLED_RECEIPT_CHANGED')

    def _writer_guard(self, action, pool_id):
        need(pool_id == self.config["pool_id"], "SHARED_POOL_WRITER_POOL_ID_CHANGED")
        self.replay(action)

    def reader(self, mode_id):
        self.replay("read_shared_evidence", mode_id)
        if self.early_lifetime is not None:
            return self.early_lifetime.reader(mode_id)
        if mode_id not in self.readers:
            reader = GuardedPoolReader(self, mode_id)
            self.resources.callback(reader.close)
            self.readers[mode_id] = reader
        return self.readers[mode_id]

    def parse_batch(self, raw, *, mode_id=None, read_existing_attachment=None, records_context="normal"):
        normal=mode_id is None
        self.replay("validate_shared_evidence", None if normal else mode_id)
        if normal:
            from .internal_removal_package_r1 import is_service_archive
        if normal:need(is_service_archive(raw) or self.user_material is not None or self.canonical_material is not None and self.canonical_material.manifest_schema=="mas-evidence-batch/1.1","SHARED_POOL_NORMAL3_OWNER_INPUT_NOT_SELECTED")
        result = parse_batch(raw, mode_id="material_mode" if normal else mode_id, validate_static=self.validate_static,
            read_existing_attachment=read_existing_attachment, records_context=records_context,
            canonical_material=self.canonical_material,user_material=self.user_material)
        if document(result.manifest_raw).get('schema_version') == 'mas-service-package/1.0':
            need(self.binding.get('record_collections') == ['canonical_material', 'uploaded_service_package'],
                 'SHARED_POOL_UPLOADED_SERVICE_COLLECTION_NOT_SELECTED')
        self.custody.replay()
        return result

    def material_provider(self):
        if "record_collections" in self.binding:
            from .canonical_material_collection_r1 import canonical_material_collection
            return canonical_material_collection(self)
        self.replay("read_shared_evidence", "material_mode")
        need(type(self.canonical_material) is CanonicalMaterialInput,
             "SHARED_POOL_SELECTED_CANONICAL_OWNER_PORTS_REQUIRED")
        return MaterialStaticProvider(pool=self.reader("material_mode"), read_field=self.canonical_material.read_field,
                                      current_guard=self.canonical_material.replay_current)

    def validate_static(self, manifest, records, reviews, *, read_attachment):
        """Reuse actual bound LCC schema validators; missing scientific ports
        remain incomplete. Review wrapping never issues a scientific decision.
        """
        self.replay("validate_shared_evidence", manifest["mode_id"])
        missing = ["Original scoped review/Use admission remains required at scientific use"]
        if manifest["schema_version"] == "mas-user-data-package/1.0":
            allowed = self.authority.policy["user_data_package_import"]["allowed_source_packages"]
            source = manifest["source_package"]
            need({"producer_domain": source["producer_domain"], "schema_version": source["schema_version"]} in allowed,
                 "USER_DATA_PACKAGE_SOURCE_NAMESPACE_UNBOUND")
            by_path = {row["path"]: row for row in manifest["members"]}
            rows = [(row["source_schema_version"], [read_attachment({"sha256": by_path[path]["sha256"],
                     "bytes": by_path[path]["bytes"]}) for path in row["member_paths"]]) for row in manifest["records"]]
        else:
            allowed = self.binding["allowed_batch_sources"]
            rows = []
            for row in records["records"]:
                need({"producer_domain": manifest["producer_domain"], "source_schema_version": row["source_schema_version"]} in allowed,
                     "SHARED_POOL_BATCH_SOURCE_NAMESPACE_UNBOUND")
                rows.append((row["source_schema_version"], [canonical(row["data"])]))
            # Consume the already verified original bytes once, never an old
            # producer directory. Mapping and signatures retain original scope.
            for review in reviews["reviews"]:
                read_attachment(review["original_receipt_ref"])
                for mapped in review["coverage_map"]:
                    read_attachment(mapped["original_source_ref"])
        from lcc_service_cashflow_r1.contracts import PRICE_FACT, SERVICE_USE, validate_record
        for schema, members in rows:
            if manifest["schema_version"] != "mas-user-data-package/1.0":
                need(not schema.startswith("mas-lcc-service-") or schema in (PRICE_FACT, SERVICE_USE),
                     "SHARED_POOL_UNSUPPORTED_LCC_SCHEMA_FAMILY")
            if schema not in (PRICE_FACT, SERVICE_USE):
                continue
            need(len(members) == 1, "SHARED_POOL_DOMAIN_RECORD_SINGLE_ORIGINAL_MEMBER_REQUIRED")
            validate_record(document(members[0]), schema)
        if manifest["schema_version"] != "mas-user-data-package/1.0":
            from .equivalence import _hashes, validate_original_scope_annotations
            sizes = {item["sha256"]: item["bytes"] for item in manifest["members"]}
            for row in records["records"]:
                for ref in row["source_refs"]:
                    sizes[ref["sha256"]] = ref["bytes"]
            def evidence(ref):
                size = ref["bytes"] if ref.get("bytes") is not None else sizes.get(ref["sha256"])
                need(size is not None, "SHARED_POOL_ORIGINAL_USE_SIZE_OR_RETAINED_REF_REQUIRED")
                return read_attachment({"sha256": ref["sha256"], "bytes": size})
            for row in records["records"]:
                if row["source_schema_version"] in (PRICE_FACT, SERVICE_USE):
                    validate_original_scope_annotations(row=row, mode=manifest["mode_id"], original_hashes=_hashes(row["data"]),
                        review_documents=(canonical(reviews),), read_evidence=evidence)
        self.custody.replay()
        return {"rule_version": STATIC_RULE, "status": "incomplete", "known_missing": sorted(set(missing)),
                "limits": ["Known LCC schemas use original contract validation; other schemas remain domain-unqualified. Transport never admits scientific Use or approves every wrapper field."]}

    def close(self):
        if not self.closed:
            try:
                self.resources.close()
            finally:
                self.closed = True


def bind_shared_evidence_pool(service, profile, *, native_ports=None, early_lifetime=None, canonical_material=None, user_material=None):
    """Absent old profile preserves history; selected failure never falls back."""
    selected = profile.get("shared_evidence_pool")
    service._shared_evidence_pool_selected = "shared_evidence_pool" in profile
    service._shared_evidence_pool = None
    service._shared_evidence_pool_error = None
    if not service._shared_evidence_pool_selected:
        return
    if early_lifetime is not None and early_lifetime.error is not None:
        service._shared_evidence_pool_error = early_lifetime.error
        return
    try:
        service._shared_evidence_pool = SharedPoolLifetime(service=service, profile_binding=selected, native_ports=native_ports,
                                                        early_lifetime=early_lifetime, canonical_material=canonical_material,user_material=user_material)
    except (ValueError, OSError, RuntimeError, KeyError, ImportError, TypeError) as error:
        # Independent legacy qualified domains remain available. The affected
        # explicit import/preparation reports this error instead of falling back.
        service._shared_evidence_pool_error = str(error)


from .original_custody import borrow_original_source_custody, selected_original_cost_custody
