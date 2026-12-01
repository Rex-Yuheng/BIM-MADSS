"""Original Store coordination with fixed owner seams; no new Store/schema.

Pure fixture entry below tests this same sequencing with explicit in-memory
test doubles. The public production entry only accepts original entry class.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from jsonschema import Draft202012Validator

from .unified_env_producer_candidate import prepare_unified_env_source_candidate
from .unified_env_reader_candidate import need
from . import unified_env_owner_acceptance as owner_integration
from .unified_env_request_candidate import validate_request, operation_ids


INPUTS=frozenset(('request_raw','original_input_raw','supplement_raw','evidence_items','item_roles'))


def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')


def sha(raw): return hashlib.sha256(raw).hexdigest()


def _schema(name,value):
    schema=json.loads(Path(__file__).with_name(name).read_bytes())
    need(not list(Draft202012Validator(schema).iter_errors(value)),'UNIFIED_OWNER_ENVELOPE_SCHEMA:'+name)


def _execution_envelope(*,request,request_raw,operation_id,job,session,facts,inspection,fixture):
    accepted=inspection['facts']['local_project_acceptance']
    envelope={'schema_version':('mas-env-owner-execution-fixture/1.0' if fixture else
                               'mas-env-owner-execution/1.0-source-candidate'),
        'owner':'VERIFY_SYNTHETIC_ENV' if fixture else 'ENV',
        'status':'fixture_only_not_admitted' if fixture else 'owner_executed',
        'operation_id':operation_id,'job_id':job,'result_id':job+'_RESULT',
        'scope':request['scope'],'request_sha256':sha(request_raw),'input_sha256':sha(request_raw),
        'shared_input_sha256':session['input_sha256'],'session_sha256':session['session_sha256'],
        'ENV_result_sha256':facts['ENV_result_sha256'],
        'accepted_record':{'record_id':accepted['acceptance_id'],'bytes':accepted['record_bytes'],
                           'sha256':accepted['record_sha256']},
        'current_binding':accepted['current_binding'],'method_binding':request['method_binding'],
        'claim_scope':accepted['claim_scope'],'source_manifest_sha256':request['source_manifest_sha256'],
        'inner_result_role':'deterministic_calculation_trace'}
    _schema('owner_execution.schema.json',envelope)
    return envelope


def _inspection_matches(value,entry,request_raw,expected_status):
    need(type(value) is dict and value.get('status')==expected_status,
         'INDEPENDENT_UNIFIED_OWNER_INSPECTION_REQUIRED')
    need(value.get('input_sha256')==sha(request_raw) and
         value.get('facts',{}).get('local_project_acceptance',{}).get('status')=='accepted' and
         value['facts']['local_project_acceptance'].get('original_store')==entry.project,
         'UNIFIED_OWNER_PROJECT_FULL_REQUEST_JOIN')
    entry._require_accepted_project_binding(value,sha(request_raw))


def produce_unified_env_owner_result_v1(*,owner_inspection,original_project,request_raw,read,session):
    from .shared_env_entries_candidate import evaluate_path_a_env_candidate, read_session_result_candidate
    delivery=evaluate_path_a_env_candidate(session=session,profile=read['profile'],objects=read['objects'])
    read_session_result_candidate(expected_session=session,delivery=delivery)
    facts={'request_sha256':sha(request_raw),'component_id':original_project['scope']['component_id'],
        'shared_ENV_input_sha256':session['input_sha256'],'session_sha256':session['session_sha256'],
        'ENV_result':delivery['ENV_result'],'ENV_result_sha256':delivery['ENV_result_sha256'],
        'owner_acceptance':owner_inspection['facts'],'source_joins':read['source_joins'],
        'original_instance_selection':read['original_instance_selection'],'snapshot_binding':read['snapshot_binding'],
        'assessment_grain':'per_instance_wall_material_aggregate','whole_wall_sum':False,
        'formal_consumption_allowed':False}
    return {'input_sha256':sha(request_raw),'facts':facts}


def _start(entry,scientific_inputs,inspect_owner,produce_owner,expected_status,*,fixture=False):
    if not fixture:
        from mas_installed_product.local_entry import LocalProjectBaselineEntry
        need(type(entry) is LocalProjectBaselineEntry and
             inspect_owner is owner_integration.inspect_unified_env_owner_acceptance_v1 and
             produce_owner is produce_unified_env_owner_result_v1,'FIXED_ORIGINAL_OWNER_EXECUTION_ONLY')
    need(type(scientific_inputs) is dict and set(scientific_inputs)==INPUTS,
         'UNIFIED_ENV_CLOSED_ORIGINAL_INPUTS_REQUIRED')
    if not fixture:
        from .first_wall_producer import _local_acceptance_installed_binding
        need(_local_acceptance_installed_binding().get('schema_version') !=
             'mas-local-project-acceptance-binding/1.1-source-candidate',
             'RETAINED_RESULT_READ_USE_DOES_NOT_AUTHORIZE_START')
    inputs=copy.deepcopy(scientific_inputs)
    read,session=prepare_unified_env_source_candidate(**{key:value for key,value in inputs.items() if key!='request_raw'})
    request=validate_request(inputs['request_raw'],inputs,read,session)
    need(request['scope']==entry.project['scope'],'UNIFIED_ORIGINAL_PROJECT_REQUEST_SCOPE_JOIN')
    preparation_id,operation_id=operation_ids(inputs['request_raw'])
    need(read['profile']['case_id']==request['scope']['case_id'] and
         session['mode_id']==request['scope']['mode_id'],'UNIFIED_SHARED_PROFILE_REQUEST_SCOPE_JOIN')
    need(read['workflow_path']=='path_a','ORIGINAL_PATH_A_STORE_RUN_ONLY_B_READS_EXISTING_ENV_REFERENCE')
    persisted_raw=inputs['request_raw']
    input_sha=sha(persisted_raw)
    job=None;claimed=False;sealed=False
    with entry.mutex:
        entry._same_original_store()
        try:
            owner_args={'original_store':entry.owner,'project_scope_raw':entry.project_scope_raw,**inputs}
            inspection=inspect_owner(**owner_args)
            _inspection_matches(inspection,entry,inputs['request_raw'],expected_status)
            stored=entry.namespace.prepare_original_raw(preparation_id,request['scope'],input_sha,persisted_raw)
            need(stored==persisted_raw,'UNIFIED_EXACT_PREPARATION_READBACK')
            job,claimed=entry.namespace.claim(preparation_id,operation_id,request['scope'],input_sha)
            if claimed is not True:
                state=entry.namespace.status(job,request['scope'],input_sha)
                if state['state']=='COMPLETED':
                    prior=state['sealed_result']
                    return entry.read_result(result_id=prior['result_id'],result_sha256=prior['result_sha256'])
                return state
            entry._same_original_store()
            routed=produce_owner(original_project=entry.project,request_raw=inputs['request_raw'],
                read=read,session=session,owner_inspection=inspection)
            need(type(routed) is dict and routed.get('input_sha256')==input_sha and
                 type(routed.get('facts')) is dict,'UNIFIED_OWNER_RESULT_INPUT_JOIN')
            routed=json.loads(canonical(routed))
            facts=routed['facts']
            need(facts.get('request_sha256')==sha(inputs['request_raw']) and
                 facts.get('component_id')==entry.project['scope']['component_id'] and
                 facts.get('shared_ENV_input_sha256')==session['input_sha256'] and
                 facts.get('session_sha256')==session['session_sha256'] and
                 facts.get('ENV_result_sha256')==sha(canonical(facts.get('ENV_result'))),
                 'UNIFIED_OWNER_FACTS_REQUEST_SCOPE_SESSION_ENV_JOIN')
            repeated=inspect_owner(**owner_args)
            _inspection_matches(repeated,entry,inputs['request_raw'],expected_status)
            # Currentness is owned by the repeated fixed inspector; no local
            # receipt is silently upgraded and no changed acceptance is hidden.
            need(repeated==inspection,'UNIFIED_OWNER_ACCEPTANCE_CHANGED_DURING_RUN')
            entry._same_original_store()
            # Minted only here, after the original claim and repeated fixed owner
            # inspection. The standalone pure producer never emits this envelope.
            # Its inner candidate payload is retained byte-identically as trace.
            facts['owner_execution']=_execution_envelope(request=request,request_raw=inputs['request_raw'],
                operation_id=operation_id,job=job,session=session,facts=facts,inspection=repeated,fixture=fixture)
            result={'result_id':job+'_RESULT','scope':request['scope'],'input_sha256':input_sha,
                'sealed':True,'formal_consumption_allowed':False,'facts':facts,'report_view':facts,
                'explanation_view':facts,'mechanism':routed,'local_project_binding':copy.deepcopy(entry.project)}
            state=entry.namespace.seal(job,request['scope'],input_sha,result)
            sealed=True
            need(state['state']=='COMPLETED','UNIFIED_ORIGINAL_SEAL_COMPLETED_REQUIRED')
            prior=state['sealed_result']
            need(prior['result']==result and prior['result_sha256']==sha(canonical(result)),
                 'UNIFIED_ORIGINAL_SEALED_BYTES_READBACK')
            return entry.read_result(result_id=prior['result_id'],result_sha256=prior['result_sha256'])
        except BaseException as error:
            entry.last_failure=error
            if claimed and not sealed:
                try:
                    entry._same_original_store()
                    entry.namespace.terminal(job,request['scope'],input_sha,'FAILED')
                except BaseException as secondary:
                    entry.secondary_failures.append(secondary)
            raise


def start_unified_env_on_original_entry_candidate(entry,*,scientific_inputs):
    from mas_installed_product.local_entry import LocalProjectBaselineEntry
    need(type(entry) is LocalProjectBaselineEntry,'GENUINE_ORIGINAL_ENTRY_REQUIRED')
    return _start(entry,scientific_inputs,
        owner_integration.inspect_unified_env_owner_acceptance_v1,
        produce_unified_env_owner_result_v1,
        'LOCAL_BASELINE_INPUTS_PREVALIDATED')


def run_unified_env_coordination_fixture(entry,*,scientific_inputs,fixture_owner):
    need(fixture_owner.evidence_class=='VERIFY_SYNTHETIC_NOT_ADMITTED',
         'EXPLICIT_COORDINATION_FIXTURE_REQUIRED')
    return _start(entry,scientific_inputs,fixture_owner.inspect,fixture_owner.produce,
                  'LOCAL_BASELINE_INPUTS_PREVALIDATED',fixture=True)


def _current_owner_join(envelope,inspection,request,request_raw,result,reference,session):
    _schema('owner_execution.schema.json',envelope)
    need(envelope['schema_version']=='mas-env-owner-execution/1.0-source-candidate' and
         envelope['owner']=='ENV' and envelope['status']=='owner_executed','PRODUCTION_OWNER_EXECUTION_REQUIRED')
    accepted=inspection['facts']['local_project_acceptance']
    need(inspection['status']=='LOCAL_BASELINE_INPUTS_PREVALIDATED' and
         inspection['input_sha256']==sha(request_raw)==reference['input_sha256'],
         'CURRENT_OWNER_FULL_REQUEST_JOIN')
    need(envelope['accepted_record']=={'record_id':accepted['acceptance_id'],
        'bytes':accepted['record_bytes'],'sha256':accepted['record_sha256']} and
        envelope['current_binding']==accepted['current_binding'] and
        envelope['method_binding']==request['method_binding']==accepted['method_binding'] and
        envelope['claim_scope']==accepted['claim_scope'],'CURRENT_OWNER_ACCEPTANCE_BINDING_JOIN')
    facts=result['facts'];preparation_id,operation_id=operation_ids(request_raw)
    need(reference['preparation_id']==preparation_id and envelope['operation_id']==operation_id and
         envelope['job_id']+'_RESULT'==envelope['result_id']==reference['result_id']==result['result_id'] and
         envelope['scope']==result['scope']==request['scope'] and
         envelope['request_sha256']==envelope['input_sha256']==reference['input_sha256'] and
         envelope['shared_input_sha256']==facts['shared_ENV_input_sha256']==request['shared_input_hash'] and
         envelope['shared_input_sha256']==session['input_sha256'] and
         envelope['session_sha256']==facts['session_sha256']==session['session_sha256'] and
         envelope['ENV_result_sha256']==reference['ENV_result_sha256']==sha(canonical(facts['ENV_result'])) and
         envelope['source_manifest_sha256']==request['source_manifest_sha256'],
         'CURRENT_OWNER_STORED_RESULT_IDENTITY_JOIN')


def _open_existing(entry,reference,consuming_path,*,fixture=False):
    if not fixture:
        from mas_installed_product.local_entry import LocalProjectBaselineEntry
        need(type(entry) is LocalProjectBaselineEntry,'GENUINE_ORIGINAL_ENTRY_REQUIRED')
    need(consuming_path in ('path_a','path_b'),'EXPLICIT_CONSUMING_PATH_REQUIRED')
    need(type(reference) is dict and set(reference)=={'preparation_id','input_sha256','result_id',
        'result_sha256','ENV_result_sha256','mode_id'},'EXACT_IMMUTABLE_RESULT_REFERENCE_REQUIRED')
    need(reference['mode_id']==entry.project['scope']['mode_id'],'CROSS_MODE_REFERENCE_REJECTED')
    with entry.mutex:
        entry._same_original_store()
        raw=entry.namespace.preparation_original_raw(reference['preparation_id'],
            entry.project['scope'],reference['input_sha256'])
        need(sha(raw)==reference['input_sha256'],'EXISTING_PREPARATION_RAW_HASH_REQUIRED')
        carrier,original_raw,ledger=entry.read_result_original_raw(
            result_id=reference['result_id'],result_sha256=reference['result_sha256'])
        result=carrier['result']
        need(result['input_sha256']==reference['input_sha256'] and
             result['facts']['ENV_result_sha256']==reference['ENV_result_sha256'] and
             sha(original_raw)==reference['result_sha256'], 'EXISTING_ENV_REFERENCE_JOIN')
        envelope=result['facts'].get('owner_execution')
        admission={'schema_version':'mas-env-read-admission/1.0-source-candidate','status':'history_only',
            'reason':'FIXTURE_NEVER_PRODUCTION_CURRENT' if fixture else 'OWNER_EXECUTION_ENVELOPE_ABSENT',
            'reference':copy.deepcopy(reference),'scope':copy.deepcopy(entry.project['scope']),
            'current_owner_acceptance':None,'owner_execution':copy.deepcopy(envelope)}
        if not fixture and envelope is not None:
            try:
                _schema('owner_execution.schema.json',envelope)
                need(envelope['schema_version']=='mas-env-owner-execution/1.0-source-candidate' and
                     envelope['owner']=='ENV' and envelope['status']=='owner_executed',
                     'PRODUCTION_OWNER_EXECUTION_REQUIRED')
                # Restore original immutable bytes and recheck the fixed current
                # owner for this exact persisted request; never claim/evaluate.
                from .retained_result_read_use_candidate import inspect_installed_retained_read_use_candidate
                retained_admission = inspect_installed_retained_read_use_candidate(
                    result_raw=original_raw, request_raw=raw, reference=reference,
                    original_store=entry.project, consuming_path=consuming_path)
                if retained_admission is not None:
                    admission = retained_admission
                else:
                    inputs=owner_integration.restore_unified_env_inputs_v1(request_raw=raw)
                    inspection=owner_integration.inspect_unified_env_owner_acceptance_v1(
                        original_store=entry.owner,project_scope_raw=entry.project_scope_raw,**inputs)
                    entry._require_accepted_project_binding(inspection,reference['input_sha256'])
                    _,session=prepare_unified_env_source_candidate(**{key:value for key,value in inputs.items()
                                                                      if key!='request_raw'})
                    _current_owner_join(envelope,inspection,json.loads(raw),raw,result,reference,session)
                    admission.update(status='current_accepted',reason='FIXED_CURRENT_OWNER_EXACT_RESULT_ACCEPTED',
                        current_owner_acceptance=copy.deepcopy(inspection['facts']['local_project_acceptance']))
            except Exception as error:
                admission.update(status='history_only',reason=getattr(error,'code',type(error).__name__))
        _schema('retained_result_read_admission.schema.json' if admission['schema_version'] ==
                'mas-env-read-admission/1.3-source-candidate' else 'read_admission.schema.json', admission)
        entry._same_original_store()
        return {'reference':copy.deepcopy(reference),'consuming_path':consuming_path,
            'carrier':carrier,'original_result_raw':original_raw,'original_readback_ledger':ledger,
            'ENV_called':False,'preparation_created':False,'job_created':False,'result_sealed':False,
            'read_admission':admission}


def open_analysis_report_on_original_entry_candidate(entry,*,reference,consuming_path):
    from mas_installed_product.local_entry import LocalProjectBaselineEntry
    need(type(entry) is LocalProjectBaselineEntry,'GENUINE_ORIGINAL_ENTRY_REQUIRED')
    return _open_existing(entry,reference,consuming_path)


def open_analysis_report_fixture(entry,*,reference,consuming_path):
    need(entry.evidence_class=='VERIFY_SYNTHETIC_NOT_ADMITTED','EXPLICIT_COORDINATION_FIXTURE_REQUIRED')
    return _open_existing(entry,reference,consuming_path,fixture=True)
