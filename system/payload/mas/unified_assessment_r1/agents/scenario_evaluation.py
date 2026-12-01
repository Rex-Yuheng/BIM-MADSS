"""A6 requests bounded economic what-if results from the original A3 Owner."""
from copy import deepcopy

from ..canonical_env_evaluator import digest
from ..canonical_preparation import need
from ..domain_execution import domain_input, execute_prepared_domain, save_lcc_bound_preparation
from ..project_scenario import freeze_analysis_scenario, prepare_economic_variant
from .policy import SIX_POLICY


def _persist(owner, scope, prefix, value):
    pin = digest(value)
    ref = {'preparation_id': prefix + pin, 'scope': deepcopy(scope), 'input_sha256': pin}
    with owner.entry.mutex:
        owner.entry.namespace.prepare(ref['preparation_id'], scope, pin, value)
        need(owner.entry.namespace.preparation(ref['preparation_id'], scope, pin) == value,
             'AGENT_SCENARIO_ORIGINAL_READBACK_CHANGED')
    return ref


def evaluate(owner, current, prepared, profile_ref):
    """No project adoption, model head update, ENV invocation or retry of an unknown claim."""
    owner._permission('analyze_assessment')
    scope = current['scope']; namespace = owner.entry.namespace
    need(scope == prepared['scope'] and digest(prepared) == current['input_sha256'],
         'EXACT_SCENARIO_FROZEN_INPUT_REQUIRED')
    with owner.entry.mutex:
        need(namespace.preparation(current['preparation_id'], scope, current['input_sha256']) == prepared,
             'ORIGINAL_SCENARIO_SOURCE_INPUT_REQUIRED')
    # Resolve exact definitions before recording an actionable request.
    from ..project_scenario import _definition, _method, _economic_profile
    _, option = _definition({'method_ref': _method()['method_ref'], 'economic_profile_ref': profile_ref})
    need(option is not None, 'REPORT_EXACT_ECONOMIC_PROFILE_REQUIRED')
    request = {'schema_version': 'mas-agent-economic-scenario-request/1.0', 'policy': SIX_POLICY,
        'requester': 'explanation', 'recipient': 'economic_assessment',
        'source_input_ref': deepcopy(current), 'economic_profile_ref': deepcopy(profile_ref),
        'allowed_actions': ['prepare_economic_variant', 'evaluate_ECO'],
        'ENV_input_sha256': digest(domain_input(prepared, 'ENV'))}
    request_ref = _persist(owner, scope, 'agent-scenario-request:', request)
    component = deepcopy(prepared)
    for slot in component['slots']:
        slot.pop('candidate_pool', None)
    response = {'schema_version': 'mas-agent-economic-scenario-response/1.0', 'request_ref': request_ref,
        'requester': 'explanation', 'recipient': 'economic_assessment', 'result_refs': [],
        'project_facts_changed': False, 'ENV_calculation_called': False, 'LLM_calls': 0}
    stopped = getattr(owner, '_normal_stop_requested', lambda: False)
    if stopped():
        response.update(status='stopped', action='stop', reason='USER_STOP_REQUESTED')
    elif prepared.get('candidate_quantity_model'):
        # Original search evaluates ENV + installation. It does not qualify a candidate LCC ledger.
        response.update(status='missing', action='request',
            reason='CANDIDATE_LCC_SCENARIO_INPUT_NOT_QUALIFIED',
            requested_fields=['qualified_candidate_lifecycle_services_and_quantities'])
    elif prepared.get('project_economic_profile') == _economic_profile(option):
        # The selected preset already owns this result; do not create a new adoption or scientific input.
        owner._revalidate(prepared)
        pin = digest(domain_input(prepared, 'ECO'))
        with owner.entry.mutex:
            state = namespace.known_preparation_state('canonical-domain:ECO:' + pin, scope, pin)
        saved = state.get('sealed_result')
        response.update(observed_state=state['state'], prepared_input_ref=deepcopy(current))
        if saved is not None:
            response.update(action='reuse', status='completed' if saved['result']['facts'].get(
                'component_objective', {}).get('status') == 'available' else 'partial',
                reason='EXACT_SELECTED_ECONOMIC_PROFILE_ALREADY_EVALUATED',
                result_refs=[{k: saved[k] for k in ('result_id', 'result_sha256')}])
        elif state['state'] in ('NOT_STARTED', 'PREPARED'):
            response.update(action='request', status='missing', reason='ORIGINAL_BASELINE_ECO_RESULT_REQUIRED',
                            requested_fields=['saved_baseline_ECO_result'])
        else:
            response.update(action='wait_for_original_operation',
                status='failed' if state['state'] in ('FAILED', 'INTERRUPTED') else 'waiting_for_original_operation',
                original_job_id=state.get('job_id'))
    else:
        preparation_id = 'agent-scenario-input:' + request_ref['input_sha256']
        # This deterministic receipt survives a lost preparation response.
        marker_ref = {'preparation_id': preparation_id, 'scope': scope,
                      'input_sha256': request_ref['input_sha256']}
        with owner.entry.mutex:
            marker = namespace.known_preparation_state(preparation_id, scope, marker_ref['input_sha256'])
            existing = (namespace.preparation(preparation_id, scope, marker_ref['input_sha256'])
                        if marker['state'] != 'NOT_STARTED' else None)
        if existing is not None:
            need(existing['request_ref'] == request_ref, 'AGENT_SCENARIO_PREPARATION_REQUEST_CHANGED')
            variant_ref = existing['variant_ref']
            variant = namespace.preparation(variant_ref['preparation_id'], scope, variant_ref['input_sha256'])
            need(digest(variant) == variant_ref['input_sha256'], 'AGENT_SCENARIO_PREPARATION_HASH_CHANGED')
        else:
            summary = freeze_analysis_scenario(owner.service, profile_ref)
            # Scope is one actual component; reference-library alternatives are separate targets.
            variant = prepare_economic_variant(owner.service, component, summary, include_candidate_ranges=False)
            pin = digest(variant)
            variant_ref = {'preparation_id': 'canonical-assessment-preparation:' + pin,
                           'scope': deepcopy(scope), 'input_sha256': pin}
            owner._revalidate(variant)
            authority = owner._permission('analyze_assessment')
            with owner.entry.mutex:
                save_lcc_bound_preparation(owner, authority, variant_ref['preparation_id'], scope, pin, variant)
                namespace.prepare(preparation_id, scope, marker_ref['input_sha256'],
                                  {'request_ref': request_ref, 'variant_ref': variant_ref})
        need(domain_input(component, 'ENV') == domain_input(variant, 'ENV'),
             'REPORT_SCENARIO_ENV_DEPENDENCIES_CHANGED')
        pin = digest(domain_input(variant, 'ECO'))
        with owner.entry.mutex:
            before = namespace.known_preparation_state('canonical-domain:ECO:' + pin, scope, pin)
        response['prepared_input_ref'] = deepcopy(variant_ref)
        response['observed_state'] = before['state']
        if stopped():
            response.update(status='stopped', action='stop', reason='USER_STOP_REQUESTED')
        elif before['state'] not in ('NOT_STARTED', 'PREPARED', 'COMPLETED'):
            response.update(status='failed' if before['state'] in ('FAILED', 'INTERRUPTED') else 'waiting_for_original_operation',
                            action='wait_for_original_operation', original_job_id=before.get('job_id'))
        else:
            result = execute_prepared_domain(owner, variant_ref, variant, 'ECO')
            response['action'] = 'reuse' if before['state'] == 'COMPLETED' else 'execute'
            saved = result.get('sealed_result')
            if saved:
                facts = saved['result']['facts']
                response.update(status='completed' if facts.get('component_objective', {}).get('status') == 'available'
                                else 'partial', result_refs=[{k: saved[k] for k in ('result_id', 'result_sha256')}])
            else:
                response.update(status='failed' if result['state'] in ('FAILED', 'INTERRUPTED') else 'waiting_for_original_operation',
                                original_job_id=result.get('job_id'))
    response_ref = _persist(owner, scope, 'agent-scenario-response:', response)
    return {**response, 'response_ref': response_ref}
