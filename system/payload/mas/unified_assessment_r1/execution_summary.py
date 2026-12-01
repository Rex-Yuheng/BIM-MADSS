"""Saved execution status is independent of scientific coverage."""
from copy import deepcopy
import hashlib
import json


def glazing_current_material_binding(proof, bound):
    """Validate a version-only quantity declaration projection, not product substitution."""
    parameters=proof.get('parameters') or {}
    declared={key:(parameters.get(key) or {}).get('value')
              for key in ('permanent_id','record_version')}
    unsigned={key:value for key,value in proof.items() if key!='sha256'}
    return (proof.get('schema_version')=='mas-native-window-glazing-declaration/1.2'
        and proof.get('material_binding_basis')=='current_native_material_assignment'
        and proof.get('input_declaration_schema')==('mas-native-window-glazing-declaration/1.1'
            if proof.get('assembly_kind')=='insulating_glass_unit' else 'mas-native-window-glazing-declaration/1.0')
        and proof.get('input_declaration_schema')==(parameters.get('schema') or {}).get('value')
        and proof.get('declared_material_record_ref')==declared
        and all(type(v) is str and v and v==v.strip() for v in declared.values())
        and type(bound) is dict and set(bound)=={'permanent_id','record_version'}
        and all(type(v) is str and v and v==v.strip() for v in bound.values())
        and declared['permanent_id']==bound['permanent_id']
        and proof.get('material_record_ref')==bound
        and proof.get('sha256')==hashlib.sha256(json.dumps(unsigned,sort_keys=True,
            ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf8')).hexdigest())


def component_execution(row):
    states = row.get('domain_operation_states') or {}
    refs = row.get('saved_domain_results') or {}
    domains = {}
    for domain in ('ENV', 'ECO'):
        state = states.get(domain) or {}
        status = state.get('state') if isinstance(state, dict) else state
        metric = (row.get('metrics') or {}).get(domain) or {}
        reference = refs.get(domain)
        domains[domain] = {'operation_status': status or ('COMPLETED' if reference else 'NOT_RECORDED'),
            'result_ref': deepcopy(reference), 'result_status': metric.get('status', 'unknown'),
            'has_saved_result': bool(reference),
            'complete_total_available': (metric.get('total') or {}).get('status') == 'available',
            'reason_codes': deepcopy(metric.get('reason_codes', []))}
    return {'schema_version': 'mas-component-execution-summary/1.0', 'domains': domains,
            'has_saved_assessment': bool(row.get('saved_result') or any(refs.values())),
            'read_starts_calculation': False}


def model_execution(analysis):
    states = analysis.get('component_outcomes') or {}
    workflows = analysis.get('workflow_outcomes') or []
    unknown = (analysis.get('operation_outcome') == 'unknown'
        or analysis.get('analysis_status') == 'OUTCOME_UNKNOWN'
        or bool(analysis.get('unsettled_workflow_refs'))
        or any(row.get('operation_outcome') == 'unknown' for row in workflows))
    saved = analysis.get('state') == 'COMPLETED' and bool(analysis.get('original_result_ref'))
    gaps = bool(analysis.get('reason_codes') or analysis.get('reference_reason_codes'))
    status = ('outcome_unknown' if unknown else 'stopped' if analysis.get('analysis_status') == 'STOPPED'
              else 'completed_with_gaps' if saved and gaps else 'completed' if saved else 'pending')
    return {'schema_version': 'mas-model-execution-summary/1.0', 'status': status,
            'completed_component_operations': sum(row.get('state') == 'COMPLETED' for row in states.values()),
            'component_outcome_count': len(states), 'has_scientific_gaps': gaps,
            'original_analysis_status': analysis.get('analysis_status'), 'read_starts_calculation': False}


def glazing_identity_conflict(row):
    if row.get('component_id') != 'window':
        return None
    observation = row.get('native_observation') or {}
    glazing = observation.get('window_glazing_scope') or {}
    parameters = glazing.get('parameters') or {}
    declaration = {key: parameters.get(key, {}).get('value') for key in ('permanent_id', 'record_version')}
    physical_bindings = (binding.get('physical_binding') for binding in row.get('material_bindings', []))
    bindings = [physical['material_record_ref'] for physical in physical_bindings
                if physical is not None and physical.get('canonical_slot_id') == 'window_glazing'
                and physical.get('material_record_ref')]
    if (not all(declaration.values()) or len(bindings) != 1
            or declaration == bindings[0]):
        return None
    if glazing_current_material_binding(glazing.get('declaration_ref') or {}, bindings[0]):
        return None
    return {'reason': 'GLAZING_DECLARATION_MATERIAL_IDENTITY_CONFLICT',
            'declared': declaration, 'bound_material': deepcopy(bindings[0]),
            'affected_claims': ['glazing_quantities', 'ENV', 'ECO', 'SOC'],
            'action': 'Verify the intended product and construction, correct the native glazing declaration, then capture a new snapshot.',
            'automatic_rebinding': False}
