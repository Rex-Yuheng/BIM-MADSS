"""Fixed installed owner selection, exact current use and retained input reader.

No acceptance is created here. The existing Source13 installed binding selects
one record by its original-byte hash. Legacy A1A3 acceptance cannot qualify the
new request. A packaged Source candidate contains none of these owner records.
"""
import hashlib
import json
import os
from pathlib import Path
from jsonschema import Draft202012Validator
from .unified_env_reader_candidate import need, _pairs, _invalid
from .unified_env_producer_candidate import prepare_unified_env_source_candidate
from .unified_env_request_candidate import validate_request


class UnifiedOwnerIntegrationUnavailable(RuntimeError):
    def __init__(self,code,missing_refs=()):
        self.code=code;self.missing_refs=tuple(missing_refs)
        self.ENV_called=False;self.Store_written=False
        super().__init__(code+(':'+','.join(self.missing_refs) if self.missing_refs else ''))


def sha(raw): return hashlib.sha256(raw).hexdigest()
def document(raw): return json.loads(raw,object_pairs_hook=_pairs,parse_constant=_invalid)


def _retained_input(ref):
    # Fixed package-local immutable archive; no request-supplied paths, scan or
    # sibling roots. Installation/admission owns materialization, never this read.
    token=ref['sha256']
    need(len(token)==64 and all(c in '0123456789abcdef' for c in token),'RETAINED_INPUT_HASH')
    path=Path(__file__).parent/'unified_env_inputs'/(token+'.json')
    if not path.exists():
        raise UnifiedOwnerIntegrationUnavailable('UNIFIED_ENV_RESTART_MEMBER_NOT_INSTALLED',
            ('backend/unified_env_inputs/'+token+'.json',ref['record_id']))
    return _read_fixed_file(path,ref)


def _read_fixed_file(path,ref):
    """Finite caller-internal path only; custody covers this read, not a run."""
    token=ref['sha256']
    need(not any(p.is_symlink() or p.is_junction() for p in (path,*path.parents)),
         'UNIFIED_ENV_RETAINED_INPUT_REPARSE')
    before=path.stat()
    with path.open('rb') as handle:
        held=os.fstat(handle.fileno());raw=handle.read();after=os.fstat(handle.fileno())
        need(before.st_nlink==held.st_nlink==after.st_nlink==1 and
             (before.st_dev,before.st_ino)==(held.st_dev,held.st_ino)==(after.st_dev,after.st_ino),
             'UNIFIED_ENV_RETAINED_INPUT_CUSTODY')
        need((before.st_size,before.st_mtime_ns)==(held.st_size,held.st_mtime_ns)==
             (after.st_size,after.st_mtime_ns),'UNIFIED_ENV_RETAINED_INPUT_CHANGED_DURING_READ')
        need(len(raw)==ref['bytes'] and sha(raw)==token,'UNIFIED_ENV_RETAINED_INPUT_PIN')
        current=path.stat()
        need((current.st_dev,current.st_ino,current.st_nlink)==(held.st_dev,held.st_ino,1),
             'UNIFIED_ENV_RETAINED_INPUT_PATH_CHANGED')
    return raw


def _selected_record(binding):
    token=binding['acceptance_record_sha256']
    need(type(token) is str and len(token)==64 and all(c in '0123456789abcdef' for c in token),
         'UNIFIED_OWNER_SELECTED_RECORD_PIN')
    path=Path(__file__).parent/'unified_env_inputs'/(token+'.json')
    if not path.exists():
        raise UnifiedOwnerIntegrationUnavailable('UNIFIED_ENV_OWNER_SELECTED_RECORD_NOT_INSTALLED',
            ('backend/unified_env_inputs/'+token+'.json',))
    return _retained_input({'record_id':'owner_selected_acceptance','bytes':path.stat().st_size,'sha256':token})


def restore_unified_env_inputs_v1(*,request_raw):
    """Restart from exact persisted request and fixed owner-selected archive.

    Returns bytes only; callers must still run the inspector before any claim.
    """
    from mas_installed_product.backend.first_wall_producer import _local_acceptance_installed_binding
    binding, _ = _installed_unified_binding_for_request(request_raw)
    record=document(_selected_record(binding))
    if record.get('schema_version')!='mas-unified-env-local-assessment-acceptance/1.1-source-candidate':
        raise UnifiedOwnerIntegrationUnavailable('UNIFIED_ENV_SELECTED_OWNER_RECORD_NEW_USE_NOT_ACCEPTED')
    need(record['request_sha256']==sha(request_raw),'UNIFIED_RESTART_EXACT_REQUEST_JOIN')
    refs=record['retained_input_refs']
    need(len(refs)>=3 and refs[0]['role']=='original_input' and refs[1]['role']=='supplement',
         'UNIFIED_RESTART_INPUT_ORDER')
    raws=[_retained_input(ref) for ref in refs]
    return {'request_raw':request_raw,'original_input_raw':raws[0],'supplement_raw':raws[1],
        'evidence_items':tuple((ref['record_id'],raw) for ref,raw in zip(refs[2:],raws[2:])),
        'item_roles':tuple((ref['record_id'],ref['role']) for ref in refs[2:])}


def _validate_method_source_acceptance(raw,method_binding,method_schema,source_reader):
    need(sha(raw)==method_binding['acceptance_record_sha256'],'UNIFIED_METHOD_ACCEPTANCE_RAW_PIN')
    method=document(raw)
    need(not list(Draft202012Validator(method_schema).iter_errors(method)),
         'UNIFIED_METHOD_SOURCE_ACCEPTANCE_SCHEMA_OR_DECISION')
    for key in ('method_id','method_version','method_sha256'):
        need(method[key]==method_binding[key],'UNIFIED_METHOD_SOURCE_BINDING_JOIN:'+key)
    refs=method['source_refs']
    by_name={ref['record_id']:ref for ref in refs}
    need(len(by_name)==len(refs),'UNIFIED_METHOD_SOURCE_REFS_DUPLICATE')
    for name in ('accepted_env_kernel.py','shared_env_evaluator_candidate.py','shared_env_entries_candidate.py'):
        need(name in by_name,'UNIFIED_METHOD_SOURCE_REF_REQUIRED:'+name)
        # source_reader binds exact installed bytes to current manifest members.
        installed_raw=source_reader(name)
        original=installed_raw.decode('utf-8')
        if name=='shared_env_evaluator_candidate.py':
            need(original.count('from . import selected_env_calculation as kernel')==1,
                 'UNIFIED_METHOD_EVALUATOR_EXACT_IMPORT_RELOCATION')
            original=original.replace('from . import selected_env_calculation as kernel',
                                      'import accepted_env_kernel as kernel')
        elif name=='shared_env_entries_candidate.py':
            need(original.count('from .shared_env_evaluator_candidate import')==1,
                 'UNIFIED_METHOD_ENTRIES_EXACT_IMPORT_RELOCATION')
            original=original.replace('from .shared_env_evaluator_candidate import',
                                      'from shared_env_evaluator_candidate import')
        original=original.encode('utf-8');ref=by_name[name]
        need(len(original)==ref['bytes'] and sha(original)==ref['sha256'],
             'UNIFIED_METHOD_ACCEPTED_SOURCE_VS_EXECUTED_MEMBER:'+name)
    need(by_name['shared_env_evaluator_candidate.py']['sha256']==method['method_sha256'],
         'UNIFIED_METHOD_ALGORITHM_SHA_JOIN')
    return method


def _validate_selected_record(*,binding,record_raw,project,request_raw,request,inputs,retained_reader,
                              method_schema,method_source_reader):
    need(sha(record_raw)==binding['acceptance_record_sha256'],'UNIFIED_OWNER_SELECTED_RECORD_HASH')
    record=document(record_raw)
    if record.get('schema_version')!='mas-unified-env-local-assessment-acceptance/1.1-source-candidate':
        raise UnifiedOwnerIntegrationUnavailable('UNIFIED_ENV_SELECTED_OWNER_RECORD_NEW_USE_NOT_ACCEPTED',
            (binding['acceptance_record_sha256'],'selected_C_lifecycle_request'))
    keys={'schema_version','acceptance_id','decision','current_binding','ordinary_entry_package',
          'original_store','request_sha256','method_binding','source_manifest_sha256',
          'object_terminal_coverage','owner_acceptance_refs','retained_input_refs','claim_scope'}
    need(set(record)==keys,'UNIFIED_OWNER_RECORD_CLOSED_FIELDS')
    if record['decision']!='accepted':
        raise UnifiedOwnerIntegrationUnavailable('UNIFIED_ENV_OWNER_USE_NOT_ACCEPTED')
    for key in ('current_binding','ordinary_entry_package','original_store'):
        need(record[key]==binding[key],'UNIFIED_OWNER_INSTALLED_BINDING_JOIN:'+key)
    need(record['original_store']==project and project['scope']==request['scope'],'UNIFIED_OWNER_ORIGINAL_PROJECT_JOIN')
    need(record['request_sha256']==sha(request_raw),'UNIFIED_OWNER_EXACT_FULL_REQUEST_ACCEPTANCE')
    for key in ('method_binding','source_manifest_sha256','object_terminal_coverage'):
        need(record[key]==request[key],'UNIFIED_OWNER_REQUEST_JOIN:'+key)
    need(record['claim_scope']=={'assessment_grain':'per_instance_wall_material_aggregate',
        'whole_wall_sum':False,'area_normalization':False,'ranking':False,
        'quantity_and_identity_pointers_reviewed':True,'supplement_new_use_reviewed':True},
        'UNIFIED_OWNER_EXACT_AGGREGATE_CLAIM_SCOPE')
    refs=record['owner_acceptance_refs']
    need(type(refs) is list and bool(refs),'UNIFIED_OWNER_EVIDENCE_REFS_REQUIRED')
    for ref in refs:
        need(type(ref) is dict and set(ref)=={'record_id','bytes','sha256'} and
             type(ref['record_id']) is str and bool(ref['record_id']) and type(ref['bytes']) is int and
             ref['bytes']>0 and type(ref['sha256']) is str and len(ref['sha256'])==64,
             'UNIFIED_OWNER_EVIDENCE_EXACT_REF')
    evidence_by_pin={(row['record_id'],row['bytes'],row['sha256']) for row in request['evidence_bindings']}
    need(all((ref['record_id'],ref['bytes'],ref['sha256']) in evidence_by_pin for ref in refs),
         'UNIFIED_OWNER_ACCEPTANCE_EVIDENCE_NOT_RETAINED')
    need(any(ref['sha256']==request['method_binding']['acceptance_record_sha256'] for ref in refs),
         'UNIFIED_OWNER_METHOD_ACCEPTANCE_EXACT_REF')
    expected=[{'role':'original_input','record_id':'original_input','bytes':len(inputs['original_input_raw']),
        'sha256':sha(inputs['original_input_raw'])}, {'role':'supplement','record_id':'supplement',
        'bytes':len(inputs['supplement_raw']),'sha256':sha(inputs['supplement_raw'])}]+request['evidence_bindings']
    need(record['retained_input_refs']==expected,'UNIFIED_OWNER_EXACT_RESTART_INPUT_SET')
    supplied=[inputs['original_input_raw'],inputs['supplement_raw']]+[
        raw for key,raw in inputs['evidence_items'] if dict(inputs['item_roles'])[key]!='local_project_acceptance']
    for ref,raw in zip(expected,supplied):
        need(retained_reader(ref)==raw,'UNIFIED_OWNER_RESTART_ORIGINAL_BYTES_JOIN')
    method_raws=[raw for _,raw in inputs['evidence_items']
                 if sha(raw)==request['method_binding']['acceptance_record_sha256']]
    need(len(method_raws)==1,'UNIFIED_METHOD_ACCEPTANCE_SINGLE_EXACT_RAW')
    _validate_method_source_acceptance(method_raws[0],request['method_binding'],method_schema,method_source_reader)
    return {'status':'LOCAL_BASELINE_INPUTS_PREVALIDATED','input_sha256':sha(request_raw),
        'facts':{'local_project_acceptance':{'status':'accepted','original_store':project,
            'acceptance_id':record['acceptance_id'],'record_sha256':sha(record_raw),
            'record_bytes':len(record_raw),'claim_scope':record['claim_scope'],
            'method_binding':record['method_binding'],
            'current_binding':record['current_binding'],'new_scientific_acceptance_created':False},
            'owner_acceptance_refs':refs,'object_terminal_coverage':record['object_terminal_coverage']}}


def inspect_unified_env_owner_acceptance_v1(*,original_store,project_scope_raw,request_raw,
        original_input_raw,supplement_raw,evidence_items,item_roles):
    from mas_installed_product.local_entry import LocalProjectBaselineEntry
    from mas_installed_product.backend.first_wall_producer import _local_acceptance_installed_binding
    entry=LocalProjectBaselineEntry(original_store=original_store,project_scope_raw=project_scope_raw)
    with entry.mutex:
        entry._same_original_store()
        binding, root_metadata_raw = _installed_unified_binding_for_request(request_raw)
        inputs=dict(original_input_raw=original_input_raw,supplement_raw=supplement_raw,
                    evidence_items=evidence_items,item_roles=item_roles)
        read,session=prepare_unified_env_source_candidate(**inputs)
        request=validate_request(request_raw,inputs,read,session)
        manifest=Path(__file__).parents[2]/'UNIFIED_ENV_ENTRY_SUCCESSOR_CLOSURE_SOURCE_CANDIDATE_R1.json'
        # Compatibility recheck of the same finite normal-loader manifest.
        # No claim of protected Source/module custody or retained execution
        # handles is conferred by this read or by this Source-only inspector.
        manifest_raw=_read_fixed_file(manifest,{'sha256':request['source_manifest_sha256'],
                                               'bytes':manifest.stat().st_size})
        members={row['relative_path']:row for row in document(manifest_raw)['members']}
        def source_reader(name):
            filename='selected_env_calculation.py' if name=='accepted_env_kernel.py' else name
            need(filename in ('selected_env_calculation.py','shared_env_evaluator_candidate.py',
                'shared_env_entries_candidate.py','method_source_acceptance.schema.json'),
                'UNIFIED_METHOD_FINITE_SOURCE_MEMBER_REQUIRED')
            row=members['mas_installed_product/backend/'+filename]
            return _read_fixed_file(Path(__file__).parent/filename,row)
        method_schema=document(source_reader('method_source_acceptance.schema.json'))
        selected_raw = _selected_record(binding)
        root_integration = _inspect_fixed_root_owning_integration(binding=binding,
            record_raw=selected_raw,request_raw=request_raw,manifest_raw=manifest_raw,
            metadata_raw=root_metadata_raw)
        result=_validate_selected_record(binding=binding,record_raw=selected_raw,project=entry.project,
            request_raw=request_raw,request=request,inputs=inputs,retained_reader=_retained_input,
            method_schema=method_schema,method_source_reader=source_reader)
        # Existing fixed installed binding and selected record are the only
        # authority source; pure reader facts do not grant current use.
        from .shared_source_exception_reader_candidate import require_current_shared_exception_candidate
        selected_raw = _selected_record(binding)
        joined = []
        for source_join, obj in zip(read['source_joins'], read['objects']):
            facts = source_join['shared_source_exception_facts']
            if facts['status'] != 'not_applicable':
                joined.append(require_current_shared_exception_candidate(facts,
                    binding=binding, selected_record_raw=selected_raw, request_raw=request_raw,
                    profile=read['profile'], obj=obj,
                    evidence_raws=tuple(raw for _, raw in evidence_items)))
        if joined:
            result['facts']['shared_source_exception_owner_joins'] = joined
        result['facts']['owning_integration'] = root_integration
        entry._same_original_store()
        return result


def validate_unified_owner_record_fixture(*,evidence_class,**kwargs):
    need(evidence_class=='VERIFY_SYNTHETIC_NOT_ADMITTED','EXPLICIT_OWNER_RECORD_FIXTURE_REQUIRED')
    return _validate_selected_record(**kwargs)


# The fixed ordinary installer, rather than request bytes or Source labels,
# selects this independent Root registration outside the software manifest.
ROOT_INTEGRATION_BINDING_SCHEMA = 'mas-unified-env-owning-integration-binding/1.0'
ROOT_INTEGRATION_REGISTRATION_SCHEMA = 'structure-mas-unified-env-owning-integration-registration/1.0'
ROOT_INTEGRATION_ROUTE = {
    'module': 'mas_installed_product.backend.unified_env_store_coordinator_candidate',
    'start_export': 'start_unified_env_on_original_entry_candidate',
    'producer_export': 'produce_unified_env_owner_result_v1',
    'owning_inspector': 'inspect_unified_env_owner_acceptance_v1',
}


def _root_integration_ref(value, label):
    need(type(value) is dict and set(value) == {'record_id', 'bytes', 'sha256'} and
         type(value['record_id']) is str and bool(value['record_id']) and
         type(value['bytes']) is int and value['bytes'] > 0 and
         type(value['sha256']) is str and len(value['sha256']) == 64 and
         all(c in '0123456789abcdef' for c in value['sha256']),
         'UNIFIED_ROOT_EXACT_REF:' + label)
    return value


def _root_source_git(value):
    need(type(value) is dict and set(value) == {'repository_id', 'commit', 'tree'} and
         value['repository_id'] == 'multi-agent-system' and
         all(type(value[key]) is str and len(value[key]) == 40 and
             all(c in '0123456789abcdef' for c in value[key])
             for key in ('commit', 'tree')), 'UNIFIED_ROOT_EXACT_CLEAN_SOURCE_GIT')
    return value


def _validate_root_owning_integration(*, metadata_raw, registration_raw, binding,
        record_raw, request_raw, manifest_raw):
    """Pure DATA replay; only the fixed inspector below selects these bytes.

    A caller invoking this helper creates no installed selection or execution
    envelope. Root supplies the actual independently verified registration;
    installation supplies its exact expected ref, never an HTTP/request field.
    """
    metadata = document(metadata_raw)
    need(type(metadata) is dict and set(metadata) == {'schema_version', 'status',
         'registration_ref', 'owner_selected_acceptance_ref', 'source_git'} and
         metadata['schema_version'] == ROOT_INTEGRATION_BINDING_SCHEMA,
         'UNIFIED_ROOT_FIXED_METADATA_SCHEMA')
    if metadata['status'] != 'active':
        raise UnifiedOwnerIntegrationUnavailable('UNIFIED_ROOT_OWNING_INTEGRATION_INACTIVE')
    expected = _root_integration_ref(metadata['registration_ref'], 'registration')
    selected_ref = _root_integration_ref(metadata['owner_selected_acceptance_ref'], 'selected_owner')
    source_git = _root_source_git(metadata['source_git'])
    need(len(registration_raw) == expected['bytes'] and sha(registration_raw) == expected['sha256'],
         'UNIFIED_ROOT_REGISTRATION_ORIGINAL_BYTES_PIN')
    record, request, registration = document(record_raw), document(request_raw), document(registration_raw)
    need(selected_ref == {'record_id': record['acceptance_id'], 'bytes': len(record_raw),
         'sha256': sha(record_raw)} and selected_ref['sha256'] == binding['acceptance_record_sha256'],
         'UNIFIED_ROOT_SELECTED_OWNER_ORIGINAL_BYTES_JOIN')
    keys = {'schema_version', 'registration_id', 'decision', 'issuer', 'current_binding',
            'ordinary_entry_package', 'original_store', 'source_git',
            'owner_selected_acceptance_ref', 'request_ref', 'method_binding',
            'retained_input_refs', 'owner_acceptance_refs', 'route'}
    need(type(registration) is dict and set(registration) == keys and
         registration['schema_version'] == ROOT_INTEGRATION_REGISTRATION_SCHEMA and
         registration['registration_id'] == expected['record_id'],
         'UNIFIED_ROOT_REGISTRATION_CLOSED_SCHEMA')
    need(registration['decision'] == 'registered_for_exact_owner_use',
         'UNIFIED_ROOT_EXACT_OWNER_USE_NOT_REGISTERED')
    issuer = registration['issuer']
    need(type(issuer) is dict and set(issuer) == {'owner', 'role', 'thread_id'} and
         issuer['owner'] == 'structure_control_plane' and issuer['role'] == 'Root' and
         type(issuer['thread_id']) is str and bool(issuer['thread_id']),
         'UNIFIED_ROOT_REGISTRATION_ISSUER')
    current = registration['current_binding']
    need(current == binding['current_binding'] == record['current_binding'] and
         current['generation'] == 28 and current['state_id'] ==
         'state-sha256:991482a20c419dab5ec7e4c74a07d1812366431b9b502dda201784729797f938',
         'UNIFIED_ROOT_EXACT_G28_CURRENT_JOIN')
    for key in ('ordinary_entry_package', 'original_store'):
        need(registration[key] == binding[key] == record[key], 'UNIFIED_ROOT_ORIGINAL_OWNER_JOIN:' + key)
    package = registration['ordinary_entry_package']
    need(type(package) is dict and set(package) == {'id', 'bytes', 'sha256'} and
         package['bytes'] == len(manifest_raw) and
         package['sha256'] == sha(manifest_raw) == record['source_manifest_sha256'] ==
         request['source_manifest_sha256'], 'UNIFIED_ROOT_EXACT_EXECUTED_SOURCE_MANIFEST')
    manifest = document(manifest_raw)
    need(package['id'] == manifest['package_id'] and
         manifest['member_count'] == len(manifest['members']) == 80,
         'UNIFIED_ROOT_NORMAL_80_MEMBER_PACKAGE')
    need(_root_source_git(registration['source_git']) == source_git,
         'UNIFIED_ROOT_INDEPENDENT_SOURCE_GIT_JOIN')
    need(registration['owner_selected_acceptance_ref'] == selected_ref,
         'UNIFIED_ROOT_REGISTERED_OWNER_SELECTION_JOIN')
    request_ref = _root_integration_ref(registration['request_ref'], 'request')
    need(request_ref['bytes'] == len(request_raw) and
         request_ref['sha256'] == sha(request_raw) == record['request_sha256'],
         'UNIFIED_ROOT_FULL_REQUEST_ORIGINAL_BYTES_JOIN')
    need(registration['method_binding'] == request['method_binding'] == record['method_binding'],
         'UNIFIED_ROOT_ACCEPTED_METHOD_SOURCE_JOIN')
    need(type(record['retained_input_refs']) is list and
         type(request['evidence_bindings']) is list and
         len(record['retained_input_refs']) == 2 + len(request['evidence_bindings']),
         'UNIFIED_ROOT_EXACT_REQUEST_INPUT_REFS')
    need(registration['retained_input_refs'] == record['retained_input_refs'] and
         registration['retained_input_refs'] == [
             {'role': 'original_input', 'record_id': 'original_input',
              'bytes': record['retained_input_refs'][0]['bytes'], 'sha256': request['original_input_sha256']},
             {'role': 'supplement', 'record_id': 'supplement',
              'bytes': record['retained_input_refs'][1]['bytes'], 'sha256': request['supplement_sha256']}
         ] + request['evidence_bindings'], 'UNIFIED_ROOT_COMPLETE_ORDERED_INPUT_SET')
    need(registration['owner_acceptance_refs'] == record['owner_acceptance_refs'],
         'UNIFIED_ROOT_ACTUAL_MAS_USE_QUANTITY_SCHEDULE_REFS')
    need(registration['route'] == ROOT_INTEGRATION_ROUTE,
         'UNIFIED_ROOT_FIXED_NORMAL_OWNER_ROUTE')
    return {'status': 'independently_registered_exact_software_request_owner_use',
        'registration_ref': expected, 'owner_selected_acceptance_ref': selected_ref,
        'source_git': source_git, 'current_binding': current, 'route': registration['route'],
        'new_acceptance_created_by_reader': False}


def _inspect_fixed_root_owning_integration(*, binding, record_raw, request_raw, manifest_raw, metadata_raw=None):
    if metadata_raw is None:
        path = Path(__file__).parent / 'unified_env_owning_integration_binding.json'
        if not path.exists():
            raise UnifiedOwnerIntegrationUnavailable('UNIFIED_ROOT_OWNING_INTEGRATION_NOT_INSTALLED',
                ('backend/unified_env_owning_integration_binding.json',))
        metadata_raw = _read_fixed_file(path, {'bytes': path.stat().st_size,
                                             'sha256': sha(path.read_bytes())})
    metadata = document(metadata_raw)
    need(type(metadata) is dict and 'registration_ref' in metadata,
         'UNIFIED_ROOT_FIXED_METADATA_REQUIRED')
    expected = _root_integration_ref(metadata['registration_ref'], 'registration')
    registration_raw = _retained_input(expected)
    return _validate_root_owning_integration(metadata_raw=metadata_raw, registration_raw=registration_raw,
        binding=binding, record_raw=record_raw, request_raw=request_raw, manifest_raw=manifest_raw)


# Fixed installer-owned four-request selection. This is not caller-supplied
# authority and never writes/changes the selected binding or an archive.
_CANDIDATE_OWNER_MEMBERS = ('M-EW-CORE-002', 'M-EW-INSL-002', 'M-EW-INSL-003', 'M-EW-INSL-004')


def validate_fixed_candidate_owner_use_catalog_source_candidate(*, expected_raw, catalog_raw, request_raw):
    """Pure DATA replay; passing it issues/installs no owner use or Root grant."""
    expected, catalog = document(expected_raw), document(catalog_raw)
    need(type(expected) is dict and set(expected) == {'schema_version', 'status', 'catalog_ref'} and
         expected['schema_version'] == 'mas-unified-env-fixed-owner-use-catalog-expected/1.0-source-candidate' and
         expected['status'] == 'active', 'UNIFIED_FIXED_CANDIDATE_EXPECTED_ACTIVE_SCHEMA')
    ref = _root_integration_ref(expected['catalog_ref'], 'candidate_catalog')
    need(ref['record_id'] == 'unified_env_candidate_owner_use_catalog.json' and
         ref['bytes'] == len(catalog_raw) and ref['sha256'] == sha(catalog_raw),
         'UNIFIED_FIXED_CANDIDATE_CATALOG_ORIGINAL_PIN')
    need(type(catalog) is dict and set(catalog) == {'schema_version', 'status', 'current_binding',
         'ordinary_entry_package', 'original_store', 'source_git', 'selections'} and
         catalog['schema_version'] == 'mas-unified-env-fixed-owner-use-catalog/1.0-source-candidate' and
         catalog['status'] == 'active', 'UNIFIED_FIXED_CANDIDATE_CATALOG_ACTIVE_SCHEMA')
    from .retained_result_read_use_candidate import G28_CURRENT
    need(catalog['current_binding'] == G28_CURRENT, 'UNIFIED_FIXED_CANDIDATE_CURRENT_BINDING')
    _root_source_git(catalog['source_git'])
    package = catalog['ordinary_entry_package']
    need(type(package) is dict and set(package) == {'id', 'bytes', 'sha256'} and
         type(package['id']) is str and bool(package['id']) and type(package['bytes']) is int and
         package['bytes'] > 0 and type(package['sha256']) is str and len(package['sha256']) == 64 and
         all(c in '0123456789abcdef' for c in package['sha256']), 'UNIFIED_FIXED_CANDIDATE_PACKAGE')
    rows = catalog['selections']
    need(type(rows) is list and len(rows) == 4 and all(type(row) is dict for row in rows) and
         tuple(row.get('member_record_id') for row in rows) == _CANDIDATE_OWNER_MEMBERS,
         'UNIFIED_FIXED_CANDIDATE_EXACT_FOUR_ORDERED_MEMBERS')
    for row in rows:
        need(set(row) == {'member_record_id', 'request_ref', 'owner_selected_acceptance_ref',
             'owning_integration_binding_ref'}, 'UNIFIED_FIXED_CANDIDATE_SELECTION_CLOSED_FIELDS')
        for key in ('request_ref', 'owner_selected_acceptance_ref', 'owning_integration_binding_ref'):
            _root_integration_ref(row[key], 'candidate_' + key)
    for key in ('request_ref', 'owner_selected_acceptance_ref', 'owning_integration_binding_ref'):
        need(len({row[key]['sha256'] for row in rows}) == 4, 'UNIFIED_FIXED_CANDIDATE_DUPLICATE:' + key)
    selected = [row for row in rows if row['request_ref']['sha256'] == sha(request_raw)]
    if not selected:
        return None
    need(len(selected) == 1 and selected[0]['request_ref']['bytes'] == len(request_raw),
         'UNIFIED_FIXED_CANDIDATE_EXACT_REQUEST_BYTES')
    row = selected[0]
    return {'selection': row, 'source_git': catalog['source_git'],
        'binding': {'schema_version': 'mas-local-project-acceptance-binding/1.0', 'status': 'active',
            'acceptance_record_sha256': row['owner_selected_acceptance_ref']['sha256'],
            'current_binding': catalog['current_binding'], 'ordinary_entry_package': package,
            'original_store': catalog['original_store']}, 'owner_binding_issued': False}


def _installed_unified_binding_for_request(request_raw):
    """Select by actual full-request bytes through fixed installed metadata only."""
    expected_path = Path(__file__).with_name('unified_env_candidate_owner_use_expected_binding.json')
    if not expected_path.exists():
        from .first_wall_producer import _local_acceptance_installed_binding
        return _local_acceptance_installed_binding(), None
    from .retained_result_read_use_candidate import _fixed_external_configuration
    expected_raw = _fixed_external_configuration(expected_path)
    expected = document(expected_raw)
    need(type(expected) is dict and set(expected) == {'schema_version', 'status', 'catalog_ref'},
         'UNIFIED_FIXED_CANDIDATE_EXPECTED_CLOSED_FIELDS')
    ref = _root_integration_ref(expected['catalog_ref'], 'candidate_catalog')
    need(ref['record_id'] == 'unified_env_candidate_owner_use_catalog.json', 'UNIFIED_FIXED_CANDIDATE_CATALOG_ID')
    catalog_raw = _read_fixed_file(Path(__file__).with_name('unified_env_candidate_owner_use_catalog.json'), ref)
    selected = validate_fixed_candidate_owner_use_catalog_source_candidate(
        expected_raw=expected_raw, catalog_raw=catalog_raw, request_raw=request_raw)
    if selected is None:
        from .first_wall_producer import _local_acceptance_installed_binding
        return _local_acceptance_installed_binding(), None
    row, binding = selected['selection'], selected['binding']
    owner_raw = _retained_input(row['owner_selected_acceptance_ref'])
    owner = document(owner_raw)
    need(owner['acceptance_id'] == row['owner_selected_acceptance_ref']['record_id'] and
         owner['request_sha256'] == sha(request_raw) and
         all(owner[key] == binding[key] for key in ('current_binding', 'ordinary_entry_package', 'original_store')),
         'UNIFIED_FIXED_CANDIDATE_OWNER_EXACT_REQUEST_JOIN')
    metadata_raw = _retained_input(row['owning_integration_binding_ref'])
    metadata = document(metadata_raw)
    need(type(metadata) is dict and set(metadata) == {'schema_version', 'status', 'registration_ref',
         'owner_selected_acceptance_ref', 'source_git'} and
         metadata['schema_version'] == ROOT_INTEGRATION_BINDING_SCHEMA and metadata['status'] == 'active' and
         metadata['owner_selected_acceptance_ref'] == row['owner_selected_acceptance_ref'] and
         metadata['source_git'] == selected['source_git'], 'UNIFIED_FIXED_CANDIDATE_ROOT_METADATA_JOIN')
    _root_integration_ref(metadata['registration_ref'], 'candidate_Root_registration')
    return binding, metadata_raw
