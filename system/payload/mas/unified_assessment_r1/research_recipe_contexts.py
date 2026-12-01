"""Mechanical projections of exact adopted recipe scopes, never project choices."""
from copy import deepcopy
from .canonical_env_evaluator import digest
from .canonical_preparation import need,number
from .canonical_source_fields import source_thickness
from .preparation_bindings import _signed_own_values

SUCCESSOR_SCHEMA = 'mas-signed-recipe-evidence-successor/1.0'
OWNER_RELATION_SCHEMA = 'mas-source-owner-recipe-representation/1.0'


def validate_recipe_representation_entries(contexts, rows, record_refs, terminal):
    """Validate each explicit evidence binding once through original intake."""
    from shared_evidence_pool_r1.normal3_library_r1 import physical_binding
    by_id = {r['record_id']:r for r in rows}
    entries = [e for e in contexts.entries.values() if e['kind'] == 'recipe_representation']
    checked = set()
    for entry in entries:
        row = by_id[entry['record_id']]
        uses = [u for u in row['data']['Uses'] if u['use_id'] == entry['use_id']]
        need(len(uses) == 1 and uses[0].get('source_recipe_evidence_entry_id') == entry['entry_id'],
             'RECIPE_SUCCESSOR_USE_ENTRY_BINDING_REQUIRED')
        use = uses[0]
        key = (entry['record_id'], entry['use_id'], entry['source_profile_id'])
        need(key not in checked, 'RECIPE_SUCCESSOR_DUPLICATE_USE_ENTRY')
        checked.add(key)
        binding = physical_binding(record_refs[entry['record_id']], row['data'], entry['source_profile_id'],
                                   entry['use_id'], use['canonical_slot_id'])
        matches = [t for t in terminal.get('entries', []) if t['record_id'] == entry['record_id']
                   and t['use_id'] == entry['use_id'] and t['source_profile_id'] == entry['source_profile_id']]
        need(len(matches) == 1, 'RECIPE_SUCCESSOR_EXACT_TERMINAL_REQUIRED')
        normalize_recipe_representation_context(representation=contexts.read(entry['bindings']['representation']),
            binding=binding, source_data=row['data'], terminal_declaration=matches[0],
            read_value=lambda ref: contexts.read_original(ref) if 'FileRef' in ref else contexts.read(ref))
    for row in rows:
        for use in row['data'].get('Uses', row['data'].get('technical_evidence', {}).get('selected_Uses', [])):
            if 'source_recipe_evidence_entry_id' in use:
                need((row['record_id'], use['use_id'], use['source_profile_id']) in checked,
                     'RECIPE_SUCCESSOR_DECLARED_EVIDENCE_MISSING')


def recipe_subject(binding, data):
    """Exact current subject, including the Use rather than only a product ID."""
    uses = [u for u in data['Uses'] if u['use_id'] == binding['qualified_Use_ref']['use_id']]
    need(len(uses) == 1 and data['material_identity'] == binding['library_identity']
         and data['material_identity']['permanent_object_id'] == binding['imported_record_ref']['permanent_id']
         and data['material_identity']['database_version'] == binding['imported_record_ref']['record_version']
         and uses[0]['source_profile_id'] == binding['source_profile_id']
         and uses[0]['canonical_slot_id'] == binding['canonical_slot_id'], 'RECIPE_SUCCESSOR_EXACT_SUBJECT_REQUIRED')
    return {**{k:deepcopy(binding[k]) for k in ('imported_record_ref','library_identity','source_profile_id','canonical_slot_id')},
            'use_id':uses[0]['use_id'], 'use_sha256':digest(uses[0]), 'data_sha256':digest(data)}


def _recipe_operands(environment, aliases=()):
    """Mechanical equality of original operands; labels and locators are not factors."""
    from .fixed_recipe_environment import constituent_role
    mapped = {(r['dataset_uuid'],r['dataset_version'],r['module'],r['original']):r['current'] for r in aliases}
    need(len(mapped) == len(aliases), 'RECIPE_SCENARIO_ALIAS_DUPLICATED')
    rows = []
    for row in environment['datasets']:
        quantity = row['contribution_quantity']
        modules = {}
        for module in ('A1-A3','C3','C4','D'):
            source = row['modules'][module]
            values = [(str(number(v['value_lexeme']).normalize()), mapped.get(
                (row['dataset_uuid'],row['dataset_version'],module,v['scenario']),v['scenario'])) for v in source['values']]
            modules[module] = {'values':values, 'missing_state':source['state'] if not values else None,
                               'native_unit':source['native_unit']}
        rows.append({'role':constituent_role(row['component_role']),
            **{k:row[k] for k in ('dataset_uuid','dataset_version','native_reference_unit')},
            'reference_amount':str(number(row['native_reference_amount_literal']).normalize()),
            'method':{k:row['method'][k] for k in ('indicator','method_uuid','method_version')},
            'quantity':{'value':str(number(quantity['value_literal']).normalize()),'unit':quantity['unit']}, 'modules':modules})
    need(len(rows) == 3 and len({row['role'] for row in rows}) == 3, 'RECIPE_SUCCESSOR_EXACT_CONSTITUENTS_REQUIRED')
    return sorted(rows, key=lambda row:row['role'])


def _recipe_quote_operands(service):
    from .typed_source_inputs import reference_recipe_quote
    quote = reference_recipe_quote(service)
    need(type(quote) is dict, 'RECIPE_SUCCESSOR_ORIGINAL_QUOTE_REQUIRED')
    return {'currency':quote['currency'], 'unit':quote['reference_base_native_unit'],
        'quantity':number(quote['reference_base_quantity_literal']),
        'rate':number(quote['reference_rate_eur_per_reference_native_unit_literal']),
        'total':number(quote['reference_recipe_total_eur_literal']),
        'tax_basis':quote.get('effective_net_tax_basis'),
        'rows':[(r['Source'],r['native_unit'],number(r['reference_quantity']),number(r['already_extended_amount']))
                for r in quote['declared_component_rows']]}


def normalize_recipe_representation_context(*, representation, binding, source_data, terminal_declaration, read_value):
    """Validate original signed evidence and a candidate Owner representation.

    read_value is the existing held-document provider. No file/archive access,
    signature creation, project choice, or legacy C3 projection enters arithmetic.
    """
    fields = {'schema_version','predecessor','current_subject','scenario_aliases','retained_claim_limits',
              'scope_decision_ref','current_terminal_sha256','owner_relation_ref'}
    need(type(representation) is dict and set(representation) == fields
         and representation['schema_version'] == SUCCESSOR_SCHEMA, 'RECIPE_SUCCESSOR_FIELDS_REQUIRED')
    def exact(ref):
        value = read_value(ref)
        need(digest(value) == ref['canonical_value_sha256'], 'RECIPE_SUCCESSOR_EVIDENCE_CHANGED')
        return value
    prior = representation['predecessor']
    need(type(prior) is dict and set(prior) == {'kind','binding','source_data_ref','arguments'}
         and prior['kind'] in ('signed_recipe','roof_recipe'), 'RECIPE_SUCCESSOR_PREDECESSOR_REQUIRED')
    old_data = exact(prior['source_data_ref'])
    old_binding = prior['binding']
    args = {key:exact(ref) for key,ref in prior['arguments'].items()}
    required = {'context_metadata','application_metadata'} if prior['kind'] == 'signed_recipe' else {'map_row','file_refs'}
    need(set(args) == required, 'RECIPE_SUCCESSOR_ORIGINAL_ARGUMENTS_REQUIRED')
    normalizer = normalize_signed_recipe_context if prior['kind'] == 'signed_recipe' else normalize_roof_recipe_context
    original = normalizer(binding=old_binding,source_data=old_data,read_value=exact,**args)
    subject = recipe_subject(binding,source_data)
    need(representation['current_subject'] == subject
         and old_binding['imported_record_ref']['permanent_id'] == binding['imported_record_ref']['permanent_id']
         and old_binding['qualified_Use_ref']['use_id'] == subject['use_id']
         and old_binding['source_profile_id'] == subject['source_profile_id']
         and old_binding['canonical_slot_id'] == subject['canonical_slot_id'], 'RECIPE_SUCCESSOR_SUBJECT_CHANGED')
    need(terminal_declaration['record_id'] == subject['imported_record_ref']['permanent_id']
         and terminal_declaration['record_version'] == subject['imported_record_ref']['record_version']
         and terminal_declaration['source_profile_id'] == subject['source_profile_id']
         and terminal_declaration['use_id'] == subject['use_id']
         and digest(terminal_declaration) == representation['current_terminal_sha256'],
         'RECIPE_SUCCESSOR_CURRENT_TERMINAL_CHANGED')
    # A new source decision is carried separately from the original signed
    # arithmetic scope. Reading either document does not create a signature.
    scope_decision = exact(representation['scope_decision_ref'])
    need(type(scope_decision) is dict and bool(scope_decision), 'RECIPE_SUCCESSOR_SCOPE_DECISION_REQUIRED')
    aliases = representation['scenario_aliases']
    need(type(aliases) is list and all(type(row) is dict and set(row) ==
        {'dataset_uuid','dataset_version','module','original','current'} for row in aliases), 'RECIPE_SCENARIO_ALIASES_REQUIRED')
    from .typed_source_inputs import normalize_environment
    current = normalize_environment(source_data['profile']['ENV_candidate'])
    need(_recipe_operands(original['normalized_environment'], aliases) == _recipe_operands(current),
         'RECIPE_SUCCESSOR_SCIENTIFIC_OPERANDS_CHANGED')
    recipe = source_data['profile']['ENV_candidate']['fixed_recipe']
    need(recipe['recipe_id'] == subject['imported_record_ref']['permanent_id']
         and recipe['recipe_version'] == subject['imported_record_ref']['record_version']
         and recipe['registered_thickness']['unit'] == 'm'
         and number(recipe['registered_thickness']['value_literal']) == number(original['registered_thickness_m'])
         and recipe['reference_output']['unit'] == 'm2'
         and recipe['reference_output']['quantity_basis'] == 'effective_area_times_declared_thickness_no_rebar_deduction'
         and number(recipe['reference_output']['value_literal']) ==
             _recipe_quote_operands(old_data['profile']['complete_installed_service'])['quantity'],
         'RECIPE_SUCCESSOR_REGISTERED_QUANTITY_CHANGED')
    need(_recipe_quote_operands(source_data['profile']['complete_installed_service']) ==
         _recipe_quote_operands(old_data['profile']['complete_installed_service']), 'RECIPE_SUCCESSOR_QUOTE_OPERANDS_CHANGED')
    limits = representation['retained_claim_limits']
    need(type(limits) is list, 'RECIPE_SUCCESSOR_CLAIM_LIMITS_REQUIRED')
    from shared_evidence_pool_r1.standalone_material_codec_r7 import pointer
    for limit in limits:
        need(type(limit) is dict and set(limit) == {'original_ref','current_pointer','current_value_sha256'},
             'RECIPE_SUCCESSOR_CLAIM_LIMIT_FIELDS_REQUIRED')
        exact(limit['original_ref'])
        need(digest(pointer(source_data,limit['current_pointer'])) == limit['current_value_sha256'],
             'RECIPE_SUCCESSOR_CLAIM_LIMIT_CHANGED')
    relation = exact(representation['owner_relation_ref'])
    expected = {'schema_version':OWNER_RELATION_SCHEMA, 'status':'candidate_preparation_only',
        'predecessor_sha256':digest(prior), 'current_subject':subject,
        'current_terminal_sha256':digest(terminal_declaration),
        'scope_decision_ref':deepcopy(representation['scope_decision_ref']),
        'original_scope_refs':original['source_refs'], 'scenario_aliases_sha256':digest(aliases),
        'retained_claim_limits_sha256':digest(limits), 'new_human_signature_created':False,
        'source_issuance':False, 'project_adoption':False}
    need(relation == expected, 'RECIPE_SUCCESSOR_EXACT_OWNER_RELATION_REQUIRED')
    return {'kind':'recipe_representation', 'status':'candidate_evidence_verified',
        **{key:deepcopy(binding[key]) for key in ('imported_record_ref','qualified_Use_ref','library_identity')},
        'source_refs':[deepcopy(representation['owner_relation_ref']),*deepcopy(original['source_refs'])],
        'current_subject':subject, 'original_signed_source_validated':True,
        'current_terminal_sha256':digest(terminal_declaration),
        'scope_decision_ref':deepcopy(representation['scope_decision_ref']),
        'legacy_numeric_projection_applied':False, 'source_issuance':False,
        'formal_project_admission':False, 'project_adopted':False}


def _declaration(binding,data,refs,roles,quantities,method,terminal):
    from .typed_source_inputs import normalize_environment
    from .fixed_recipe_environment import SCHEMA,ROLES
    env=data['profile']['ENV_candidate'];cost=data['profile']['complete_installed_service']
    sources=deepcopy(env['component_references'])
    need(len(sources)==3 and set(roles.values())==set(ROLES), 'BOUNDED_RECIPE_EXACT_THREE_ROLES_REQUIRED')
    thickness=source_thickness(data['profile']['physical'])
    need(thickness is not None and thickness.get('minimum_value_mm',thickness['value'])==
         thickness.get('maximum_value_mm',thickness['value']), 'BOUNDED_RECIPE_EXACT_REGISTERED_THICKNESS_REQUIRED')
    width=number(thickness['value'])/1000
    area=number(quantities['area_m2']);matrix=number(quantities['matrix_m3'])
    need(area>0 and width>0 and matrix==area*width,'BOUNDED_RECIPE_NO_REBAR_DEDUCTION_QUANTITY_REQUIRED')
    ref={'declaration_refs':deepcopy(refs)}
    boundaries=[]
    for source in sources:
        role=roles[source['component_role']];source['component_role']=role
        value,unit=(str(matrix),'m3') if role=='concrete_matrix' else (quantities['bar_kg' if role=='steel_bar' else 'mesh_kg'],'kg')
        source['contribution_quantity']={'value_literal':value,'unit':unit,'source_ref':ref}
        boundaries.append({'component_role':role,'dataset_uuid':source['dataset_uuid'],'dataset_version':source['dataset_version'],
            'modules':{'C3':{'included_activity_ids':[role+':selected-C3-stream'],
                'source_ref':ref,'source_scenario':source['modules']['C3'].get('scenario') or None,
                'handover':'Explicit selected early-design handover approximation; not source-proven separation.'}}})
    model={'schema_version':'mas-environment-source/1.0','datasets':sources,
        'fixed_recipe':{'schema_version':SCHEMA,'recipe_id':binding['imported_record_ref']['permanent_id'],
            'recipe_version':binding['imported_record_ref']['record_version'],
            'reference_output':{'value_literal':str(area),'unit':'m2',
                'quantity_basis':'effective_area_times_declared_thickness_no_rebar_deduction','source_ref':ref},
            'registered_thickness':{'value_literal':str(width),'unit':'m','source_ref':ref}},
        'terminal_declaration':{'scope':'whole_fixed_recipe','event_owner':'MAS_shared_replacement_schedule',
            'additional_constituent_terminal_events':False,'source_ref':ref,'selected_C_modules':['C3'],
            'process_relationship':'single','contributions':boundaries,
            'coverage_limit':'Matrix C4 is not declared. Steel C4 is a partial contribution, never whole-recipe C4.',
            'source_proven_handover':False}}
    return {'kind':'bounded_recipe_research',
        **{key:deepcopy(binding[key]) for key in ('imported_record_ref','qualified_Use_ref','library_identity')},
        'environment_sha256':digest(env),'cost_sha256':digest(cost),'source_refs':deepcopy(refs),
        'normalized_environment':normalize_environment(model),'registered_thickness_m':str(width),
        'method_interpretation':deepcopy(method),'terminal_model':deepcopy(terminal),
        'common_method_proven':False,'project_adopted':False}


def normalize_signed_recipe_context(*,context_metadata,application_metadata,binding,source_data,read_value):
    context,application,refs=_signed_own_values(context_metadata=context_metadata,application_metadata=application_metadata,
        binding=binding,source_data=source_data,read_value=read_value)
    need(context_metadata['context_group']=='RC24' and application['shared_proposed_context_sha256']==digest(context)
         and binding['imported_record_ref']['permanent_id'] in context['applies_only_to_IDs']
         and application['unchanged_current_Data']['data_sha256']==digest(source_data),
         'SIGNED_RECIPE_EXACT_CONTEXT_AND_OWN_DATA_REQUIRED')
    env=source_data['profile']['ENV_candidate'];quote=source_data['profile']['complete_installed_service']['reference_recipe_quote']
    need(application['existing_installed_quote']['canonical_value_sha256']==digest(quote), 'SIGNED_RECIPE_EXACT_QUOTE_REQUIRED')
    rows=quote['declared_component_rows'];quantities={'area_m2':quote['reference_base_quantity_literal']}
    from .fixed_recipe_environment import constituent_role
    roles={s['component_role']:constituent_role(s['component_role']) for s in env['component_references']}
    for source,declared in zip(env['component_references'],application['components_native_method_scenario_bindings']):
        need(digest(source)==declared['component_content']['canonical_value_sha256'], 'SIGNED_RECIPE_CONSTITUENT_CHANGED')
        if source['component_role']=='concrete_matrix':continue
        matches=[row for row in rows if row['Source']==source['Source']]
        need(len(matches)==1 and matches[0]['native_unit'] in ('kg','t'), 'SIGNED_RECIPE_OWN_STEEL_QUANTITY_REQUIRED')
        row=matches[0];q=number(row['reference_quantity'])*(1000 if row['native_unit']=='t' else 1)
        quantities['bar_kg' if roles[source['component_role']]=='steel_bar' else 'mesh_kg']=str(q)
    width=source_thickness(source_data['profile']['physical'])
    need(width is not None,'SIGNED_RECIPE_THICKNESS_REQUIRED')
    quantities['matrix_m3']=str(number(quantities['area_m2'])*number(width['value'])/1000)
    return _declaration(binding,source_data,refs,roles,quantities,
        {k:deepcopy(context[k]) for k in ('EW5_b148','RIVA19','mesh_all24')},context['terminal_model'])


def normalize_roof_recipe_context(*,map_row,file_refs,binding,source_data,read_value):
    """RF4 retains its own F02 and shared-model approval, separate from RC24."""
    need(map_row['record_id']==binding['imported_record_ref']['permanent_id']
         and map_row['data_sha256']==digest(source_data)
         and source_data['material_identity']==binding['library_identity']
         and binding['imported_record_ref']['record_version']==source_data['material_identity']['database_version'],
         'RF_RECIPE_EXACT_DATA_IDENTITY_REQUIRED')
    own=map_row['Own_application_scope'];refs=[];values=[]
    for key in ('actual_human_F02_binding_ref','signed_F02_value_ref','shared_model_ref'):
        row=own[key];ref={'FileRef':file_refs[row['FileRef_key']],'json_pointer':row['json_pointer'],
            'canonical_value_sha256':row['canonical_value_sha256']}
        value=read_value(ref);need(digest(value)==ref['canonical_value_sha256'],'RF_RECIPE_EXACT_APPROVAL_CHANGED')
        refs.append(ref);values.append(value)
    approval,value,model=values;env=source_data['profile']['ENV_candidate']
    need(approval['field']=='F02' and approval['value_sha256']==digest(value)
         and approval['Source']==value['Source']==map_row['Source']
         and value['shared_model_sha256']==digest(model)
         and digest(env['bounded_recipe_reference'])==own['operative_bounded_reference']['canonical_value_sha256'],
         'RF_RECIPE_OWN_SIGNED_SCOPE_REQUIRED')
    uses=[row for row in source_data['Uses'] if row['use_id']==binding['qualified_Use_ref']['use_id']]
    need(len(uses)==1 and uses[0]['canonical_slot_id']==value['own_slot']==binding['canonical_slot_id']
         and uses[0]['source_profile_id']==binding['source_profile_id'], 'RF_RECIPE_EXACT_OWN_USE_REQUIRED')
    for source in env['component_references']:
        facts=[row for row in model['factor_table'] if row['key']==source['component_role']]
        need(len(facts)==1,'RF_RECIPE_EXACT_COMPONENT_REQUIRED');fact=facts[0]
        need(fact['UUID']==source['dataset_uuid'] and fact['native_version']==source['dataset_version']
             and all(fact['factor_literals'][m]==source['modules'][m]['value_literal']
                and (fact['scenarios'][m] or None)==(source['modules'][m].get('scenario') or None)
                for m in ('A1-A3','C3','C4','D'))
             and fact['method_uuid']==source['method_uuid'] and fact['method_version']==source['method_version']
             and fact['factor_denominator']=={'amount_literal':source['native_reference_amount_literal'],'unit':source['native_reference_unit']},
             'RF_RECIPE_SOURCE_FACTOR_CHANGED')
    return _declaration(binding,source_data,refs,{value['matrix_factor_key']:'concrete_matrix','bar':'steel_bar','mesh':'steel_mesh'},
        value['reference_quantities'],model['method_interpretation'],model['terminal_mapping'])
