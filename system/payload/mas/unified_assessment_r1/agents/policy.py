"""Versioned bounded autonomy; historical commands retain their exact policies."""
from __future__ import annotations

SIX_COMMAND_SCHEMA = 'mas-agent-run-command/3.0'
SIX_POLICY = 'six-agent-policy/1.0'
SIX_DECISION_POLICY = 'six-agent-decision-policy/1.0'
SIX_COMPLETION = 'sustainability-screening-outputs/2.0'
SIX_ROLE_IDS = ('project_bim_context', 'environmental_assessment',
                'economic_assessment', 'social_assessment', 'optimisation', 'explanation')
ROLE_LABELS = dict(zip(SIX_ROLE_IDS, ('Model and data preparation', 'Environmental assessment',
    'Economic assessment', 'SOC performance evidence', 'Alternative exploration', 'Decision analysis')))


def is_six(command):
    return command.get('schema_version') == SIX_COMMAND_SCHEMA


def autonomous(command):
    return command.get('decision_policy_version') in (
        'eight-agent-decision-policy/1.1', SIX_DECISION_POLICY)


def output_roles(command):
    from .roles import registry_for
    search = is_six(command) and 'search' in command['task_scope']['allowed_actions']
    return tuple(role for role in registry_for(command) if search or role != 'optimisation')


def assessment_task():
    return {'schema_version': 'mas-agent-task-scope/1.0',
            'allowed_actions': ['assess', 'report'], 'scenario_refs': [],
            'search_command': None, 'analysis_targets': 'baseline_and_two_objective_anchors'}


def validate_task(task):
    from .contracts import require, canonical_json
    require(type(task) is dict and set(task) == set(assessment_task()), 'EXACT_AGENT_TASK_SCOPE_REQUIRED')
    require(task['schema_version'] == 'mas-agent-task-scope/1.0', 'AGENT_TASK_SCOPE_SCHEMA')
    actions = task['allowed_actions']
    require(type(actions) is list and bool(actions) and all(type(x) is str for x in actions)
            and len(actions) == len(set(actions)) and set(actions) <= {'assess', 'report', 'search', 'scenarios'}
            and {'assess', 'report'} <= set(actions), 'BOUNDED_AGENT_ACTIONS_REQUIRED')
    refs = task['scenario_refs']
    require(type(refs) is list and len(refs) <= 16, 'BOUNDED_SCENARIO_SELECTION_REQUIRED')
    for ref in refs:
        require(type(ref) is dict and set(ref) == {'scenario_id', 'scenario_version'}
                and all(type(v) is str and v.strip() for v in ref.values()), 'EXACT_SCENARIO_SELECTION_REQUIRED')
    require(len({canonical_json(x) for x in refs}) == len(refs), 'DUPLICATE_SCENARIO_SELECTION')
    require(not refs or 'scenarios' in actions, 'SCENARIO_ACTION_NOT_AUTHORIZED')
    require((task['search_command'] is not None) == ('search' in actions), 'SEARCH_ACTION_SCOPE_REQUIRED')
    if task['search_command'] is not None:
        from ..component_optimization import parse_component_command
        search = parse_component_command(task['search_command'])
        require(search['action'] == 'start', 'TASK_SCOPE_REQUIRES_NEW_SEARCH_COMMAND')
    require(task['analysis_targets'] == 'baseline_and_two_objective_anchors', 'ANALYSIS_TARGET_SCOPE_REQUIRED')


def completion_scope(command):
    roles = list(output_roles(command))
    return {'status': 'specified', 'mapping_version': SIX_COMPLETION,
            'decision_policy_version': SIX_DECISION_POLICY, 'required_role_ids': roles,
            'diagnostic_role_ids': [], 'requested_outputs': roles}
