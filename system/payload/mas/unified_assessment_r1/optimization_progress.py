"""Read projections of saved search outcomes; no solver or scientific calculation."""
from copy import deepcopy
from collections import Counter
from decimal import Decimal, DecimalException, localcontext
from math import isfinite


def finite_pair(values):
    return (isinstance(values, (list, tuple)) and len(values) == 2
            and all(type(value) in (int, float) and isfinite(value) for value in values))


def display_reference_area(bundle):
    """Expose only the owning search's frozen native denominator and its reference."""
    area = bundle.get('candidate_reference_area') or {}
    snapshot = (bundle.get('frozen_scope') or {}).get('snapshot_id')
    instance = bundle.get('component_instance_id')
    reference = area.get('native_observation_ref') or area.get('binding_ref')
    if (not snapshot or not instance or area.get('snapshot_id') != snapshot
            or area.get('component_instance_id') != instance or not isinstance(reference, dict) or not reference
            or area.get('basis') != 'formal_component_reference_area' or area.get('unit') != 'm2'):
        return None
    lexeme = area.get('value_lexeme')
    if not isinstance(lexeme, str):
        return None
    try:
        value = Decimal(lexeme)
    except DecimalException:
        return None
    if not value.is_finite() or value <= 0:
        return None
    return {key: area[key] for key in ('basis','unit','value_lexeme','snapshot_id','component_instance_id')} | {
        'source_ref': deepcopy(reference)}


def divide_by_area(value, denominator):
    if value is None:
        return None
    with localcontext() as context:
        context.prec = 50
        try:
            result = float(Decimal(str(value)) / denominator)
        except DecimalException:
            return None
    return result if isfinite(result) else None


def per_area(values, area):
    if area is None or not finite_pair(values):
        return None
    denominator = Decimal(area['value_lexeme'])
    pair = [divide_by_area(value, denominator) for value in values]
    return pair if finite_pair(pair) else None


def accepted_baseline_per_area(baseline, bundle, area):
    if not baseline or not area:
        return None
    command = bundle.get('component_command') or {}
    model_ref = command.get('accepted_model_ref')
    if (not model_ref or baseline.get('basis') != 'saved_accepted_model_quantities'
            or baseline.get('accepted_model_ref') != model_ref
            or baseline.get('component_instance_id') != area['component_instance_id']):
        return None
    denominator = Decimal(area['value_lexeme'])
    return [divide_by_area(baseline.get(field), denominator)
            for field in ('gwp_50y_kgco2eq', 'initial_installed_service_net_eur')]


def component_gwp_scale(row, baseline):
    """Bind both sections to the same accepted component's published ENV result."""
    if not row or not baseline or baseline.get('basis') != 'saved_accepted_model_quantities':
        return None
    env_ref = (baseline.get('result_refs') or {}).get('ENV')
    if (not env_ref or row.get('instance_id') != baseline.get('component_instance_id')
            or not baseline.get('accepted_model_ref')
            or (row.get('model_binding') or {}).get('accepted_model_ref') != baseline['accepted_model_ref']
            or (row.get('saved_domain_results') or {}).get('ENV') != env_ref):
        return None
    env = (row.get('metrics') or {}).get('ENV') or {}
    intensity = env.get('intensity') or {}
    bounds = env.get('range') or {}
    if (intensity.get('status') != 'available' or intensity.get('unit') != 'kgCO2eq/m2 BE'
            or bounds.get('status') != 'available' or not bounds.get('color')):
        return None
    try:
        lower, upper = (Decimal(bounds[key]) for key in ('lower_lexeme', 'upper_lexeme'))
    except (KeyError, TypeError, DecimalException):
        return None
    if not lower.is_finite() or not upper.is_finite() or upper < lower:
        return None
    return {'lower_lexeme':str(lower), 'upper_lexeme':str(upper), 'unit':intensity['unit'],
            'baseline_color':bounds['color'], 'baseline_position':bounds.get('position_status'),
              'baseline_marker':deepcopy(bounds.get('marker')),
            'coverage_status':bounds.get('coverage_status'), 'env_result_ref':deepcopy(env_ref)}


def compact_candidate(candidate, area=None, gwp_scale=None):
    result = {key: deepcopy(candidate.get(key)) for key in (
        'candidate_key', 'objectives', 'registered_total_thickness_mm',
        'composition_by_functional_slot', 'composition', 'original_result_refs',
        'original_owner_assessment_sha256')}
    for key in ('initial_installation_owner_price_basis', 'calculation_scope', 'ENV_qualification',
                'initial_installation_qualification', 'bounded_recipe_limits', 'section_gwp'):
        if key in candidate:
            result[key] = deepcopy(candidate[key])
    result['objectives_per_m2_be'] = per_area(result['objectives'], area)
    if result.get('section_gwp'):
        bounds = (result['section_gwp'].get('component') or {}).get('range') or {}
        result['gwp_section_color'] = bounds.get('color')
        result['gwp_position_status'] = bounds.get('position_status')
        result['gwp_marker'] = deepcopy(bounds.get('marker'))
    elif gwp_scale and result['objectives_per_m2_be']:
        from .environment_reference_ranges import reference_position
        with localcontext() as context:
            context.prec = 80
            intensity = Decimal(str(result['objectives'][0])) / Decimal(area['value_lexeme'])
        position = reference_position(str(intensity), gwp_scale['lower_lexeme'], gwp_scale['upper_lexeme'])
        result['gwp_section_color'] = position['color']
        result['gwp_position_status'] = position['position_status']
        result['gwp_marker'] = position['marker']
    return result


def convergence(cycles, area=None):
    """Use actual Tell history, never sort final values into an invented timeline."""
    best = None
    history = []
    generation = 0
    for cycle in cycles:
        # Ask initializes told=[] even when stopped before Tell. Only persisted
        # evaluated rows witness an actual solver Tell, including old records.
        if not cycle.get('told'):
            continue
        generation += 1
        for item in cycle['told']:
            pair = item.get('objectives')
            if finite_pair(pair):
                best = list(pair) if best is None else [min(best[i], pair[i]) for i in range(2)]
        if best is not None:
            history.append({'generation': generation, 'best_gwp': best[0], 'best_initial_cost': best[1],
                            'best_per_m2_be': per_area(best, area)})
    return history


def progress_view(view, state, *, observed=(), gwp_scale=None):
    """Domain results can be saved before a whole Ask/Tell batch is settled."""
    bundle = state.get('input_bundle') or {}
    area = display_reference_area(bundle)
    candidates = {row['candidate_key']: row for row in view['evaluated_candidates']}
    for row in observed:
        old = candidates.get(row['candidate_key'])
        if old is None or not old.get('original_owner_assessment_sha256'):
            candidates[row['candidate_key']] = row
    points, reasons = [], Counter()
    counts = dict(structural_rejected=0, completed=0, usable=0, input_rejected=0,
                  execution_failed=0)
    for row in candidates.values():
        if row.get('structural_proposal_rejection'):
            counts['structural_rejected'] += 1
        elif row.get('original_owner_assessment_sha256'):
            counts['completed'] += 1
            if finite_pair(row.get('objectives')):
                counts['usable'] += 1
                points.append(compact_candidate(row, area, gwp_scale))
            else:
                counts['input_rejected'] += 1
        else:
            counts['execution_failed'] += 1
        reasons.update(set(row.get('reasons') or []))
    pending = state.get('pending') or {}
    failure = state.get('last_batch_failure') or {}
    pending_keys = {row['candidate_key'] for row in pending.get('candidates', [])}
    completed_keys = {key for key, row in candidates.items() if row.get('original_owner_assessment_sha256')}
    remaining = len(pending_keys - completed_keys)
    unknown = bool(pending.get('owner_disposition_required') or pending.get('delivery_state') == 'unknown'
                   or state['status'] == 'paused_owner_disposition')
    counts.update(submitted=state['distinct_evaluations'], in_flight=0 if unknown else remaining,
                  unresolved=remaining if unknown else 0, proposals=state['proposal_attempts'])
    terminal_failed = failure.get('execution_failed_candidate_count', 0)
    counts['execution_failed'] += terminal_failed
    counts['not_executed'] = failure.get('not_executed_candidate_count',
        failure.get('candidate_count', 0) if failure.get('owner_disposition') == 'not_claimed' else 0)
    # Proposal duplicates include repeat genomes, not repeated scientific evaluations.
    counts['duplicate_proposals'] = max(0, counts['proposals']
        - len(set(candidates) | pending_keys) - counts['not_executed'] - terminal_failed)
    baseline_key = view.get('baseline_candidate_key')
    return {
        'schema_version': 'mas-optimization-progress/1.0',
        **{key: deepcopy(view.get(key)) for key in ('run_id', 'input_sha256', 'revision', 'status',
           'checkpoint_record_sha256', 'component_category', 'component_instance_id', 'parent_input_ref',
           'thickness_limits_mm', 'budget', 'generations_completed', 'continuation_status')},
        'counts': counts, 'reasons': dict(reasons), 'points': points,
        'batch_outcome': {
            'batch_id': pending.get('batch_id') or failure.get('batch_id'),
            'reason_code': pending.get('delivery_error_code') or failure.get('reason_code') or state.get('stop_reason'),
            'phase': pending.get('delivery_phase') or failure.get('phase') or
                ('awaiting_owner_settlement' if unknown else
                 'candidate_execution' if remaining else 'settled'),
            'owner_disposition': ('unknown' if unknown else failure.get('owner_disposition')),
            'recovery_action': ('read_original_outcome' if unknown else
                'review_inputs_before_successor' if failure else None),
        },
        'control_requests': deepcopy(view.get('control_requests', {})),
        'frontier_candidate_keys': deepcopy(state['frontier_candidate_keys']),
        'convergence': convergence(state['cycles'], area),
        'display_reference_area': area,
        'gwp_section_scale': deepcopy(gwp_scale) if area else None,
        'baseline_candidate_key': baseline_key,
        'baseline_basis': view.get('baseline_basis', 'frozen_baseline_composition_in_same_candidate_quantity_method'),
        'accepted_baseline_result_refs': deepcopy(view.get('accepted_baseline_result_refs', {})),
        'accepted_baseline': deepcopy(view.get('accepted_baseline')),
        'accepted_baseline_per_m2_be': accepted_baseline_per_area(view.get('accepted_baseline'), bundle, area),
        'observation_gaps': deepcopy(view.get('progress_observation_gaps', [])),
        'partial_batch_count': len(observed), 'read_starts_calculation': False,
    }


def progress_delta(progress, offset, revision=None):
    """The transport serves held projections; no Store read on this path."""
    if type(offset) is not int or offset < 0:
        raise ValueError('OPTIMIZATION_PROGRESS_NONNEGATIVE_OFFSET_REQUIRED')
    points = progress['points']
    reset = offset > len(points) or revision is not None and revision != progress['revision']
    start = 0 if reset else offset
    return {**{key: deepcopy(value) for key, value in progress.items() if key != 'points'},
            'points': deepcopy(points[start:]), 'offset': start, 'point_count': len(points),
            'reset': reset}
