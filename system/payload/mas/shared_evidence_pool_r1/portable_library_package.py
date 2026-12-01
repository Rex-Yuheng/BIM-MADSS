"""Decode attachment-free JSON libraries through the original intake validators."""

import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

from .batch_contract import canonical, document, need, sha, text

SCHEMA = 'mas-portable-reference-package/1.0'
KINDS = {'materials', 'removal_disposal', 'scaffolding'}
RECORDS = 'mas-portable-reference-records/1.0'
DECLARATIONS = 'mas-portable-material-declarations/1.0'
CHECKSUM = re.compile(r'(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])', re.I)
LOCAL_LOCATOR = re.compile(r'(?i)(?:(?<![a-z0-9_])file:\S*|(?<![a-z0-9])[a-z]:[\\/]|\\\\[\w.?]|'
                           r'(?:https?://(?:localhost|127\.|\[::1\])|\bdata:[^\s,]+,)|codex://)')
POSITION = re.compile(r'\d+(?:\.\d+){4}')


def package_kind(manifest):
    need(set(manifest) == {'schema_version', 'package_kind', 'package_id', 'package_version'}
         and manifest['schema_version'] == SCHEMA and type(manifest['package_kind']) is str
         and manifest['package_kind'] in KINDS,
         'PORTABLE_PACKAGE_MANIFEST_REQUIRED')
    text(manifest['package_id'])
    need(type(manifest['package_version']) is str and len(manifest['package_version']) <= 96
         and re.fullmatch(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)', manifest['package_version']),
         'PORTABLE_PACKAGE_TWO_PART_VERSION_REQUIRED')
    return manifest['package_kind']


def check_json(value):
    """Check real JSON values, including object keys and escaped strings."""
    pending = [value]
    while pending:
        item = pending.pop()
        if type(item) is dict:
            for key in item:
                need(not any(part in key.casefold() for part in ('sha256', 'sha_256', 'base64'))
                     and key.casefold() not in {'checksum', 'image_bytes', 'attachment_ref', 'fileref'},
                     'PORTABLE_PACKAGE_DIGEST_OR_BLOB_FIELD_FORBIDDEN')
            pending.extend(item.keys())
            pending.extend(item.values())
        elif type(item) is list:
            pending.extend(item)
        elif type(item) is str:
            need(not CHECKSUM.search(item), 'PORTABLE_PACKAGE_DIGEST_FORBIDDEN')
            need(not LOCAL_LOCATOR.search(item), 'PORTABLE_PACKAGE_LOCAL_LOCATOR_FORBIDDEN')
            for match in re.finditer(r'https?://[^\s<>]+', item, re.I):
                url = urlsplit(match.group())
                need(url.hostname and '.' in url.hostname and not url.username and not url.password
                     and not url.hostname.lower().endswith(('.local', '.internal')),
                     'PORTABLE_PACKAGE_PUBLIC_SOURCE_URL_REQUIRED')


def _member(path, raw):
    return {'path': path, 'bytes': len(raw), 'sha256': sha(raw), 'media_type': 'application/json'}


def _check_material_records(value):
    """Permit source-document digests only inside the validated life selector."""
    from copy import deepcopy
    from unified_assessment_r1.qualified_facts import validate_service_life_selection
    checked = deepcopy(value)
    for row in checked.get('records', []):
        for use in row.get('data', {}).get('Uses', []):
            if 'service_life_selection' not in use:
                continue
            selection = use['service_life_selection']
            validate_service_life_selection(selection)
            for case in selection['cases']:
                # Validation above is closed and checks the digest and size.
                # The original package object remains unchanged for intake.
                case['service_life'].pop('source_document_ref')
    check_json(checked)


def _validate_col_r6_early_estimates(entry, data, pointer):
    from fractions import Fraction

    base = '/profile/ENV_candidate'
    steel = entry.get('early_design_C4_steel_only')
    if steel is not None:
        need(steel.get('schema_version') == 'col-r6-bounded-steel-only-c4-estimate/1.0'
             and steel.get('module') == 'C4' and steel.get('unit') == 'kgCO2eq'
             and steel.get('state') == 'early_design_steel_only' and steel.get('selected_in_proposed_calculation') is True
             and steel.get('reference_flow') == {'amount_literal': '1', 'unit': 'm2'}
             and entry['reference_flow']['unit'] == 'm2'
             and Decimal(entry['reference_flow']['amount_literal']) == 1
             and entry['status'] == 'bounded_fixed_recipe' and entry['selected_C_modules'] == ['C3']
             and entry['stages']['C4']['state'] == 'not_declared'
             and steel.get('matrix_GWP_C4_status') == steel.get('whole_recipe_GWP_C4_status') == 'not_declared'
             and pointer(data, base + '/component_references/0/modules/C4/value_literal') is None
             and type(steel.get('parts')) is list and len(steel['parts']) == 2,
             'COL_R6_STEEL_ONLY_C4_SCOPE_REQUIRED')
        total = Fraction()
        for index, (part, role) in enumerate(zip(steel['parts'], ('steel_bar', 'steel_mesh'), strict=True), 1):
            root = f'{base}/component_references/{index}'
            constituent = pointer(data, root)
            unit = constituent.get('native_reference_unit', constituent.get('native_unit'))
            reference = constituent.get('native_reference_amount_literal',
                constituent.get('native_reference_amount', constituent.get('native_reference_quantity')))
            factor = root + '/modules/C4/value_literal'
            mass = root + '/contribution_quantity/value_literal'
            need(part['component_role'] == constituent['component_role'] == role and unit == 'kg'
                 and constituent['contribution_quantity']['unit'] == 'kg'
                 and part['dataset_uuid'] == constituent['dataset_uuid']
                 and part['dataset_version'] == constituent['dataset_version']
                 and part['factor_pointer'] == factor and part['mass_pointer'] == mass
                 and part['C4_value_literal'] == str(pointer(data, factor))
                 and part['recipe_mass_kg_per_m2'] == str(pointer(data, mass))
                 and Fraction(part['reference_amount_kg']) == Fraction(str(reference)) > 0,
                 'COL_R6_STEEL_ONLY_C4_EXACT_CONTRIBUTIONS_REQUIRED')
            total += Fraction(part['C4_value_literal']) * Fraction(part['recipe_mass_kg_per_m2']) / Fraction(str(reference))
        need(Decimal(steel['value_literal']).is_finite() and Fraction(steel['value_literal']) == total,
             'COL_R6_STEEL_ONLY_C4_FACTOR_MISMATCH')

    net = entry.get('early_design_initial_cost')
    if net is not None:
        cost = data['profile']['complete_installed_service']
        need(net == {'schema_version': 'col-r6-initial-net-price-basis/1.0',
                'amount_pointer': '/profile/complete_installed_service/amount_eur',
                'amount_literal': str(cost['amount_eur']), 'amount_field': 'Mittel', 'unit': 'm2',
                'currency': 'EUR', 'effective_tax_basis': 'NET', 'raw_source_tax_basis': None,
                'no_VAT_conversion': True, 'scope': 'same_as_other_materials_early_estimate'}
             and cost['raw_source_tax_basis'] is None and cost['native_unit'] == 'm2'
             and cost['currency'] == 'EUR' and cost['amount_field'] == 'Mittel',
             'COL_R6_ORIGINAL_MITTEL_AND_NET_BASIS_REQUIRED')


def _validate_v16_initial_quotes(entry, data, pointer):
    glazing = entry.get('initial_glazing_net_area')
    recipe = entry.get('initial_fixed_recipe_quote')
    if glazing is not None:
        cost = data['profile']['complete_installed_service']
        need(glazing == {'schema_version': 'col-r6-glazing-mittel-net-area/1.0',
                'quantity_source': 'revit_individual_net_glazing_unit_area', 'quantity_unit': 'm2',
                'source_position': data['Source'], 'amount_field': 'Mittel', 'amount_literal': str(cost['amount_eur']),
                'amount_pointer': '/profile/complete_installed_service/amount_eur',
                'single_glazing_unit_once': True, 'requires_exact_source_build_up_and_installed_scope': True}
             and any(use['use_id'] == entry['use_id'] and use['source_profile_id'] == entry['source_profile_id']
                     and use['canonical_slot_id'] == 'window_glazing' for use in data['Uses'])
             and cost['price_field'] == 'Mittel' and cost['native_unit'] == 'm2'
             and cost['Source_glazing_pane_area_band_m2'] == {'minimum': None, 'maximum': None},
             'COL_R6_EXACT_GLAZING_MITTEL_RULE_REQUIRED')
    if recipe is not None:
        path = '/profile/complete_installed_service/reference_recipe_quote'
        need(entry['status'] == 'bounded_fixed_recipe'
             and recipe == {'schema_version': 'col-r6-initial-fixed-recipe-scope/1.0',
                 'record_version': entry['record_version'],
                 'recipe_version': pointer(data, '/profile/ENV_candidate/fixed_recipe/recipe_version'), 'quote_pointer': path,
                 'unit': 'm2', 'scope': 'registered_same_specification_fixed_reference_recipe_early_estimate'}
             and pointer(data, path)['quote_kind'] == 'fixed_reference_recipe_quote_from_already_extended_Source_rows'
             and pointer(data, path)['reference_base_native_unit'] == 'm2',
             'COL_R6_EXACT_V16_FIXED_RECIPE_QUOTE_REQUIRED')


QUANTITY_INPUT_UNITS = {
    'accepted_project_product_mass': 'kg', 'revit_net_product_volume': 'm3', 'revit_net_treated_area': 'm2',
    'source_dry_product_mass_per_net_m3': 'kg/m3', 'source_dry_product_mass_per_m2': 'kg/m2',
    'source_same_product_total_mass_per_m2': 'kg/m2', 'source_same_product_coat_count': '1',
    'source_sheet_material_density': 'kg/m3', 'project_net_developed_sheet_area': 'm2',
    'actual_selected_sheet_thickness': 'm'}
QUANTITY_CONDITIONS = {'exact_product_use_and_quantity_origin', 'epd_use_applicability_evidence',
    'compatible_net_screed_volume_and_dry_product_state', 'compatible_net_dry_layer_volume',
    'compatible_net_loose_aggregate_volume',
    'coating_substrate_and_same_product_coat_scope', 'compatible_calcium_paint_finish_coats',
    'net_sheet_metal_only_including_folds', 'qualified_sheet_gauge_and_developed_area',
    'applicable_source_dry_mass_rate_for_installed_layer_thickness'}

def validate_quantity_rule(rule, flow, profile):
    from urllib.parse import parse_qs
    from uuid import UUID
    error = 'INVALID_PACKAGE_REFERENCE_QUANTITY_RULE'
    need(type(rule) is dict and set(rule) == {'schema_version','kind','output_unit','physical_state',
         'required_conditions','routes','input_units','source','scope_note'}
         and rule['schema_version'] == 'mas-terminal-reference-quantity-rule/1.0'
         and rule['kind'] == 'accepted_reference_flow_mass_or_eligible_documented_conversion'
         and rule['output_unit'] == flow['unit'] == 'kg' and rule['physical_state'] in
         ('dry_product','loose_aggregate','selected_coating_product_as_declared','solid_aluminium_sheet','solid_copper_sheet')
         and type(rule['scope_note']) is str and rule['scope_note'].strip(), error)
    src = rule['source']
    need(type(src) is dict and set(src) == {'OEKOBAUDAT_dataset_uuid','OEKOBAUDAT_native_version',
         'SIRADOS_position','public_EPD_url'}, error)
    uid, version = flow['dataset_uuid'], flow['dataset_version']
    url = urlsplit(src['public_EPD_url'])
    need(str(UUID(uid)) == src['OEKOBAUDAT_dataset_uuid'] == uid and src['OEKOBAUDAT_native_version'] == version
         and src['SIRADOS_position'] == profile['source_fact_key'] and url.scheme == 'https'
         and url.netloc == 'www.oekobaudat.de' and url.path.rstrip('/').split('/')[-1] == uid
         and parse_qs(url.query).get('version') == [version], error)
    def conditions(values):
        return type(values) is list and len(values) == len(set(values)) and set(values) <= QUANTITY_CONDITIONS
    need(conditions(rule['required_conditions']) and 'exact_product_use_and_quantity_origin' in rule['required_conditions']
         and type(rule['routes']) is list and rule['routes'] and type(rule['input_units']) is dict, error)
    forms = {
        'direct_product_mass': {(('accepted_project_product_mass',), ())},
        'net_volume_times_source_density': {(('revit_net_product_volume',), ('kg/m3',)),
            (('revit_net_product_volume','source_dry_product_mass_per_net_m3'), ()),
            (('revit_net_product_volume','source_sheet_material_density'), ())},
        'treated_area_times_source_areal_mass': {(('revit_net_treated_area',), ('kg/m2',)),
            (('revit_net_treated_area','source_dry_product_mass_per_m2'), ()),
            (('revit_net_treated_area','source_same_product_total_mass_per_m2'), ())},
        'treated_area_times_coats_times_source_areal_mass': {(('revit_net_treated_area','source_same_product_coat_count'), ('kg/m2',))},
        'developed_sheet_area_times_gauge_times_density': {(('project_net_developed_sheet_area','actual_selected_sheet_thickness','source_sheet_material_density'), ())}}
    used = set()
    for route in rule['routes']:
        need(type(route) is dict and set(route) == {'kind','operation','input_names','result_mass_class',
             'conditions','coefficients'} and conditions(route['conditions']), error)
        names, coefficients, kind = route['input_names'], route['coefficients'], route['kind']
        need(type(names) is list and type(coefficients) is list and len(coefficients) <= 1 and kind in forms, error)
        for coef in coefficients:
            need(type(coef) is dict and set(coef) == {'unit','value_literal'} and type(coef['value_literal']) is str
                 and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', coef['value_literal']) and Decimal(coef['value_literal']) > 0, error)
        need((tuple(names), tuple(c['unit'] for c in coefficients)) in forms[kind]
             and route['operation'] == ('identity' if kind == 'direct_product_mass' else 'multiply')
             and (route['result_mass_class'] == 'actual_product_mass' if kind == 'direct_product_mass'
                  else route['result_mass_class'] in ('early_design_mass_estimate','qualified_quantity_conversion')), error)
        used.update(names)
    need(rule['input_units'] == {key: QUANTITY_INPUT_UNITS[key] for key in used}, error)


def validate_known_cumulative_c4(entry, data, pointer):
    from fractions import Fraction
    error = 'COL_KNOWN_CUMULATIVE_C4_DECLARATION_INVALID'
    rule = entry['early_design_calculation']
    steel = entry['early_design_C4_steel_only']
    need(rule['schema_version'] == 'col-r6-fixed-recipe-known-cumulative-c4/1.0'
         and rule['kind'] == 'known_constituent_C4_cumulative_in_fixed_recipe'
         and rule['status'] == 'selected_known_cumulative_C4'
         and rule['activation'] == 'explicit_project_early_design_scope_choice'
         and rule['selected_C_modules'] == ['C3','C4'] and rule['retained_C3_stage_pointer'] == '/stages/C3'
         and rule['process_relationship'] == 'distinct_only_in_selected_early_design_recipe_scope'
         and rule['reference_flow'] == {**steel['reference_flow'],
              'quantity_basis':'effective_area_times_declared_thickness_no_rebar_deduction'}
         and all(rule['applicability'].get(k) is True for k in (
             'actual_compatible_effective_area_and_quantity_origin','exact_record_profile_and_use',
             'no_revision_of_original_EPD_coverage','same_fixed_recipe_and_declared_thickness',
             'scope_is_adopted_project_calculation_only','selected_C3_and_steel_C4_nonoverlap_in_adopted_project_scope')), error)
    need(rule['exit_application'] == {
        'D_separate':True,'add_to_newly_entering_replacement_batch':False,'apply_calendar_boundary_once':True,
        'apply_to':'exiting_batch_only','charge_additional_partial_C4_trace':False,
        'deduplication_key':['accepted_snapshot','slot_instance','exiting_batch','exit_event','recipe_Use','module'],
        'event_kinds':['eligible_replacement_exit','final_terminal_exit'],'one_contribution_each_module_per_exit':True,
        'schedule_owner':'MAS_shared_replacement_schedule','separate_constituent_terminal_events':False}, error)
    formula = rule['formula']
    need(formula == {'operation':'sum_mass_divided_by_native_reference_times_factor',
        'factor_reference_unit':'kg','input_mass_unit':'kg','output_unit':'kgCO2eq',
        'project_scaling':'known_cumulative_C4_per_reference_times_exiting_compatible_effective_area_m2_divided_by_reference_amount_m2',
        'C4_covered_constituents':['steel_bar','steel_mesh'],
        'source_C3_activity_ids':['concrete_matrix:source_C3_stream','steel_bar:source_C3_stream','steel_mesh:source_C3_stream']}, error)
    stage = rule['stages']['C4']
    need(stage['state'] == 'known_cumulative_from_declared_reinforcement_C4'
         and stage['coverage'] == 'declared_reinforcement_contributions_only'
         and stage['selected'] is True and stage['selected_as_fixed_recipe_C4_in_project_calculation'] is True
         and stage['matrix_C4_state'] == stage['official_recipe_state'] == 'not_declared'
         and stage['unit'] == steel['unit'] and stage['source_pointer'] == '/early_design_C4_steel_only'
         and Fraction(stage['value_literal']) == Fraction(steel['value_literal'])
         and len(stage['source_parts']) == len(steel['parts']), error)
    for part, original in zip(stage['source_parts'],steel['parts'],strict=True):
        source = pointer(data,original['factor_pointer'].rsplit('/',1)[0])
        need(all(part.get(k)==v for k,v in original.items()) and part['module']=='C4'
             and part['source_scenario']==source.get('scenario')
             and Fraction(part['contribution_kgCO2eq_per_reference_literal']) ==
                 Fraction(original['C4_value_literal'])*Fraction(original['recipe_mass_kg_per_m2'])/
                 Fraction(original['reference_amount_kg']), error)


def declared_stage_source(entry, data, module, location, pointer):
    if not location.startswith('#/'):
        return pointer(data, location)
    from fractions import Fraction
    error = 'PORTABLE_STAGE_SUBTOTAL_TRACE_INVALID'
    need(location == f'#/source_trace/{module}/value_literal', error)
    trace = entry['source_trace'][module]
    flow = entry['reference_flow']
    need(('method' not in trace or trace['method'] == 'sum_declared_constituent_contributions_in_reference_quantity')
         and trace['unit'] == 'kgCO2eq'
         and trace['recipe_reference_flow'] == {k:flow[k] for k in ('unit','amount_literal')}
         and type(trace['source_parts']) is list and bool(trace['source_parts']), error)
    seen, roles, total = set(), [], Fraction()
    for part in trace['source_parts']:
        factor_path, mass_path = part['factor_pointer'], part['mass_pointer']
        suffix = f'/modules/{module}/value_literal'
        need(factor_path.endswith(suffix) and factor_path not in seen, error)
        seen.add(factor_path)
        root = factor_path[:-len(suffix)]
        constituent = pointer(data, root)
        factor = pointer(data, factor_path)
        quantity = constituent['contribution_quantity']
        amount = next((constituent[k] for k in ('native_reference_amount_literal','native_reference_amount',
                      'native_reference_quantity') if constituent.get(k) is not None), None)
        need(part['module'] == module and part['component_role'] == constituent['component_role']
             and part['dataset_uuid'] == constituent['dataset_uuid'] and part['dataset_version'] == constituent['dataset_version']
             and part['source_scenario'] == constituent['modules'][module].get('scenario')
             and constituent.get('native_reference_unit',constituent.get('native_unit')) == quantity['unit'] == 'kg'
             and mass_path == root + '/contribution_quantity/value_literal'
             and amount is not None and Fraction(str(amount)) == Fraction(part['reference_amount_kg']) > 0
             and str(factor) == part[module + '_value_literal']
             and str(pointer(data, mass_path)) == part['recipe_mass_kg_per_m2'], error)
        contribution = Fraction(str(factor)) * Fraction(str(quantity['value_literal'])) / Fraction(str(amount))
        need(contribution == Fraction(part['contribution_kgCO2eq_per_reference_literal']), error)
        total += contribution
        roles.append(part['component_role'])
    need(('coverage' not in trace or trace['coverage'] == roles) and total == Fraction(trace['value_literal']), error)
    return trace['value_literal']


def validate_terminal_environment(document, records):
    """Bind every declared terminal operand to one Use in this archive."""
    from .standalone_material_codec_r7 import pointer
    need(type(document) is dict and set(document) == {'schema_version', 'entries'}
         and document['schema_version'] in ('col-r6-early-env-terminal/1.0', 'col-r6-early-env-terminal/1.1', 'col-r6-early-env-terminal/1.2', 'col-r6-early-env-terminal/1.3')
         and type(document['entries']) is list, 'TERMINAL_ENVIRONMENT_DOCUMENT_REQUIRED')
    expected = {(row['record_id'], row['record_version'], use['source_profile_id'], use['use_id']): row['data']
                for row in records for use in row['data']['Uses']}
    seen = set()
    for item in document['entries']:
        key = tuple(item[field] for field in ('record_id', 'record_version', 'source_profile_id', 'use_id'))
        need(key in expected and key not in seen, 'TERMINAL_ENVIRONMENT_OWN_USE_REQUIRED')
        seen.add(key)
        data = expected[key]
        need(type(item['limitations']) is list and all(type(s) is str and s for s in item['limitations'])
             and type(item['basis']) is list, 'TERMINAL_ENVIRONMENT_SOURCE_SCOPE_REQUIRED')
        for path in item['basis']:
            pointer(data, path)
        flow = item['reference_flow']
        need(flow['unit'] in ('m2', 'm3', 'kg', 't') and Decimal(flow['amount_literal']).is_finite()
             and Decimal(flow['amount_literal']) > 0, 'TERMINAL_ENVIRONMENT_NATIVE_FLOW_REQUIRED')
        uses_rule = document['schema_version'] != 'col-r6-early-env-terminal/1.0' and flow['unit'] == 'kg'
        need(('quantity_rule' in item) == uses_rule, 'TERMINAL_ENVIRONMENT_QUANTITY_RULE_REQUIRED_FOR_KG')
        if uses_rule:
            validate_quantity_rule(item['quantity_rule'], flow, data['profile'])
        partial = item['partial_C4']
        if partial is not None:
            need(not item['stages']['C4']['selected'] and partial['scope'] and partial['unit']
                 and str(pointer(data, partial['source_pointer'])) == partial['value_literal'],
                 'TERMINAL_ENVIRONMENT_PARTIAL_C4_SCOPE_REQUIRED')
        _validate_col_r6_early_estimates(item, data, pointer)
        if 'early_design_calculation' in item:
            need(document['schema_version'] == 'col-r6-early-env-terminal/1.2'
                 and 'early_design_C4_steel_only' in item, 'COL_KNOWN_CUMULATIVE_C4_SCHEMA_REQUIRED')
            validate_known_cumulative_c4(item, data, pointer)
        _validate_v16_initial_quotes(item, data, pointer)
        selected = item['selected_C_modules']
        need(selected in ([], ['C3'], ['C4'], ['C3', 'C4']), 'TERMINAL_ENVIRONMENT_MODULE_SET_REQUIRED')
        need(item['status'] in ('explicit', 'bounded_fixed_recipe', 'insufficient_source')
             and bool(selected) == (item['status'] != 'insufficient_source'),
             'TERMINAL_ENVIRONMENT_DECLARED_STATUS_REQUIRED')
        need(item['process_relationship'] == {0: None, 1: 'single', 2: 'distinct'}[len(selected)],
             'TERMINAL_ENVIRONMENT_DECLARED_RELATION_REQUIRED')
        need(set(item['stages']) == {'A1-A3', 'C3', 'C4'}, 'TERMINAL_ENVIRONMENT_STAGES_REQUIRED')
        for module, stage in {**item['stages'], 'D': item['D']}.items():
            need(type(stage['selected']) is bool and type(stage['values']) is list,
                 'TERMINAL_ENVIRONMENT_STAGE_REQUIRED')
            if module in ('C3', 'C4'):
                need(stage['selected'] == (module in selected), 'TERMINAL_ENVIRONMENT_SELECTION_CHANGED')
            scenarios = set()
            for row in stage['values']:
                scenario = row['scenario']
                need(scenario not in scenarios, 'TERMINAL_ENVIRONMENT_DUPLICATE_SCENARIO')
                scenarios.add(scenario)
                try:
                    value = Decimal(str(row['value_literal']))
                except InvalidOperation as error:
                    raise ValueError('TERMINAL_ENVIRONMENT_FACTOR_REQUIRED') from error
                location = row['source_pointer']
                need(not location.startswith('#') or document['schema_version'] == 'col-r6-early-env-terminal/1.3',
                     'TERMINAL_ENVIRONMENT_DECLARATION_POINTER_VERSION')
                need(value.is_finite() and str(declared_stage_source(item, data, module, location, pointer)) == row['value_literal'],
                     'TERMINAL_ENVIRONMENT_SOURCE_FACTOR_CHANGED')
            if stage['selected']:
                need(stage['selected_scenario'] in scenarios, 'TERMINAL_ENVIRONMENT_SELECTED_COLUMN_REQUIRED')
    need(seen == expected.keys(), 'TERMINAL_ENVIRONMENT_ALL_USES_REQUIRED')


def validate_published_early_estimate_uses(data):
    """Validate a publisher's bounded Use without replacing its original source specification."""
    error = 'INVALID_PUBLISHED_EARLY_ESTIMATE_USE'
    service = data['profile'].get('complete_installed_service') or {}
    pricing = service.get('early_estimate_pricing')
    declared = []
    for index, use in enumerate(data['Uses']):
        adopted = use.get('early_estimate_use')
        if adopted is None:
            continue
        need(type(adopted) is dict and adopted.get('schema_version') == 'mas-published-early-estimate-use/1.0'
             and adopted.get('applies_to') == ['environmental_reference_quantity','initial_installation_service'], error)
        bounds = adopted.get('thickness_range')
        need(type(bounds) is dict and set(bounds) == {'unit','minimum_literal','minimum_inclusive',
             'maximum_literal','maximum_inclusive'} and bounds['unit'] == 'm'
             and bounds['minimum_inclusive'] is True and bounds['maximum_inclusive'] is True, error)
        values = [bounds['minimum_literal'], bounds['maximum_literal']]
        need(all(type(v) is str and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', v) for v in values), error)
        need(Decimal(values[0]) > 0 and Decimal(values[1]) >= Decimal(values[0]), error)
        declared.append(index)
    if not declared:
        need(pricing is None, error)
        return
    need(len(declared) == 1 and type(pricing) is dict
         and pricing.get('kind') == 'fixed_original_service_Mittel_area_rate_over_accepted_early_estimate_range'
         and pricing.get('currency') == 'EUR' and pricing.get('native_unit') == 'm2'
         and pricing.get('billing_quantity') == 'actual_native_service_area'
         and pricing.get('no_thickness_price_scaling') is True
         and pricing.get('applicability_range_ref') == f'/data/Uses/{declared[0]}/early_estimate_use/thickness_range'
         and pricing.get('source_position') == data['profile']['source_fact_key'], error)
    rate = pricing.get('rate_literal')
    need(type(rate) is str and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', rate)
         and Decimal(rate) == Decimal(str(service['amount_eur'])), error)


def _materials(raw, manifest, rows, declarations, user_material):
    from .preparation_contexts import PORTABLE_CONTEXTS
    from .standalone_material_codec_r7 import pointer
    from .user_material_package_r1 import MANIFEST, PRODUCER, RECORDS as MATERIAL_ROWS, REVIEWS, UserMaterialInput

    need(type(user_material) is UserMaterialInput, 'POOL_ORIGINAL_USER_MATERIAL_INPUT_REQUIRED')
    need(set(declarations) <= {'schema_version', 'scopes', 'source_preparations', 'source_evidence_preparations', 'terminal_environment'}
         and declarations.get('schema_version') == DECLARATIONS
         and type(declarations.get('scopes')) is list and len(declarations['scopes']) == len(rows),
         'PORTABLE_MATERIAL_SCOPES_REQUIRED')
    inventory, reviews, record_refs = [], [], {}
    for index, (row, scope) in enumerate(zip(rows, declarations['scopes'], strict=True)):
        need(set(scope) == {'record_id', 'profile_ids', 'Use_ids', 'fields', 'claimed_reviews'}
             and scope['record_id'] == row['record_id'] and type(scope['fields']) is list,
             'PORTABLE_MATERIAL_EXACT_SCOPE_REQUIRED')
        data = row['data']
        identity = data['material_identity']
        record_ref = {key: row[key] for key in ('permanent_id', 'record_version', 'source_schema_version')}
        record_ref.update(producer_domain=PRODUCER, sha256=sha(canonical(row)))
        need(row['record_id'] not in record_refs, 'PORTABLE_MATERIAL_DUPLICATE_RECORD_ID')
        record_refs[row['record_id']] = record_ref
        data_sha = sha(canonical(data))
        fields = [{**field, 'value_sha256': sha(canonical(pointer(data, field['data_pointer'])))}
                  for field in scope['fields']]
        inventory.append(dict(material_identity=identity, record_id=row['record_id'],
                              json_pointer=f'/records/{index}', record_ref=record_ref))
        reviews.append(dict(material_identity=identity, record_ref=record_ref, data_sha256=data_sha,
            claimed_reviews=scope['claimed_reviews'], scope=dict(material_identity=identity, data_sha256=data_sha,
                profile_ids=scope['profile_ids'], Use_ids=scope['Use_ids'], fields=fields)))
    review_document = {'schema_version': REVIEWS, 'reviews': reviews}
    if 'terminal_environment' in declarations:
        review_document['terminal_environment'] = declarations['terminal_environment']
    if 'source_preparations' in declarations:
        entries = declarations['source_preparations']
        need(type(entries) is list and entries, 'PORTABLE_MATERIAL_PREPARATIONS_REQUIRED')
        review_document['preparation_contexts'] = {'schema_version': PORTABLE_CONTEXTS, 'entries': [
            {**entry, 'record_sha256': record_refs[entry['record_id']]['sha256']} for entry in entries]}
    if 'source_evidence_preparations' in declarations:
        need('source_preparations' not in declarations, 'PORTABLE_ONE_PREPARATION_CARRIER_REQUIRED')
        from .preparation_contexts import PreparationContexts, SCHEMA as EVIDENCE_CONTEXTS
        evidence = declarations['source_evidence_preparations']
        need(evidence.get('schema_version') == EVIDENCE_CONTEXTS
             and evidence.get('entries') and all(e['kind'] == 'recipe_representation' for e in evidence['entries']),
             'PORTABLE_RECIPE_EVIDENCE_CARRIER_REQUIRED')
        PreparationContexts(evidence, rows)
        review_document['preparation_contexts'] = evidence
    records = {'schema_version': MATERIAL_ROWS, 'records': rows}
    files = {'records.json': canonical(records), 'reviews.json': canonical(review_document)}
    original_manifest = dict(schema_version=MANIFEST, package_id=manifest['package_id'],
        package_version=manifest['package_version'], producer_domain=PRODUCER, purpose='source_data_transport_only',
        members=[_member(name, data) for name, data in sorted(files.items())], records=inventory)
    files['manifest.json'] = canonical(original_manifest)
    return user_material.prepare(raw, files=files, documents=(original_manifest, records, review_document))


def _removal(row, files):
    from .uploaded_service_package_r1 import REMOVAL

    need(set(row) == {'record_id', 'data', 'work_scope'}, 'PORTABLE_REMOVAL_RECORD_REQUIRED')
    record = row['data']
    work_scope = row['work_scope']
    need(type(work_scope) is dict and work_scope.get('schema_version') == 'mas-removal-source-work-scope/1.0'
         and work_scope.get('position') == record['source']['original_id']
         and type(work_scope.get('conditions')) is dict,
         'PORTABLE_REMOVAL_EXACT_WORK_SCOPE_REQUIRED')
    position = record['source']['original_id']
    price = record['price']
    need(POSITION.fullmatch(position) and record['schema_version'] == REMOVAL
         and price['source_position'] == position, 'PORTABLE_SIRADOS_POSITION_REQUIRED')
    need(work_scope['mittel'] == price['unit_net_price'] and work_scope['unit'] == price['native_unit'] == price['quantity_unit']
         and work_scope['title'] == record['label'] and work_scope['quantity'] == record['quantity_basis']
         and work_scope['includes'] == record['included'] and work_scope['excludes'] == record['excluded'],
         'PORTABLE_REMOVAL_PRICE_AND_SOURCE_SCOPE_CONFLICT')
    groups = work_scope['slot_sets']
    need(type(groups) is list and all(type(group) is list and group
         and all(type(role) is str and role for role in group) and len(set(group)) == len(group) for group in groups)
         and sorted({role for group in groups for role in group}) == sorted(record['sub_component_types']),
         'PORTABLE_REMOVAL_SOURCE_ROLE_CONFLICT')
    if record['uses']:
        _billable_removal_scope(record, work_scope)
    evidence = canonical(work_scope)
    checksum = sha(evidence)
    files['attachments/' + checksum] = evidence
    evidence_ref = {'record_id': 'SIRADOS:' + position, 'sha256': checksum, 'bytes': len(evidence)}
    need(set(price['billing']) == {'kind'} and 'source_refs' not in price
         and 'evidence_refs' not in record['source'], 'PORTABLE_REMOVAL_IMPORT_DERIVED_REFERENCES_REQUIRED')
    price['billing']['source_refs'] = [evidence_ref]
    price['source_refs'] = [evidence_ref]
    record['source']['evidence_refs'] = [evidence_ref]
    for use in record['uses']:
        need(not {'measurement_rule_ref', 'source_refs'} & use.keys(),
             'PORTABLE_REMOVAL_IMPORT_DERIVED_REFERENCES_REQUIRED')
        # The measurement scope is declared by the service and checked again
        # against actual materials, quantities and events by the original LCC path.
        use['measurement_rule_ref'] = evidence_ref
        use['source_refs'] = [evidence_ref]
        for condition in use['required_conditions']:
            need('source_refs' not in condition, 'PORTABLE_REMOVAL_IMPORT_DERIVED_REFERENCES_REQUIRED')
            condition['source_refs'] = [evidence_ref]
    return {'record_id': row['record_id'], 'data': record}


def _billable_removal_scope(record, work_scope):
    """Only claim the source's structured members, event scope and measured basis."""
    rule = record.get('applicability')
    need(type(rule) is dict and work_scope['scope'] == rule['scope'] and len(work_scope['slot_sets']) == 1,
         'PORTABLE_REMOVAL_LAYER_SCOPE_REQUIRED')
    stages, operations = work_scope['event_kinds'], work_scope['operations']
    need(type(stages) is list and stages and set(stages) <= {'replacement', 'terminal'}
         and type(operations) is list and operations and set(operations) <= {'demolition', 'disposal'}
         and set(operations) == set(record['price']['included_operations']), 'PORTABLE_REMOVAL_SOURCE_EVENT_SCOPE_CONFLICT')
    covered = work_scope['conditions']
    source_conditions = {'members': rule['members'], 'requirements': [
        dict(use_id=use['use_id'], use_version=use['use_version'], conditions=use['required_conditions'])
        for use in record['uses']]}
    if 'minimum_optional_members' in rule:
        source_conditions['minimum_optional_members'] = rule['minimum_optional_members']
    need(covered == source_conditions, 'PORTABLE_REMOVAL_SOURCE_CONDITIONS_CONFLICT')
    for use in record['uses']:
        need(set(use['allowed_event_kinds']) <= set(stages) and set(use['operations']) == set(operations),
             'PORTABLE_REMOVAL_SOURCE_EVENT_SCOPE_CONFLICT')


def _services(raw, manifest, rows, kind):
    from .uploaded_service_package_r1 import KINDS as SERVICE_KINDS, RECORDS as SERVICE_ROWS, SCHEMA as SERVICE_SCHEMA, prepare

    files = {}
    if kind == 'removal_disposal':
        rows = [_removal(row, files) for row in rows]
    else:
        for row in rows:
            for rate in row['data']['rates'].values():
                source = rate['source']
                need('evidence_refs' not in source and POSITION.fullmatch(source['original_id']),
                     'PORTABLE_SIRADOS_POSITION_REQUIRED')
                source['evidence_refs'] = []
    files['records.json'] = canonical({'schema_version': SERVICE_ROWS, 'records': rows})
    files['reviews.json'] = canonical({'schema_version': 'mas-service-package-reviews/1.0', 'reviews': []})
    key = 'kit_id' if kind == 'scaffolding' else 'service_id'
    manifest = dict(schema_version=SERVICE_SCHEMA, package_kind=kind, package_id=manifest['package_id'],
        package_version=manifest['package_version'], producer_domain='user_provided', record_schema=SERVICE_KINDS[kind],
        members=[_member(name, data) for name, data in sorted(files.items())], records=[dict(
            record_id=row['record_id'], permanent_id=row['data'][key], record_version=row['data']['version'],
            sha256=sha(canonical(row))) for row in rows])
    files['manifest.json'] = canonical(manifest)
    return prepare(raw, files=files)


RULES_SCHEMA = 'bim-mas-removal-rules/1.0'
RULE_SCHEMA = 'bim-mas-removal-rule/1.0'
_OPS = {'equals': 'equals', 'in': 'in', 'lte': 'at_most', 'gte': 'at_least', 'gt': 'greater_than'}
_MAS_COMPUTED_BASES = {
    'native_billing_scope_confirmed': ['frozen_native_measurement', 'reviewed_project_evidence'],
    'all_priced_members_exit': ['reviewed_project_evidence', 'frozen_native_measurement'],
    'covered_members_not_already_charged': ['reviewed_project_evidence', 'frozen_native_measurement']}


def _rule_clause(clause, target):
    need(set(clause) - {'boundary_note'} <= {'fact', 'op', 'value', 'unit'} and clause.get('op') in _OPS,
         'REMOVAL_RULE_CLAUSE_UNSUPPORTED')
    return {'expected': {'unit': clause.get('unit'), 'value': clause['value']}, 'fact': clause['fact'],
            'operator': _OPS[clause['op']], 'target': target}


def _rule_branches(block, target, subject):
    """A layer block -> list of alternative clause lists (an 'any' of 'all's). Thickness bounds on the
    layer itself go to its subject condition, as the portable records have always carried them."""
    plain, alternatives = [], [[]]
    for clause in block.get('all', []):
        if 'any' in clause:
            options = []
            for branch in clause['any']:
                options.append([_rule_clause(c, target) for c in branch.get('all', [])])
            alternatives = [a + o for a in alternatives for o in options]
        elif (clause.get('fact') == 'native/member_thickness' and clause.get('op') in ('lte', 'gte', 'gt')
              and subject is not None):
            key = 'maximum_thickness_m' if clause['op'] == 'lte' else 'minimum_thickness_m'
            need(key not in subject and clause.get('unit') == 'm', 'REMOVAL_RULE_THICKNESS_BOUND_UNSUPPORTED')
            subject[key] = clause['value']
            if clause['op'] == 'gt':
                subject['minimum_thickness_exclusive'] = True
        else:
            plain.append(_rule_clause(clause, target))
    if 'any' in block:
        alternatives = [a + [_rule_clause(c, target) for c in branch.get('all', [])]
                        for a in alternatives for branch in block['any']]
    return [plain + a for a in alternatives]


def _rule_row(rule, groups):
    """One bim-mas-removal-rule/1.0 rule -> the portable removal record the import path validates."""
    need(rule.get('schema_version') == RULE_SCHEMA and rule.get('cost_code') in ('C_DW', 'C_D', 'C_W'),
         'REMOVAL_RULE_SCHEMA_REQUIRED')
    rid, version, scope, price, app = rule['id'], rule['version'], rule['scope'], rule['price'], rule['applicability']
    need(re.fullmatch(r'(DW|D|W)-\d{3}-[A-Z]{2}-[A-Z]{2,5}', rid) is not None, 'REMOVAL_RULE_ID_FORMAT_REQUIRED')
    layers = list(dict.fromkeys([scope['primary_layer'], *scope['covers'], *scope['optional_layers']]))
    optional = set(scope['optional_layers'])
    use_id = rid + ':removal'
    work = sorted(scope['work'])
    quantity = scope['quantity']
    basis = quantity['source_basis']
    need(basis in ('source_native_measured', 'source_native_group_measured', 'explicit_project_approximation'),
         'REMOVAL_RULE_QUANTITY_BASIS_UNSUPPORTED')
    members, alternatives = [], [[]]
    for slot in layers:
        subject = {'grain': 'material_layer'}
        branches = _rule_branches(app['layers'].get(slot, {'all': []}), slot, subject)
        alternatives = [a + b for a in alternatives for b in branches]
        member = {'slot_id': slot, 'subject_condition': subject}
        if optional:
            member['required'] = slot not in optional
        members.append(member)
    for section, target in (('element', 'component'), ('work_scope', 'work_scope')):
        branches = _rule_branches(app[section], target, None)
        alternatives = [a + b for a in alternatives for b in branches]
    scope_rule = {'all': alternatives[0]} if len(alternatives) == 1 else {'any': [{'all': a} for a in alternatives]}
    allowed = ['frozen_native_measurement', 'reviewed_project_evidence']
    required = [{'allowed_evidence_bases': list(_MAS_COMPUTED_BASES[name]), 'condition_id': name,
                 'expected': {'unit': None, 'value': True}, 'operator': 'equals'}
                for name in rule['conditions']['mas_computed']]
    need(all(name in _MAS_COMPUTED_BASES for name in rule['conditions']['mas_computed']),
         'REMOVAL_RULE_CONDITION_CLASS_UNSUPPORTED')
    grain = 'sub_component' if len(layers) == 1 else 'sub_component_group'
    applicability = {'members': members, 'schema_version': 'mas-removal-scope-applicability/1.0', 'scope': grain}
    if optional:
        applicability.update(schema_version='mas-removal-scope-applicability/1.1', minimum_optional_members=1)
    unit = price['unit']
    period = price['price_period']
    month = re.search(r'(\d{2})/(\d{2})', period)
    exclusive = sorted(other for other in groups.get(rule.get('mutual_exclusion_group'), ()) if other != rid)
    included = list(rule['source_scope']['included'])
    data = {
        'applicability': applicability,
        'condition_rules': {'schema_version': 'mas-service-condition-rules/1.0', 'uses': [
            {'conditions': {}, 'scope': {'allowed_evidence_bases': allowed, 'rule': scope_rule},
             'use_id': use_id, 'use_version': version}]},
        'excluded': list(rule['source_scope']['excluded']), 'included': included,
        'label': price['title'], 'mutually_exclusive_services': exclusive, 'observation_only': False,
        'price': {'billing': {'kind': 'once'}, 'currency': 'EUR', 'excluded_operations': [],
                  'included_operations': work, 'native_unit': unit, 'net_basis': 'net', 'price_base_date': None,
                  'price_base_period': ('20%s-%s' % (month.group(2), month.group(1))) if month else None,
                  'price_basis': 'original_unadjusted', 'price_date_state': 'source_period_only',
                  'price_kind': 'unit_service_price', 'price_period_literal': period, 'price_region': None,
                  'quantity_unit': unit, 'review_binding_refs': [], 'schema_version': 'mas-lcc-service-price-fact/1.0',
                  'service_id': rid, 'service_version': version, 'source_amount_field': price['price_field'],
                  'source_observation_or_review_state': 'source_observation', 'source_position': price['sirados_position'],
                  'source_scope_notes': ['SIRADOS %s original %s. Rule %s (%s).' % (
                      price['sirados_position'], price['price_field'], rid, rule['cost_code'])],
                  'unit_net_price': price['mittel_eur'],
                  'unknown_operations': list(rule['source_scope'].get('unknown_operations', []))},
        'quantity_basis': basis, 'schema_version': 'mas-removal-disposal-service/1.0', 'service_id': rid,
        'source': {'name': 'SIRADOS', 'original_id': price['sirados_position'], 'version_or_period': period},
        'sub_component_types': layers,
        'uses': [{'allowed_event_kinds': list(scope['events']), 'allowed_purposes': ['main_lcc'],
                  'allowed_quantity_bases': ['explicit_project_approximation'] if basis == 'explicit_project_approximation'
                  else ['source_native_measured'], 'missing_inputs': [], 'operations': work,
                  'qualification_state': 'qualified_for_declared_use', 'required_conditions': required,
                  'schema_version': 'mas-canonical-lcc-service-use/1.0', 'service_id': rid, 'service_version': version,
                  'subject_conditions': [{'grain': 'service'}], 'use_id': use_id, 'use_version': version}],
        'version': version}
    work_scope = {'conditions': {'members': members, 'requirements': [
                      {'conditions': required, 'use_id': use_id, 'use_version': version}],
                      **({'minimum_optional_members': 1} if optional else {})},
                  'event_kinds': list(scope['events']), 'excludes': data['excluded'], 'includes': included,
                  'mittel': price['mittel_eur'], 'operations': work, 'position': price['sirados_position'],
                  'quantity': basis, 'schema_version': 'mas-removal-source-work-scope/1.0', 'scope': grain,
                  'slot_sets': [layers], 'title': price['title'], 'unit': unit}
    return {'record_id': rid, 'data': data, 'work_scope': work_scope}


def from_rules(files, manifest):
    """A removal-rules package (rules.json + mas-rule-vocabulary.json) -> portable manifest and files.

    The rules are the data; this only re-expresses each rule in the portable record the original
    import and LCC path validate. The vocabulary's fact rules must be the ones MAS interprets."""
    import json
    need(set(manifest) == {'schema_version', 'package_kind', 'package_id', 'package_version', 'vocabulary'}
         and manifest['schema_version'] == RULES_SCHEMA and manifest['package_kind'] == 'removal_disposal'
         and set(files) == {'manifest.json', 'rules.json', manifest['vocabulary']}, 'REMOVAL_RULES_PACKAGE_REQUIRED')
    rules = document(files['rules.json'])
    vocabulary = document(files[manifest['vocabulary']])
    from unified_assessment_r1.qualified_facts import vocabulary_supported
    need(vocabulary_supported(vocabulary), 'REMOVAL_RULE_VOCABULARY_NOT_SUPPORTED')
    need(type(rules.get('rules')) is list and rules['rules'], 'REMOVAL_RULES_REQUIRED')
    groups = {}
    for rule in rules['rules']:
        if rule.get('mutual_exclusion_group'):
            groups.setdefault(rule['mutual_exclusion_group'], []).append(rule['id'])
    rows = [_rule_row(rule, groups) for rule in rules['rules']]
    need(len({row['record_id'] for row in rows}) == len(rows), 'REMOVAL_RULE_ID_DUPLICATE')
    portable = {'schema_version': SCHEMA, 'package_kind': 'removal_disposal',
                'package_id': manifest['package_id'], 'package_version': manifest['package_version']}
    out = {'manifest.json': canonical(portable),
           'records.json': canonical({'schema_version': RECORDS, 'records': rows})}
    return out, portable


def prepare(raw, files, manifest, *, user_material):
    if manifest.get('schema_version') == RULES_SCHEMA:
        files, manifest = from_rules(files, manifest)
    kind = package_kind(manifest)
    allowed = {'manifest.json', 'records.json'}
    if kind == 'materials':
        allowed.add('declarations.json')
    need(set(files) == allowed, 'PORTABLE_PACKAGE_EXACT_JSON_MEMBERS_REQUIRED')
    documents = {name: document(files[name]) for name in sorted(allowed - {'manifest.json'})}
    check_json(manifest)
    for name, value in documents.items():
        if kind == 'materials' and name == 'records.json':
            _check_material_records(value)
        elif kind == 'materials' and name == 'declarations.json' and 'source_evidence_preparations' in value:
            from .preparation_contexts import PreparationContexts, SCHEMA as EVIDENCE_CONTEXTS
            evidence = value['source_evidence_preparations']
            need(evidence.get('schema_version') == EVIDENCE_CONTEXTS, 'PORTABLE_RECIPE_EVIDENCE_CARRIER_REQUIRED')
            PreparationContexts(evidence, documents['records.json']['records'])
            # Exact evidence documents are decoded and content-checked by the
            # existing holder. Its historical locators are never dereferenced.
            check_json({k:v for k,v in value.items() if k != 'source_evidence_preparations'})
        else:
            check_json(value)
    records = documents['records.json']
    need(set(records) == {'schema_version', 'records'} and records['schema_version'] == RECORDS
         and type(records['records']) is list and records['records']
         and all(type(row) is dict for row in records['records']), 'PORTABLE_PACKAGE_TYPED_RECORDS_REQUIRED')
    try:
        if kind == 'materials':
            return _materials(raw, manifest, records['records'], documents['declarations.json'], user_material)
        return _services(raw, manifest, records['records'], kind)
    except (KeyError, IndexError, TypeError, AttributeError) as error:
        raise ValueError('PORTABLE_PACKAGE_RECORD_STRUCTURE_INVALID') from error
