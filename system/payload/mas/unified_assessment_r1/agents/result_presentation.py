"""Role eight's deterministic organization of already accepted results and evidence."""
from copy import deepcopy
import json

ROLE_ID = 'explanation'
SCHEMA = 'mas-result-organization/1.0'

# Exact source property vocabulary. Unknown properties stay in the source details.
SOC_TYPES = {
    'thermal': {'thermal_conductivity_w_mk', 'design_thermal_conductivity_w_mk',
                'thermal_resistance_source', 'glazing_ug_w_m2k', 'Wärmeleitfähigkeit',
                'Wärmedurchlasswiderstand'},
    'fire': {'reaction_to_fire', 'Brandverhalten', 'Brandverhalten (DIN EN 13501-1)',
             'Brandverhalten DIN EN 13501', 'Baustoffklasse (DIN 4102-1)', 'EN13501', 'DIN4102'},
    'acoustic': {'airborne_sound_reduction_db', 'impact_sound_improvement_db',
                 'weighted_sound_reduction_index', 'sound_reduction_source', 'sound_class_source',
                 'Schalldämmmaß', 'Schalldämmmaß Rw'},
}


def _key(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def social_coverage(soc):
    """Count sourced declarations and distinct covered instances, never performance."""
    soc = soc or {}
    result = {'status': 'available' if soc else 'not_assessed', 'dimensions': [],
              'unassessed_instance_count': soc.get('unassessed_instance_count'),
              'scope': 'source_data_coverage_only', 'SOC_score': None}
    for dimension, types in SOC_TYPES.items():
        declarations, instances, conflicted, mismatched = set(), set(), set(), set()
        for item in soc.get('items', []):
            fact = item.get('fact') or {}
            if (fact.get('type') not in types or item.get('status') != 'available'
                    or fact.get('identity_status') != 'bound' or not fact.get('sources')
                    or fact.get('source_placeholder') is True or fact.get('value') is None):
                continue
            identity = _key(fact)
            declarations.add(identity)
            if item.get('conflicting_declarations'):
                conflicted.add(identity)
            for binding in item.get('coverage_refs', []):
                uid = binding.get('component_instance_id')
                if uid:
                    instances.add(uid)
                    if binding.get('applicability_status') == 'material_dimension_mismatch':
                        mismatched.add(uid)
        result['dimensions'].append({'dimension': dimension, 'source_declaration_count': len(declarations),
            'covered_instance_count': len(instances), 'conflicting_declaration_count': len(conflicted),
            'dimension_mismatch_instance_count': len(mismatched)})
    return result


def organize_domain_outcomes(outcomes):
    """One shared summary for the role receipt and the saved-result read projection."""
    domains = []
    for domain in ('ENV', 'ECO'):
        outcome = outcomes.get(domain) or {}
        gaps = list(dict.fromkeys(gap.get('reason') or gap.get('field')
                                for gap in outcome.get('missing_fields', []) if gap.get('reason') or gap.get('field')))
        complete = outcome.get('result_status') == 'available'
        domains.append({'domain': domain, 'status': outcome.get('result_status', 'not_assessed'),
            'result_refs': deepcopy(outcome.get('result_refs', [])), 'gap_codes': gaps,
            'comparison_readiness': 'check_method_and_scope' if complete else 'complete_result_required',
            'effect': ('Check matching modules, quantity basis and study period before comparing GWP.' if complete else
                       'A GWP subtotal cannot establish whole-component improvement.') if domain == 'ENV' else
                      ('Compare lifecycle costs under the same economic profile.' if complete else
                       'Missing lifecycle costs prevent full-LCC comparison; supported initial costs remain usable.')})
    return {'schema_version': SCHEMA, 'role_id': ROLE_ID, 'LLM_calls': 0,
            'scientific_result_created': False, 'domains': domains}


def organize_assessment(row):
    """Derive view-only findings from this exact formal component/aggregate projection."""
    outcomes = {}
    for domain in ('ENV', 'ECO'):
        metric = (row.get('metrics') or {}).get(domain) or {}
        # A component intensity is never used as a component total.
        total = metric.get('total') or (metric if metric.get('unit') in ('EUR', 'kgCO2eq') else {})
        codes = list(dict.fromkeys([*(metric.get('reason_codes') or []), *(total.get('reason_codes') or [])]))
        outcomes[domain] = {'result_status': total.get('status', 'unknown'),
            'missing_fields': [{'reason': code} for code in codes],
            'result_refs': [(row.get('saved_domain_results') or {}).get(domain) or row.get('saved_result')]}
        outcomes[domain]['result_refs'] = [ref for ref in outcomes[domain]['result_refs'] if ref]
    result = organize_domain_outcomes(outcomes)
    quality = row.get('constraints_evidence') or row.get('quality') or {}
    items = quality.get('items', [])
    result['quality'] = {'status': 'available' if items else 'not_assessed',
        'passed_check_count': sum(item.get('status') == 'pass' for item in items),
        'findings': [deepcopy(item) for item in items if item.get('status') != 'pass']}
    groups = {}
    for index, item in enumerate(result['quality']['findings']):
        group = groups.setdefault((item.get('display_name'), item.get('status'), item.get('domain')),
            {'display_name': item.get('display_name'), 'status': item.get('status'), 'finding_indices': []})
        group['finding_indices'].append(index)
    result['quality']['finding_groups'] = list(groups.values())
    result['soc_coverage'] = social_coverage(row.get('SOC') or row.get('soc'))
    limitations = []
    for domain in ('ENV', 'ECO'):
        metric = (row.get('metrics') or {}).get(domain) or {}
        if metric.get('bounded_recipe'):
            limitations.append({'domain': domain, 'kind': 'bounded_recipe', 'evidence': deepcopy(metric['bounded_recipe'])})
    result['limitations'] = limitations
    return result


def with_result_organization(row):
    from ..result_coverage import cost_coverage
    return {**row, 'result_organization': organize_assessment(row),
            'cost_coverage': cost_coverage(row.get('lifecycle_eco'))}
