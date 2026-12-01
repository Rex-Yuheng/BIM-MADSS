"""Finish one authenticated saved-reference publication on the original Owner.

No preparation, claim, ENV/ECO evaluation or reference kernel is callable here.
The old response remains separate from this exact continuation observation.
"""
from copy import deepcopy
import base64
import hashlib
import json

from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import need

SCHEMA = 'mas-original-reference-publication-continuation/1.0'
CONTROL = 'mas-original-reference-publication-control/1.0'
OPERATION = 'unified_assessment_saved_reference_publication'
REASON = 'MODEL_REFERENCE_EXACT_ORIGINAL_RESULT_JOIN'


def reference_command(command):
    if type(command) is not dict:return False
    keys={'schema_version','preparation_id','input_sha256','scope','request_id','path_id','reference_method','reference_dependency_sha256'}
    if set(command)!=keys or command['schema_version']!='mas-canonical-assessment-analyze/1.0' or command['path_id'] not in ('Path_A','Path_B'):return False
    method=command.get('reference_method')
    if method not in ('gwp-environment-uuid-at-model-layer-thickness/1.2','gwp-environment-uuid-at-model-layer-thickness/1.3','gwp-environment-uuid-at-model-layer-thickness/1.4','gwp-environment-uuid-at-model-layer-thickness/1.5'):return False
    return (type(command['scope']) is dict and type(command['input_sha256']) is str and len(command['input_sha256'])==64
        and type(command['reference_dependency_sha256']) is str and len(command['reference_dependency_sha256'])==64
        and command['request_id']=='canonical-gwp-reference:'+command['path_id']+':'+method+':'+command['input_sha256']+':'+command['reference_dependency_sha256'])


def rejection(command, returned):
    if not reference_command(command) or type(returned) not in (tuple,list) or len(returned)!=2 or returned[0]!=422 or type(returned[1]) is not bytes:return False
    try:
        value=json.loads(returned[1])
        return value.get('schema_version')=='mas-material-pipeline-status/1.0' and value.get('status')=='unavailable' and value.get('reason')==REASON
    except (ValueError,TypeError,AttributeError):return False


def origin_valid(origin):
    return (type(origin) is dict and set(origin)=={'owner_pid','transport_instance_id'} and type(origin['owner_pid']) is int
        and origin['owner_pid']>0 and type(origin['transport_instance_id']) is str and bool(origin['transport_instance_id']))


def control(command, returned, origin):
    need(rejection(command,returned) and origin_valid(origin),'EXACT_ORIGINAL_REFERENCE_REJECTION_REQUIRED')
    return {'schema_version':CONTROL,'request_id':command['request_id'],'command':deepcopy(command),
        'original_response_status':returned[0],'original_response_base64':base64.b64encode(returned[1]).decode('ascii'),
        'original_owner_origin':deepcopy(origin)}


def control_parts(value):
    need(type(value) is dict and set(value)=={'schema_version','request_id','command','original_response_status','original_response_base64','original_owner_origin'}
        and value['schema_version']==CONTROL,'CLOSED_ORIGINAL_REFERENCE_CONTINUATION_CONTROL_REQUIRED')
    returned=(value['original_response_status'],base64.b64decode(value['original_response_base64'],validate=True))
    need(value['request_id']==value['command'].get('request_id') and rejection(value['command'],returned)
        and origin_valid(value['original_owner_origin']),'EXACT_ORIGINAL_REFERENCE_CONTINUATION_CONTROL_REQUIRED')
    return value['command'],returned,value['original_owner_origin']


def _saved(saved, scope, input_sha=None):
    result=saved['result']
    need(saved['result_id']==result['result_id'] and digest(result)==saved['result_sha256'] and result['scope']==scope
        and result.get('sealed') is True and (input_sha is None or result['input_sha256']==input_sha),'REFERENCE_CONTINUATION_EXACT_SEALED_RESULT_REQUIRED')


def continue_saved(service, payload):
    """Original serial phase completion only; absent/running evidence never writes."""
    command,returned,origin=control_parts(payload)
    service._serial();owner=getattr(service,'canonical_assessment',None)
    if owner is None:return None
    owner._permission('analyze_assessment')
    current={key:deepcopy(command[key]) for key in ('preparation_id','scope','input_sha256')}
    ns=owner.entry.namespace
    with owner.entry.mutex:
        prepared=ns.preparation(current['preparation_id'],current['scope'],current['input_sha256'])
        need(digest(prepared)==current['input_sha256'] and prepared['scope']==current['scope'],'REFERENCE_CONTINUATION_EXACT_PREPARATION_REQUIRED')
        actual=ns.assessment_operation_state(current)
        if actual['state']!='COMPLETED':return None
        actual_saved=actual['sealed_result'];_saved(actual_saved,current['scope'],current['input_sha256'])
        head=ns.model_head(owner._session())
        if head is None:return None
        model_ref=head['value']['accepted_model_ref'];uid=current['scope']['component_instance_id']
        if head['value'].get('component_inputs',{}).get(uid)!=current:return None
        from .model_acceptance import reference_dependencies
        from .environment_reference_ranges import reference_action,reference_input
        snapshot=reference_dependencies(owner,model_ref,[prepared])
        action=reference_action(current,prepared,actual_saved,snapshot,reference_method=command['reference_method'])
        legacy_quantity_routes=action is None or action['body']!=command
        if legacy_quantity_routes:
            action=reference_action(current,prepared,actual_saved,snapshot,reference_method=command['reference_method'],
                legacy_quantity_routes=True)
        if action is None or action['body']!=command:return None
        previous=getattr(owner,'_model_reference_dependencies',None)
        owner._model_reference_dependencies=snapshot
        try:bundle=reference_input(prepared,actual_saved,owner=owner,reference_method=command['reference_method'],
            legacy_quantity_routes=legacy_quantity_routes)
        finally:owner._model_reference_dependencies=previous
        sha=digest(bundle);reference=ns.known_preparation_state('gwp-reference:'+sha,current['scope'],sha)
        if reference['state']!='COMPLETED':return None
        saved=reference['sealed_result'];_saved(saved,current['scope'],sha)
        need(ns.preparation('gwp-reference:'+sha,current['scope'],sha)==bundle,'REFERENCE_CONTINUATION_ORIGINAL_BUNDLE_CHANGED')
        facts=saved['result']['facts'];actual_ref={k:actual_saved[k] for k in ('result_id','result_sha256')}
        need(facts['schema_version']==command['reference_method'] and facts['scope']==current['scope']
            and facts['actual_result_ref']==actual_ref
            and facts['resolved_reference_inputs'].get('accepted_model_ref')==prepared.get('accepted_model_ref'),
            'REFERENCE_CONTINUATION_ORIGINAL_RESULT_JOIN_REQUIRED')
        ref={k:saved[k] for k in ('result_id','result_sha256')}
        owner._permission('analyze_assessment')
        need(ns.bind_model_reference(owner._session(),model_ref,current,ref) is True,'REFERENCE_CONTINUATION_CURRENT_MODEL_CHANGED')
        owner._publish(prepared,actual_saved)
        value={**deepcopy(actual),'scope':deepcopy(current['scope']),'schema_version':SCHEMA,'state':'COMPLETED','operation_outcome':'settled',
            'request_id':command['request_id'],'original_command_sha256':digest(command),'scientific_input_ref':current,
            'accepted_model_ref':deepcopy(model_ref),'actual_result_ref':actual_ref,'reference_result_ref':ref,
            'reference_method':command['reference_method'],'reference_dependency_sha256':command['reference_dependency_sha256'],
            'gwp_reference_state':deepcopy(reference),'original_store_persisted':True,
            'reference_head_bound':True,'saved_publication_updated':True,'original_operation_replayed':False,
            'reference_preparation_called':False,'ENV_called':False,'ECO_called':False,'reference_kernel_called':False,
            'recovery_origin':deepcopy(origin),'original_rejection_response_status':returned[0],
            'original_rejection_response_sha256':hashlib.sha256(returned[1]).hexdigest()}
        need(proof(command,returned,origin,value),'REFERENCE_CONTINUATION_SAVED_PROOF_REQUIRED')
        return value


def proof(command, returned, origin, value):
    try:
        if not rejection(command,returned) or not origin_valid(origin) or type(value) is not dict:return False
        current={k:command[k] for k in ('preparation_id','scope','input_sha256')}
        if (value.get('schema_version')!=SCHEMA or value.get('state')!='COMPLETED' or value.get('operation_outcome')!='settled'
            or value.get('request_id')!=command['request_id'] or value.get('original_command_sha256')!=digest(command)
            or value.get('scientific_input_ref')!=current or value.get('scope')!=current['scope']
            or value.get('reference_method')!=command['reference_method'] or value.get('reference_dependency_sha256')!=command['reference_dependency_sha256']
            or value.get('recovery_origin')!=origin or value.get('original_rejection_response_status')!=422
            or value.get('original_rejection_response_sha256')!=hashlib.sha256(returned[1]).hexdigest()
            or any(value.get(k) is not True for k in ('original_store_persisted','reference_head_bound','saved_publication_updated'))
            or any(value.get(k) is not False for k in ('original_operation_replayed','reference_preparation_called','ENV_called','ECO_called','reference_kernel_called'))):return False
        _saved(value['sealed_result'],current['scope'],current['input_sha256'])
        reference=value['gwp_reference_state']
        if reference['state']!='COMPLETED':return False
        _saved(reference['sealed_result'],current['scope'])
        actual_ref={k:value['sealed_result'][k] for k in ('result_id','result_sha256')}
        ref={k:reference['sealed_result'][k] for k in ('result_id','result_sha256')}
        facts=reference['sealed_result']['result']['facts']
        return (value['actual_result_ref']==actual_ref and value['reference_result_ref']==ref
            and facts['schema_version']==command['reference_method'] and facts['scope']==current['scope']
            and facts['actual_result_ref']==actual_ref and type(value.get('accepted_model_ref')) is dict)
    except (ValueError,KeyError,TypeError,AttributeError):return False
