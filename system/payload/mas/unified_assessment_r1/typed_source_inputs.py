"""Pure typed source readers shared by intake diagnostics and runtime preparation.

No model quantities, scenario choices or scientific grants are created here.
Explicit fixed-recipe source conversions retain their original number lexemes.
"""
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import re
from uuid import UUID

ENV_SCHEMA = 'mas-environment-source/1.0'
REPORT_SCHEMA = 'mas-source-input-capabilities/1.0'
TERMINAL_SOURCE_LIMITED_SCHEMA = 'mas-terminal-source-routes/1.1'
MODULES = ('A1-A3', 'C3', 'C4', 'D')
ABSENT = {'unknown', 'missing', 'not_declared', 'not_applicable', 'excluded'}
UNIT_ALIASES = {'m³': 'm3', 'm²': 'm2', 'qm': 'm2', 'm2_glazing': 'm2', 'm3': 'm3', 'm2': 'm2', 'kg': 'kg', 't': 't'}


def _direct_dataset(value):
    return type(value) is dict and all(key in value for key in ('dataset_uuid', 'dataset_version', 'modules'))


def _labels(value, path):
    if value is None:
        return []
    need(type(value) is list, 'ENV_METHOD_LABELS_ARRAY_REQUIRED:' + path)
    labels = []
    for item in value:
        text = item.get('text') if type(item) is dict else item
        need(type(text) is str, 'ENV_METHOD_LABEL_TEXT_REQUIRED:' + path)
        labels.append(text)
    return labels


def _quantity_scope(node):
    return 'window_glazing' if any(node.get(key) == 'm2_glazing' for key in
        ('native_reference_unit', 'native_unit', 'native_input_unit', 'factor_native_input_unit')) else None


def need(ok, code):
    if not ok:
        raise ValueError(code)


def version(value):
    need(type(value) is str and bool(value.strip()), 'NONEMPTY_EXACT_VERSION_STRING_REQUIRED')
    return value


def numeric(value):
    need(type(value) in (str, int, float), 'SOURCE_FINITE_NUMBER_REQUIRED')
    try:
        number = Decimal(str(value))
    except InvalidOperation as error:
        raise ValueError('SOURCE_FINITE_NUMBER_REQUIRED') from error
    need(number.is_finite(), 'SOURCE_FINITE_NUMBER_REQUIRED')
    return str(value)


def _declared(node, keys, *, unit=False):
    values = [node[key] for key in keys if node.get(key) is not None]
    if not values:
        return None
    normalized = [UNIT_ALIASES.get(x, x) if unit else numeric(x) for x in values]
    equivalent = len(set(normalized if unit else [Decimal(x) for x in normalized])) == 1
    need(equivalent, 'SOURCE_DECLARATIONS_CONFLICT:' + ','.join(keys))
    return normalized[0]


def _module(module, node, path):
    need(type(node) is dict, 'TYPED_MODULE_OBJECT_REQUIRED:' + path)
    need(node.get('module', module) == module, 'TYPED_MODULE_ID_CONFLICT:' + path)
    state = node.get('state', node.get('status', 'unknown'))
    rows = []
    for key in ('values', 'alternatives', 'scenario_alternatives'):
        if key in node:
            need(type(node[key]) is list, 'TYPED_MODULE_VALUES_ARRAY_REQUIRED:' + path + '/' + key)
            rows.extend((path + '/' + key + '/' + str(i), row, key) for i, row in enumerate(node[key]))
    if node.get('value_literal') is not None:
        rows.append((path, node, None))
    values = []
    for pointer, row, layout in rows:
        need(type(row) is dict and row.get('module', module) == module,
             'TYPED_MODULE_VALUE_OBJECT_REQUIRED:' + pointer)
        literal = row.get('value_literal')
        if literal is None:
            continue
        scenario = row.get('scenario', row.get('scenario_identifier')) or None
        if layout == 'scenario_alternatives':
            label = row.get('scenario_label')
            if label is not None:
                need(type(label) is str and bool(label.strip()), 'TYPED_SCENARIO_LABEL_REQUIRED:' + pointer)
                need(scenario is None or scenario == label, 'SOURCE_SCENARIO_DECLARATIONS_CONFLICT:' + pointer)
                scenario = label
            need(type(scenario) is str and bool(scenario.strip()), 'TYPED_SCENARIO_LABEL_REQUIRED:' + pointer)
        need(scenario is None or type(scenario) is str, 'TYPED_SCENARIO_LABEL_REQUIRED:' + pointer)
        values.append({'value_lexeme': numeric(literal), 'scenario': scenario, 'source_pointer': pointer + '/value_literal'})
    need(not (state in ABSENT and values), 'SOURCE_ABSENT_STATE_WITH_NUMERIC_VALUE:' + path)
    return {'state': state, 'values': values, 'source_pointer': path,
            'native_unit': _declared(node, ('native_reference_unit', 'native_input_unit', 'factor_native_input_unit'), unit=True),
            'quantity_scope': _quantity_scope(node),
            'indicator_unit': node.get('indicator_unit'),
            'declared_scenario': node.get('selected_reference_scenario'),
            'source_declaration': deepcopy(node)}


def _method(source, path):
    """Preserve explicit same-dataset method aliases; never infer comparability."""
    declarations = [(source, ('method_uuid', 'method_version', 'method_labels'))]
    for key, fields in (('original_method_declaration', ('uuid', 'declared_version', 'labels')),
                        ('method', ('UUID', 'native_version', 'labels'))):
        if key in source:
            need(type(source[key]) is dict, 'ENV_METHOD_OBJECT_REQUIRED:' + path + '/' + key)
            declarations.append((source[key], fields))
    result = {'indicator': source.get('indicator')}
    for index, target in enumerate(('method_uuid', 'method_version')):
        values = [node[fields[index]] for node, fields in declarations if node.get(fields[index]) is not None]
        need(all(type(value) is str and value.strip() for value in values), 'ENV_METHOD_LABEL_REQUIRED:' + path)
        need(len(set(values)) <= 1, 'ENV_METHOD_DECLARATIONS_CONFLICT:' + path + '/' + target)
        result[target] = values[0] if values else None
    result['method_labels'] = list(dict.fromkeys(label for node, fields in declarations
        for label in _labels(node.get(fields[2]), path)))
    return result


def source_scope_disclosure(value):
    """Validate explicit source limits; these are not project admission predicates."""
    schemas = ('mas-environment-source-scope/1.0', 'mas-source-scope/1.0')
    if not isinstance(value, dict) or value.get('schema_version') not in schemas:
        need(not isinstance(value, dict) or not str(value.get('schema_version', '')).startswith(
            ('mas-environment-source-scope/', 'mas-source-scope/')), 'UNSUPPORTED_ENV_SOURCE_SCOPE_SCHEMA')
        return deepcopy(value)
    expected = {'schema_version', 'semantic_effect', 'facts'}
    if value['schema_version'] == 'mas-source-scope/1.0':
        expected.add('affected_claims')
        claims = value.get('affected_claims')
        need(type(claims) is list and claims and all(type(c) is str for c in claims) and len(set(claims)) == len(claims)
             and all(c in ('environment', 'initial_installation', 'service_life') for c in claims),
             'ENV_SOURCE_SCOPE_CLAIMS_REQUIRED')
    need(set(value) == expected
         and value['semantic_effect'] == 'source_disclosure_only', 'ENV_SOURCE_SCOPE_EFFECT_REQUIRED')
    facts = value['facts']
    need(type(facts) is list and bool(facts), 'ENV_SOURCE_SCOPE_FACTS_REQUIRED')
    seen = set()
    for fact in facts:
        need(type(fact) is dict and {'subject', 'property'} <= set(fact)
             and set(fact) <= {'subject', 'property', 'state', 'value', 'unit', 'affected_claims'}
             and ('state' in fact or 'value' in fact), 'ENV_SOURCE_SCOPE_FACT_REQUIRED')
        if 'affected_claims' in fact:
            local = fact['affected_claims']
            parent = value.get('affected_claims', ['environment'])
            need(type(local) is list and local and all(type(c) is str for c in local)
                 and len(set(local)) == len(local) and set(local) <= set(parent),
                 'ENV_SOURCE_SCOPE_FACT_CLAIMS_REQUIRED')
        for key in ('subject', 'property', 'state'):
            if key in fact:
                need(type(fact[key]) is str and re.fullmatch(r'[a-z][a-z0-9_]*', fact[key]) is not None,
                     'ENV_SOURCE_SCOPE_ENGLISH_CODE_REQUIRED')
        if 'value' in fact:
            item = fact['value']
            need(item is None or type(item) in (str, bool, int, float), 'ENV_SOURCE_SCOPE_SCALAR_REQUIRED')
            if type(item) in (int, float):
                need(Decimal(str(item)).is_finite(), 'ENV_SOURCE_SCOPE_FINITE_VALUE_REQUIRED')
        need(fact.get('unit') is None or type(fact['unit']) is str and bool(fact['unit'].strip()),
             'ENV_SOURCE_SCOPE_UNIT_REQUIRED')
        identity = (fact['subject'], fact['property'], tuple(sorted(fact.get('affected_claims', value.get('affected_claims', ['environment'])))))
        need(identity not in seen, 'ENV_SOURCE_SCOPE_DUPLICATE_FACT'); seen.add(identity)
    return deepcopy(value)


def typed_terminal_offer(evidence):
    """An explicit source offer preserves the old choice identity, never adoption."""
    if 'source_terminal_offer' not in evidence:
        return None
    offer = evidence['source_terminal_offer']
    need(type(offer) is dict and offer.get('schema_version') == 'mas-source-terminal-offer/1.0',
         'ENV_SOURCE_TERMINAL_OFFER_SCHEMA_REQUIRED')
    required = {'schema_version', 'kind', 'scenario', 'selected_C_modules',
                'process_relationship', 'application_conditions'}
    need(required <= set(offer) and set(offer) <= required | {'source_scenario_label', 'disclosure'},
         'ENV_SOURCE_TERMINAL_OFFER_FIELDS_REQUIRED')
    signatures = {
        'source_terminal_reference': ('declared_packaging_and_product_scope', ['C3', 'C4'], 'distinct'),
        'energy_recovery_reference': ('declared_energy_recovery', ['C3'], 'single'),
    }
    need(offer['kind'] in signatures and
         (offer['scenario'], offer['selected_C_modules'], offer['process_relationship']) == signatures[offer['kind']],
         'ENV_SOURCE_TERMINAL_OFFER_COVERAGE_CONFLICT')
    for key in ('application_conditions', 'disclosure'):
        if key in offer:
            need(type(offer[key]) is str and re.fullmatch(r'[a-z][a-z0-9_]*', offer[key]) is not None,
                 'ENV_SOURCE_TERMINAL_OFFER_CODE_REQUIRED')
    label = offer.get('source_scenario_label')
    need(label is None or type(label) is str and bool(label.strip()), 'ENV_SOURCE_TERMINAL_SCENARIO_REQUIRED')
    declared = declared_terminal_coverage(evidence)
    need(evidence.get('selected_C_modules') in (None, offer['selected_C_modules'])
         and declared.get('process_relationship') in (None, offer['process_relationship']),
         'ENV_SOURCE_TERMINAL_OFFER_DECLARATION_CONFLICT')
    return {key: deepcopy(item) for key, item in offer.items() if key != 'schema_version'}


def normalize_environment(evidence):
    """Recognize explicit layouts only; return None for the legacy import adapter."""
    if type(evidence) is not dict:
        return None
    typed_terminal_offer(evidence)
    source_scope_disclosure(evidence.get('applicability'))
    typed = evidence.get('schema_version') == ENV_SCHEMA
    if 'schema_version' in evidence and str(evidence['schema_version']).startswith('mas-environment-source/'):
        need(typed, 'UNSUPPORTED_ENV_SOURCE_SCHEMA')
    if typed:
        sources = evidence.get('datasets')
        need(type(sources) is list and bool(sources), 'ENV_DATASET_ARRAY_REQUIRED')
        paths = ['/datasets/' + str(i) for i in range(len(sources))]
    elif type(evidence.get('component_references')) is list:
        sources = evidence['component_references']
        if not sources or not all(_direct_dataset(source) for source in sources):
            return None  # Retain the existing adapter for historical nested contributions.
        paths = ['/component_references/' + str(i) for i in range(len(sources))]
    elif _direct_dataset(evidence):
        sources, paths = [evidence], ['']
    else:
        return None
    datasets = []
    for source, path in zip(sources, paths):
        need(type(source) is dict, 'ENV_DATASET_OBJECT_REQUIRED:' + path)
        identifier = source.get('dataset_uuid')
        try:
            need(type(identifier) is str, 'ENV_UUID_REQUIRED:' + path)
            UUID(identifier)
        except (ValueError, AttributeError) as error:
            raise ValueError('ENV_UUID_REQUIRED:' + path) from error
        dataset_version = version(source.get('dataset_version'))
        unit = _declared(source, ('native_reference_unit', 'native_unit'), unit=True)
        amount = _declared(source, ('native_reference_amount_literal', 'native_reference_amount', 'native_reference_quantity'))
        if amount is not None:
            need(Decimal(amount) > 0, 'POSITIVE_ENV_REFERENCE_AMOUNT_REQUIRED:' + path)
        modules = source.get('modules')
        need(type(modules) is dict, 'ENV_MODULE_MAP_REQUIRED:' + path)
        method = _method(source, path)
        datasets.append({'dataset_uuid': identifier, 'dataset_version': dataset_version,
            'native_reference_unit': unit, 'native_reference_amount_literal': amount,
            'quantity_scope': _quantity_scope(source),
            'method': method, 'component_role': source.get('component_role'),
            'contribution_quantity': deepcopy(source.get('contribution_quantity')),
            'source_pointer': path, 'source_scope': source_scope_disclosure(source.get('applicability')),
            'modules': {key: _module(key, modules[key], path + '/modules/' + key) for key in MODULES if key in modules}})
    return {'schema_version': ENV_SCHEMA, 'datasets': datasets,
            'terminal_declaration': deepcopy(evidence.get('terminal_declaration')),
            'source_applicability': source_scope_disclosure(evidence.get('applicability')),
            'source_declaration': deepcopy(evidence), 'scientific_permission_created': False}


def dataset_inventory(evidence):
    """Identity-only index: no recursive prose walk or scientific module import."""
    if type(evidence) is not dict:return None
    if evidence.get('schema_version') == ENV_SCHEMA:
        entries=evidence.get('datasets', []);prefix='/datasets/'
    elif type(evidence.get('component_references')) is list:
        entries=evidence['component_references'];prefix='/component_references/'
        if not entries or not all(_direct_dataset(entry) for entry in entries):return None
    elif _direct_dataset(evidence):
        entries=[evidence];prefix=None
    else:return None
    result=[]
    for index,entry in enumerate(entries):
        identifier=entry.get('dataset_uuid');selected_version=entry.get('dataset_version')
        try:UUID(identifier)
        except (ValueError,TypeError,AttributeError):continue
        need(selected_version is None or type(selected_version) is str,'ENV_DATASET_VERSION_STRING_REQUIRED')
        unit=entry.get('native_reference_unit',entry.get('native_unit'))
        result.append({'dataset_uuid':identifier,'dataset_version':selected_version,
                       'units':[unit] if type(unit) is str else [],'pointer':prefix+str(index) if prefix else ''})
    return result


def _source_factors(source, native_reference_units):
    factors = {}
    allowed = {'m3'} if native_reference_units is None else set(native_reference_units)
    method = source['method']
    labels = method.get('method_labels') or []
    total = method.get('indicator') == 'GWP-total' or any('GWP-total' in text or 'warming potential total' in text.lower()
        or 'erwärmungspotenzial total' in text.lower() for text in labels)
    for module in MODULES:
        row = source['modules'].get(module)
        if row is None or not row['values']:
            state = row['state'] if row and row['state'] in ABSENT else 'unavailable'
            factors[module] = {'status': state, 'reason': 'SOURCE_NATIVE_MODULE_' + state.upper() + ':' + module}
            continue
        values = row['values']
        keys = {(Decimal(value['value_lexeme']), value['scenario']) for value in values}
        unit, amount = row['native_unit'] or source['native_reference_unit'], source['native_reference_amount_literal']
        need(not row['native_unit'] or not source['native_reference_unit'] or row['native_unit'] == source['native_reference_unit'],
             'SOURCE_MODULE_REFERENCE_UNIT_CONFLICT:' + module)
        output_unit = row.get('indicator_unit')
        normalized_unit = re.sub(r'[\s.\-\u2010\u2011]', '', str(output_unit).lower().replace('₂', '2'))
        if output_unit == 'kg CO_(2)-Äq.': normalized_unit = 'kgco2eq'
        reason = ('SOURCE_NATIVE_REFERENCE_UNIT_OR_AMOUNT_NOT_UNIQUE' if unit is None or amount is None else
            ('SOURCE_FACTOR_UNSUPPORTED_BY_SELECTED_NATIVE_VOLUME_ROUTE' if native_reference_units is None else
             'SOURCE_FACTOR_UNSUPPORTED_BY_SELECTED_COMPONENT_NATIVE_QUANTITY_ROUTE') if unit not in allowed else
            'SOURCE_DECLARED_REFERENCE_AMOUNT_NOT_ONE' if native_reference_units is None and Decimal(amount) != 1 else
            'SOURCE_INDICATOR_NOT_GWP_TOTAL_OR_NOT_DECLARED' if not total else
            'SOURCE_IMPACT_NUMERATOR_UNIT_UNSUPPORTED' if output_unit is not None and normalized_unit not in
                ('kgco2eq', 'kgco2e', 'kgco2equivalent', 'kgco2equivalents', 'kgco_(2)eq') else None)
        common = {'source_pointers': [value['source_pointer'] for value in values],
            'source_native_units': [unit] if unit else [], 'source_reference_amounts': [amount] if amount else [],
            'source_indicator_labels': labels, 'source_method_records': [{'method': deepcopy(method)}]}
        if len(keys) != 1:
            scenario_labels = [value['scenario'] for value in values]
            declaration_reason = ('SOURCE_MODULE_SCENARIO_LABELS_REQUIRED:' + module if any(not label for label in scenario_labels) else
                'SOURCE_MODULE_SCENARIO_DECLARATION_CONFLICT:' + module if len({label for _, label in keys}) != len(keys) else None)
            reason = reason or declaration_reason
            factors[module] = {**common, 'status': 'unavailable',
                'reason': reason or 'SOURCE_MODULE_SCENARIO_SELECTION_REQUIRED:' + module,
                'alternatives': deepcopy(values), 'source_inputs_complete': reason is None,
                'selection_required': reason is None}
        else:
            factors[module] = {**common, 'status': 'available' if reason is None else 'unavailable', 'reason': reason,
                'value_lexeme': values[0]['value_lexeme'], 'source_scenario': values[0]['scenario']}
        scope = row.get('quantity_scope') or source.get('quantity_scope')
        if scope:
            factors[module]['source_quantity_scope'] = scope
    paired = [module for module in ('C3', 'C4') if factors[module].get('selection_required') and
        source['modules'][module]['state'] == 'declared_paired_alternative_scenarios']
    if len(paired) == 2 and {row['scenario'] for row in factors['C3']['alternatives']} != {row['scenario'] for row in factors['C4']['alternatives']}:
        for module in paired:
            factors[module].update(reason='SOURCE_C_SCENARIO_LABEL_SETS_CONFLICT', source_inputs_complete=False, selection_required=False)
    return factors


def declared_terminal_coverage(evidence):
    """Project an explicit nonduplicated source scope, never a project selection."""
    declared=deepcopy(evidence.get('C_coverage') or {})
    if (declared.get('process_relationship') is None
            and declared.get('state')=='source_supported_nonduplicated_scope'
            and declared.get('overlap_or_alternative_scenarios_summed') is False
            and declared.get('selected_C_modules')==['C3','C4']
            and ('selected_C_modules' not in evidence or evidence['selected_C_modules']==['C3','C4'])):
        declared.update(process_relationship='distinct',
            normalization_basis='explicit_source_supported_nonduplicated_scope')
    return declared


def declared_terminal_routes(evidence):
    """Validate exact source routes without adopting any route for a project."""
    declaration = evidence.get('terminal_declaration')
    schema = declaration.get('schema_version') if isinstance(declaration, dict) else None
    if not str(schema).startswith('mas-terminal-source-routes/'):
        return []
    need(schema in ('mas-terminal-source-routes/1.0', TERMINAL_SOURCE_LIMITED_SCHEMA),
         'UNSUPPORTED_TERMINAL_ROUTE_SCHEMA')
    source_limited = schema == TERMINAL_SOURCE_LIMITED_SCHEMA
    normalized = normalize_environment(evidence)
    need(normalized is not None and len(normalized['datasets']) == 1,
         'TERMINAL_ROUTE_SINGLE_DATASET_REQUIRED')
    factors = _source_factors(normalized['datasets'][0], ('m3', 'm2', 'kg', 't'))
    routes = declaration.get('routes')
    need(type(routes) is list and bool(routes), 'TERMINAL_ROUTES_REQUIRED')
    result, seen = [], set()
    for route in routes:
        need(type(route) is dict, 'TERMINAL_ROUTE_OBJECT_REQUIRED')
        identifier = version(route.get('route_id'))
        need(identifier not in seen, 'TERMINAL_ROUTE_ID_CONFLICT'); seen.add(identifier)
        selected, relation = route.get('selected_C_modules'), route.get('process_relationship')
        need(selected in (['C3'], ['C4'], ['C3', 'C4']) and relation in ('single', 'distinct', 'mutually_exclusive')
             and (len(selected) == 2) == (relation == 'distinct'), 'TERMINAL_ROUTE_COVERAGE_CONFLICT')
        zeros = route.get('known_zero_modules', [])
        need(type(zeros) is list and len(set(zeros)) == len(zeros) and all(m in ('C3', 'C4') and m not in selected for m in zeros)
             and (source_limited or relation != 'single' or set(zeros) == {'C3', 'C4'} - set(selected)),
             'TERMINAL_ROUTE_EXPLICIT_ZERO_REQUIRED')
        limited = {}
        if source_limited:
            unselected = route.get('unselected_C_module_status')
            need(relation == 'single' and not zeros
                 and unselected == {m:'not_declared' for m in ('C3', 'C4') if m not in selected}
                 and all(factors[m].get('status') == state for m, state in unselected.items()),
                 'TERMINAL_ROUTE_EXPLICIT_UNREPORTED_MODULE_REQUIRED')
            limitation = route.get('coverage_limitation')
            need(type(limitation) is str and limitation.strip(), 'TERMINAL_ROUTE_COVERAGE_LIMITATION_REQUIRED')
            limited = {'unselected_C_module_status': deepcopy(unselected), 'disclosure': limitation}
        scenarios = route.get('module_scenarios')
        need(type(scenarios) is dict and set(selected + zeros) <= set(scenarios)
             and set(scenarios) <= set(selected + zeros + ['D']), 'TERMINAL_ROUTE_MODULE_SCOPES_REQUIRED')
        for module, scenario in scenarios.items():
            need(scenario is None or type(scenario) is str and bool(scenario.strip()), 'TERMINAL_ROUTE_SCENARIO_REQUIRED')
            factor = factors[module]
            if factor.get('alternatives') is not None:
                need(factor.get('source_inputs_complete') is True, 'TERMINAL_ROUTE_SOURCE_INPUT_INVALID:' + module)
                matches = [v for v in factor['alternatives'] if v['scenario'] == scenario]
                need(len(matches) == 1, 'TERMINAL_ROUTE_EXACT_SOURCE_SCENARIO_REQUIRED:' + module)
                value = matches[0]['value_lexeme']
            else:
                need(factor.get('status') == 'available' and factor.get('source_scenario') == scenario,
                     'TERMINAL_ROUTE_EXACT_SOURCE_SCENARIO_REQUIRED:' + module)
                value = factor['value_lexeme']
            need(module not in zeros or Decimal(value) == 0, 'TERMINAL_ROUTE_ZERO_CONFLICT:' + module)
        need(type(route.get('application_conditions')) is str and route['application_conditions'].strip(),
             'TERMINAL_ROUTE_APPLICATION_CONDITIONS_REQUIRED')
        refs = route.get('source_refs')
        need(type(refs) is list and refs and all(type(r) is dict and r for r in refs), 'TERMINAL_ROUTE_SOURCE_REFS_REQUIRED')
        need(route.get('D_separate') is True, 'TERMINAL_ROUTE_D_SEPARATE_REQUIRED')
        result.append({'kind':'declared_terminal_route', 'scenario':identifier,
            'selected_C_modules':deepcopy(selected), 'process_relationship':relation,
            'module_scenarios':deepcopy(scenarios), 'known_zero_modules':deepcopy(zeros),
            'application_conditions':route['application_conditions'], 'source_refs':deepcopy(refs),
            'D_separate':True, 'project_adopted':False, **limited})
    return result


def documentary_terminal_offer(evidence, *, legacy_reference=False):
    """Read supported legacy declarations; none of these selects a project route."""
    need(type(evidence) is dict,'TYPED_ENVIRONMENT_OBJECT_REQUIRED')
    if 'source_terminal_offer' in evidence:
        return typed_terminal_offer(evidence)
    modules=evidence.get('modules') or {}
    need(type(modules) is dict,'TYPED_MODULES_OBJECT_REQUIRED')
    c3=modules.get('C3') or {}; c4=modules.get('C4') or {}
    need(type(c3) is dict and type(c4) is dict,'TYPED_MODULE_OBJECT_REQUIRED')
    declared=declared_terminal_coverage(evidence)
    nonoverlap=(evidence.get('C_module_process_nonoverlap') ==
        'C3_packaging_and_C4_insulation_body_distinct_processes')
    packaging=(c3.get('process_scope'),c4.get('process_scope')) in (
        ('Conditional packaging treatment only; distinct from insulation-body landfill',
         'German-average insulation-body landfill only; distinct from packaging C3'),
        ('PE packaging/pre-disposal handling, distinct from product-body landfill',
         'German-average product-body landfill, distinct from packaging handling'),
        ('Conditional PE packaging treatment, distinct from product-body landfill',
         'German-average product-body landfill, distinct from packaging C3'))
    roof=(c3.get('process_boundary') == 'PE packaging treatment'
        and c4.get('process_boundary') == 'Mineral-wool body average landfill'
        and evidence.get('original_bounded_C_process_reference_modules') == ['C3','C4'])
    # Already saved legacy references retain exact bytes; new offers cannot infer packaging.
    if (legacy_reference and declared.get('normalization_basis') == 'explicit_source_supported_nonduplicated_scope') or nonoverlap or packaging or roof:
        if (evidence.get('selected_C_modules') not in (None,['C3','C4'])
                or declared.get('process_relationship') not in (None,'distinct')):return None
        return {'kind':'source_terminal_reference','scenario':'declared_packaging_and_product_scope',
            'selected_C_modules':['C3','C4'],'process_relationship':'distinct',
            'application_conditions':'Adopt the declared packaging treatment and product-body disposal reference once each for this compatible layer; this is not an observed project disposal route.'}
    incineration='incineration with C3 waste processing; C4 reported zero because the scenario does not include landfilling'
    original_scenario=incineration if c3.get('scenario')==c4.get('scenario')==incineration else None
    if (evidence.get('terminal_scope') == 'Energy recovery documentary scenario only; C4 zero is an original declaration only in that scenario, D separately.'
            or original_scenario is not None):
        return {'kind':'energy_recovery_reference','scenario':'declared_energy_recovery',
            'selected_C_modules':['C3'],'process_relationship':'single',
            'source_scenario_label':original_scenario,
            'application_conditions':evidence.get('applicability',evidence.get('product_scope')),
            'disclosure':'Energy-recovery reference only; original C4 zero and D remain separate. Method and product-family applicability gaps are not resolved by this choice.'}
    return None


def project_environment(evidence, *, native_reference_units=None):
    normalized = normalize_environment(evidence)
    if normalized is None:
        return None
    from .fixed_recipe_environment import project_fixed_recipe
    recipe = project_fixed_recipe(normalized, native_reference_units)
    if recipe is not None:
        return recipe
    if len(normalized['datasets']) != 1:
        return {'status': 'projected_source_facts', 'reason': 'MULTI_SOURCE_QUANTITIES_AND_COMMON_METHOD_REQUIRED',
                'contributions': normalized['datasets'], 'normalized_source': normalized, 'factors': {},
                'contribution_factors': [{'source_pointer': source['source_pointer'],
                    'dataset_uuid': source['dataset_uuid'], 'dataset_version': source['dataset_version'],
                    'factors': _source_factors(source, native_reference_units)} for source in normalized['datasets']],
                'scientific_permission_created': False, 'actual_quantity_prebinding_required_from_COL': False}
    source = normalized['datasets'][0]
    factors = _source_factors(source, native_reference_units)
    return {'status': 'projected_source_facts', 'dataset_uuid': source['dataset_uuid'], 'dataset_version': source['dataset_version'],
        'selection_pointers': [source['source_pointer'] + '/dataset_uuid', source['source_pointer'] + '/dataset_version'],
        'selection_basis': 'explicit_typed_dataset_reference_not_actual_project_binding',
        'factors': factors, 'normalized_source': normalized, 'source_applicability_facts': deepcopy(evidence),
        'source_method_dependency': deepcopy(evidence.get('method_dependency')),
        'scientific_permission_created': False, 'actual_quantity_prebinding_required_from_COL': False}


def reference_recipe_quote(cost):
    """Read the declared reference quote, never a project price or rate."""
    if 'reference_recipe_quote' not in cost:
        return None
    quote = cost['reference_recipe_quote']
    need(type(quote) is dict and quote.get('quote_kind') == 'fixed_reference_recipe_quote_from_already_extended_Source_rows'
        and quote.get('is_single_Source_Mittel') is False
        and quote.get('reference_rate_is_arithmetic_representation_not_single_Source_Mittel') is True,
        'SOURCE_REFERENCE_RECIPE_QUOTE_KIND_REQUIRED')
    need(quote.get('currency') == 'EUR' and quote.get('reference_base_native_unit') == 'm2'
        and Decimal(numeric(quote.get('reference_base_quantity_literal'))) == 1,
        'SOURCE_REFERENCE_RECIPE_QUOTE_REFERENCE_REQUIRED')
    need(quote.get('standard_NET_reference_quote_context_available') is True
        and quote.get('effective_net_tax_basis') == 'NET_standard_SIRADOS_database_context'
        and bool(quote.get('standard_NET_context_scope')), 'SOURCE_REFERENCE_RECIPE_QUOTE_NET_CONTEXT_REQUIRED')
    need(cost.get('amount_eur') is None, 'SOURCE_REFERENCE_RECIPE_QUOTE_SCALAR_RATE_CONFLICT')
    rows = quote.get('declared_component_rows')
    originals = cost.get('complete_original_component_rows')
    need(type(rows) is list and bool(rows) and type(originals) is list and len(rows) == len(originals)
        and all(type(row) is dict for row in rows + originals),
        'SOURCE_REFERENCE_RECIPE_QUOTE_ROWS_REQUIRED')
    mapped = [dict(Source=row.get('Source', row.get('SIRADOS')),
        reference_quantity=row.get('native_reference_quantity_decimal', row.get('reference_quantity_literal')),
        native_unit=row.get('native_unit', row.get('source_native_billing_unit')),
        already_extended_amount=row.get('already_extended_amount_decimal', row.get('already_extended_right_cost_literal')))
        for row in originals]
    need(rows == mapped, 'SOURCE_REFERENCE_RECIPE_QUOTE_ROWS_CONFLICT')
    total = Decimal(numeric(quote.get('reference_recipe_total_eur_literal')))
    need(sum(Decimal(numeric(row['already_extended_amount'])) for row in rows) == total
        and Decimal(numeric(quote.get('reference_rate_eur_per_reference_native_unit_literal'))) == total,
        'SOURCE_REFERENCE_RECIPE_QUOTE_TOTAL_CONFLICT')
    need(all(Decimal(numeric(row['reference_quantity'])) > 0 and type(row['native_unit']) is str and bool(row['native_unit'].strip())
        and type(row['Source']) is str and bool(row['Source']) for row in rows),
        'SOURCE_REFERENCE_RECIPE_QUOTE_ROW_REFERENCE_REQUIRED')
    return deepcopy(quote)


def material_capabilities(data, catalogue, *, material_identity=None):
    """Source-only diagnostics, independent of the project's future eligibility."""
    identity = data.get('material_identity', material_identity)
    need(material_identity is None or identity == material_identity, 'SOURCE_MATERIAL_IDENTITY_CONFLICT')
    need(type(identity) is dict and all(type(identity.get(key)) is str and bool(identity[key].strip())
        for key in ('authority_namespace_id', 'permanent_object_id', 'database_version')), 'EXACT_MATERIAL_IDENTITY_REQUIRED')
    slots = {row['slot_id'] for row in catalogue['material_slots']}
    profiles = [data['profile']] if 'profile' in data else data.get('technical_evidence', {}).get('profiles', [])
    uses = data.get('Uses', data.get('technical_evidence', {}).get('selected_Uses', []))
    findings, results = [], []
    for index, use in enumerate(uses):
        slot = use.get('canonical_slot_id', use.get('slot_id'))
        need(slot in slots, 'SOURCE_USE_SLOT_NOT_IN_SELECTED_CATALOGUE')
        ids = use.get('profile_ids', [use.get('source_profile_id')])
        for profile in profiles:
            if profile.get('source_profile_id') not in ids:
                continue
            base = '/profile' if 'profile' in data else '/technical_evidence/profiles/' + str(profiles.index(profile))
            env_key = 'ENV_candidate' if 'ENV_candidate' in profile else 'bounded_ENV'
            env = profile.get(env_key)
            from .canonical_source_env import native_environment_projection
            try:
                projection = native_environment_projection(env or {}, native_reference_units=('m3', 'm2', 'kg', 't'))
            except (ValueError, InvalidOperation) as error:
                projection = {'status': 'unavailable', 'reason': str(error)}
            factors = projection.get('factors', {})
            contributions = projection.get('contribution_factors', [])
            fact_sets = ([{'source_pointer': '', 'factors': factors}] if projection.get('fixed_recipe_projection_version')
                else contributions or [{'source_pointer': '', 'factors': factors}])
            gaps = []
            for source in fact_sets:
                for module, row in source['factors'].items():
                    if (module == 'D' or row.get('status') in ('available', 'not_applicable', 'excluded')
                            or str(row.get('reason', '')).startswith('FIXED_RECIPE_TERMINAL_MODULE_NOT_SELECTED:')):
                        continue
                    choice = row.get('selection_required') is True and row.get('source_inputs_complete') is True
                    if (not projection.get('fixed_recipe_projection_version') and not choice and not row.get('alternatives') and module in ('C3','C4')
                            and any(source['factors'].get(other,{}).get('status') == 'available' for other in ('C3','C4'))):
                        continue
                    gaps.append({'domain': 'ENV', 'field': base + '/' + env_key + source['source_pointer'] + ('/terminal_declaration'
                        if projection.get('fixed_recipe_projection_version') and module in ('C3','C4') else '/modules/' + module),
                        'source_pointer': source['source_pointer'],
                        'code': 'USE_MODULE_SCENARIO_SELECTION_REQUIRED:' + module if choice else row.get('reason', 'SOURCE_MODULE_NOT_AVAILABLE'),
                        'impact': module, 'input_scope': 'use_selection' if choice else 'source',
                        'remedy': 'Choose one declared applicable scenario for this Use and matching C coverage; do not add alternatives.' if choice else
                            'Declare the source value, native reference and scenario; do not add model quantities.'})
                    for gap in row.get('constituent_gaps', []):
                        gaps.append({'domain': 'ENV', 'field': base + '/' + env_key + gap['source_pointer'],
                            'source_pointer': source['source_pointer'], 'code': gap['reason_code'], 'impact': module,
                            'component_role': gap['component_role'], 'input_scope': 'source',
                            'remedy': 'Complete this exact constituent source declaration; do not substitute another product.'})
            if projection.get('reason'):
                gaps.append({'domain': 'ENV', 'field': base + '/' + env_key, 'code': projection['reason'],
                    'impact': 'GWP preparation', 'remedy': 'Provide explicit source contributions, reference quantities and method coverage.'})
            cost = profile.get('complete_installed_service') or {}
            quote = None
            quote_error = None
            try:
                quote = reference_recipe_quote(cost)
            except (ValueError, InvalidOperation) as error:
                quote_error = str(error)
            cost_present = cost.get('amount_eur') is not None and bool(cost.get('native_unit'))
            if cost_present:
                try:
                    numeric(cost['amount_eur'])
                except ValueError:
                    cost_present = False
            if quote_error:
                cost_present = False
                gaps.append({'domain': 'ECO', 'field': base + '/complete_installed_service/reference_recipe_quote',
                    'code': quote_error, 'impact': 'Initial installation', 'input_scope': 'source',
                    'remedy': 'Resolve the declared reference quote, original row, reference or NET context conflict; do not substitute a project rate.'})
            elif quote is not None:
                gaps.append({'domain': 'ECO', 'field': base + '/complete_installed_service/reference_recipe_quote',
                    'code': 'USE_REFERENCE_RECIPE_QUANTITY_APPLICABILITY_REQUIRED', 'impact': 'Initial installation',
                    'input_scope': 'use_recipe_quantities',
                    'remedy': 'Bind the exact compatible recipe, specification, native billing quantity, Origin and nonoverlap; count the whole quote once, with component rows retained as traces.'})
            elif not cost_present:
                gaps.append({'domain': 'ECO', 'field': base + '/complete_installed_service/amount_eur',
                    'code': 'SOURCE_INSTALLATION_PRICE_NOT_SINGLE_DECLARED_RATE', 'impact': 'Initial installation',
                    'remedy': 'Preserve declared component prices and quantity bases; do not substitute their reference sum for a project total.'})
            for item in gaps:
                item.setdefault('input_scope', 'source')
                item.update(material_identity=deepcopy(identity), canonical_slot_id=slot, use_id=use.get('use_id'))
            findings.extend(gaps)
            def usable(facts):
                return (facts.get('A1-A3', {}).get('status') == 'available'
                    and any(facts.get(module, {}).get('status') == 'available' or
                        facts.get(module, {}).get('selection_required') is True for module in ('C3','C4')))
            def source_state(source):
                relevant = [item for item in gaps if item['domain'] == 'ENV'
                    and item.get('source_pointer', '') == source['source_pointer']]
                if not usable(source['factors']) or any(item['input_scope'] == 'source' for item in relevant):
                    return 'source_inputs_required'
                return 'use_selection_required' if any(item['input_scope'] == 'use_selection' for item in relevant) else 'model_and_Use_inputs_required'
            states = [source_state(row) for row in fact_sets]
            source_ready = not projection.get('reason') and all(state != 'source_inputs_required' for state in states)
            choices_pending = 'use_selection_required' in states
            gwp_state = 'source_inputs_required' if not source_ready else 'use_selection_required' if choices_pending else 'model_and_Use_inputs_required'
            initial = {'state': 'source_inputs_required' if not cost_present else 'model_inputs_required'}
            if quote is not None:
                initial = {'state': 'reference_recipe_and_model_inputs_required', 'source_input_state': 'reference_recipe_quote_available',
                    'reference_recipe_quote': quote, 'actual_project_qualified': False}
            optimization_state = ('source_inputs_required' if not source_ready or not (cost_present or quote is not None) else
                'use_selection_required' if choices_pending else 'reference_recipe_and_model_inputs_required' if quote is not None else 'model_and_candidate_inputs_required')
            soc = profile.get('source_SOC')
            life = use.get('service_life')
            def declared(value):
                if not value:
                    return False
                if isinstance(value, dict):
                    if value.get('state', value.get('status')) in ('unknown','missing','not_declared','not_applicable','excluded'):
                        return False
                    if 'facts' in value:
                        return any(declared(fact) for fact in value['facts'])
                return True
            results.append({'canonical_slot_id': slot, 'use_id': use.get('use_id'), 'source_profile_id': profile['source_profile_id'],
                'GWP': {'state': gwp_state,
                    'modules': {module: row.get('status') for module, row in factors.items()},
                    'optional_modules': ['D'],
                    'terminal_coverage_check': 'selected_C_coverage_and_applicability_required',
                    'scenario_choices': [{'source_pointer': row['source_pointer'], 'module': module,
                        'alternatives': deepcopy(fact['alternatives'])} for row in fact_sets for module, fact in row['factors'].items()
                        if module in ('C3', 'C4') and fact.get('selection_required') is True],
                    'contributions': len(projection.get('contributions', [])),
                    'contribution_inputs': [{'dataset_uuid': row['dataset_uuid'], 'dataset_version': row['dataset_version'],
                        'source_pointer': row['source_pointer'], 'state': source_state(row),
                        'modules': {key: value['status'] for key,value in row['factors'].items()}}
                        for row in contributions]},
                'initial_installation': initial,
                'other_LCC': {'state': 'service_and_event_inputs_required'},
                'SOC': {'state': 'source_facts_present' if declared(soc) else 'not_declared'},
                'optimization': {'state': optimization_state},
                'lifetime': {'state': 'source_declared' if declared(life) else 'not_declared'}})
    return {'schema_version': REPORT_SCHEMA, 'material_identity': deepcopy(identity),
        'identified': True, 'classified': bool(results), 'uses': results, 'findings': findings,
        'project_computed': False, 'scientific_permission_created': False}
