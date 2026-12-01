"""Bind explicit Owner-read project choices to immutable source and native inputs.

The caller resolves saved choices and checked declarations through the original
Owner/Store. This module neither adopts source declarations nor reads files.
"""
from copy import deepcopy
from .canonical_env_evaluator import digest
from .canonical_preparation import need, number, source_ref

CANDIDATE_MASS = 'candidate_design_dry_product_mass'
PROJECT_CHOICE_BINDING_VERSION = 'mas-project-choice-target-binding/1.2'
CANDIDATE_VOLUME_ORIGIN = 'candidate_design_compatible_layer_volume_with_design_provenance'


def _signed_own_values(*, context_metadata, application_metadata, binding, source_data, read_value):
    """Mechanical signed-scope projection; read_value uses held exact documents.

    Original declaration flags and original Data remain unchanged. Approval of a
    research assumption is not a project adoption or a measured quantity.
    """
    values, refs = [], []
    for metadata in (context_metadata, application_metadata):
        reference = metadata['original_scope_value_ref']; approval = metadata['approved_scope_binding']
        value = read_value(reference)
        need(digest(value) == reference['canonical_value_sha256'], 'EXACT_SIGNED_SCOPE_VALUE_CHANGED')
        item_ref = {'FileRef': approval['genuine_decision'], 'json_pointer': approval['approved_scope_pointer'],
                    'canonical_value_sha256': approval['approved_scope_item_sha256']}
        item = read_value(item_ref)
        need(digest(item) == item_ref['canonical_value_sha256'] and item['exact_value_ref'] == reference
             and item['context_group'] == metadata['context_group'] and item['ordinal'] == metadata['scope_ordinal']
             and item.get('record_id') == metadata.get('record_id')
             and approval.get('human_scope_approved') is True, 'EXACT_EXISTING_HUMAN_SCOPE_BINDING_REQUIRED')
        values.append(value); refs.extend((reference, item_ref))
    need(context_metadata['approved_scope_binding']['genuine_decision'] ==
         application_metadata['approved_scope_binding']['genuine_decision']
         and context_metadata['context_group'] == application_metadata['context_group'],
         'CONTEXT_AND_OWN_APPLICATION_DECISION_MISMATCH')
    need(application_metadata['material_identity'] == binding['library_identity']
         and application_metadata['record_id'] == binding['imported_record_ref']['permanent_id']
         and application_metadata['material_identity']['database_version'] == binding['imported_record_ref']['record_version']
         and application_metadata['unchanged_current_Data_sha256'] == digest(source_data),
         'SIGNED_APPLICATION_EXACT_CURRENT_DATA_REQUIRED')
    uses = [row for row in source_data['Uses'] if row['use_id'] == binding['qualified_Use_ref']['use_id']]
    need(len(uses) == 1 and application_metadata['own_Use_id'] == uses[0]['use_id']
         and application_metadata['own_Use_sha256'] == digest(uses[0])
         and uses[0]['canonical_slot_id'] == binding['canonical_slot_id']
         and uses[0]['source_profile_id'] == binding['source_profile_id'], 'SIGNED_APPLICATION_EXACT_OWN_USE_REQUIRED')
    return (*values, refs)


def normalize_signed_mass_context(*, context_metadata, application_metadata, binding, source_data, read_value,
        candidate_design=False):
    context, application, refs = _signed_own_values(context_metadata=context_metadata,
        application_metadata=application_metadata,binding=binding,source_data=source_data,read_value=read_value)
    uses = [row for row in source_data['Uses'] if row['use_id'] == binding['qualified_Use_ref']['use_id']]
    subject = application['subject']
    need(application['context']['value_sha256'] == digest(context)
         and subject['record_id'] == application_metadata['record_id']
         and subject['Data_H'] == digest(source_data) and subject['own_Use_H'] == digest(uses[0])
         and subject['own_use_id'] == uses[0]['use_id'] and subject['slot_id'] == binding['canonical_slot_id']
         and subject['profile_id'] == binding['source_profile_id'], 'SIGNED_OWN_APPLICATION_SUBJECT_CHANGED')
    density = context['reference_density']; formula = context['formula']
    need(context['input_quantity']['unit'] == 'm3' and density['unit_literal'] in ('kg/m³', 'kg/m3')
         and formula['not_actual_weighed_mass'] is True and density['not_Source_actual_density'] is True,
         'SIGNED_DESIGN_MASS_SCOPE_UNSUPPORTED')
    declaration = {'kind': 'design_dry_product_mass',
        **{key: deepcopy(binding[key]) for key in ('imported_record_ref', 'qualified_Use_ref', 'library_identity')},
        'input_kind': context['input_quantity']['quantity_kind'], 'density_kind': density['kind'],
        'density_lexeme': density['value_literal'], 'density_unit': 'kg/m3',
        'quantity_class': formula['quantity_class'], 'reference_amount': formula['unchanged_denominator_literal'],
        'reference_unit': formula['unchanged_denominator_unit'], 'source_refs': deepcopy(refs),
        'environment_sha256': subject['current_ENV_H'],
        'conditions': deepcopy(context['input_quantity']['MAS_required_binding']),
        'project_adopted': False, 'actual_quantity_created': False}
    if candidate_design:
        quantity = context['input_quantity']
        need(CANDIDATE_VOLUME_ORIGIN in quantity.get('allowed_origin_kinds', [])
             and quantity.get('candidate_geometry_is_not_actual_Revit_observation') is True
             and quantity.get('thickness_is_not_itself_an_actual_volume') is True,
             'SIGNED_CANDIDATE_DESIGN_VOLUME_ORIGIN_REQUIRED')
        declaration.update(kind=CANDIDATE_MASS, allowed_origin_kind=CANDIDATE_VOLUME_ORIGIN,
            application_conditions=deepcopy(application['application_conditions']))
    return declaration


def normalize_signed_net_context(*, context_metadata, application_metadata, binding, source_data, read_value):
    context, application, refs = _signed_own_values(context_metadata=context_metadata,
        application_metadata=application_metadata,binding=binding,source_data=source_data,read_value=read_value)
    cost = source_data['profile']['complete_installed_service']
    need(context_metadata['context_group'] == 'NET12'
         and application['proposed_new_context_sha256'] == digest(context)
         and binding['imported_record_ref']['permanent_id'] in context['applies_only_to_IDs']
         and application['current_unchanged_input']['installed_cost_sha256'] == digest(cost)
         and application['own_Use']['use_id'] == binding['qualified_Use_ref']['use_id']
         and application['own_Use']['canonical_slot_id'] == binding['canonical_slot_id'],
         'SIGNED_NET_EXACT_QUOTE_CONTEXT_AND_OWN_USE_REQUIRED')
    need(context['no_VAT_conversion'] is True and context['no_tax_rate_claim'] is True
         and cost.get('raw_source_tax_basis') is None and application['raw_source_tax_basis_stays'] is None,
         'SIGNED_RESEARCH_NET_ORIGINAL_TAX_SCOPE_CHANGED')
    return {'kind':'research_net_price',
        **{key:deepcopy(binding[key]) for key in ('imported_record_ref','qualified_Use_ref','library_identity')},
        'cost_sha256':digest(cost),'effective_net_basis':'NET','raw_source_tax_basis':None,
        'no_VAT_conversion':True,'source_refs':deepcopy(refs),
        'disclosure':'Original source tax basis is not declared; the selected research scenario treats the unchanged same-service quote as a net reference.',
        'project_adopted':False}


def prepare_net_selection(*, selections, scope, binding, native, thickness, profile):
    """Keep price-context errors local to ECO; never change the source quote."""
    rows = [row for row in selections if type(row) is dict and
            type(row.get('selection')) is dict and row['selection'].get('kind') == 'research_net_price']
    if not rows:
        return None, [], []
    try:
        need(len(rows) == 1, 'DUPLICATE_PROJECT_PREPARATION_CHOICE')
        envelope = rows[0]
        target = selection_target(scope,binding,native,thickness)
        choice, declaration = _choice(envelope,target)
        need(choice.get('same_service_scope_confirmed') is True,
             'RESEARCH_NET_EXPLICIT_SAME_SERVICE_SCOPE_REQUIRED')
        need(declaration.get('cost_sha256') == digest(profile.get('complete_installed_service'))
             and declaration.get('effective_net_basis') == 'NET'
             and declaration.get('no_VAT_conversion') is True,
             'RESEARCH_NET_EXACT_UNCHANGED_QUOTE_REQUIRED')
        adopted = {**deepcopy(declaration),'project_selection_ref':deepcopy(envelope['selection_ref'])}
        return adopted, [], [{'kind':'research_net_price','selection_ref':deepcopy(envelope['selection_ref']),
            'declaration_sha256':digest(declaration),'target_sha256':digest(target)}]
    except (ValueError,KeyError,TypeError) as error:
        return None, ['PROJECT_PREPARATION_LOCAL_GAP:'+str(error)], []


def thickness_semantics(thickness):
    """Only the accepted model's object-array position is contextual provenance."""
    import re
    value = deepcopy(thickness)
    pointer = value.get('source_pointer')
    if isinstance(pointer, str):
        value['source_pointer'] = re.sub(r'^/objects/[0-9]+/', '/objects/{instance}/', pointer)
    return value


def selection_target(scope, binding, native, thickness):
    return {'scope': deepcopy(scope), 'imported_record_ref': deepcopy(binding['imported_record_ref']),
        'qualified_Use_ref': deepcopy(binding['qualified_Use_ref']),
        'library_identity': deepcopy(binding['library_identity']),
        'canonical_slot_id': binding['canonical_slot_id'], 'material': deepcopy(binding['material']),
        'native_layer_index': binding['native_layer_index'],
        'native_quantity_sha256': digest(native), 'thickness_sha256': digest(thickness),
        'binding_version': PROJECT_CHOICE_BINDING_VERSION,
        'semantic_thickness_sha256': digest(thickness_semantics(thickness))}


def _choice(envelope, target):
    need(not envelope.get('declaration_read_error'), 'PROJECT_SOURCE_DECLARATION_READ_GAP:' + str(envelope.get('declaration_read_error')))
    choice = envelope['selection']; ref = envelope['selection_ref']; declaration = envelope['declaration']
    need(all(type(value) is dict for value in (choice, ref, declaration)), 'PROJECT_PREPARATION_TYPED_BINDINGS_REQUIRED')
    original = choice.get('target')
    from .domain_execution import same_component_scope
    # A recapture changes snapshot identity, not an unchanged explicit project choice.
    ignored = {'scope'}
    semantic_match = False
    if type(original) is dict and target.get('binding_version') == PROJECT_CHOICE_BINDING_VERSION:
        if original.get('binding_version') == PROJECT_CHOICE_BINDING_VERSION:
            semantic_match = original.get('semantic_thickness_sha256') == target['semantic_thickness_sha256']
        elif 'binding_version' not in original:
            previous = envelope.get('original_target_thickness')
            semantic_match = (type(previous) is dict and digest(previous) == original.get('thickness_sha256')
                and digest(thickness_semantics(previous)) == target['semantic_thickness_sha256'])
            # An unchanged legacy raw target needs no historical lookup.
            semantic_match = semantic_match or original.get('thickness_sha256') == target['thickness_sha256']
        if semantic_match:
            ignored.update(('thickness_sha256', 'binding_version', 'semantic_thickness_sha256'))
    unchanged = (type(original) is dict and 'native_quantity_sha256' in target
        and same_component_scope(original.get('scope'), target.get('scope'))
        and {k:v for k,v in original.items() if k not in ignored}
            == {k:v for k,v in target.items() if k not in ignored})
    need(original == target or unchanged, 'PROJECT_PREPARATION_SELECTION_TARGET_CHANGED')
    need(choice.get('explicit_project_choice') is True and choice.get('choice_id'),
         'EXPLICIT_PROJECT_PREPARATION_CHOICE_REQUIRED')
    saved_ref = ref.get('preparation_id') or (ref.get('project_context_revision_id') and ref.get('choice_id') == choice['choice_id'])
    need(ref.get('input_sha256') == digest(choice) and saved_ref
         and ref.get('scope') == original['scope'], 'ORIGINAL_SAVED_PREPARATION_CHOICE_REF_REQUIRED')
    need(choice.get('declaration_sha256') == digest(declaration), 'SELECTED_DECLARATION_CHANGED')
    need(declaration.get('imported_record_ref') == target['imported_record_ref']
         and declaration.get('qualified_Use_ref') == target['qualified_Use_ref']
         and declaration.get('library_identity') == target['library_identity'],
         'DECLARATION_EXACT_SOURCE_AND_OWN_USE_REQUIRED')
    need(declaration.get('source_refs') and declaration.get('kind') == choice.get('kind'),
         'DECLARATION_SOURCE_REFS_AND_KIND_REQUIRED')
    return choice, declaration


def requires_project_choice_successor(prepared):
    if prepared.get('project_choice_binding_version') == PROJECT_CHOICE_BINDING_VERSION:
        return False
    return any('PROJECT_PREPARATION_LOCAL_GAP:PROJECT_PREPARATION_SELECTION_TARGET_CHANGED'
        in (slot.get('ENV_reasons', []) + (slot.get('ECO') or {}).get('reason_codes', []))
        for slot in prepared.get('slots', []))


def candidate_mass_geometry(native, binding, registered_thickness):
    from .candidate_quantities import _design_volume, _specification_width
    from .component_preparation import native_slot
    slot = native_slot(native, binding)
    index = binding['native_layer_index']
    indices = [row['native_layer_index'] for row in native['slots']]
    quantity_indices = [row['native_quantity_index'] for row in native['slots']]
    area = native['reference_area']
    width = _specification_width({'dimension_comparison': {'registered_source_thickness': registered_thickness}})
    need(native['status'] == 'available'
         and all(type(i) is int and i >= 0 for i in (*indices,*quantity_indices))
         and len(indices) == len(set(indices)) and len(quantity_indices) == len(set(quantity_indices))
         and slot['native_quantity'].get('native_layer_indices') == [index]
         and area['status'] == 'available' and area['unit'] == 'm2' and width is not None,
         'CANDIDATE_MASS_EXACT_NONOVERLAPPING_LAYER_AND_FORMAL_AREA_REQUIRED')
    thickness = {'lexeme': str(width), 'unit': 'm'}
    return {'origin_kind': CANDIDATE_VOLUME_ORIGIN, 'native_observation_ref': deepcopy(native['native_observation_ref']),
        'slot_instance_id': binding['current_slot_instance_id'], 'native_layer_index': index,
        'native_quantity_index': slot['native_quantity_index'], 'native_layer_indices': [index],
        'reference_area': deepcopy(area), 'registered_source_thickness': deepcopy(registered_thickness),
        'thickness_si': thickness, 'volume': _design_volume({'value_lexeme': area['lexeme'], 'unit': 'm2'}, thickness),
        'Revit_observed': False}


def candidate_mass_target(scope, binding, geometry):
    target = selection_target(scope, binding, geometry, geometry['thickness_si'])
    target['design_quantity_sha256'] = target.pop('native_quantity_sha256')
    return target


def candidate_design_mass(*, scope, binding, geometry, envelope, flow):
    from decimal import localcontext
    target = candidate_mass_target(scope, binding, geometry)
    choice, declaration = _choice(envelope, target)
    need(declaration['kind'] == CANDIDATE_MASS
         and declaration['allowed_origin_kind'] == geometry['origin_kind'] == CANDIDATE_VOLUME_ORIGIN
         and geometry['Revit_observed'] is False and geometry['slot_instance_id'] == binding['current_slot_instance_id']
         and geometry['native_layer_index'] == binding['native_layer_index']
         and geometry['native_layer_indices'] == [binding['native_layer_index']]
         and declaration['quantity_class'] == 'DESIGN_ESTIMATED_DRY_PRODUCT_MASS'
         and declaration['input_kind'] == 'compatible_net_screed_layer_volume'
         and declaration['density_kind'] == 'official_nominal_model_dry_bulk_density'
         and declaration['density_unit'] == 'kg/m3'
         and choice['compatible_net_extent'] is True and choice['dry_product_volume_assumption'] is True
         and flow is not None and flow['unit'] == declaration['reference_unit'] == 'kg'
         and number(flow['value']) == number(declaration['reference_amount']),
         'CANDIDATE_MASS_SIGNED_VOLUME_AND_REFERENCE_FLOW_REQUIRED')
    volume = geometry['volume']
    value, density = number(volume['lexeme']), number(declaration['density_lexeme'])
    need(volume['unit'] == 'm3' and volume['quantity_class'] == 'candidate_design_estimate'
         and value > 0 and density > 0, 'CANDIDATE_MASS_POSITIVE_DESIGN_VOLUME_AND_DENSITY_REQUIRED')
    with localcontext() as ctx:
        ctx.prec = len(value.as_tuple().digits) + len(density.as_tuple().digits) + 2
        mass = value * density
    return {'lexeme': str(mass), 'value': float(mass), 'unit': 'kg', 'quantity_class': 'candidate_design_estimate',
        'physical_state': 'dry_product',
        'origin': {'origin_kind': CANDIDATE_VOLUME_ORIGIN, 'quantity_kind': declaration['quantity_class'],
            'actual_weighed_mass': False, 'source_actual_density': False, 'design_geometry': deepcopy(geometry),
            'selection_ref': deepcopy(envelope['selection_ref']), 'declaration_sha256': digest(declaration),
            'material_record_ref': deepcopy(binding['imported_record_ref']), 'qualified_Use_ref': deepcopy(binding['qualified_Use_ref']),
            'source_refs': deepcopy(declaration['source_refs']), 'nominal_density': {'lexeme': str(density), 'unit': 'kg/m3'},
            'formula': 'compatible_candidate_design_volume_times_selected_nominal_density'}}


def _design_mass(native, declaration, choice, ref, binding, flow, profile):
    # A nominal density is only a separately selected design assumption.
    need(declaration.get('quantity_class') == 'DESIGN_ESTIMATED_DRY_PRODUCT_MASS'
         and declaration.get('input_kind') == 'compatible_net_screed_layer_volume'
         and declaration.get('density_kind') == 'official_nominal_model_dry_bulk_density'
         and declaration.get('density_unit') == 'kg/m3', 'SUPPORTED_DESIGN_MASS_CONTEXT_REQUIRED')
    need(choice.get('compatible_net_extent') is True and choice.get('dry_product_volume_assumption') is True,
         'EXPLICIT_PROJECT_VOLUME_COMPATIBILITY_REQUIRED')
    need(declaration.get('environment_sha256') == digest(profile.get('bounded_ENV') or {}),
         'DESIGN_MASS_ENV_CONTENT_CHANGED')
    need(native.get('native_layer_indices') == [binding['native_layer_index']],
         'DESIGN_MASS_SINGLE_NONOVERLAPPING_NATIVE_LAYER_REQUIRED')
    volume = native.get('volume') or {}; amount = volume.get('si', volume)
    lexeme = amount.get('lexeme', amount.get('value_lexeme'))
    need(volume.get('status') in ('available', 'observed_zero_not_scientifically_usable')
         and amount.get('unit') == 'm3' and lexeme is not None,
         'ACTUAL_COMPATIBLE_NATIVE_VOLUME_REQUIRED')
    need(flow is not None and flow['unit'] == declaration['reference_unit'] == 'kg'
         and number(flow['value']) == number(declaration['reference_amount']),
         'DESIGN_MASS_SOURCE_REFERENCE_FLOW_CHANGED')
    value, density = number(lexeme), number(declaration['density_lexeme'])
    need(value >= 0 and density > 0, 'DESIGN_MASS_NONNEGATIVE_VOLUME_POSITIVE_DENSITY_REQUIRED')
    if (native.get('mass') or {}).get('status') == 'available':
        raise ValueError('ACTUAL_PRODUCT_MASS_PRESENT_SELECT_ACTUAL_INPUT_OR_EXPLICIT_REVISED_SCOPE')
    native['mass'] = {'status': 'available', 'si': {'lexeme': str(value * density), 'unit': 'kg'},
        'quantity_kind': 'DESIGN_ESTIMATED_DRY_PRODUCT_MASS', 'physical_state': 'dry_product',
        'actual_weighed_mass': False, 'use_id': binding['qualified_Use_ref']['use_id'],
        'origin': {'selection_ref': deepcopy(ref), 'declaration_sha256': digest(declaration),
            'material_record_ref': {k: binding['imported_record_ref'][k] for k in ('permanent_id', 'record_version')},
            'native_volume': deepcopy(volume), 'source_refs': deepcopy(declaration['source_refs']),
            'nominal_density': {'lexeme': str(density), 'unit': 'kg/m3'},
            'formula': 'compatible_native_volume_times_selected_nominal_density'}}


def _terminal(projected, declaration, choice, profile, ref, binding):
    need(declaration.get('environment_sha256') == digest(profile.get('bounded_ENV') or {}),
         'TERMINAL_DECLARATION_ENV_CONTENT_CHANGED')
    scenario = choice.get('scenario')
    need(type(scenario) is str and scenario and scenario in declaration.get('allowed_scenarios', []),
         'EXPLICIT_SUPPORTED_PROJECT_TERMINAL_SCENARIO_REQUIRED')
    selected = choice.get('selected_C_modules'); relation = declaration.get('process_relationship')
    need(selected == declaration.get('selected_C_modules') and selected in (['C3'], ['C4'], ['C3', 'C4']),
         'TERMINAL_DECLARED_MODULE_COVERAGE_REQUIRED')
    need(relation in ('single', 'distinct', 'mutually_exclusive', 'duplicate')
         and ((len(selected) == 2) == (relation == 'distinct')), 'TERMINAL_PROCESS_RELATION_REQUIRED')
    need(choice.get('application_conditions_confirmed') is True,
         'TERMINAL_PROJECT_APPLICATION_CONDITIONS_REQUIRED')
    factors = projected['factors']
    module_scenarios=declaration.get('module_scenarios') if declaration.get('kind')=='declared_terminal_route' else None
    for module in ('C3', 'C4', 'D'):
        row = factors.get(module) or {}; alternatives = row.get('alternatives')
        if module_scenarios is not None and module not in module_scenarios:
            if module=='D':
                row.update(status='unavailable',value_lexeme=None,reason='D_NOT_IN_SELECTED_SOURCE_ROUTE')
            continue
        factor_scenario=module_scenarios[module] if module_scenarios is not None else scenario
        try:
            if alternatives is not None:
                need(row.get('selection_required') is True and row.get('source_inputs_complete') is True,
                     'TERMINAL_SOURCE_INPUT_INVALID:' + module)
                matches = [item for item in alternatives if item['scenario'] == factor_scenario]
                need(len(matches) == 1, 'TERMINAL_EXACT_SAME_COLUMN_SCENARIO_REQUIRED:' + module)
                row.update(status='available', reason=None, selection_required=False,
                    value_lexeme=matches[0]['value_lexeme'], source_scenario=factor_scenario,
                    source_pointers=[matches[0]['source_pointer']], project_selection_ref=deepcopy(ref))
            elif row.get('status') == 'available':
                need(row.get('source_scenario')==factor_scenario if module_scenarios is not None else
                     row.get('source_scenario') in (None, scenario, declaration.get('source_scenario_label')),
                     'TERMINAL_SOURCE_SCENARIO_CONFLICT:' + module)
                row['project_selection_ref'] = deepcopy(ref)
        except ValueError as error:
            if module != 'D': raise
            row.update(status='unavailable', value_lexeme=None, reason=str(error))
    need(all(factors.get(module, {}).get('status') == 'available' for module in selected),
         'TERMINAL_SELECTED_MODULE_INPUT_UNAVAILABLE')
    unselected = declaration.get('unselected_C_module_status')
    return {'selected_C_modules': deepcopy(selected), 'process_relationship': relation,
        'source_selection_ref': source_ref(binding), 'project_selection_ref': deepcopy(ref),
        'source_scenario': scenario,
        'source_factor_scenarios': {module: factors[module].get('source_scenario') for module in ('C3', 'C4')},
        'selection_reason': 'Explicit project terminal scenario: ' + scenario,
        'source_declaration_refs': deepcopy(declaration['source_refs']),
        **({'unselected_C_module_status': deepcopy(unselected), 'coverage_limitation': declaration['disclosure']}
           if unselected is not None else {})}


def _bounded_recipe(declaration,choice,profile,ref,binding,native,thickness):
    from .fixed_recipe_environment import project_fixed_recipe
    from thickness_applicability import compare_source_thickness_bounds
    need(declaration.get('environment_sha256')==digest(profile.get('bounded_ENV') or {})
         and declaration.get('cost_sha256')==digest(profile.get('complete_installed_service')),
         'BOUNDED_RECIPE_EXACT_SOURCE_CHANGED')
    need(choice.get('fixed_recipe_compatible') is True and choice.get('handover_approximation_adopted') is True
         and choice.get('selected_C_modules')==['C3'], 'BOUNDED_RECIPE_EXPLICIT_METHOD_AND_TERMINAL_CHOICE_REQUIRED')
    registered = float(number(declaration['registered_thickness_m']))
    need(native.get('native_layer_indices')==[binding['native_layer_index']]
         and thickness.get('unit')=='m'
         and compare_source_thickness_bounds(float(number(thickness['lexeme'])),registered,registered)[0],
         'BOUNDED_RECIPE_EXACT_NATIVE_LAYER_THICKNESS_REQUIRED')
    normalized=declaration['normalized_environment']
    context={'classification':'bounded_early_design_recipe','common_method_proven':False,
        'normalized_source_sha256':digest(normalized),'source_refs':deepcopy(declaration['source_refs']),
        'project_selection_ref':deepcopy(ref),'method_interpretation':deepcopy(declaration['method_interpretation']),
        'terminal_model':deepcopy(declaration['terminal_model'])}
    projected=project_fixed_recipe(normalized,('m3','m2','kg','t'),bounded_context=context)
    need(projected is not None and not projected.get('reason'),
         'BOUNDED_RECIPE_PREPARATION_FAILED:'+str((projected or {}).get('reason')))
    coverage={'selected_C_modules':['C3'],'process_relationship':'single','source_selection_ref':source_ref(binding),
        'project_selection_ref':deepcopy(ref),'source_declaration_refs':deepcopy(declaration['source_refs']),
        'selection_reason':'Explicit bounded-recipe handover approximation; C3 scope only. Whole C4 remains unknown.'}
    return projected,coverage


def prepare_selected_inputs(*, selections, scope, binding, native, thickness, profile, projected, flow):
    """Apply only exact saved choices; failures remain local ENV input gaps."""
    original = deepcopy(native); native = deepcopy(native); projected = deepcopy(projected)
    target = selection_target(scope, binding, original, thickness)
    gaps, applied, coverage = [], [], None
    if type(selections) is not list or any(type(row) is not dict or type(row.get('selection')) is not dict for row in selections):
        return native, projected, None, ['PROJECT_PREPARATION_LOCAL_GAP:PROJECT_PREPARATION_TYPED_CHOICES_REQUIRED'], []
    kinds = [row.get('selection', {}).get('kind') for row in selections]
    for envelope in selections:
        kind = envelope.get('selection', {}).get('kind')
        try:
            need(kinds.count(kind) == 1, 'DUPLICATE_PROJECT_PREPARATION_CHOICE')
            terminal_kinds={'terminal_scenario','bounded_recipe_research','source_terminal_reference','energy_recovery_reference','declared_terminal_route'}
            if kind in terminal_kinds:
                need(sum(k in terminal_kinds for k in kinds)==1,
                     'CONFLICTING_PROJECT_TERMINAL_CHOICES')
            choice, declaration = _choice(envelope, target)
            if kind == 'design_dry_product_mass':
                _design_mass(native, declaration, choice, envelope['selection_ref'], binding, flow, profile)
            elif kind == 'project_areal_dry_product_dose_estimate':
                from .areal_dose_context import apply_areal_dose
                apply_areal_dose(native,declaration,choice,envelope['selection_ref'],binding,flow,profile,thickness)
            elif kind in ('terminal_scenario','source_terminal_reference','energy_recovery_reference','declared_terminal_route'):
                staged = deepcopy(projected)
                coverage = _terminal(staged, declaration, choice, profile, envelope['selection_ref'], binding)
                projected = staged
            elif kind == 'bounded_recipe_research':
                projected,coverage=_bounded_recipe(declaration,choice,profile,envelope['selection_ref'],binding,native,thickness)
            else:
                raise ValueError('UNSUPPORTED_PROJECT_PREPARATION_CHOICE_KIND')
            applied.append({'kind': kind, 'selection_ref': deepcopy(envelope['selection_ref']),
                'declaration_sha256': digest(declaration), 'target_sha256': digest(target)})
        except (ValueError, KeyError, TypeError) as error:
            gaps.append('PROJECT_PREPARATION_LOCAL_GAP:' + str(error))
    return native, projected, coverage, gaps, applied
