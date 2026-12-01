"""Explicit first-run actions composed from the original installed writers.

This entry does not start services, import materials or execute an assessment.
The public installer supplies held lifecycle ports; commands contain no paths.
"""
import importlib
import os
from contextlib import contextmanager
from pathlib import Path


def _retire_existing_runtime_locked(ports, core, lifecycle_module, runtime_root, data_root, runtime_state, lock, *,
                                    lifecycle_config=None, verify_store=True):
    """Existing lifecycle retirement only; no original Store construction."""
    initializer, config, record = ports['module'], ports['profile'], ports['installation_record']
    ports['source_check']()
    admission = initializer.bind_runtime_profile(config, installation_record=record,
        layout=ports['layout'], read_exact=ports['read_exact'], source_check=ports['source_check'])
    try:
        project = admission.original_project_scope
        if lifecycle_config is None:
            lifecycle_config = {**config, '_installation_id': record['installation_id']}
        lifecycle_config['original_store'] = {
            'relative_path': admission.database_path.relative_to(data_root).as_posix(),
            'project_id': project['project_id'], 'scope': project['scope'],
            'device': project['store']['device'], 'inode': project['store']['inode']}
        lifecycle_config['_store_continuity'] = admission.store_continuity
        lifecycle_config['_sqlite_state'] = admission.sqlite_state
        lifecycle = lifecycle_module.OwnerLifecycle(root=runtime_state, workspace=data_root,
            config=lifecycle_config, process_absent=core.WindowsInventory().process_absent)
        try:
            state = lifecycle.ensure_restart_safe(lifetime_lock=lock, runtime_root=runtime_root,
                                                  verify_store=verify_store)
        except core.Refused as error:
            if str(error) not in ('ORIGINAL_STORE_CHANGED_AFTER_NORMAL_CLOSE', 'PROJECT_OPERATION_CLOSE_PENDING'):
                raise
            pending = initializer.read_pending_lifecycle(data_root, continuity=admission.store_continuity,
                                                          sqlite_state=admission.sqlite_state)
            acceptable = ('create_new_project', 'select_existing_project') if admission.sqlite_state else ('create_new_project',)
            if pending is None or pending['status'] != 'COMPLETED' or pending['command']['action'] not in acceptable:
                raise
            command, receipt_ref = pending['command'], pending['terminal_receipt_ref']
            if admission.sqlite_state:
                initializer.need(initializer._save_project(data_root, admission.project, sqlite_state=True)
                                 == receipt_ref, 'PROJECT_OPERATION_RECEIPT_EXPORT_CHANGED')
            lifecycle.prepare_completed_project_recovery(command, receipt_ref)
            from env_candidate_owner_runner_r2.fixed_runtime import select_backend
            loader, _, _ = select_backend()
            original_store_class = loader.load_public_export('mas_installed_product.backend.application', 'Store')
            recovered = initializer.recover_existing({'schema_version': command['schema_version'],
                'action': 'recover_existing', 'request_id': command['request_id']},
                installation_id=record['installation_id'], data_root=data_root,
                work_root=data_root / 'work', original_store_class=original_store_class,
                source_check=ports['source_check'], continuity=admission.store_continuity,
                sqlite_state=admission.sqlite_state)
            try:
                creation = command.get('project_creation_request_id', command['request_id'])
                observed = recovered['owner'].read_local_project_creation(creation)
                initializer.need(observed == initializer._exact(receipt_ref, data_root),
                                 'PROJECT_OPERATION_ORIGINAL_STORE_READBACK_CHANGED')
                ports['source_check']()
            finally:
                initializer._close_owner(recovered['owner'])
            lifecycle.complete_project_operation(command, receipt_ref)
            state = lifecycle.ensure_restart_safe(lifetime_lock=lock, runtime_root=runtime_root)
        ports['source_check']()
        unresolved = [row['attempt_id'] for row in state['attempts'] if row['actual_constructor_calls'] is None]
        return {'status': 'original_runtime_retirement_checked', 'known_observed_constructor_total': state['observed_total'],
            'exact_constructor_total': None if unresolved else state['observed_total'],
            'unresolved_constructor_attempt_ids': unresolved, 'Store_constructor_called': False,
            'services_started': False, 'normal_close_inferred': False}
    finally:
        admission.close()


def prepare_existing_runtime_restart(*, lifecycle_ports):
    """Original public actor retires absent attempts before forking Start.

    A live original lifetime is left to the unchanged join/control route. This
    phase never calls initializer.recover_existing or opens an original Store.
    """
    ports = lifecycle_ports
    initializer, config, record = ports['module'], ports['profile'], ports['installation_record']
    _, _, profile = initializer.read_lifecycle_profile(config, installation_record=record,
        read_exact=ports['read_exact'], source_check=ports['source_check'])
    initializer.need('recover_existing' in profile['actions'], 'INSTALLATION_LIFECYCLE_ACTION_NOT_ADMITTED')
    runtime_root = Path(initializer.__file__).resolve().parents[1]
    core = importlib.import_module('standalone_core')
    lifecycle_module = importlib.import_module('owner_lifecycle')
    for module, filename in ((core, 'standalone_core.py'), (lifecycle_module, 'owner_lifecycle.py')):
        initializer.need(Path(module.__file__).resolve() == runtime_root / 'standalone_r1' / filename,
                         'INSTALLATION_LIFECYCLE_ORIGINAL_MODULE_ORIGIN_CHANGED')
    data_root = core.no_reparse(ports['layout']['data_root'])
    work_root = core.no_reparse(ports['layout']['work_root'])
    core.need(work_root == data_root / 'work', 'INSTALLATION_SELECTED_WORK_ROOT_REQUIRED')
    runtime_state = work_root / 'runtime'
    core.need((data_root / 'installation/initialized.json').is_file() and runtime_state.is_dir(),
              'EXISTING_RUNTIME_STATE_REQUIRED_NO_INITIALIZATION_FALLBACK')
    ports['source_check']()
    lock = core.LifetimeLock(runtime_state)
    try:
        if not lock.acquire():
            return {'status': 'existing_original_lifetime_active', 'retirement_executed': False,
                'Store_constructor_called': False, 'services_started': False, 'normal_close_inferred': False}
        sqlite_state = initializer.runtime_state.selected(record)
        pending = initializer.read_pending_lifecycle(data_root, continuity=initializer.installed_store_continuity(ports),
                                                      sqlite_state=sqlite_state)
        recover_project_commit = (pending is not None and pending['status'] == 'COMPLETED'
                                  and (sqlite_state or pending['command']['action'] == 'create_new_project'))
        return _retire_existing_runtime_locked(ports, core, lifecycle_module, runtime_root, data_root, runtime_state,
                                               lock, verify_store=recover_project_commit)
    finally:
        initializer._close_owner(lock)


def execute_lifecycle_command(command, *, lifecycle_ports, expected_current_project_id=None):
    if type(command) is dict and command.get('action') == 'closed_store_backup':
        return execute_closed_store_backup(command, lifecycle_ports=lifecycle_ports)
    ports = lifecycle_ports
    initializer = ports['module']
    source_check = ports['source_check']
    config = ports['profile']
    record = ports['installation_record']
    sqlite_state = initializer.runtime_state.selected(record)
    profile_ref, _, profile = initializer.read_lifecycle_profile(config,
        installation_record=record, read_exact=ports['read_exact'], source_check=source_check)
    action = command.get('action') if type(command) is dict else None
    initializer.need(action in profile['actions'], 'INSTALLATION_LIFECYCLE_ACTION_NOT_ADMITTED')
    initializer._command(command, action)
    from normal_entry_pool_bridge_r1 import selected_installation_catalogue_ref
    if action not in ('recover_existing', 'select_existing_project', 'initialize_library_pool'):
        initializer.need(command['catalogue_ref'] == selected_installation_catalogue_ref(),
                         'INSTALLED_SELECTED_CATALOGUE_REQUIRED')
    runtime_root = Path(initializer.__file__).resolve().parents[1]
    core = importlib.import_module('standalone_core')
    lifecycle_module = importlib.import_module('owner_lifecycle')
    for module, filename in ((core, 'standalone_core.py'), (lifecycle_module, 'owner_lifecycle.py')):
        initializer.need(Path(module.__file__).resolve() == runtime_root / 'standalone_r1' / filename,
                         'INSTALLATION_LIFECYCLE_ORIGINAL_MODULE_ORIGIN_CHANGED')
    layout = ports['layout']
    data_root = core.no_reparse(layout['data_root'])
    work_root = core.no_reparse(layout['work_root'])
    core.need(work_root == data_root / 'work', 'INSTALLATION_SELECTED_WORK_ROOT_REQUIRED')
    runtime_state = work_root / 'runtime'
    if action not in ('initialize_new_installation', 'initialize_library_pool'):
        core.need(runtime_state.is_dir(), 'EXISTING_RUNTIME_STATE_REQUIRED_NO_INITIALIZATION_FALLBACK')
    source_check()
    lock = core.LifetimeLock(runtime_state)
    core.need(lock.acquire(), 'INSTALLATION_LIFECYCLE_REQUIRES_ORIGINAL_SUPERVISOR_QUIESCENCE')
    try:
        source_check()
        if expected_current_project_id is not None and not sqlite_state:
            initializer.need(action == 'create_new_project' and type(expected_current_project_id) is str,
                             'INSTALLATION_EXPECTED_CURRENT_PROJECT_REQUIRED')
            selector = initializer._read(data_root / 'installation' / 'active-project.json')
            current = initializer._exact(selector['project_creation_receipt_ref'], data_root)
            initializer.need(selector['installation_id'] == record['installation_id'] and
                current['local_project_scope']['project_id'] == expected_current_project_id,
                'INSTALLATION_CURRENT_PROJECT_CHANGED_BEFORE_CREATION')
        if action == 'initialize_library_pool':
            from shared_evidence_pool_r1.canonical_installer_bootstrap_r1 import production_pool_initializer
            return initializer.initialize_library_pool(command, installation_id=record['installation_id'],
                data_root=data_root, work_root=work_root,
                initialize_pool=production_pool_initializer(runtime_root=runtime_root), source_check=source_check)
        from env_candidate_owner_runner_r2.fixed_runtime import select_backend
        loader, _, _ = select_backend()
        store_class = loader.load_public_export('mas_installed_product.backend.application', 'Store')
        common = dict(installation_id=record['installation_id'], data_root=data_root,
                      work_root=work_root, original_store_class=store_class, source_check=source_check,
                      sqlite_state=sqlite_state)
        lifecycle_config = {**config, '_installation_id': record['installation_id'], '_sqlite_state': sqlite_state}
        if (data_root / 'installation/initialized.json').exists():
            _retire_existing_runtime_locked(ports, core, lifecycle_module, runtime_root, data_root, runtime_state, lock,
                lifecycle_config=lifecycle_config)
        if action == 'initialize_new_installation':
            from shared_evidence_pool_r1.canonical_installer_bootstrap_r1 import production_pool_initializer
            lifecycle = lifecycle_module.OwnerLifecycle(root=runtime_state, workspace=data_root,
                config=lifecycle_config,
                process_absent=core.WindowsInventory().process_absent)
            return initializer.initialize_new_installation(command, **common,
                initialize_pool=production_pool_initializer(runtime_root=runtime_root),
                initialize_runtime_genesis=lifecycle.initialize_runtime_genesis,
                lifecycle_profile_ref=profile_ref)
        project_lifecycle = None
        if action == 'create_new_project' or sqlite_state and action == 'select_existing_project':
            project_lifecycle = lifecycle_module.OwnerLifecycle(root=runtime_state, workspace=data_root,
                config=lifecycle_config, process_absent=core.WindowsInventory().process_absent)
            project_lifecycle.bind_original_lifetime(lock, runtime_root=runtime_root)
            project_lifecycle.begin_project_operation(command)
        recovered = initializer.recover_existing({
            'schema_version': command['schema_version'], 'action': 'recover_existing',
            'request_id': command['request_id']}, **common,
            continuity=lifecycle_config.get('_store_continuity'))
        owner = recovered['owner']
        try:
            if action == 'create_new_project':
                result = initializer.create_new_project(command, original_store=owner, source_check=source_check,
                    sqlite_state=sqlite_state, expected_project_id=expected_current_project_id)
            elif action == 'select_existing_project':
                result = initializer.select_existing_project(command, original_store=owner, source_check=source_check,
                    continuity=lifecycle_config.get('_store_continuity'), sqlite_state=sqlite_state)
            else:
                source_check()
                result = {'status': 'RECOVERED', 'initialization_receipt': recovered['initialization_receipt'],
                          'project': recovered['project'], 'new_installation_created': False,
                          'calculation_executed': False, 'services_started': False}
        finally:
            initializer._close_owner(owner)
        if project_lifecycle is not None:
            source_check()
            project_lifecycle.complete_project_operation(command, result['receipt_ref'])
        return result
    finally:
        # Keep both the operation error and a secondary native close failure.
        initializer._close_owner(lock)


def execute_closed_store_backup(command, *, lifecycle_ports):
    """Run only the backup plan pinned in the original installed profile."""
    from normal_entry_pool_bridge_r1 import installed_lifecycle_ports, load_installed_lifecycle_helper

    ports = installed_lifecycle_ports()
    initializer, config, record = ports['module'], ports['profile'], ports['installation_record']
    initializer.need(os.name == 'nt' and lifecycle_ports == ports
                     and load_installed_lifecycle_helper().execute_closed_store_backup is execute_closed_store_backup,
                     'CLOSED_STORE_BACKUP_QUALIFIED_ORIGINAL_ACTOR_REQUIRED')
    profile_ref, _, profile = initializer.read_lifecycle_profile(config, installation_record=record,
        read_exact=ports['read_exact'], source_check=ports['source_check'])
    initializer.need(initializer.validate_closed_store_backup_capability(profile),
                     'CLOSED_STORE_BACKUP_CAPABILITY_NOT_SELECTED')
    selected_plan = profile['closed_store_backup']['selected_plan_ref']
    return _execute_admitted_closed_store_backup(command, ports=ports, selected_plan=selected_plan, profile_ref=profile_ref)


def _verify_failed_start_close(*, core, lifecycle, record, ledger, state, control):
    """Bind a refused startup to its retained Owner and actual Store close."""
    need = core.need
    need(state['operation'] == 'start_refused' and state['last_error'] == 'CHILD_EXITED_DURING_START:owner'
         and not state['attached'] and set(state['managed_children']) == {'owner'}
         and len(state['stop_observations']) == 1
         and state['schema_version'] == control['schema_version'] == core.SCHEMA
         and state['fixture_only'] is control['fixture_only'] is False
         and state['session_id'] == control['session_id'] and state['supervisor_pid'] == control['pid'],
         'RETIREMENT_FAILED_START_ORIGINAL_SESSION_CHANGED')
    attempt = ledger['attempts'][-1]
    child = state['managed_children']['owner']
    stopped = state['stop_observations'][0]
    created = child['process_creation']
    need(attempt['closed_verified'] is True and attempt['creator_context'] == created['creator_context']
         and created['creator_context']['supervisor_session_id'] == state['session_id']
         and created['creator_pid'] == state['supervisor_pid']
         and child['launcher_pid'] == attempt['launcher_pid']
         and stopped['service'] == 'owner' and stopped['status'] == 'closed_with_error'
         and stopped['pid'] == child['pid'] == created['pid']
         and stopped['exit_code'] == child['exit_code'] == 2 and stopped['forced'] is False
         and stopped['lifecycle_error'] is child['lifecycle_error'] is None
         and stopped['process_creation'] == created
         and created['ownership'] == 'original_creator_retained_Popen_and_streams',
         'RETIREMENT_FAILED_START_OWNER_LIFETIME_CHANGED')
    proof = lifecycle.closed_attempt_evidence(attempt, installation_id=record['installation_id'])
    need(proof['failed_before_handoff'] is True, 'RETIREMENT_FAILED_START_EFFECTS_UNRESOLVED')
    lifecycle.normal_close(proof['events'])
    return {'closed_build': created['selected_build'], 'session_id': state['session_id'],
            'owner_attempt_id': attempt['attempt_id'], 'owner_store_closed': True, 'service_exit_code': 2}


def verify_retirement_close(*, core, lifecycle, standalone, record, ledger, state, control):
    if state.get('operation') == 'start_refused':
        return _verify_failed_start_close(core=core, lifecycle=lifecycle, record=record, ledger=ledger,
                                          state=state, control=control)
    proof = standalone.verify_completed_stop_records(state, control, ledger, installation_id=record['installation_id'])
    core.need(proof['closure_quality'] == 'original_normal_close', 'RETIREMENT_ORIGINAL_NORMAL_CLOSE_REQUIRED')
    return {'closed_build': proof['closed_build'], 'session_id': state['session_id'],
            'owner_attempt_id': ledger['attempts'][-1]['attempt_id'], 'owner_store_closed': True, 'service_exit_code': 0}


def activate_selected_store_successor(command, *, lifecycle_ports):
    """Private Original Owner activation of the exact installed lifecycle selection."""
    from contextlib import ExitStack
    from . import store_continuity
    from normal_entry_pool_bridge_r1 import installed_lifecycle_ports, load_installed_lifecycle_helper

    ports = installed_lifecycle_ports()
    initializer, config, record = ports['module'], ports['profile'], ports['installation_record']
    initializer.need(os.name == 'nt' and ports == lifecycle_ports
                     and load_installed_lifecycle_helper().activate_selected_store_successor
                         is activate_selected_store_successor,
                     'STORE_SUCCESSOR_QUALIFIED_ORIGINAL_ACTOR_REQUIRED')
    _, _, profile = initializer.read_lifecycle_profile(config, installation_record=record,
        read_exact=ports['read_exact'], source_check=ports['source_check'])
    reference = profile.get(store_continuity.SELECTION)
    data = ports['layout']['data_root']
    receipt = store_continuity.select(data, record, reference, require_active=False)
    initializer.need(receipt is not None and command == {
        'schema_version': store_continuity.OPERATION, 'operation_id': receipt['operation_id'],
        'action': store_continuity.activation_action(receipt)}, 'STORE_SUCCESSOR_ACTIVATION_COMMAND_REQUIRED')
    core = importlib.import_module('standalone_core')
    standalone = importlib.import_module('mas_standalone')
    lifecycle = importlib.import_module('owner_lifecycle')
    runtime = Path(initializer.__file__).resolve().parents[1]
    for module in (core, standalone, lifecycle):
        initializer.need(Path(module.__file__).resolve().parent == runtime / 'standalone_r1',
                         'STORE_SUCCESSOR_ORIGINAL_MODULE_ORIGIN_CHANGED')
    state = ports['layout']['state_root']
    standalone.fixed_config()
    retirement = receipt['schema_version'] == store_continuity.RETIREMENT_ACTIVATION
    close = None if retirement else standalone.completed_stop_observation()
    live = Path(receipt['before']['database_path'])
    owner_path = live.with_suffix('.sqlite3.owner')
    with ExitStack() as resources:
        from explicit_source_pool_r1 import _open_read_locked_source
        lock = core.LifetimeLock(state)
        _backup_file_identity(core, lock.path)
        core.need(lock.acquire(), 'STORE_SUCCESSOR_ORIGINAL_LIFETIME_STILL_HELD')
        resources.callback(lock.close)
        _backup_file_identity(core, owner_path)
        writer = resources.enter_context(owner_path.open('r+b'))
        _backup_lock_byte_zero(core, owner_path, writer)

        def verify_close(selected):
            from normal_entry_pool_bridge_r1 import load_installed_recovery_helper
            ports['source_check']()
            pending = initializer.read_pending_lifecycle(data, continuity=initializer.installed_store_continuity(ports),
                                                          sqlite_state=initializer.runtime_state.selected(record))
            core.need(pending is None or pending['status'] == 'COMPLETED',
                      'STORE_SUCCESSOR_PENDING_PROJECT_OPERATION')
            metadata = {}
            for name in ('state.json', 'control.json', 'owner-lifecycle.json'):
                resources.enter_context(_open_read_locked_source(state / name))
                metadata[name] = lifecycle.file_pin(state / name)[1]
            ledger = core.document(metadata['owner-lifecycle.json'])
            saved_state, control = (core.document(metadata[name]) for name in ('state.json', 'control.json'))
            attempt = ledger['attempts'][-1]
            if retirement:
                closed = verify_retirement_close(core=core, lifecycle=lifecycle, standalone=standalone, record=record,
                                                 ledger=ledger, state=saved_state, control=control)
                previous_ref = selected['predecessor_activation_ref']
                previous_commit = core.no_reparse(previous_ref['path']).with_name('committed.json')
                resources.enter_context(_open_read_locked_source(previous_commit))
                marker = core.document(lifecycle.file_pin(previous_commit)[1])
                core.need(marker['activation_ref'] == previous_ref, 'RETIREMENT_ORIGINAL_PREDECESSOR_CLOSE_CHANGED')
                if closed['closed_build'] != marker['compatible_source_origin']:
                    update_operation = record['selected_by_operation_id']
                    update_root = data / 'work/installation-updates' / update_operation
                    update_path = core.no_reparse(update_root / 'committed.json')
                    resources.enter_context(_open_read_locked_source(update_path))
                    update = core.document(lifecycle.file_pin(update_path)[1])
                    publication = update['installation_instance']
                    prior_ref = publication['recoverable_preimage']
                    prior_path = core.no_reparse(prior_ref['path'])
                    core.need(update['status'] == 'COMMITTED_ORIGINAL_PORTABLE_UPDATE'
                              and update['operation_id'] == update_operation and update['installation_id'] == record['installation_id']
                              and publication['record'] == record and prior_path == update_root / 'installation_instance_preimage.bin',
                              'RETIREMENT_ORIGINAL_UPDATE_PREIMAGE_REQUIRED')
                    resources.enter_context(_open_read_locked_source(prior_path))
                    pin, prior_raw = lifecycle.file_pin(prior_path)
                    prior = core.document(prior_raw)
                    core.need(all(pin[key] == prior_ref[key] for key in ('bytes', 'sha256'))
                              and prior['installation_id'] == record['installation_id']
                              and prior['source_origin'] == closed['closed_build'], 'RETIREMENT_ORIGINAL_PREDECESSOR_CLOSE_CHANGED')
            else:
                core.need(close['closure_quality'] == 'original_normal_close'
                          and close['session_id'] == saved_state['session_id'] == control['session_id']
                          and close['current_source'] == record['source_origin'], 'STORE_SUCCESSOR_ORIGINAL_CLOSE_CHANGED')
            core.need(attempt['attempt_id'] == selected['close_attempt_id']
                      and attempt['closed_verified'] is True
                      and attempt['store_snapshot'] == selected['before_snapshot'],
                      'STORE_SUCCESSOR_ORIGINAL_CLOSE_CHANGED')
            original = load_installed_recovery_helper()
            observed = original.generic_restart_metadata(metadata['owner-lifecycle.json'], metadata['state.json'], core=core)
            absence = original.fresh_generic_restart_absence(core, runtime, observed['original_processes'], _lifetime=lock)
            core.need(absence['same_original_lifetime_held'] and absence['current_namespace_safe']
                      and absence['listeners'] == [], 'STORE_SUCCESSOR_ORIGINAL_ABSENCE_REQUIRED')

        def verify_database(selected, path):
            if path == live:
                core.need(lifecycle.physical_snapshot(data, {
                    'relative_path': live.relative_to(data).as_posix(), **selected['after']}) == selected['after_snapshot'],
                    'STORE_SUCCESSOR_PUBLISHED_STORE_SNAPSHOT_CHANGED')
            else:
                pin = lifecycle.file_pin(path, prefix_bytes=16)[0]
                expected = selected['after_snapshot']['store']
                core.need(all(pin[k] == expected[k] for k in ('bytes', 'sha256')),
                          'STORE_SUCCESSOR_STAGED_STORE_BYTES_CHANGED')

        def replace(staged, live, retained):
            with _open_read_locked_source(live) as held:
                _backup_file_identity(core, live, held)
                original_journal = live.with_name(live.name + '-journal')
                if original_journal.exists():
                    _backup_file_identity(core, original_journal,
                        resources.enter_context(_open_read_locked_source(original_journal)))
                core.need(lifecycle.physical_snapshot(data, {
                    'relative_path': live.relative_to(data).as_posix(), **receipt['before']}) == receipt['before_snapshot'],
                    'STORE_SUCCESSOR_ORIGINAL_STORE_BYTES_CHANGED')
            _backup_file_identity(core, owner_path, writer)
            store_continuity.replace_native(staged, live, retained)

        return store_continuity.activate(data, record, reference, lock=lock, writer=writer,
            verify_closed=verify_close, replace=replace, verify_staged=verify_database)


def _execute_admitted_closed_store_backup(command, *, ports, selected_plan, profile_ref, replay_actor=None):
    """Shared mechanics after the installed profile or fixed one-shot actor selects the exact plan."""
    from contextlib import ExitStack
    import re
    from explicit_source_pool_r1 import _open_read_locked_source
    from normal_entry_pool_bridge_r1 import load_installed_recovery_helper

    initializer, config, record = ports['module'], ports['profile'], ports['installation_record']
    initializer.need(type(command) is dict and set(command) == {'schema_version', 'action', 'request_id'}
                     and command['schema_version'] == 'mas-installation-lifecycle-command/1.0'
                     and command['action'] == 'closed_store_backup' and type(command['request_id']) is str
                     and re.fullmatch('[a-f0-9]{32}', command['request_id']), 'CLOSED_STORE_BACKUP_COMMAND_REQUIRED')
    runtime = Path(initializer.__file__).resolve().parents[1]
    core = importlib.import_module('standalone_core')
    lifecycle_module = importlib.import_module('owner_lifecycle')
    standalone = importlib.import_module('mas_standalone')
    for module, filename in ((core, 'standalone_core.py'), (lifecycle_module, 'owner_lifecycle.py'),
                             (standalone, 'mas_standalone.py')):
        initializer.need(Path(module.__file__).resolve() == runtime / 'standalone_r1' / filename,
                         'INSTALLATION_LIFECYCLE_ORIGINAL_MODULE_ORIGIN_CHANGED')
    data = core.no_reparse(ports['layout']['data_root'])
    state = core.no_reparse(ports['layout']['state_root'])
    core.need(core.no_reparse(ports['layout']['app_root']) == runtime and state == data / 'work/runtime',
              'CLOSED_STORE_BACKUP_SELECTED_RUNTIME_ROOT_REQUIRED')

    def replay_source():
        ports['source_check']()
        if replay_actor is not None:
            replay_actor()
        _backup_plan(core, selected_plan, plan_stream, expected=plan)

    with ExitStack() as resources:
        plan_path = _backup_ref_path(core, selected_plan, maximum=65536)
        plan_stream = resources.enter_context(_open_read_locked_source(plan_path))
        plan = _backup_plan(core, selected_plan, plan_stream)
        core.need(type(plan) is dict and set(plan) == {'schema_version', 'command', 'installation_id', 'source_origin',
                    'store_id', 'store_root_identity', 'store_snapshot', 'close_metadata_refs',
                    'business_disposition', 'output_root_identity', 'closed_build'}
                  and plan['schema_version'] == 'mas-original-closed-store-backup-plan/1.0'
                  and plan['command'] == command and plan['installation_id'] == record['installation_id']
                  and plan['source_origin'] == record['source_origin'], 'CLOSED_STORE_BACKUP_SELECTED_PLAN_CHANGED')
        metadata_names = ('state.json', 'control.json', 'owner-lifecycle.json')
        core.need(type(plan['close_metadata_refs']) is dict and set(plan['close_metadata_refs']) == set(metadata_names),
                  'CLOSED_STORE_BACKUP_EXACT_CLOSE_METADATA_REQUIRED')
        for name in metadata_names:
            reference = plan['close_metadata_refs'][name]
            path = _backup_ref_path(core, reference, maximum=32 * 1024 * 1024)
            core.need(path == state / name, 'CLOSED_STORE_BACKUP_CLOSE_METADATA_ORIGIN_CHANGED')
            resources.enter_context(_open_read_locked_source(path))
            core.need(lifecycle_module.file_pin(path)[0] == reference, 'CLOSED_STORE_BACKUP_CLOSE_METADATA_CHANGED')
        disposition = plan['business_disposition']
        core.need(type(disposition) is dict and set(disposition) == {'status', 'checkpoint_ref', 'owner_attempt_id',
                    'startup_operation_id', 'business_handoff_sha256', 'unresolved_operation_count', 'opaque_unknown_group_count'}
                  and disposition['status'] in ('preserved_unknown', 'observed_terminal_stopped')
                  and type(disposition['business_handoff_sha256']) is str
                  and re.fullmatch('[a-f0-9]{64}', disposition['business_handoff_sha256'])
                  and all(type(disposition[key]) is int and disposition[key] >= 0
                          for key in ('unresolved_operation_count', 'opaque_unknown_group_count')),
                  'CLOSED_STORE_BACKUP_BUSINESS_DISPOSITION_REQUIRED')
        checkpoint = _backup_ref_path(core, disposition['checkpoint_ref'])
        core.need(checkpoint.parent == state and re.fullmatch(r'business-handoff\.current\.[a-f0-9]{32}\.json', checkpoint.name),
                  'CLOSED_STORE_BACKUP_ORIGINAL_CHECKPOINT_ORIGIN_CHANGED')
        standalone.fixed_config()
        core.need(standalone.STATE == state and standalone.RUNTIME == runtime,
                  'CLOSED_STORE_BACKUP_ORIGINAL_SUPERVISOR_SCOPE_CHANGED')
        close = standalone.completed_stop_observation()
        core.need(close['stop_completed'] is True and close['closure_quality'] == 'original_normal_close'
                  and close['current_source'] == plan['source_origin'] and close['closed_build'] == plan['closed_build'],
                  'CLOSED_STORE_BACKUP_CURRENT_ORIGINAL_NORMAL_CLOSE_REQUIRED')

        # Acquire in the existing supervisor -> original Store writer order.
        lock = core.LifetimeLock(state)
        _backup_file_identity(core, lock.path)
        core.need(lock.path.stat().st_size > 0 and lock.acquire(), 'CLOSED_STORE_BACKUP_ORIGINAL_LIFETIME_STILL_HELD')
        resources.callback(lock.close)
        admission = initializer.bind_runtime_profile(config, installation_record=record, layout=ports['layout'],
            read_exact=ports['read_exact'], source_check=ports['source_check'])
        resources.callback(admission.close)
        store = admission.initialization['original_store']
        source = core.no_reparse(admission.database_path)
        operation_dir, _ = initializer._existing_intent(admission.initialization, data)
        core.need(store['store_id'] == plan['store_id'] and source.name == 'application.sqlite3'
                  and initializer._root_identity(source.parent) == plan['store_root_identity']
                  and initializer._read(operation_dir / 'store-root.json') == plan['store_root_identity']
                  and initializer._read(operation_dir / 'store-database.json') == store['store'],
                  'CLOSED_STORE_BACKUP_ORIGINAL_STORE_ROOT_OR_IDENTITY_CHANGED')
        writer_lock = core.no_reparse(source.with_suffix('.sqlite3.owner'))
        _backup_file_identity(core, writer_lock)
        writer = resources.enter_context(writer_lock.open('r+b'))
        _backup_lock_byte_zero(core, writer_lock, writer)
        recovery = load_installed_recovery_helper()
        absence = recovery.fresh_generic_restart_absence(core, runtime,
            close['fresh_absence']['declared_original_processes'], _lifetime=lock)
        core.need(absence['same_original_lifetime_held'] is True and absence['current_namespace_safe'] is True
                  and absence['listeners'] == [], 'CLOSED_STORE_BACKUP_FRESH_ORIGINAL_ABSENCE_REQUIRED')
        for name in metadata_names:
            core.need(lifecycle_module.file_pin(state / name)[0] == plan['close_metadata_refs'][name],
                      'CLOSED_STORE_BACKUP_CLOSE_METADATA_CHANGED')

        project = admission.original_project_scope
        lifecycle_config = {**config, '_installation_id': record['installation_id'], 'original_store': {
            'relative_path': source.relative_to(data).as_posix(), 'project_id': project['project_id'],
            'scope': project['scope'], 'device': store['store']['device'], 'inode': store['store']['inode']}}
        lifecycle = lifecycle_module.OwnerLifecycle(root=state, workspace=data, config=lifecycle_config,
            process_absent=core.WindowsInventory().process_absent)
        lifecycle.bind_original_lifetime(lock, runtime_root=runtime)
        ledger = lifecycle._portable_state(persist_close_evidence=False, verify_store=False)
        attempt = ledger['attempts'][-1]
        startup = (attempt.get('ordinary_restart') or {}).get('startup_operation_id') or (
            attempt.get('creator_context') or {}).get('operation_id')
        core.need(type(startup) is str and re.fullmatch('[a-f0-9]{32}', startup)
                  and checkpoint.name == 'business-handoff.current.' + startup + '.json'
                  and startup == disposition['startup_operation_id'] and attempt['attempt_id'] == disposition['owner_attempt_id']
                  and attempt.get('closed_verified') is True and attempt.get('actual_constructor_calls') == 1
                  and not ledger.get('project_operation', {}).get('status') == 'PENDING'
                  and attempt['store_snapshot'] == plan['store_snapshot'] == lifecycle._closed_store_snapshot(ledger),
                  'CLOSED_STORE_BACKUP_SELECTED_ORIGINAL_STORE_CLOSE_CHANGED')
        checkpoint_stream = resources.enter_context(_open_read_locked_source(checkpoint))
        _backup_file_identity(core, checkpoint, checkpoint_stream)
        raw = checkpoint_stream.read(disposition['checkpoint_ref']['bytes'] + 1)
        core.need(len(raw) == disposition['checkpoint_ref']['bytes']
                  and core.digest(raw) == disposition['checkpoint_ref']['sha256'],
                  'CLOSED_STORE_BACKUP_ORIGINAL_CHECKPOINT_CHANGED')
        checkpoint_value = core.document(raw)
        del raw
        session = (attempt.get('ordinary_restart') or {}).get('supervisor_session_id') or (
            attempt.get('creator_context') or {}).get('supervisor_session_id')
        handoff = checkpoint_value['business_handoff']
        core.need(checkpoint_value.get('schema_version') == 'mas-original-owner-business-checkpoint/1.0'
                  and Path(checkpoint_value.get('path', '')) == checkpoint
                  and checkpoint_value.get('startup_operation_id') == startup and type(session) is str
                  and re.fullmatch('[a-f0-9]{32}', session) and checkpoint_value.get('supervisor_session_id') == session
                  and checkpoint_value.get('business_handoff_sha256') == disposition['business_handoff_sha256']
                  and handoff.get('schema_version') == 'mas-original-owner-business-handoff/1.0'
                  and handoff.get('binding') == recovery.business_handoff_binding(lifecycle.config)
                  and handoff['publisher']['owner_pid'] in attempt['process_ids']
                  and handoff.get('read_replay_authorized') is False and handoff.get('business_completion_inferred') is False,
                  'CLOSED_STORE_BACKUP_ORIGINAL_CHECKPOINT_BINDING_CHANGED')
        _backup_business_handoff(core, disposition, handoff)
        del handoff, checkpoint_value
        operation = initializer.read_pending_lifecycle(data, continuity=admission.store_continuity,
                                                        sqlite_state=admission.sqlite_state)
        core.need(operation is None or operation['status'] == 'COMPLETED',
                  'CLOSED_STORE_BACKUP_PENDING_LIFECYCLE_REQUIRES_ORIGINAL_RECOVERY')
        for suffix in ('-wal', '-shm'):
            core.need(not _backup_absolute_path(core, source.with_name(source.name + suffix)).exists(),
                      'CLOSED_STORE_BACKUP_ORIGINAL_RECOVERY_REQUIRED:' + suffix)
        # Native read handles deny writes and replacement independently of the two cooperative locks.
        members = [source]
        journal = _backup_absolute_path(core, source.with_name(source.name + '-journal'))
        if journal.exists():
            members.append(journal)
        for member in members:
            _backup_absolute_path(core, member)
            stream = resources.enter_context(_open_read_locked_source(member))
            _backup_file_identity(core, member, stream)

        def verify_original():
            replay_source()
            admission.replay()
            _backup_file_identity(core, writer_lock, writer)
            _backup_file_identity(core, lock.path, lock.stream)
            _backup_file_identity(core, checkpoint, checkpoint_stream)
            for name in metadata_names:
                core.need(lifecycle_module.file_pin(state / name)[0] == plan['close_metadata_refs'][name],
                          'CLOSED_STORE_BACKUP_CLOSE_METADATA_CHANGED')
            core.need(initializer._root_identity(source.parent) == plan['store_root_identity']
                      and initializer._read(operation_dir / 'store-root.json') == plan['store_root_identity']
                      and initializer._read(operation_dir / 'store-database.json') == store['store']
                      and not any(_backup_absolute_path(core, source.with_name(source.name + suffix)).exists()
                                  for suffix in ('-wal', '-shm'))
                      and lifecycle_module.physical_snapshot(data, lifecycle_config['original_store']) == plan['store_snapshot'],
                      'CLOSED_STORE_BACKUP_ORIGINAL_STORE_CHANGED')

        output = _backup_output_root(core, initializer, plan['output_root_identity'], data, runtime)
        verify_original()
        custody = {'command': command, 'plan_ref': selected_plan, 'installation_id': record['installation_id'],
                   'source_origin': record['source_origin'], 'closed_build': plan['closed_build'], 'lifecycle_profile_ref': profile_ref,
                   'source_store_id': store['store_id'], 'source_store_root_identity': plan['store_root_identity'],
                   'source_snapshot': plan['store_snapshot'], 'close_metadata_refs': plan['close_metadata_refs'],
                   'owner_attempt_id': attempt['attempt_id'],
                   'business_disposition': disposition,
                   'output_root_identity': plan['output_root_identity']}
        return _write_closed_store_backup(core, lifecycle_module, source, output, custody, verify_original)


def _backup_business_handoff(core, disposition, handoff):
    import json
    import hashlib
    # Use the original canonical handoff representation without another full encoded copy.
    encoder = json.JSONEncoder(sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    hasher = hashlib.sha256()
    for fragment in encoder.iterencode(handoff):
        hasher.update(fragment.encode('utf-8'))
    operations = handoff['operations']
    unresolved = sum(row['disposition'] == 'unknown' for row in operations)
    opaque = len(handoff['opaque_unknown_groups'])
    core.need(hasher.hexdigest() == disposition['business_handoff_sha256']
              and unresolved == disposition['unresolved_operation_count']
              and opaque == disposition['opaque_unknown_group_count'], 'CLOSED_STORE_BACKUP_BUSINESS_HANDOFF_CHANGED')
    if disposition['status'] == 'preserved_unknown':
        core.need(unresolved or opaque, 'CLOSED_STORE_BACKUP_BUSINESS_DISPOSITION_CHANGED')
        return
    core.need(not (unresolved or opaque), 'CLOSED_STORE_BACKUP_BUSINESS_DISPOSITION_CHANGED')
    from material_pipeline_integration_r1.owner_activity import _decode
    for row in operations:
        outcome = row['outcome']
        if row['operation'] != 'unified_assessment_analyze' or row['disposition'] != 'settled' or outcome['status'] != 'returned':
            continue
        command = _decode(row['command'])
        if command.get('schema_version') != 'mas-canonical-model-analyze/1.0':
            continue
        status, raw = _decode(outcome['response'])
        result = core.document(raw)
        if (status == 200 and result.get('request_id') == command['request_id']
                and result.get('original_command_sha256') == core.digest(core.canonical(command))
                and result.get('state') == 'COMPLETED' and result.get('analysis_status') == 'STOPPED'
                and result.get('operation_outcome') != 'unknown' and result.get('original_store_persisted') is True):
            return
    raise core.Refused('CLOSED_STORE_BACKUP_ORIGINAL_STOPPED_DISPOSITION_NOT_VERIFIED')


def _backup_ref_path(core, reference, *, maximum=None):
    import re
    core.need(type(reference) is dict and set(reference) == {'path', 'bytes', 'sha256'}
              and type(reference['path']) is str and type(reference['bytes']) is int and reference['bytes'] > 0
              and (maximum is None or reference['bytes'] <= maximum) and type(reference['sha256']) is str
              and re.fullmatch('[a-f0-9]{64}', reference['sha256']), 'CLOSED_STORE_BACKUP_EXACT_REFERENCE_REQUIRED')
    return _backup_absolute_path(core, reference['path'])


def _backup_absolute_path(core, value):
    import ntpath
    path = Path(value)
    core.need(path.is_absolute() and len(path.drive) == 2 and path.drive[1] == ':'
              and all(not ntpath.isreserved(part) and part != '..' for part in path.parts[1:]),
              'CLOSED_STORE_BACKUP_ABSOLUTE_LOCAL_PATH_REQUIRED')
    checked = core.no_reparse(path)
    for ancestor in (checked, *checked.parents):
        try:
            attributes = ancestor.lstat().st_file_attributes
        except FileNotFoundError:
            continue
        core.need(not attributes & 0x400, 'CLOSED_STORE_BACKUP_REPARSE_PATH_REFUSED')
    return checked


def _backup_file_identity(core, path, stream=None):
    import stat
    named = _backup_absolute_path(core, path).stat()
    identity = (named.st_dev, named.st_ino, named.st_nlink)
    core.need(stat.S_ISREG(named.st_mode) and named.st_ino and named.st_nlink == 1,
              'CLOSED_STORE_BACKUP_SINGLE_LINK_FILE_REQUIRED')
    if stream is not None:
        opened = os.fstat(stream.fileno())
        core.need(identity == (opened.st_dev, opened.st_ino, opened.st_nlink), 'CLOSED_STORE_BACKUP_HELD_FILE_CHANGED')
    return identity


def _backup_plan(core, reference, stream, *, expected=None):
    path = _backup_ref_path(core, reference, maximum=65536)
    _backup_file_identity(core, path, stream)
    stream.seek(0)
    raw = stream.read(reference['bytes'] + 1)
    core.need(len(raw) == reference['bytes'] and core.digest(raw) == reference['sha256'],
              'CLOSED_STORE_BACKUP_SELECTED_PLAN_BYTES_CHANGED')
    value = core.document(raw)
    core.need(expected is None or core.canonical(expected) == core.canonical(value), 'CLOSED_STORE_BACKUP_SELECTED_PLAN_CHANGED')
    return value


def _backup_lock_byte_zero(core, path, stream):
    import msvcrt
    _backup_file_identity(core, path, stream)
    stream.seek(0)
    try:
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError as error:
        raise core.Refused('CLOSED_STORE_BACKUP_ORIGINAL_STORE_OWNER_STILL_HELD') from error
    _backup_file_identity(core, path, stream)


def _backup_output_root(core, initializer, selected, data, runtime):
    core.need(type(selected) is dict and set(selected) == {'path', 'device', 'inode'}
              and type(selected['path']) is str and type(selected['device']) is int and type(selected['inode']) is int,
              'CLOSED_STORE_BACKUP_SELECTED_OUTPUT_ROOT_REQUIRED')
    path = _backup_absolute_path(core, selected['path'])
    core.need(path.drive.upper() == 'C:' and path != Path(path.anchor) and initializer._root_identity(path) == selected
              and not any(path.is_relative_to(root) or root.is_relative_to(path) for root in (data, runtime)),
              'CLOSED_STORE_BACKUP_SELECTED_OUTPUT_ROOT_CHANGED')
    return path


@contextmanager
def _hold_backup_path(core, path, *, create_file=False):
    """Hold an existing directory or create and hold the exact SQLite target."""
    import ctypes
    from ctypes import wintypes

    api = ctypes.WinDLL('kernel32', use_last_error=True)
    api.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                               wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    api.CreateFileW.restype = wintypes.HANDLE
    api.CloseHandle.argtypes = [wintypes.HANDLE]
    api.CloseHandle.restype = wintypes.BOOL
    path = _backup_absolute_path(core, path)
    # GENERIC_READ participates in Windows sharing checks. READ_ATTRIBUTES
    # alone does not prevent renaming. SQLite's writer can share read/write.
    # CREATE_NEW never opens a preexisting file. Both open without shared delete.
    disposition, flags = (1, 0x00200080) if create_file else (3, 0x02200000)
    handle = api.CreateFileW(str(path), 0x80000000, 3, None, disposition, flags, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if create_file:
            yield _backup_file_identity(core, path)
        else:
            core.need(_backup_absolute_path(core, path).is_dir(), 'CLOSED_STORE_BACKUP_DIRECTORY_REQUIRED')
            yield
    finally:
        if not api.CloseHandle(handle):
            raise ctypes.WinError(ctypes.get_last_error())


def _sqlite_backup_layout(db, core):
    fields = ('application_id', 'user_version', 'schema_version', 'page_size', 'page_count', 'freelist_count')
    layout = {name: db.execute('PRAGMA ' + name).fetchone()[0] for name in fields}
    schema = db.execute('SELECT type,name,tbl_name,rootpage,sql FROM sqlite_schema ORDER BY type,name LIMIT 4097').fetchall()
    core.need(0 < len(schema) <= 4096, 'CLOSED_STORE_BACKUP_ORIGINAL_SCHEMA_INVENTORY_REQUIRED')
    layout['schema_sha256'] = core.digest(core.canonical(schema))
    return layout


def _backup_copy_observation(core, source, source_pin, path, target):
    from contextlib import closing
    import hashlib
    import sqlite3
    for suffix in ('-journal', '-wal', '-shm'):
        core.need(not _backup_absolute_path(core, path.with_name(path.name + suffix)).exists(),
                  'CLOSED_STORE_BACKUP_UNEXPECTED_COPY_SIDECAR')
    identity = _backup_file_identity(core, path, target)
    with source.open('rb') as original:
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True, timeout=1)) as db:
            layout = _sqlite_backup_layout(db, core)
            core.need(db.execute('PRAGMA integrity_check(1)').fetchmany(2) == [('ok',)],
                      'CLOSED_STORE_BACKUP_SQLITE_INTEGRITY_REQUIRED')
        original_header, header = original.read(100), target.read(100)
        core.need(len(original_header) == len(header) == 100 and header.startswith(b'SQLite format 3\0'),
                  'CLOSED_STORE_BACKUP_SQLITE_HEADER_REQUIRED')
        normalized = bytearray(header)
        # Backup is a SQLite transaction. Its own change counter, schema cookie,
        # version-valid-for and SQLite library version belong to the new file.
        for start, end in ((24, 28), (40, 44), (92, 100)):
            normalized[start:end] = original_header[start:end]
        exact, logical, total = hashlib.sha256(header), hashlib.sha256(normalized), len(header)
        while chunk := target.read(1024 * 1024):
            exact.update(chunk)
            logical.update(chunk)
            total += len(chunk)
        core.need(total == source_pin['bytes'] == layout['page_count'] * layout['page_size']
                  and logical.hexdigest() == source_pin['sha256'], 'CLOSED_STORE_BACKUP_SOURCE_PAGE_DATA_CHANGED')
        core.need(identity == _backup_file_identity(core, path, target), 'CLOSED_STORE_BACKUP_TARGET_REPLACED')
    return {'file': {'path': str(path), 'bytes': total, 'sha256': exact.hexdigest()},
            'device': identity[0], 'inode': identity[1], 'layout': layout, 'integrity': 'ok'}


def _flush_backup_receipt(core, stream, raw):
    core.need(stream.write(raw) == len(raw), 'CLOSED_STORE_BACKUP_RECEIPT_SHORT_WRITE')
    stream.flush()
    os.fsync(stream.fileno())


def _write_closed_store_backup(core, lifecycle_module, source, output, custody, verify_original):
    """Write exclusively into the selected output. Every partial artifact is retained."""
    from contextlib import ExitStack
    with ExitStack() as handles:
        for directory in reversed((output, *output.parents)):
            handles.enter_context(_hold_backup_path(core, directory))
        return _write_locked_backup(core, lifecycle_module, source, output, custody, verify_original, handles)


def _write_locked_backup(core, lifecycle_module, source, output, custody, verify_original, handles):
    from contextlib import closing
    import shutil
    import sqlite3
    from time import monotonic
    from uuid import uuid4
    from explicit_source_pool_r1 import _open_read_locked_source
    target_dir = _backup_absolute_path(core, output / custody['command']['request_id'])
    target = target_dir / 'application.sqlite3'
    receipt_path = target_dir / 'backup-receipt.json'
    receipt_fields = {'schema_version', 'status', 'custody', 'source_layout', 'backup', 'effects'}
    effects = {'source_store_changed': False, 'Store_constructor_called': False, 'services_started': False,
               'business_operations_replayed': False, 'successor_authorized': False}
    root = custody['output_root_identity']
    target_dir_identity = None

    def check_root():
        info = _backup_absolute_path(core, output).stat()
        core.need(output.is_dir() and (info.st_dev, info.st_ino) == (root['device'], root['inode']),
                  'CLOSED_STORE_BACKUP_SELECTED_OUTPUT_ROOT_CHANGED')

    def check_output():
        check_root()
        operation = _backup_absolute_path(core, target_dir).stat()
        core.need(target_dir.parent == output and target_dir.is_dir() and operation.st_ino
                  and (operation.st_dev, operation.st_ino) == target_dir_identity,
                  'CLOSED_STORE_BACKUP_SELECTED_OUTPUT_ROOT_CHANGED')

    source_pin = custody['source_snapshot']['store']
    created = False
    check_root()
    if not target_dir.exists():
        core.need(shutil.disk_usage(output).free >= source_pin['bytes'] + 1024 * 1024,
                  'CLOSED_STORE_BACKUP_OUTPUT_CAPACITY_REQUIRED')
    try:
        target_dir.mkdir(exist_ok=False)
        created = True
    except FileExistsError:
        pass
    handles.enter_context(_hold_backup_path(core, target_dir))
    info = _backup_absolute_path(core, target_dir).stat()
    target_dir_identity = (info.st_dev, info.st_ino)
    check_output()
    if not created:
        check_output()
        core.need(receipt_path.is_file(), 'CLOSED_STORE_BACKUP_TARGET_ALREADY_EXISTS_WITHOUT_RECEIPT')
        _backup_file_identity(core, receipt_path)
        with _open_read_locked_source(receipt_path) as stream:
            _backup_file_identity(core, receipt_path, stream)
            raw = stream.read(131073)
        core.need(len(raw) <= 131072, 'CLOSED_STORE_BACKUP_RECEIPT_TOO_LARGE')
        receipt = core.document(raw)
        core.need(type(receipt) is dict and set(receipt) == receipt_fields
                  and receipt['schema_version'] == 'mas-original-closed-store-backup-receipt/1.0'
                  and receipt['status'] == 'verified_backup' and receipt['custody'] == custody
                  and receipt['effects'] == effects, 'CLOSED_STORE_BACKUP_ORIGINAL_OPERATION_CONFLICT')
        with closing(sqlite3.connect(source.as_uri() + '?mode=ro&immutable=1', uri=True, timeout=1)) as db:
            source_layout = _sqlite_backup_layout(db, core)
        target_stream = handles.enter_context(_open_read_locked_source(_backup_absolute_path(core, target)))
        actual = _backup_copy_observation(core, source, source_pin, target, target_stream)
        core.need(receipt['source_layout'] == source_layout and receipt['backup'] == actual,
                  'CLOSED_STORE_BACKUP_EXISTING_COPY_CHANGED')
        _backup_layout_matches(core, source_layout, actual['layout'])
        verify_original()
        check_output()
        return receipt

    target_identity = handles.enter_context(_hold_backup_path(core, target, create_file=True))
    deadline = monotonic() + 6 * 3600

    def progress(status, remaining, total):
        core.need(status in (sqlite3.SQLITE_OK, sqlite3.SQLITE_DONE) and monotonic() < deadline,
                  'CLOSED_STORE_BACKUP_SQLITE_STEP_REFUSED_OR_TIMEOUT')

    with closing(sqlite3.connect(source.as_uri() + '?mode=ro&immutable=1', uri=True, timeout=1)) as db, \
            closing(sqlite3.connect(target.as_uri() + '?mode=rw', uri=True, timeout=1)) as copy:
        source_layout = _sqlite_backup_layout(db, core)
        # The empty destination is unpublished until durable close and verification.
        core.need(copy.execute('PRAGMA journal_mode=MEMORY').fetchone() == ('memory',),
                  'CLOSED_STORE_BACKUP_NEW_DESTINATION_JOURNAL_REQUIRED')
        db.backup(copy, pages=1024, progress=progress)
    with target.open('r+b') as stream:
        core.need(_backup_file_identity(core, target, stream) == target_identity, 'CLOSED_STORE_BACKUP_TARGET_REPLACED')
        os.fsync(stream.fileno())
    target_stream = handles.enter_context(_open_read_locked_source(_backup_absolute_path(core, target)))
    actual = _backup_copy_observation(core, source, source_pin, target, target_stream)
    _backup_layout_matches(core, source_layout, actual['layout'])
    core.need((actual['device'], actual['inode'], 1) == target_identity, 'CLOSED_STORE_BACKUP_TARGET_REPLACED')
    verify_original()
    check_output()
    receipt = {'schema_version': 'mas-original-closed-store-backup-receipt/1.0', 'status': 'verified_backup',
               'custody': custody, 'source_layout': source_layout, 'backup': actual, 'effects': effects}
    raw = core.canonical(receipt)
    staged_receipt = target_dir / ('.backup-receipt.' + uuid4().hex + '.partial')
    with staged_receipt.open('xb') as stream:
        _flush_backup_receipt(core, stream, raw)
    check_output()
    staged_receipt.rename(receipt_path)
    core.need(lifecycle_module.file_pin(receipt_path)[0]['sha256'] == core.digest(raw),
              'CLOSED_STORE_BACKUP_RECEIPT_READBACK_CHANGED')
    return receipt


def _backup_layout_matches(core, source, target):
    # SQLite backup advances the destination schema cookie independently.
    core.need({k: v for k, v in source.items() if k != 'schema_version'} ==
              {k: v for k, v in target.items() if k != 'schema_version'}, 'CLOSED_STORE_BACKUP_SQLITE_SCHEMA_OR_LAYOUT_CHANGED')
