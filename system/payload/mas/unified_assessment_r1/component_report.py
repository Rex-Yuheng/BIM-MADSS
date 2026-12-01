"""Read-only comparisons of the objectives accepted by one saved search."""
import re
from decimal import Decimal, InvalidOperation, localcontext
from math import isfinite

from discrete_optimization_r1.contracts import INITIAL_OBJECTIVES

from .unified_assessment import _display
from .agents.result_presentation import ROLE_ID


SCHEMA = 'mas-saved-component-report/1.0'
SAME_BASIS_BASELINE = 'frozen_baseline_composition_in_same_candidate_quantity_method'


def _eligible_values(candidate, objective_ref):
    values = candidate.get('objectives')
    refs = candidate.get('original_result_refs') or {}
    if (candidate.get('entered_search') is not True or candidate.get('structural_proposal_rejection')
            or not isinstance(values, list) or len(values) != 2
            or not all(type(value) in (int, float) and isfinite(value) for value in values)
            or refs.get('objective_definition_ref') != objective_ref
            or not all(refs.get(key) for key in ('environmental_result_ref', 'initial_installation_result_ref',
                                                  'candidate_quantity_method_ref'))):
        return None
    return tuple(Decimal(str(value)) for value in values)


def _amount(value, domain):
    return {'value_lexeme': str(value), 'display_value': _display(str(value), domain),
            'unit': 'kgCO2eq' if domain == 'ENV' else 'EUR'}


def _difference(left, right, domain):
    with localcontext() as context:
        context.prec = max(40, max(left.adjusted(), right.adjusted())
                           - min(left.as_tuple().exponent, right.as_tuple().exponent) + 3)
        return _amount(left - right, domain)


def _reduction_percent(baseline, alternative):
    if baseline == 0:
        return {'status': 'unavailable', 'reason': 'ZERO_BASELINE_PERCENTAGE_UNDEFINED'}
    with localcontext() as context:
        context.prec = 40
        value = (baseline - alternative) / abs(baseline) * Decimal(100)
    return {'status': 'available', 'value_lexeme': str(value),
            'display_value': _display(str(value), 'ENV'), 'unit': '%',
            'denominator': 'absolute_baseline'}


def _basis(candidate):
    return (candidate['original_result_refs']['candidate_quantity_method_ref'], candidate.get('calculation_scope'))


def _choice(pair, frontier):
    return {'candidate_keys': [candidate['candidate_key'] for candidate, values in frontier if values == pair],
            'gwp': _amount(pair[0], 'ENV'), 'initial_net_cost': _amount(pair[1], 'ECO')}


COMPROMISE_RULE = ('Pareto front of the group; both objectives normalised to 0-1 over that front; '
                   'smallest Euclidean distance to the ideal point (both minima), equal weights')


def _layer_thicknesses(candidate):
    return tuple(sorted((slot.get('slot_instance_id'), slot.get('registered_thickness_mm'))
                        for slot in candidate.get('composition_by_functional_slot', [])))


def _non_dominated(rows):
    return [(row, v) for row, v in rows
            if not any(o[0] <= v[0] and o[1] <= v[1] and o != v for _, o in rows)]


def _compromise(front):
    lows = [min(v[i] for _, v in front) for i in (0, 1)]
    highs = [max(v[i] for _, v in front) for i in (0, 1)]
    def distance(values):
        with localcontext() as context:
            context.prec = 40
            parts = [((values[i] - lows[i]) / (highs[i] - lows[i])) if highs[i] != lows[i] else Decimal(0) for i in (0, 1)]
            return parts[0] * parts[0] + parts[1] * parts[1]
    return min(front, key=lambda item: (distance(item[1]), item[1][0], item[1][1]))


def _schemes(run, objective_ref, frontier):
    """Six schemes (owner decision 2026-11-23): per group the lowest GWP, the lowest initial net
    cost and the compromise. 'original_thickness' keeps every layer at the existing design's
    thickness; 'selected_range' is every evaluated candidate inside the chosen total interval."""
    basis = _basis(frontier[0][0])
    evaluated = [(row, _eligible_values(row, objective_ref)) for row in run['evaluated_candidates']]
    evaluated = [(row, v) for row, v in evaluated if v is not None and _basis(row) == basis]
    baseline = next((row for row, _ in evaluated if row['candidate_key'] == run.get('baseline_candidate_key')), None)
    groups = {'selected_range': evaluated,
              'original_thickness': ([(row, v) for row, v in evaluated if _layer_thicknesses(row) == _layer_thicknesses(baseline)]
                                     if baseline is not None else [])}
    result = {'compromise_rule': COMPROMISE_RULE}
    for name, rows in groups.items():
        if not rows:
            result[name] = {'status': 'unavailable',
                            'reason': 'SAME_BASIS_BASELINE_REQUIRED' if name == 'original_thickness' else 'NO_ELIGIBLE_CANDIDATE'}
            continue
        front = _non_dominated(rows)
        low_gwp = min(front, key=lambda item: (item[1][0], item[1][1]))
        low_cost = min(front, key=lambda item: (item[1][1], item[1][0]))
        best = _compromise(front)
        result[name] = {'status': 'available', 'candidates_evaluated': len(rows), 'front_size': len(front),
            **{label: {'candidate_key': row['candidate_key'], 'gwp': _amount(v[0], 'ENV'), 'initial_net_cost': _amount(v[1], 'ECO'),
                       'registered_total_thickness_mm': row.get('registered_total_thickness_mm'),
                       'composition_by_functional_slot': row.get('composition_by_functional_slot', [])}
               for label, (row, v) in (('lowest_gwp', low_gwp), ('lowest_initial_net_cost', low_cost), ('compromise', best))}}
    return result


def with_component_report(run):
    """Add a projection to an original read response. The checkpoint is never amended."""
    if (run.get('schema_version') != 'mas-published-optimization-checkpoint/2.0'
            or run.get('fixture_only') is not False or run.get('objectives') != list(INITIAL_OBJECTIVES)
            or not isinstance(run.get('evaluated_candidates'), list)
            or not isinstance(run.get('pareto_candidates'), list)):
        return run

    report = {'schema_version': SCHEMA, 'role_id': ROLE_ID, 'LLM_calls': 0, 'status': 'unavailable',
              'checkpoint_record_sha256': run['checkpoint_record_sha256'], 'revision': run['revision']}
    projected = {**run, 'component_report': report}
    if not run['pareto_candidates']:
        report['reason'] = 'NO_SAVED_ELIGIBLE_FRONTIER'
        return projected

    objective_ref = run['objective_definition_ref']
    frontier = [(candidate, _eligible_values(candidate, objective_ref)) for candidate in run['pareto_candidates']]
    if (not all(values is not None for _, values in frontier)
            or any(_basis(candidate) != _basis(frontier[0][0]) for candidate, _ in frontier)
            or [candidate['candidate_key'] for candidate, _ in frontier] != run['frontier_candidate_keys']):
        report['reason'] = 'COMPARABLE_FRONTIER_EVIDENCE_REQUIRED'
        return projected

    min_gwp = min(values for _, values in frontier)
    min_cost = min((values for _, values in frontier), key=lambda values: (values[1], values[0]))
    report.update(status='available', lowest_gwp=_choice(min_gwp, frontier),
                  lowest_initial_net_cost=_choice(min_cost, frontier), same_minima=min_gwp == min_cost,
                  gwp_tie_margin=_difference(min_cost[0], min_gwp[0], 'ENV'),
                  net_cost_tie_margin=_difference(min_gwp[1], min_cost[1], 'ECO'),
                  baseline={'status': 'unavailable', 'reason': 'NO_SAVED_SAME_BASIS_BASELINE'})
    if run.get('accepted_baseline'):
        report['actual_baseline'] = run['accepted_baseline']
        report['baseline']['reason'] = 'ACTUAL_AND_CANDIDATE_METHOD_COVERAGE_COMPARABILITY_NOT_ESTABLISHED'
    report['composition_changes'] = []
    selections = [report['lowest_gwp']['candidate_keys'], report['lowest_initial_net_cost']['candidate_keys']]
    if all(len(keys) == 1 for keys in selections):
        low_gwp, low_cost = [next(row for row, _ in frontier if row['candidate_key'] == keys[0]) for keys in selections]
        other = {slot['slot_instance_id']: slot for slot in low_cost.get('composition_by_functional_slot', [])}
        for slot in low_gwp.get('composition_by_functional_slot', []):
            before = other.get(slot['slot_instance_id'])
            if before and any(before.get(key) != slot.get(key) for key in ('material_identity', 'registered_thickness_mm')):
                report['composition_changes'].append({'slot_instance_id': slot['slot_instance_id'],
                    'display_name': slot.get('display_name', slot.get('canonical_slot_id')),
                    'from_low_cost': {key: before.get(key) for key in ('material_identity', 'registered_thickness_mm')},
                    'to_low_gwp': {key: slot.get(key) for key in ('material_identity', 'registered_thickness_mm')}})

    report['schemes'] = _schemes(run, objective_ref, frontier)
    # Actual Revit quantities and design-estimate quantities have distinct bases.
    if run.get('baseline_basis') != SAME_BASIS_BASELINE or not run.get('baseline_candidate_key'):
        return projected
    baseline = next((row for row in run['evaluated_candidates']
                     if row['candidate_key'] == run['baseline_candidate_key']), None)
    values = _eligible_values(baseline, objective_ref) if baseline is not None else None
    if values is not None and _basis(baseline) == _basis(frontier[0][0]):
        report['baseline'] = {'status': 'available', 'candidate_key': baseline['candidate_key'],
                              'gwp': _amount(values[0], 'ENV'), 'initial_net_cost': _amount(values[1], 'ECO'),
                              'gwp_reduction': _difference(values[0], min_gwp[0], 'ENV'),
                              'initial_net_cost_reduction': _difference(values[1], min_cost[1], 'ECO'),
                              'gwp_reduction_percent': _reduction_percent(values[0], min_gwp[0]),
                              'initial_net_cost_reduction_percent': _reduction_percent(values[1], min_cost[1]),
                              'better_on_both': [row['candidate_key'] for row, objectives in frontier
                                                 if objectives[0] < values[0] and objectives[1] < values[1]]}
        for name, pair in (('lowest_gwp', min_gwp), ('lowest_initial_net_cost', min_cost)):
            report[name]['change_from_baseline'] = {
                'gwp': _difference(pair[0], values[0], 'ENV'),
                'initial_net_cost': _difference(pair[1], values[1], 'ECO'),
                'gwp_reduction_percent': _reduction_percent(values[0], pair[0]),
                'initial_net_cost_reduction_percent': _reduction_percent(values[1], pair[1])}
    return projected


def component_report_view(run):
    projection = with_component_report(run).get('component_report')
    result = {key: run.get(key) for key in ('run_id', 'fixture_only', 'component_instance_id', 'original_command',
                                           'revision', 'checkpoint_record_sha256', 'generations_completed',
                                           'thickness_limits_mm', 'status', 'objective_definition_ref')}
    result.update(schema_version='mas-component-report-view/1.0', read_starts_calculation=False,
                  component_report=projection, pareto_candidates=[], points=[],
                  frontier_candidate_keys=run.get('frontier_candidate_keys', []))
    if projection and projection['status'] == 'available':
        unique = {keys[0] for keys in (projection['lowest_gwp']['candidate_keys'],
                                      projection['lowest_initial_net_cost']['candidate_keys']) if len(keys) == 1}
        result['pareto_candidates'] = [
            {key: candidate[key] for key in ('candidate_key', 'registered_total_thickness_mm', 'composition_by_functional_slot', 'original_result_refs', 'agent_collaboration')
             if key in candidate}
            for candidate in run['pareto_candidates'] if candidate['candidate_key'] in unique]
        basis = _basis(run['pareto_candidates'][0])
        result['points'] = [{key: row[key] for key in ('candidate_key', 'objectives', 'registered_total_thickness_mm') if key in row}
            for row in run['evaluated_candidates'] if _eligible_values(row, run['objective_definition_ref']) is not None
            and _basis(row) == basis]
    return result


def with_saved_scenarios(publication):
    """Render original Owner deltas and retain the baseline identity used to produce them."""
    if publication.get('schema_version') != 'mas-lcc-results-read/1.0':
        return publication
    scenarios = []
    for row in publication.get('results', []):
        scenario = row.get('standard_sensitivity') or {}
        baseline = scenario.get('baseline_result_ref') or {}
        comparison = scenario.get('comparison') or {}
        keys = ('baseline_LCC', 'scenario_LCC', 'difference')
        if (row.get('original_store_persisted') is not True or row.get('fixture_only') is True
                or scenario.get('fixture_only') is True or scenario.get('scenario_version') != '4.0'
                or not scenario.get('scenario_id') or not baseline.get('result_id')
                or not re.fullmatch(r'[0-9a-f]{64}', baseline.get('sha256') or '')
                or not re.fullmatch(r'[0-9a-f]{64}', row.get('result_sha256') or '')
                or not row.get('result_id') or scenario.get('project_facts_changed') is not False
                or scenario.get('ENV_calculation_called') is not False
                or comparison.get('unit') != 'EUR' or any(comparison.get(key) is None for key in keys)):
            continue
        try:
            amounts = {key: Decimal(str(comparison[key])) for key in keys}
        except InvalidOperation:
            continue
        if not all(value.is_finite() for value in amounts.values()):
            continue
        scenarios.append({'scenario_id': scenario['scenario_id'], 'scenario_version': scenario['scenario_version'],
                          'baseline_result_ref': baseline, 'result_id': row['result_id'],
                          'result_sha256': row['result_sha256'], 'assumptions': scenario.get('changed_assumptions'),
                          'comparison': {key: _amount(value, 'ECO') for key, value in amounts.items()}})
    return {**publication, 'report_scenarios': scenarios}
