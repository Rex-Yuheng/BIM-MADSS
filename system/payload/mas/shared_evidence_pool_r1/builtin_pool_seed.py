"""Explicit installation data import through the original shared-pool writer."""
from contextlib import ExitStack
import importlib
from pathlib import Path

from .canonical_installer_bootstrap_r1 import _InstallerNative
from .batch_contract import canonical, document, need, sha
from .builtin_scaffold_data import prepare_dataset
from .owner_lifetime import _object
from .shared_pool import PoolReader, PoolWriter


def seed_builtin_reference_data(pool_receipt, *, data_root, runtime_root,
                                source_check, read_builtin_reference_data):
    """Resume the same dataset import; never run from a reader or constructor."""
    need(source_check() is not False, 'BUILTIN_DATA_INSTALLATION_SOURCE_REFUSED')
    selected = read_builtin_reference_data()
    reference, raw = selected['data_ref'], selected['raw']
    need(type(raw) is bytes and len(raw) == reference['bytes'],
         'BUILTIN_DATA_SELECTED_BYTES_CHANGED')
    need(sha(raw) == reference['sha256'], 'BUILTIN_DATA_SELECTED_HASH_CHANGED')
    runtime = Path(runtime_root).resolve()
    native = importlib.import_module('portable_transfer_native_r1')
    core = importlib.import_module('standalone_core')
    need(Path(native.__file__).resolve() == runtime / 'mas/portable_transfer_native_r1.py'
         and Path(core.__file__).resolve() == runtime / 'standalone_r1/standalone_core.py',
         'BUILTIN_DATA_ORIGINAL_NATIVE_LOCK_CODE_REQUIRED')
    from material_pipeline_r1.resources import SharedResourceBroker, ResourceLimits
    broker = SharedResourceBroker(ResourceLimits())
    try:
        with ExitStack() as owned:
            with broker.file_lease():
                parent = native.HeldDirectory(Path(data_root))
                try:
                    parent_object = _object(parent.native_identity)
                finally:
                    parent.close()
            effect = dict(schema_version='mas-original-empty-shared-evidence-bootstrap/1.0',
                installation_id=pool_receipt['installation_id'], operation_id=pool_receipt['operation_id'],
                config=pool_receipt['config'], parent_native_object=parent_object)
            def replay():
                need(source_check() is not False, 'BUILTIN_DATA_INSTALLATION_SOURCE_REFUSED')
            custody = _InstallerNative(effect=effect, native=native, lock_type=core.LifetimeLock,
                broker=broker, replay_original=replay, create=False)
            owned.callback(custody.close)
            custody.bind_database(create=False)
            owned.enter_context(broker.file_lease())
            # Original storage namespace is carried by the prepared package;
            # it is not a project setting or a user-selectable workflow.
            reader = PoolReader(effect['config'], mode_id='material_mode')
            owned.callback(reader.close)
            creator = reader.recover_installer_bootstrap(effect['operation_id'])
            need(creator == pool_receipt['creator'] and creator['effect_sha256'] == sha(canonical(effect))
                 and creator['config_sha256'] == sha(canonical(effect['config']))
                 and creator['native'] == pool_receipt['native'] == custody.binding(),
                 'BUILTIN_DATA_ORIGINAL_POOL_CREATOR_CHANGED')
            request_id = 'installation-builtin:' + reference['sha256']
            receipt = reader.recover_import(request_id)
            if receipt is None:
                if selected.get('data_kind') == 'builtin_service_package':
                    from .internal_removal_package_r1 import prepare
                    package = prepare(raw)
                else:
                    package = prepare_dataset(raw, expected_sha256=reference['sha256'])
                def authorize(operation, pool_id):
                    need(pool_id == effect['config']['pool_id'] and operation in {
                        'open_shared_evidence_importer', 'import_shared_evidence',
                        'commit_shared_evidence_import', 'close_shared_evidence_importer'},
                        'BUILTIN_DATA_EXACT_ORIGINAL_IMPORT_OPERATION_REQUIRED')
                    custody.replay()
                owned.enter_context(broker.file_lease())
                writer = broker.writer_call(PoolWriter, effect['config'], shared_broker=broker,
                                             authorize=authorize, create=False)
                owned.callback(broker.writer_call, writer.close)
                receipt = broker.writer_call(writer.import_package, request_id, package)
            actual = reader.recover_import(request_id)
            need(actual == receipt and receipt['pool_id'] == effect['config']['pool_id']
                 and receipt['archive_sha256'] == sha(raw),
                 'BUILTIN_DATA_ORIGINAL_IMPORT_READBACK_CHANGED')
            custody.replay()
            return dict(schema_version='mas-installed-builtin-reference-data-receipt/1.0',
                        data_ref=dict(reference), pool_id=effect['config']['pool_id'],
                        import_receipt=receipt, scientific_calculation_executed=False)
    finally:
        broker.close()


def seed_selected_builtin_reference_data(pool_receipt, *, data_root, runtime_root,
                                         source_check, read_builtin_reference_data):
    """Same original writer; each immutable dataset has its own recoverable import."""
    common = dict(data_root=data_root, runtime_root=runtime_root, source_check=source_check)
    scaffold = seed_builtin_reference_data(pool_receipt, **common,
        read_builtin_reference_data=read_builtin_reference_data)
    service = read_builtin_reference_data('builtin_service_package')
    if service is None:
        return scaffold
    imported = seed_builtin_reference_data(pool_receipt, **common,
        read_builtin_reference_data=lambda: service)
    return {**scaffold, 'additional_import_receipts': [imported]}
