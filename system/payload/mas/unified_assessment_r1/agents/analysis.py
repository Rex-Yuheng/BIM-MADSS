"""Deterministic decision analysis over source facts and accepted owner results."""
from __future__ import annotations

from copy import deepcopy
from .result_presentation import SOC_TYPES, organize_domain_outcomes


def social_dimension_gaps(inputs):
    from ..path_b import _source_soc_items
    available = {item['fact']['type'] for entry in inputs.get('source_facts', [])
                 for item in _source_soc_items(entry)
                 if item.get('status') == 'available' and item.get('fact')
                 and item['fact'].get('identity_status') == 'bound'}
    return [{'field': 'SOC.' + dimension, 'reason': 'SOC_DIMENSION_SOURCE_EVIDENCE_MISSING',
             'request_required': False}
            for dimension, properties in SOC_TYPES.items() if not available.intersection(properties)]


def assessment_analysis(outcomes, social):
    result = organize_domain_outcomes(outcomes)
    return {'schema_version': 'mas-agent-decision-analysis/1.0',
            'domain_analysis': result, 'SOC_limits': social_dimension_gaps(social),
            'comparison_status': 'comparable_alternative_results_required',
            'ranking': None, 'selection': None, 'LLM_calls': 0,
            'decision': 'publish_supported_results_and_scoped_limits',
            'reason': 'ASSESSMENT_ONLY_TASK_NO_SEARCH_OR_SCENARIO_DISPATCH'}


def collaboration_projection(state):
    """Project actual saved intents and outcomes, not inferred scientific execution."""
    from .policy import ROLE_LABELS
    roles = []
    for role_id, role in state['roles'].items():
        dispatch = role.get('dispatch') or {}
        roles.append({'role_id': role_id, 'label': ROLE_LABELS[role_id],
            'task_status': role['task_status'], 'result_status': role['result_status'],
            'decision': role.get('decision'), 'reason': role.get('reason'),
            'requested_by': role.get('requested_by'),
            'operation_id': dispatch.get('operation_id'),
            'operation_status': dispatch.get('status'),
            'result_refs': deepcopy(role.get('adopted_result_refs', []))})
    # A single visible request may have multiple original role request references.
    groups = {}
    from .contracts import sha256_json
    for request in state.get('requests', []):
        for field in request['requested_fields']:
            key = sha256_json({'identity': request['identity'], 'field': field})
            group = groups.setdefault(key, {'field': deepcopy(field), 'requests': []})
            group['requests'].append({k: request[k] for k in ('request_id', 'role_id', 'status')})
    return {'schema_version': 'mas-agent-collaboration/1.0', 'run_id': state['run_id'],
            'policy': state['command']['decision_policy_version'],
            'status': state['task_status'], 'roles': roles, 'evidence_requests': list(groups.values()),
            'read_starts_calculation': False, 'LLM_calls': 0}
