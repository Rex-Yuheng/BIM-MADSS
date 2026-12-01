"""Canonical entry on the original installer/native custody and sole PoolWriter."""
from contextlib import ExitStack
from pathlib import Path

from .batch_contract import canonical, document, need, sha
from .installer_bootstrap import _InstallerNative, _exact
from .shared_pool import PoolWriter
from .canonical_material_collection_r1 import parse_canonical_source, original_storage_reader
from .original_source_authority_r1 import OriginalInstallerCanonicalSourceAuthority
from .standalone_material_codec_r7 import validate_static
from .material_static_reader_r1 import read_field


def bootstrap_from_original_installer(engine, *, effect_ref, broker, action):
    need(action in ("create_new", "recover_read_only", "resume"), "CANONICAL_POOL_EXPLICIT_ACTION_REQUIRED")
    engine._stable_require_original_lock()
    profile = engine._STABLE["documents"]["write_profile"]
    need(profile.get("canonical_shared_evidence_pool_bootstrap_ref") == effect_ref,
         "CANONICAL_POOL_NOT_SELECTED_BY_ORIGINAL_INSTALLER")
    def exact(ref):
        return engine.exact(Path(ref["path"]), ref["bytes"], ref["sha256"])
    effect = document(_exact(exact, effect_ref))
    need(effect.get("schema_version") == "mas-original-canonical-shared-evidence-bootstrap/1.0"
         and effect["operation_id"] == engine._STABLE["descriptor"]["operation_id"],
         "CANONICAL_POOL_ORIGINAL_EFFECT_SCOPE_CHANGED")
    native_raw = _exact(exact, effect["native_source_ref"])
    native = engine._whole_module(native_raw, effect["native_source_ref"]["path"], "_original_canonical_installer_native")
    with ExitStack() as retained:
        snapshots = {}
        def held_read(ref):
            key = (ref["path"], ref["bytes"], ref["sha256"])
            if key not in snapshots:
                retained.enter_context(broker.file_lease())
                retained.enter_context(broker.raw_bytes(ref["bytes"]))
                held = native.HeldFile(Path(ref["path"]), {"bytes": ref["bytes"], "sha256": ref["sha256"]}, create=False)
                retained.callback(held.close)
                snapshots[key] = (held, held.read_metadata(ref["bytes"]))
            snapshots[key][0].replay(hash_bytes=False)
            return snapshots[key][1]
        def read_package_once(ref):
            # Package bytes become immutable prepared import input. Their
            # native read handle need not outlive parsing/qualification.
            with ExitStack() as package_read:
                package_read.enter_context(broker.file_lease())
                held = native.HeldFile(Path(ref["path"]), {"bytes": ref["bytes"], "sha256": ref["sha256"]}, create=False)
                package_read.callback(held.close)
                raw = held.read_metadata(ref["bytes"])
                held.replay(hash_bytes=False)
                return raw
        def replay():
            engine._stable_require_original_lock()
            for held, _ in snapshots.values():
                held.replay(hash_bytes=False)
        aliases = {row["logical_ref"]["relative_path"]: row for row in effect["authority_sources"]}
        need(len(aliases) == len(effect["authority_sources"]), "CANONICAL_POOL_DUPLICATE_SOURCE_ALIAS")
        def read_selected(ref):
            row = aliases.get(ref["relative_path"])
            need(row is not None and row["logical_ref"] == ref, "CANONICAL_POOL_EXACT_AUTHORITY_SOURCE_NOT_SELECTED")
            origin = row["origin_ref"]
            need((origin["bytes"], origin["sha256"]) == (ref["bytes"], ref["sha256"]),
                 "CANONICAL_POOL_AUTHORITY_SOURCE_ALIAS_CHANGED")
            return held_read(origin)
        current = OriginalInstallerCanonicalSourceAuthority(engine=engine,
            selection=profile["canonical_source_authority"], read_selected=read_selected, replay_selected=replay)
        material = current.bind_input()
        need(held_read(effect_ref) == canonical(effect) or document(held_read(effect_ref)) == effect,
             "CANONICAL_POOL_EFFECT_CHANGED")
        packages = []
        if action != "recover_read_only":
            for command in effect["commands"]:
                retained.enter_context(broker.raw_bytes(command["package_ref"]["bytes"]))
                raw = _exact(read_package_once, command["package_ref"])
                package = parse_canonical_source(raw, validate_static=validate_static,
                    canonical_material=material)
                packages.append((command["request_id"], sha(canonical(command)), package))
        custody = _InstallerNative(effect=effect, native=native, lock_type=engine._whole_lifetime_lock,
            broker=broker, replay_original=replay, create=action == "create_new")
        retained.callback(custody.close)
        def authorize(operation, pool_id):
            need(pool_id == effect["config"]["pool_id"], "CANONICAL_POOL_SELECTED_ID_CHANGED")
            custody.replay()
            current.replay_current()
            if operation == "initialize_original_native_created_empty_schema":
                need(custody.database_created and custody.database.stat().st_size == 0,
                     "CANONICAL_POOL_ORIGINAL_NATIVE_EMPTY_FILE_REQUIRED")
        custody.bind_database(create=action == "create_new")
        creator = None
        if action != "create_new":
            retained.enter_context(broker.file_lease())
            reader = original_storage_reader(effect["config"])
            retained.callback(reader.close)
            creator = reader.recover_installer_bootstrap(effect["operation_id"])
            need(creator is not None and creator["effect_sha256"] == sha(canonical(effect))
                 and creator["config_sha256"] == sha(canonical(effect["config"]))
                 and creator["native"] == custody.binding(), "CANONICAL_POOL_CREATOR_OR_NATIVE_BINDING_CHANGED")
            if action == "recover_read_only":
                return {"status": "original_pool_recovered_read_only", "creator": creator,
                    "import_receipts": [reader.recover_import(c["request_id"]) for c in effect["commands"]],
                    "native": custody.binding(), "project_Store_opened": False, "scientific_admission_created": False}
        retained.enter_context(broker.file_lease())
        writer = broker.writer_call(PoolWriter, effect["config"], shared_broker=broker, authorize=authorize,
                                    create=action == "create_new", native_created_empty=action == "create_new")
        retained.callback(broker.writer_call, writer.close)
        if creator is None:
            creator = broker.writer_call(writer.record_installer_bootstrap, operation_id=effect["operation_id"],
                effect_sha256=sha(canonical(effect)), config_sha256=sha(canonical(effect["config"])), native_binding=custody.binding())
        receipts = [broker.writer_call(writer.import_package, request_id, package,
            original_request_sha256=request_sha) for request_id, request_sha, package in packages]
        retained.enter_context(broker.file_lease())
        reader = original_storage_reader(effect["config"])
        retained.callback(reader.close)
        for (_, _, package), receipt in zip(packages, receipts):
            need(len(package.records) == len(receipt["record_refs"]), "CANONICAL_POOL_IMPORT_RECEIPT_COVERAGE_CHANGED")
            for record, reference in zip(package.records, receipt["record_refs"]):
                loaded = reader.get_record(reference, rule_version=material.validation_rule)
                need(loaded["raw"] == record.raw and loaded["validation_ref"]["sha256"] == sha(package.validation_raw if record.validation_raw is None else record.validation_raw)
                     and reader.get_validity(reference)["status"] == "active",
                     "CANONICAL_POOL_EXACT_ORIGINAL_READBACK_CHANGED")
        replay()
        return {"status": "canonical_original_pool_imports_committed", "creator": creator,
            "import_receipts": receipts, "native": custody.binding(), "config": effect["config"],
            "resource_snapshot": broker.snapshot(), "authority_native_files_retained": len(snapshots),
            "project_Store_opened": False, "scientific_admission_created": False}


def empty_pool_id(installation_id,request_id):
    """Stable new installation metadata identity; never an imported business ID."""
    import uuid
    need(type(installation_id) is str and installation_id and type(request_id) is str and request_id,
         'EMPTY_POOL_EXACT_INSTALLATION_REQUEST_REQUIRED')
    return 'mas-shared-evidence-pool:'+str(uuid.uuid5(uuid.NAMESPACE_URL,canonical({'installation_id':installation_id,'request_id':request_id}).decode('utf-8')))


def initialize_empty_original_pool(effect,*,source_check,native,lock_type,broker,action,record_native=None,native_receipt=None):
    """Original initializer only; callback durably records/readbacks pre-SQL custody.

    No data import or project Store opens. Resume needs the exact original native
    observation, then accepts only the original empty schema or creator receipt.
    """
    need(action in ('create_new','recover_read_only','resume'),'EMPTY_POOL_EXPLICIT_ACTION_REQUIRED')
    need(type(effect) is dict and set(effect)=={'schema_version','installation_id','operation_id','config','parent_native_object'}
         and effect['schema_version']=='mas-original-empty-shared-evidence-bootstrap/1.0','EMPTY_POOL_EXACT_INITIALIZER_EFFECT_REQUIRED')
    need(effect['config']['pool_id']==empty_pool_id(effect['installation_id'],effect['operation_id']),'EMPTY_POOL_NEW_INSTALLATION_SCOPED_ID_REQUIRED')
    need(callable(source_check),'EMPTY_POOL_ORIGINAL_QUALIFIED_SOURCE_CHECK_REQUIRED')
    need(action!='create_new' or callable(record_native),'EMPTY_POOL_ORIGINAL_NATIVE_RECORDER_REQUIRED')
    need(action!='resume' or type(native_receipt) is dict,'EMPTY_POOL_PRE_SQL_NATIVE_RECEIPT_REQUIRED')
    def replay():need(source_check() is not False,'EMPTY_POOL_ORIGINAL_QUALIFIED_SOURCE_REFUSED')
    replay();effect_hash=sha(canonical(effect));config_hash=sha(canonical(effect['config']))
    from .shared_pool import PoolReader,_DDL,DB_SCHEMA
    with ExitStack() as owned:
        custody=_InstallerNative(effect=effect,native=native,lock_type=lock_type,broker=broker,replay_original=replay,create=action=='create_new')
        owned.callback(custody.close);custody.bind_database(create=action=='create_new')
        observation=dict(schema_version='mas-original-empty-pool-native-observation/1.0',installation_id=effect['installation_id'],
            operation_id=effect['operation_id'],effect_sha256=effect_hash,config_sha256=config_hash,native=custody.binding(),database_bytes_before_sql=0)
        if action=='create_new':
            need(custody.database.stat().st_size==0,'EMPTY_POOL_ORIGINAL_NATIVE_EMPTY_FILE_REQUIRED')
            need(record_native(observation['native'])==observation,'EMPTY_POOL_DURABLE_NATIVE_OBSERVATION_READBACK_CHANGED')
        elif action=='resume':need(native_receipt==observation,'EMPTY_POOL_ORIGINAL_NATIVE_OBSERVATION_CHANGED')
        def authorize(operation,pool_id):
            need(pool_id==effect['config']['pool_id'],'EMPTY_POOL_INSTALLATION_ID_CHANGED');custody.replay()
            if operation=='initialize_original_native_created_empty_schema':
                need(action in ('create_new','resume') and custody.database.stat().st_size==0,'EMPTY_POOL_ORIGINAL_NATIVE_EMPTY_FILE_REQUIRED')
        creator=None;zero=custody.database.stat().st_size==0
        if not zero:
            with broker.file_lease():
                reader=PoolReader.metadata(effect['config'])
                try:
                    creator=reader.recover_installer_bootstrap(effect['operation_id'])
                    if creator is None and action=='resume':
                        import re
                        expected={re.match(r'CREATE TABLE ([a-z_]+)',stmt.strip())[1]:stmt.strip() for stmt in _DDL.split(';') if stmt.strip()}
                        actual=dict(reader.db.execute("SELECT name,sql FROM sqlite_master WHERE type='table' AND name!='sqlite_sequence'"))
                        need(actual==expected and reader.db.execute("SELECT 1 FROM sqlite_master WHERE type IN ('view','trigger') OR type='index' AND sql IS NOT NULL").fetchone() is None,
                             'EMPTY_POOL_RESUME_ORIGINAL_SCHEMA_REQUIRED')
                        need(dict(reader.db.execute('SELECT key,value FROM metadata'))=={'schema_version':DB_SCHEMA.encode(),'pool_id':effect['config']['pool_id'].encode()},
                             'EMPTY_POOL_RESUME_ORIGINAL_METADATA_REQUIRED')
                        need(all(reader.db.execute('SELECT 1 FROM '+name+' LIMIT 1').fetchone() is None for name in expected if name!='metadata'),
                             'EMPTY_POOL_RESUME_UNPOPULATED_SCHEMA_REQUIRED')
                finally:reader.close()
        if creator is None:
            need(action!='recover_read_only','EMPTY_POOL_ORIGINAL_CREATOR_RECEIPT_UNAVAILABLE')
            owned.enter_context(broker.file_lease())
            writer=broker.writer_call(PoolWriter,effect['config'],shared_broker=broker,authorize=authorize,create=zero,native_created_empty=zero)
            owned.callback(broker.writer_call,writer.close)
            creator=broker.writer_call(writer.record_installer_bootstrap,operation_id=effect['operation_id'],effect_sha256=effect_hash,
                config_sha256=config_hash,native_binding=custody.binding())
            wrote=True
        else:wrote=False
        owned.enter_context(broker.file_lease());reader=PoolReader.metadata(effect['config']);owned.callback(reader.close)
        actual=reader.recover_installer_bootstrap(effect['operation_id'])
        need(actual is not None and actual['effect_sha256']==effect_hash and actual['config_sha256']==config_hash and actual['native']==custody.binding(),
             'EMPTY_POOL_ORIGINAL_CREATOR_RECEIPT_CHANGED')
        count=reader.db.execute('SELECT count(*) FROM records').fetchone()[0]
        need(not wrote or count==0,'EMPTY_POOL_CREATION_CONTAINED_IMPORTED_RECORDS');custody.replay()
        return dict(status='CREATED_EMPTY' if wrote else 'RECOVERED_ORIGINAL_POOL_READ_ONLY',installation_id=effect['installation_id'],
            operation_id=effect['operation_id'],creator=actual,config=effect['config'],native=custody.binding(),import_receipts=[],imported_records=0,
            current_records=count,project_Store_opened=False,scientific_admission_created=False,read_only_recovery=not wrote,
            resumed_original_creation=action=='resume' and wrote)


def production_pool_initializer(*,runtime_root=None):
    """Original standalone dispatch adapter; modules remain selected Code.

    runtime_root is supplied by the checked installation dispatcher, never an
    upload. The actual Source guard runs before module use and native effects.
    """
    def initialize_pool(*,installation_id,request_id,data_root,source_check,record_native,resume_native=None,existing_receipt=None):
        import importlib
        from .owner_lifetime import _object
        from material_pipeline_r1.resources import SharedResourceBroker,ResourceLimits
        need(source_check() is not False,'EMPTY_POOL_ORIGINAL_QUALIFIED_SOURCE_REFUSED')
        runtime=Path(__file__).resolve().parents[2] if runtime_root is None else Path(runtime_root).resolve()
        native=importlib.import_module('portable_transfer_native_r1');core=importlib.import_module('standalone_core')
        need(Path(native.__file__).resolve()==runtime/'mas/portable_transfer_native_r1.py'
            and Path(core.__file__).resolve()==runtime/'standalone_r1/standalone_core.py','EMPTY_POOL_ORIGINAL_NATIVE_LOCK_CODE_REQUIRED')
        root=Path(data_root);broker=SharedResourceBroker(ResourceLimits())
        try:
            with broker.file_lease():
                parent=native.HeldDirectory(root)
                try:parent_object=_object(parent.native_identity)
                finally:parent.close()
            effect=dict(schema_version='mas-original-empty-shared-evidence-bootstrap/1.0',installation_id=installation_id,
                operation_id=request_id,config=dict(schema_version='mas-shared-evidence-pool-config/1.0',pool_id=empty_pool_id(installation_id,request_id),
                    data_root=str(root/'reference_pool'),database_name='shared.sqlite'),parent_native_object=parent_object)
            def record(binding):
                observation=dict(schema_version='mas-original-empty-pool-native-observation/1.0',installation_id=installation_id,
                    operation_id=request_id,effect_sha256=sha(canonical(effect)),config_sha256=sha(canonical(effect['config'])),native=binding,database_bytes_before_sql=0)
                return record_native(observation)
            need(not (root/'reference_pool').exists() or resume_native is not None or existing_receipt is not None,
                 'EMPTY_POOL_ORIGINAL_NATIVE_OBSERVATION_UNAVAILABLE')
            result=initialize_empty_original_pool(effect,source_check=source_check,native=native,lock_type=core.LifetimeLock,broker=broker,
                action='recover_read_only' if existing_receipt is not None else 'create_new' if resume_native is None else 'resume',
                record_native=record,native_receipt=resume_native)
            if existing_receipt is not None:
                need(type(existing_receipt) is dict and existing_receipt.get('status') in ('CREATED_EMPTY','RECOVERED_ORIGINAL_POOL_READ_ONLY')
                     and all(result[k]==existing_receipt.get(k) for k in ('creator','config','native','installation_id','operation_id')),
                     'EMPTY_POOL_COMPLETED_RECEIPT_CURRENT_READBACK_CHANGED')
                return existing_receipt
            return result
        finally:broker.close()
    return initialize_pool
