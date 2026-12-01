"""Read-only Report index over the original, nonduplicated assessment projection."""
from copy import deepcopy
from decimal import Decimal
from .unified_assessment import _aggregate, _amount
from .canonical_env_evaluator import digest

CATEGORIES = ('foundation', 'external_wall', 'internal_wall', 'floor', 'roof', 'window')


def _sum_costs(values):
    result = _aggregate([{'actual_status':'available','actual_lexeme':str(value)} for value in values],
                        'ECO', permitted=True, reason='REPORT_KNOWN_DATA_ONLY')
    return result['known_subtotal_lexeme'] if values else '0'


def _qualified_metric(row, domain):
    metric = row.get('metrics', {}).get(domain) or {}
    unit = 'kgCO2eq' if domain == 'ENV' else 'EUR'
    for key, state in (('total', 'complete'), ('known_subtotal', 'partial')):
        amount = metric.get(key) or {}
        if amount.get('status') == 'available' and amount.get('unit') == unit:
            return state, amount
    state = 'unassessed' if row.get('display_state') == 'not_assessed' else 'unavailable'
    return state, None


def known_amount(row, domain):
    _, amount = _qualified_metric(row, domain)
    if amount is not None:
        return deepcopy(amount)
    return _amount(None, 'kgCO2eq' if domain == 'ENV' else 'EUR', domain)


def coverage(row, domain):
    state, _ = _qualified_metric(row, domain)
    return state


def report_overview(view, searches=None):
    unique = {}
    scoped = view.get('scientific_scope') or view.get('assessment_coverage', {}).get('next_scientific_scope') or {}
    included = set(scoped['instance_ids']) if isinstance(scoped.get('instance_ids'), list) else None
    for row in view.get('component_instances', []):
        if row.get('component_id') not in CATEGORIES or row.get('assessment_scope') == 'geometry_only_excluded_from_assessment':
            continue
        uid = row['instance_id']
        if included is not None and uid not in included:
            continue
        if uid in unique:
            raise ValueError('REPORT_DUPLICATE_COMPONENT_REFUSED')
        unique[uid] = row
    rows = list(unique.values())
    contributions = []
    for category in CATEGORIES:
        members = [row for row in rows if row['component_id'] == category]
        amounts = {}
        for domain in ('ENV', 'ECO'):
            operands = []
            for row in members:
                amount = known_amount(row, domain)
                ref = row.get('saved_domain_results', {}).get(domain) or row.get('saved_result')
                operands.append({'actual_status': amount['status'], 'actual_lexeme': amount['value_lexeme'],
                                 'result_refs': [ref] if ref else []})
            value = _aggregate(operands, domain, permitted=True, reason='REPORT_KNOWN_DATA_ONLY')
            amounts[domain] = _amount(value['known_subtotal_lexeme'], 'kgCO2eq' if domain == 'ENV' else 'EUR', domain)
        contributions.append({'component_id': category, 'instance_count': len(members), 'amounts': amounts})
    shared_costs = deepcopy((view.get('building') or {}).get('shared_work_package_display'))
    seen = set()
    assigned = {category: [] for category in CATEGORIES}
    for item in (shared_costs or {}).get('items', []):
        ref = item.get('result_ref')
        key = digest(ref or item)
        if key in seen:
            raise ValueError('REPORT_DUPLICATE_SHARED_RESULT_REFUSED')
        seen.add(key)
        values = []
        for category, amount in item.get('replacement_category_amounts', {}).items():
            if category not in ('external_wall','window','roof') or amount.get('status') != 'available' or amount.get('unit') != 'EUR':
                raise ValueError('REPORT_SCAFFOLD_CATEGORY_AMOUNT_INVALID')
            value = Decimal(amount['value_lexeme'])
            if not value.is_finite():
                raise ValueError('REPORT_SCAFFOLD_CATEGORY_AMOUNT_INVALID')
            assigned[category].append(value)
            values.append(value)
        base = item.get('present_value') or {}
        if base.get('status') != 'available':
            base = item.get('known_subtotal') or {}
        if base.get('status') == 'available' and base.get('unit') == 'EUR':
            item['report_amount'] = _amount(_sum_costs([base['value_lexeme'], *[value.copy_negate() for value in values]]), 'EUR', 'ECO')
        elif values:
            raise ValueError('REPORT_SCAFFOLD_LEDGER_TOTAL_REQUIRED')
    for contribution in contributions:
        base = contribution['amounts']['ECO']
        values = assigned[contribution['component_id']]
        scaffold = _sum_costs(values)
        contribution['cost_parts'] = {'component_cost':deepcopy(base),
            'scaffolding':_amount(scaffold, 'EUR', 'ECO')}
        if values:
            own = base['value_lexeme'] if base['status'] == 'available' else '0'
            contribution['amounts']['ECO'] = _amount(_sum_costs([own,scaffold]),'EUR','ECO')
    alternatives = {row['instance_id']: 0 for row in rows} if searches is not None else {}
    from .component_report import with_component_report
    for run in searches or []:
        uid = run.get('component_instance_id')
        if uid not in alternatives or run.get('original_command', {}).get('accepted_model_ref') != view.get('accepted_model_ref'):
            continue
        projected = with_component_report(run).get('component_report') or {}
        count = run.get('comparable_alternative_count')
        if projected.get('status') == 'available':
            count = len(run['frontier_candidate_keys'])
        if type(count) is int and count >= 0:
            alternatives[uid] = max(alternatives.get(uid) or 0, count)
        elif not alternatives.get(uid):
            alternatives[uid] = None
    components = [{'instance_id': row['instance_id'], 'component_id': row['component_id'],
        'display_name': row.get('display_name'), 'amounts': {d: known_amount(row, d) for d in ('ENV', 'ECO')},
        'coverage': {d: coverage(row, d) for d in ('ENV', 'ECO')},
        'detail_ref': deepcopy(row.get('detail_ref')), 'alternative_count': alternatives.get(row['instance_id'])} for row in rows]
    counts = {domain: dict.fromkeys(('complete', 'partial', 'unassessed', 'unavailable'), 0)
              for domain in ('ENV', 'ECO')}
    for component in components:
        for domain, state in component['coverage'].items():
            counts[domain][state] += 1
    return {'schema_version': 'mas-report-overview/1.0', 'read_starts_calculation': False,
        'accepted_model_ref': deepcopy(view.get('accepted_model_ref')),
        'source_projection_ref': deepcopy(view.get('publication_read') or view.get('display_ref') or view.get('publication_ref')),
        'analysis_state': (view.get('model_analysis') or {}).get('state'),
        'contributions': contributions, 'coverage': counts,
        'known_totals': {d: known_amount(view.get('building') or {}, d) for d in ('ENV','ECO')},
        'shared_costs': shared_costs,
        'soc_coverage': deepcopy((view.get('building') or {}).get('result_organization', {}).get('soc_coverage')),
        'components': components}


def report_input(header, components):
    """Project only the fields read by the building report before crossing the Owner port."""
    fields = ('instance_id', 'component_id', 'assessment_scope', 'display_name', 'display_state',
              'detail_ref', 'saved_domain_results', 'saved_result', 'component_reference_area')
    rows = []
    for component in components:
        if component.get('component_id') not in CATEGORIES or component.get('assessment_scope') == 'geometry_only_excluded_from_assessment':
            continue
        row = {key: component[key] for key in fields if key in component}
        row['metrics'] = {domain: {key: metric[key] for key in ('total', 'known_subtotal') if key in metric}
                          for domain in ('ENV', 'ECO') if (metric := component.get('metrics', {}).get(domain))}
        rows.append(row)
    projected = {key: header[key] for key in ('schema_version', 'read_starts_calculation', 'accepted_model_ref',
                 'publication_read', 'display_ref', 'publication_ref') if key in header}
    building = header.get('building') or {}
    coverage = header.get('assessment_coverage') or {}
    projected.update(catalogue={'selected_ref': (header.get('catalogue') or {}).get('selected_ref')},
                     scientific_scope=header.get('scientific_scope') or coverage.get('next_scientific_scope'),
                     model_analysis={'state': (header.get('model_analysis') or {}).get('state')},
                     component_instances=rows, building={
                         'metrics': {d: {k: m[k] for k in ('total','known_subtotal') if k in m}
                                     for d,m in (building.get('metrics') or {}).items() if d in ('ENV','ECO')},
                         'shared_work_package_display': building.get('shared_work_package_display'),
                         'result_organization': {'soc_coverage': (building.get('result_organization') or {}).get('soc_coverage')}})
    return projected
