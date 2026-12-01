"""Project explicit selected Source tuples and unchanged native ENV literals.

Static selection is not candidate admission, method comparability or a project
quantity grant. No density, thickness or displayed impact reconstructs a factor.
"""
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import re

_SELECTIONS = (
    'Owner_selected_binding', 'Owner_selected_bounded_ENV', 'Owner_selected_scientific_tuple',
    'actual_Owner_selected_product_ENV_facts_verbatim', 'actual_Owner_selected_static_product_facts_verbatim',
    'actual_Owner_selected_static_scope', 'actual_Owner_selected_static_tuple',
    'actual_Source_Owner_selected_preparation_tuple', 'current_Owner_bounded_reference_selection',
    'current_Owner_limited_static_selection', 'current_Source_Owner_preparation_selection',
    'current_Source_Owner_selected_bounded_preparation_binding', 'official_primary_exact_selected_scope',
    'selected_under_conditional_human_density_exception',
)
_TUPLE_KEYS = (('dataset_uuid', 'dataset_version'), ('ENV_UUID', 'ENV_version'), ('uuid', 'version'),
               ('UUID', 'native_version'), ('UUID', 'version'), ('uuid', 'native_version'),
               ('process_uuid', 'process_native_version'), ('process_uuid', 'dataset_version'),
               ('official_UUID', 'native_version'), ('dataset_uuid', 'dataset_native_version'))
_UNITS = ('native_reference_unit', 'reference_unit_native', 'reference_unit', 'native_unit', 'input_unit_literal', 'native_unit_name')
_AMOUNTS = ('native_reference_amount', 'native_reference_amount_literal', 'reference_amount_literal', 'reference_amount', 'input_amount_literal')
_MODULES = ('A1-A3', 'C3', 'C4', 'D')


def _impact_unit_declarations(value, path):
    declarations=[]
    method_context=(path.endswith('/method_and_stage_facts') or 'method_uuid' in value or 'method_UUID' in value
        or any(key in value for key in ('method_reference_attributes','method_ref_attributes','method_attributes_original','method_ref_attributes_original')))
    if not method_context:return declarations
    keys=('indicator_unit','output_unit')
    if path.endswith('/method_and_stage_facts'):keys+=('unit',)
    for key in keys:
        if type(value.get(key)) is str and value[key].strip():declarations.append((path+'/'+key,value[key]))
    output=value.get('output_unit_original')
    if type(output) is list:
        for i,group in enumerate(output):
            if type(group) is not dict:continue
            for j,label in enumerate(group.get('unit_labels',[])):
                if type(label) is dict and type(label.get('text')) is str and label['text'].strip():
                    declarations.append((path+'/output_unit_original/'+str(i)+'/unit_labels/'+str(j)+'/text',label['text']))
    return declarations


def _kg_co2eq(unit):
    normalized=re.sub(r'[\s.\-\u2010\u2011]','',unit.lower().replace('₂','2'))
    return normalized in ('kgco2eq','kgco2e','kgco2equivalent','kgco2equivalents')


def _nodes(value, path=''):
    if type(value) is dict:
        yield path, value
        for key, child in value.items():
            yield from _nodes(child, path + '/' + key.replace('~', '~0').replace('/', '~1'))
    elif type(value) is list:
        for i, child in enumerate(value):
            yield from _nodes(child, path + '/' + str(i))


def _tuples(node):
    return {(node[a], node[b]) for a, b in _TUPLE_KEYS if type(node.get(a)) is str and
        re.fullmatch(r'[0-9a-fA-F-]{36}', node[a]) and type(node.get(b)) is str and node[b]}


def _strings(value):
    if type(value) is str:
        return [value]
    if type(value) is list:
        return [text for child in value for text in _strings(child)]
    if type(value) is dict:
        return _strings(value.get('text', []))
    return []


def native_environment_projection(evidence, *, native_reference_units=None):
    from .typed_source_inputs import project_environment
    typed = project_environment(evidence, native_reference_units=native_reference_units)
    if typed is not None:
        return typed
    nodes = list(_nodes(evidence))
    selections = [(key, evidence[key]) for key in _SELECTIONS if type(evidence.get(key)) is dict]
    selected = {pair for _, value in selections for _, node in _nodes(value) for pair in _tuples(node)}
    selection_pointers = ['/' + key for key, _ in selections]
    product_modules = evidence.get('selected_product_reference_modules')
    direct_product = (not selections and type(product_modules) is list and bool(product_modules)
        and len(product_modules) == len(set(product_modules)) and bool(_tuples(evidence)))
    if direct_product:
        selected = _tuples(evidence)
        selection_pointers = list(dict.fromkeys('/' + key for pair in _TUPLE_KEYS
            if all(key in evidence for key in pair) and (evidence[pair[0]], evidence[pair[1]]) in selected for key in pair))
        selection_pointers.append('/selected_product_reference_modules')
    # This is the selected profile's declared Source mapping, not a project grant.
    mapping = evidence.get('original_A_mapping_verbatim')
    declared_mapping = (not selections and not direct_product and type(mapping) is dict
        and len(_tuples(mapping)) == 1 and
        {pair for _,node in nodes for pair in _tuples(node)} == _tuples(mapping))
    if declared_mapping:
        selected = _tuples(mapping)
        selection_pointers = ['/original_A_mapping_verbatim/' + key for pair in _TUPLE_KEYS
            if all(key in mapping for key in pair) and (mapping[pair[0]],mapping[pair[1]]) in selected for key in pair]
    if len(selected) != 1:
        return {'status': 'unavailable', 'reason': 'SOURCE_ENV_DATASET_SELECTION_NOT_UNIQUE_OR_NOT_DECLARED',
                'selection_pointers': selection_pointers}
    selected_tuple = next(iter(selected))
    all_tuples = {pair for _, node in nodes for pair in _tuples(node)}
    selected_units = {node[key] for _, value in selections for _, node in _nodes(value)
        for key in _UNITS if type(node.get(key)) is str}
    selected_amounts = {str(node[key]) for _, value in selections for _, node in _nodes(value)
        for key in _AMOUNTS if type(node.get(key)) in (str, int, float)}
    if direct_product:
        selected_units.update(evidence[key] for key in _UNITS if type(evidence.get(key)) is str)
        selected_amounts.update(str(evidence[key]) for key in _AMOUNTS if type(evidence.get(key)) in (str, int, float))
        reference = evidence.get('native_reference') or {}
        literal = reference.get('native_unit_literal_from_process_UseAdvice')
        if (reference.get('process_UseAdvice_is_direct_m3_anchor') is True
                and reference.get('quantity_type') == 'Volume' and type(literal) is str
                and re.match(r'^\s*1\s*m(?:³|3)(?:\s|$)', literal)):
            selected_units.add('m3')
            amount = reference.get('process_exchange_meanAmount_literal')
            if type(amount) in (str, int, float):
                selected_amounts.add(str(amount))
    if all_tuples == {selected_tuple}:
        if not selected_units:
            selected_units = {node[key] for _, node in nodes for key in
                ('native_reference_unit', 'reference_unit_native', 'input_unit_literal', 'native_unit_name')
                if type(node.get(key)) is str}
        if not selected_amounts:
            selected_amounts = {str(node[key]) for _, node in nodes for key in _AMOUNTS
                if type(node.get(key)) in (str, int, float)}
            selected_amounts.update(str(node['original_declared_quantity_fields']['meanAmount'])
                for path,node in nodes if path.endswith('/reference_exchange')
                and type(node.get('original_declared_quantity_fields')) is dict
                and type(node['original_declared_quantity_fields'].get('meanAmount')) in (str,int,float))
    root_labels = {text for _, node in nodes for key in
        ('method_labels', 'method_names', 'method_declared_label', 'indicator_name', 'indicator_label') for text in _strings(node.get(key, []))}
    shared_method_units=(_impact_unit_declarations(evidence.get('method_and_stage_facts',{}),'/method_and_stage_facts')
        if all_tuples=={selected_tuple} else [])
    records = []

    def walk(value, path='', inherited=None):
        inherited = dict(inherited or {})
        if type(value) is dict:
            declared_units=_impact_unit_declarations(value,path)
            if declared_units:
                inherited['impact_unit_declarations']=[*inherited.get('impact_unit_declarations',[]),*declared_units]
            tuples = _tuples(value)
            if tuples:
                inherited['datasets'] = tuples
            for key in _UNITS:
                if type(value.get(key)) is str:
                    inherited['unit'] = value[key]
            for key in _AMOUNTS:
                if type(value.get(key)) in (str, int, float):
                    inherited['amount'] = str(value[key])
            if 'method_labels' in value:
                inherited['method_labels'] = deepcopy(value['method_labels'])
            if 'method_uuid' in value:
                inherited['method'] = {key: deepcopy(value.get(key)) for key in ('method_uuid', 'method_version')}
            if 'method_UUID' in value:
                inherited['method'] = {'method_uuid': deepcopy(value['method_UUID']), 'method_version': deepcopy(value.get('method_version'))}
            for key in ('method_ref_attributes', 'method_ref_attributes_original', 'method_attributes_original'):
                if type(value.get(key)) is dict:
                    inherited['declared_method_attributes'] = deepcopy(value[key])
            if path.endswith('/GWP_total_original_literal'):
                inherited['method_labels'] = ['GWP-total (explicit Source field GWP_total_original_literal)']
                for module, literal in value.items():
                    if module in _MODULES and type(literal) in (str, int, float):
                        walk({'module': module, 'value_literal': literal}, path + '/' + module, inherited)
            if direct_product and path == '/method_and_stage_facts':
                for module, literal in (value.get('module_lexemes') or {}).items():
                    if module in _MODULES and module in product_modules and type(literal) in (str, int, float):
                        walk({'module': module, 'value_literal': literal}, path + '/module_lexemes/' + module, inherited)
                for index, amount in enumerate(value.get('exact_module_amounts') or []):
                    modules = {text for key, text in (amount.get('attributes') or {}).items()
                               if key == 'module' or key.endswith('}module')}
                    if len(modules) == 1 and next(iter(modules)) in product_modules and type(amount.get('raw_text')) is str:
                        walk({'module': next(iter(modules)), 'value_literal': amount['raw_text']},
                            path + '/exact_module_amounts/' + str(index) + '/raw_text', inherited)
            module = value.get('module')
            if module in _MODULES and type(value.get('value_literal')) in (str, int, float):
                datasets = inherited.get('datasets', all_tuples)
                if datasets == {selected_tuple}:
                    records.append({'source_pointer': path, 'module': module,
                        'value_lexeme': str(value['value_literal']),
                        'scenario': value.get('scenario', value.get('scenario_identifier')) or None,
                        **deepcopy(inherited)})
            for key, child in value.items():
                walk(child, path + '/' + key.replace('~', '~0').replace('/', '~1'), inherited)
        elif type(value) is list:
            for i, child in enumerate(value):
                walk(child, path + '/' + str(i), inherited)

    walk(evidence)
    factors = {}
    for module in _MODULES:
        rows = [row for row in records if row['module'] == module]
        keys = {(row['value_lexeme'], row['scenario']) for row in rows}
        if not rows:
            explicitly_absent = any(type(node.get(module)) is dict and
                node[module].get('state', node[module].get('status')) == 'not_declared' for _, node in nodes) or (
                    evidence.get('method_and_stage_facts', {}).get(module + '_state') == 'not_declared_not_zero')
            factors[module] = {'status': 'not_declared' if explicitly_absent else 'unavailable',
                'reason': ('SOURCE_NATIVE_MODULE_NOT_DECLARED:' if explicitly_absent else
                    'QUALIFIED_SOURCE_NATIVE_MODULE_LITERAL_NOT_BOUND:') + module}
            continue
        if len(keys) != 1:
            factors[module] = {'status': 'unavailable', 'reason': 'SOURCE_MODULE_SCENARIO_SELECTION_REQUIRED:' + module,
                              'source_pointers': [row['source_pointer'] for row in rows]}
            continue
        units = {row['unit'] for row in rows if 'unit' in row} or selected_units
        amounts = {row['amount'] for row in rows if 'amount' in row} or selected_amounts
        labels = {text for row in rows for text in _strings(row.get('method_labels', []))} or (root_labels if all_tuples == {selected_tuple} else set())
        total = any('GWP-total' in text or 'warming potential total' in text.lower() or
                    'erwärmungspotenzial total' in text.lower() for text in labels)
        declared_impact_units=[*shared_method_units,*[item for row in rows for item in row.get('impact_unit_declarations',[])]]
        incompatible_units=sorted({tuple(item) for item in declared_impact_units if not _kg_co2eq(item[1])})
        allowed={'m3'} if native_reference_units is None else set(native_reference_units)
        need_units=bool(units) and units.issubset(allowed)
        try:
            valid_amounts=(native_reference_units is None or
                len(amounts)==1 and all(Decimal(x).is_finite() and Decimal(x)>0 for x in amounts))
        except (InvalidOperation,ValueError,TypeError):
            valid_amounts=False
        reason = ('SOURCE_NATIVE_REFERENCE_UNIT_OR_AMOUNT_NOT_UNIQUE' if len(units) != 1 or len(amounts) != 1 else
            ('SOURCE_FACTOR_UNSUPPORTED_BY_SELECTED_NATIVE_VOLUME_ROUTE' if native_reference_units is None else
             'SOURCE_FACTOR_UNSUPPORTED_BY_SELECTED_COMPONENT_NATIVE_QUANTITY_ROUTE') if not need_units else
            'SOURCE_DECLARED_REFERENCE_AMOUNT_NOT_ONE' if native_reference_units is None and {Decimal(x) for x in amounts} != {Decimal(1)} else
            'SOURCE_POSITIVE_NATIVE_REFERENCE_AMOUNT_REQUIRED' if not valid_amounts else
            'SOURCE_INDICATOR_NOT_GWP_TOTAL_OR_NOT_DECLARED' if not total else
            'SOURCE_IMPACT_NUMERATOR_UNIT_UNSUPPORTED' if incompatible_units else None)
        value = Decimal(rows[0]['value_lexeme'])
        if not value.is_finite():
            raise ValueError('FINITE_SOURCE_NATIVE_FACTOR_REQUIRED')
        factors[module] = {'status': 'available' if reason is None else 'unavailable', 'reason': reason,
            'value_lexeme': rows[0]['value_lexeme'], 'source_pointers': [row['source_pointer'] for row in rows],
            'source_native_units': sorted(units), 'source_reference_amounts': sorted(amounts),
            'source_indicator_labels': sorted(labels), 'source_scenario': rows[0]['scenario'],
            'source_method_records': [{key: deepcopy(row[key]) for key in
                ('method', 'declared_method_attributes', 'method_labels') if key in row} for row in rows],
            **({'source_impact_unit_conflicts':[{'source_pointer':p,'declared_unit':u} for p,u in incompatible_units]}
                if incompatible_units else {})}
    return {'status': 'projected_source_facts', 'dataset_uuid': selected_tuple[0], 'dataset_version': selected_tuple[1],
        'selection_pointers': selection_pointers, 'factors': factors,
        'source_applicability_facts': {key: deepcopy(evidence[key]) for key in
            ('current_MAS_numeric_qualification', 'model_conditions_verified_for_Source', 'actual_Source_density',
             'actual_Source_lambda', 'reference_model_scope', 'selected_product_reference_modules',
             'actual_Owner_source_ENV_disposition', 'whole_installed_wall_ENV_qualification') if key in evidence},
        **({'source_profile_mapping_scope_limits':deepcopy(mapping.get('source_specific_scope_limit', [])),
            'selection_basis':'unique_declared_profile_mapping_not_actual_project_binding'} if declared_mapping else {}),
        'source_method_dependency': deepcopy(evidence.get('method_dependency')),
        'scientific_permission_created': False, 'actual_quantity_prebinding_required_from_COL': False}


def _source_uuid(value):
    from uuid import UUID
    if type(value) is not str:return False
    try:return str(UUID(value))==value.lower()
    except ValueError:return False


def _legacy_datasets(physical):
    """Read exact declared legacy tuples; never infer a version from a release."""
    rows=[]
    original=physical.get('original_reviewed_physical_declaration')
    current=original.get('current_ENV_source') if type(original) is dict else None
    if type(current) is dict:
        rows.extend(dict(dataset_uuid=u,dataset_version=v,
            relative_profile_field_pointers=['/physical_profile/original_reviewed_physical_declaration/current_ENV_source'])
            for u,v in sorted(_tuples(current)) if _source_uuid(u))
    for i,row in enumerate(physical.get('reviewed_basic_information',[])):
        if row.get('label')!='ÖKOBAUDAT UUID' or not _source_uuid(row.get('value')):continue
        version=re.fullmatch(r'(?:Latest checked record version|Record version)\s*:?[ ]*([0-9]+(?:\.[0-9]+)+)',str(row.get('scope_note','')).strip())
        rows.append(dict(dataset_uuid=row['value'],dataset_version=version[1] if version else None,
            relative_profile_field_pointers=['/physical_profile/reviewed_basic_information/'+str(i)]))
    # A partial duplicate is not a competing tuple; complete declarations stay exact.
    return [row for row in rows if row['dataset_version'] is not None or not any(
        other['dataset_uuid']==row['dataset_uuid'] and other['dataset_version'] is not None for other in rows)]
