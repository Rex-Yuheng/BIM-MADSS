"""A5 domain requests on the original serial scientific Owner and namespace."""
from copy import deepcopy

from .policy import SIX_POLICY
from ..canonical_env_evaluator import digest
from ..canonical_preparation import need
from ..domain_execution import domain_input, execute_prepared_domain


def evaluate(owner, command, candidate, current, prepared, domain, *, required_saved_result=None):
    """Persist the exact request before dispatch; uncertain operations keep ownership."""
    from ..initial_installation_objective import initial_input, execute_initial_installation
    need(prepared.get('agent_policy') == SIX_POLICY, 'SIX_AGENT_CANDIDATE_POLICY_REQUIRED')
    need(domain in ('ENV', 'INITIAL_INSTALLATION'), 'SEARCH_OBJECTIVE_DOMAIN_REQUIRED')
    need(candidate in command['candidates'], 'EXACT_REQUESTED_CANDIDATE_REQUIRED')
    need(digest(prepared) == current['input_sha256'] and prepared['scope'] == current['scope'],
         'EXACT_AGENT_SCIENTIFIC_INPUT_REQUIRED')
    initial = domain == 'INITIAL_INSTALLATION'
    inputs = (initial_input(owner, prepared, candidate['objective_definition_ref']) if initial
              else domain_input(prepared, domain))
    pin = digest(inputs)
    prep = ('canonical-initial-installation:' if initial else 'canonical-domain:ENV:') + pin
    scope = prepared['scope']
    request = {'schema_version': 'mas-agent-candidate-request/1.0', 'policy': SIX_POLICY,
        'requester': 'optimisation',
        'recipient': 'economic_assessment' if initial else 'environmental_assessment',
        'batch_id': command['request_id'], 'candidate_key': candidate['candidate_key'],
        'parent_input_ref': deepcopy(current), 'domain': domain,
        'input_ref': {'preparation_id': prep, 'input_sha256': pin, 'scope': deepcopy(scope)},
        'requested_output': 'initial_installed_service_net_cost' if initial else 'GWP_50_years'}
    request_pin = digest(request)
    request_id = 'agent-candidate-request:' + request_pin
    namespace = owner.entry.namespace
    with owner.entry.mutex:
        owner._permission('analyze_assessment')
        namespace.prepare(request_id, scope, request_pin, request)
        need(namespace.preparation(request_id, scope, request_pin) == request,
             'AGENT_CANDIDATE_REQUEST_READBACK_CHANGED')
        before = namespace.known_preparation_state(prep, scope, pin)
    if required_saved_result is not None:
        saved = before.get('sealed_result') or {}
        need(before['state'] == 'COMPLETED' and all(saved.get(key) == required_saved_result[key]
             for key in ('result_id', 'result_sha256')), 'REFERENCE_CONTINUATION_ORIGINAL_RESULT_REQUIRED')
        result, action = before, 'reuse'
    elif before['state'] not in ('NOT_STARTED', 'PREPARED', 'COMPLETED'):
        # No new scientific invocation while the original claim is unresolved.
        result, action = before, 'wait_for_original_operation'
    else:
        action = 'reuse' if before['state'] == 'COMPLETED' else 'execute'
        result = (execute_initial_installation(owner, current, prepared,
                    definition_ref=candidate['objective_definition_ref']) if initial else
                  execute_prepared_domain(owner, current, prepared, 'ENV'))
    saved = result.get('sealed_result')
    refs = [{key: saved[key] for key in ('result_id', 'result_sha256')}] if saved else []
    facts = (saved or {}).get('result', {}).get('facts', {})
    qualified = facts.get('status') == 'available' if initial else facts.get('component_objective', {}).get('status') == 'available'
    status = ('completed' if qualified else 'partial') if saved else (
        'failed' if result['state'] in ('FAILED', 'INTERRUPTED') else 'waiting_for_original_operation')
    response = {'schema_version': 'mas-agent-candidate-response/1.0',
        'request_ref': {'preparation_id': request_id, 'input_sha256': request_pin},
        'recipient': request['recipient'], 'observed_state': before['state'],
        'action': action, 'state': result['state'], 'status': status, 'result_refs': refs}
    response_pin = digest(response)
    response_id = 'agent-candidate-response:' + response_pin
    with owner.entry.mutex:
        namespace.prepare(response_id, scope, response_pin, response)
        need(namespace.preparation(response_id, scope, response_pin) == response,
             'AGENT_CANDIDATE_RESPONSE_READBACK_CHANGED')
    return result, {'request_ref': response['request_ref'],
                    'response_ref': {'preparation_id': response_id, 'input_sha256': response_pin},
                    'recipient': response['recipient'], 'action': action, 'status': status, 'result_refs': refs}
