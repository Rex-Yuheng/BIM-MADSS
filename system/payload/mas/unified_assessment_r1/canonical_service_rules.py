"""Bounded COL removal-rule DATA projection into original event/matcher inputs.

No expression language, name matching, quantity derivation or source selection.
Every condition is supplied by the original frozen BIM/Owner preparation.
"""
from copy import deepcopy
from .canonical_preparation import need
from .canonical_env_evaluator import digest
from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal
from fractions import Fraction
from .numeric_comparison import compare_conversion_boundary

SCHEMA = 'col-removal-disposal-rule-data/1.0-candidate'
CORRELATED_SCHEMA = 'col-removal-disposal-rule-data/1.1-candidate'
DIMENSIONS = {'thickness_mm':'material_layer','core_thickness_mm':'core_layer',
    'board_thickness_mm':'board_layer','insulation_thickness_mm':'insulation_layer',
    'source_compatible_wall_thickness_mm':'whole_wall','total_build_up_mm':'finish_build_up'}
FIELDS = set(DIMENSIONS) | {'component_id','material_class_id','system_class_id',
    'each_affected_patch_area_m2','full_plaster_scope_removed','actual_included_plaster_face_count',
    'board_layer_count','bedding_method','separate_MW_layer_scope_selected'}
SOURCE_CLASS_BASIS = 'imported_source_record_projection'
CONDITIONAL_MEMBERS_SCOPE = 'mas-removal-scope-applicability/1.1'


def scoped_removal_members(rule, subjects, exiting):
    """Select the entire supported role set for this actual exit event."""
    from .canonical_lcc_kernel import _subject_matches
    members = rule['members']
    names = {member['slot_id'] for member in members}
    if rule['scope']=='component' and names != subjects.keys():
        return None
    required, optional = [], []
    for member in members:
        slot = member['slot_id']
        matches = slot in exiting and slot in subjects and _subject_matches(subjects[slot], member['subject_condition'])
        if member.get('required', True):
            if not matches:
                return None
            required.append(slot)
        elif matches:
            optional.append(slot)
    if len(optional) < rule.get('minimum_optional_members', 0):
        return None
    return sorted(required + optional)


def uploaded_service_eligible(service):
    scaffold = service.get('uploaded_scaffold_projection')
    marker = scaffold or service.get('uploaded_removal_projection')
    if marker is None:
        return False
    fact, use = service['price_fact'], service['service_use']
    schema = ('mas-uploaded-scaffold-price-projection/1.0' if scaffold else
              'mas-uploaded-removal-price-projection/1.0')
    ref = marker.get('kit_ref' if scaffold else 'record_ref') or {}
    return (marker.get('schema_version') == schema
            and ref.get('source_schema_version') == ('mas-scaffold-kit/1.1' if scaffold else 'mas-removal-disposal-service/1.0')
            and type(marker.get('release_ref')) is dict
            and marker.get('price_fact_semantic_sha256') == digest(fact)
            and marker.get('service_use_semantic_sha256') == digest(use)
            and fact.get('price_basis') == 'original_unadjusted'
            and use.get('qualification_state') == 'qualified_for_declared_use')


def source_classification_provenance(service, objects, tokens):
    """Exact unreviewed source projection, never a project review or adoption."""
    need(internal_data_eligible(service), 'LCC_RULE_CLASSIFICATION_EXACT_INTERNAL_SOURCE_REQUIRED')
    use_ref = service['pool_source_refs']['service_use']
    rows = [row for row in service['internal_service_data_binding']['source_records'] if row['record_ref'] == use_ref]
    need(len(rows) == 1, 'LCC_RULE_CLASSIFICATION_SOURCE_VALIDATION_REQUIRED')
    source = rows[0]
    evidence = [row for row in service.get('source_evidence', []) if row.get('record_ref') == use_ref]
    need(len(evidence) == 1 and evidence[0]['validation_ref'] == source['validation_ref']
        and evidence[0]['evidence_maturity'] == 'source_observation'
        and evidence[0]['formal_review_status'] == 'not_independently_verified'
        and evidence[0]['scientific_review_claimed'] is False,
        'LCC_RULE_CLASSIFICATION_SOURCE_MATURITY_REQUIRED')
    projected = {}
    from .canonical_pool_services import check_correspondence_identity
    for token in tokens:
        material = objects[token]['material_binding']
        matches = [row for row in service['correspondence_table']['rows'] if row['frozen_identity'] == material['library_identity']]
        need(len(matches) == 1, 'LCC_RULE_CLASSIFICATION_EXACT_SOURCE_ROW_REQUIRED')
        row = check_correspondence_identity(matches[0], record_ref=material['record_ref'],
            library_identity=material['library_identity'], data_sha256=material['data_sha256'])
        projected[token] = {'material_binding': deepcopy(material), 'correspondence_row_sha256': digest(row)}
    return {'schema_version': 'mas-imported-service-classification-projection/1.0',
        'record_ref': deepcopy(use_ref), 'validation_ref': deepcopy(source['validation_ref']),
        'validation_rule': source['validation_rule'], 'source_member_role': 'material_correspondence',
        'correspondence_document_semantic_sha256': digest(service['correspondence_table']),
        'projected_materials': projected, 'source_evidence': deepcopy(evidence),
        'independent_review_created': False, 'project_adoption_created': False}


def validate_rule(rule, *, allow_correlated=False):
    correlated = allow_correlated and rule.get('schema_version') == CORRELATED_SCHEMA
    need((rule.get('schema_version') == SCHEMA or correlated) and type(rule.get('match_all')) is list
        and (0 if correlated else 1) <= len(rule['match_all']) <= 32,
        'LCC_UNSUPPORTED_COMPANION_RULE')
    if correlated:
        from .correlated_service_scope import validate_targets
        validate_targets(rule)
    else:
        need('target_branches' not in rule, 'LCC_UNSUPPORTED_COMPANION_RULE')
    need(rule['scope_classification']['pricing_grain'] in ('material_layer','whole_wall','complete_system')
        and set(rule['allowed_event_kinds']) <= {'replacement','terminal'}
        and rule['measurement']['method'] == 'provided_compatible_native_quantity_once'
        and rule['measurement']['native_unit'] in ('m2','m3')
        and rule['nonoverlap']['charge_group'] == 'joint_demolition_disposal'
        and rule['nonoverlap']['no_terminal_installation'] is True,
        'LCC_UNSUPPORTED_COMPANION_MEASUREMENT_OR_EVENT')
    need(all(rule['exiting_coverage'].get(key) is True for key in (
        'all_priced_members_must_exit','require_same_event_workzone_and_system',
        'unknown_or_retained_member_not_treated_as_outgoing','no_unselected_or_fictional_layer_created')),
        'LCC_UNSUPPORTED_COMPANION_COVERAGE_POLICY')
    for item in rule['match_all']:
        need(set(item) == {'field','operator','expected'} and item['field'] in FIELDS
            and item['operator'] in ('equals','at_most','at_least','greater_than'),
            'LCC_UNSUPPORTED_COMPANION_PREDICATE')
        if item['operator'] != 'equals':decimal(item['expected'])


def _actual(field, value, tokens, objects):
    from .canonical_lcc_kernel import _refs
    measured_tokens=set(tokens)
    roles={'core_thickness_mm':'external_wall_core_structure','insulation_thickness_mm':'external_wall_insulation',
        'board_thickness_mm':'external_wall_interior_finish','total_build_up_mm':'external_wall_interior_finish'}
    if field in roles:
        measured_tokens={token for token in tokens if objects[token]['subject'].get('canonical_slot_id')==roles[field]}
    need(type(value) is dict and value.get('state') == 'known' and value.get('source_refs')
        and (value.get('evidence_basis') in ('frozen_native_measurement','reviewed_project_evidence','explicit_project_declaration')
            or field in ('material_class_id','system_class_id') and value.get('evidence_basis') == SOURCE_CLASS_BASIS)
        and measured_tokens and set(value.get('object_tokens',[])) == measured_tokens,
        'LCC_RULE_ACTUAL_CONDITION_NOT_BOUND:'+field)
    _refs(value['source_refs'])
    if field in DIMENSIONS:
        need(value.get('grain') == DIMENSIONS[field] and value.get('unit') in ('mm','m'),
            'LCC_RULE_THICKNESS_GRAIN_OR_UNIT_MISMATCH:'+field)
        return decimal(value['value']) * (1000 if value['unit'] == 'm' else 1)
    if field == 'each_affected_patch_area_m2':
        patches = value.get('patches')
        need(value.get('unit') == 'm2' and type(patches) is list and patches
            and all(type(row) is dict and row.get('patch_id') and row.get('source_refs')
                and row.get('unit') == 'm2' for row in patches)
            and len({row['patch_id'] for row in patches}) == len(patches), 'LCC_RULE_ACTUAL_PATCHES_REQUIRED')
        for patch in patches:_refs(patch['source_refs'])
        return [decimal(row['value']) for row in patches]
    need(value.get('unit') is None,'LCC_RULE_CONDITION_UNIT_MISMATCH:'+field)
    return value['value']


def project_rule(*,task,objects,service,event_kind,event_id,tokens):
    """Return exact named evidence/measurement or a local gap; never default true."""
    rule = service['companion_rule']; use = service['service_use']
    correlated = correlated_provisional_eligible(service)
    validate_rule(rule, allow_correlated=correlated)
    if event_kind not in rule['allowed_event_kinds'] or rule['pending_inputs']:
        return None, 'LCC_RULE_EVENT_OR_MEASUREMENT_PENDING'
    candidates = [row for row in task.get('condition_bindings',[]) if row.get('use_id') == use['use_id']
        and row.get('use_version') == use['use_version'] and row.get('event_id') == event_id
        and set(row.get('object_tokens',[])) == set(tokens)]
    if len(candidates) != 1:
        if not candidates:
            reasons={reason for row in task.get('normalized_service_event_coverage_missing',[])
                if row.get('event_id')==event_id and row.get('event_kind')==event_kind
                and row.get('rule_ref')==service.get('companion_rule_ref')
                and set(row.get('object_tokens',[]))==set(tokens) for reason in row.get('reason_codes',[])}
            if len(reasons)==1:return None,next(iter(reasons))
        return None,'LCC_RULE_EXACT_OWNER_EVENT_BINDING_REQUIRED'
    binding = candidates[0]; scope = task['freeze_ref']
    scenario=task.get('scenario_ref')
    if (type(scenario) is not dict or set(scenario)!={'preparation_id','scope','input_sha256'}
        or binding.get('scenario_ref')!=scenario or not scenario.get('preparation_id')
        or type(scenario.get('input_sha256')) is not str or len(scenario['input_sha256'])!=64
        or any(char not in '0123456789abcdef' for char in scenario['input_sha256'])
        or any(scenario['scope'].get(key)!=scope.get(key) for key in ('project_id','assessment_session_id'))):
        return None,'LCC_RULE_EXPLICIT_SAVED_SCENARIO_REQUIRED'
    for field in ('project_id','assessment_session_id','component_instance_id'):
        if not scope.get(field) or binding.get(field) != scope[field]:return None,'LCC_RULE_EVENT_SCOPE_MISMATCH'
    if (binding.get('input_snapshot_id') != task.get('input_snapshot_id') or not task.get('input_snapshot_id')
        or binding.get('event_kind') != event_kind or not binding.get('workzone_id')
        or not binding.get('coverage_partition_id') or not binding.get('source_refs')):
        return None,'LCC_RULE_EVENT_SCOPE_MISMATCH'
    if (binding.get('pricing_grain') != rule['scope_classification']['pricing_grain']
        or set(binding.get('covered_member_ids',[])) != set(tokens)
        or set(binding.get('outgoing_batch_ids',{})) != set(tokens)):
        return None,'LCC_RULE_EXACT_PRICED_COVERAGE_REQUIRED'
    expected_batches = task['terminal_batches'] if event_kind == 'terminal' else next((row.get('outgoing_batch_ids',{})
        for row in task['workpacks'] if row.get('event',{}).get('event_id') == binding.get('shared_schedule_event_id')
        and set(tokens) <= set(row['objects'])),{})
    if any(not expected_batches.get(token) or binding['outgoing_batch_ids'][token] != expected_batches[token] for token in tokens):
        return None,'LCC_RULE_EXACT_LAST_OR_EXITING_BATCH_REQUIRED'
    if event_kind == 'replacement' and not any(0 < decimal(str(row['event']['year'])) < 50
        and row.get('event',{}).get('event_id') == binding.get('shared_schedule_event_id') for row in task['workpacks']):
        return None,'LCC_RULE_QUALIFIED_REPLACEMENT_EVENT_REQUIRED'
    # The exact material content and declared class were joined once at source
    # resolution. No DB1 short ID, title or class-name guess can create this join.
    joined = service['material_correspondences']
    if any(token not in joined for token in tokens):return None,'LCC_RULE_EXACT_MATERIAL_CORRESPONDENCE_REQUIRED'
    from .canonical_pool_services import check_correspondence_identity
    for token in tokens:
        source=objects[token].get('material_binding')
        if source is None:return None,'LCC_RULE_EXACT_MATERIAL_CORRESPONDENCE_REQUIRED'
        check_correspondence_identity(joined[token],record_ref=source['record_ref'],
            library_identity=source['library_identity'],data_sha256=source['data_sha256'])
        if joined[token] not in service['correspondence_table']['rows']:
            return None,'LCC_RULE_CORRESPONDENCE_SOURCE_ROW_CHANGED'
    roles = {objects[token]['subject'].get('canonical_slot_id') for token in tokens}
    coverage = rule['exiting_coverage']
    required = set(coverage['required_roles']) | {row['role'] for row in coverage['included_residuals'] if row['mandatory']}
    allowed = required | {row['role'] for row in coverage['included_residuals']}
    if not required <= roles or not roles <= allowed:return None,'LCC_RULE_REQUIRED_OR_UNPRICED_MEMBER_SCOPE'
    primary=[token for token in tokens if objects[token]['subject']['canonical_slot_id'] in
        rule['scope_classification']['primary_roles']]
    if not primary or any(rule['rule_id'] not in joined[token].get('rule_candidates',[]) for token in primary):
        return None,'LCC_RULE_CURRENT_CORRESPONDENCE_ROUTE_NOT_DECLARED'
    for token in set(tokens)-set(primary):
        row=joined[token]
        if not any(item['role']==row['canonical_slot_id']
            and item['material_class_id']==row['semantic_attributes'].get('material_class_id')
            for item in coverage['included_residuals']):return None,'LCC_RULE_UNPRICED_RESIDUAL_CLASS'
    if len({objects[token]['subject'].get('system_token') for token in tokens}) != 1 or any(
        not objects[token]['subject'].get('system_token') for token in tokens):return None,'LCC_RULE_SAME_SYSTEM_REQUIRED'
    conditions = {}
    try:
        for index,item in enumerate(rule['match_all']):
            field = item['field']; supplied = binding.get('fields',{}).get(field)
            if supplied is None:return None,'LCC_RULE_ACTUAL_CONDITION_NOT_BOUND:'+field
            if supplied.get('evidence_basis') == SOURCE_CLASS_BASIS:
                need(field in ('material_class_id','system_class_id')
                    and supplied.get('source_projection') == source_classification_provenance(service, objects, primary)
                    and {'record_id': service['pool_source_refs']['service_use']['permanent_id'] + '@' +
                        service['pool_source_refs']['service_use']['record_version'],
                        'sha256': service['pool_source_refs']['service_use']['sha256']} in supplied.get('source_refs', []),
                    'LCC_RULE_CLASSIFICATION_SOURCE_PROJECTION_CHANGED')
            actual = _actual(field,supplied,tokens,objects); expected = item['expected']; operator = item['operator']
            if field in ('material_class_id','system_class_id'):
                if not primary or any(joined[token]['semantic_attributes'].get(field) != actual for token in primary):
                    return None,'LCC_RULE_DECLARED_CLASS_MISMATCH'
            if field == 'component_id' and any(joined[token]['semantic_attributes'].get('component_id') != actual
                or joined[token].get('canonical_slot_id') != objects[token]['subject']['canonical_slot_id']
                for token in tokens):return None,'LCC_RULE_DECLARED_SLOT_MISMATCH'
            if operator == 'equals':
                accepted = type(actual) is type(expected) and actual == expected
            else:
                values = actual if type(actual) is list else [actual if type(actual) is Fraction else decimal(str(actual))]
                expected = decimal(expected)
                native_conversion = supplied['evidence_basis'] == 'frozen_native_measurement' and (
                    field in DIMENSIONS or field == 'each_affected_patch_area_m2')
                if native_conversion:
                    scale = 1000 if field in DIMENSIONS and supplied['unit'] == 'm' else 1
                    accepted = all(compare_conversion_boundary(value, expected, operator, native_scale=scale)
                        for value in values)
                else:
                    accepted = all(value <= expected if operator == 'at_most' else value >= expected
                        if operator == 'at_least' else value > expected for value in values)
            key = rule['rule_id']+':'+str(index)+':'+field
            conditions[key] = {'state':'known','actual':{'value':accepted,'unit':None},
                'evidence_basis':supplied['evidence_basis'],'source_refs':deepcopy(supplied['source_refs']),
                'original_predicate':deepcopy(item),'rule_ref':deepcopy(service['companion_rule_ref'])}
            if not accepted:return None,'LCC_RULE_ACTUAL_CONDITION_FALSE:'+field
    except ValueError as error:
        return None,str(error)
    for requirement in use['required_conditions']:
        actual = binding.get('conditions',{}).get(requirement['condition_id'])
        if (type(actual) is not dict or actual.get('state') != 'known' or actual.get('actual') != requirement['expected']
            or actual.get('evidence_basis') not in requirement['allowed_evidence_bases'] or not actual.get('source_refs')):
            return None,'LCC_RULE_ORIGINAL_USE_CONDITION_NOT_BOUND:'+requirement['condition_id']
    measurement = binding.get('native_quantity')
    if (type(measurement) is not dict or measurement.get('unit') != rule['measurement']['native_unit']
        or measurement.get('unit') != service['price_fact']['quantity_unit']
        or binding.get('measurement_input_field') != rule['measurement']['input_quantity_field']
        or binding.get('quantity_basis') not in use['allowed_quantity_bases']
        or not measurement.get('source_refs')):return None,'LCC_RULE_EXACT_NATIVE_MEASUREMENT_REQUIRED'
    if decimal(measurement['value']) <= 0:return None,'LCC_RULE_NATIVE_MEASUREMENT_MUST_BE_POSITIVE'
    branch = None
    if rule['schema_version'] == CORRELATED_SCHEMA:
        from .correlated_service_scope import selected_target
        try:
            revision = binding.get('correlated_project_context_ref') or {}
            need(binding.get('selected_service_use_ref') == service['pool_source_refs']['service_use']
                and binding.get('selected_correspondence_sha256') == digest(service['correspondence_table'])
                and revision.get('record_id') == 'project-context:sha256:' + revision.get('sha256','')
                and revision in (binding.get('correlated_physical_scope') or {}).get('source_refs',[])
                and event_kind in use['allowed_event_kinds'], 'LCC_CORRELATED_EXPLICIT_PROJECT_SERVICE_SELECTION_REQUIRED')
            branch = selected_target(rule, objects, primary, binding, measurement)
        except ValueError as error:
            return None, str(error)
    return {'binding':deepcopy(binding),'conditions':conditions,'quantity':{key:measurement[key] for key in ('value','unit')},
        **({'correlated_source_scope': {'branch': deepcopy(branch), 'rule_semantic_sha256': digest(rule)}} if branch is not None else {}),
        'rule_ref':deepcopy(service['companion_rule_ref']),'coverage_key':digest({key:binding[key] for key in
            ('project_id','assessment_session_id','event_id','workzone_id','coverage_partition_id')}),
        'evaluation_input':{'schema_version':'mas-removal-rule-projection-input/1.0',
            'task':{key:deepcopy(task[key]) for key in ('freeze_ref','frozen_input_ref','input_snapshot_id','scenario_ref')}
                | {'condition_bindings':[deepcopy(binding)],
                   'terminal_batches':{token:deepcopy(task['terminal_batches'][token]) for token in tokens if token in task['terminal_batches']},
                   'workpacks':[deepcopy(row) for row in task['workpacks'] if set(tokens)<=set(row['objects'])]},
            'objects':{token:deepcopy(objects[token]) for token in tokens}}},None


def verify_projection(*,context,event,binding,line,service,proof):
    """Pure repeat at the original kernel trust boundary, not a source reread."""
    need(type(proof) is dict and proof.get('rule_ref')==service['companion_rule_ref'],
        'LCC_EXACT_COMPANION_OWNER_PROJECTION_REQUIRED')
    value=proof['evaluation_input'];task=value['task'];objects=value['objects']
    need(value['schema_version']=='mas-removal-rule-projection-input/1.0'
        and task['frozen_input_ref']==context['frozen_input_ref']==binding['frozen_input_ref']
        and set(objects)==set(line['object_tokens']),'LCC_COMPANION_PROJECTION_FREEZE_CHANGED')
    for token,obj in objects.items():
        current=context['object_bindings'][token]
        need(all(obj['subject'].get(key)==current.get(key) for key in
            ('object_id','grain','permanent_id','object_version','material_class_id','thickness_m','system_token','location_id')),
            'LCC_COMPANION_PROJECTION_PHYSICAL_SUBJECT_CHANGED')
    checked,gap=project_rule(task=task,objects=objects,service=service,event_kind=event['project_fields']['kind'],
        event_id=event['event_id'],tokens=line['object_tokens'])
    need(gap is None and digest(checked)==digest(proof),'LCC_COMPANION_PROJECTION_CHANGED_OR_UNSATISFIED')
    need(proof['quantity']==line['quantity'],'LCC_COMPANION_PROJECT_QUANTITY_CHANGED')
    if event['project_fields']['kind']=='terminal':expected=binding['_shared_terminal_batches']
    else:expected=binding['_shared_replacement_row']['removed_batches']
    need(all(proof['binding']['outgoing_batch_ids'][token]==expected.get(token) for token in line['object_tokens']),
        'LCC_COMPANION_PROJECTION_ACTUAL_BATCH_CHANGED')
    return checked


def internal_data_eligible(service):
    """Human-directed internal study DATA; never an independent-review claim."""
    from shared_evidence_pool_r1.internal_removal_package_r1 import RULE
    value=service.get('internal_service_data_binding')
    if (type(value) is not dict or type(service.get('companion_rule')) is not dict
        or service.get('internal_service_scope')!='internal_removal_disposal'
        or service.get('companion_rule_ref')!=service.get('service_use',{}).get('measurement_rule_ref')):return False
    refs=service.get('pool_source_refs',{})
    records=value.get('source_records',[])
    return (value.get('schema_version')=='mas-internal-removal-service-data-binding/1.0'
        and value.get('scope')=='internal_removal_disposal' and value.get('scientific_review_claimed') is False
        and value.get('price_fact_semantic_sha256')==digest(service['price_fact'])
        and value.get('service_use_semantic_sha256')==digest(service['service_use'])
        and value.get('companion_rule_semantic_sha256')==digest(service['companion_rule'])
        and len(records)==2 and {row['record_ref']['source_schema_version'] for row in records}=={
            'mas-lcc-service-price-fact/1.0','mas-lcc-service-use/1.1'}
        and all(row.get('validation_rule')==RULE and row.get('internal_service_scope')=='internal_removal_disposal'
            and row['record_ref']['producer_domain']=='construction_options_library'
            and row['record_ref'] in refs.values() for row in records))


def correlated_provisional_eligible(service):
    rule = service.get('companion_rule') or {}
    if rule.get('schema_version') != CORRELATED_SCHEMA or not internal_data_eligible(service):
        return False
    source = service['internal_service_data_binding'].get('correlated_provisional_source')
    if type(source) is not dict or service.get('current_source_use_acceptance') is not None:
        return False
    use = service['service_use']; refs = service['pool_source_refs']
    historical_use = {**use, 'schema_version':'mas-lcc-service-use/1.1', 'mode_id':'material_mode'}
    observation=rule.get('source_observation_binding')
    exact_source = (rule.get('original_price_semantic_sha256') == digest(service['price_fact'])
        and rule.get('original_use_semantic_sha256') == digest(historical_use)) if observation is None else (
        service['price_fact']['source_observation_or_review_state']=='source_observation'
        and observation['price_sha256']==refs['price_fact']['sha256']
        and observation['relation_ref']==service['correspondence_table'].get('source_observation_relation_ref'))
    return (use['qualification_state'] == 'unavailable' and bool(use['missing_inputs'])
        and use['allowed_purposes'] == ['main_lcc'] and set(use['operations']) == {'demolition','disposal'}
        and exact_source
        and source['projection_ref']['value_sha256'] == digest(rule)
        and source['correspondence_sha256'] == digest(service['correspondence_table'])
        and source['price_record_sha256'] == refs['price_fact']['sha256']
        and source['use_record_sha256'] == refs['service_use']['sha256']
        and rule['original_measurement_rule_ref'] == use['measurement_rule_ref']
        and all(source['original_measurement_ref'][key] == use['measurement_rule_ref'][key] for key in ('bytes','sha256')))
