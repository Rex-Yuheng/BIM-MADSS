"""One frozen user scope, continued by Runtime through existing owning operations."""
from copy import deepcopy

from ..canonical_env_evaluator import digest
from ..canonical_preparation import need
from ..domain_execution import parent_input
from .scenario_evaluation import _persist

COMMAND = 'mas-agent-decision-task/1.0'


def _slot(owner, command, suffix, value=None):
    scope = command['source_input_ref']['scope']; pin = digest(command)
    identity = 'agent-report-task:' + digest({'scope': scope, 'request_id': command['request_id']}) + suffix
    with owner.entry.mutex:
        namespace = owner.entry.namespace
        state = namespace.known_preparation_state(identity, scope, pin)
        if state['state'] != 'NOT_STARTED':
            saved = namespace.preparation(identity, scope, pin)
            need(value is None or saved == value, 'DECISION_TASK_RETAINED_STAGE_CHANGED')
            return saved
        if value is not None:
            namespace.prepare(identity, scope, pin, value)
            need(namespace.preparation(identity, scope, pin) == value, 'DECISION_TASK_STAGE_READBACK_CHANGED')
        return value


def _assessment_saved(owner, task):
    """Reconcile a lost response by reading its original role run and domain claims."""
    from .. import path_b
    command = task['assessment_command']; current = task['command']['source_input_ref']
    prepared = parent_input(owner, current)
    base = path_b.saved_task_command(current, prepared['capture']['observation'], command['request_id'])
    try:
        _, pair = path_b._saved_task_pair(path_b.OriginalOwnerRunStore(owner), base)
    except ValueError as error:
        if str(error) == 'EIGHT_AGENT_RUN_NOT_FOUND':
            return None
        raise
    whole = owner.entry.namespace.assessment_operation_state(current)
    port = path_b.CanonicalAssessmentPort(owner, current, pair['state']['command'], prepared)
    settled = (path_b._path_b_settled(pair['state'], whole)
               and path_b._whole_domains_verified(owner, prepared, whole)
               and path_b._domain_operations_known(port.domain_states(whole=whole)))
    return path_b._path_b_response(pair, settled=settled, reused=settled)


def _search_saved(owner, command):
    controller = owner.service.external_wall_example
    row = controller.journal.read_created_request(command['request_id'])
    if row is None:
        return None
    need(row['checkpoint']['input_bundle'].get('component_command') == command,
         'DECISION_TASK_ORIGINAL_SEARCH_COMMAND_CHANGED')
    return controller.publish(row)


def _result(owner, command, status, phase, reason, *, assessment=None, search=None, analysis=None):
    from ..component_optimization import COMPONENT_POLICY
    scope = command['source_input_ref']['scope']
    result = {'schema_version': 'mas-agent-report-result/1.0', 'command': deepcopy(command),
        'status': status, 'phase': phase, 'reason': reason, 'targets': (analysis or {}).get('targets', []),
        'workflow': {'assessment_ref': assessment, 'search_ref': search,
                     'analysis_ref': (analysis or {}).get('result_ref'),
                     'allowed_actions': ['assess', 'report'] + (['search'] if command['search_command'] else [])
                         + (['scenarios'] if command['scenario_refs'] else []),
                     'budget': {key: COMPONENT_POLICY[key] for key in ('generations', 'distinct_combinations', 'proposal_attempts')}
                         if command['search_command'] else None},
        'project_facts_changed': False, 'ENV_calculation_called': None,
        'scientific_execution_evidence': 'original_assessment_and_candidate_domain_receipts',
        'ranking': None, 'LLM_calls': 0}
    returned = {**result, 'result_ref': _persist(owner, scope, 'agent-decision-result:', result)}
    if status != 'waiting_for_original_operation':
        _slot(owner, command, ':final', {'result_ref': returned['result_ref']})
    return returned


def run(owner, command):
    from .report_task import parse_command, read_completed, run as run_report
    from ..assessment_command import component_request_identity, selected_generation_fields
    command = parse_command(command)
    owner._permission('analyze_assessment')
    source = command['source_input_ref']; scope = source['scope']
    need(all(scope.get(k) == v for k, v in owner._session().items()), 'REPORT_CURRENT_PROJECT_SESSION_REQUIRED')
    completed = read_completed(owner, command)
    if completed is not None:
        return completed
    task = _slot(owner, command, '')
    if task is None:
        prepared = parent_input(owner, source)
        search = command['search_command']
        if search:
            need(prepared.get('accepted_model_ref') == search['accepted_model_ref'],
                 'DECISION_TASK_SEARCH_MODEL_MISMATCH')
            controller = getattr(owner.service, 'external_wall_example', None)
            need(controller is not None, 'DECISION_TASK_SEARCH_OWNER_REQUIRED')
            need(controller.journal.read_created_request(search['request_id']) is None,
                 'DECISION_TASK_REQUIRES_NEW_SEARCH_REQUEST')
        assessment = {'schema_version': 'mas-canonical-assessment-analyze/1.0', **deepcopy(source),
            'path_id': 'Path_B', **selected_generation_fields(owner, 'Path_B')}
        assessment['request_id'] = component_request_identity(assessment)
        task = _slot(owner, command, '', {'schema_version': 'mas-agent-report-input/1.0',
            'command': command, 'assessment_command': assessment})
    need(task['command'] == command, 'DECISION_TASK_FROZEN_INPUT_CHANGED')
    stopped = getattr(owner, '_normal_stop_requested', lambda: False)
    if stopped() and _slot(owner, command, ':assessment-intent') is None:
        return _result(owner, command, 'stopped', 'runtime', 'USER_STOP_REQUESTED')

    assessment = _slot(owner, command, ':assessment-result')
    if assessment is None:
        intent = _slot(owner, command, ':assessment-intent')
        if intent is None:
            _slot(owner, command, ':assessment-intent', task['assessment_command'])
            response = owner.analyze(task['assessment_command'])
        else:
            response = _assessment_saved(owner, task)
            if response is not None and response.get('operation_outcome') != 'settled':
                from ..path_b import read_original_workflow_terminal
                pair = response['agent_run']; state = pair['state']
                retained = {'scientific_input_ref': source, 'request_id': task['assessment_command']['request_id'],
                    'run_id': state['run_id'], 'instance_id': scope['component_instance_id']}
                reconciled = read_original_workflow_terminal(owner, retained, {'agent_run': pair})
                suffix = ':assessment-resume:' + str(state['revision'])
                if reconciled is not None and _slot(owner, command, suffix) is None:
                    _slot(owner, command, suffix, reconciled)
                    response = owner.analyze(task['assessment_command'])
        if response is None or response.get('operation_outcome') != 'settled':
            return _result(owner, command, 'waiting_for_original_operation', 'assessment',
                           'ORIGINAL_ASSESSMENT_RECONCILIATION_REQUIRED')
        assessment = _slot(owner, command, ':assessment-result', _persist(owner, scope, 'decision-assessment:', response))
    with owner.entry.mutex:
        saved = owner.entry.namespace.preparation(assessment['preparation_id'], scope, assessment['input_sha256'])
    if saved['state'] in ('FAILED', 'CANCELLED'):
        return _result(owner, command, 'failed' if saved['state'] == 'FAILED' else 'stopped', 'assessment',
                       'ORIGINAL_ASSESSMENT_' + saved['state'], assessment=assessment)

    search_ref = None
    if stopped() and _slot(owner, command, ':search-intent') is None:
        return _result(owner, command, 'stopped', 'runtime', 'USER_STOP_REQUESTED', assessment=assessment)
    if command['search_command']:
        search_command = command['search_command']
        if _slot(owner, command, ':search-intent') is None:
            _slot(owner, command, ':search-intent', search_command)
            search = owner.service.external_wall_example.command(search_command)
        else:
            search = _search_saved(owner, search_command)
        if search is None:
            return _result(owner, command, 'waiting_for_original_operation', 'search',
                           'ORIGINAL_SEARCH_START_OUTCOME_UNKNOWN', assessment=assessment)
        need(search.get('original_command') == search_command, 'DECISION_TASK_SEARCH_RESPONSE_MISMATCH')
        search_ref = {k: search[k] for k in ('run_id', 'revision', 'checkpoint_record_sha256')}
        from discrete_optimization_r1.engine import TERMINAL
        if search['status'] not in TERMINAL:
            return _result(owner, command, 'waiting_for_original_operation', 'search',
                           search.get('continuation_status') or search['status'], assessment=assessment, search=search_ref)
        if search['status'] in ('cancelled', 'failed'):
            return _result(owner, command, 'stopped' if search['status'] == 'cancelled' else 'failed', 'search',
                           search.get('stop_reason') or search['status'], assessment=assessment, search=search_ref)
        # A frontier can be empty or incomparable without invalidating the baseline analysis.
        from ..component_report import with_component_report
        if with_component_report(search).get('component_report', {}).get('status') != 'available':
            search_ref_for_analysis = None
        else:
            search_ref_for_analysis = search_ref
    else:
        search_ref_for_analysis = None
    if command['scenario_refs']:
        child = {'schema_version': 'mas-agent-report-task/1.0',
            'request_id': 'decision-analysis:' + digest(command), 'source_input_ref': source,
            'scenario_refs': command['scenario_refs'], 'search_ref': search_ref_for_analysis}
        child = _slot(owner, command, ':analysis-command', child)
        analysis = run_report(owner, child)
        return _result(owner, command, analysis['status'], 'analysis', 'SELECTED_ANALYSIS_SCOPE',
                       assessment=assessment, search=search_ref, analysis=analysis)
    return _result(owner, command, 'completed_with_gaps' if saved.get('completion_status') != 'completed' else 'completed',
                   'report', 'SAVED_ASSESSMENT_AND_SEARCH_EVIDENCE_AVAILABLE', assessment=assessment, search=search_ref)


def continue_task(owner, waiting):
    if waiting['phase'] == 'search' and waiting['workflow']['search_ref'] is not None:
        selected = waiting['workflow']['search_ref']
        published = getattr(owner.service, 'public_optimization_runs', {}).get(selected['run_id']) or {}
        if all(published.get(key) == value for key, value in selected.items()):
            return None  # The original search tick publishes each new checkpoint; idle reads do not replay admission.
    ref = waiting['result_ref']
    with owner.entry.mutex:
        saved = owner.entry.namespace.preparation(ref['preparation_id'], ref['scope'], ref['input_sha256'])
        need(digest(saved) == ref['input_sha256'] and {**saved, 'result_ref': ref} == waiting,
             'DECISION_TASK_WAITING_EVIDENCE_CHANGED')
    result = run(owner, waiting['command'])
    return None if result == waiting else result
