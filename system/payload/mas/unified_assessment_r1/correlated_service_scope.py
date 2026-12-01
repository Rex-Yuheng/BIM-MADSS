"""Exact correlated source-target projection for removal companion previews."""
from copy import deepcopy
from .numeric_comparison import compare_numeric_group, compare_conversion_boundary
from .canonical_env_evaluator import digest
from .canonical_preparation import need
from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal

TARGET = {'library_identity', 'record_ref', 'data_sha256', 'canonical_slot',
    'profile_id', 'profile_sha256', 'own_use_id', 'own_use_sha256'}


def _covering_width_matches(width_m, source_mm):
    from thickness_applicability import compare_source_thickness_bounds
    expected=float(decimal(source_mm)/1000)
    return width_m is not None and compare_source_thickness_bounds(float(decimal(width_m)),expected,expected)[0]


def target_binding(record_ref, data, *, profile_id, own_use_id, slot):
    from shared_evidence_pool_r1.normal3_library_r1 import physical_binding
    binding = physical_binding(record_ref, data, profile_id, own_use_id, slot)
    profile = data['profile']
    use = next(use for use in data['Uses'] if use['use_id'] == own_use_id)
    return {'library_identity': binding['library_identity'], 'record_ref': record_ref,
        'data_sha256': digest(data), 'canonical_slot': slot, 'profile_id': profile_id,
        'profile_sha256': digest(profile), 'own_use_id': own_use_id, 'own_use_sha256': digest(use)}


def validate_targets(rule):
    from .canonical_lcc_kernel import _refs
    from .canonical_pool_services import check_correspondence_identity
    rows = rule.get('target_branches')
    need(type(rows) is list and 0 < len(rows) <= 32
        and rule['scope_classification']['pricing_grain'] == 'material_layer'
        and rule['measurement']['native_unit'] == 'm2', 'LCC_CORRELATED_TARGETS_REQUIRED')
    observation=rule.get('source_observation_binding')
    _refs([rule['original_measurement_rule_ref']])
    if observation is None:
        _refs([rule['signed_review_ref'],rule['signed_subject_ref'], *(
            {'record_id':key,'sha256':rule[key]} for key in ('original_price_semantic_sha256','original_use_semantic_sha256'))])
    else:
        need('signed_review_ref' not in rule and 'signed_subject_ref' not in rule and len(rows)==1,
            'LCC_OBSERVED_SERVICE_CANNOT_CARRY_SIGNED_SCOPE')
        _refs([{'record_id':observation['relation_ref']['path'],'sha256':observation['relation_ref']['sha256']},
            {'record_id':'price','sha256':observation['price_sha256']}])
    seen = set()
    for branch in rows:
        target = branch['target']; scope = branch['physical_scope']
        refs = {'signed_branch_ref','scope_companion_ref'} if observation is None else {'source_observation_refs'}
        need(set(branch) == {'target','physical_scope'} | refs
            and type(target) is dict and set(target) == TARGET
            and target['canonical_slot'] in rule['scope_classification']['primary_roles']
            and all(type(target[key]) is str and target[key] for key in ('profile_id', 'own_use_id')),
            'LCC_EXACT_CORRELATED_TARGET_REQUIRED')
        _refs([{'record_id':key,'sha256':target[key]} for key in ('data_sha256','profile_sha256','own_use_sha256')])
        if observation is None:
            for key in refs:
                ref=branch[key];_refs([ref,{'record_id':ref['json_pointer'],'sha256':ref['value_sha256']}])
        else:
            need(branch['source_observation_refs']==observation['source_refs'],'LCC_OBSERVED_SERVICE_EVIDENCE_CHANGED')
        check_correspondence_identity({'frozen_identity': target['library_identity'],
            'current_material_record_sha256': target['record_ref']['sha256'], 'current_material_Data_sha256': target['data_sha256']},
            record_ref=target['record_ref'], library_identity=target['library_identity'], data_sha256=target['data_sha256'])
        key = digest(target)
        need(key not in seen, 'LCC_DUPLICATE_CORRELATED_TARGET')
        seen.add(key)
        if scope.get('kind') == 'fixed_igu':
            need(set(scope) == {'kind', 'build_up_mm', 'cavity_gas', 'min_area_m2', 'max_area_m2'}
                and type(scope['build_up_mm']) is list and len(scope['build_up_mm']) == 3
                and all(decimal(str(value)) > 0 for value in scope['build_up_mm'])
                and type(scope['cavity_gas']) is str and scope['cavity_gas']
                and 0 < decimal(scope['min_area_m2']) <= decimal(scope['max_area_m2']),
                'LCC_CORRELATED_IGU_SCOPE_INVALID')
        elif observation is None:
            need(scope.get('kind') == 'outgoing_linoleum'
                and set(scope) == {'kind', 'thickness_mm'} and decimal(scope['thickness_mm']) > 0,
                'LCC_CORRELATED_COVERING_SCOPE_INVALID')
        else:
            need(scope.get('kind')=='outgoing_floor_covering' and set(scope)=={'kind','material_class','form','thickness_mm',
                'affected_scope','source_form_lexeme','source_thickness_lexeme'} and decimal(scope['thickness_mm'])>0,
                'LCC_OBSERVED_COVERING_SCOPE_INVALID')


def _area_in_bounds(value, expected):
    return (compare_conversion_boundary(decimal(value), decimal(expected['min_area_m2']), 'at_least')
        and compare_conversion_boundary(decimal(value), decimal(expected['max_area_m2']), 'at_most'))


def selected_target(rule, objects, primary, binding, measurement):
    from .canonical_lcc_kernel import _refs
    need(len(primary) == 1 and len(binding['object_tokens']) == 1,
        'LCC_CORRELATED_ONE_PHYSICAL_TARGET_REQUIRED')
    token = primary[0]; obj = objects[token]; target = obj.get('correlated_material_target')
    source = obj['material_binding']
    need(type(target) is dict and all(target.get(key) == source[key]
        for key in ('library_identity', 'record_ref', 'data_sha256'))
        and target.get('canonical_slot') == obj['subject']['canonical_slot_id'],
        'LCC_CORRELATED_CURRENT_TARGET_NOT_BOUND')
    candidates = [row for row in rule['target_branches'] if row['target'] == target]
    need(len(candidates) == 1, 'LCC_CORRELATED_EXACT_TARGET_BRANCH_REQUIRED')
    branch = candidates[0]; expected = branch['physical_scope']
    supplied = binding.get('correlated_physical_scope')
    need(type(supplied) is dict and supplied.get('state') == 'known'
        and supplied.get('object_token') == token and supplied.get('source_refs')
        and supplied.get('evidence_basis') in ('frozen_native_measurement', 'reviewed_project_evidence',
            'explicit_project_declaration') and supplied.get('kind') == expected['kind']
        and supplied.get('joint_included_work_same_scope') is True,
        'LCC_CORRELATED_ACTUAL_WORK_SCOPE_NOT_BOUND')
    _refs(supplied['source_refs'])
    need(supplied.get('area_m2') is not None and compare_numeric_group([supplied['area_m2'],measurement['value']],relative_limit='0.001')['within_limit'],
        'LCC_CORRELATED_ACTUAL_AREA_MUST_MATCH_NATIVE_BILLING')
    if expected['kind'] == 'fixed_igu':
        build_up = supplied.get('build_up_mm')
        need(supplied.get('fixing') == 'fixed' and supplied.get('affected_scope') == 'igu_glass_only'
            and type(build_up) is list
            and [decimal(str(value)) for value in build_up] == [decimal(str(value)) for value in expected['build_up_mm']]
            and supplied.get('cavity_gas') == expected['cavity_gas'], 'LCC_CORRELATED_FIXED_IGU_REQUIRED')
        need(_area_in_bounds(measurement['value'], expected),
            'LCC_CORRELATED_IGU_AREA_OUTSIDE_SIGNED_BRANCH')
    else:
        thickness = supplied.get('thickness_mm')
        need(supplied.get('affected_scope') == 'outgoing_covering_only' and thickness is not None
            and decimal(thickness) == decimal(expected['thickness_mm'])
            and _covering_width_matches(obj['subject']['thickness_m'],expected['thickness_mm'])
            and (expected['kind']=='outgoing_linoleum' or all(supplied.get(key)==expected[key] for key in ('material_class','form'))),
            'LCC_CORRELATED_OUTGOING_COVERING_REQUIRED')
    return branch


def native_scope(branch, quantity, thickness_m):
    """Use the frozen affected face once and keep fixing/workset as project choices."""
    expected = branch['physical_scope']; area = quantity.get('area') or {}; value = area.get('si') or area
    lexeme = value.get('lexeme', value.get('value_lexeme'))
    if area.get('status') != 'available' or value.get('unit') != 'm2' or lexeme is None or decimal(lexeme) <= 0:
        return None
    if expected['kind'] == 'fixed_igu':
        actual = (quantity.get('declaration_ref') or {}).get('build_up_mm')
        if (quantity.get('grain') != 'window_glazing_assembly_declared_native_parameter' or actual is None
                or [decimal(str(item)) for item in actual] != [decimal(str(item)) for item in expected['build_up_mm']]
                or not _area_in_bounds(lexeme, expected)):
            return None
        return {'kind':'fixed_igu','area_m2':lexeme,'build_up_mm':deepcopy(actual),'fixing':'fixed',
            'cavity_gas':expected['cavity_gas'],'affected_scope':'igu_glass_only','joint_included_work_same_scope':True}
    if (quantity.get('grain') != 'element_material_aggregate' or len(quantity.get('native_layer_indices',[])) != 1
            or not _covering_width_matches(thickness_m,expected['thickness_mm'])):
        return None
    return {'kind':expected['kind'],'area_m2':lexeme,'thickness_mm':expected['thickness_mm'],
        'affected_scope':'outgoing_covering_only','joint_included_work_same_scope':True,
        **{key:expected[key] for key in ('material_class','form') if key in expected}}


def project_choice(instance, slot, service, branch, quantity, thickness_m, event_kind):
    physical = native_scope(branch, quantity, thickness_m)
    if physical is None:
        return None
    return {'instance_id':instance, 'slot_id':slot, 'event_kind':event_kind,
        'service_use_ref':deepcopy(service['pool_source_refs']['service_use']),
        'correspondence_sha256':digest(service['correspondence_table']),
        'target':deepcopy(branch['target']), 'native_quantity_sha256':digest(quantity), 'physical_scope':physical}


def saved_choice(prepared, slot, service, event_kind):
    context = prepared.get('project_context') or {}; extent = (context.get('context') or {}).get('lifecycle_event_scope') or {}
    choices = extent.get('correlated_service_scopes', [])
    saved_scope = (extent.get('accepted_model_ref') or {}).get('scope') or {}
    current_scope = (prepared['capture'].get('accepted_model_ref') or {}).get('scope') or {}
    # A recapture may change membership/order without changing this adopted work.
    # The exact target, quantity, service and event are still compared below.
    if (not choices or any(not saved_scope.get(key)
            or saved_scope[key] != current_scope.get(key) or saved_scope[key] != prepared['scope'].get(key)
            for key in ('project_id', 'assessment_session_id', 'native_document_unique_id', 'catalogue_ref'))
            or any(context.get(key) != current_scope.get(key) for key in ('project_id', 'assessment_session_id'))):
        return None
    instance = prepared['scope']['component_instance_id']; slot_id = slot['slot_id']; binding = slot['binding']
    matching = [branch for branch in service['companion_rule']['target_branches']
        if branch['target']['record_ref'] == binding['imported_record_ref']
        and branch['target']['canonical_slot'] == slot_id and branch['target']['profile_id'] == binding['source_profile_id']
        and branch['target']['own_use_id'] == binding['qualified_Use_ref']['use_id']]
    if len(matching) != 1:
        return None
    expected = project_choice(instance, slot_id, service, matching[0], slot['native_quantity'],
        slot['dimension_comparison']['actual_native_width']['lexeme'], event_kind)
    revision = context.get('revision_id')
    if expected is None or expected not in choices or type(revision) is not str or not revision.startswith('project-context:sha256:'):
        return None
    return expected, {'record_id':revision, 'sha256':revision.rsplit(':',1)[1]}
