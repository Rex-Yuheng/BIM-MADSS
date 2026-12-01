"""Single submission of the persisted native packet to the original Owner."""
import hashlib
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def _capture_binding(packet, owner_endpoint):
    building = packet.get("schema_version") == "mas-canonical-building-facade-native-capture/1.0"
    model = packet.get("schema_version") in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1')
    path = "/assessment/building-facades/capture" if building else "/assessment/capture"
    if not owner_endpoint.startswith("http://127.0.0.1:") or not owner_endpoint.endswith(path):
        raise ValueError("SELECTED_ORIGINAL_LOCAL_OWNER_CAPTURE_ENDPOINT_REQUIRED")
    if building:
        raw = json.dumps({key: packet[key] for key in ("assessment_scope", "observation", "scope_confirmation")},
            ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
        request_id = "canonical-building-facade-capture-" + hashlib.sha256(raw).hexdigest()
    elif model:
        observation = {key: value for key, value in packet['observation'].items() if key != 'observed_at_utc'}
        canonical = lambda value: json.dumps(value, ensure_ascii=False, sort_keys=True,
            separators=(',', ':'), allow_nan=False).encode('utf-8')
        sha = hashlib.sha256(canonical(observation)).hexdigest()
        snapshot = packet['snapshot_identity']
        if (snapshot.get('semantic_observation_sha256') != sha or snapshot.get('snapshot_id') !=
                'canonical-model-observation-sha256:' + sha or snapshot.get('full_model_snapshot') is not False):
            raise ValueError('EXACT_NATIVE_MODEL_OBSERVATION_IDENTITY_REQUIRED')
        intent = {'assessment_scope': packet['assessment_scope'], 'catalogue_ref': packet['catalogue_ref'],
                  'semantic_observation_sha256': sha, 'acceptance_intent': packet['acceptance_intent']}
        acceptance = packet['acceptance_intent']
        predecessor = acceptance.get('predecessor_model_head_sha256')
        if (set(acceptance) != {'schema_version','predecessor_model_head_sha256'} or
                acceptance.get('schema_version') != 'mas-model-acceptance-intent/1.0' or
                (predecessor is not None and (type(predecessor) is not str or len(predecessor) != 64 or
                 any(c not in '0123456789abcdef' for c in predecessor)))):
            raise ValueError('EXACT_MODEL_ACCEPTANCE_PREDECESSOR_INTENT_REQUIRED')
        request_id = 'canonical-model-capture-' + hashlib.sha256(canonical(intent)).hexdigest()
    else:
        request_id = "canonical-capture-" + packet["snapshot_identity"]["semantic_observation_sha256"]
    if packet.get("schema_version") not in ("mas-canonical-building-facade-native-capture/1.0", "mas-canonical-component-native-capture/1.0", "mas-canonical-model-native-capture/1.0", 'mas-canonical-model-native-capture/1.1') or packet.get("request_id") != request_id:
        raise ValueError("ORIGINAL_IMMUTABLE_CAPTURE_REQUEST_ID_REQUIRED")
    return request_id, owner_endpoint.removesuffix(path)


def prepare_capture_outcome(packet_raw, *, owner_endpoint):
    packet = json.loads(packet_raw)
    request_id, base = _capture_binding(packet, owner_endpoint)
    outcome = {"request_id": request_id, "packet_sha256": hashlib.sha256(packet_raw).hexdigest(),
               "submission_attempts": None, "status": "OWNER_OUTCOME_UNKNOWN", "automatic_retry_authorized": False, "new_capture_authorized": False}
    host = packet.get("host_binding", {})
    if type(host.get("owner_pid")) is int and type(host.get("transport_instance_id")) is str:
        outcome["continuation"] = {"endpoint": base +
            "/project-lifecycle/operation-read", "expected_owner_pid": host["owner_pid"],
            "expected_owner_session_id": host["transport_instance_id"], "operation": "unified_assessment_capture"}
    return outcome


def submit_capture(packet_raw, *, owner_endpoint, replay):
    outcome = prepare_capture_outcome(packet_raw, owner_endpoint=owner_endpoint)
    return _submit_original(packet_raw, owner_endpoint=owner_endpoint, replay=replay, outcome=outcome)


def _submit_original(packet_raw, *, owner_endpoint, replay, outcome):
    outcome["submission_attempts"] = 1
    replay()
    try:
        with urlopen(Request(owner_endpoint, data=packet_raw, method="POST",
                     headers={"Content-Type": "application/json"}), timeout=30) as response:
            raw = response.read()
            value = json.loads(raw)
            outcome.update(status="OWNER_RESPONSE_RECEIVED", http_status=response.status, owner_response=value,
                           owner_response_sha256=hashlib.sha256(raw).hexdigest())
    except HTTPError as error:
        raw = error.read()
        outcome.update(status="OWNER_HTTP_RESPONSE_RECEIVED", http_status=error.code,
                       owner_response_text=raw.decode("utf-8"), owner_response_sha256=hashlib.sha256(raw).hexdigest())
        try:
            value=json.loads(raw)
            if type(value) is dict:outcome['owner_response']=value
        except (ValueError,UnicodeError):pass
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        outcome.update(status="OWNER_OUTCOME_UNKNOWN", first_error_type=type(error).__name__, first_error=str(error),
                       recovery="Resume the original request/packet in the original Owner; do not recapture or resubmit automatically.")
    replay()
    return outcome


def _analysis_generation_fields(command):
    import re
    if 'operation_generation_sha256' not in command:
        return {}
    value = command['operation_generation_sha256']
    if command.get('path_id') not in ('Path_A', 'Path_B') or type(value) is not str or re.fullmatch('[a-f0-9]{64}', value) is None:
        raise ValueError('EXACT_ASSESSMENT_OPERATION_GENERATION_REQUIRED')
    return {'operation_generation_sha256': value}


def prepare_analysis_outcome(command_raw, *, owner_endpoint, owner_identity):
    command = json.loads(command_raw)
    if not owner_endpoint.startswith('http://127.0.0.1:') or not owner_endpoint.endswith('/assessment/analyze'):
        raise ValueError('SELECTED_ORIGINAL_LOCAL_OWNER_ANALYZE_ENDPOINT_REQUIRED')
    intent = {key: command[key] for key in ('accepted_model_ref', 'input_context_sha256')}
    intent.update(_analysis_generation_fields(command))
    policy = {}
    if 'execution_policy' in command:
        if command['execution_policy'] != 'mas-actual-first-model-analysis/1.0':
            raise ValueError('SUPPORTED_MODEL_EXECUTION_POLICY_REQUIRED')
        policy = {'execution_policy': command['execution_policy']}
        intent.update(policy)
    if set(command) != {'schema_version','request_id','accepted_model_ref','input_context_sha256','path_id'} | set(_analysis_generation_fields(command)) | set(policy):
        raise ValueError('CLOSED_MODEL_ANALYZE_COMMAND_REQUIRED')
    raw = json.dumps(intent, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    expected = 'canonical-model-analyze:' + command['path_id'] + ':' + hashlib.sha256(raw).hexdigest()
    if command.get('schema_version') != 'mas-canonical-model-analyze/1.0' or command.get('request_id') != expected:
        raise ValueError('ORIGINAL_IMMUTABLE_MODEL_ANALYZE_REQUEST_REQUIRED')
    return {'request_id': expected, 'packet_sha256': hashlib.sha256(command_raw).hexdigest(),
        'status': 'OWNER_OUTCOME_UNKNOWN', 'submission_attempts': None, 'automatic_retry_authorized': False,
        'continuation': {'endpoint': owner_endpoint.removesuffix('/assessment/analyze') + '/project-lifecycle/operation-read',
            'expected_owner_pid': owner_identity['owner_pid'],
            'expected_owner_session_id': owner_identity['transport_instance_id'], 'operation': 'unified_assessment_analyze'}}


def submit_analysis(command_raw, *, owner_endpoint, owner_identity, replay):
    outcome = prepare_analysis_outcome(command_raw, owner_endpoint=owner_endpoint, owner_identity=owner_identity)
    return _submit_original(command_raw, owner_endpoint=owner_endpoint, replay=replay, outcome=outcome)


def continue_analysis(command_raw, *, owner_endpoint, owner_identity, outcome, replay, release=False,
        recovery_owner_identity=None,recovery_owner_endpoint=None):
    expected = prepare_analysis_outcome(command_raw, owner_endpoint=owner_endpoint, owner_identity=owner_identity)
    if any(outcome.get(key) != expected[key] for key in ('request_id', 'packet_sha256', 'continuation')):
        raise ValueError('EXACT_ORIGINAL_MODEL_ANALYSIS_CONTINUATION_REQUIRED')
    command = {key: expected['continuation'][key] for key in ('expected_owner_pid', 'expected_owner_session_id', 'operation')}
    command.update(command=json.loads(command_raw), action='release' if release else 'read')
    destination=expected['continuation']['endpoint']
    if recovery_owner_identity is not None:
        if (type(recovery_owner_identity) is not dict or set(recovery_owner_identity)!={'owner_pid','transport_instance_id'}
                or type(recovery_owner_identity['owner_pid']) is not int or recovery_owner_identity['owner_pid']<=0
                or not recovery_owner_identity['transport_instance_id']
                or type(recovery_owner_endpoint) is not str or not recovery_owner_endpoint.startswith('http://127.0.0.1:')
                or not recovery_owner_endpoint.endswith('/assessment/analyze')):
            raise ValueError('CURRENT_RECOVERY_OWNER_DESCRIPTOR_REQUIRED')
        command.update(expected_owner_pid=recovery_owner_identity['owner_pid'],
            expected_owner_session_id=recovery_owner_identity['transport_instance_id'],original_owner_origin=dict(owner_identity))
        destination=recovery_owner_endpoint.removesuffix('/assessment/analyze')+'/project-lifecycle/operation-read'
    replay()
    try:
        try:
            response = urlopen(Request(destination, data=json.dumps(command, ensure_ascii=False,
                sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8'), method='POST',
                headers={'Content-Type':'application/json'}), timeout=30)
        except HTTPError as error:
            response = error
        with response:
            raw = response.read()
            result = {**outcome, 'status':'OWNER_RESPONSE_RECEIVED', 'http_status':response.code,
                'owner_response':json.loads(raw), 'owner_response_sha256':hashlib.sha256(raw).hexdigest(),
                'continuation_action':command['action'], 'analysis_resubmitted':False}
            if recovery_owner_identity is not None:result['recovery_owner_identity']=dict(recovery_owner_identity)
            original = outcome.get('owner_response') or {}
            if (outcome.get('owner_response_sha256') is not None and (outcome.get('http_status')==503
                    or (outcome.get('http_status')==200 and original.get('analysis_status')=='OUTCOME_UNKNOWN'
                        and not original.get('release_only_reconciliation')))):
                result['original_transport_response_sha256']=outcome['owner_response_sha256']
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        result = {**outcome, 'status':'OWNER_OUTCOME_UNKNOWN', 'first_error_type':type(error).__name__,
            'first_error':str(error), 'continuation_action':command['action'], 'analysis_resubmitted':False}
    replay()
    return result


def analysis_saved(outcome, command_raw):
    value = outcome.get('owner_response')
    return (_saved_analysis_summary_matches(outcome, command_raw)
        and value.get('operation_outcome') != 'unknown' and value.get('analysis_status') != 'OUTCOME_UNKNOWN'
        and not value.get('unsettled_workflow_refs'))


def _saved_analysis_summary_matches(outcome, command_raw):
    command = json.loads(command_raw);value = outcome.get('owner_response', {})
    canonical = json.dumps(command, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    result = value.get('original_result_ref') if type(value) is dict else None
    return (outcome.get('http_status') == 200 and type(value) is dict and
        value.get('schema_version') == 'mas-canonical-model-analysis-result/1.0' and
        value.get('state') == 'COMPLETED' and value.get('original_store_persisted') is True and
        type(result) is dict and type(result.get('result_id')) is str and bool(result['result_id']) and
        type(result.get('result_sha256')) is str and len(result['result_sha256']) == 64 and
        all(c in '0123456789abcdef' for c in result['result_sha256']) and
        value.get('request_id') == command.get('request_id') == outcome.get('request_id') and
        value.get('original_command_sha256') == hashlib.sha256(canonical).hexdigest() and
        value.get('accepted_model_ref') == command.get('accepted_model_ref') and
        value.get('input_context_sha256') == command.get('input_context_sha256') and
        outcome.get('packet_sha256') == hashlib.sha256(command_raw).hexdigest())


def analysis_release_only(outcome, command_raw):
    """Verify the exact original response and terminal write proof for release only."""
    try:
        if not _saved_analysis_summary_matches(outcome, command_raw):
            return False
        value = outcome['owner_response']; original_owner = outcome['continuation']
        proof = value['release_only_reconciliation']
        if (set(proof) != {'schema_version', 'recovery_origin', 'original_command_sha256',
                'original_response_sha256', 'read_only_reconciliation', 'old_request_replayed',
                'release_only', 'settled_workflows'}
                or proof['schema_version'] != 'mas-canonical-model-analysis-release-proof/1.0'
                or proof['recovery_origin'] != {'owner_pid': original_owner['expected_owner_pid'],
                    'transport_instance_id': original_owner['expected_owner_session_id']}
                or proof['original_command_sha256'] != value['original_command_sha256']
                or proof['read_only_reconciliation'] is not True or proof['old_request_replayed'] is not False
                or proof['release_only'] is not True or value.get('operation_outcome') != 'unknown'
                or value.get('analysis_status') != 'OUTCOME_UNKNOWN'):
            return False
        original = json.dumps({key: item for key, item in value.items() if key != 'release_only_reconciliation'},
            ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
        original_sha = proof['original_response_sha256']
        if (hashlib.sha256(original).hexdigest() != original_sha
                or outcome.get('original_transport_response_sha256', original_sha) != original_sha):
            return False
        unsettled = value['unsettled_workflow_refs']; settled = proof['settled_workflows']
        if type(unsettled) is not list or type(settled) is not list or not unsettled or len(unsettled) != len(settled):
            return False
        known = {'NOT_STARTED', 'PREPARED', 'COMPLETED', 'FAILED', 'INTERRUPTED'}
        expected = {(row['instance_id'], row['run_id']) for row in unsettled}
        actual = set()
        for row in settled:
            if (set(row) != {'instance_id', 'run_id', 'revision', 'operations', 'domain_states', 'assessment_state'}
                    or type(row['revision']) is not int or row['revision'] < 0 or type(row['operations']) is not list
                    or type(row['domain_states']) is not dict or set(row['domain_states']) != {'ENV', 'ECO'}
                    or any(state not in known for state in row['domain_states'].values())
                    or row['assessment_state'] not in known):
                return False
            actual.add((row['instance_id'], row['run_id']))
            if any(set(op) != {'role_id', 'operation_id', 'job_id', 'state'}
                    or any(type(op[key]) is not str or not op[key] for key in ('role_id', 'operation_id', 'job_id'))
                    or op['state'] not in {'COMPLETED', 'FAILED', 'INTERRUPTED'} for op in row['operations']):
                return False
            if len({op['operation_id'] for op in row['operations']}) != len(row['operations']):
                return False
        return actual == expected and len(actual) == len(settled)
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def analysis_not_started(outcome, command_raw):
    command=json.loads(command_raw);value=outcome.get('owner_response')
    if (outcome.get('http_status') not in (200,422) or type(value) is not dict
            or outcome.get('packet_sha256')!=hashlib.sha256(command_raw).hexdigest()):return False
    canonical=lambda v:json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
    intent={**command,'schema_version':'mas-canonical-model-analysis-intent/1.0'};sha=hashlib.sha256(canonical(intent)).hexdigest()
    ref=command['accepted_model_ref']
    origin=value.get('recovery_origin')
    original=outcome.get('continuation',{})
    if origin is not None and origin!={'owner_pid':original.get('expected_owner_pid'),'transport_instance_id':original.get('expected_owner_session_id')}:return False
    return (value.get('schema_version')=='mas-canonical-model-analysis-not-started/1.0'
        and value.get('status')==value.get('state')=='NOT_STARTED' and value.get('operation_outcome')=='settled'
        and value.get('original_store_persisted') is False and value.get('request_id')==command['request_id']==outcome.get('request_id')
        and value.get('original_command_sha256')==hashlib.sha256(canonical(command)).hexdigest()
        and value.get('accepted_model_ref')==ref and value.get('scope')==ref['scope']
        and value.get('input_context_sha256')==command['input_context_sha256']
        and value.get('intent_ref')=={'preparation_id':'model-analysis-intent:'+sha,'scope':ref['scope'],'input_sha256':sha}
        and value.get('no_operation')=={'phase':'before_original_prepare','Store_written':False,'original_request_known':False}
        and value.get('read_only_reconciliation') is True and value.get('reason_codes') in
            (['MODEL_ANALYZE_SAVED_PROJECT_INPUTS_CHANGED'],['MODEL_ANALYZE_CURRENT_ACCEPTED_SNAPSHOT_REQUIRED']))


def _model_failure_proof(command, value):
    """Detached projection of the exact qualified original Owner proof predicate."""
    from copy import deepcopy
    def digest(value):
        return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
            separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()
    def need(condition, reason):
        if not condition:raise ValueError(reason)
    ANALYZE = 'mas-canonical-model-analyze/1.0'
    def _intent(command):
        return {**deepcopy(command),'schema_version':'mas-canonical-model-analysis-intent/1.0'}
    def _analyze_identity(command):
        need(type(command) is dict and set(command)=={'schema_version','accepted_model_ref','input_context_sha256','path_id','request_id'} | set(_analysis_generation_fields(command))
            and command['schema_version']==ANALYZE and command['path_id'] in ('Path_A','Path_B'), 'CLOSED_MODEL_ANALYZE_COMMAND_REQUIRED')
        need(command['request_id']=='canonical-model-analyze:'+command['path_id']+':'+digest({
            'accepted_model_ref':command['accepted_model_ref'],'input_context_sha256':command['input_context_sha256'],**_analysis_generation_fields(command)}),
            'MODEL_ANALYZE_ORIGINAL_REQUEST_IDENTITY_REQUIRED')
    try:
        _analyze_identity(command)
        if type(value) is not dict:
            return False
        sha = digest(_intent(command)); ref = command['accepted_model_ref']
        intent_ref = {'preparation_id': 'model-analysis-intent:' + sha,
                      'scope': ref['scope'], 'input_sha256': sha}
        head = value.get('model_head_observation') or {}; origin = value.get('recovery_origin') or {}
        hashed = lambda text: type(text) is str and len(text) == 64 and all(c in '0123456789abcdef' for c in text)
        if not (type(head) is dict and type(origin) is dict
            and value.get('request_id') == command['request_id']
            and value.get('original_command_sha256') == digest(command)
            and value.get('accepted_model_ref') == ref and value.get('scope') == ref['scope']
            and value.get('input_context_sha256') == command['input_context_sha256']
            and value.get('intent_ref') == intent_ref and value.get('state') == 'FAILED'
            and value.get('original_intent_persisted') is True and value.get('operation_outcome') == 'settled'
            and head.get('accepted_model_ref') == ref and head.get('analysis_intent_ref') == intent_ref
            and hashed(head.get('value_sha256')) and hashed(head.get('head_record_sha256',head['value_sha256']))
            and value.get('read_only_reconciliation') is True
            and value.get('old_request_replayed') is False and value.get('original_transport_http_status') == 503
            and hashed(value.get('original_transport_response_sha256'))
            and type(origin.get('owner_pid')) is int and origin['owner_pid'] > 0
            and type(origin.get('transport_instance_id')) is str and bool(origin['transport_instance_id'])
            and value.get('scientific_results_claimed') is False and value.get('analysis_completed') is False):
            return False
        schema = value.get('schema_version')
        delta_head = schema == 'mas-canonical-model-analysis-operation-observation/1.2'
        if ('head_record_sha256' in head) != delta_head:
            return False
        if schema == 'mas-canonical-model-analysis-operation-observation/1.0':
            return (value.get('failed_before_any_scientific_dispatch') is True
                    and value.get('scientific_input_refs') == [] and head.get('component_input_count') == 0)
        if schema not in ('mas-canonical-model-analysis-operation-observation/1.1',
                          'mas-canonical-model-analysis-operation-observation/1.2'):
            return False
        expected = {'schema_version', 'request_id', 'original_command_sha256', 'accepted_model_ref',
                    'input_context_sha256', 'scope', 'intent_ref', 'state', 'original_intent_persisted',
                    'operation_outcome', 'failed_before_any_scientific_dispatch', 'model_head_observation',
                    'scientific_input_refs', 'scientific_results_claimed', 'analysis_completed', 'reason_codes',
                    'recovery_origin', 'read_only_reconciliation', 'original_transport_http_status',
                    'original_transport_response_sha256', 'old_request_replayed',
                    'failed_after_partial_scientific_dispatch', 'partial_failure_reconciliation', 'reconciliation_sha256'}
        if (set(value) != expected or value['failed_before_any_scientific_dispatch'] is not False
                or value['failed_after_partial_scientific_dispatch'] is not True):
            return False
        partial = value['partial_failure_reconciliation']; refs = value['scientific_input_refs']
        if (type(partial) is not dict or set(partial) != {'schema_version', 'model_head_sha256',
                'component_inputs_sha256', 'model_scope_job_states', 'components'} or digest(partial) != value['reconciliation_sha256']
                or partial['schema_version'] != 'mas-model-failed-partial-dispatch-reconciliation/1.0'
                or partial['model_head_sha256'] != head.get('head_record_sha256',head['value_sha256'])
                or type(refs) is not list or not refs
                or type(partial['components']) is not list or len(partial['components']) != len(refs)
                or head['component_input_count'] != len(refs)):
            return False
        def checked_jobs(jobs, scope, excluded_preparation=None):
            if type(jobs) is not list:
                return None
            by_job = {}
            for job in jobs:
                if (type(job) is not dict or set(job) != {'job_id', 'preparation_ref', 'state', 'result_ref'}
                        or job['state'] != 'COMPLETED' or type(job['job_id']) is not str
                        or job['job_id'] in by_job):
                    return None
                prepared = job['preparation_ref']; result = job['result_ref']
                if (type(prepared) is not dict or set(prepared) != {'preparation_id', 'scope', 'input_sha256'}
                        or prepared['scope'] != scope or prepared['preparation_id'] == excluded_preparation
                        or not hashed(prepared['input_sha256']) or type(prepared['preparation_id']) is not str
                        or type(result) is not dict or set(result) != {'result_id', 'result_sha256'}
                        or result['result_id'] != job['job_id'] + '_RESULT' or not hashed(result['result_sha256'])):
                    return None
                by_job[job['job_id']] = job
            return by_job
        if checked_jobs(partial['model_scope_job_states'], ref['scope'], intent_ref['preparation_id']) is None:
            return False
        inputs = {}; completed = 0
        for item in partial['components']:
            if type(item) is not dict or set(item) != {'instance_id', 'scientific_input_ref', 'job_states',
                                                     'domain_states', 'domain_result_refs'}:
                return False
            current = item['scientific_input_ref']; uid = item['instance_id']
            if (type(current) is not dict or set(current) != {'preparation_id', 'scope', 'input_sha256'}
                    or current not in refs or uid in inputs or current['scope'].get('component_instance_id') != uid
                    or not hashed(current['input_sha256']) or not all(current['scope'].get(key) == ref['scope'].get(key)
                        for key in ('project_id', 'assessment_session_id', 'catalogue_ref', 'native_document_unique_id'))):
                return False
            inputs[uid] = current
            jobs = item['job_states']; states = item['domain_states']; results = item['domain_result_refs']
            if type(jobs) is not list or type(states) is not dict or set(states) != {'ENV', 'ECO'} or type(results) is not dict:
                return False
            by_job = checked_jobs(jobs, current['scope'])
            if by_job is None:
                return False
            if set(results) != {domain for domain, state in states.items() if state.get('state') == 'COMPLETED'}:
                return False
            for domain, state in states.items():
                if state.get('state') not in ('NOT_STARTED', 'PREPARED', 'COMPLETED'):
                    return False
                if state['state'] == 'COMPLETED':
                    job = by_job.get(state.get('job_id'))
                    if (job is None or job['preparation_ref'] != {key: state[key] for key in
                            ('preparation_id', 'scope', 'input_sha256')} or job['result_ref'] != results[domain]):
                        return False
                    completed += 1
        return (len(inputs) == len(refs) and partial['component_inputs_sha256'] == digest(inputs) and completed > 0)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def analysis_failed(outcome, command_raw):
    """Accept only the exact original Owner failure proof and transport binding."""
    try:
        command=json.loads(command_raw);value=outcome.get('owner_response')
        if (outcome.get('http_status')!=200 or type(value) is not dict
                or outcome.get('packet_sha256')!=hashlib.sha256(command_raw).hexdigest()):return False
        original=outcome.get('continuation');origin=value.get('recovery_origin');head=value.get('model_head_observation')
        if (type(original) is not dict or type(head) is not dict
                or type(head.get('component_input_count')) is not int
                or value.get('request_id')!=outcome.get('request_id')):return False
        retained_sha=outcome.get('original_transport_response_sha256')
        if retained_sha is not None and value.get('original_transport_response_sha256')!=retained_sha:return False
        return (_model_failure_proof(command,value) and origin=={
            'owner_pid':original.get('expected_owner_pid'),
            'transport_instance_id':original.get('expected_owner_session_id')})
    except (KeyError,TypeError,ValueError,AttributeError):return False


def analysis_wait_finished(outcome, command_raw):
    """An error ends progress polling, without declaring its business outcome."""
    return (analysis_saved(outcome,command_raw) or analysis_not_started(outcome,command_raw)
        or analysis_failed(outcome,command_raw) or analysis_release_only(outcome,command_raw)
        or type(outcome.get('http_status')) is int and outcome['http_status'] not in (200,202))


def continue_capture(packet_raw, *, owner_endpoint, outcome, replay, release=False,
        recovery_owner_identity=None,recovery_owner_endpoint=None):
    """Observe or release that exact original command; never POST capture again."""
    packet = json.loads(packet_raw)
    request_id, base = _capture_binding(packet, owner_endpoint)
    if (packet.get("request_id") != request_id or outcome.get("request_id") != request_id
            or outcome.get("packet_sha256") != hashlib.sha256(packet_raw).hexdigest()):
        raise ValueError("ORIGINAL_CAPTURE_CONTINUATION_PACKET_CHANGED")
    continuation = outcome.get("continuation")
    host = packet.get("host_binding", {})
    if (type(continuation) is not dict or set(continuation) != {"endpoint", "expected_owner_pid",
            "expected_owner_session_id", "operation"} or continuation["operation"] != "unified_assessment_capture"
            or continuation["expected_owner_pid"] != host.get("owner_pid")
            or continuation["expected_owner_session_id"] != host.get("transport_instance_id")
            or continuation["endpoint"] != base + "/project-lifecycle/operation-read"):
        raise ValueError("EXACT_ORIGINAL_CAPTURE_CONTINUATION_REQUIRED")
    command = {key: continuation[key] for key in ("expected_owner_pid", "expected_owner_session_id", "operation")}
    command.update(command=packet, action="release" if release else "read")
    destination=continuation["endpoint"]
    if recovery_owner_identity is not None:
        path='/assessment/building-facades/capture' if packet.get('schema_version')=='mas-canonical-building-facade-native-capture/1.0' else '/assessment/capture'
        if (packet.get('schema_version') not in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1','mas-canonical-building-facade-native-capture/1.0')
                or type(recovery_owner_identity) is not dict or set(recovery_owner_identity)!={'owner_pid','transport_instance_id'}
                or type(recovery_owner_identity['owner_pid']) is not int or recovery_owner_identity['owner_pid']<=0
                or type(recovery_owner_identity['transport_instance_id']) is not str or not recovery_owner_identity['transport_instance_id']
                or type(recovery_owner_endpoint) is not str or not recovery_owner_endpoint.startswith('http://127.0.0.1:')
                or not recovery_owner_endpoint.endswith(path)):
            raise ValueError('CURRENT_CAPTURE_RECOVERY_OWNER_DESCRIPTOR_REQUIRED')
        command.update(expected_owner_pid=recovery_owner_identity['owner_pid'],
            expected_owner_session_id=recovery_owner_identity['transport_instance_id'],
            original_owner_origin={'owner_pid':host['owner_pid'],'transport_instance_id':host['transport_instance_id']})
        destination=recovery_owner_endpoint.removesuffix(path)+'/project-lifecycle/operation-read'
    replay()
    try:
        try:
            response = urlopen(Request(destination, data=json.dumps(command, ensure_ascii=False,
                sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8"), method="POST",
                headers={"Content-Type": "application/json"}), timeout=30)
        except HTTPError as error:
            response = error
        with response:
            raw = response.read()
            value = json.loads(raw)
            result = {**outcome, "status": "OWNER_RESPONSE_RECEIVED", "http_status": response.code,
                "owner_response": value, "owner_response_sha256": hashlib.sha256(raw).hexdigest(),
                "continuation_action": command["action"], "capture_resubmitted": False}
            if recovery_owner_identity is not None:result['recovery_owner_identity']=dict(recovery_owner_identity)
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        result = {**outcome, "status": "OWNER_OUTCOME_UNKNOWN", "first_error_type": type(error).__name__,
            "first_error": str(error), "continuation_action": command["action"], "capture_resubmitted": False}
    replay()
    return result


def facade_capture_saved(packet, value):
    """Persistence is terminal even when native quantities remain WAITING."""
    try:
        canonical=lambda x:json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
        hashed=lambda x:type(x) is str and len(x)==64 and all(c in '0123456789abcdef' for c in x)
        intent={k:packet[k] for k in ('assessment_scope','observation','scope_confirmation')}
        ref=value['native_bim_ref'];quantity=value['building_quantity_ref'];scope=packet['assessment_scope']
        complete=packet['observation']['scope_completeness']=='complete_declared_building_facades'
        return (packet.get('schema_version')=='mas-canonical-building-facade-native-capture/1.0'
            and packet['request_id']=='canonical-building-facade-capture-'+hashlib.sha256(canonical(intent)).hexdigest()
            and packet['snapshot_identity']=={'semantic_observation_sha256':hashlib.sha256(canonical(packet['observation'])).hexdigest()}
            and value.get('schema_version')=='mas-canonical-building-facade-capture-result/1.0'
            and value.get('request_id')==packet['request_id'] and value.get('original_store_persisted') is True
            and value.get('original_command_sha256')==hashlib.sha256(canonical(packet)).hexdigest()
            and value.get('ENV_called') is False and value.get('ECO_called') is False and value.get('LLM_calls')==0
            and type(ref) is dict and set(ref)=={'preparation_id','scope','input_sha256'}
            and value.get('scope')==scope==ref['scope'] and hashed(ref['input_sha256'])
            and ref['preparation_id']=='native-building-facades:'+ref['input_sha256']
            and ((complete and value.get('status')=='PREPARED' and type(quantity) is dict
                  and set(quantity)=={'preparation_id','scope','input_sha256'} and quantity['scope']==scope
                  and hashed(quantity['input_sha256'])
                  and quantity['preparation_id']=='building-scaffold-quantity:'+quantity['input_sha256'])
                 or (not complete and packet['observation']['scope_completeness']=='incomplete_native_facade_measurement'
                     and value.get('status')=='WAITING' and quantity is None)))
    except (KeyError,TypeError,ValueError):return False


def capture_recovery_matches(packet, outcome):
    """Validate facade release-only proof; immutable preparations are checked by Owner."""
    try:
        if type(packet) is bytes:packet=json.loads(packet)
        value=outcome['owner_response'];proof=value['capture_recovery'];host=packet['host_binding']
        canonical=lambda x:json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
        sha=proof['original_response_sha256']
        return (outcome.get('http_status')==200 and facade_capture_saved(packet,value)
            and type(sha) is str and len(sha)==64 and all(c in '0123456789abcdef' for c in sha)
            and proof=={'schema_version':'mas-canonical-building-facade-capture-release-proof/1.0',
                'recovery_origin':{k:host[k] for k in ('owner_pid','transport_instance_id')},
                'original_command_sha256':hashlib.sha256(canonical(packet)).hexdigest(),'original_response_sha256':sha,
                'native_bim_ref':value['native_bim_ref'],'native_bim_value_sha256':value['native_bim_ref']['input_sha256'],
                'building_quantity_ref':value['building_quantity_ref'],
                'building_quantity_value_sha256':value['building_quantity_ref']['input_sha256'] if value['building_quantity_ref'] is not None else None,
                'immutable_facade_readback_verified':True,'read_only_reconciliation':True,
                'old_request_replayed':False,'release_only':True})
    except (KeyError,TypeError,ValueError):return False
