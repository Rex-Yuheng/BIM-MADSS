"""Explicit project adoption of existing method/preset definitions; no calculation."""
from copy import deepcopy
from .canonical_env_evaluator import SCHEMA, MODULES, SOURCE_MODULES, canonical, digest
from .canonical_preparation import need
from .canonical_lcc_contracts import METHOD, RELATIVE_PROFILE, PROJECT_PROFILE, RELATIVE_PROFILES, validate_record

SELECTION = 'mas-project-assessment-scenario-selection/1.0'
ADOPTION = 'mas-project-assessment-scenario-adoption/1.0'
VIEW = 'mas-project-assessment-scenario-adoption-view/1.0'
RESULT = 'mas-project-assessment-scenario-adoption-result/1.0'


def _owner(service):
    service._serial()
    owner = getattr(service, 'canonical_assessment', None)
    need(owner is not None, 'ORIGINAL_PROJECT_ASSESSMENT_OWNER_SCOPE_REQUIRED')
    owner.entry._same_original_store()
    return owner


def _scope(service):
    owner = _owner(service)
    session = owner._session()
    return {key: session[key] for key in ('project_id', 'assessment_session_id')}


def _method():
    # This descriptor names the existing implementation/schema, not new science.
    definition = {'implementation_schema': SCHEMA, 'study_period_years': 50,
        'initial_state': 'new_build_entering_service_at_year_0',
        'quantity_method': 'native_volume_times_intensity', 'included_modules': list(MODULES),
        'source_modules': list(SOURCE_MODULES), 'C_module_policy': 'at_least_one_applicable_module_source_resolved',
        'replacement_source_rule': 'A1-A3_plus_selected_C_modules',
        'replacement_quantity_rule': 'full_like_for_like_initial_quantity', 'D_separate': True,
        'claim_ceiling': 'early_design_screening_no_certification_or_candidate_admission'}
    return {'method_ref': {'implementation_schema': SCHEMA, 'definition_sha256': digest(definition)},
        'label': '50-year native-volume environmental screening', **definition}


def method_template(scope):
    scoped = {key: scope[key] for key in ('project_id','assessment_session_id')}
    return {'scenario_id': 'project-env-scenario:' + digest({'scope': scoped, 'method_ref': _method()['method_ref']}),
        'method_id': SCHEMA, 'study_period_years': 50, 'material_in_service_start_year': 0}


def _profiles():
    from standard_sensitivity_r1.profiles import list_standard_profiles
    from .canonical_lcc_family import canonical_standard_profile
    output = []
    for row in list_standard_profiles()['profiles']:
        value = canonical_standard_profile(row['profile_id'], row['profile_version'])
        if (value.get('profile_version') != '4.0' or value.get('time_basis') != 'relative_study_years'
                or value.get('assessment_scope') != 'new_design' or value.get('origin') != 'initial_installation'
                or value.get('study_period_years') != 50 or value.get('fixed_base') is not True
                or value.get('rate_basis') != 'nominal' or value.get('currency') != 'EUR'
                or value.get('tax_basis') != 'net' or not value.get('human_method_ref')):
            continue
        output.append({'profile_ref': {'profile_id': value['profile_id'], 'profile_version': value['profile_version'],
            'definition_sha256': digest(value)}, 'label': value['label'], 'definition': value,
            'limits': ['Explicit new-design relative-year0 research scenario; original Source quote periods remain provenance.',
                'No Source/Use qualification, complete B0, event coverage, cost allocation or certification is created.',
                'Detailed maintenance replaces matching estimated coverage; missing actual services remain unknown.']})
    return output


def _economic_profile(option):
    value = option['definition'];ref = option['profile_ref']
    profile = {'schema_version': PROJECT_PROFILE if 'project_rate_selection' in value else RELATIVE_PROFILE, 'profile_id': value['profile_id'], 'profile_version': value['profile_version'],
        'method_id': METHOD, 'study_period_years': 50, 'currency': 'EUR', 'rate_basis': value['rate_basis'],
        'annual_growth_rate': value['annual_growth_rate_lexeme'], 'annual_discount_rate': value['annual_discount_rate_lexeme'],
        'compounding': value['compounding'], 'year_fraction_basis': 'relative_study_years', 'valuation_date': None,
        'time_basis': 'relative_study_years', 'origin': 'initial_installation', 'assessment_scope': 'new_design',
        'valuation_study_year': '0', 'source_refs': [{'record_id': value['profile_id'] + '@' + value['profile_version'],
            'sha256': digest(value)}]}
    validate_record(profile, profile['schema_version'])
    return profile


def _eligible_profiles():
    available, unavailable = [], []
    for option in _profiles():
        try:
            _economic_profile(option)
        except ValueError as error:
            unavailable.append({**option, 'reason': 'EXISTING_REFERENCE_PROFILE_NOT_SUPPORTED_BY_PRIMARY_LCC_SCHEMA:' + str(error),
                'supported_scope': 'existing_standard_sensitivity_port_only', 'adoptable': False})
        else:
            available.append(option)
    return available, unavailable


def _definition(selection):
    method = _method()
    need(selection['method_ref'] == method['method_ref'], 'EXACT_SUPPORTED_PROJECT_ENV_METHOD_REQUIRED')
    ref = selection['economic_profile_ref'];option = None
    if ref is not None:
        from .project_rates import RATES, option as rate_option
        if type(ref) is dict and ref.get('schema_version') == RATES:
            return method, rate_option(ref)
        choices = [row for row in _eligible_profiles()[0] if row['profile_ref'] == ref]
        need(len(choices) == 1, 'EXACT_SUPPORTED_PROJECT_RELATIVE_PROFILE_REQUIRED')
        option = choices[0]
    return method, option


def validate_project_scenario_adoption(service, ref):
    owner = _owner(service);scope = _scope(service)
    need(type(ref) is dict and set(ref) == {'preparation_id', 'scope', 'input_sha256'} and ref['scope'] == scope,
        'PROJECT_SCENARIO_ADOPTION_EXACT_SCOPE_REQUIRED')
    with owner.entry.mutex:
        body = owner.entry.namespace.preparation(ref['preparation_id'], scope, ref['input_sha256'])
    need(digest(body) == ref['input_sha256'] and body['schema_version'] == ADOPTION and body['scope'] == scope,
        'PROJECT_SCENARIO_ORIGINAL_ADOPTION_HASH_OR_SCOPE_CHANGED')
    method, option = _definition(body['selection'])
    need(body['method_definition'] == method and body['profile_definition'] == (option['definition'] if option else None),
        'PROJECT_SCENARIO_VERSIONED_DEFINITION_CHANGED')
    # ENV identity excludes economics, so changing only rates cannot rerun ENV.
    scenario = method_template(scope)
    return {'schema_version': VIEW, 'adoption_ref': deepcopy(ref), 'scope': scope,
        'request_id': body['request_id'], 'original_command_sha256': body['original_command_sha256'],
        'scenario': scenario, 'method_ref': deepcopy(method['method_ref']),
        'economic_profile_ref': deepcopy(body['selection']['economic_profile_ref']),
        'economic_profile': _economic_profile(option) if option else None,
        'profile_definition': deepcopy(option['definition']) if option else None,
        'economic_gap_codes': [] if option else ['PROJECT_RELATIVE_YEAR0_ECONOMIC_PROFILE_NOT_SELECTED'],
        'original_store_persisted': True, 'ENV_called': False, 'ECO_called': False}


def project_scenario_options(service):
    owner = _owner(service);owner._permission('read_assessment')
    context = getattr(owner, 'context_view', None) or {}
    ref = context.get('assessment_scenario_adoption_ref')
    current = validate_project_scenario_adoption(service, ref) if ref is not None else None
    profiles, unavailable = _eligible_profiles()
    return {'schema_version': 'mas-project-assessment-scenario-options/1.0', 'scope': _scope(service),
        'ENV_methods': [_method()], 'economic_profiles': profiles, 'unavailable_profiles': unavailable, 'current_adoption': current,
        'selection_starts_calculation': False, 'advanced_numeric_override': False,
        'project_rate_selection': {'schema_version': 'mas-project-economic-rates/1.0',
            'annual_growth_rate': '0.03', 'annual_discount_rate': '0.03'},
        'economic_gap_codes': current['economic_gap_codes'] if current else ['PROJECT_50_YEAR_METHOD_SELECTION_REQUIRED'],
        'profile_eligibility': 'existing_relative_new_design_profiles_or_explicit_versioned_project_rate_selection'}


def freeze_analysis_scenario(service, profile_ref):
    """An explicit what-if selection uses the original writer without adopting project facts."""
    owner = _owner(service); owner._permission('analyze_assessment'); scope = _scope(service)
    selection = {'method_ref': _method()['method_ref'], 'economic_profile_ref': deepcopy(profile_ref)}
    method, option = _definition(selection)
    need(option is not None, 'REPORT_EXACT_ECONOMIC_PROFILE_REQUIRED')
    command = {'schema_version': 'mas-report-economic-selection/1.0', 'scope': scope, **selection}
    request = 'report-economic-selection:' + digest(command)
    body = {'schema_version': ADOPTION, 'scope': scope, 'selection': selection, 'method_definition': method,
        'profile_definition': deepcopy(option['definition']), 'request_id': request,
        'original_command_sha256': digest(command), 'adoption_basis': 'explicit_analysis_only_selection',
        'source_or_admission_qualification_created': False}
    sha = digest(body)
    ref = {'preparation_id': request, 'scope': scope, 'input_sha256': sha}
    with service.shared_broker.raw_bytes(len(canonical(body))), owner.entry.mutex:
        owner.entry.namespace.prepare(request, scope, sha, body)
    return validate_project_scenario_adoption(service, ref)


def adopt_project_scenario(service, command, *, prepare_successor=False):
    owner = _owner(service);owner._permission('capture_assessment');scope = _scope(service)
    request = command.get('request_id') if type(command) is dict else None
    same_scope = type(command) is dict and all(command.get(key) == scope[key] for key in scope)
    stable = type(request) is str and 0 < len(request) <= 256
    identity = 'project-scenario-adoption:' + digest({'scope': scope, 'request_id': request}) if stable else None
    try:
        need(type(command) is dict and set(command) == {'schema_version', 'request_id', 'project_id',
            'assessment_session_id', 'method_ref', 'economic_profile_ref'} and command['schema_version'] == SELECTION,
            'CLOSED_PROJECT_SCENARIO_SELECTION_REQUIRED')
        need(same_scope, 'PROJECT_SCENARIO_CURRENT_PROJECT_SESSION_MISMATCH')
        need(stable, 'PROJECT_SCENARIO_STABLE_REQUEST_ID_REQUIRED')
        selection = {key: deepcopy(command[key]) for key in ('method_ref', 'economic_profile_ref')}
        method, option = _definition(selection)
        publish = getattr(service, 'publish_assessment_scenario', None)
        need(callable(publish), 'PROJECT_SCENARIO_ORIGINAL_CONTEXT_PUBLICATION_NOT_BOUND')
    except (ValueError, KeyError, TypeError) as error:
        # A prior request may have saved despite a lost reply. Only original
        # namespace absence plus this pre-write boundary proves not_saved.
        if same_scope and stable:
            try:
                state = owner.entry.namespace.known_preparation_state(identity, scope, digest(command))
            except ValueError:
                raise error
            if state['state'] == 'NOT_STARTED':
                result = {'schema_version': RESULT, 'status': 'not_saved', 'request_id': request,
                    'original_command_sha256': digest(command), 'scope': scope, 'operation_outcome': 'settled',
                    'original_store_persisted': False, 'no_operation': {'phase': 'before_original_prepare',
                        'Store_written': False, 'original_request_known': False}, 'reason': str(error),
                    'ENV_called': False, 'ECO_called': False}
                service.project_scenario_publication = deepcopy(result)
                return result
        raise
    body = {'schema_version': ADOPTION, 'scope': scope, 'selection': selection, 'method_definition': method,
        'profile_definition': deepcopy(option['definition']) if option else None,
        'request_id': command['request_id'], 'original_command_sha256': digest(command),
        'adoption_basis': 'explicit_project_user_selection', 'source_or_admission_qualification_created': False}
    sha = digest(body)
    ref = {'preparation_id': identity,
        'scope': scope, 'input_sha256': sha}
    with service.shared_broker.raw_bytes(len(canonical(body))), owner.entry.mutex:
        owner.entry.namespace.prepare(ref['preparation_id'], scope, sha, body)
    summary = validate_project_scenario_adoption(service, ref)
    publication = publish(ref)
    result = {'schema_version': RESULT, 'status': 'adopted', 'request_id': command['request_id'], 'original_command_sha256': digest(command),
        'scope': scope, 'adoption_ref': ref, 'scenario': summary['scenario'],
        'economic_profile_ref': summary['economic_profile_ref'], 'original_store_persisted': True,
        'operation_outcome': 'settled', 'context_publication': publication, 'ENV_called': False, 'ECO_called': False}
    active = resolve_project_scenario(service)
    result['prepared_successor'] = (prepare_scenario_successor(service, summary)
        if prepare_successor and active['adoption_ref'] == ref else None)
    result['active_adoption_ref'] = deepcopy(active['adoption_ref'])
    service.project_scenario_publication = deepcopy(result)
    return result


def resolve_project_scenario(service, context_view=None, *, allow_unstored=False):
    owner = _owner(service)
    context = context_view if context_view is not None else getattr(owner, 'context_view', None) or {}
    ref = context.get('assessment_scenario_adoption_ref')
    if ref is None and allow_unstored:
        return {'scenario': method_template(_scope(service)), 'adoption_ref': None,
            'economic_profile': None, 'economic_gap_codes': ['PROJECT_RELATIVE_YEAR0_ECONOMIC_PROFILE_NOT_SELECTED']}
    need(ref is not None, 'PROJECT_50_YEAR_METHOD_SELECTION_REQUIRED')
    summary = validate_project_scenario_adoption(service, ref)
    if context.get('assessment_scenario') is not None:
        need(context['assessment_scenario'] == summary, 'PROJECT_SCENARIO_PUBLISHED_ADOPTION_CHANGED')
    return summary


def ensure_fixed_project_method(service):
    owner = _owner(service)
    context = getattr(owner, 'context_view', None) or {}
    if context.get('assessment_scenario_adoption_ref') is None:
        scope = _scope(service);method = _method()['method_ref']
        command = {'schema_version': SELECTION, **scope,
            'request_id': 'project-method-adopt:' + digest({'scope':scope,'method_ref':method}),
            'method_ref': method, 'economic_profile_ref': None}
        adopt_project_scenario(service, command, prepare_successor=False)
    return resolve_project_scenario(service)


def apply_project_adoption(prepared, summary):
    """Only versioned economic method operands change; Source facts never do."""
    prepared['project_scenario_adoption_ref'] = deepcopy(summary['adoption_ref'])
    prepared['project_economic_profile'] = deepcopy(summary['economic_profile'])
    prepared['project_economic_gap_codes'] = list(summary['economic_gap_codes'])
    family = prepared.get('project_lifecycle_source_input') or prepared.get('lifecycle_cost_input')
    if not family:
        return
    family = _restore_family(family)
    prepared['project_lifecycle_source_input'] = deepcopy(family)
    if summary['economic_profile'] is None:
        prepared['lifecycle_cost_input'] = None
        return
    original_profile = family.get('operands', {}).get('economic_profile')
    try:
        need(original_profile.get('schema_version') in RELATIVE_PROFILES, 'RELATIVE_PROJECT_PROFILE_REQUIRED')
        validate_record(original_profile, original_profile['schema_version'])
    except ValueError:
        prepared['lifecycle_cost_input'] = None
        prepared.setdefault('lifecycle_cost_gaps', []).append('PROJECT_PROFILE_REQUIRES_NEW_DESIGN_RELATIVE_LCC_TASK')
        return
    binding = family.get('source_binding') or {}
    if binding.get('kind') == 'original_shared_pool_task':
        from .canonical_lcc import dependencies
        if binding['consumed_dependencies_sha256'] != digest(dependencies(prepared)):
            prepared['lifecycle_cost_input'] = None
            prepared.setdefault('lifecycle_cost_gaps', []).append('PROJECT_CONTEXT_CHANGE_REQUIRES_REPREPARED_LCC_TASK')
            return
    maintenance = family.get('maintenance')
    family['project_profile_adoption'] = {'adoption_ref': deepcopy(summary['adoption_ref']),
        'original_economic_profile': deepcopy(original_profile), 'maintenance_present': maintenance is not None,
        'original_maintenance_profile': deepcopy(maintenance.get('profile')) if maintenance else None}
    family['operands']['economic_profile'] = deepcopy(summary['economic_profile'])
    if maintenance is not None:
        family['maintenance']['profile'] = deepcopy(summary['profile_definition'])
    prepared['lifecycle_cost_input'] = family


def _restore_family(family):
    original = deepcopy(family);binding = original.pop('project_profile_adoption', None)
    if binding is not None:
        original['operands']['economic_profile'] = deepcopy(binding['original_economic_profile'])
        if binding['maintenance_present']:
            original['maintenance']['profile'] = deepcopy(binding['original_maintenance_profile'])
    return original


def validate_project_profile_derivation(service, prepared, family):
    binding = family.get('project_profile_adoption')
    if binding is None:
        return family
    need(binding['adoption_ref'] == prepared['project_scenario_adoption_ref'], 'PROJECT_LCC_PROFILE_ADOPTION_CHANGED')
    summary = validate_project_scenario_adoption(service, binding['adoption_ref'])
    need(family['operands']['economic_profile'] == summary['economic_profile'] and summary['economic_profile'] is not None,
        'PROJECT_LCC_PROFILE_NOT_THE_EXPLICIT_ADOPTION')
    if binding['maintenance_present']:
        need(family['maintenance']['profile'] == summary['profile_definition'], 'PROJECT_MAINTENANCE_PRESET_CHANGED')
    return _restore_family(family)


def prepare_economic_variant(service, original, summary, *, include_candidate_ranges=True):
    """Reprepare economics using frozen facts; neither publish nor execute a domain."""
    owner = _owner(service)
    need(all(original['scope'].get(key) == value for key, value in summary['scope'].items()),
         'ECONOMIC_VARIANT_PROJECT_SESSION_MISMATCH')
    prepared = deepcopy(original)
    prepared['scenario'].update(summary['scenario'])
    apply_project_adoption(prepared, summary)
    from .normal_pool_lifecycle import prepare_normal_pool_lifecycle
    try:
        prepare_normal_pool_lifecycle(owner, prepared, summary)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        prepared['lifecycle_cost_input'] = None
        prepared['lifecycle_cost_preparation_gaps'] = ['LCC_NORMAL_POOL_TASK_LOCAL_GAP:' + str(error)]
    from .building_scaffold import _preparation, _selected_context_kit, prepare_work_package, prepare_construction_for_frozen_input
    task_ref = prepared['scenario'].pop('building_scaffold_work_package_task_ref', None)
    if task_ref is not None and summary['economic_profile'] is not None:
        task = deepcopy(_preparation(service, task_ref))
        selected, release = _selected_context_kit(prepared['project_context'])
        if (release is not None and task.get('scaffolding_release_ref') == release and task['selected_scaffold_kit_ref'] == selected
                and task['weeks'] == {'initial_installation': prepared['project_context']['context']['scaffold_installation_weeks'],
                    'replacement': prepared['project_context']['context']['scaffold_replacement_weeks']}):
            task['economic_profile'] = deepcopy(summary['economic_profile'])
            prepared['scenario']['building_scaffold_work_package_task_ref'] = prepare_work_package(service, task)
    if not prepared['scenario'].get('building_scaffold_work_package_task_ref'):
        prepare_construction_for_frozen_input(service, prepared)
    if include_candidate_ranges:
        from .imported_candidate_ranges import prepare_candidate_lifecycles
        prepare_candidate_lifecycles(owner, prepared, summary)
    from .domain_execution import domain_input
    need(domain_input(original, 'ENV') == domain_input(prepared, 'ENV'), 'PROJECT_ECONOMIC_CHANGE_MUST_PRESERVE_EXACT_ENV_INPUT')
    return prepared


def prepare_scenario_successor(service, summary):
    """Explicit selection can re-freeze an accepted snapshot; never recapture/run."""
    owner = _owner(service);current = getattr(owner, 'current', None)
    if current is None:
        return None
    with owner.entry.mutex:
        original = owner.entry.namespace.preparation(current['preparation_id'], current['scope'], current['input_sha256'])
    need(digest(original) == current['input_sha256'] and all(current['scope'][key] == summary['scope'][key] for key in summary['scope']),
        'PROJECT_SCENARIO_SUCCESSOR_ORIGINAL_SCOPE_REQUIRED')
    if original.get('project_scenario_adoption_ref') == summary['adoption_ref']:
        return deepcopy(current)
    context = original['ENV_context']
    need(context.get('schema_version') == SCHEMA and context.get('study_period_years') == 50 and
        context.get('quantity_method') == 'native_volume_times_intensity' and context.get('included_modules') == list(MODULES),
        'PROJECT_SCENARIO_EXISTING_ENV_METHOD_SCOPE_NOT_SUPPORTED')
    prepared = deepcopy(original)
    from .canonical_preparation import calculation_context
    from .component_assessment import COMPACT_CAPTURE
    from .project_source_choices import calculation_choice_index, component_calculation_context
    view = owner.context_view
    indexed = (calculation_choice_index(owner, view)
               if prepared['capture'].get('schema_version') == COMPACT_CAPTURE else None)
    prepared['project_context'] = calculation_context(component_calculation_context(view, prepared['scope'], indexed))
    from .domain_execution import domain_input
    prepared = prepare_economic_variant(service, prepared, summary)
    need(domain_input(original, 'ENV') == domain_input(prepared, 'ENV'), 'PROJECT_ECONOMIC_CHANGE_MUST_PRESERVE_EXACT_ENV_INPUT')
    prepared['project_scenario_derivation'] = {'source_preparation_ref': deepcopy(current),
        'adoption_ref': deepcopy(summary['adoption_ref']), 'same_BIM_snapshot': True,
        'unchanged_ENV_domain_input_sha256': digest(domain_input(original, 'ENV')), 'calculation_executed': False}
    sha = digest(prepared);ref = {'preparation_id':'canonical-assessment-preparation:' + sha,
        'scope': deepcopy(current['scope']), 'input_sha256': sha}
    authority = owner._permission('capture_assessment');owner._revalidate(prepared)
    with service.shared_broker.raw_bytes(len(canonical(prepared))), owner.entry.mutex:
        owner.entry.namespace.prepare(ref['preparation_id'], ref['scope'], sha, prepared)
        need(owner.entry.namespace.preparation(ref['preparation_id'],ref['scope'],sha) == prepared,
            'PROJECT_SCENARIO_SUCCESSOR_ORIGINAL_READBACK')
        head = owner.entry.namespace.assessment_head(owner._session(), compact=True)
        from .canonical_owner import append_assessment_head
        owner.head = append_assessment_head(owner, authority, ref, None, head)
        owner.current = deepcopy(ref)
    owner._publish(prepared, None)
    return ref
