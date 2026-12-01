"""Exact documentary terminal inputs, separate from actual project adoption."""
from copy import deepcopy
from .canonical_env_evaluator import digest
from .canonical_preparation import need, number


def at(value, path):
    for key in path.lstrip('/').split('/') if path else []:
        key = key.replace('~1','/').replace('~0','~')
        value = value[int(key)] if type(value) is list else value[key]
    return value


def _own_environment(binding, source_data):
    need(source_data['material_identity']==binding['library_identity']
         and source_data['material_identity']['permanent_object_id']==binding['imported_record_ref']['permanent_id']
         and source_data['material_identity']['database_version']==binding['imported_record_ref']['record_version'],
         'TERMINAL_EXACT_SOURCE_IDENTITY_REQUIRED')
    uses=[u for u in source_data['Uses'] if u['use_id']==binding['qualified_Use_ref']['use_id']]
    need(len(uses)==1 and uses[0]['source_profile_id']==binding['source_profile_id']
         and uses[0]['canonical_slot_id']==binding['canonical_slot_id'],'TERMINAL_EXACT_OWN_USE_REQUIRED')
    profile=at(source_data,uses[0]['profile_local_pointer'])
    env=profile.get('ENV_candidate') or profile.get('bounded_ENV') or {}
    return uses[0], env


def normalize_record_terminal_context(*, binding, source_data, route_id=None, terminal_scope=None):
    from .typed_source_inputs import documentary_terminal_offer, declared_terminal_routes, TERMINAL_SOURCE_LIMITED_SCHEMA
    use, env = _own_environment(binding, source_data)
    env_sha=digest(env)
    if terminal_scope is not None:
        need(type(terminal_scope) is dict and set(terminal_scope)=={
            'schema_version','environment_sha256','own_use_sha256','declaration'}
            and terminal_scope['schema_version']=='mas-terminal-source-offer/1.0'
            and terminal_scope['environment_sha256']==env_sha and terminal_scope['own_use_sha256']==digest(use),
            'TERMINAL_OFFER_EXACT_ENV_AND_OWN_USE_REQUIRED')
        declaration=terminal_scope['declaration']
        need(type(declaration) is dict and declaration.get('schema_version')==TERMINAL_SOURCE_LIMITED_SCHEMA
            and env.get('terminal_declaration') is None, 'TERMINAL_OFFER_EXACT_SOURCE_LIMITED_DECLARATION_REQUIRED')
        routes=declared_terminal_routes({**env,'terminal_declaration':declaration})
        need(len(routes)==1, 'TERMINAL_OFFER_ONE_EXPLICIT_SOURCE_ROUTE_REQUIRED')
        offer=routes[0]
        offer['source_refs'].append({'preparation_context_value_sha256':digest(terminal_scope),
            'own_use_sha256':terminal_scope['own_use_sha256']})
    elif route_id is None:
        offer=documentary_terminal_offer(env, legacy_reference=True)
    else:
        matches=[row for row in declared_terminal_routes(env) if row['scenario']==route_id]
        need(len(matches)==1,'TERMINAL_EXACT_DECLARED_ROUTE_REQUIRED')
        offer=matches[0]
    need(offer is not None,'TERMINAL_SUPPORTED_DOCUMENTARY_DECLARATION_REQUIRED')
    return _source_offer(offer, binding, use, env_sha)


def _source_offer(offer, binding, use, env_sha):
    return {**offer, **{key:deepcopy(binding[key]) for key in ('imported_record_ref','qualified_Use_ref','library_identity')},
        'environment_sha256':env_sha,'allowed_scenarios':[offer['scenario']],
        'source_refs':deepcopy(offer.get('source_refs',[]))+[{'imported_record_ref':deepcopy(binding['imported_record_ref']),
            'profile_pointer':use['profile_local_pointer'],'environment_sha256':env_sha}],
        'project_adopted':False}


def normalize_source_limited_terminal_context(*, terminal_scope, binding, source_data, read_value):
    need(type(terminal_scope) is dict, 'TERMINAL_OFFER_EXACT_SOURCE_LIMITED_DECLARATION_REQUIRED')
    offer=normalize_record_terminal_context(binding=binding,source_data=source_data,terminal_scope=terminal_scope)
    carried=[ref for ref in offer['source_refs'] if 'FileRef' in ref]
    need(bool(carried),'TERMINAL_OFFER_CARRIED_SOURCE_SCOPE_REQUIRED')
    for ref in carried:read_value(ref)
    return offer


def normalize_signed_terminal_relation_context(*, terminal_scope, binding, source_data, read_value):
    """Read the exact signed source relation carried with an unchanged material."""
    from .typed_source_inputs import declared_terminal_routes
    use, env = _own_environment(binding, source_data)
    env_sha = digest(env)
    need(type(terminal_scope) is dict and set(terminal_scope) == {
        'schema_version', 'environment_sha256', 'own_use_sha256', 'declaration', 'signed_evidence'}
        and terminal_scope['schema_version'] == 'mas-terminal-source-offer/1.1'
        and terminal_scope['environment_sha256'] == env_sha and terminal_scope['own_use_sha256'] == digest(use)
        and env.get('terminal_declaration') is None, 'TERMINAL_SIGNED_OFFER_EXACT_ENV_AND_OWN_REQUIRED')
    record = binding['imported_record_ref']
    use_ref = binding['qualified_Use_ref']
    need(use_ref.get('canonical_slot_id') == binding['canonical_slot_id'] == 'window_glazing'
         and use_ref.get('object_identity') == binding['library_identity'], 'TERMINAL_SIGNED_OFFER_EXACT_GLAZING_USE_REQUIRED')
    refs = terminal_scope['signed_evidence']
    need(type(refs) is dict and set(refs) == {'subject', 'reviews', 'human_event', 'record'}
         and all(type(ref) is dict and set(ref) == {'FileRef', 'json_pointer', 'canonical_value_sha256'}
             and ref['json_pointer'] == '' and type(ref['FileRef']) is dict
             and set(ref['FileRef']) == {'path', 'bytes', 'sha256'} for ref in refs.values()),
         'TERMINAL_SIGNED_OFFER_EXACT_EVIDENCE_REFS_REQUIRED')
    values = {name: read_value(ref) for name, ref in refs.items()}
    need(all(type(values[name]) is dict and digest(values[name]) == ref['canonical_value_sha256']
             for name, ref in refs.items()), 'TERMINAL_SIGNED_OFFER_EVIDENCE_CONTENT_CHANGED')
    baseline, subject, reviews, human = (values[key] for key in ('record', 'subject', 'reviews', 'human_event'))
    need(refs['record']['FileRef']['sha256'] == record['sha256'] == digest(baseline)
         and baseline.get('data') == source_data, 'TERMINAL_SIGNED_OFFER_EXACT_RECORD_CONTENT_REQUIRED')
    subject_members, review_rows, signed_item = subject.get('members'), reviews.get('reviews'), human.get('signed_item')
    need(reviews.get('schema_version') == 'fl02-exact-human-signed-terminal-source-decision-overlay/1.0'
         and reviews.get('subject_hash') == refs['subject']['FileRef']['sha256']
         and reviews.get('subject_id') == subject.get('document_id')
         and type(subject_members) is list and all(type(row) is dict for row in subject_members)
         and type(review_rows) is list and all(type(row) is dict for row in review_rows)
         and reviews.get('ordered_binding_sha256') == subject.get('ordered_members_sha256') == digest(subject_members)
         and reviews.get('direct_human_event') == refs['human_event']['FileRef']
         and type(human.get('message_id')) is str and bool(human['message_id'])
         and type(human.get('origin_thread_id')) is str and bool(human['origin_thread_id'])
         and type(signed_item) is dict and all(type(signed_item.get(key)) is str and signed_item[key]
             for key in ('questionItemId', 'answer')),
         'TERMINAL_SIGNED_OFFER_REVIEW_SUBJECT_OR_EVENT_CHANGED')
    members = [(i, row) for i, row in enumerate(subject_members) if row.get('material') == record]
    decisions = [row for row in review_rows if row.get('permanent_id') == record['permanent_id']]
    need(len(members) == len(decisions) == 1, 'TERMINAL_SIGNED_OFFER_UNIQUE_REVIEW_REQUIRED')
    index, member = members[0]
    decision = decisions[0]
    declaration = terminal_scope['declaration']
    addition = {'op': 'add', 'path': '/data' + use['profile_local_pointer'] + '/ENV_candidate/terminal_declaration',
                'value': declaration}
    need(member.get('own_use_id') == use['use_id'] and member.get('source_profile_id') == binding['source_profile_id']
         and member.get('own_use_sha256') == digest(use) and member.get('original_ENV_sha256') == env_sha
         and member.get('addition') == addition and decision.get('signed_application_delta_sha256') == digest(addition)
         and decision.get('signed_item_in_subject') == {'path': refs['subject']['FileRef']['path'],
             'json_pointer': '/members/' + str(index), 'value_sha256': digest(member)}
         and decision.get('decision') == 'approved_with_all_original_explicit_limits'
         and decision.get('actual_numeric_qualification') is False, 'TERMINAL_SIGNED_OFFER_EXACT_OWN_DECISION_REQUIRED')
    need(type(declaration) is dict and set(declaration) == {'schema_version', 'routes'}
         and declaration['schema_version'] == 'mas-terminal-source-routes/1.0', 'TERMINAL_SIGNED_OFFER_DUAL_ROUTE_REQUIRED')
    routes = declared_terminal_routes({**env, 'terminal_declaration': declaration})
    need(len(routes) == 1 and routes[0]['selected_C_modules'] == ['C3', 'C4']
         and routes[0]['process_relationship'] == 'distinct' and not routes[0]['known_zero_modules']
         and routes[0]['module_scenarios'] == {'C3': None, 'C4': None}
         and routes[0] == member.get('readback'), 'TERMINAL_SIGNED_OFFER_EXACT_DUAL_SCOPE_REQUIRED')
    offer = routes[0]
    offer['source_refs'].extend(deepcopy(refs[key]) for key in ('subject', 'reviews', 'human_event', 'record'))
    offer['source_refs'].append({'preparation_context_value_sha256': digest(terminal_scope),
         'own_use_sha256': digest(use)})
    return _source_offer(offer, binding, use, env_sha)


def normalize_terminal_context(*, map_row, file_refs, binding, source_data, read_value):
    row = map_row
    need(row['record_id'] == binding['imported_record_ref']['permanent_id']
         and row['current_record']['data_sha256'] == digest(source_data)
         and source_data['material_identity'] == binding['library_identity']
         and source_data['material_identity']['database_version'] == binding['imported_record_ref']['record_version'],
         'TERMINAL_EXACT_SOURCE_IDENTITY_REQUIRED')
    uses = [u for u in source_data['Uses'] if u['use_id'] == binding['qualified_Use_ref']['use_id']]
    need(len(uses) == 1 and uses[0]['use_id'] == row['own_use_id']
         and uses[0]['source_profile_id'] == binding['source_profile_id']
         and uses[0]['canonical_slot_id'] == row['slot'] == binding['canonical_slot_id']
         and digest(uses[0]) == row['old_613_scope']['Own']['canonical_value_sha256'],
         'TERMINAL_EXACT_OWN_USE_REQUIRED')
    env = source_data['profile']['ENV_candidate']
    old_env = deepcopy(env); old_env.pop('documentary_design_reference', None)
    need(digest(old_env) == row['old_613_scope']['ENV']['canonical_value_sha256'],
         'TERMINAL_ORIGINAL_ENV_CHANGED')
    refs = []
    for item in row['existing_approval_or_ordinary_gate'].values():
        if type(item) is not dict or 'FileRef_sha256' not in item:
            continue
        ref = {'FileRef':file_refs[item['FileRef_sha256']], 'json_pointer':item['pointer'],
               'canonical_value_sha256':item['value_sha256']}
        need(digest(read_value(ref)) == ref['canonical_value_sha256'], 'TERMINAL_OWN_EVIDENCE_CHANGED')
        refs.append(ref)
    need(refs, 'TERMINAL_OWN_EVIDENCE_REQUIRED')
    static = row['current_static_design_reference']
    value = at(source_data, static['Data_pointer'])
    need(value == static['value'] and digest(value) == static['value_H']
         and value['activated'] is False and row['actual_project_terminal_bound'] is False
         and value['D_separate'] is True, 'TERMINAL_DOCUMENTARY_SCOPE_REQUIRED')
    literals = {}
    for module, item in row['same_column_S2_source_literals'].items():
        literal = at(source_data, item['current_Data_pointer'])
        need(literal == item['current_literal'] and digest(literal) == item['current_literal_H']
             and value['stage_source_literals'][module] == literal, 'TERMINAL_SOURCE_LITERAL_CHANGED')
        literals[module] = literal
    need(set(literals) == {'C3','C4','D'} and number(literals['C3']) == 0
         and value['scenario'] == 'S2', 'TERMINAL_DECLARED_SAME_COLUMN_SCOPE_REQUIRED')
    # Single selected C4 is a supported project coverage choice. It does not
    # invent a signed distinct-process relationship for the two source columns.
    return {'kind':'terminal_scenario',
        **{key:deepcopy(binding[key]) for key in ('imported_record_ref','qualified_Use_ref','library_identity')},
        'environment_sha256':digest(env), 'source_refs':refs, 'allowed_scenarios':['S2'],
        'selected_C_modules':['C4'], 'process_relationship':'single',
        'coverage_basis':'Explicit project selection of source C4; source C3 zero retained separately.',
        'source_stage_literals':literals, 'application_conditions':deepcopy(row['applicable_conditions']),
        'source_scope':row['design_signature_coverage'], 'project_adopted':False}
