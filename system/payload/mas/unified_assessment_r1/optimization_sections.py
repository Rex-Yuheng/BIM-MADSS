"""Saved section colours from the same ENV and range projections as Assessment."""
from copy import deepcopy

from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import need
from .canonical_projection import _amount, _reference_display_facts, _reference_reuse_matches, _checked_domain_results
from .environment_reference_ranges import project_range, _reference_native_context
from .owner_snapshot import _area
from .result_coverage import module_coverage
from .unified_assessment import _aggregate, _metric


def section_projection(prepared, saved_env, reference_ranges):
    _checked_domain_results(prepared,None,{'ENV':saved_env})
    env_ref = {key:saved_env[key] for key in ('result_id','result_sha256')}
    native, _ = _reference_native_context(prepared['capture'])
    if 'optimization_native_inputs' in prepared['capture']:
        from .component_preparation import formal_component_area
        area = (formal_component_area(prepared, {'scope':prepared['scope'], 'input_sha256':digest(prepared)})
                if native.get('reference_area', {}).get('status') == 'available' else None)
    else:
        area = _area(prepared['capture'], {
            'capture_pin':{'bytes':len(canonical(prepared['capture'])), 'sha256':digest(prepared['capture'])},
            'snapshot_id':prepared['scope']['snapshot_id']}, prepared['scope']['component_instance_id'],
            {'denominator_refs':[]})
    ranges, reference_ref = {}, None
    if reference_ranges is not None:
        facts = _reference_display_facts(reference_ranges)
        need(facts['scope'] == prepared['scope'] and ((not reference_ranges.get('reference_reuse_binding') and facts['actual_result_ref'] == env_ref)
             or _reference_reuse_matches(prepared['scope'],saved_env,reference_ranges)),
             'OPTIMIZATION_SECTION_RANGE_RESULT_MISMATCH')
        ordinals = {row['slot_id']:index for index,row in enumerate(reference_ranges['result']['facts']['slots'])}
        ranges = {row['slot_id']:(ordinals.get(row['slot_id']),row) for row in facts['slots']}
        reference_ref = {key:reference_ranges[key] for key in ('result_id','result_sha256')}
    actual = {row['slot_id']:(index,row) for index,row in enumerate(saved_env['result']['facts']['slots'])}
    metrics, slots = [], []
    for slot in prepared['slots']:
        result_index, result = actual[slot['slot_id']]
        total = (result.get('ENV') or {}).get('cumulative_excluding_D') or {}
        value = repr(total['value']) if total.get('status') == 'available' else None
        reasons = result.get('ENV_reasons') or [row['reason'] for row in (result.get('ENV') or {}).get('evidence_requests',[])]
        metric = _amount(value, reasons, [{**env_ref,'json_pointer':'/facts/slots/'+str(result_index)+'/ENV'}])
        metric['module_coverage'] = module_coverage(result.get('ENV'))
        if 'partial' in metric['module_coverage'].values():
            metric['source_coverage_partial'] = True
        index, bounds = ranges.get(slot['slot_id'], (None,None))
        project_range(metric, bounds, reference_ref, slot_index=index)
        metrics.append(metric)
        projected = _metric(metric,'ENV',area)
        projected['range'].update({key:deepcopy(metric[key]) for key in (
            'position_status','reference_coverage','reference_method','reference_result_ref',
            'reference_members_ref','reference_bound_reuse') if key in metric})
        projected['range']['reason_codes'] = [] if metric.get('range_status') == 'available' else metric.get('range_reason_codes',[])
        slots.append({'canonical_slot_id':slot['slot_id'], 'ENV':projected})
    aggregate = _aggregate(metrics,'ENV',permitted=True,reason='FROZEN_COMPONENT_SLOT_COVERAGE_INCOMPLETE')
    if any(metric.get('source_coverage_partial') for metric in metrics):
        aggregate['source_coverage_partial'] = True
    component = _metric(aggregate,'ENV',area)
    component['range']['position_status'] = aggregate.get('position_status')
    return {'schema_version':'mas-optimization-section-gwp/1.0',
        'env_result_ref':env_ref, 'reference_result_ref':reference_ref,
        'scope':deepcopy(prepared['scope']), 'component':component, 'slots':slots}
