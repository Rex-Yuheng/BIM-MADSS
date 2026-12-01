"""Source-only fixed RC recipe projection; events and project quantities stay in MAS.

An explicit recipe declares its reference output and constituent quantities.
Area recipes use full concrete volume without subtracting reinforcement.
"""
from copy import deepcopy
from decimal import Decimal, localcontext

SCHEMA = 'mas-fixed-recipe-env/1.0'
ROLES = ('concrete_matrix', 'steel_bar', 'steel_mesh')
ROLE_ALIASES = {'reinforcement_bar': 'steel_bar', 'reinforcement_mesh': 'steel_mesh'}
MODULES = ('A1-A3', 'C3', 'C4', 'D')


def constituent_role(value):
    """Resolve explicit typed role vocabulary; retain original source declarations."""
    return ROLE_ALIASES.get(value, value) if isinstance(value, str) else None


def _need(condition, reason):
    if not condition:
        raise ValueError('FIXED_RECIPE_' + reason)


def _text(value):
    return type(value) is str and bool(value.strip())


def _quantity(row, *, positive=False):
    from .typed_source_inputs import numeric, UNIT_ALIASES
    _need(type(row) is dict and type(row.get('source_ref')) is dict and bool(row['source_ref']),
          'QUANTITY_SOURCE_REFERENCE_REQUIRED')
    value = Decimal(numeric(row.get('value_literal')))
    _need(value > 0 if positive else value >= 0, 'QUANTITY_NOT_POSITIVE' if positive else 'NEGATIVE_QUANTITY')
    return value, UNIT_ALIASES.get(row.get('unit'), row.get('unit'))


def _in_unit(value, unit, target):
    if unit == target:
        return value
    if (unit, target) == ('t', 'kg'):
        return value * 1000
    if (unit, target) == ('kg', 't'):
        return value / 1000
    raise ValueError('FIXED_RECIPE_QUANTITY_UNIT_BRIDGE_REQUIRED:' + str(unit) + ':' + str(target))


def _terminal(declaration, sources):
    _need(type(declaration) is dict and declaration.get('scope') == 'whole_fixed_recipe'
          and declaration.get('event_owner') == 'MAS_shared_replacement_schedule'
          and declaration.get('additional_constituent_terminal_events') is False
          and type(declaration.get('source_ref')) is dict and bool(declaration['source_ref']),
          'WHOLE_TERMINAL_DECLARATION_REQUIRED')
    selected = declaration.get('selected_C_modules')
    _need(selected in (['C3'], ['C4'], ['C3', 'C4']), 'TERMINAL_MODULE_SELECTION_REQUIRED')
    _need(declaration.get('process_relationship') == ('distinct' if len(selected) == 2 else 'single'),
          'TERMINAL_PROCESS_RELATION_REQUIRED')
    boundaries = declaration.get('contributions')
    _need(type(boundaries) is list and len(boundaries) == len(ROLES), 'TERMINAL_CONSTITUENT_COVERAGE_REQUIRED')
    seen, activities = set(), set()
    by_role = {constituent_role(source['component_role']): source for source in sources}
    for row in boundaries:
        _need(type(row) is dict, 'TERMINAL_CONSTITUENT_OBJECT_REQUIRED')
        role = constituent_role(row.get('component_role'))
        _need(role in by_role and role not in seen, 'TERMINAL_CONSTITUENT_DUPLICATE_OR_UNKNOWN')
        seen.add(role)
        source = by_role[role]
        _need(all(row.get(key) == source[key] for key in ('dataset_uuid', 'dataset_version')),
              'TERMINAL_DATASET_IDENTITY_CONFLICT')
        scopes = row.get('modules')
        _need(type(scopes) is dict and set(scopes) == set(selected), 'TERMINAL_STAGE_COVERAGE_REQUIRED')
        for module, boundary in scopes.items():
            _need(type(boundary) is dict, 'TERMINAL_ACTIVITY_OBJECT_REQUIRED')
            tokens = boundary.get('included_activity_ids')
            _need(type(tokens) is list and bool(tokens) and all(_text(token) for token in tokens)
                  and type(boundary.get('source_ref')) is dict and bool(boundary['source_ref'])
                  and _text(boundary.get('handover')),
                  'TERMINAL_ACTIVITY_AND_HANDOVER_REQUIRED:' + role + ':' + module)
            # IDs identify physical activities, not price lines or dataset UUIDs.
            _need(len(tokens) == len(set(tokens)) and not activities.intersection(tokens),
                  'TERMINAL_ACTIVITY_DOUBLE_COUNT')
            activities.update(tokens)
            values = source['modules'].get(module, {}).get('values', [])
            _need('source_scenario' in boundary and all(value['scenario'] == boundary['source_scenario'] for value in values),
                  'TERMINAL_SOURCE_SCENARIO_CONFLICT:' + role + ':' + module)
    return deepcopy(declaration)


def project_fixed_recipe(normalized, native_reference_units, *, bounded_context=None):
    """Return None for non-recipe sources; never guess a recipe from names or IDs."""
    declaration = normalized['source_declaration'].get('fixed_recipe')
    if declaration is None:
        return None
    from .typed_source_inputs import _source_factors
    sources = normalized['datasets']
    facts = [{'source_pointer': source['source_pointer'],
              'dataset_uuid': source['dataset_uuid'], 'dataset_version': source['dataset_version'],
              'factors': _source_factors(source, ('m3', 'm2', 'kg', 't'))} for source in sources]
    result = {'status': 'projected_source_facts', 'normalized_source': normalized,
              'contributions': sources, 'contribution_factors': facts, 'factors': {},
              'scientific_permission_created': False, 'actual_quantity_prebinding_required_from_COL': False,
              'fixed_recipe_projection_version': SCHEMA}
    try:
        _need(type(declaration) is dict and declaration.get('schema_version') == SCHEMA,
              'ENV_SCHEMA_UNSUPPORTED')
        _need(_text(declaration.get('recipe_id')) and _text(declaration.get('recipe_version')),
              'EXACT_RECIPE_IDENTITY_REQUIRED')
        _need(len(sources) == 3 and all(_text(source['component_role']) for source in sources)
              and {constituent_role(source['component_role']) for source in sources} == set(ROLES),
              'THREE_DISTINCT_CONSTITUENT_ROLES_REQUIRED')
        methods = [(source['method'].get('method_uuid'), source['method'].get('method_version')) for source in sources]
        if bounded_context is None:
            _need(all(all(_text(value) for value in method) for method in methods) and len(set(methods)) == 1,
                  'COMMON_EXACT_METHOD_REQUIRED')
            from uuid import UUID
            try:
                UUID(methods[0][0])
            except ValueError:
                raise ValueError('FIXED_RECIPE_METHOD_UUID_INVALID') from None
        else:
            from .canonical_env_evaluator import digest
            _need(bounded_context.get('normalized_source_sha256') == digest(normalized)
                  and bounded_context.get('source_refs') and bounded_context.get('project_selection_ref')
                  and bounded_context.get('common_method_proven') is False
                  and bounded_context.get('classification') == 'bounded_early_design_recipe',
                  'EXACT_SELECTED_BOUNDED_METHOD_CONTEXT_REQUIRED')
        output = declaration.get('reference_output')
        output_quantity, output_unit = _quantity(output, positive=True)
        if output_unit == 'm2':
            _need(output.get('quantity_basis') == 'effective_area_times_declared_thickness_no_rebar_deduction',
                  'AREA_RECIPE_NO_DEDUCTION_BASIS_REQUIRED')
            thickness, thickness_unit = _quantity(declaration.get('registered_thickness'), positive=True)
            _need(thickness_unit == 'm', 'AREA_RECIPE_REGISTERED_THICKNESS_UNIT_REQUIRED')
            concrete_volume = output_quantity * thickness
        else:
            _need(output_unit == 'm3' and output.get('quantity_basis') == 'native_whole_member_volume',
                  'NATIVE_MEMBER_VOLUME_BRIDGE_REQUIRED')
            concrete_volume, concrete_unit = _quantity(declaration.get('concrete_volume'), positive=True)
            _need(concrete_unit == 'm3' and concrete_volume <= output_quantity
                  and declaration['concrete_volume'].get('quantity_basis') == 'net_concrete_volume',
                  'NET_CONCRETE_VOLUME_BRIDGE_REQUIRED')
        _need(output_unit in (('m3',) if native_reference_units is None else native_reference_units),
              'NATIVE_MEMBER_REFERENCE_ROUTE_UNSUPPORTED')
        quantities, identities = [], {}
        for source in sources:
            value, unit = _quantity(source['contribution_quantity'])
            native_unit = source['native_reference_unit']
            _need(native_unit in ('m3',) if source['component_role'] == 'concrete_matrix' else native_unit in ('kg', 't'),
                  'CONSTITUENT_NATIVE_UNIT_REQUIRED:' + source['component_role'])
            value = _in_unit(value, unit, native_unit)
            if source['component_role'] == 'concrete_matrix':
                _need(value == concrete_volume, 'CONCRETE_RECIPE_QUANTITY_CONFLICT')
            quantities.append(value)
            identity = (source['dataset_uuid'], source['dataset_version'])
            scientific = {key: source[key] for key in ('native_reference_unit', 'native_reference_amount_literal', 'method')}
            scientific['modules'] = {key: row['source_declaration'] for key, row in source['modules'].items()}
            _need(identity not in identities or identities[identity] == scientific, 'DATASET_CONTENT_CONFLICT')
            identities[identity] = scientific
    except (ValueError, TypeError) as error:
        result['reason'] = str(error)
        return result

    terminal, terminal_gap = None, None
    try:
        terminal = _terminal(normalized.get('terminal_declaration'), sources)
    except (ValueError, TypeError, AttributeError) as error:
        terminal_gap = str(error)
    marker = {'schema_version': SCHEMA, 'recipe': deepcopy(declaration),
              'terminal_declaration': terminal, 'terminal_gap': terminal_gap,
              'source_datasets': [{key: source[key] for key in ('dataset_uuid', 'dataset_version', 'component_role')}
                                  for source in sources]}
    if bounded_context is not None:
        marker['bounded_method_context'] = deepcopy(bounded_context)
    for module in MODULES:
        rows = [fact['factors'][module] for fact in facts]
        gaps = [{'component_role': source['component_role'],
                 'source_pointer': source['source_pointer'] + '/modules/' + module,
                 'reason_code': row.get('reason', 'SOURCE_MODULE_UNAVAILABLE')}
                for source, row in zip(sources, rows) if row['status'] != 'available']
        traces = []
        with localcontext() as ctx:
            ctx.prec = 40
            for source, quantity, row in zip(sources, quantities, rows):
                if row['status'] != 'available':
                    continue
                reference = Decimal(row['source_reference_amounts'][0])
                amount = Decimal(row['value_lexeme']) * quantity / reference
                traces.append({'component_role': source['component_role'],
                               'dataset_uuid': source['dataset_uuid'], 'dataset_version': source['dataset_version'],
                               'quantity': deepcopy(source['contribution_quantity']),
                               'native_quantity_literal': str(quantity), 'source_factor': deepcopy(row),
                               'recipe_stage_amount_lexeme': str(amount)})
            total = sum((Decimal(row['recipe_stage_amount_lexeme']) for row in traces), Decimal(0))
            factor = {'status': 'unavailable' if gaps else 'available',
                      'reason': ('FIXED_RECIPE_CONSTITUENT_MODULE_GAP:' + module) if gaps else None,
                      'constituent_gaps': gaps,
                      'source_native_units': [output_unit], 'source_reference_amounts': ['1'],
                      'source_pointers': [path for row in rows for path in row.get('source_pointers', [])],
                      'source_method_records': [{'method': deepcopy(source['method'])} for source in sources],
                      'source_contributions': traces, 'fixed_recipe': deepcopy(marker),
                      'known_recipe_stage_subtotal_lexeme': str(total), 'complete_stage': not gaps}
            if not gaps:
                factor.update(value_lexeme=str(total / output_quantity))
                if output_unit == 'm3':
                    factor.update(concrete_native_factor_lexeme=str(total / concrete_volume),
                                  concrete_to_member_volume_ratio_lexeme=str(concrete_volume / output_quantity))
        if module in ('C3', 'C4') and (terminal_gap or module not in terminal['selected_C_modules']):
            factor.update(status='unavailable', reason=terminal_gap or 'FIXED_RECIPE_TERMINAL_MODULE_NOT_SELECTED:' + module)
            factor.pop('value_lexeme', None)
        result['factors'][module] = factor
    # Incomplete required terminal stages must not become a complete one-stage exit.
    if terminal and any(result['factors'][module]['status'] != 'available' for module in terminal['selected_C_modules']):
        for module in terminal['selected_C_modules']:
            factor = result['factors'][module]
            if factor['status'] == 'available':
                factor.update(status='unavailable', reason='FIXED_RECIPE_WHOLE_TERMINAL_INCOMPLETE')
                factor.pop('value_lexeme', None)
    result.update(fixed_recipe=marker, source_applicability_facts=deepcopy(normalized['source_declaration']))
    return result


def prepared_terminal(factors, source_ref):
    """One existing object/event ledger consumes a complete composite stage once."""
    marker = next((row['fixed_recipe'] for row in factors.values() if 'fixed_recipe' in row), None)
    if marker is None:
        return None
    selected = [module for module in ('C3', 'C4') if factors[module]['status'] == 'available']
    return selected, {'process_relationship': 'distinct' if len(selected) == 2 else 'single' if selected else 'unavailable',
                      'source_selection_ref': deepcopy(source_ref),
                      'selection_reason': 'Declared whole fixed recipe; constituent stage contributions counted once.'}
