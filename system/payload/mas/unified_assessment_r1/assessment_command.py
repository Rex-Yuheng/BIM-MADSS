"""Forward the exact registered Analyze command to the original Owner."""
import json
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

ACTUAL_FIRST_MODEL_POLICY = 'mas-actual-first-model-analysis/1.0'


def model_execution_fields(value):
    if 'execution_policy' not in value:
        return {}
    if value.get('execution_policy') != ACTUAL_FIRST_MODEL_POLICY:
        raise ValueError('SUPPORTED_MODEL_EXECUTION_POLICY_REQUIRED')
    return {'execution_policy': ACTUAL_FIRST_MODEL_POLICY}


def selected_model_execution_fields(owner):
    installed = getattr(owner.service.pipeline_authority, '_installed_runtime', None)
    record = getattr(getattr(installed, 'lifecycle', None), 'record', {})
    return ({'execution_policy': ACTUAL_FIRST_MODEL_POLICY}
            if ACTUAL_FIRST_MODEL_POLICY in record.get('minimum_store_reader', ()) else {})


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def analyze_original(raw, *, read_operation=False):
    from application_endpoints_r1 import current_owner_endpoint
    value = json.loads(raw)
    if read_operation:
        fields = {'expected_owner_pid', 'expected_owner_session_id', 'operation', 'command', 'action'}
        action = value.get('action') if type(value) is dict else None
        controlled = action in ('pause', 'resume', 'end')
        expected = (fields | {'control_revision'},) if controlled else (fields, fields | {'original_owner_origin'})
        if (action not in ('read','release','stop','pause','resume','end') or set(value) not in expected
                or value['operation'] != 'unified_assessment_analyze'
                or type(value['expected_owner_pid']) is not int or value['expected_owner_pid'] <= 0
                or type(value['expected_owner_session_id']) is not str
                or __import__('re').fullmatch('[a-f0-9]{32}', value['expected_owner_session_id']) is None):
            raise ValueError('EXACT_ORIGINAL_ANALYSIS_OPERATION_READ_REQUIRED')
        if controlled and (type(value['control_revision']) is not int or not 0 <= value['control_revision'] < 2**53):
            raise ValueError('EXACT_CURRENT_MODEL_CONTROL_REVISION_REQUIRED')
        if (controlled or action == 'stop') and ('original_owner_origin' in value or type(value['command']) is not dict
                or value['command'].get('schema_version') != 'mas-canonical-model-analyze/1.0'):
            raise ValueError('EXACT_CURRENT_MODEL_STOP_REQUIRED')
        if 'original_owner_origin' in value:
            origin=value['original_owner_origin']
            if (type(origin) is not dict or set(origin)!={'owner_pid','transport_instance_id'}
                    or type(origin['owner_pid']) is not int or origin['owner_pid']<=0
                    or type(origin.get('transport_instance_id')) is not str
                    or __import__('re').fullmatch('[a-f0-9]{32}',origin['transport_instance_id']) is None):
                raise ValueError('EXACT_ORIGINAL_ANALYSIS_OWNER_ORIGIN_REQUIRED')
        value = value['command']
    validate_command(value, read_operation=read_operation)
    request = Request(current_owner_endpoint()["base_url"] + ("/project-lifecycle/operation-read" if read_operation else "/assessment/analyze"), data=raw,
        headers={"Content-Type": "application/json", "Accept": "application/json"}, method="POST")
    try:
        response = build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=50)
    except HTTPError as error:
        response = error
    with response:
        body = response.read(32 * 1024 * 1024 + 1)
        if len(body) > 32 * 1024 * 1024 or response.headers.get_content_type() != "application/json" or type(json.loads(body)) is not dict:
            raise ValueError("BOUNDED_ORIGINAL_ANALYZE_RESPONSE_REQUIRED")
        return response.code, body


def generation_fields(value):
    """Operation identity only; never part of scientific operands or quantity keys."""
    import re
    if 'operation_generation_sha256' not in value:
        return {}
    generation = value['operation_generation_sha256']
    if (value.get('path_id') not in ('Path_A', 'Path_B') or 'reference_method' in value
            or type(generation) is not str or re.fullmatch('[a-f0-9]{64}', generation) is None):
        raise ValueError('EXACT_ASSESSMENT_OPERATION_GENERATION_REQUIRED')
    return {'operation_generation_sha256': generation}


def model_request_identity(value):
    import hashlib
    payload = {key: value[key] for key in ('accepted_model_ref', 'input_context_sha256')}
    payload.update(generation_fields(value))
    payload.update(model_execution_fields(value))
    sha = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    return 'canonical-model-analyze:' + value['path_id'] + ':' + sha


def component_request_identity(value):
    generation = generation_fields(value)
    return ('canonical-assessment-analyze:' + value['path_id'] + ':' + value['input_sha256']
        + (':generation:' + generation['operation_generation_sha256'] if generation else ''))


def selected_generation_fields(owner, path_id):
    method = {'Path_A': 'current_clear_generation', 'Path_B': 'current_analysis_generation'}[path_id]
    getter = getattr(owner.entry.namespace, method, None)
    generation = getter(owner._session()) if callable(getter) else None
    return generation_fields({'path_id': path_id, 'operation_generation_sha256': generation}) if generation is not None else {}


def validate_current_generation(owner, command):
    if generation_fields(command) != selected_generation_fields(owner, command['path_id']):
        raise ValueError('ORIGINAL_ANALYSIS_GENERATION_NOT_CURRENT')


def validate_command(value, *, read_operation=False):
    """Closed transport shapes; domain/Store acceptance remains original Owner."""
    import hashlib,re
    def need(value):
        if not value:raise ValueError('CANONICAL_EXACT_REGISTERED_ANALYZE_COMMAND_REQUIRED')
    need(type(value) is dict and value.get('path_id') in ('Path_A','Path_B'))
    generation=generation_fields(value)
    model=value.get('schema_version')=='mas-canonical-model-analyze/1.0'
    if model:
        need(set(value)=={'schema_version','request_id','accepted_model_ref','input_context_sha256','path_id'} | set(generation) | set(model_execution_fields(value)))
        need(value['request_id']==model_request_identity(value))
        return
    keys={'schema_version','request_id','scope','preparation_id','input_sha256','path_id'} | set(generation)
    reference='reference_method' in value
    if reference:
        keys.add('reference_method')
        bound='reference_dependency_sha256' in value
        if bound:keys.add('reference_dependency_sha256')
        need(value.get('reference_method') in (('gwp-environment-uuid-at-model-layer-thickness/1.0','gwp-environment-uuid-at-model-layer-thickness/1.1','gwp-environment-uuid-at-model-layer-thickness/1.2','gwp-environment-uuid-at-model-layer-thickness/1.3','gwp-environment-uuid-at-model-layer-thickness/1.4','gwp-environment-uuid-at-model-layer-thickness/1.5') if read_operation else ('gwp-environment-uuid-at-model-layer-thickness/1.5',)))
        need(bound or (read_operation and value.get('reference_method') in ('gwp-environment-uuid-at-model-layer-thickness/1.0','gwp-environment-uuid-at-model-layer-thickness/1.1')))
        suffix=''
        if bound:
            need(type(value['reference_dependency_sha256']) is str and re.fullmatch('[a-f0-9]{64}',value['reference_dependency_sha256']) is not None)
            suffix=':'+value['reference_dependency_sha256']
        need(value.get('request_id')=='canonical-gwp-reference:'+value['path_id']+':'+value['reference_method']+':'+str(value.get('input_sha256'))+suffix)
    else:need(value.get('request_id')==component_request_identity(value))
    need(set(value)==keys and value.get('schema_version')=='mas-canonical-assessment-analyze/1.0')
