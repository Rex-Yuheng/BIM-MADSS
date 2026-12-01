"""Project adoption of immutable shared libraries through the existing owners.

No archive copies, second database, source approval, or scientific execution.
The project Store keeps adoption history; the pool keeps package availability.
"""
from copy import deepcopy
import hashlib
import re
import threading

from .admission import need
from .journal import canonical, digest, _document

SCHEMA = 'mas-shared-library-command/1.0'
GLOBAL_SCHEMA = 'mas-shared-library-command/1.2'
PRESENTATION_SCHEMA = 'mas-shared-library-command/1.3'
GLOBAL_SCHEMAS = (GLOBAL_SCHEMA, PRESENTATION_SCHEMA)
VIEW = 'mas-shared-library-operation/1.0'
KIND = 'material_pipeline_project_library_selection'
OP = 'material_pipeline_project_library_operation'
STATE = 'IMMUTABLE_PROJECT_LIBRARY_SELECTION'
PACKAGE_KEYS = ('producer_domain', 'package_id', 'package_version')
RELEASE_KEYS = PACKAGE_KEYS + ('archive_sha256', 'manifest_sha256')
ACTIONS = {'use_existing', 'remove_from_project', 'clear_cache', 'retire', 'restore'}
PACKAGE_KINDS = ('materials', 'removal_disposal', 'scaffolding')


def parse_command(raw, *, allow_retired_history=False):
    # Wire JSON accepts ordering/whitespace variation; the existing reader
    # still rejects duplicate keys and nonfinite values. Saved records below
    # continue to use the exact journal canonical-byte reader unchanged.
    from .user_data_packages_r1 import document as request_document
    value = request_document(raw)
    adoption=type(value) is dict and value.get('schema_version')=='mas-shared-library-command/1.1'
    installation = value.get('schema_version') in GLOBAL_SCHEMAS
    presentation = value.get('schema_version') == PRESENTATION_SCHEMA
    need(not adoption or allow_retired_history, 'NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER')
    extra={'native_document_unique_id','native_preimage_sha256','source_materials'} if adoption else set()
    fields = {'schema_version', 'request_id', 'action', 'release_ref'}
    if presentation:
        fields.add('display_name')
    if not installation:
        fields |= {'project_id', 'assessment_session_id', 'expected_project_library_binding_ref'}
    need(set(value) == fields | extra and value['schema_version'] in (SCHEMA, *GLOBAL_SCHEMAS, 'mas-shared-library-command/1.1'),
         'LIBRARY_COMMAND_SCHEMA_REQUIRED')
    need(type(value['request_id']) is str and re.fullmatch(r'[A-Za-z0-9_-]{1,96}', value['request_id']),
         'LIBRARY_REQUEST_ID_REQUIRED')
    allowed = ('set_display_name',) if presentation else ('retire','restore','inspect') if installation else ACTIONS | {'inspect'}
    need(value['action']=='adopt_record_versions' if adoption else value['action'] in allowed, 'LIBRARY_ACTION_UNKNOWN')
    if presentation:
        name = value['display_name']
        need(type(name) is str and re.fullmatch(r'MAS_(Materials|Removal_Disposal|Scaffolding)_V[A-Za-z0-9][A-Za-z0-9._-]{0,40}', name)
             and not name.endswith('.zip'), 'LIBRARY_DISPLAY_NAME_FORMAT_REQUIRED')
    ref = value['release_ref']
    need(type(ref) is dict and set(ref) == set(RELEASE_KEYS), 'LIBRARY_EXACT_RELEASE_REQUIRED')
    for key in RELEASE_KEYS:
        need(type(ref[key]) is str and ref[key], 'LIBRARY_EXACT_RELEASE_REQUIRED')
    for key in ('archive_sha256', 'manifest_sha256'):
        need(re.fullmatch('[0-9a-f]{64}', ref[key]), 'LIBRARY_CONTENT_REFERENCE_REQUIRED')
    if not installation:
        for key in ('project_id', 'assessment_session_id'):
            need(type(value[key]) is str and value[key], 'LIBRARY_PROJECT_SESSION_REQUIRED')
        expected = value['expected_project_library_binding_ref']
        need(type(expected) is dict and expected.get('schema_version') == 'mas-project-library-binding-ref/1.0'
             and expected.get('project_id') == value['project_id'], 'LIBRARY_SELECTION_PREDECESSOR_REQUIRED')
    if adoption:
        from .record_version_adoption_r1 import validate_extension
        validate_extension(value)
    return value


def public_reason(error):
    return str(error) if isinstance(error, ValueError) else 'LIBRARY_ORIGINAL_OPERATION_RESPONSE_UNKNOWN'


def public_view(value):
    """Project management metadata without exposing historic storage Mode fields."""
    if type(value) is dict:
        result=deepcopy(value)
        if result.get('owning_store')=='original_project_store' and type(result.get('scope')) is dict:
            result.setdefault('scope_sha256',digest(result['scope']))
        return {key:public_view(item) for key,item in result.items() if key not in ('mode_id','mode_session_id','mode_ids')}
    if type(value) is list:return [public_view(item) for item in value]
    return deepcopy(value)


def disposition(command, *, status, reason=None, no_operation=False, **result):
    value = {key: deepcopy(command.get(key)) for key in
             ('request_id', 'project_id', 'assessment_session_id', 'action', 'release_ref')}
    value.update(schema_version=VIEW, status=status, no_operation=no_operation,
                 retry_authorized=False, recovery_action='read_original_operation', owning_store='original',
                 original_command_sha256=digest(command),
                 operation_outcome='settled' if status == 'completed' or status == 'rejected' and no_operation else 'unknown')
    if reason is not None:
        value['reason'] = reason
    value.update(result)
    return public_view(value)


def _source_ref(record_id, raw, kind):
    return dict(record_id=record_id, record_sha256=hashlib.sha256(raw).hexdigest(), record_kind=kind)


def _typed_selection(journal, project_id, body):
    rows = body['libraries']
    typed = [row for row in rows if row.get('package_kind') in PACKAGE_KINDS and row.get('manifest_sha256')]
    need(len({row['package_kind'] for row in typed}) == len(typed), 'LIBRARY_PROJECT_PACKAGE_KIND_NOT_UNIQUE')
    if typed or not rows or body.get('schema_version') == 'mas-project-library-selection/1.1':
        return typed
    # The old list alone cannot prove whether the user selected a package or uploaded it.
    operations = journal.db.execute("SELECT request,response FROM operations WHERE op=? "
        "AND json_extract(scope,'$.project_id')=? AND json_extract(request,'$.action')='use_existing' "
        "ORDER BY rowid DESC", (OP,project_id))
    for request_raw, response_raw in operations:
        command, response = _document(request_raw), _document(response_raw)
        ref = command['release_ref']
        proof = response.get('original_operation_ref') or {}
        if (command['project_id'] != project_id or response.get('status') != 'completed' or
            response.get('release_ref') != ref or proof.get('owning_store') != 'original_project_store' or
            response.get('original_command_sha256') != digest(command) or proof.get('command_sha256') != digest(command)):
            continue
        matches = [row for row in rows if row['package_ref'] == {key:ref[key] for key in PACKAGE_KEYS}
                   and row['archive_sha256'] == ref['archive_sha256'] and row['record_refs'] and
                   all(member['source_schema_version'] in ('col-material-static-normalized-record/1.0',
                        'col-material-static-normalized-record/1.1','mas-user-material-normalized-record/1.0')
                       for member in row['record_refs'])]
        if len(matches) == 1:
            return [dict(matches[0], package_kind='materials', manifest_sha256=ref['manifest_sha256'])]
    return []


def selection(port):
    """Read explicit package adoption in the current project, across its sessions."""
    port._guard()
    journal = port.journal
    project_id = journal.entry.project['scope']['project_id']
    with journal.mutex:
        journal._authorize('read_material_intake_operation')
        latest = journal.db.execute(
            'SELECT id,payload,state FROM records WHERE kind=? AND json_extract(scope,\'$.project_id\')=? '
            'ORDER BY rowid DESC LIMIT 1', (KIND, project_id)).fetchone()
        if latest:
            record_id, raw, state = latest
            body = _document(raw)
            need(state == STATE and body['project_id'] == project_id and
                 record_id == 'mas-project-library-selection:' + hashlib.sha256(raw).hexdigest(),
                 'LIBRARY_SAVED_SELECTION_CHANGED')
            libraries = _typed_selection(journal, project_id, body)
            refs = [_source_ref(record_id, raw, KIND)]
        else:
            libraries, refs = [], []
        libraries = sorted(libraries, key=lambda row: canonical(row['package_ref']))
        refs = sorted(refs, key=lambda row: row['record_id'])
        binding = dict(schema_version='mas-project-library-binding-ref/1.0', project_id=project_id,
            selection_sha256=digest(dict(project_id=project_id, libraries=libraries, source_record_refs=refs)),
            source_record_refs=refs)
        return dict(libraries=deepcopy(libraries), project_library_binding_ref=binding)


def release_reference(row):
    return dict(row['package_ref'], archive_sha256=row['archive_sha256'], manifest_sha256=row['manifest_sha256'])


def _append_selection(journal, *, project_id, libraries, predecessor, command_id):
    body = dict(schema_version='mas-project-library-selection/1.1', project_id=project_id,
                libraries=sorted(deepcopy(libraries), key=lambda row: canonical(row['package_ref'])),
                predecessor=deepcopy(predecessor), operation_id=command_id)
    raw = canonical(body)
    record_id = 'mas-project-library-selection:' + hashlib.sha256(raw).hexdigest()
    journal._insert(KIND, record_id, raw, STATE)
    refs = [_source_ref(record_id, raw, KIND)]
    return dict(schema_version='mas-project-library-binding-ref/1.0', project_id=project_id,
        selection_sha256=digest(dict(project_id=project_id, libraries=body['libraries'], source_record_refs=refs)),
        source_record_refs=refs)


def _journal_outcome(port, command):
    journal = port.journal
    with journal.mutex:
        journal._authorize('read_material_intake_operation')
        prior = journal._operation(OP, command['request_id'])
        if prior:
            need(prior[0] == canonical(command), 'LIBRARY_OPERATION_CONTENT_CONFLICT')
            return public_view(_document(prior[1]))
    return None


def _commit_project_action(port, command, package, pool_result):
    port._guard()
    need(port.shared_broker._writer_thread == threading.get_ident(), 'LIBRARY_ORIGINAL_WRITER_REQUIRED')
    journal = port.journal
    with journal.mutex:
        journal._authorize('commit_material_intake_operation')
        prior = _journal_outcome(port, command)
        if prior is not None:
            return prior
        current = selection(port)
        need(current['project_library_binding_ref'] == command['expected_project_library_binding_ref'],
             'LIBRARY_SELECTION_PREDECESSOR_CHANGED')
        rows = current['libraries']
        identity = {key: command['release_ref'][key] for key in PACKAGE_KEYS}
        kind = package['package_kind']
        need(kind in PACKAGE_KINDS, 'LIBRARY_TYPED_PACKAGE_REQUIRED')
        matches = [row for row in rows if release_reference(row) == command['release_ref']]
        action = command['action']
        changed = False
        if action == 'use_existing' and not matches:
            rows = [row for row in rows if row['package_kind'] != kind]
            rows.append(dict(package_ref=identity, archive_sha256=command['release_ref']['archive_sha256'],
                             manifest_sha256=command['release_ref']['manifest_sha256'], package_kind=kind,
                             record_refs=package['record_refs']))
            changed = True
        elif action == 'remove_from_project' and matches:
            rows = [row for row in rows if row not in matches]
            changed = True
        port._write_entered = True
        with journal._transaction(journal.owner):
            binding = (_append_selection(journal, project_id=command['project_id'], libraries=rows,
                predecessor=current['project_library_binding_ref'], command_id=command['request_id'])
                if changed else current['project_library_binding_ref'])
            result = disposition(command, status='completed', project_library_binding_ref=binding,
                original_operation_ref=dict(owning_store='original_project_store',scope=deepcopy(journal.entry.project['scope']),
                    operation=OP,key=command['request_id'],command_sha256=digest(command)),
                result=dict(project_binding_changed=changed, formal_data_preserved=True,
                            scientific_calculations=0, **pool_result))
            journal.db.execute('INSERT INTO operations(scope,op,key,request,response) VALUES(?,?,?,?,?)',
                (journal._scope, OP, command['request_id'], canonical(command), canonical(result)))
            journal.authority.replay()
        port._guard()
        return result


def capabilities(controller):
    service = controller.service
    port = controller.ports.get('material_mode')
    pool = service.__dict__.get('_shared_evidence_pool')
    if pool is None:
        return None
    current = selection(port) if port is not None else dict(libraries=[], project_library_binding_ref=None)
    revision = service.shared_broker.writer_call(pool.writer.library_revision)
    binding = current['project_library_binding_ref']
    presentation_revision = service.shared_broker.writer_call(pool.writer.library_presentation_revision)
    cache_key = ((binding or {}).get('selection_sha256'), revision, presentation_revision)
    cached = getattr(controller, '_library_management_cache', None)
    if cached is not None and cached[0] == cache_key:
        return deepcopy(cached[1])
    inventory = service.shared_broker.writer_call(pool.writer.library_inventory)
    adopted = {canonical(release_reference(row)) for row in current['libraries']}
    rows = []
    for item in inventory:
        in_use = canonical(item['release_ref']) in adopted
        active = item['status'] == 'available'
        rows.append(dict(item, project_status='in_use' if in_use else 'not_selected', actions=dict(
            use_existing=port is not None and active and not in_use, remove_from_project=in_use,
            clear_cache=port is not None and item.get('package_kind') == 'materials', retire=active and not in_use,
            restore=not active)))
    result = dict(schema_version='mas-shared-library-management/1.0',
        project_id=(binding or {}).get('project_id'),
        project_library_binding_ref=binding, libraries=rows,
        actions_endpoint='/api/material-pipeline/data-packages/library',
        operation_status_base='/api/material-pipeline/data-packages/')
    controller._library_management_cache = (cache_key, deepcopy(result))
    return result


def selected_release(port, package_kind):
    return next((release_reference(row) for row in selection(port)['libraries']
                 if row['package_kind'] == package_kind), None)


def dispatch(controller, command):
    service = controller.service
    service._serial()
    controller.refresh_bindings()
    port = controller.ports.get('material_mode')
    pool = service.__dict__.get('_shared_evidence_pool')
    if command['schema_version'] in GLOBAL_SCHEMAS:
        status, result = dispatch_installation_action(pool, command, port=port,
            optimization=service.__dict__.get('external_wall_example'))
        controller.publications[command['request_id']] = result
        return status, result
    need(port is not None and pool is not None, 'LIBRARY_ORIGINAL_OWNERS_REQUIRED')
    scope = service.pipeline_authority.policy['canonical_assessment_scope']
    need(all(command[key] == scope[key] for key in ('project_id', 'assessment_session_id')),
         'LIBRARY_PROJECT_SESSION_SCOPE_CHANGED')
    prior = _journal_outcome(port, command)
    if prior is not None:
        controller.publications[command['request_id']] = prior
        return 200, prior
    if command.get('schema_version')=='mas-shared-library-command/1.1' or command.get('action')=='adopt_record_versions':
        result=disposition(command,status='rejected',reason='NATIVE_MATERIAL_WRITES_RETIRED_USE_REVIT_TRANSFER',no_operation=True)
        controller.publications[command['request_id']]=result
        return 410,result
    prior = service.shared_broker.writer_call(pool.writer.recover_library_operation, command)
    if prior is not None:
        result = _pool_outcome(command, prior)
        controller.publications[command['request_id']] = result
        return 200, result
    port._write_entered = False
    try:
        current = selection(port)
        need(current['project_library_binding_ref'] == command['expected_project_library_binding_ref'],
             'LIBRARY_SELECTION_PREDECESSOR_CHANGED')
        package = service.shared_broker.writer_call(pool.writer.library_package, command['release_ref'])
        if command['action'] == 'inspect':
            result = _inspection(command, package)
            controller.publications[command['request_id']] = result
            return 200, result
        if command['action'] == 'use_existing':
            need(package['status'] == 'available', 'LIBRARY_RETIRED_FOR_NEW_ADOPTION')
        if command['action'] == 'retire':
            assert_not_selected(port, command['release_ref'])
            assert_not_used_by_active_optimization(port, package,
                service.__dict__.get('external_wall_example'))
        if command['action'] == 'clear_cache':
            need(package['package_kind'] == 'materials', 'LIBRARY_NO_REBUILDABLE_SERVICE_CACHE')
        references = reference_summary(port, package['package_ref']) if command['action'] == 'retire' else None
        pool_result = {}
        if command['action'] in ('retire', 'restore', 'clear_cache'):
            catalogue = getattr(getattr(pool, 'user_material', None), 'catalogue', None)
            if catalogue is None:
                catalogue = pool.canonical_material.prepare_package.catalogue
            port._write_entered = True
            pool_result = service.shared_broker.writer_call(pool.writer.manage_library, command, catalogue,
                                                           reference_check=references)
            result = _pool_outcome(command, pool_result)
        else:
            result = service.shared_broker.writer_call(_commit_project_action, port, command, package, pool_result)
        controller.publications[command['request_id']] = result
        return 200, result
    except Exception as error:
        unknown = port._write_entered and not getattr(error, 'shared_pool_no_new_commit', False)
        result = disposition(command, status='unknown' if unknown else 'rejected', reason=public_reason(error),
                             no_operation=not unknown)
        controller.publications[command['request_id']] = result
        return (503 if unknown else 409), result


def read_original_operation(controller, command):
    """Read one exact durable outcome; absence never permits a mutation retry."""
    service=controller.service;service._serial();controller.refresh_bindings()
    port=controller.ports.get('material_mode');pool=service.__dict__.get('_shared_evidence_pool')
    if command['schema_version'] in GLOBAL_SCHEMAS:
        need(pool is not None, 'LIBRARY_ORIGINAL_OWNERS_REQUIRED')
        if command['action'] == 'inspect':
            published = controller.publications.get(command['request_id'])
            if published is not None:
                need(published.get('original_command_sha256') == digest(command), 'LIBRARY_OPERATION_CONTENT_CONFLICT')
                return (200 if published['status'] == 'completed' else 409), deepcopy(published)
            try:
                package = pool.broker.writer_call(pool.writer.library_package, command['release_ref'])
            except (ValueError, KeyError, OSError) as error:
                return 409, disposition(command, status='rejected', reason=public_reason(error), no_operation=True,
                    inspection_readback='current_package_read')
            return 200, {**_inspection(command, package), 'inspection_readback':'current_package_read'}
        prior = pool.broker.writer_call(pool.writer.recover_library_operation, command)
        if prior is not None:
            result = _pool_outcome(command, prior)
            controller.publications[command['request_id']] = result
            return 200, result
        return 503, disposition(command, status='unknown', reason='LIBRARY_ORIGINAL_DURABLE_OUTCOME_UNAVAILABLE')
    need(port is not None and pool is not None,'LIBRARY_ORIGINAL_OWNERS_REQUIRED')
    need(command['project_id']==port.journal.entry.project['project_id'],'LIBRARY_PROJECT_SCOPE_CHANGED')
    port._guard();journal=port.journal
    with journal.mutex:
        journal._authorize('read_material_intake_operation')
        rows=journal.db.execute("SELECT scope,request,response FROM operations WHERE op=? AND key=? "
            "AND json_extract(scope,'$.project_id')=?",(OP,command['request_id'],command['project_id'])).fetchall()
        matches=[row for row in rows if _document(row[0].encode('utf-8')).get('assessment_session_id')==command['assessment_session_id']]
        need(len(matches)<=1,'LIBRARY_ORIGINAL_OPERATION_SCOPE_AMBIGUOUS')
        if matches:
            raw_scope,raw_request,raw_response=matches[0];stored_scope=_document(raw_scope.encode('utf-8'))
            need(raw_request==canonical(command),'LIBRARY_OPERATION_CONTENT_CONFLICT')
            view=public_view(_document(raw_response));ref=view.get('original_operation_ref') or {}
            need(view.get('original_command_sha256')==digest(command) and ref.get('scope')==public_view(stored_scope)
                 and ref.get('scope_sha256')==digest(stored_scope),'LIBRARY_ORIGINAL_OPERATION_PROOF_CHANGED')
            controller.publications[command['request_id']]=view
            return 200,view
    if command.get('schema_version')=='mas-shared-library-command/1.1' or command.get('action')=='adopt_record_versions':
        return 503,disposition(command,status='unknown',reason='RETIRED_NATIVE_MATERIAL_OPERATION_NO_DURABLE_OUTCOME',no_operation=False)
    result=service.shared_broker.writer_call(pool.writer.recover_library_operation,command)
    if result is not None:
        view=_pool_outcome(command,result);controller.publications[command['request_id']]=view
        return 200,view
    return 503,disposition(command,status='unknown',reason='LIBRARY_ORIGINAL_DURABLE_OUTCOME_UNAVAILABLE',no_operation=False)


def active_imports(controller, project_id):
    port = controller.ports.get('material_mode')
    need(port is not None and port.journal.entry.project['scope']['project_id'] == project_id,
         'LIBRARY_PROJECT_SCOPE_CHANGED')
    return [(row['package_ref'], row['record_refs']) for row in selection(port)['libraries']
            if row['package_kind'] == 'materials']


def _pool_outcome(command, result):
    return disposition(command, status='completed',
        project_library_binding_ref=deepcopy(command.get('expected_project_library_binding_ref')),
        original_operation_ref=dict(owning_store='original_shared_pool', **result['pool_operation_ref']),
        result=dict(project_binding_changed=False, formal_data_preserved=True, scientific_calculations=0, **result))


def _inspection(command, package):
    kind = package['package_kind']
    return disposition(command, status='completed', no_operation=True,
        result={'package_kind': kind, 'status': package['status'], 'record_refs': package['record_refs'],
                'project_binding_changed': False, 'scientific_calculations': 0})


def dispatch_installation_action(pool, command, *, port=None, optimization=None):
    """Read or manage exact durable packages without choosing a project."""
    need(pool is not None, 'LIBRARY_ORIGINAL_OWNERS_REQUIRED')
    broker = pool.broker
    write_entered = False
    try:
        prior = broker.writer_call(pool.writer.recover_library_operation, command)
        if prior is not None:
            return 200, _pool_outcome(command, prior)
        package = broker.writer_call(pool.writer.library_package, command['release_ref'])
        if command['action'] == 'inspect':
            return 200, _inspection(command, package)
        references = None
        if command['action'] == 'retire':
            if port is not None:
                assert_not_selected(port, command['release_ref'])
                assert_not_used_by_active_optimization(port, package, optimization)
                references = reference_summary(port, package['package_ref'])
            else:
                admission = pool.installed_admission.lifecycle
                need(admission.library_only and not (admission.data_root / 'installation/initialized.json').exists(),
                     'LIBRARY_ADOPTION_REFERENCE_CHECK_REQUIRES_ORIGINAL_PROJECT_STORE')
                references = {'project_binding_records': 0, 'all_formal_data_retained': True,
                              'physical_removal_allowed': False}
        write_entered = True
        result = broker.writer_call(pool.writer.manage_library, command, pool.user_material.catalogue,
                                    reference_check=references)
        return 200, _pool_outcome(command, result)
    except Exception as error:
        unknown = write_entered and not getattr(error, 'shared_pool_no_new_commit', False)
        return (503 if unknown else 409), disposition(command, status='unknown' if unknown else 'rejected',
            reason=public_reason(error), no_operation=not unknown)


def reference_summary(port, package_ref):
    """Bounded project-adoption history; no claim to erase other projects' data."""
    from .user_data_packages_r1 import SHARED_KIND
    port._guard()
    journal = port.journal
    project_id = journal.entry.project['scope']['project_id']
    with journal.mutex:
        journal._authorize('read_material_intake_operation')
        rows = journal.db.execute("SELECT kind,payload FROM records WHERE kind IN (?,?) "
            "AND json_extract(scope,'$.project_id')=?", (KIND,SHARED_KIND,project_id)).fetchall()
    count = 0
    for kind, raw in rows:
        body = _document(raw)
        packages = ([row['package_ref'] for row in body['libraries']] if kind == KIND else
                    [{key:body['shared_import']['package_identity'][key] for key in PACKAGE_KEYS}])
        count += package_ref in packages
    return dict(project_binding_records=count, all_formal_data_retained=True,
                other_project_references='retained_without_enumeration', physical_removal_allowed=False)


def assert_not_selected(port, release_ref):
    """All project selections share the original Store; historical rows stay intact."""
    port._guard()
    journal = port.journal
    with journal.mutex:
        journal._authorize('read_material_intake_operation')
        rows = journal.db.execute(
            "SELECT r.id,r.payload,r.state,json_extract(r.scope,'$.project_id') FROM records r JOIN "
            "(SELECT MAX(rowid) AS last_row FROM records WHERE kind=? GROUP BY json_extract(scope,'$.project_id')) current "
            "ON r.rowid=current.last_row", (KIND,)).fetchall()
        for record_id, raw, state, project in rows:
            body = _document(raw)
            need(state == STATE and body['project_id'] == project and record_id ==
                 'mas-project-library-selection:' + hashlib.sha256(raw).hexdigest(), 'LIBRARY_SAVED_SELECTION_CHANGED')
            need(not any(release_reference(row) == release_ref for row in _typed_selection(journal, project, body)),
                 'LIBRARY_REMOVE_FROM_ADOPTING_PROJECT_FIRST')


def assert_not_used_by_active_optimization(port, package, optimization):
    """Read only the original frozen inputs of active, interleaved material runs."""
    if package['package_kind'] != 'materials' or optimization is None or not optimization.active:
        return
    from unified_assessment_r1.external_wall_example import BINDING
    port._guard()
    journal = port.journal
    entry = optimization.journal.entry
    need(journal.entry is entry, 'LIBRARY_ACTIVE_OPTIMIZATION_ORIGINAL_SCOPE_CHANGED')
    with journal.mutex:
        journal._authorize('read_material_intake_operation')
        for input_sha in set(optimization.active.values()):
            bundle = entry.namespace.preparation(BINDING + input_sha, entry.project['scope'], input_sha)
            need(digest(bundle) == input_sha, 'LIBRARY_ACTIVE_OPTIMIZATION_INPUT_CHANGED')
            need(package['package_ref'] not in frozen_optimization_packages(entry, bundle),
                 'LIBRARY_PACKAGE_REFERENCED_BY_ACTIVE_OPTIMIZATION')


def frozen_optimization_packages(entry, bundle):
    """The frozen variable pools identify the selected material release."""
    ref = bundle['background_input_ref']['canonical_preparation']
    parent = entry.namespace.preparation(ref['preparation_id'], ref['scope'], ref['input_sha256'])
    scope = entry.project['scope']
    need(digest(parent) == ref['input_sha256'] and parent['scope'] == ref['scope']
         and all(ref['scope'][key] == scope[key] for key in ('project_id', 'assessment_session_id')),
         'LIBRARY_OPTIMIZATION_PARENT_CHANGED')
    fixed = bundle.get('component_command', {}).get('fixed_slot_ids', ())
    need(tuple(parent.get('fixed_slot_ids', ())) == tuple(fixed), 'LIBRARY_OPTIMIZATION_FIXED_SLOTS_CHANGED')
    packages = {}
    for slot in parent['slots']:
        if slot['slot_id'] in fixed:
            # The locked binding was resolved under the same sole material selection at freeze.
            continue
        pool = slot.get('candidate_pool')
        need(type(pool) is dict, 'LIBRARY_OPTIMIZATION_VARIABLE_POOL_REQUIRED')
        selection = pool['selection']
        raw = canonical(selection)
        sha = hashlib.sha256(raw).hexdigest()
        package = selection['package_ref']
        need(selection['schema_version'] == 'mas-imported-candidate-pool-selection/1.0'
             and selection['canonical_slot_id'] == slot['slot_id']
             and all(selection['assessment_scope'][key] == scope[key] for key in ('project_id', 'assessment_session_id'))
             and pool['pool_ref'] == dict(record_id='imported-slot-candidate-pool:' + sha, bytes=len(raw), sha256=sha)
             and set(package) == set(PACKAGE_KEYS), 'LIBRARY_OPTIMIZATION_FROZEN_PACKAGE_CHANGED')
        packages[canonical(package)] = package
    need(bool(packages), 'LIBRARY_OPTIMIZATION_FROZEN_PACKAGE_REQUIRED')
    return list(packages.values())


def saved_operations(port, pool, broker):
    """Startup restores original operation outcomes, without repeating effects."""
    port._guard()
    journal = port.journal
    project_id = journal.entry.project['scope']['project_id']
    with journal.mutex:
        journal._authorize('read_material_intake_operation')
        rows = journal.db.execute('SELECT scope,request,response FROM operations WHERE op=? '
            "AND json_extract(scope,'$.project_id')=? ORDER BY rowid", (OP, project_id)).fetchall()
        results = []
        for raw_scope, raw_request, raw_response in rows:
            stored_scope=_document(raw_scope.encode('utf-8'))
            command, response = _document(raw_request), _document(raw_response)
            need(command['project_id']==project_id==stored_scope.get('project_id')
                 and command['assessment_session_id']==stored_scope.get('assessment_session_id')
                 and response['request_id']==command['request_id']
                 and response.get('original_command_sha256')==digest(command), 'LIBRARY_OPERATION_SCOPE_CHANGED')
            original=response.get('original_operation_ref') or {}
            need((original.get('scope')==stored_scope or
                  original.get('scope')==public_view(stored_scope) and original.get('scope_sha256')==digest(stored_scope))
                 and original.get('scope_sha256',digest(stored_scope))==digest(stored_scope), 'LIBRARY_OPERATION_STORAGE_SCOPE_CHANGED')
            projected=public_view(response)
            projected['original_operation_ref']['scope_sha256']=digest(stored_scope)
            results.append(projected)
    for command, result in broker.writer_call(pool.writer.retained_library_operations, project_id):
        results.append(_pool_outcome(command, result))
    return results
