"""Bounded A6 analysis scope and decisions over original saved domain evidence."""
from copy import deepcopy
from decimal import Decimal

from ..canonical_env_evaluator import digest
from ..canonical_preparation import need
from ..component_report import _eligible_values, _difference, _reduction_percent, with_component_report
from ..domain_execution import domain_input, parent_input
from ..project_scenario import _eligible_profiles
from .scenario_evaluation import evaluate, _persist

COMMAND = 'mas-agent-report-task/1.0'
OPERATION = 'unified_assessment_report'


def unstarted_refusal(owner, command, reason):
    command = parse_command(command)
    scope = command['source_input_ref']['scope']
    need(all(scope.get(k) == v for k, v in owner._session().items()), 'REPORT_CURRENT_PROJECT_SESSION_REQUIRED')
    identity = 'agent-report-task:' + digest({'scope': scope, 'request_id': command['request_id']})
    with owner.entry.mutex:
        state = owner.entry.namespace.known_preparation_state(identity, scope, digest(command))
    if state['state'] != 'NOT_STARTED':
        return None
    return {'schema_version': 'mas-agent-report-not-started/1.0', 'request_id': command['request_id'],
        'original_command_sha256': digest(command), 'status': 'not_started', 'reason': reason,
        'no_operation': {'report_task_saved': False, 'scientific_dispatches': 0}, 'operation_outcome': 'settled'}


def parse_command(command):
    unified = type(command) is dict and command.get('schema_version') == 'mas-agent-decision-task/1.0'
    fields = {'schema_version', 'request_id', 'source_input_ref', 'scenario_refs', 'search_ref'}
    need(type(command) is dict and set(command) == fields | ({'search_command'} if unified else set())
         and (unified or command['schema_version'] == COMMAND), 'CLOSED_REPORT_TASK_REQUIRED')
    need(type(command['request_id']) is str and 0 < len(command['request_id']) <= 200,
         'REPORT_STABLE_REQUEST_ID_REQUIRED')
    ref = command['source_input_ref']
    need(type(ref) is dict and set(ref) == {'preparation_id', 'scope', 'input_sha256'}
         and type(ref['preparation_id']) is str and type(ref['scope']) is dict
         and type(ref['input_sha256']) is str and len(ref['input_sha256']) == 64
         and all(c in '0123456789abcdef' for c in ref['input_sha256']), 'REPORT_EXACT_SOURCE_REFERENCE_REQUIRED')
    selected = command['scenario_refs']
    need(type(selected) is list and (0 if unified else 1) <= len(selected) <= 16
         and len({digest(row) for row in selected}) == len(selected), 'REPORT_BOUNDED_UNIQUE_SCENARIOS_REQUIRED')
    supported = [row['profile_ref'] for row in _eligible_profiles()[0]]
    need(all(row in supported for row in selected), 'REPORT_SUPPORTED_EXACT_SCENARIOS_REQUIRED')
    search = command['search_ref']
    if search is not None:
        from re import fullmatch
        need(type(search) is dict and set(search) == {'run_id', 'revision', 'checkpoint_record_sha256'}
             and type(search['run_id']) is str and fullmatch(r'mas-optimization-run:sha256:[a-f0-9]{64}', search['run_id'])
             and type(search['revision']) is int and search['revision'] >= 0
             and type(search['checkpoint_record_sha256']) is str
             and fullmatch(r'[a-f0-9]{64}', search['checkpoint_record_sha256']), 'REPORT_EXACT_SEARCH_CHECKPOINT_REQUIRED')
    if unified:
        need(search is None, 'DECISION_TASK_CANNOT_ADOPT_OR_CONTROL_AN_EXISTING_SEARCH')
        if command['search_command'] is not None:
            from ..component_optimization import parse_component_command
            requested = parse_component_command(command['search_command'])
            need(requested['action'] == 'start' and requested['component_instance_id'] == ref['scope'].get('component_instance_id')
                 and requested['component_category'] == ref['scope'].get('component_category'),
                 'DECISION_TASK_EXACT_NEW_COMPONENT_SEARCH_REQUIRED')
    return deepcopy(command)


def targets(command, prepared, run=None):
    """One deterministic representative per objective minimum, never a design recommendation."""
    baseline = {'target_id': 'baseline', 'source_input_ref': deepcopy(command['source_input_ref']),
                'selection_reason': 'actual_component_baseline'}
    result = [baseline]
    if command['search_ref'] is None:
        return result
    need(type(run) is dict and all(run.get(k) == v for k, v in command['search_ref'].items()),
         'REPORT_SEARCH_CHECKPOINT_CHANGED')
    need(run.get('component_instance_id') == prepared['scope']['component_instance_id']
         and prepared.get('accepted_model_ref') is not None
         and run.get('original_command', {}).get('accepted_model_ref') == prepared['accepted_model_ref'],
         'REPORT_SEARCH_COMPONENT_SNAPSHOT_MISMATCH')
    report = with_component_report(run).get('component_report') or {}
    need(report.get('status') == 'available', 'REPORT_SAVED_COMPARABLE_FRONTIER_REQUIRED')
    rows = [(row, _eligible_values(row, run['objective_definition_ref'])) for row in run['pareto_candidates']]
    seen = set()
    for position, label in ((0, 'lowest_GWP'), (1, 'lowest_initial_cost')):
        row, _ = min(rows, key=lambda item: (item[1][position], item[1][1 - position], item[0]['candidate_key']))
        key = row['candidate_key']
        if key in seen:
            continue
        seen.add(key)
        ref = (row.get('original_result_refs', {}).get('scientific_input_ref') or {}).get('original_preparation')
        result.append({'target_id': key, 'source_input_ref': deepcopy(ref), 'selection_reason': label,
            'saved_objective_result_refs': deepcopy(row['original_result_refs']),
            'limitation': None if ref else 'HISTORICAL_SEARCH_HAS_NO_SAVED_SCENARIO_INPUT_REFERENCE'})
    return result


def compare_economic_facts(baseline, scenario):
    """Incomplete ledgers stay incomplete; their subtotals never become LCC improvement."""
    values = []
    for facts in (baseline, scenario):
        objective = facts.get('component_objective') or {}
        ledger = facts.get('lifecycle_eco') or {}
        total = ledger.get('cost_summary', {}).get('total') or {}
        if (objective.get('status') != 'available' or objective.get('unit') != 'EUR'
                or objective.get('study_period_years') != 50 or objective.get('basis') != 'full_50y_lcc_present_value'
                or ledger.get('status') != 'available' or total.get('status') != 'calculated'
                or total.get('missing_inputs')):
            return {'status': 'unavailable', 'reason': 'COMPLETE_COMPARABLE_LCC_REQUIRED'}
        value = Decimal(str(objective['value_lexeme']))
        need(value.is_finite(), 'FINITE_ORIGINAL_LCC_REQUIRED')
        values.append(value)
    if baseline.get('scope') != scenario.get('scope'):
        return {'status': 'unavailable', 'reason': 'LCC_COMPONENT_SNAPSHOT_SCOPE_MISMATCH'}
    return {'status': 'available', 'change': _difference(values[1], values[0], 'ECO'),
            'reduction_percent': _reduction_percent(values[0], values[1]),
            'scope': 'selected_economic_scenario_same_component', 'ranking': None}


def _prepared_target(namespace, source, original, target):
    ref = target['source_input_ref']
    if ref is None:
        return None
    prepared = namespace.preparation(ref['preparation_id'], ref['scope'], ref['input_sha256'])
    need(digest(prepared) == ref['input_sha256'] and prepared['scope'] == ref['scope'],
         'REPORT_TARGET_INPUT_HASH_CHANGED')
    if target['target_id'] == 'baseline':
        need(ref == source, 'REPORT_BASELINE_INPUT_CHANGED')
    else:
        # Original candidate estimates retain their own snapshot; never relabel them as the actual baseline.
        need({k: v for k, v in ref['scope'].items() if k != 'snapshot_id'} ==
             {k: v for k, v in source['scope'].items() if k != 'snapshot_id'}
             and original.get('accepted_model_ref') is not None
             and prepared.get('accepted_model_ref') == original['accepted_model_ref']
             and bool(prepared.get('candidate_quantity_model')), 'REPORT_TARGET_COMPONENT_SCOPE_CHANGED')
    return prepared


def run(owner, command):
    """Resume the same bounded request using saved inputs and original operation states."""
    command = parse_command(command)
    if command['schema_version'] == 'mas-agent-decision-task/1.0':
        from .decision_task import run as run_decision
        return run_decision(owner, command)
    owner._permission('analyze_assessment')
    source = command['source_input_ref']; scope = source['scope']; namespace = owner.entry.namespace
    need(all(scope.get(k) == v for k, v in owner._session().items()), 'REPORT_CURRENT_PROJECT_SESSION_REQUIRED')
    identity = 'agent-report-task:' + digest({'scope': scope, 'request_id': command['request_id']})
    pin = digest(command)
    completed = read_completed(owner, command)
    if completed is not None:
        return completed
    with owner.entry.mutex:
        previous = namespace.known_preparation_state(identity, scope, pin)
        task = namespace.preparation(identity, scope, pin) if previous['state'] != 'NOT_STARTED' else None
    if task is None:
        prepared = parent_input(owner, source)
        controller = getattr(owner.service, 'external_wall_example', None)
        need(command['search_ref'] is None or controller is not None, 'REPORT_ORIGINAL_SEARCH_OWNER_REQUIRED')
        checkpoint = controller.read_saved(command['search_ref']['run_id']) if command['search_ref'] else None
        task = {'schema_version': 'mas-agent-report-input/1.0', 'command': command,
                'targets': targets(command, prepared, checkpoint)}
        with owner.entry.mutex:
            namespace.prepare(identity, scope, pin, task)
    need(task['command'] == command and 1 <= len(task['targets']) <= 3, 'REPORT_FROZEN_TASK_CHANGED')
    original = namespace.preparation(source['preparation_id'], scope, source['input_sha256'])
    need(digest(original) == source['input_sha256'], 'REPORT_SOURCE_INPUT_HASH_CHANGED')
    prepared_targets = [_prepared_target(namespace, source, original, target) for target in task['targets']]
    outputs = []
    for target, prepared in zip(task['targets'], prepared_targets):
        if target['source_input_ref'] is None:
            outputs.append({**target, 'status': 'missing', 'reason': target['limitation'], 'scenarios': []})
            continue
        ref = target['source_input_ref']
        target_scope = ref['scope']
        eco_pin = digest(domain_input(prepared, 'ECO'))
        with owner.entry.mutex:
            baseline = namespace.known_preparation_state('canonical-domain:ECO:' + eco_pin, target_scope, eco_pin)
        baseline_saved = baseline.get('sealed_result')
        scenarios = []
        for profile in command['scenario_refs']:
            response = evaluate(owner, ref, prepared, profile)
            comparison = {'status': 'unavailable', 'reason': 'BASELINE_OR_SCENARIO_LCC_UNAVAILABLE'}
            if response['result_refs'] and baseline_saved:
                variant_ref = response['prepared_input_ref']
                variant = namespace.preparation(variant_ref['preparation_id'], variant_ref['scope'], variant_ref['input_sha256'])
                domain_pin = digest(domain_input(variant, 'ECO'))
                saved = namespace.known_preparation_state('canonical-domain:ECO:' + domain_pin, variant_ref['scope'], domain_pin)['sealed_result']
                comparison = compare_economic_facts(baseline_saved['result']['facts'], saved['result']['facts'])
            scenarios.append({'profile_ref': profile, 'response': response, 'comparison': comparison})
            if response['status'] in ('stopped', 'waiting_for_original_operation'):
                break
        outputs.append({**target, 'scenarios': scenarios})
        if scenarios and scenarios[-1]['response']['status'] in ('stopped', 'waiting_for_original_operation'):
            break
    statuses = [row['response']['status'] for target in outputs for row in target.get('scenarios', [])]
    status = ('waiting_for_original_operation' if 'waiting_for_original_operation' in statuses else
              'stopped' if 'stopped' in statuses else 'failed' if 'failed' in statuses else 'completed_with_gaps'
              if any(s != 'completed' for s in statuses) or any(t.get('status') == 'missing' for t in outputs) else 'completed')
    result = {'schema_version': 'mas-agent-report-result/1.0', 'command': command, 'status': status,
        'task_ref': {'preparation_id': identity, 'scope': scope, 'input_sha256': pin}, 'targets': outputs,
        'analysis_scope': 'baseline_and_two_saved_objective_anchors_selected_scenarios_only',
        'project_facts_changed': False, 'ENV_calculation_called': False, 'ranking': None, 'LLM_calls': 0}
    returned = {**result, 'result_ref': _persist(owner, scope, 'agent-report-result:', result)}
    if status != 'waiting_for_original_operation':
        with owner.entry.mutex:
            namespace.prepare(identity + ':final', scope, pin, {'result_ref': returned['result_ref']})
    return returned


def read_completed(owner, command):
    """Read an exact original task completion; never dispatch, prepare or adopt."""
    command = parse_command(command)
    owner._permission('read_assessment')
    scope = command['source_input_ref']['scope']
    need(all(scope.get(k) == v for k, v in owner._session().items()), 'REPORT_CURRENT_PROJECT_SESSION_REQUIRED')
    identity = 'agent-report-task:' + digest({'scope': scope, 'request_id': command['request_id']}) + ':final'
    pin = digest(command); namespace = owner.entry.namespace
    with owner.entry.mutex:
        if namespace.known_preparation_state(identity, scope, pin)['state'] == 'NOT_STARTED':
            return None
        marker = namespace.preparation(identity, scope, pin)
        need(type(marker) is dict and set(marker) == {'result_ref'}, 'REPORT_COMPLETION_REFERENCE_CHANGED')
        ref = marker['result_ref']
        need(ref['scope'] == scope, 'REPORT_COMPLETION_SCOPE_CHANGED')
        result = namespace.preparation(ref['preparation_id'], scope, ref['input_sha256'])
        need(digest(result) == ref['input_sha256'] and result['command'] == command
             and result['schema_version'] == 'mas-agent-report-result/1.0'
             and result['status'] in ('completed', 'completed_with_gaps', 'stopped', 'failed'), 'REPORT_COMPLETION_RESULT_CHANGED')
    return {**result, 'result_ref': deepcopy(ref)}


def read_task_status(owner, command):
    """Recover the frozen command after restart without executing any remaining work."""
    completed = read_completed(owner, command)
    if completed is not None:
        return completed
    command = parse_command(command)
    scope = command['source_input_ref']['scope']
    identity = 'agent-report-task:' + digest({'scope': scope, 'request_id': command['request_id']})
    pin = digest(command)
    with owner.entry.mutex:
        namespace = owner.entry.namespace
        if namespace.known_preparation_state(identity, scope, pin)['state'] == 'NOT_STARTED':
            return None
        saved = namespace.preparation(identity, scope, pin)
        need(saved['schema_version'] == 'mas-agent-report-input/1.0' and saved['command'] == command,
             'REPORT_FROZEN_TASK_CHANGED')
    return {'schema_version': 'mas-agent-report-retained/1.0', 'status': 'retained',
            'command': command, 'original_command_sha256': pin,
            'task_ref': {'preparation_id': identity, 'scope': deepcopy(scope), 'input_sha256': pin},
            'read_starts_calculation': False, 'new_request_authorized': False,
            'reason': 'ORIGINAL_REPORT_TASK_RETAINED_FOR_RUNTIME_CONTINUATION'}


def continue_after_domain_settlement(owner, waiting):
    """Runtime continuation of the retained task, only after its original domain settles."""
    need(waiting.get('status') == 'waiting_for_original_operation', 'REPORT_WAITING_TASK_REQUIRED')
    if waiting['command']['schema_version'] == 'mas-agent-decision-task/1.0':
        from .decision_task import continue_task
        return continue_task(owner, waiting)
    ref = waiting['result_ref']
    namespace = owner.entry.namespace
    with owner.entry.mutex:
        saved = namespace.preparation(ref['preparation_id'], ref['scope'], ref['input_sha256'])
        need(digest(saved) == ref['input_sha256'] and {**saved, 'result_ref': ref} == waiting,
             'REPORT_WAITING_RESULT_CHANGED')
        for target in saved['targets']:
            for scenario in target.get('scenarios', []):
                response = scenario['response']
                if response['status'] != 'waiting_for_original_operation':
                    continue
                source = response['prepared_input_ref']
                prepared = namespace.preparation(source['preparation_id'], source['scope'], source['input_sha256'])
                need(digest(prepared) == source['input_sha256'], 'REPORT_WAITING_INPUT_CHANGED')
                pin = digest(domain_input(prepared, 'ECO'))
                state = namespace.known_preparation_state('canonical-domain:ECO:' + pin, source['scope'], pin)
                if state['state'] not in ('COMPLETED', 'FAILED', 'INTERRUPTED'):
                    return None
    return run(owner, saved['command'])
