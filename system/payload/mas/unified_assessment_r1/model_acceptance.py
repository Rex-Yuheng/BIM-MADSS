"""Native acceptance and explicit analysis use the original Owner/namespace.

Accepted model selection never follows a scientific job's completion order.
Acceptance never accesses the pool. Publication reads only bounded reference
index metadata when scientific inputs already exist, never facts or a kernel.
"""
from copy import deepcopy
from contextlib import nullcontext
import json

from normal_entry_pool_bridge_r1 import protected_admission_replay
from startup_diagnostics_r1 import measured
from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import need, capture_scope, has_saved_project_context

MODEL = 'mas-canonical-accepted-model-snapshot/1.0'
NATIVE = 'mas-canonical-model-native-capture/1.0'
NATIVE_BATCHED = 'mas-canonical-model-native-capture/1.1'
REPLY = 'mas-canonical-model-capture-result/1.0'
ANALYZE = 'mas-canonical-model-analyze/1.0'
ANALYSIS = 'mas-canonical-model-analysis-result/1.0'
SUMMARY = 'mas-canonical-model-analysis-summary/1.0'
COMPACT_SUMMARY = 'mas-canonical-model-analysis-summary/1.1'
SAVED_FACADE_PUBLICATION_OPERATION = 'unified_assessment_saved_facade_publication'
SAVED_FACADE_PUBLICATION_COMMAND = 'mas-canonical-model-facade-publication-command/1.0'
SAVED_FACADE_PUBLICATION_RETURN = 'mas-canonical-model-facade-publication-return/1.0'


def _scaffold_kit_release_current(view):
    if 'project_service_releases' not in (view or {}):
        return True
    release = view['project_service_releases'].get('scaffolding')
    # A kit applies only to the release selected at the time of save.
    return bool(release and view.get('scaffold_kit_release_ref') == release)


def _economic_context(view, *, include_choices=True):
    source = (view or {}).get('context')
    if not include_choices and type(source) is dict:
        source = {key:value for key,value in source.items() if key != 'source_preparation_choices'}
    context = deepcopy(source)
    if isinstance(context, dict) and context.get('scaffold_replacement_events') is None:
        context.pop('scaffold_replacement_events', None)
    # An absent historical opt-in and its explicit false UI default are equivalent.
    if isinstance(context, dict) and context.get('reference_recipe_estimate') is False:
        context.pop('reference_recipe_estimate')
    if isinstance(context, dict) and context.get('source_preparation_choices') == []:
        context.pop('source_preparation_choices')
    if isinstance(context, dict) and not _scaffold_kit_release_current(view):
        context['selected_scaffold_kit_ref'] = None
    return context


def context_identity(owner):
    from .environment_reference_ranges import REFERENCE_UUID_VIEW_VERSION
    from .normal_pool_lifecycle import SERVICE_ROW_BINDING_VERSION,lifecycle_preparation_version
    from .canonical_pool_lcc import POOL_TASK_BINDING_VERSION
    view = deepcopy(owner.context_view or {})
    if 'context' in view:
        view['context'] = _economic_context(view)
    # A new response schema does not change an untouched saved input revision.
    if view.get('schema_version') == 'mas-project-context/9.0' and view.get('revision_schema_version') != 'mas-project-context/9.0':
        view['schema_version'] = 'mas-project-context/8.0'
    if view.get('schema_version') == 'mas-project-context/8.0' and view.get('revision_schema_version') != 'mas-project-context/8.0':
        view['schema_version'] = 'mas-project-context/7.0'
    if (view.get('schema_version') == 'mas-project-context/7.0'
            and view.get('revision_schema_version') in (None, 'mas-project-context/3.0',
                'mas-project-context/4.0', 'mas-project-context/5.0', 'mas-project-context/6.0')):
        view['schema_version'] = 'mas-project-context/6.0'
    # Orchestration revisions create a new explicit task, not new scientific inputs.
    return {'model_analysis_task_version': 'mas-canonical-model-analysis-task/1.10',
        'reference_uuid_view_version': REFERENCE_UUID_VIEW_VERSION,
        'lifecycle_service_row_binding_version': SERVICE_ROW_BINDING_VERSION,
        'lifecycle_preparation_version': lifecycle_preparation_version(view),
        'lifecycle_pool_task_binding_version': POOL_TASK_BINDING_VERSION,
        **{key: deepcopy(view[key]) for key in ('schema_version', 'revision_id', 'revision_schema_version',
        'project_id', 'assessment_session_id', 'context', 'assessment_scenario',
        'assessment_scenario_adoption_ref', 'building_quantity_publication', 'project_library_binding_ref',
        'project_service_releases', 'scaffold_kit_release_ref') if key in view}}


def _saved_context_is_current(context, resolved_sha256, *, scientific_scope=None):
    """Read-only compatibility for the 1.5 through 1.9 orchestration revisions.

    New explicit commands use 1.10. Every scientific, data and project dependency remains
    exact; this does not adopt old inputs, resume tasks, or grant a new write.
    """
    def matches(value):
        return digest(value) == resolved_sha256 or (scientific_scope is not None and
            digest({'context':value,'scientific_scope_sha256':digest(scientific_scope)}) == resolved_sha256)
    if matches(context):
        return True
    if context.get('model_analysis_task_version') != 'mas-canonical-model-analysis-task/1.10':
        return False
    return any(matches({**context, 'model_analysis_task_version': 'mas-canonical-model-analysis-task/'+version})
        for version in ('1.9', '1.8', '1.7', '1.6', '1.5'))


def _source_choices_sha(view):
    ref = (view or {}).get('source_preparation_choices_ref')
    if ref is not None:
        return ref['source_preparation_choices_sha256']
    choices = ((view or {}).get('context') or {}).get('source_preparation_choices')
    return digest(choices) if choices else ''


def _economic_identity(view, prepared=None, *, source_choices_sha=None):
    from .canonical_preparation import ECO_ATTRIBUTION_VERSION
    scenario=(view or {}).get('assessment_scenario') or {}
    quantity=(view or {}).get('building_quantity_publication') or {}
    # Component-own ledgers use their own installation base and exclude the separately priced facade work.
    own_scope = (prepared is not None and prepared.get('ECO_attribution_version') == ECO_ATTRIBUTION_VERSION
        and prepared.get('lifecycle_cost_input') is not None
        and prepared['lifecycle_cost_input'].get('project_accounting') is None)
    context = _economic_context(view, include_choices=False)
    if type(context) is dict:
        choice_sha = _source_choices_sha(view) if source_choices_sha is None else source_choices_sha
        if choice_sha:
            context['source_preparation_choices_sha256'] = choice_sha
    releases = deepcopy((view or {}).get('project_service_releases') or {})
    if own_scope:
        releases.pop('scaffolding', None)
        if isinstance(context, dict):
            context.pop('selected_scaffold_kit_ref', None)
    if isinstance(context, dict) and context.get('selected_scaffold_kit_ref') is None:
        context.pop('scaffold_installation_weeks', None)
        context.pop('scaffold_replacement_weeks', None)
        context.pop('scaffold_replacement_events', None)
    return {'context':context,
        'service_releases':releases,
        'economic_profile_ref':deepcopy(scenario.get('economic_profile_ref')),
        'quantity':None if own_scope else {key:deepcopy(quantity.get(key)) for key in ('status','building_quantity_ref','native_capture_ref')}}


def _method_identity(view):
    scenario=(view or {}).get('assessment_scenario') or {}
    return deepcopy(scenario.get('method_ref'))


def _adopted_records(owner, *, imports=None):
    if imports is None:
        from .imported_candidate_ranges import registered_imports
        imports=registered_imports(owner)
    return imports,{digest(ref) for package,refs in imports for ref in refs}


def _option_binding_inputs(owner):
    """One serial option read's adopted members and exact package/slot views."""
    imports,active=_adopted_records(owner)
    return imports,active,{}


def _unadopted_slots(owner, prepared, *, active=None):
    if active is None:
        _,active=_adopted_records(owner)
    return {slot['slot_id'] for slot in prepared['slots'] if (slot.get('binding') or {}).get('imported_record_ref')
        and digest(slot['binding']['imported_record_ref']) not in active}


def _membership_current(owner, prepared):
    return not _unadopted_slots(owner,prepared)


def _reusable_input(owner, model_ref, obj, *, verified_model=None, publication_input=None, source_choices_sha=None):
    from .component_assessment import COMPACT_CAPTURE
    ns = owner.entry.namespace
    if publication_input is None:
        indexed = ns.model_component_binding(owner._session(), obj['instance_id'],
            verified_model_ref=model_ref if verified_model is not None else None)
        current = (indexed or {}).get('scientific_input_ref')
        if current is None:
            scientific = ns.assessment_head(owner._session(), instance_id=obj['instance_id'])
            current = (scientific or {}).get('value', {}).get('current_instances', {}).get(obj['instance_id'], {}).get('current')
        frozen = None
    else:
        # The publication already verified the exact current head and preparation.
        current, frozen = publication_input
    if current is None:return None
    seen=set()
    while current is not None:
        key=digest(current)
        need(key not in seen, 'COMPONENT_REUSE_PREDECESSOR_CYCLE')
        seen.add(key)
        if frozen is None:
            frozen = ns.preparation(current['preparation_id'], current['scope'], current['input_sha256'])
            need(digest(frozen)==current['input_sha256'] and frozen['scope']==current['scope'],
                'COMPONENT_REUSE_ORIGINAL_INPUT_HASH')
        matched=_matching_input(owner,model_ref,obj,current,frozen,verified_model=verified_model,
            source_choices_sha=source_choices_sha)
        if matched is not None:
            # An older input is reusable only with an already settled owning result.
            if len(seen)==1 or owner.entry.namespace.assessment_operation_state(current)['state']=='COMPLETED':
                return matched
        if (_economic_identity(frozen.get('project_context'), frozen) == _economic_identity(
                owner.context_view, frozen, source_choices_sha=source_choices_sha)
                or native_operands(frozen['capture']['observation']) != native_operands(component_packet(
                    verified_model if verified_model is not None else read_model(owner,model_ref),obj,owner.catalogue,
                    legacy_wall=frozen['capture'].get('schema_version')=='mas-canonical-component-native-capture/1.0',
                    verified_model_ref=model_ref if (verified_model is not None
                        or frozen['capture'].get('schema_version')==COMPACT_CAPTURE) else None,
                    object_index=(getattr(owner, '_model_object_indexes', None) or {}).get(obj['instance_id']),
                    compact_host=frozen['capture'].get('schema_version')==COMPACT_CAPTURE)['observation'])):
            return None
        if owner.entry.namespace.assessment_operation_state(current)['state']!='COMPLETED':
            return None
        prior=frozen.get('previous_scientific_input_ref')
        from .domain_execution import same_component_scope
        if prior is None or not same_component_scope(prior.get('scope'),current['scope']):
            return None
        current=prior
        frozen=None
    return None


def _matching_input(owner, model_ref, obj, current, frozen, *, verified_model=None, source_choices_sha=None):
    """Match exact native/source/method operands, independent of settings save revisions."""
    from .component_assessment import COMPACT_CAPTURE
    from .preparation_bindings import requires_project_choice_successor
    if requires_project_choice_successor(frozen):return None
    from .normal_pool_lifecycle import requires_lifecycle_preparation_successor
    if requires_lifecycle_preparation_successor(owner, frozen):return None
    from .canonical_preparation import requires_lifetime_preparation_successor
    if requires_lifetime_preparation_successor(frozen):return None
    from .canonical_preparation import requires_environment_preparation_successor
    if requires_environment_preparation_successor(frozen):return None
    from .canonical_initial_service import requires_provisional_initial_preparation_successor
    if requires_provisional_initial_preparation_successor(frozen):return None
    from .building_scaffold import requires_construction_preparation_successor
    if requires_construction_preparation_successor(frozen):return None
    old_ref=frozen.get('accepted_model_ref')
    if old_ref is None:return None
    if old_ref != model_ref or verified_model is not None and verified_model.get('selection_scope'):
        from mas_installed_product.backend.reviewed_material_store import model_run_scope
        current_model = verified_model if verified_model is not None else read_model(owner, model_ref)
        scope_key = model_run_scope(current_model)
        if not scope_key or frozen.get('model_run_scope_sha256') != scope_key:
            return None
    index = (getattr(owner, '_model_object_indexes', None) or {}).get(obj['instance_id'])
    from mas_installed_product.backend.reviewed_material_store import AcceptedModelSnapshotRetired
    try:
        old_model=verified_model if verified_model is not None and old_ref==model_ref else read_model(owner,old_ref)
    except AcceptedModelSnapshotRetired:
        if not owner.entry.namespace.retired_model_input_matches(old_ref,model_ref,current,frozen,obj):
            return None
    else:
        old_objects = ([old_model['objects'][index]] if old_model is verified_model and index is not None else
                       [row for row in old_model['objects'] if row['instance_id']==obj['instance_id']])
        if (len(old_objects)!=1 or digest(old_objects[0].get('material_bindings'))!=digest(obj.get('material_bindings'))
                or digest(old_objects[0]['identity_binding'])!=digest(obj['identity_binding'])
                or digest(old_objects[0].get('geometry'))!=digest(obj.get('geometry'))):
            return None
    packet=component_packet(verified_model if verified_model is not None else read_model(owner,model_ref),obj,owner.catalogue,
        legacy_wall=frozen['capture'].get('schema_version')=='mas-canonical-component-native-capture/1.0',
        verified_model_ref=model_ref if (verified_model is not None
            or frozen['capture'].get('schema_version')==COMPACT_CAPTURE) else None, object_index=index,
        compact_host=frozen['capture'].get('schema_version')==COMPACT_CAPTURE)
    if (digest(native_operands(frozen['capture']['observation']))!=digest(native_operands(packet['observation']))
            or any(current['scope'].get(key)!=model_ref['scope'].get(key) for key in
                ('project_id','assessment_session_id','catalogue_ref','native_document_unique_id'))
            or current['scope'].get('component_instance_id')!=obj['instance_id'] or current['scope'].get('component_category')!=obj['component_id']
            or _economic_identity(frozen.get('project_context'), frozen) != _economic_identity(
                owner.context_view, frozen, source_choices_sha=source_choices_sha)
            or _method_identity(frozen.get('project_context')) != _method_identity(owner.context_view)
            or (any(slot.get('source_state')=='unresolved' for slot in frozen.get('slots',[])) and
                frozen.get('project_context',{}).get('project_library_binding_ref')!=(owner.context_view or {}).get('project_library_binding_ref'))
            or not _membership_current(owner,frozen)):
        return None
    owner._revalidate(frozen)
    return deepcopy(current)


def native_operands(observation):
    """Retain component operands; document save metadata does not change them."""
    value = {key:deepcopy(item) for key,item in observation.items() if key!='observed_at_utc'}
    for phase in ('state_before', 'state_after'):
        observed = value.get(phase, {})
        observed.pop('is_modified', None)
        state = observed.get('state', {})
        for key in ('document_number_of_saves', 'document_version_guid'):
            state.pop(key, None)
    return value


def _domain_readbacks(owner, current, prepared):
    """Read exact original domain jobs without preparing or executing them."""
    from .domain_execution import domain_input
    need(prepared['scope']==current['scope'] and digest(prepared)==current['input_sha256'],
        'MODEL_DOMAIN_PARENT_INPUT_BINDING')
    results,states={},{}
    for domain in ('ENV','ECO'):
        sha=digest(domain_input(prepared,domain))
        state=owner.entry.namespace.known_preparation_state('canonical-domain:'+domain+':'+sha,current['scope'],sha)
        states[domain]={key:deepcopy(state[key]) for key in
            ('state','job_id','preparation_id','scope','input_sha256') if key in state}
        if state['state']=='COMPLETED':
            saved=state['sealed_result'];result=saved['result'];facts=result['facts']
            need(saved['result_id']==result['result_id'] and digest(result)==saved['result_sha256']
                and result['scope']==prepared['scope'] and result['input_sha256']==sha
                and facts.get('schema_version')=='mas-canonical-domain-result/1.0'
                and facts.get('scope')==prepared['scope'] and facts.get('domain')==domain
                and facts.get('consumed_input_sha256')==sha,
                'MODEL_EXACT_SAVED_DOMAIN_RESULT_BINDING')
            results[domain]=saved
    return results,states


def _invalid_material_slots(owner, frozen, checked):
    """Recheck selected material validation metadata without loading source facts."""
    invalid = set()
    for slot in frozen['slots']:
        ref = (slot.get('binding') or {}).get('imported_record_ref')
        fields = slot.get('source_field_views') or ()
        validation = fields[0].get('validation_ref') if fields else None
        if ref is None or validation is None:
            continue
        key = digest([ref, validation])
        if key not in checked:
            try:
                owner._provider().check_current(ref, validation)
            except ValueError as error:
                if str(error) not in ('CANONICAL_CURRENT_RECORD_REVOKED', 'CANONICAL_SELECTED_VALIDATION_RULE_NOT_EVALUATED',
                    'CANONICAL_FROZEN_VALIDATION_REFERENCE_CHANGED', 'POOL_EXACT_RECORD_NOT_FOUND_OR_VERSION_CHANGED'):
                    raise
                checked[key] = False
            else:
                checked[key] = True
        if not checked[key]:
            invalid.add(slot['slot_id'])
    return invalid


def _invalid_economic_cashflows(owner, frozen, saved, checked):
    """Find saved charges that consume a registered source whose validation changed."""
    if not saved:
        return set()
    from .domain_execution import assessment_domain_results
    saved = assessment_domain_results(owner, frozen, saved).get('ECO', saved)
    family = frozen.get('lifecycle_cost_input') or {}
    facts = saved['result']['facts']
    ledger = facts.get('lifecycle_eco') or {}
    consumed = {}
    for row in ledger.get('cashflows', []):
        if row.get('purpose') != 'main_lcc':
            continue
        for ref in row.get('registered_source_refs', []):
            identity = (ref['record_id'], ref['sha256'])
            consumed.setdefault(identity, set()).add(row['cashflow_id'])
    invalid = set()
    for source in family.get('source_records', []):
        ref = source['record_ref']
        identity = (ref['permanent_id'] + '@' + ref['record_version'], ref['sha256'])
        if identity not in consumed:
            continue
        key = digest(source)
        if key not in checked:
            provider = owner._provider()
            try:
                if source.get('release_ref') is not None:
                    from .canonical_pool_services import read_source
                    current = read_source(provider, source)
                    need(current['validation_ref'] == source['validation_ref'], 'LCC_POOL_TASK_SOURCE_VALIDATION_CHANGED')
                elif source.get('internal_service_scope') == 'internal_removal_disposal':
                    provider.check_internal_removal_current(ref, source['validation_ref'], validation_rule=source['validation_rule'])
                else:
                    provider.check_current(ref, source['validation_ref'], validation_rule=source['validation_rule'])
            except ValueError as error:
                if str(error) not in ('CANONICAL_CURRENT_RECORD_REVOKED', 'CANONICAL_SELECTED_VALIDATION_RULE_NOT_EVALUATED',
                    'CANONICAL_FROZEN_VALIDATION_REFERENCE_CHANGED', 'POOL_EXACT_RECORD_NOT_FOUND_OR_VERSION_CHANGED',
                    'LCC_POOL_TASK_SOURCE_VALIDATION_CHANGED', 'POOL_SELECTED_VALIDATION_RULE_NOT_EVALUATED',
                    'POOL_SELECTED_SERVICE_MEMBER_REVOKED', 'POOL_SERVICE_NOT_IN_SELECTED_PACKAGE'):
                    raise
                checked[key] = False
            else:
                checked[key] = True
        if not checked[key]:
            invalid.update(consumed[identity])
    return invalid


def _withhold_slot_cost_coverage(instance, invalid, reason, invalid_cashflows=()):
    """Keep independent slot coverage and withhold only affected joint references."""
    from .canonical_projection import _coverage_cell
    uid = instance['instance_id']

    def current_cell(cell):
        entries = []
        for entry in cell['entries']:
            affected_slots = any(ref['component_instance_id'] == uid and ref['slot_id'] in invalid for ref in entry['coverage_refs'])
            affected_source = entry.get('cashflow_id') in invalid_cashflows
            if affected_slots or affected_source:
                replacement = {key: value for key, value in entry.items() if key not in ('present_value', 'result_ref')}
                if entry.get('result_ref'):
                    replacement['historical_result_ref'] = entry['result_ref']
                reasons = [*entry['reason_codes'], *([reason] if affected_slots else []),
                           *(['LCC_CURRENT_SERVICE_SOURCE_VALIDATION_CHANGED'] if affected_source else [])]
                replacement.update(status='unknown', reason_codes=list(dict.fromkeys(reasons)))
                entries.append(replacement)
            else:
                entries.append(entry)
        return _coverage_cell(entries)

    for slot in instance['slots']:
        coverage = slot.get('lifecycle_eco_coverage')
        if coverage is None:
            continue
        if slot['slot_id'] in invalid:
            slot.pop('lifecycle_eco_coverage')
            continue
        categories = [{'category': cell['category'], **current_cell(cell)} for cell in coverage['categories']]
        phases = {name: current_cell(cell) for name, cell in coverage['phases'].items()}
        available = sum(cell['status'] != 'unknown' for cell in phases.values())
        any_coverage = any(entry['status'] in ('available', 'shared', 'included', 'not_required')
                           for cell in phases.values() for entry in cell['entries'])
        slot['lifecycle_eco_coverage'] = {**coverage, 'categories': categories, 'phases': phases,
            'status': 'available' if available == len(phases) else 'partial' if available or any_coverage else 'unknown'}


def _construction_only_shared_result(owner, binding, previous_results):
    """Use only an independently saved construction-only predecessor."""
    from .building_scaffold import TASK, component_reference
    ns = owner.entry.namespace
    candidates = {}
    for ref in previous_results:
        saved = ns.read_result(ref['result_id'], ref['result_sha256'], ref['scope'])
        result = saved['result']
        scope, sha = result['scope'], result['input_sha256']
        task_ref = {'preparation_id': 'building-scaffold-task:' + sha, 'scope': scope, 'input_sha256': sha}
        task = ns.preparation(task_ref['preparation_id'], scope, sha)
        need(digest(task) == sha and task['scope'] == scope and task.get('schema_version') == TASK,
             'BUILDING_CONSTRUCTION_ONLY_EXACT_ORIGINAL_TASK_REQUIRED')
        fields = ('scope','building_quantity_ref','selected_scaffold_kit_ref','scaffolding_release_ref','weeks','economic_profile')
        if (task.get('preparation_kind') != 'construction_only_from_accepted_facade_quantity'
                or any(task.get(field) != binding.get(field) for field in fields)):
            continue
        flows = [row for row in (result['facts'].get('cashflow_result') or {}).get('cashflows', [])
                 if row.get('purpose') == 'main_lcc']
        if (not any(row.get('event_kind') == 'initial_installation' and row.get('present_value') is not None for row in flows)
                or any(row.get('event_kind') == 'replacement' for row in flows)):
            continue
        candidates[ref['result_sha256']] = {**component_reference(ref, result['facts']), 'task_ref':task_ref,
            'original_saved_result':saved, 'native_capture_ref':binding['native_capture_ref'],
            'building_quantity_ref':binding['building_quantity_ref'], 'current_binding_status':'current_construction_only'}
    return list(candidates.values()) if len(candidates) == 1 else []


def _scaffold_kit_gap(owner, selected, checked):
    from .building_scaffold import validate_selected_kit
    key = digest(selected)
    if key not in checked:
        try:
            validate_selected_kit(owner.service, selected)
        except ValueError as error:
            if str(error) not in ('BUILTIN_SCAFFOLD_DATA_REVOKED', 'POOL_EXACT_RECORD_NOT_FOUND_OR_VERSION_CHANGED',
                                  'POOL_SELECTED_VALIDATION_RULE_NOT_EVALUATED', 'SCAFFOLD_PROJECT_PACKAGE_NOT_SELECTED',
                                  'POOL_SERVICE_NOT_IN_SELECTED_PACKAGE', 'POOL_SELECTED_SERVICE_MEMBER_REVOKED'):
                raise
            checked[key] = 'BUILDING_FACADE_CURRENT_SCAFFOLD_KIT_UNAVAILABLE:' + str(error)
        else:
            checked[key] = None
    return checked[key]


def _current_component_scaffolding(owner, instance, checked, frozen_view):
    """Withhold a stale shared ref without allocating its cost to the component."""
    lifecycle = instance.get('lifecycle_eco') or {}
    references = lifecycle.get('shared_building_work_packages') or ()
    if not references:
        return None

    def scaffold_terms(view):
        view = view or {}
        context = view.get('context') or {}
        kit = context.get('selected_scaffold_kit_ref') if _scaffold_kit_release_current(view) else None
        return (kit, context.get('scaffold_installation_weeks'), context.get('scaffold_replacement_weeks'),
                (view.get('project_service_releases') or {}).get('scaffolding'))

    shared_changed = scaffold_terms(frozen_view) != scaffold_terms(owner.context_view)
    mapped, allocated_gap = [], None
    for row in references:
        kit, result = row.get('selected_scaffold_kit_ref'), row.get('building_work_package_result_ref')
        reason = None
        if kit and result:
            reason = ('BUILDING_FACADE_CURRENT_SCAFFOLD_SCOPE_CHANGED' if shared_changed
                      else _scaffold_kit_gap(owner, kit, checked))
        if reason is None:
            mapped.append(row)
            continue
        mapped.append({'scope_grain':'building_work_package','status':'unavailable',
            'selected_scaffold_kit_ref':kit, 'building_work_package_result_ref':None,
            'historical_result_ref':result, 'reason_codes':[reason]})
        if row.get('component_allocation') == 'identical_explicit_component_scope':
            allocated_gap = reason
    lifecycle['shared_building_work_packages'] = mapped
    return allocated_gap


def _current_shared_publication(owner, envelope, head, ref, quantity, dependency, prior, checked_kit):
    """Validate the sealed facade schedule join only when its exact inputs change."""
    from .building_scaffold import _facade_schedule_inputs
    items = envelope.get('contributions', [])
    bindings = [item.get('facade_schedule_binding') or {} for item in items]
    facade_ids = {uid for binding in bindings for uid in binding.get('facade_dependencies', {})}
    current = head['value'].get('component_inputs', {})
    basis = [dependency, quantity, [item['original_saved_result']['result_sha256'] for item in items],
             [current.get(uid) for uid in sorted(facade_ids)]]
    if prior is not None and prior['basis'] == basis:
        return prior
    kept, reasons = [], []
    for item, binding in zip(items, bindings):
        if (quantity.get('status') != 'available' or binding.get('building_quantity_ref') != quantity.get('building_quantity_ref')
                or binding.get('native_capture_ref') != quantity.get('native_capture_ref')):
            reasons.append('BUILDING_FACADE_CURRENT_QUANTITY_NOT_BOUND')
            continue
        kit_gap = _scaffold_kit_gap(owner,binding['selected_scaffold_kit_ref'],checked_kit)
        if kit_gap is not None:
            reasons.append(kit_gap)
            continue
        try:
            refs = [current[uid] for uid in binding['facade_dependencies']]
            identity, _, _, _ = _facade_schedule_inputs(owner.service, ref, refs)
            need(all(binding.get(key) == value for key, value in identity.items()),
                 'BUILDING_FACADE_CURRENT_SCHEDULE_BINDING_CHANGED')
        except (ValueError, KeyError, TypeError) as error:
            reasons.append('BUILDING_FACADE_REPLACEMENT_CURRENT_DEPENDENCIES_UNAVAILABLE:' + str(error))
            kept.extend(_construction_only_shared_result(owner, binding, item.get('superseded_construction_result_refs', ())))
        else:
            kept.append(item)
    current_envelope = envelope if not reasons else {**envelope, 'status': 'partial' if kept else 'unknown',
        'contributions': kept, 'reason_codes': list(dict.fromkeys([*envelope['reason_codes'], *reasons]))}
    return {'basis':basis, 'envelope':current_envelope, 'facade_ids':facade_ids, 'historical':bool(reasons)}


def _withhold_building_lcc_total(view, shared):
    """A prior shared result cannot complete the current building scope."""
    from .canonical_projection import _amount, _metric
    building = view['building']
    ledger = building['lifecycle_eco']
    reasons = list(dict.fromkeys([*ledger['reason_codes'], *shared['reason_codes']]))
    ledger.update(status='unknown', value_lexeme=None, reason_codes=reasons)
    phases = ['Replacement'] if shared['contributions'] else ['Construction', 'Replacement', 'Maintenance']
    for name in phases:
        phase = ledger['phases'].get(name)
        if phase is not None:
            phase.update(status='unknown', value_lexeme=None, display_value='Unknown',
                reason_codes=list(dict.fromkeys([*phase.get('reason_codes', []), *shared['reason_codes']])))
    previous = building['metrics']['ECO']
    metric = _metric(_amount(None,reasons,ledger['result_refs']),'ECO',building=True)
    if 'known_subtotal' in previous:
        metric['known_subtotal'] = previous['known_subtotal']
    building['metrics']['ECO'] = metric
    view['scope_completeness'].update(building_total_available=False, assessed_scope_totals_available=False)
    if view['assessment_status'] == 'available':
        view['assessment_status'] = 'partial'


def selection_scope(observation, objects):
    value=observation.get('selection_scope')
    if value is None:return None
    required={'schema_version','kind','confirmation','instance_ids'}
    need(type(value) is dict and required<=set(value)<=required|{'original_selected_ids','expanded_groups','glazing_groups','inventory_source'}
        and value['schema_version']=='mas-native-selection-scope/1.0'
        and value['kind'] in ('selected_elements','entire_building')
        and value['confirmation']=={'selected_elements':'explicit_selected_inventory','entire_building':'explicit_building_inventory'}[value['kind']],
        'EXPLICIT_BOUNDED_SELECTION_SCOPE_REQUIRED')
    ids=sorted(row['instance_id'] for row in objects)
    if 'inventory_source' in value:
        need(value['inventory_source']=='selection' or (value['kind'],value['inventory_source']) in (
            ('selected_elements','document_exterior_walls'),('entire_building','document_inventory')),
            'SELECTION_SCOPE_INVALID_INVENTORY_SOURCE')
        need(value['inventory_source']!='selection' or bool(value.get('original_selected_ids')),
             'SELECTION_ORIGINAL_NATIVE_IDS_REQUIRED')
    need(value['instance_ids']==ids and len(ids)==len(set(ids)) and bool(ids),'SELECTION_SCOPE_EXACT_ACCEPTED_INSTANCE_INVENTORY_REQUIRED')
    if 'original_selected_ids' in value:
        roots=value['original_selected_ids'];need(type(roots) is list and all(type(x) is str and x for x in roots)
            and roots==sorted(set(roots)), 'SELECTION_ORIGINAL_NATIVE_IDS_REQUIRED')
    groups=value.get('expanded_groups',[])
    need(type(groups) is list and len({row['group_instance_id'] for row in groups})==len(groups),'SELECTION_GROUP_EXPANSION_DUPLICATE')
    for group in groups:
        need(set(group)=={'group_instance_id','member_instance_ids'} and type(group['group_instance_id']) is str
            and group['group_instance_id'] and group['group_instance_id'] not in ids
            and type(group['member_instance_ids']) is list and group['member_instance_ids']==sorted(set(group['member_instance_ids']))
            and set(group['member_instance_ids'])<=set(ids),'SELECTION_GROUP_EXPANSION_EXACT_LEAF_INVENTORY_REQUIRED')
    from .catalogue.capture_selection import validate_glazing_groups
    validate_glazing_groups(objects,value.get('glazing_groups',[]))
    return deepcopy(value)


def accepted_model_value(packet, scope, objects):
    value={'schema_version':MODEL,'scope':deepcopy(scope),'objects':deepcopy(objects),'source_packet':deepcopy(packet),
        'original_native_request_id':packet['request_id'],'original_native_command_sha256':digest(packet),
        'scope_kind':'explicit_selected_objects','full_model_snapshot':False,'scientific_preparation_performed':False}
    document=packet['observation'].get('document_after') or packet['observation'].get('document') or {}
    value['display_name']=document.get('title')
    selected=selection_scope(packet['observation'],objects)
    if selected is not None:
        value['selection_scope']=selected
        if selected['kind']=='entire_building':value['scope_kind']='explicit_bounded_building'
    gaps=packet['observation'].get('selection_gaps')
    if gaps is not None:
        need(type(gaps) is list and all(type(row) is dict and set(row)=={'element_id','instance_id','reason_code'}
            and type(row['element_id']) is int and (row['instance_id'] is None or type(row['instance_id']) is str)
            and type(row['reason_code']) is str and row['reason_code'] for row in gaps),'SELECTION_TYPED_NATIVE_GAPS_REQUIRED')
        value['selection_gaps']=deepcopy(gaps)
    return value


def model_scientific_scope(model, catalogue):
    if (model.get('selection_scope') or {}).get('kind') != 'entire_building':
        return None
    from .catalogue.capture_selection import scientific_adapter
    categories = {category: {'slot_ids': [slot['slot_id'] for slot in catalogue['material_slots']
        if slot['main_component_id'] == category], 'instance_ids': []} for category in catalogue['main_components']}
    background = []
    for obj in model['objects']:
        category = obj['component_id']
        if (category in categories and scientific_adapter(category) is not None
                and obj['assessment_scope'] != 'geometry_only_excluded_from_assessment'):
            categories[category]['instance_ids'].append(obj['instance_id'])
        else:
            background.append(obj['instance_id'])
    return {'schema_version':'mas-canonical-model-scientific-scope/1.0',
        'catalogue_ref':deepcopy(catalogue['selected_ref']), 'categories':categories,
        'instance_ids':sorted(uid for row in categories.values() for uid in row['instance_ids']),
        'background_instance_ids':sorted(background)}


def _analysis_objects(model, scientific_scope):
    if scientific_scope is not None:
        selected = set(scientific_scope['instance_ids'])
        return [obj for obj in model['objects'] if obj['instance_id'] in selected]
    return [obj for obj in model['objects'] if obj['assessment_scope'] != 'geometry_only_excluded_from_assessment']


def _terminal_companion_slots(prepared):
    """Find currently unresolved required companion modules on the frozen actual slots."""
    from .canonical_env_evaluator import pending_terminal_scenarios
    result = {}
    for slot in prepared['slots']:
        operand = slot.get('ENV_input') or {}
        factors = operand.get('factors') or {}
        if not all(type(factors.get(module)) is dict for module in ('C3','C4')):
            continue
        reasons = pending_terminal_scenarios(factors, operand.get('selected_C_modules'), operand.get('C_coverage') or {})
        if reasons:
            binding = slot.get('binding') or {}
            result[slot['slot_id']] = {'reasons':reasons,'record_ref':binding.get('imported_record_ref'),
                'qualified_Use_ref':binding.get('qualified_Use_ref'),'source_profile_id':binding.get('source_profile_id')}
    return result


def terminal_companion_predecessor_slots(prepared, pending=None):
    from .canonical_preparation import NATIVE_ENV_PREPARATION_VERSION
    if prepared.get('native_ENV_preparation_version') == NATIVE_ENV_PREPARATION_VERSION:
        return set()
    if pending is None:
        pending = _terminal_companion_slots(prepared)
    return {slot['slot_id'] for slot in prepared['slots'] if slot['slot_id'] in pending
            and (slot.get('ENV_input') or {}).get('selected_C_modules') and not slot.get('ENV_reasons')}


def _withhold_terminal_companion_projection(item, affected_slots):
    from .canonical_projection import _amount, _metric
    reason = 'SOURCE_TERMINAL_COMPANION_SCENARIO_ANALYZE_REQUIRED'
    item['actions']['refresh_gwp_reference'] = {'enabled':False,'reason':reason}
    for target in [item, *(slot for slot in item['slots'] if slot['slot_id'] in affected_slots)]:
        original = target['metrics']['ENV']
        target.setdefault('historical_metrics',{})['ENV'] = deepcopy(original)
        target['metrics']['ENV'] = _metric(_amount(None,[reason]),'ENV',area=original.get('reference_area'))


def _terminal_scoped_context(context, terminal_basis):
    if terminal_basis:
        return {**context,'terminal_companion_scope_sha256':digest(terminal_basis)}
    return context


def analyze_command(owner, model_ref, path_id, *, scientific_scope=None, terminal_basis=None,
                    execution_policy='selected'):
    context = _terminal_scoped_context(context_identity(owner),terminal_basis)
    if path_id == 'Path_B' and scientific_scope is not None:
        context['model_analysis_task_version'] = 'mas-canonical-model-analysis-task/1.10'
    context_sha = digest(context if scientific_scope is None else
        {'context':context,'scientific_scope_sha256':digest(scientific_scope)})
    from .assessment_command import (selected_generation_fields, model_request_identity,
                                     selected_model_execution_fields, model_execution_fields)
    command = {'schema_version': ANALYZE, 'accepted_model_ref': deepcopy(model_ref),
        'input_context_sha256': context_sha, 'path_id': path_id,
        **selected_generation_fields(owner, path_id)}
    command.update(selected_model_execution_fields(owner) if execution_policy == 'selected' else
                   model_execution_fields({'execution_policy':execution_policy}) if execution_policy is not None else {})
    command['request_id'] = model_request_identity(command)
    return command


def refresh_project_inputs(owner, *, publish=False):
    owner.service._serial()
    controller=owner.service.__dict__.get('user_data_packages')
    bundled=getattr(controller,'project_library_publication',None)
    getter=getattr(controller,'project_library_binding_ref',None)
    if callable(getter):
        binding,releases=(bundled() if callable(bundled) else (getter(),controller.project_library_inputs()))
        need(binding is None or binding.get('project_id')==owner._session()['project_id'],'MODEL_ANALYZE_PROJECT_LIBRARY_SCOPE_MISMATCH')
        owner.context_view={**(owner.context_view or {}),'project_library_binding_ref':deepcopy(binding),
            'project_service_releases': {key: value for key, value in releases.items() if key != 'materials'}}
    if publish:
        owner.refresh_model_publication()


def _actions(owner, ref, scientific_scope=None, *, terminal_basis=None):
    readiness = {} if has_saved_project_context(owner.context_view, ref['scope']) else {
        'start_blocker': 'EXACT_SAVED_ORIGINAL_PROJECT_CONTEXT_REQUIRED'}
    return {name: {'enabled': True, 'endpoint': '/api/assessment/analyze', 'method': 'POST',
        **readiness,
        'body': analyze_command(owner, ref, path, scientific_scope=scientific_scope, terminal_basis=terminal_basis),
        'registration': 'original_serial_owner_model_analysis_v1'}
        for name,path in (('analyze','Path_A'),('analyze_path_b','Path_B'))}


def _quantity_publication(owner, model):
    original=(owner.context_view or {}).get('building_quantity_publication')
    if not original:
        return {'status':'unknown','reason_codes':['BUILDING_NATIVE_FACADE_LH_QUANTITY_REQUIRED'],'building_quantity_ref':None}
    value=deepcopy(original)
    if value.get('status')=='available':
        from .building_scaffold import level_quantity_gap, confirmed_facade_refresh_pending, FACADE_REFRESH_PENDING
        if confirmed_facade_refresh_pending(owner.service, value, model):
            value['status'] = 'stale'
            value['reason_codes'] = [FACADE_REFRESH_PENDING]
            value['historical_building_quantity_ref'] = value.get('building_quantity_ref')
            value['building_quantity_ref'] = None
            return value
        native=model['source_packet'].get('native_expectation_after') or {}
        current={row['unique_id']:row['version_guid'] for row in native.get('objects',[])}
        same_scope = (value.get('native_document_unique_id') == model['scope']['native_document_unique_id']
            and all(value.get('scope',{}).get(key)==model['scope'][key] for key in ('project_id','assessment_session_id')))
        gap = level_quantity_gap(value, model) if same_scope else None
        if (not same_scope or not value.get('native_facade_inventory') or gap
                or any(current.get(row['unique_id']) != row['version_guid'] for row in
                       value.get('native_facade_inventory',[]) + value.get('native_facade_level_dependencies',[]))):
            value['status']='stale'
            value['reason_codes']=[gap or 'BUILDING_FACADE_FULL_NATIVE_INVENTORY_FRESHNESS_NOT_BOUND_OR_CHANGED']
            value['historical_building_quantity_ref']=value.get('building_quantity_ref');value['building_quantity_ref']=None
    return value


def native_component_slot_id(ref, uid, category, layer, slot):
    return 'revit-component-slot-sha256:' + digest({
        'accepted_model_ref':ref, 'component_instance_id':uid, 'component_category':category,
        'native_pointer':layer['native_pointer'], 'material':layer['material'], 'canonical_slot_id':slot})


def read_model(owner, ref):
    need(type(ref) is dict and set(ref) == {'preparation_id','scope','input_sha256'}
        and ref['preparation_id'] == 'accepted-model-snapshot:' + ref['input_sha256'], 'EXACT_ACCEPTED_MODEL_REF_REQUIRED')
    need(all(ref['scope'].get(k) == v for k,v in owner._session().items()),
         'ACCEPTED_MODEL_ORIGINAL_STORE_JOIN_REQUIRED')
    model = owner.entry.namespace.preparation(ref['preparation_id'],ref['scope'],ref['input_sha256'])
    need(digest(model) == ref['input_sha256'] and model.get('schema_version') == MODEL
        and model['scope'] == ref['scope'],
        'ACCEPTED_MODEL_ORIGINAL_STORE_JOIN_REQUIRED')
    return model


def _component_object(packet):
    observation = packet['observation'];wall = observation['wall'];doc = observation['document']
    return {'instance_id': wall['unique_id'], 'component_id': packet['component_category'],
        'display_name': 'Element ' + str(wall['element_id']),
        'identity_binding': {'document_id': doc['unique_id'], 'element_unique_id': wall['unique_id'],
            'element_id': wall['element_id'], 'version_id': wall.get('version_guid')},
        'native_category': deepcopy(wall.get('category')), 'geometry': deepcopy(observation.get('whole_wall_geometry')),
        'assessment_scope': 'included_component', 'material_bindings': deepcopy(observation.get('slot_bindings',[])),
        'reason_codes': [], 'native_observation': deepcopy(observation)}


def accept_model(owner, packet):
    from .catalogue.capture_selection import model_capture_inventory, retain_floor_functions
    with protected_admission_replay():
        authority = owner._permission('capture_assessment')
        if packet.get('schema_version') in (NATIVE,NATIVE_BATCHED):
            need(set(packet) == {'schema_version','status','request_id','assessment_scope','catalogue_ref','snapshot_identity',
                'observation','source_refs','host_binding','native_expectation_before','native_expectation_after','acceptance_intent'}
                and packet['status'] == 'OBSERVED_NOT_ADMITTED', 'CLOSED_MODEL_NATIVE_CAPTURE_REQUIRED')
            submitted = packet['assessment_scope'];observation = packet['observation']
            need(set(submitted) == {'project_id','assessment_session_id','catalogue_ref','native_document_unique_id'}
                and all(submitted.get(k) == v for k,v in owner._session().items())
                and submitted['catalogue_ref'] == packet['catalogue_ref'] == owner.catalogue['selected_ref'],
                'MODEL_CAPTURE_EXACT_PROJECT_SESSION_CATALOGUE_REQUIRED')
            need({'document_before','document_after','objects','inventory_kind'}<=set(observation)<=
                    {'document_before','document_after','objects','inventory_kind','observed_at_utc','selection_scope','selection_gaps','confirmed_facade_refresh'}
                and observation['inventory_kind'] == 'explicit_selected_objects'
                and observation['document_before'] == observation['document_after']
                and observation['document_before']['unique_id'] == submitted['native_document_unique_id'],
                'MODEL_NATIVE_OBSERVATION_DOCUMENT_CHANGED_OR_SCOPE_INVALID')
            semantic = {k:v for k,v in observation.items() if k != 'observed_at_utc'};sha = digest(semantic)
            intent = packet['acceptance_intent']
            need(type(intent) is dict and set(intent) == {'schema_version','predecessor_model_head_sha256'}
                and intent['schema_version'] == 'mas-model-acceptance-intent/1.0'
                and (intent['predecessor_model_head_sha256'] is None or type(intent['predecessor_model_head_sha256']) is str
                    and len(intent['predecessor_model_head_sha256']) == 64), 'EXPLICIT_MODEL_ACCEPTANCE_INTENT_REQUIRED')
            need(packet['snapshot_identity'] == {'snapshot_id':'canonical-model-observation-sha256:'+sha,
                'semantic_observation_sha256':sha,'full_model_snapshot':False}
                and packet['request_id'] == 'canonical-model-capture-' + digest({'assessment_scope':submitted,
                    'catalogue_ref':packet['catalogue_ref'],'semantic_observation_sha256':sha,'acceptance_intent':intent}), 'MODEL_NATIVE_INTENT_HASH_MISMATCH')
            objects = observation['objects'];need(type(objects) is list and bool(objects)
                and (packet['schema_version']==NATIVE_BATCHED or len(objects)<=64),'BOUNDED_EXPLICIT_MODEL_OBJECT_INVENTORY_REQUIRED')
            expected = owner._capture_source_host_gate(packet,authority)
            inventory = []
            for obj in objects:
                need({'component_id','display_name','native_category','geometry','assessment_scope'} <= obj.keys(),
                    'MODEL_OBJECT_PROJECTION_FIELDS_REQUIRED')
                binding = obj['identity_binding']
                need(binding['document_id'] == submitted['native_document_unique_id']
                    and obj['instance_id'] == binding['element_unique_id'] and type(binding.get('version_id')) is str
                    and bool(binding['version_id']), 'MODEL_OBJECT_NATIVE_IDENTITY_SCOPE_MISMATCH')
                need(obj.get('component_id') is None or obj['component_id'] in owner.catalogue['main_components'],
                    'MODEL_OBJECT_CATALOGUE_CATEGORY_NOT_SUPPORTED')
                need(type(obj.get('material_bindings')) is list and type(obj.get('reason_codes')) is list
                    and (obj.get('geometry') is None or type(obj['geometry']) is dict), 'MODEL_OBJECT_OBSERVATION_SHAPE_REQUIRED')
                inventory.append({'unique_id':obj['instance_id'],'version_guid':binding['version_id']})
            need(len({x['unique_id'] for x in inventory}) == len(inventory),'MODEL_DUPLICATE_SELECTED_INSTANCE')
            inventory=model_capture_inventory(packet)
            need(len({x['unique_id'] for x in inventory}) == len(inventory)
                and expected['document_unique_id'] == submitted['native_document_unique_id']
                and expected['document_version_guid'] == observation['document_before']['document_version_guid'].lower()
                and expected['document_is_modified'] is observation['document_before']['is_modified']
                and packet['native_expectation_before'] == packet['native_expectation_after'] == expected
                and expected['objects'] == inventory,
                'CURRENT_HOST_EXPECTATION_EXACT_MODEL_INVENTORY_MISMATCH')
            scope = {**deepcopy(submitted),'snapshot_id':packet['snapshot_identity']['snapshot_id']}
        else:
            # Exact predecessor component packets remain accepted native evidence;
            # source availability and complete slot coverage are analysis matters.
            scope = capture_scope(packet,authority.policy['canonical_assessment_scope'],owner.catalogue,require_bindings=False)
            owner._capture_gate(packet,authority)
            objects = [_component_object(packet)]
        from .building_scaffold import prepare_confirmed_refresh, refresh_confirmed_from_model
        facade_refresh = prepare_confirmed_refresh(owner, packet)
        model = accepted_model_value(packet,scope,objects)
        with owner.entry.mutex:
            current_authority = owner._permission('capture_assessment')
            storage = {}
            snapshot_format = None
            namespace = owner.entry.namespace
            from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding
            installed = getattr(current_authority, '_installed_runtime', None)
            if type(installed) is InstalledRuntimeBinding and 'model_snapshot_storage' in current_authority.policy:
                snapshot_format = installed.model_snapshot_write_format(namespace)
                need(callable(getattr(owner,'retire_settled_model_predecessor',None)),
                     'MODEL_CURRENT_SNAPSHOT_ORIGINAL_RETIREMENT_OWNER_REQUIRED')
            previous = namespace.model_head(owner._session())
            document_ref = namespace.current_model_snapshot_ref(scope) if snapshot_format is not None else None
            previous_ref = document_ref
            if previous_ref is None and previous is not None:
                previous_ref = previous['value']['accepted_model_ref']
            retain_floor_functions(model,read_model(owner,previous_ref) if previous_ref else None)
            sha = digest(model);ref = {'preparation_id':'accepted-model-snapshot:'+sha,'scope':deepcopy(scope),'input_sha256':sha}
            if previous is None or previous['value']['accepted_model_ref'] != ref:
                intent = packet.get('acceptance_intent') or {'predecessor_model_head_sha256':None}
                need(intent.get('predecessor_model_head_sha256') == (previous['selection_head_sha256'] if previous else None),
                    'MODEL_ACCEPTANCE_PREDECESSOR_SELECTION_CHANGED')
                if type(installed) is InstalledRuntimeBinding and 'model_head_storage' in current_authority.policy:
                    storage['storage_format'] = installed.model_head_write_format(namespace)
            expected = previous['head_sha256'] if previous else None
            if snapshot_format is not None:
                head = namespace.publish_current_model_snapshot(
                    owner._session(), ref, model, expected, storage_format=snapshot_format,
                    reserve=owner.service.shared_broker.raw_bytes,
                    before_write=(lambda: owner.retire_settled_model_predecessor(document_ref))
                                 if document_ref is not None else None)
            else:
                with owner.service.shared_broker.raw_bytes(len(canonical(model))):
                    namespace.prepare(ref['preparation_id'],scope,sha,model)
                    need(read_model(owner,ref) == model,'MODEL_ACCEPTANCE_ORIGINAL_STORE_READBACK_REQUIRED')
                    head = namespace.append_model_head(owner._session(),ref,expected,**storage)
            owner.entry._same_original_store()
    result = {'schema_version':REPLY,'status':'MODEL_ACCEPTED','request_id':packet['request_id'],'scope':deepcopy(scope),
        'accepted_model_ref':ref,'model_head_sha256':head['selection_head_sha256'],'original_command_sha256':digest(packet),
        'original_store_persisted':True,'candidate_preparation_called':False,'ENV_called':False,'ECO_called':False,
        'SOC_called':False,'LLM_calls':0,'reason_codes':sorted({reason for obj in objects for reason in obj.get('reason_codes',[])})}
    if snapshot_format is not None:
        _after_model_acceptance(owner, result, 'predecessor_retirement', owner.retire_settled_model_predecessor, ref)
    if facade_refresh is not None:
        _after_model_acceptance(owner, result, 'facade_context_publication', refresh_confirmed_from_model, owner, facade_refresh)
    publish = (owner._load_selected_assessment if getattr(owner, '_assessment_publication_deferred', False)
               else owner.refresh_model_publication)
    _after_model_acceptance(owner, result, 'model_publication', publish)
    return result


def _after_model_acceptance(owner, result, phase, action, *args):
    # Each follow-up must close its own admission before its failure can be caught.
    try:
        with protected_admission_replay():
            action(*args)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
        owner.entry.secondary_failures.append(error)
        result.setdefault('follow_up_pending', {})[phase] = str(error)


def component_packet(model, obj, catalogue=None, *, legacy_wall=False, verified_model_ref=None,
                     object_index=None, compact_host=False):
    from .catalogue.capture_selection import scientific_adapter
    if obj.get('component_id') != 'external_wall' or not legacy_wall:
        from .component_assessment import _capture_packet
        need(catalogue is not None, 'COMPONENT_SELECTED_CATALOGUE_REQUIRED')
        options = {} if object_index is None else {'object_index': object_index}
        if compact_host:
            options['compact_host'] = True
        return _capture_packet(model, obj, catalogue, verified_model_ref=verified_model_ref, **options)
    observation = deepcopy(obj.get('native_observation'))
    need(type(observation) is dict and scientific_adapter(obj.get('component_id')) == 'original_external_wall_native_v1',
        'NATIVE_COMPONENT_SCIENTIFIC_ADAPTER_NOT_AVAILABLE')
    need({'document','wall','state_before','state_after'}<=set(observation)
        and observation.get('schema_version')!='mas-native-component-observation/1.0',
        'NATIVE_COMPONENT_SCIENTIFIC_ADAPTER_NOT_AVAILABLE_FOR_CAPTURED_FORM')
    semantic = {k:v for k,v in observation.items() if k != 'observed_at_utc'};sha = digest(semantic)
    source = model['source_packet']
    return {'schema_version':'mas-canonical-component-native-capture/1.0','status':'OBSERVED_NOT_ADMITTED',
        'assessment_scope':{k:deepcopy(model['scope'][k]) for k in ('project_id','assessment_session_id','catalogue_ref','native_document_unique_id')},
        'catalogue_ref':deepcopy(model['scope']['catalogue_ref']),'component_category':obj['component_id'],
        'request_id':'canonical-capture-'+sha,'snapshot_identity':{'snapshot_id':'canonical-component-observation-sha256:'+sha,
            'semantic_observation_sha256':sha,'full_model_snapshot':False},'observation':observation,
        **{k:deepcopy(source[k]) for k in ('source_refs','host_binding','native_expectation_before','native_expectation_after')}}


def verify_accepted_component(owner, ref, packet, *, verified_model=None):
    # Only the serial model action supplies its own exact read_model result.
    model = read_model(owner,ref) if verified_model is None else verified_model
    uid = packet.get('component_instance_id') or packet['observation']['wall']['unique_id']
    indexes = getattr(owner, '_model_object_indexes', None) if verified_model is not None else None
    index = indexes.get(uid) if indexes is not None else None
    matches = ([model['objects'][index]] if index is not None and model['objects'][index]['instance_id'] == uid
               else [obj for obj in model['objects'] if obj['instance_id'] == uid])
    from .component_assessment import COMPACT_CAPTURE
    need(model['scope'] == ref['scope'] and len(matches) == 1 and component_packet(model,matches[0],owner.catalogue,
        legacy_wall=packet.get('schema_version')=='mas-canonical-component-native-capture/1.0',
        verified_model_ref=ref if verified_model is not None or packet.get('schema_version')==COMPACT_CAPTURE else None,
        object_index=index,
        compact_host=packet.get('schema_version')==COMPACT_CAPTURE) == packet,
        'SCIENTIFIC_PREPARATION_EXACT_ACCEPTED_NATIVE_OBSERVATION_REQUIRED')
    return matches[0]


@measured('assessment.input_preparation')
def resolve_bindings(owner, ref, packet, *, native_inputs=None, task_facts=None):
    """Resolve exact selected record/Use only during explicit Analyze, in memory."""
    model=read_model(owner,ref);uid=(packet['component_instance_id'] if native_inputs is not None else packet['observation']['wall']['unique_id'])
    obj=next(row for row in model['objects'] if row['instance_id']==uid)
    return _resolve_model_object_bindings(owner,ref,model,obj,packet,native_inputs=native_inputs,task_facts=task_facts)


def _resolve_model_object_bindings(owner, ref, model, obj, packet, *, native_inputs=None, option_binding_inputs=None,
        task_facts=None):
    """Resolve an object from the caller's exact original read_model result."""
    from .imported_candidate_ranges import binding_library_choices
    from .catalogue.canonical_capture import portable_material_reference, required_slots
    uid=obj['instance_id']
    imports,active,views=_option_binding_inputs(owner) if option_binding_inputs is None else option_binding_inputs
    slots=required_slots(owner.catalogue,obj['component_id'],
        not_applicable=(native_inputs or {}).get('not_applicable_slot_ids', ()))
    gaps={};unplaced=[]
    def choices(package,slot,records):
        records=sorted(records,key=digest)
        key=digest(package),slot,digest(records)
        if key not in views:
            query={'schema_version':'mas-material-library-query/1.0','package_ref':package,'canonical_slot_id':slot}
            views[key]=binding_library_choices(owner._provider(),owner._session(),query,task_facts=task_facts,record_refs=records)
        return views[key]
    raw=[] if native_inputs is not None else deepcopy(packet['observation'].get('slot_bindings',[]))
    if not raw:
        layers=(native_inputs['slots'] if native_inputs is not None else packet['observation']['state_before'].get('compound_structure',{}).get('layers',[]))
        for layer in layers:
            # Native identity within this accepted document/snapshot, never name.
            native_uid=(layer.get('material') or {}).get('unique_id')
            facts=([layer] if native_inputs is not None else [row for row in obj.get('material_bindings',[]) if native_uid and (row.get('material') or {}).get('unique_id')==native_uid])
            if len(facts)!=1 or not facts[0].get('physical_binding'):continue
            physical=facts[0]['physical_binding']
            try:
                portable=portable_material_reference(physical,catalogue=owner.catalogue)
                if portable is not None:
                    allowed=[portable['canonical_slot_id']] if portable.get('canonical_slot_id') in slots else slots if 'canonical_slot_id' not in portable else []
                    need(bool(allowed),'THIN_MATERIAL_SLOT_NOT_APPLICABLE_TO_CAPTURED_COMPONENT')
                    found={};records=set()
                    for package,refs in imports:
                        exact=[record for record in refs if record.get('permanent_id')==portable['permanent_id'] and record.get('record_version')==portable['record_version']]
                        if not exact:continue
                        records.update(digest(record) for record in exact)
                        for slot in allowed:
                            try:
                                selected_choices=choices(package,slot,exact)
                            except ValueError as error:
                                if 'canonical_slot_id' not in portable and str(error)=='EXACT_BINDING_RECORD_NOT_IN_SELECTED_LIBRARY_SLOT':
                                    continue
                                raise
                            for record in selected_choices:
                                if record.get('record_ref') not in exact:continue
                                for option in record.get('Use_choices',[]):
                                    binding=option.get('source_binding')
                                    if (binding and binding.get('canonical_slot_id')==slot and binding.get('imported_record_ref') in exact
                                            and binding.get('library_identity',{}).get('permanent_object_id')==portable['permanent_id']):found[digest(binding)]=binding
                    need(bool(records),'THIN_EXACT_MATERIAL_RECORD_NOT_IN_SELECTED_LIBRARY')
                    need(len(found)==1,'THIN_MATERIAL_RECORD_SLOT_OR_USE_REQUIRES_EXPLICIT_CHOICE' if found else 'THIN_MATERIAL_QUALIFIED_USE_NOT_AVAILABLE')
                    selected=deepcopy(next(iter(found.values())));slot=selected['canonical_slot_id']
                else:
                    slot=physical.get('canonical_slot_id')
                    if not slot:continue
                    selected={'canonical_slot_id':slot,'library_identity':deepcopy(physical['library_identity']),
                        'release_binding':deepcopy(physical['release_binding'])}
                need(native_inputs is not None or layer.get('native_layer_id') is not None,'NATIVE_LAYER_IDENTITY_REQUIRED')
                target={'document_unique_id':model['scope']['native_document_unique_id'],'wall_unique_id':uid}
                if native_inputs is not None:
                    need(slot==layer['canonical_slot_id'],'COMPONENT_EXACT_NATIVE_DECLARED_SLOT_CHANGED')
                    raw.append({**selected,'native_layer_index':layer['native_layer_index'],
                        'native_layer_id':layer.get('native_layer_id'),'material':deepcopy(layer['material']),
                        'current_slot_instance_id':native_component_slot_id(ref, uid, obj['component_id'], layer, slot)})
                else:
                    raw.append({**selected,'native_layer_index':layer['native_index'],'native_layer_id':layer['native_layer_id'],
                        'material':deepcopy(layer['material']),
                        'current_slot_instance_id':'revit-slot-sha256:'+digest({**target,'native_layer_id':layer['native_layer_id'],'canonical_slot_id':slot})})
            except (ValueError,KeyError,TypeError) as error:
                slot=physical.get('canonical_slot_id')
                if slot in slots:gaps.setdefault(slot,[]).append('SOURCE_BINDING_LOCAL_GAP:'+str(error))
                else:unplaced.append('UNPLACED_NATIVE_MATERIAL_BINDING:'+str(error))
    counts={}
    for row in raw:
        slot=row.get('canonical_slot_id');counts[slot]=counts.get(slot,0)+1
    ambiguous={slot for slot,count in counts.items() if count>1};result=[]
    for binding in raw:
        slot=binding.get('canonical_slot_id')
        if not slot:continue
        if slot in ambiguous:gaps[slot]=['MULTIPLE_NATIVE_MATERIALS_FOR_ONE_REQUIRED_SLOT'];continue
        try:
            record=binding.get('imported_record_ref') or (binding.get('release_binding') or {}).get('record_ref')
            need(record is not None and digest(record) in active,'NATIVE_RECORD_NOT_IN_CURRENT_ADOPTED_PROJECT_LIBRARY')
            if all(binding.get(key) for key in ('imported_record_ref','qualified_Use_ref','source_profile_id')):
                selected=deepcopy(binding)
            else:
                release=binding.get('release_binding') or {};record=release.get('record_ref')
                need(record and release.get('source_profile_id'),'PHYSICAL_RECORD_PROFILE_NOT_BOUND')
                packages={digest(package):package for package,refs in imports if record in refs};matches={}
                for package in packages.values():
                    for row in choices(package,slot,[record]):
                        if row['record_ref']!=record or row['source_profile_id']!=release['source_profile_id']:continue
                        for option in row['Use_choices']:
                            value=option.get('source_binding')
                            if value and value.get('library_identity')==binding['library_identity'] and value.get('release_binding')==release:matches[digest(value)]=value
                need(len(matches)==1,'SCIENTIFIC_USE_NOT_AVAILABLE_OR_REQUIRES_EXPLICIT_CHOICE')
                selected={**deepcopy(binding),**deepcopy(next(iter(matches.values())))}
            need(not any(row['canonical_slot_id']==slot for row in result),'MULTIPLE_NATIVE_MATERIALS_FOR_ONE_REQUIRED_SLOT')
            result.append(selected)
        except (ValueError,KeyError,TypeError) as error:gaps.setdefault(slot,[]).append('SOURCE_BINDING_LOCAL_GAP:'+str(error))
    # An unplaced layer limits only still-unresolved slots; supported independent
    # exact slots remain available. No functional slot is guessed from a name.
    for slot in slots:
        if unplaced and not any(row['canonical_slot_id']==slot for row in result):gaps.setdefault(slot,[]).extend(unplaced)
    return result,gaps


def _intent(command):
    return {**deepcopy(command),'schema_version':'mas-canonical-model-analysis-intent/1.0'}


NO_START='mas-canonical-model-analysis-not-started/1.0'


def _analyze_identity(command):
    from .assessment_command import validate_command
    need(type(command) is dict and command.get('schema_version')==ANALYZE, 'CLOSED_MODEL_ANALYZE_COMMAND_REQUIRED')
    validate_command(command, read_operation=True)


def _model_intent_state(owner, command):
    scope=command['accepted_model_ref']['scope']
    sha=digest(_intent(command))
    ref={'preparation_id':'model-analysis-intent:'+sha,'scope':scope,'input_sha256':sha}
    state=owner.entry.namespace.known_preparation_state(ref['preparation_id'],scope,sha)
    return ref,state


def _no_start(command, ref, state, reason, *, original_identity=None, response_sha=None):
    if state['state']!='NOT_STARTED':return None
    return {'schema_version':NO_START,'state':'NOT_STARTED','status':'NOT_STARTED','operation_outcome':'settled',
        'request_id':command['request_id'],'original_command_sha256':digest(command),
        'accepted_model_ref':deepcopy(command['accepted_model_ref']),'input_context_sha256':command['input_context_sha256'],
        'scope':deepcopy(ref['scope']),'intent_ref':ref,'original_store_persisted':False,
        'no_operation':{'phase':'before_original_prepare','Store_written':False,'original_request_known':False},
        'reason_codes':[reason],'recovery_origin':deepcopy(original_identity),'original_rejection_response_sha256':response_sha,
        'read_only_reconciliation':True,'ENV_called':False,'ECO_called':False,'SOC_called':False,'LLM_calls':0}


def read_original_analyze_rejection(service, command, original_response, *, original_identity):
    """Existing Owner/handoff only; no caller response or new task is accepted."""
    owner=getattr(service,'canonical_assessment',None)
    if owner is None:return None
    try:
        service._serial();_analyze_identity(command)
        need(type(original_identity) is dict and set(original_identity)=={'owner_pid','transport_instance_id'}
            and type(original_identity['owner_pid']) is int and original_identity['owner_pid']>0
            and type(original_identity['transport_instance_id']) is str and bool(original_identity['transport_instance_id']),
            'EXACT_RETAINED_ORIGINAL_OWNER_ORIGIN_REQUIRED')
        need(type(original_response) in (tuple,list) and len(original_response)==2 and original_response[0] in (422,503)
            and type(original_response[1]) is bytes,'EXACT_ORIGINAL_RETURNED_REJECTION_REQUIRED')
        raw=original_response[1];value=json.loads(raw)
        if original_response[0]==503:
            need(value.get('schema_version')=='mas-current-design-eco-owner-return/0.1-source'
                and value.get('status')=='unavailable','EXACT_ORIGINAL_LEGACY_ERROR_REQUIRED')
            return _read_original_model_error(owner,command,original_response,original_identity)
        direct = no_start_proof(command,value)
        if direct:
            need(value.get('recovery_origin') is None and value.get('original_rejection_response_sha256') is None,
                 'EXACT_ORIGINAL_UNADORNED_NO_START_REQUIRED')
            reason,=value['reason_codes']
        else:
            reason=value.get('reason')
            need(value.get('schema_version')=='mas-material-pipeline-status/1.0' and value.get('status')=='unavailable'
                and reason in ('MODEL_ANALYZE_SAVED_PROJECT_INPUTS_CHANGED','ACCEPTED_MODEL_SNAPSHOT_RETIRED'),
                'ORIGINAL_SPECIFIC_PRE_INTENT_REJECTION_REQUIRED')
        ref=command['accepted_model_ref'];need(set(ref)=={'preparation_id','scope','input_sha256'}
            and ref['scope']['project_id']==owner.entry.project['project_id'],'ORIGINAL_REJECTION_SAME_PROJECT_STORE_REQUIRED')
        from mas_installed_product.backend.reviewed_material_store import AcceptedModelSnapshotRetired
        try:
            read_model(owner,ref)
        except AcceptedModelSnapshotRetired:
            if not direct:
                need(reason=='ACCEPTED_MODEL_SNAPSHOT_RETIRED','ORIGINAL_SPECIFIC_PRE_INTENT_REJECTION_REQUIRED')
                reason='MODEL_ANALYZE_CURRENT_ACCEPTED_SNAPSHOT_REQUIRED'
        else:
            need(direct or reason=='MODEL_ANALYZE_SAVED_PROJECT_INPUTS_CHANGED',
                 'ORIGINAL_SPECIFIC_PRE_INTENT_REJECTION_REQUIRED')
        intent,state=_model_intent_state(owner,command)
        return _no_start(command,intent,state,reason,original_identity=original_identity,response_sha=digest_raw(raw))
    except (ValueError,KeyError,TypeError,OSError,RuntimeError):return None


def digest_raw(raw):
    import hashlib
    return hashlib.sha256(raw).hexdigest()


def no_start_proof(command, value):
    if type(command) is not dict or type(value) is not dict:return False
    try:
        _analyze_identity(command);sha=digest(_intent(command));ref=command['accepted_model_ref']
        return (value.get('schema_version')==NO_START and value.get('state')==value.get('status')=='NOT_STARTED'
            and value.get('operation_outcome')=='settled' and value.get('original_store_persisted') is False
            and value.get('request_id')==command['request_id'] and value.get('original_command_sha256')==digest(command)
            and value.get('accepted_model_ref')==ref and value.get('scope')==ref['scope']
            and value.get('input_context_sha256')==command['input_context_sha256']
            and value.get('intent_ref')=={'preparation_id':'model-analysis-intent:'+sha,'scope':ref['scope'],'input_sha256':sha}
            and value.get('no_operation')=={'phase':'before_original_prepare','Store_written':False,'original_request_known':False}
            and value.get('read_only_reconciliation') is True and value.get('reason_codes') in
                (['MODEL_ANALYZE_SAVED_PROJECT_INPUTS_CHANGED'],['MODEL_ANALYZE_CURRENT_ACCEPTED_SNAPSHOT_REQUIRED'],
                 ['EXACT_SAVED_ORIGINAL_PROJECT_CONTEXT_REQUIRED']))
    except (ValueError,KeyError,TypeError):return False


@measured('assessment.complete_task', role='assessment')
def analyze_model(owner, command):
    owner._permission('analyze_assessment')
    refresh_project_inputs(owner)
    _analyze_identity(command)
    from mas_installed_product.backend.reviewed_material_store import AcceptedModelSnapshotRetired
    ref = command['accepted_model_ref']
    try:
        model = read_model(owner,ref)
    except AcceptedModelSnapshotRetired:
        return _read_model_precondition_failure(owner,command,'MODEL_ANALYZE_CURRENT_ACCEPTED_SNAPSHOT_REQUIRED')
    with owner.entry.namespace.model_analysis_scope(owner._session(), ref, model) as object_indexes:
        owner._model_object_indexes = object_indexes
        try:
            return _analyze_model_selected(owner, command, ref, model)
        finally:
            owner._model_object_indexes = None


def _read_model_precondition_failure(owner, command, reason):
    intent,state=_model_intent_state(owner,command)
    rejected=_no_start(command,intent,state,reason)
    if rejected is not None:
        return rejected
    return _analysis_response(owner,command,state)


def _analyze_model_selected(owner, command, ref, model):
    scientific_scope = model_scientific_scope(model, owner.catalogue)
    head = owner.entry.namespace.model_head(owner._session())
    if head is None or head['value']['accepted_model_ref']!=ref:
        return _read_model_precondition_failure(owner,command,'MODEL_ANALYZE_CURRENT_ACCEPTED_SNAPSHOT_REQUIRED')
    if not has_saved_project_context(owner.context_view, ref['scope']):
        return _read_model_precondition_failure(owner,command,'EXACT_SAVED_ORIGINAL_PROJECT_CONTEXT_REQUIRED')
    intent = _intent(command);sha = digest(intent);prep = 'model-analysis-intent:'+sha;scope = model['scope'];ns = owner.entry.namespace
    current_refs = head['value'].get('component_inputs',{})
    objects = _analysis_objects(model,scientific_scope)
    projected = getattr(owner,'_model_projection_parts',None)
    terminal_basis = {}
    if projected and projected.get('ref') == ref and projected.get('terminal_inputs') == current_refs:
        terminal_basis = projected['terminal_basis']
    else:
        selected_ids = {obj['instance_id'] for obj in objects}
        for uid,current in current_refs.items():
            if uid not in selected_ids:
                continue
            frozen = ns.preparation(current['preparation_id'],current['scope'],current['input_sha256'])
            need(digest(frozen) == current['input_sha256'] and frozen['scope'] == current['scope'],
                 'MODEL_PUBLICATION_EXACT_FROZEN_COMPONENT_REQUIRED')
            pending = _terminal_companion_slots(frozen)
            if pending:
                terminal_basis[uid] = pending
    if command!=analyze_command(owner,ref,command['path_id'],scientific_scope=scientific_scope,
            terminal_basis=terminal_basis,execution_policy=command.get('execution_policy')):
        return _read_model_precondition_failure(owner,command,'MODEL_ANALYZE_SAVED_PROJECT_INPUTS_CHANGED')
    from .assessment_command import ACTUAL_FIRST_MODEL_POLICY, selected_model_execution_fields
    actual_first = command.get('execution_policy') == ACTUAL_FIRST_MODEL_POLICY
    if actual_first:
        need(selected_model_execution_fields(owner) == {'execution_policy':ACTUAL_FIRST_MODEL_POLICY},
             'INSTALLED_ACTUAL_FIRST_MODEL_READER_REQUIRED')
    with owner.entry.mutex:
        from .assessment_command import validate_current_generation
        validate_current_generation(owner, command)
        ns.prepare(prep,scope,sha,intent)
        if ns.known_preparation_state(prep,scope,sha)['state'] in ('NOT_STARTED', 'PREPARED'):
            ns.check_storage_capacity()
        job,execute = ns.claim(prep,command['request_id'],scope,sha)
        ns.bind_model_analysis(owner._session(),ref,{'preparation_id':prep,'scope':scope,'input_sha256':sha})
        if not execute:
            known = ns.status(job,scope,sha)
            owner.refresh_model_publication()
            return _analysis_response(owner,command,known)
    refs,results,gaps = [],[],{}
    reference_refs,reference_gaps = [],{}
    workflows=[]
    component_outcomes={}
    processed_ids = set()
    range_processed_ids = set()
    stopped = False
    stopped_for_request = False
    explicitly_ended = False
    unsettled_workflows = []
    normal_stop = getattr(owner, '_normal_stop_requested', lambda: False)
    pause_at_boundary = getattr(owner, '_model_pause_at_boundary', None)

    def stop_before_next(*, close=False):
        nonlocal stopped, stopped_for_request, explicitly_ended
        request_stop = getattr(owner, '_model_stop_requested', None)
        signal = request_stop(command, close=close) if callable(request_stop) else False
        if signal is True or signal == 'end':
            stopped_for_request = True
            explicitly_ended = explicitly_ended or signal == 'end'
        stopped = stopped or stopped_for_request or normal_stop()
        return stopped

    import time
    started = time.time()
    object_count=len(objects)
    from .component_assessment import COMPACT_CAPTURE
    from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding
    installed = getattr(owner.service.pipeline_authority, '_installed_runtime', None)
    installation = getattr(getattr(installed, 'lifecycle', None), 'record', {})
    compact_host = (type(installed) is InstalledRuntimeBinding
                    and COMPACT_CAPTURE in installation.get('minimum_store_reader', ()))
    owner.publish_analysis_progress(request_id=command['request_id'], accepted_model_ref=deepcopy(ref),
        scope=deepcopy(scope), stage='Binding materials', status='Running', started_utc=started,
        processed=0, completed=0, reused=0, missing=0, failed=0,
          total=object_count, instance_id=None, last_saved_result_ref=None,
          phases={'Reading model':{'completed':len(model['objects']),'total':len(model['objects']),'status':'Completed'},
              **{name:{'completed':0,'processed':0,'reused':0,'missing':0,'failed':0,'total':object_count,
                  'status':'Pending' if object_count else 'Not required'} for name in ('Binding materials','ENV','LCC')},
              **{name:{'completed':0,'processed':0,'reused':0,'missing':0,'failed':0,
                  'total':object_count if command['path_id']=='Path_B' else 0,
                  'status':'Pending' if command['path_id']=='Path_B' and object_count else 'Not required'}
                  for name in ('SOC','Quality','Report')},
              'Shared building costs':{'completed':0,'total':1,'status':'Pending'},
              'Reference ranges':{'completed':0,'total':object_count,'status':'Pending' if object_count else 'Not required'},
              'Saving results':{'completed':0,'total':1,'status':'Pending'}})
    reused = 0
    whole_building = scientific_scope is not None
    task_facts, reference_pools = {}, {}
    batch = {'model':model, 'ref':ref, 'scientific_scope':scientific_scope, 'dirty':set(), 'task_facts':task_facts}
    batch_size = max(1, (object_count + 15) // 16)
    last_publication = time.monotonic()
    first_domain_published = False
    immediate_publication_done = False
    task_reference = {'accepted_model_ref':deepcopy(ref),'slots':{},'contributing_packages':[]}
    owner._model_analysis_batch = batch
    from .environment_reference_ranges import ensure_ranges

    @measured('assessment.reference_analysis')
    def prepare_component_range(current, *, check_publication_change=False):
        uid=current['scope']['component_instance_id']
        if uid in range_processed_ids:return
        owner.publish_analysis_progress(stage='Preparing reference ranges', instance_id=uid,
            phase='Reference ranges',phase_state={'completed':len(range_processed_ids),'total':object_count,'status':'Running'})
        actual=ns.assessment_operation_state(current)
        prepared=ns.preparation(current['preparation_id'],current['scope'],current['input_sha256'])
        if actual['state']=='COMPLETED':
            range_actual=actual['sealed_result']
        else:
            domain_results,_=_domain_readbacks(owner,current,prepared)
            range_actual=domain_results.get('ENV')
        if range_actual is None:
            reference_gaps[uid]=['REFERENCE_ACTUAL_ENV_RESULT_UNAVAILABLE']
            owner.record_analysis_phase('Reference ranges',uid,missing=True)
            range_processed_ids.add(uid)
            return
        reference_failed=False
        reference_revision=ns.model_publication_stamp(owner._session())[0] if check_publication_change else None
        try:
            missing_slots=sorted({slot['slot_id'] for slot in prepared['slots']}-task_reference['slots'].keys())
            if missing_slots:
                added=reference_dependencies(owner,ref,slots=missing_slots)
                task_reference['slots'].update(added['slots'])
                for package in added['contributing_packages']:
                    if package not in task_reference['contributing_packages']:
                        task_reference['contributing_packages'].append(package)
                task_reference['contributing_packages'].sort(key=canonical)
            owner._model_reference_dependencies=deepcopy(task_reference)
            reference=ensure_ranges(owner,prepared,range_actual,task_facts=task_facts,reference_pools=reference_pools)
            reference_failed=reference['state']=='FAILED'
            if reference.get('reference_reuse_binding'):
                component_outcomes.setdefault(uid,{})['reference_reuse_binding']=deepcopy(reference['reference_reuse_binding'])
            component_outcomes.setdefault(uid,{})['reference_actual_result_ref']=(deepcopy(reference['reference_reuse_binding']['source_actual_result_ref'])
                if reference.get('reference_reuse_binding') else {key:range_actual[key] for key in ('result_id','result_sha256')})
            component_outcomes[uid]['reference_actual_domain']='assessment' if actual['state']=='COMPLETED' else 'ENV'
            if reference['state']=='COMPLETED':
                facts = reference['sealed_result']['result'].get('facts', {})
                coverage = facts.get('slots', [])
                if not coverage or any(row.get('status') != 'available' for row in coverage):
                    reference_gaps[uid] = ['REFERENCE_RESULT_COVERAGE_INCOMPLETE']
                reference_ref={k:reference['sealed_result'][k] for k in ('result_id','result_sha256')}
                reference_refs.append(reference_ref)
                if actual['state']=='COMPLETED' and not reference.get('reference_reuse_binding'):ns.bind_model_reference(owner._session(),ref,current,reference_ref)
            else:
                reference_gaps[uid]=['ORIGINAL_REFERENCE_TASK_'+str(reference['state'])]
        except (ValueError,KeyError,TypeError) as error:
            reference_gaps[uid]=['REFERENCE_PREPARATION_LOCAL_GAP:'+str(error)]
        owner.record_analysis_phase('Reference ranges',uid,missing=uid in reference_gaps and not reference_failed,failed=reference_failed,
            reused=bool(reference.get('reference_reuse_binding')) if uid not in reference_gaps else False)
        range_processed_ids.add(uid)
        if reference_revision is not None and ns.model_publication_stamp(owner._session())[0] != reference_revision:
            batch['dirty'].add(uid)

    def publish_due(*, first=False, check_count=True):
        nonlocal last_publication, immediate_publication_done
        now = time.monotonic()
        count_due = check_count and len(batch['dirty']) >= batch_size
        time_due = now - last_publication >= 5.0
        if (batch['dirty'] and (first or count_due or time_due)
                and not stop_before_next() and not unsettled_workflows):
            owner.refresh_model_publication(model_batch=batch)
            last_publication = time.monotonic()
            immediate_publication_done = True
            return True
        return False

    def domain_saved(domain, current):
        """Publish every committed domain before dispatching dependent/next work.

        A five-second due check without a timer can leave a saved ENV result
        hidden throughout a long ECO call. Domain commits are publication
        boundaries; batching still applies to other progress-only updates.
        """
        nonlocal first_domain_published
        uid=current['scope']['component_instance_id']
        batch['dirty'].add(uid)
        batch['assessed_inputs'][uid] = current
        if domain == 'ENV' and not stop_before_next():
            prepare_component_range(current)
        # BIM-MAS speed-up: the first committed domain publishes at once; later domain commits
        # publish when the 5-second publication interval is due (each component's ECO call is
        # short), so a large model no longer republishes after every single domain commit.
        published = publish_due(first=not first_domain_published, check_count=False)
        if domain == 'ENV':
            first_domain_published |= published

    batch['domain_saved']=domain_saved
    batch['assessed_inputs'] = {}
    try:
        if model.get('selection_scope'):
            owner.refresh_model_publication(model_batch=batch)
        adopted_instances = set()
        if command['path_id']=='Path_B' and command.get('operation_generation_sha256') is not None and not stop_before_next():
            from .path_b import adopted_role_workflows
            batch['adopted_role_workflows'] = adopted_role_workflows(owner, ref)
            batch['input_context_sha256'] = command['input_context_sha256']
        compared_context, compared_choices_sha = None, None
        for obj in objects:
            if pause_at_boundary is not None:
                pause_at_boundary(command, normal_stop)
            if stop_before_next() or unsettled_workflows:break
            ns.check_storage_capacity()
            uid = obj['instance_id']
            current = None
            path_b_entered = False
            presentation_changed = True
            try:
                owner.publish_analysis_progress(stage='Binding materials', instance_id=uid,
                    phase='Binding materials',phase_state={'status':'Running'})
                packet = component_packet(model,obj,owner.catalogue,verified_model_ref=ref,
                    object_index=owner._model_object_indexes[uid], compact_host=compact_host)
                try:
                    if compared_context is not owner.context_view:
                        compared_context = owner.context_view
                        compared_choices_sha = _source_choices_sha(compared_context)
                    prepared=_reusable_input(owner,ref,obj,verified_model=model,source_choices_sha=compared_choices_sha)
                except (ValueError,KeyError,TypeError):
                    prepared=None
                binding_reused=prepared is not None
                if prepared is None:
                    prepared = owner._prepare_scientific_capture(packet,accepted_model_ref=ref,verified_model=model,
                        task_facts=task_facts)
                current = {k:deepcopy(prepared[k]) for k in ('preparation_id','scope','input_sha256')};refs.append(current)
                ns.bind_model_component(owner._session(),ref,current)
                if not binding_reused:
                    batch['dirty'].add(uid)
                from .assessment_command import component_request_identity, generation_fields
                body = {'schema_version':'mas-canonical-assessment-analyze/1.0',**deepcopy(current),'path_id':command['path_id'],
                    **generation_fields(command)}
                body['request_id']=component_request_identity(body)
                prior_actual=ns.assessment_operation_state(current)
                owner.record_analysis_phase('Binding materials', uid, reused=binding_reused)
                reused += int(prior_actual.get('state') == 'COMPLETED')
                owner.publish_analysis_progress(stage='Calculating ENV and costs', reused=reused)
                if stop_before_next():
                    break
                if command['path_id']=='Path_A' and prior_actual['state']=='COMPLETED':
                    outcome = prior_actual
                else:
                    path_b_entered = command['path_id']=='Path_B'
                    outcome = owner.analyze(body,compact_role_progress=True)
                presentation_changed = not (binding_reused and 'adopted_role_request_id' in outcome)
                if not presentation_changed:
                    adopted_instances.add(uid)
                if outcome.get('schema_version') == 'mas-canonical-path-b-result/1.0':
                    from .path_b import model_workflow_outcome
                    workflow = model_workflow_outcome(uid, outcome)
                    workflows.append(workflow)
                    if outcome['state']!='COMPLETED':gaps[uid]=['ORIGINAL_PATH_B_WORKFLOW_'+outcome['state']]
                    if outcome.get('operation_outcome') == 'unknown':
                        unsettled_workflows.append({'instance_id':uid,
                            'request_id':body['request_id'],
                            'run_id':workflow['agent_run_ref']['run_id'],
                            'scientific_input_ref':deepcopy(current),
                            'reason':'ORIGINAL_PATH_B_OPERATION_OUTCOME_UNKNOWN'})
                state = ns.assessment_operation_state(current)
                disposition={key:deepcopy(outcome[key]) for key in ('state','analysis_stage','domain','job_id',
                    'preparation_id','scope','input_sha256') if key in outcome}
                disposition.update(parent_state=state['state'],scientific_input_ref=deepcopy(current))
                component_outcomes.setdefault(uid,{}).update(disposition)
                if state.get('state') == 'COMPLETED':
                    from .domain_execution import is_reference_parent
                    if outcome.get('operation_outcome') == 'unknown' and is_reference_parent(state['sealed_result']):
                        gaps[uid] = ['ORIGINAL_PATH_B_OPERATION_OUTCOME_UNKNOWN']
                    else:
                        if _incomplete_component_coverage(owner, current, state['sealed_result']):
                            gaps[uid] = ['SCIENTIFIC_COMPONENT_COVERAGE_INCOMPLETE']
                        results.append({k:state['sealed_result'][k] for k in ('result_id','result_sha256')})
                else:
                    if outcome.get('analysis_stage')=='domain' and outcome.get('state')!='COMPLETED':
                        gaps[uid]=['ORIGINAL_COMPONENT_DOMAIN_ANALYSIS_'+str(outcome.get('state','UNKNOWN'))+':'+outcome['domain']]
                    else:
                        gaps[uid] = ['ORIGINAL_COMPONENT_ANALYSIS_'+str(state.get('state','UNKNOWN'))]
            except (ValueError,KeyError,TypeError) as error:
                if path_b_entered:
                    raise  # A role intent or effect may already exist in the original Store.
                gaps[uid] = ['COMPONENT_ANALYSIS_LOCAL_GAP:'+str(error)]
            if current is not None:
                from .domain_execution import record_saved_domain_progress
                record_saved_domain_progress(owner,current)
            processed_ids.add(uid)
            owner.record_analysis_phase('Binding materials',uid,missing=uid not in component_outcomes,only_if_unseen=True)
            for phase in ('ENV','LCC'):
                owner.record_analysis_phase(phase,uid,missing=True,only_if_unseen=True)
            if command['path_id']=='Path_B':
                for phase in ('SOC','Quality','Report'):
                    owner.record_analysis_phase(phase,uid,missing=True,only_if_unseen=True)
            owner.publish_analysis_progress(processed=len(processed_ids),
                completed=len(results), missing=len(gaps), reused=reused, last_saved_result_ref=deepcopy(results[-1]) if results else None)
            if current is not None and not stop_before_next() and not unsettled_workflows:
                prepare_component_range(current, check_publication_change=not presentation_changed)
            if current is not None and uid in component_outcomes:
                batch['assessed_inputs'][uid] = current
            if presentation_changed or uid in batch['assessed_inputs']:
                batch['dirty'].add(uid)
            publish_due(first=len(processed_ids)==1 and not immediate_publication_done)
        if not refs and not gaps and not stopped:
            gaps['model_scope'] = ['NO_SUPPORTED_BOUND_COMPONENT_IN_ACCEPTED_SCOPE']
        from .building_scaffold import finalize_facade_work_package
        shared_contributions=None
        if not unsettled_workflows and pause_at_boundary is not None:
            pause_at_boundary(command, normal_stop)
        if not stop_before_next() and not unsettled_workflows:
            need(len(processed_ids)==len(objects) and (actual_first or len(range_processed_ids)==len(refs)),
                'MODEL_ANALYSIS_COMPLETE_SCOPE_NOT_VERIFIED')
            owner.publish_analysis_progress(stage='Reading shared building costs',instance_id=None,
                phase='Shared building costs',phase_state={'status':'Running'})
            shared_contributions=finalize_facade_work_package(owner.service,ref,refs,workflow_path={'Path_A':'path_a','Path_B':'path_b'}[command['path_id']])
            shared_missing=shared_contributions.get('status')!='available'
            owner.publish_analysis_progress(phase='Shared building costs',phase_state={'completed':1,'processed':1,
                'missing':int(shared_missing),'status':'Completed with gaps' if shared_missing else 'Completed'})
            from .canonical_projection import project_shared_building_contributions
            project_shared_building_contributions({'building':{}},shared_contributions,ref)
            if actual_first:
                # This is the original saved work-package envelope, not a second
                # cost result. Publish it before the longer reference stage.
                batch['shared_building_contributions']=deepcopy(shared_contributions)
                owner.refresh_model_publication(model_batch=batch)
        if actual_first and not stop_before_next() and not unsettled_workflows:
            need(len(range_processed_ids)==len(refs),'MODEL_REFERENCE_COMPLETE_SCOPE_NOT_VERIFIED')
        if not unsettled_workflows and pause_at_boundary is not None:
            pause_at_boundary(command, normal_stop, close=True)
        stop_before_next(close=True)
        authority = owner._permission('analyze_assessment')
        owner.publish_analysis_progress(stage='Saving results', instance_id=None,
            phase='Reference ranges',phase_state={'completed':len(range_processed_ids),'processed':len(range_processed_ids),'total':len(refs),
                'status':'Outcome unknown' if unsettled_workflows else 'Stopped' if stopped and len(range_processed_ids)<len(refs) else
                    ('Completed with gaps' if reference_gaps else 'Completed') if refs else 'Not required'})
        owner.publish_analysis_progress(phase='Saving results',phase_state={'status':'Running'})
        value = {'result_id':job+'_RESULT','scope':scope,'input_sha256':sha,'sealed':True,
            'accepted_model_ref':deepcopy(ref),'input_context_sha256':command['input_context_sha256'],
            'analysis_status':'OUTCOME_UNKNOWN' if unsettled_workflows else 'STOPPED' if stopped else 'WAITING' if gaps or reference_gaps else 'COMPLETED',
            'scientific_input_refs':refs,'result_refs':results,
            'reference_result_refs':reference_refs,'reference_reason_codes':reference_gaps,
            'workflow_outcomes':workflows,'component_outcomes':component_outcomes,
            'shared_building_contributions':deepcopy(shared_contributions),
            'resolved_context_sha256':digest(_terminal_scoped_context(context_identity(owner),terminal_basis)),
            'reason_codes':gaps,'formal_consumption_allowed':False,'read_starts_calculation':False}
        if unsettled_workflows:
            # A saved partial summary is not a receipt for unresolved role writes.
            value['operation_outcome']='unknown'
            value['unsettled_workflow_refs']=deepcopy(unsettled_workflows)
            value['unprocessed_instance_ids']=sorted({obj['instance_id'] for obj in objects}-processed_ids)
        if scientific_scope is not None:value['scientific_scope']=deepcopy(scientific_scope)
        if stopped:
            value['stop_observation']={'reason':('ORIGINAL_MODEL_REQUEST_END_AT_SAFE_BOUNDARY' if explicitly_ended
                else 'ORIGINAL_MODEL_REQUEST_STOP_AT_SAFE_BOUNDARY' if stopped_for_request
                else 'ORIGINAL_OWNER_NORMAL_STOP_AT_SAFE_BOUNDARY'),
                'processed_instance_ids':sorted(processed_ids),
                'unprocessed_instance_ids':sorted({obj['instance_id'] for obj in objects}-processed_ids),
                'unprocessed_reference_instance_ids':sorted({row['scope']['component_instance_id'] for row in refs}-range_processed_ids),
                'shared_building_costs_processed':shared_contributions is not None}
        with owner.entry.mutex:
            state = _seal_model_summary(owner, authority, job, scope, sha, value)
        response = _analysis_response(owner,command,state)
        publication_error = None
        try:
            if batch is None:owner.refresh_model_publication()
            else:
                batch['dirty'].update(adopted_instances)
                owner.refresh_model_publication(model_batch=batch,terminal=True)
        except Exception as error:
            # The sealed terminal result remains the primary original outcome.
            owner.entry.secondary_failures.append(error)
            publication_error = str(error)
        phase_items=getattr(owner,'_analysis_phase_items',{})
        failed_instances={uid for items in phase_items.values() for uid,item in items.items() if item['failed']}
        missing_instances=(set(gaps) | set(reference_gaps) |
            {uid for items in phase_items.values() for uid,item in items.items() if item['missing']}) - failed_instances
        if stopped or unsettled_workflows:
            for phase,phase_state in getattr(owner,'_analysis_progress',{}).get('phases',{}).items():
                if phase_state.get('status') in ('Running','Pending') and phase!='Saving results':
                    owner.publish_analysis_progress(phase=phase,phase_state={'status':'Outcome unknown' if unsettled_workflows else 'Stopped'})
        closed_status = 'Ended' if explicitly_ended else 'Stopped'
        owner.publish_analysis_progress(stage='Outcome unknown' if unsettled_workflows else closed_status if stopped else 'Completed',
               status='Outcome unknown' if unsettled_workflows else closed_status if stopped else 'Completed with gaps' if missing_instances or failed_instances else 'Completed',
              missing=len(missing_instances), failed=len(failed_instances), last_saved_result_ref=deepcopy(results[-1]) if results else None,
              original_result_ref=deepcopy(response.get('original_result_ref')),
              publication_status='pending_rebuild' if publication_error else 'current',
              publication_error=publication_error,
              phase='Saving results',phase_state={'completed':1,'status':'Completed'})
        return response
    except BaseException as primary:
        for phase,phase_state in list(getattr(owner,'_analysis_progress',{}).get('phases',{}).items()):
            if phase_state.get('status')=='Running':
                owner.publish_analysis_progress(phase=phase,phase_state={'status':'Failed','failed':phase_state.get('failed',0)+1})
        owner.publish_analysis_progress(stage='Failed', status='Failed', failed=1, reason=str(primary))
        owner.entry.last_failure = primary
        try:
            failed_state = ns.terminal(job,scope,sha,'FAILED')
            if failed_state['state'] == 'FAILED':
                owner.refresh_model_publication(model_batch=batch)
        except BaseException as secondary:
            owner.entry.secondary_failures.append(secondary)
        raise
    finally:
        task_facts.clear()
        reference_pools.clear()
        owner._model_analysis_batch=None


def _incomplete_component_coverage(owner, current, saved):
    from .domain_execution import assessment_domain_results, is_reference_parent
    children = {}
    if is_reference_parent(saved):
        prepared = owner.entry.namespace.preparation(current['preparation_id'],current['scope'],current['input_sha256'])
        children = assessment_domain_results(owner, prepared, saved)
    def rows(domain):
        return (children.get(domain) or saved)['result']['facts'].get('slots', [])
    return (any((row.get('ENV') or {}).get('cumulative_excluding_D',{}).get('status') != 'available' for row in rows('ENV'))
            or any((row.get('ECO') or {}).get('status') != 'available' for row in rows('ECO')))


def _seal_model_summary(owner, authority, job, scope, sha, value):
    from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding
    ns = owner.entry.namespace
    choice = getattr(authority, 'policy', {}).get('reviewed_result_storage', {})
    if 'model_summary_source_ref' in choice:
        installed = getattr(authority, '_installed_runtime', None)
        need(type(installed) is InstalledRuntimeBinding, 'CANONICAL_MODEL_SUMMARY_ORIGINAL_INSTALLED_AUTHORITY_REQUIRED')
        storage = installed.reviewed_result_write_format(ns, model_summary=True)
        need(storage is not None, 'CANONICAL_MODEL_SUMMARY_STORAGE_NOT_SELECTED')
        value = {**value, 'schema_version':COMPACT_SUMMARY, 'storage_format':storage,
                 'local_project_binding':deepcopy(owner.entry.project)}
        return ns.seal(job, scope, sha, value, storage_format=storage)
    facts = {'schema_version':SUMMARY,
        **{k:deepcopy(value[k]) for k in ('scope','accepted_model_ref','input_context_sha256','analysis_status',
            'scientific_input_refs','result_refs','reason_codes','component_outcomes','shared_building_contributions')}}
    facts.update({key:deepcopy(value[key]) for key in ('scientific_scope','stop_observation',
        'operation_outcome','unsettled_workflow_refs','unprocessed_instance_ids') if key in value})
    value = {**value, 'facts':facts, 'report_view':deepcopy(facts), 'explanation_view':deepcopy(facts),
             'local_project_binding':deepcopy(owner.entry.project)}
    return ns.seal(job, scope, sha, value)


def original_model_analysis_state(owner, command):
    """Read the exact original start under current read permission, without replay."""
    _analyze_identity(command)
    owner._permission('read_assessment')
    ref = command['accepted_model_ref']
    need(ref['scope']['project_id'] == owner.entry.project['project_id'], 'ORIGINAL_MODEL_SUMMARY_PROJECT_REQUIRED')
    sha = digest(_intent(command))
    with owner.entry.mutex:
        state = owner.entry.namespace.resolve_start('model-analysis-intent:' + sha, command['request_id'], ref['scope'], sha)
        if state['state'] == 'COMPLETED':
            result = state['sealed_result']['result']
            need(result.get('accepted_model_ref') == ref and result.get('input_context_sha256') == command['input_context_sha256']
                 and result.get('input_sha256') == sha and result.get('scope') == ref['scope'] and result.get('sealed') is True,
                 'ORIGINAL_MODEL_SUMMARY_COMMAND_BINDING_REQUIRED')
        return state


def _analysis_response(owner, command, state, *, display_only=False):
    value = (state.get('sealed_result') or {}).get('result',{})
    from .assessment_command import generation_fields
    response = {'schema_version':ANALYSIS,**generation_fields(command),'request_id':command['request_id'],'original_command_sha256':digest(command),
        'accepted_model_ref':deepcopy(command['accepted_model_ref']),'input_context_sha256':command['input_context_sha256'],
        'state':state['state'],'analysis_status':value.get('analysis_status',
            'FAILED' if state['state']=='FAILED' else 'INTERRUPTED' if state['state']=='INTERRUPTED' else 'PENDING'),
        'scientific_input_refs':deepcopy(value.get('scientific_input_refs',[])), 'result_refs':deepcopy(value.get('result_refs',[])),
        'reference_result_refs':deepcopy(value.get('reference_result_refs',[])),
        'reference_reason_codes':deepcopy(value.get('reference_reason_codes',{})),
        'workflow_outcomes':deepcopy(value.get('workflow_outcomes',[])) if not display_only else [],
        'reason_codes':deepcopy(value.get('reason_codes',{})), 'original_store_persisted':state['state']=='COMPLETED',
        'original_result_ref':{k:state['sealed_result'][k] for k in ('result_id','result_sha256')} if state.get('sealed_result') else None}
    if display_only:
        from .path_b import model_workflow_outcome
        response['workflow_outcomes'] = [deepcopy(model_workflow_outcome(row['instance_id'], row)
            if type(row.get('agent_run')) is dict else row) for row in value.get('workflow_outcomes', [])]
    if value.get('schema_version') == COMPACT_SUMMARY or display_only:
        response['original_result_payload_included'] = False
    else:
        response['original_result'] = deepcopy(value) if state['state']=='COMPLETED' else None
    if 'component_outcomes' in value:response['component_outcomes']=deepcopy(value['component_outcomes'])
    if 'shared_building_contributions' in value:response['shared_building_contributions']=deepcopy(value['shared_building_contributions'])
    for key in ('scientific_scope','stop_observation','operation_outcome','unsettled_workflow_refs','unprocessed_instance_ids'):
        if key in value:response[key]=deepcopy(value[key])
    from .execution_summary import model_execution
    response['execution_summary'] = model_execution(response)
    return response


def reference_dependencies(owner, model_ref, prepared_rows=(), *, slots=None, read_imports=None):
    """Potential reference metadata, once per unique slot in this publication."""
    if slots is None:
        slots=sorted({slot['slot_id'] for row in prepared_rows for slot in row.get('slots',[])})
    snapshot={'accepted_model_ref':deepcopy(model_ref),'slots':{},'contributing_packages':[]}
    if not slots:return snapshot
    try:
        from .imported_candidate_ranges import registered_imports
        imports = registered_imports(owner) if read_imports is None else read_imports()
        packages=[package for package,_ in imports]
        installed=getattr(owner.service.pipeline_authority,'_installed_runtime',None)
        with protected_admission_replay(), (installed.library_read_scope() if installed is not None and getattr(installed,'_library_read_scope',None) is None else nullcontext()):
            provider=owner._provider()
            for slot in slots:
                try:
                    value=provider.potential_reference_index(packages=packages,canonical_slot_id=slot)
                except (ValueError, KeyError, TypeError) as error:
                    snapshot['slots'][slot]={'status':'unknown','reason_codes':[
                        'REFERENCE_INDEX_UNAVAILABLE:'+type(error).__name__+':'+str(error)]}
                    continue
                snapshot['slots'][slot]={'status':'available','index_ref':{key:deepcopy(value[key]) for key in
                    ('schema_version','pool_id','canonical_slot_id','potential_reference_sha256')},
                    'selected_package_refs':sorted(deepcopy(value['contributing_packages']),key=canonical)}
                for package in value['contributing_packages']:
                    if package not in snapshot['contributing_packages']:snapshot['contributing_packages'].append(deepcopy(package))
    except Exception as error:
        for slot in slots:snapshot['slots'][slot]={'status':'unknown','reason_codes':['REFERENCE_INDEX_UNAVAILABLE:'+type(error).__name__+':'+str(error)]}
    snapshot['contributing_packages'].sort(key=canonical)
    return snapshot


def _reference_snapshot(owner, prepared, head):
    snapshot=getattr(owner,'_model_reference_dependencies',None)
    if snapshot is None:return None
    if snapshot.get('accepted_model_ref')==prepared.get('accepted_model_ref'):return snapshot
    uid=prepared['scope']['component_instance_id']
    adoption=(head or {}).get('value',{}).get('component_adoptions',{}).get(uid) or {}
    if (head and snapshot.get('accepted_model_ref')==head['value']['accepted_model_ref']
            and adoption.get('source_accepted_model_ref')==prepared.get('accepted_model_ref')
            and adoption.get('scientific_input_ref',{}).get('input_sha256')==digest(prepared)):
        return snapshot
    return None


def _reference_model_head(owner):
    head=getattr(owner, '_model_publication_head', None)
    if head is not None:
        return head
    ns=owner.entry.namespace
    if getattr(owner, '_model_analysis_batch', None) is not None:
        return ns.model_head(owner._session(), analysis_view=True)
    return ns.model_head(owner._session())


def reference_snapshot(owner, prepared):
    snapshot=getattr(owner,'_model_reference_dependencies',None)
    if snapshot is None or snapshot.get('accepted_model_ref')==prepared.get('accepted_model_ref'):
        return snapshot
    return _reference_snapshot(owner, prepared, _reference_model_head(owner))


def _reference_ENV_reuse(owner, prepared, saved, source_current, prior, bundle, original):
    """Original namespace proof; no preparation, calculation or result rewriting."""
    from .domain_execution import domain_input
    ns = owner.entry.namespace
    try:
        source = ns.preparation(source_current['preparation_id'], source_current['scope'], source_current['input_sha256'])
        if digest(source) != source_current['input_sha256'] or source['scope'] != prepared['scope']:
            return None
        env_input = domain_input(prepared, 'ENV')
        env_sha, current_sha = digest(env_input), digest(prepared)
        if domain_input(source, 'ENV') != env_input:
            return None
        source_actual = ns.read_result(prior['actual_result_ref']['result_id'],
            prior['actual_result_ref']['result_sha256'], prepared['scope'])
        def pair(wrapper):
            body = wrapper['result']
            if (body['result_id'] != wrapper['result_id'] or digest(body) != wrapper['result_sha256']
                    or body['scope'] != prepared['scope'] or body['facts']['scope'] != prepared['scope']):
                raise ValueError('REFERENCE_REUSE_ORIGINAL_RESULT_IDENTITY')
            return {key: wrapper[key] for key in ('result_id', 'result_sha256')}
        source_pair, current_pair = pair(source_actual), pair(saved)
        source_facts, current_facts = source_actual['result']['facts'], saved['result']['facts']
        env = current_pair if current_facts.get('domain') == 'ENV' else current_facts['domain_result_refs']['ENV']
        source_env = source_pair if source_facts.get('domain') == 'ENV' else source_facts['domain_result_refs']['ENV']
        if source_env != env:
            return None
        if source_actual['result']['facts'].get('domain') != 'ENV' and source_actual['result']['input_sha256'] != source_current['input_sha256']:
            return None
        if saved['result']['facts'].get('domain') != 'ENV' and saved['result']['input_sha256'] != current_sha:
            return None
        owned = ns.read_result(env['result_id'], env['result_sha256'], prepared['scope'])
        if (pair(owned) != env or owned['result']['facts'].get('domain') != 'ENV'
                or owned['result']['input_sha256'] != env_sha
                or owned['result']['facts']['consumed_input_sha256'] != env_sha):
            return None
        return {'read_only': True, 'validated_by_original_namespace': True,
            'scope': deepcopy(prepared['scope']), 'source_actual_result_ref': source_pair,
            'current_actual_result_ref': current_pair, 'ENV_result_ref': deepcopy(env),
            'ENV_input_sha256': env_sha,
            'reference_result_ref': {key: original[key] for key in ('result_id', 'result_sha256')},
            'source_preparation_ref': deepcopy(source_current),
            'current_preparation_sha256': current_sha,
            'source_reference_input_sha256': digest(prior), 'current_reference_input_sha256': digest(bundle)}
    except (KeyError, TypeError, ValueError):
        return None


def compatible_ranges(owner, prepared, saved, bundle, *, partial):
    """Reuse exact saved facts only with matching actual and slot-index inputs."""
    head=_reference_model_head(owner)
    if not head or _reference_snapshot(owner,prepared,head) is None:return None
    link=head['value'].get('reference_results',{}).get(prepared['scope']['component_instance_id'])
    # Original scientific bodies do not contain their transport preparation triple.
    if link is None or link['current']['scope']!=prepared['scope']:return None
    ref=link['result_ref'];ns=owner.entry.namespace
    original=ns.read_result(ref['result_id'],ref['result_sha256'],prepared['scope'])
    value=original['result'];sha=value['input_sha256']
    prior=ns.preparation('gwp-reference:'+sha,prepared['scope'],sha)
    excluded={'reference_dependencies','reference_imports'}
    reuse = None
    if {k:v for k,v in prior.items() if k not in excluded}!={k:v for k,v in bundle.items() if k not in excluded}:
        scientific_excluded = excluded | {'actual_result_ref'}
        if {k:v for k,v in prior.items() if k not in scientific_excluded}!={k:v for k,v in bundle.items() if k not in scientific_excluded}:return None
        reuse = _reference_ENV_reuse(owner,prepared,saved,link['current'],prior,bundle,original)
        if reuse is None:return None
    elif link['current']['input_sha256']!=digest(prepared):
        reuse = _reference_ENV_reuse(owner,prepared,saved,link['current'],prior,bundle,original)
        if reuse is None:return None
    if reuse is not None:original={**original,'reference_reuse_binding':reuse}
    deps=bundle.get('reference_dependencies',{});old=prior.get('reference_dependencies',{})
    changed={slot['slot_id'] for slot in bundle['slots'] if deps.get(slot['slot_id'],{}).get('status')!='available'
        or deps.get(slot['slot_id'])!=old.get(slot['slot_id'])}
    if not changed:return original
    if not partial:return None
    projection=deepcopy(value['facts'])
    for row in projection['slots']:
        if row['slot_id'] in changed:
            row.update(status='unknown',reason_codes=['REFERENCE_ADOPTED_SOURCE_SET_CHANGED_ANALYZE_REQUIRED'])
    projection['reference_dependency_projection']={'display_only':True,'changed_slots':sorted(changed),'current':deepcopy(deps)}
    return {**original,'projection_facts':projection}


def _compact_saved_model_projection(view, *, changed_instances=None):
    """Keep owning payloads once; this only changes the saved display copy."""
    analysis = view.get('model_analysis')
    if type(analysis) is dict:
        original, reference = analysis.get('original_result'), analysis.get('original_result_ref') or {}
        if (type(original) is dict and original.get('result_id') == reference.get('result_id')
                and digest(original) == reference.get('result_sha256')):
            analysis.pop('original_result')
            analysis['original_result_payload_included'] = False
        refs = {}
        for ref in analysis.get('scientific_input_refs', []):
            refs.setdefault(ref.get('scope', {}).get('component_instance_id'), []).append(ref)
        roles = {}
        for index, row in enumerate(view.get('saved_role_publications', [])):
            roles.setdefault(row['instance_id'], []).append((index, row))
        for outcome in analysis.get('workflow_outcomes', []):
            pair = outcome.get('agent_run')
            if type(pair) is not dict:continue
            uid = outcome.get('instance_id')
            current = refs.get(uid, [])
            matches = roles.get(uid, ())
            if len(matches) != 1:
                continue
            index, row = matches[0]
            state = pair.get('state') or {}
            if (row.get('accepted_model_ref') == analysis.get('accepted_model_ref') == view.get('accepted_model_ref')
                    and len(current) == 1 and row.get('scientific_input_ref') == current[0] and row.get('agent_run') == pair
                    and state.get('run_id') and type(state.get('revision')) is int):
                outcome['agent_run_ref'] = {'run_id':state['run_id'], 'revision':state['revision'],
                    'publication_pointer':'/saved_role_publications/'+str(index)+'/agent_run'}
                outcome.pop('agent_run')
        shared = analysis.get('shared_building_contributions')
        if (type(shared) is dict and shared == view.get('building', {}).get('shared_work_package_contributions')
                and shared.get('accepted_model_ref') == analysis.get('accepted_model_ref') == view.get('accepted_model_ref')):
            analysis['shared_building_contributions_ref'] = {'status':shared.get('status'),
                'accepted_model_ref':deepcopy(shared['accepted_model_ref']),
                'publication_pointer':'/building/shared_work_package_contributions',
                'result_refs':[{key:item['original_saved_result'][key] for key in ('result_id','result_sha256')}
                    for item in shared.get('contributions', [])]}
            analysis.pop('shared_building_contributions')
    # Whole-component coverage repeats the same slot detail arrays verbatim.
    for component_index, component in enumerate(view.get('component_instances', [])):
        if changed_instances is not None and component['instance_id'] not in changed_instances:
            continue
        coverage = component.get('metrics', {}).get('ENV', {}).get('range', {}).get('reference_coverage') or {}
        for item in coverage.get('slots', []):
            matches = [(index, slot) for index, slot in enumerate(component.get('slots', [])) if slot.get('slot_id') == item.get('slot_id')]
            if len(matches) != 1:continue
            slot_index, slot = matches[0]
            details = slot.get('metrics', {}).get('ENV', {}).get('range', {}).get('reference_coverage')
            if {key:value for key,value in item.items() if key != 'slot_id'} != details:continue
            for key in ('excluded_uses','excluded_uuids','outside_uuid_set','precision_intervals'):
                if type(item.get(key)) is list and item[key]:
                    item[key+'_ref'] = {'publication_pointer':'/component_instances/'+str(component_index)+'/slots/'+str(slot_index)+'/metrics/ENV/range/reference_coverage/'+key}
                    item.pop(key)
    return view


def publish_model(owner, *, model_batch=None, terminal=False, expected_locator=None):
    """Rejoin exact saved results, then expose one detached current publication."""
    if getattr(owner,'_model_publication_active',False):
        return
    from .model_publication import HeldModelPublication, dependencies, persist
    ns = owner.entry.namespace
    session = owner._session()
    if expected_locator is None and not ns.has_model_head(session):
        return
    installed=getattr(owner.service.pipeline_authority,'_installed_runtime',None)
    if expected_locator is not None:
        need(getattr(installed, '_library_read_scope', None) is None,
             'EXACT_SAVED_MODEL_SELECTION_REQUIRES_FRESH_PUBLICATION_SCOPE')
    scope=installed.library_read_scope() if installed is not None and getattr(installed,'_library_read_scope',None) is None else nullcontext()
    previous = getattr(owner, '_held_model_publication', None)
    prior_reference = getattr(owner, '_model_reference_dependencies', None)
    if expected_locator is not None:
        prior_context, prior_current = owner.context_view, owner.current
    owner._model_publication_active = True
    try:
        with protected_admission_replay(), scope:
            owner._permission('read_assessment')
            if expected_locator is not None:
                locator = ns.model_selection_locator(session)
                need(locator is not None and canonical(locator) == canonical(expected_locator),
                     'EXACT_CURRENT_SAVED_ASSESSMENT_SNAPSHOT_REQUIRED')
            refresh_project_inputs(owner)
            dependency = dependencies(owner, digest(context_identity(owner)))
            version = ns.model_publication_version(session)
            if previous is not None and previous.version != version:
                previous = None
            revision, dirty = ns.model_publication_stamp(session,
                after=previous.manifest['revision'] if previous is not None else None)
            if (previous is not None and previous.manifest['revision'] == revision
                    and previous.manifest['dependencies'] == dependency and model_batch is None):
                return
            restored = None
            assessment = None
            if previous is None and model_batch is None and version is not None:
                try:
                    read_scope = getattr(ns, 'model_publication_result_reads', None)
                    with read_scope() if callable(read_scope) else nullcontext(ns.read_result) as read_result:
                        lightweight = installed is not None and getattr(installed.lifecycle, 'sqlite_state', False)
                        options = {'summaries_only': True} if lightweight else {}
                        rows = ns.read_model_publication(session, revision, dependency, **options)
                        if rows is None:
                            loaded = None
                        elif rows[2] is None:
                            from functools import partial
                            loaded = HeldModelPublication(*rows, read_result=ns.read_result,
                                read_part=partial(ns.read_model_publication_part, session))
                        else:
                            loaded = HeldModelPublication(*rows, read_result=read_result)
                    restored = loaded
                except (ValueError, KeyError, TypeError) as error:
                    # A damaged derived row can be rebuilt from the original readback.
                    owner.entry.secondary_failures.append(error)
                if restored is not None:
                    # Original reads must succeed independently of derived rows.
                    locator = ns.model_selection_locator(session)
                    assessment = ns.assessment_head(session, compact=True)
                    current = assessment['value']['current'] if assessment is not None else None
                    descriptor = restored.manifest['descriptor']
                    if (locator is None or descriptor.get('accepted_model_ref') != locator['accepted_model_ref']
                            or descriptor.get('model_head_sha256') != locator['model_head_sha256']
                            or restored.manifest['assessment_current'] != current
                            or restored.version != version or ns.model_publication_stamp(session)[0] != revision):
                        restored = None
                    else:
                        read_model(owner, locator['accepted_model_ref'])
            rebuilt = restored is None
            updates = ()
            if restored is None:
                if previous is None and getattr(owner, 'current', None) is None:
                    if assessment is None:
                        assessment = ns.assessment_head(session, compact=True)
                    if assessment is not None:
                        owner.current = deepcopy(assessment['value']['current'])
                packing_ranges = {}
                view, geometries, descriptor, native, parts, changed = _publish_model(owner, model_batch=model_batch, previous=previous,
                    dependency=dependency, dirty=dirty, packing_ranges=packing_ranges)
                if terminal:
                    analysis = view.get('model_analysis') or {}
                    need(analysis.get('state') == 'COMPLETED' and analysis.get('original_result_ref'),
                         'MODEL_PUBLICATION_EXACT_TERMINAL_ORIGINAL_RESULT_REQUIRED')
                replace = previous is None or previous.manifest['descriptor']['accepted_model_ref'] != descriptor['accepted_model_ref']
                restored, updates = persist(owner, view, geometries, descriptor, native, owner._model_reference_dependencies,
                    revision=revision, dependency=dependency, previous=previous, changed_instances=changed,
                    expected_version=version, replace=replace, _packing_ranges=packing_ranges)
            need(dependencies(owner, digest(context_identity(owner))) == dependency,
                 'MODEL_PUBLICATION_DEPENDENCIES_CHANGED_DURING_READ')
        if rebuilt:
            owner._model_projection_parts = parts
            owner._model_publication_view = view
            if model_batch is not None:
                model_batch['dirty'].clear()
        else:
            owner.current = deepcopy(restored.manifest['assessment_current'])
            owner._model_projection_parts = None
            owner._model_publication_view = None
        owner._held_model_publication = restored
        owner.accepted_model_publication = restored.manifest['descriptor']
        owner.native_binding_publication = restored.manifest['native_binding']
        owner._model_reference_dependencies = restored.manifest['reference_dependencies']
        owner.geometries = restored.geometry
        return restored, updates
    except BaseException:
        owner._model_reference_dependencies = prior_reference
        if expected_locator is not None:
            owner.context_view, owner.current = prior_context, prior_current
        raise
    finally:
        owner._model_publication_active = False
        owner._model_publication_head = None


def _publish_model(owner, *, model_batch, previous, dependency, dirty, packing_ranges=None):
    old_parts = getattr(owner, '_model_projection_parts', None) if previous is not None else None
    known_ref = model_batch['ref'] if model_batch is not None else old_parts['ref'] if old_parts else None
    head = owner.entry.namespace.model_head(owner._session(), verified_model_ref=known_ref,
                                           **({'analysis_view': True} if model_batch is not None else {}))
    need(head is not None, 'MODEL_PUBLICATION_ACCEPTED_HEAD_REQUIRED')
    owner._model_publication_head = head
    previous_publication = getattr(owner, '_model_publication_view', None)
    try:
        ref = head['value']['accepted_model_ref']
        if model_batch is not None:
            need(model_batch is owner._model_analysis_batch and ref==model_batch['ref'],
                'MODEL_PUBLICATION_BATCH_CURRENT_ACCEPTED_REF_REQUIRED')
        batch = model_batch
        if old_parts is not None and old_parts['ref'] != ref:
            old_parts = None
        model = batch['model'] if batch is not None else old_parts['model'] if old_parts else read_model(owner,ref)
        object_indexes = getattr(owner, '_model_object_indexes', None)
        if object_indexes is None:
            object_indexes = {row['instance_id']: index for index, row in enumerate(model['objects'])}
            need(len(object_indexes) == len(model['objects']), 'MODEL_PUBLICATION_EXACT_INSTANCE_INVENTORY_REQUIRED')
        scientific_scope = (batch['scientific_scope'] if batch is not None else old_parts['scientific_scope']
                            if old_parts else model_scientific_scope(model,owner.catalogue))
        retained = {uid:{'current':current} for uid,current in head['value'].get('component_inputs',{}).items()}
        changed = set(dirty)
        if batch is not None:
            changed.update(batch['dirty'])
        prepared_by_instance = {}
        views = dict(old_parts['views']) if old_parts else {}
        gaps = dict(old_parts['gaps']) if old_parts else {}
        slot_ids = dict(old_parts['slot_ids']) if old_parts else {}
        terminal_basis = dict(old_parts['terminal_basis']) if old_parts else {}
        terminal_stale = dict(old_parts['terminal_stale']) if old_parts else {}
        geometry_cache = dict(old_parts['geometry_cache']) if old_parts else {}
        instance_cache = dict(old_parts['instance_cache']) if old_parts else {}
        all_instances = {obj['instance_id'] for obj in model['objects']}
        analysis_instances = {obj['instance_id'] for obj in _analysis_objects(model,scientific_scope)}
        if old_parts is None or previous.manifest['dependencies'] != dependency:
            changed.update(all_instances)
        adoption_by_instance = head['value'].get('component_adoptions',{})
        ns = owner.entry.namespace
        for uid in changed:
            if uid not in retained or uid not in all_instances:
                slot_ids.pop(uid, None)
                terminal_basis.pop(uid,None)
                terminal_stale.pop(uid,None)
                continue
            current = retained[uid]['current']
            frozen = ns.preparation(current['preparation_id'],current['scope'],current['input_sha256'])
            need(digest(frozen) == current['input_sha256'] and frozen['scope'] == current['scope'],
                 'MODEL_PUBLICATION_EXACT_FROZEN_COMPONENT_REQUIRED')
            prepared_by_instance[uid] = frozen
            slot_ids[uid] = tuple(slot['slot_id'] for slot in frozen['slots'])
            pending = _terminal_companion_slots(frozen)
            predecessor_slots = terminal_companion_predecessor_slots(frozen,pending)
            if pending and uid in analysis_instances:
                terminal_basis[uid] = pending
            else:
                terminal_basis.pop(uid,None)
            if predecessor_slots and uid in analysis_instances:
                terminal_stale[uid] = predecessor_slots
            else:
                terminal_stale.pop(uid,None)
        actions = _actions(owner,ref,scientific_scope,terminal_basis=terminal_basis)
        slots = sorted({sid for ids in slot_ids.values() for sid in ids})
        # Borrow the adopted membership only within this serial publication.
        from .imported_candidate_ranges import registered_imports
        library_binding = deepcopy((owner.context_view or {}).get('project_library_binding_ref'))
        reference_imports = None
        active_record_digests = None

        def read_reference_imports():
            nonlocal reference_imports
            if reference_imports is None:
                reference_imports = registered_imports(owner)
            return reference_imports

        reference = owner._model_reference_dependencies if old_parts else None
        if (reference is None or previous.manifest['dependencies'] != dependency
                or sorted(reference['slots']) != slots):
            refreshed = reference_dependencies(owner,ref,slots=slots,read_imports=read_reference_imports)
            if reference is not None and refreshed['contributing_packages'] != reference['contributing_packages']:
                # Legacy range preparations bind the full adopted package set.
                for uid in retained.keys() - prepared_by_instance.keys():
                    current = retained[uid]['current']
                    frozen = ns.preparation(current['preparation_id'],current['scope'],current['input_sha256'])
                    need(digest(frozen) == current['input_sha256'] and frozen['scope'] == current['scope'],
                         'MODEL_PUBLICATION_EXACT_FROZEN_COMPONENT_REQUIRED')
                    prepared_by_instance[uid] = frozen
                    changed.add(uid)
            reference = refreshed
        owner._model_reference_dependencies = reference
        from .canonical_projection import project_current,project_model
        from .environment_reference_ranges import read_ranges
        from .model_publication import _PackingRangeCoverage
        checked_material = {}
        checked_economic = {}
        checked_kit = {}
        current_choices_sha = _source_choices_sha(owner.context_view)
        for obj in model['objects']:
            uid = obj['instance_id'];row = retained.get(uid)
            if uid not in changed:
                continue
            views.pop(uid,None);gaps.pop(uid,None)
            if not row:
                from .catalogue.capture_selection import scientific_adapter
                gaps[uid] = ['NATIVE_COMPONENT_SCIENTIFIC_ADAPTER_NOT_AVAILABLE' if scientific_adapter(obj.get('component_id')) is None
                    else 'EXPLICIT_ANALYSIS_NOT_EXECUTED'];continue
            current = row['current'];frozen = prepared_by_instance[uid]
            original = frozen.get('accepted_model_ref')
            adoption=adoption_by_instance.get(uid)
            joined=(original==ref or (adoption and adoption.get('accepted_model_ref')==ref
                and adoption.get('source_accepted_model_ref')==original and adoption.get('scientific_input_ref')==current))
            if not joined or not obj.get('native_observation'):
                gaps[uid] = ['RESULT_NOT_BOUND_TO_CURRENT_ACCEPTED_MODEL'];continue
            from .component_assessment import COMPACT_CAPTURE
            expected = component_packet(model,obj,owner.catalogue,verified_model_ref=ref,
                object_index=object_indexes[uid],
                compact_host=frozen['capture'].get('schema_version')==COMPACT_CAPTURE)
            if (frozen['capture'] != expected and not (adoption and
                    digest(native_operands(frozen['capture']['observation']))==digest(native_operands(expected['observation'])))):
                gaps[uid] = ['RESULT_NATIVE_OBSERVATION_CHANGED'];continue
            state = owner.entry.namespace.assessment_operation_state(current)
            saved = state['sealed_result'] if state['state'] == 'COMPLETED' else None
            saved_ref = {k:saved[k] for k in ('result_id','result_sha256')} if saved else None
            domain_results,domain_states={},{}
            if saved is None:
                domain_results,domain_states=_domain_readbacks(owner,current,frozen)
            range_actual=saved or domain_results.get('ENV')
            reference_ranges = read_ranges(owner,frozen,range_actual,read_imports=read_reference_imports)
            raw,geometry = project_current(prepared=frozen,saved=saved,catalogue=owner.catalogue,analyze_command={},
                reference_ranges=reference_ranges,domain_results=domain_results,owner=owner)
            if packing_ranges is not None and reference_ranges is not None:
                try:
                    packing_ranges[uid] = _PackingRangeCoverage(ns, reference_ranges)
                except (ValueError, KeyError, TypeError):
                    pass  # Packing can still read a directly bound original result itself.
            view = json.loads(raw);item = deepcopy(view['component_instances'][0])
            item.update(preparation_ref=deepcopy(current),saved_result=deepcopy(saved_ref));views[uid]=item
            from .environment_reference_ranges import reference_action
            action=reference_action(current,frozen,saved,getattr(owner,'_model_reference_dependencies',None))
            item.setdefault('actions',{})['refresh_gwp_reference']=action or {'enabled':False,'reason':'SAVED_ACTUAL_AND_RETAINED_REFERENCE_INDEX_REQUIRED'}
            item['domain_operation_states']=domain_states
            for domain,domain_state in domain_states.items():
                if domain_state['state'] not in ('COMPLETED','NOT_STARTED','PREPARED'):
                    reason='ORIGINAL_COMPONENT_DOMAIN_ANALYSIS_'+domain_state['state']+':'+domain
                    for metric in [item['metrics'][domain],*[slot['metrics'][domain] for slot in item.get('slots',[])]]:
                        metric['reason_codes']=list(dict.fromkeys(metric.get('reason_codes',[])+[reason]))
            if adoption:
                if frozen.get('model_run_scope_sha256'):
                    item['model_run_scope_sha256'] = frozen['model_run_scope_sha256']
                item['scientific_input_adoption']={**deepcopy(adoption),'owning_model_head_sha256':head['head_sha256']}
                item['scientific_reuse'].update(ENV_whole_result_reused=saved is not None,
                    ECO_whole_result_reused=saved is not None, original_result_ref=deepcopy(saved_ref))
            stale={}
            affected_slots={}
            eco_frozen, eco_saved = frozen, saved or domain_results.get('ECO')
            if uid in terminal_stale:
                _withhold_terminal_companion_projection(item,terminal_stale[uid])
            if _method_identity(frozen.get('project_context')) != _method_identity(owner.context_view):
                stale.update(ENV='PROJECT_ENV_METHOD_CHANGED_ANALYZE_REQUIRED',ECO='PROJECT_ENV_METHOD_CHANGED_ANALYZE_REQUIRED')
            elif _economic_identity(frozen.get('project_context'), frozen) != _economic_identity(
                    owner.context_view, frozen, source_choices_sha=current_choices_sha):
                stale['ECO']='PROJECT_ECONOMIC_INPUTS_CHANGED_ANALYZE_REQUIRED'
                restored=_reusable_input(owner,ref,obj,verified_model=model,publication_input=(current,frozen),
                    source_choices_sha=current_choices_sha)
                if restored is not None and restored!=current:
                    prior=owner.entry.namespace.preparation(restored['preparation_id'],restored['scope'],restored['input_sha256'])
                    prior_state=owner.entry.namespace.assessment_operation_state(restored)
                    need(prior_state['state']=='COMPLETED','RESTORED_ECO_SETTLED_RESULT_REQUIRED')
                    prior_raw,_=project_current(prepared=prior,saved=prior_state['sealed_result'],catalogue=owner.catalogue,
                        analyze_command={},reference_ranges=None,owner=owner)
                    economic=json.loads(prior_raw)['component_instances'][0]
                    item['metrics']['ECO']=deepcopy(economic['metrics']['ECO'])
                    item['lifecycle_eco']=deepcopy(economic['lifecycle_eco'])
                    previous_slots={slot['slot_id']:slot for slot in economic.get('slots',[])}
                    need(set(previous_slots)=={slot['slot_id'] for slot in item.get('slots',[])},'RESTORED_ECO_SLOT_COVERAGE_CHANGED')
                    for slot in item.get('slots',[]):
                        slot['metrics']['ECO']=deepcopy(previous_slots[slot['slot_id']]['metrics']['ECO'])
                        for field in ('installation_service', 'lifecycle_eco_coverage'):
                            if field in previous_slots[slot['slot_id']]:
                                slot[field]=deepcopy(previous_slots[slot['slot_id']][field])
                            else:
                                slot.pop(field,None)
                    item['economic_result_reuse']={'scientific_input_ref':deepcopy(restored),
                        'original_result_ref':{key:prior_state['sealed_result'][key] for key in ('result_id','result_sha256')},
                        'reason':'EXACT_RESTORED_ECONOMIC_AND_NATIVE_DEPENDENCIES','reexecuted':False}
                    item['scientific_reuse']['ECO_whole_result_reused']=True
                    stale.pop('ECO')
                    eco_frozen, eco_saved = prior, prior_state['sealed_result']
            if frozen.get('project_context',{}).get('project_library_binding_ref') != library_binding:
                if active_record_digests is None:
                    _,active_record_digests=_adopted_records(owner,imports=read_reference_imports())
                unadopted=_unadopted_slots(owner,frozen,active=active_record_digests)
            else:
                unadopted=set()
            invalid=(_invalid_material_slots(owner,frozen,checked_material)
                if (saved is not None or domain_results) and dependency['pool_revision'] is not None else set())
            unavailable = unadopted | invalid
            if unavailable:
                reason=('SOURCE_NOT_IN_CURRENT_ADOPTED_PROJECT_LIBRARY' if unadopted else
                        'MATERIAL_CURRENT_VALIDATION_CHANGED_ANALYZE_REQUIRED')
                for domain in ('ENV','ECO'):
                    if domain not in stale:
                        stale[domain]=reason
                        affected_slots[domain]=unavailable
                for slot in item['slots']:
                    if slot['slot_id'] in unavailable:
                        slot.pop('installation_service',None)
                        slot['source_state']='source_not_in_current_adopted_project_library' if slot['slot_id'] in unadopted else 'source_validation_changed'
            invalid_economic = (_invalid_economic_cashflows(owner,eco_frozen,eco_saved,checked_economic)
                                if dependency['pool_revision'] is not None else set())
            if invalid_economic and 'ECO' not in stale:
                stale['ECO']='LCC_CURRENT_SERVICE_SOURCE_VALIDATION_CHANGED'
                affected_slots['ECO']=set()
            kit_gap = (_current_component_scaffolding(owner,item,checked_kit,eco_frozen.get('project_context'))
                       if dependency['pool_revision'] is not None else None)
            if kit_gap and 'ECO' not in stale:
                stale['ECO']=kit_gap
                affected_slots['ECO']=set()
            if stale:
                from .canonical_projection import _metric,_amount
                history = item.setdefault('historical_metrics',{})
                for domain in stale:
                    history.setdefault(domain,deepcopy(item['metrics'][domain]))
                for domain,reason in stale.items():
                    item['metrics'][domain]=_metric(_amount(None,[reason]),domain,area=item['metrics'][domain].get('reference_area'))
                    for slot in item.get('slots',[]):
                        if domain not in affected_slots or slot['slot_id'] in affected_slots[domain]:
                            slot['metrics'][domain]=_metric(_amount(None,[reason]),domain,area=slot['metrics'][domain].get('reference_area'))
                if 'ECO' in stale:
                    item['lifecycle_eco']={'status':'unknown','reason_codes':[stale['ECO']],'historical_result_ref':deepcopy(saved_ref)}
                    if 'ECO' in affected_slots:
                        _withhold_slot_cost_coverage(item,affected_slots['ECO'],stale['ECO'],invalid_economic)
                    else:
                        for slot in item['slots']:
                            slot.pop('lifecycle_eco_coverage',None)
        analysis = None
        plain_context = context_identity(owner)
        terminal_context = _terminal_scoped_context(plain_context,terminal_basis)
        def shared_context_is_current(resolved, path):
            scope = scientific_scope if path == 'Path_B' else None
            return (_saved_context_is_current(plain_context,resolved,scientific_scope=scope)
                    or terminal_context != plain_context and _saved_context_is_current(
                        terminal_context,resolved,scientific_scope=scope))

        shared_context_current = False
        intent_ref=head['value'].get('analysis_intent_ref')
        if intent_ref:
            original=owner.entry.namespace.preparation(intent_ref['preparation_id'],intent_ref['scope'],intent_ref['input_sha256'])
            need(digest(original)==intent_ref['input_sha256'] and original['accepted_model_ref']==ref,'MODEL_PUBLICATION_ANALYSIS_INTENT_JOIN')
            original_command={**deepcopy(original),'schema_version':ANALYZE}
            state=owner.entry.namespace.assessment_operation_state(intent_ref)
            analysis=_analysis_response(owner,original_command,state,display_only=True)
            analysis['path_id']=original_command['path_id']
            resolved=(state.get('sealed_result') or {}).get('result',{}).get('resolved_context_sha256',original['input_context_sha256'])
            current_command=actions['analyze_path_b' if original_command['path_id']=='Path_B' else 'analyze']['body']
            shared_context_current = original_command == current_command or shared_context_is_current(resolved,original_command['path_id'])
            analysis['context_status']='current' if original_command==current_command or _saved_context_is_current(
                terminal_context,resolved,
                scientific_scope=scientific_scope if original_command['path_id']=='Path_B' else None) else 'saved_under_previous_project_inputs'
        else:
            for name in ('analyze_path_b','analyze'):
                command=actions[name]['body'];intent=_intent(command);sha=digest(intent)
                state=owner.entry.namespace.known_preparation_state('model-analysis-intent:'+sha,model['scope'],sha)
                if state['state']=='COMPLETED':
                    analysis=_analysis_response(owner,command,state,display_only=True)
                    analysis['path_id']=command['path_id']
                    shared_context_current = True
                    break
        from .model_publication import run_history_visibility
        visibility = run_history_visibility(owner.service, model['scope']['project_id'])
        hidden = visibility.get('assessment', ())
        if (analysis and analysis['request_id'] in hidden
                and analysis['state'] in ('COMPLETED','FAILED','INTERRUPTED') and not analysis.get('unsettled_workflow_refs')
                and analysis.get('operation_outcome') != 'unknown'):
            analysis = None
        saved_scope=(analysis or {}).get('scientific_scope')
        if saved_scope is not None:
            need(saved_scope==scientific_scope,'MODEL_PUBLICATION_SAVED_SCIENTIFIC_SCOPE_CHANGED')
        assessed_scope = scientific_scope if model_batch is not None else saved_scope
        render_changed = changed if old_parts and old_parts['assessed_scope'] == assessed_scope else all_instances
        published_views = views
        if model.get('selection_scope') or hidden or dependency.get('committed_clear_revision'):
            assessed = (batch['assessed_inputs'] if batch is not None else {
                item['scope']['component_instance_id']: item
                for item in (analysis or {}).get('scientific_input_refs', [])
            })
            # A material edit creates a new native snapshot. Carry only exact
            # still-current contributions from the same verified run scope.
            from mas_installed_product.backend.reviewed_material_store import model_run_scope
            scope_key = model_run_scope(model)
            assessed = dict(assessed)
            # After a clear, only results attributed to this visible run may
            # be displayed. Reuse within a new run enters its assessed inputs.
            for uid, adoption in (() if hidden else adoption_by_instance.items()):
                if not scope_key or uid in assessed or uid not in retained or uid not in views:
                    continue
                current = retained[uid]['current']
                if (views[uid].get('model_run_scope_sha256') == scope_key and adoption.get('accepted_model_ref') == ref
                        and adoption.get('scientific_input_ref') == current):
                    assessed[uid] = current
            published_views = {uid: row for uid, row in views.items()
                               if uid in assessed and row.get('preparation_ref') == assessed[uid]}
            before = old_parts.get('published_ids', set(old_parts['views'])) if old_parts else set()
            render_changed = render_changed | (before ^ published_views.keys())
        view,geometries = project_model(model=model,model_ref=ref,catalogue=owner.catalogue,component_views=published_views,gaps=gaps,actions=actions,
            scientific_scope=assessed_scope,geometry_cache=geometry_cache,
            verified_model_ref=ref,as_document=True,instance_cache=instance_cache,changed_instance_ids=render_changed,
            object_indexes=object_indexes)
        if type(view) in (bytes,str):view=json.loads(view)
        view['accepted_model_ref']=deepcopy(ref);view['model_analysis']=analysis
        view['display_history_revision']=dependency.get('committed_clear_revision')
        if dependency.get('committed_clear_revision') and not analysis and batch is None:
            view['run_display_status']='history_cleared'
        view['assessment_coverage']={'selection_kind':model.get('selection_scope',{}).get('kind','selected_elements'),
            'selected_instance_ids':[obj['instance_id'] for obj in model['objects']],
            'shared_cost_scope':'separate_frozen_project_scenario','selection_redefines_shared_work_package':False,
            'source_result_refs':[{key:deepcopy(published_views[uid].get(key)) for key in ('instance_id','saved_result','saved_domain_results','scientific_input_adoption')}
                for uid in (obj['instance_id'] for obj in model['objects']) if uid in published_views]}
        if scientific_scope is not None:
            view['assessment_coverage']['next_scientific_scope']=deepcopy(scientific_scope)
        if analysis is not None and analysis['analysis_status']=='STOPPED':
            view['scope_completeness']['current_analysis_finished']=False
            view['scope_completeness']['building_total_available']=False
            view['assessment_status']='partial' if published_views else 'not_assessed'
        elif analysis is not None and (analysis.get('operation_outcome')=='unknown'
                or analysis['analysis_status']=='OUTCOME_UNKNOWN'):
            view['scope_completeness']['current_analysis_finished']=False
            view['assessment_status']='partial' if published_views else 'not_assessed'
            # Independent, sealed ENV contributions retain their numeric coverage.
            # An unresolved role write is an operation state, not an ENV gap.
        if terminal_stale:
            if analysis is not None:
                analysis['context_status'] = 'saved_under_previous_project_inputs'
            view['scope_completeness']['current_analysis_finished']=False
            view['scope_completeness']['building_total_available']=False
            view['assessment_status']='partial' if published_views else 'not_assessed'
        quantity=_quantity_publication(owner,model)
        view['building_quantity_publication']=quantity
        if quantity.get('status')!='available':
            actions['capture_building_facades']={'enabled':True,'transport':'native_tool','native_action':'capture_building_facades',
                'requires_explicit_confirmation':True,'reason_codes':deepcopy(quantity.get('reason_codes',[]))}
            view['actions']=deepcopy(actions)
        history = view.setdefault('history',{})
        retirement = ns.model_snapshot_retirement_summary(ref)
        if retirement is None:
            history['model_refs']=(previous.manifest['header']['history']['model_refs']
                if old_parts else ns.model_history(owner._session()))
        else:
            history.update(model_refs=[ref],current_snapshot_sync=retirement)
        shared = None
        prior_shared = old_parts['shared'] if old_parts else None
        envelope = None
        if analysis and shared_context_current:
            envelope = analysis.get('shared_building_contributions')
            if envelope is None and model_batch is not None:
                envelope = model_batch.get('shared_building_contributions')
            if envelope is None and not model.get('selection_scope') and analysis.get('path_id') == 'Path_B' and analysis['state'] != 'COMPLETED':
                predecessor = ns.adopted_model_analysis_predecessor(owner._session(),ref)
                if predecessor is not None:
                    old_intent = predecessor['intent']
                    saved = predecessor['sealed_result']['result']
                    old_pin = predecessor['intent_ref']['input_sha256']
                    resolved = saved.get('resolved_context_sha256',old_intent['input_context_sha256'])
                    if (digest(old_intent) == old_pin and saved.get('input_sha256') == old_pin
                            and saved.get('scope') == ref['scope'] and saved.get('accepted_model_ref') == ref
                            and saved.get('sealed') is True and saved.get('input_context_sha256') == old_intent['input_context_sha256']
                            and saved.get('analysis_status') in ('COMPLETED','WAITING','STOPPED')
                            and all(row.get('operation_outcome') != 'unknown' and not row.get('unsettled_workflow_refs')
                                    for row in (saved,saved.get('facts') or {}))
                            and shared_context_is_current(resolved,old_intent['path_id'])):
                        envelope = saved.get('shared_building_contributions')
        if envelope is not None:
            from .canonical_projection import project_shared_building_contributions
            shared = _current_shared_publication(owner,envelope,head,ref,
                quantity,dependency,prior_shared,checked_kit)
            project_shared_building_contributions(view,shared['envelope'],ref)
            if shared['historical']:
                if 'shared_building_contributions' in analysis:
                    analysis['historical_shared_building_contributions_ref'] = {
                        'original_analysis_result_ref': deepcopy(analysis['original_result_ref']),
                        'publication_pointer': '/shared_building_contributions',
                        'reason_codes': deepcopy(shared['envelope']['reason_codes'])}
                    analysis.pop('shared_building_contributions')
                _withhold_building_lcc_total(view,shared['envelope'])
        if shared is not prior_shared:
            render_changed = render_changed | ((shared or {}).get('facade_ids',set()) | (prior_shared or {}).get('facade_ids',set()))
        from .path_b import restore_model_roles
        restore_model_roles(owner,view,previous_publication,prepared_by_instance.values(),
                            changed_instance_ids=changed, model_head_sha256=head['head_sha256'])
        from .path_b import _project_glazing_group_soc
        from .canonical_projection import project_glazing_groups
        project_glazing_groups(view)
        _project_glazing_group_soc(view)
        descriptor={'accepted_model_ref':deepcopy(ref),'model_head_sha256':head['selection_head_sha256'],
            'scope':deepcopy(model['scope']),'actions':deepcopy(actions)}
        selection=model.get('selection_scope') or {}
        if selection.get('inventory_source'):
            recipe={'scope_kind':selection['kind'],'inventory_source':selection['inventory_source']}
            if recipe['inventory_source']=='selection':
                recipe['accepted_roots']=list(selection['original_selected_ids'])
            descriptor['recapture_scope']=recipe
        if 'floor_function_bindings' in model:
            descriptor['floor_function_bindings']=deepcopy(model['floor_function_bindings'])
        from .catalogue.capture_selection import native_capture_capabilities
        capabilities=native_capture_capabilities(owner.catalogue)
        view['native_capture_capabilities']=deepcopy(capabilities)
        _compact_saved_model_projection(view, changed_instances=render_changed)
        descriptor['native_capture_capabilities']=deepcopy(capabilities)
        source=model['source_packet'];observation=source['observation']
        document=observation.get('document_after') or observation.get('document') or {}
        native=(previous.manifest['native_binding'] if old_parts else
                {'document':deepcopy(document),'objects':[deepcopy(o['identity_binding']) for o in model['objects']]})
        parts = {'ref':ref, 'model':model, 'views':views, 'published_ids':set(published_views), 'gaps':gaps, 'slot_ids':slot_ids,
            'geometry_cache':geometry_cache, 'instance_cache':instance_cache, 'assessed_scope':assessed_scope,
            'scientific_scope':scientific_scope, 'shared':shared, 'terminal_basis':terminal_basis,
            'terminal_stale':terminal_stale, 'terminal_inputs':head['value'].get('component_inputs',{})}
        if reference_imports is not None:
            controller = owner.service.__dict__.get('user_data_packages')
            read_binding = getattr(controller, 'project_library_binding_ref', None)
            if callable(read_binding):
                need(read_binding() == library_binding, 'MODEL_PUBLICATION_PROJECT_LIBRARY_CHANGED_DURING_READ')
        return view, geometries, descriptor, native, parts, render_changed
    finally:
        owner._model_publication_head = None


def _partial_model_failure_reconciliation(owner, command, intent_ref, head):
    """No job claim or execution: unknown child effects keep the old request waiting."""
    ns = owner.entry.namespace
    with ns.owner._mutex:
        snapshot = ns.model_bound_job_states(owner._session(), command['accepted_model_ref'], intent_ref)
        if snapshot['model_head_sha256'] != head['head_sha256']:
            return None
        if any(row['state'] != 'COMPLETED' for row in snapshot['model_scope_job_states']):
            return None
        completed = 0
        for item in snapshot['components']:
            if any(row['state'] != 'COMPLETED' for row in item['job_states']):
                return None
            current = item['scientific_input_ref']
            frozen = ns.preparation(current['preparation_id'], current['scope'], current['input_sha256'])
            if command['path_id'] == 'Path_B':
                from .path_b import original_workflow_role_writes_known
                if not original_workflow_role_writes_known(owner, current, frozen, original_command=command):
                    return None
            saved, states = _domain_readbacks(owner, current, frozen)
            if any(row['state'] not in ('NOT_STARTED', 'PREPARED', 'COMPLETED') for row in states.values()):
                return None
            item['domain_states'] = states
            item['domain_result_refs'] = {domain: {key: value[key] for key in ('result_id', 'result_sha256')}
                                          for domain, value in saved.items()}
            completed += len(saved)
        if not snapshot['components'] or completed == 0:
            return None
        return {'schema_version': 'mas-model-failed-partial-dispatch-reconciliation/1.0', **snapshot}


def _read_original_model_error(owner, command, original_response, original_identity):
    """Observe a retained error's exact intent; never retry its handler."""
    ref = command['accepted_model_ref']
    need(ref['scope']['project_id'] == owner.entry.project['project_id'],
         'ORIGINAL_ERROR_SAME_PROJECT_STORE_REQUIRED')
    model = read_model(owner, ref)
    intent = _intent(command); sha = digest(intent)
    intent_ref = {'preparation_id': 'model-analysis-intent:' + sha,
                  'scope': deepcopy(model['scope']), 'input_sha256': sha}
    ns = owner.entry.namespace
    state = ns.known_preparation_state(intent_ref['preparation_id'], intent_ref['scope'], sha)
    observed = state['state']
    if observed != 'NOT_STARTED':
        need(ns.preparation(intent_ref['preparation_id'], intent_ref['scope'], sha) == intent,
             'ORIGINAL_ERROR_EXACT_INTENT_REQUIRED')
    evidence = {'recovery_origin': deepcopy(original_identity), 'read_only_reconciliation': True,
        'original_transport_http_status': original_response[0],
        'original_transport_response_sha256': digest_raw(original_response[1]), 'old_request_replayed': False}
    if observed == 'COMPLETED':
        return {**_analysis_response(owner, command, state), **evidence}
    head = ns.model_head(owner._session())
    value = (head or {}).get('value') or {}
    inputs = value.get('component_inputs')
    exact_head = (value.get('accepted_model_ref') == ref
                  and value.get('analysis_intent_ref') == intent_ref and type(inputs) is dict)
    before_dispatch = observed == 'FAILED' and exact_head and not inputs
    partial = (_partial_model_failure_reconciliation(owner, command, intent_ref, head)
               if observed == 'FAILED' and exact_head and inputs else None)
    head_proof = ({'value_sha256': digest(value), 'accepted_model_ref': deepcopy(ref),
                  'analysis_intent_ref': deepcopy(intent_ref), 'component_input_count': len(inputs)}
                  if exact_head else None)
    settled = before_dispatch or partial is not None
    result = {'schema_version': 'mas-canonical-model-analysis-operation-observation/1.0',
        'request_id': command['request_id'], 'original_command_sha256': digest(command),
        'accepted_model_ref': deepcopy(ref), 'input_context_sha256': command['input_context_sha256'],
        'scope': deepcopy(model['scope']), 'intent_ref': intent_ref, 'state': observed,
        'original_intent_persisted': observed != 'NOT_STARTED',
        'operation_outcome': 'settled' if settled else 'unknown',
        'failed_before_any_scientific_dispatch': before_dispatch, 'model_head_observation': head_proof,
        'scientific_input_refs': deepcopy(list(inputs.values())) if exact_head else None,
        'scientific_results_claimed': False, 'analysis_completed': False,
        'reason_codes': ['ORIGINAL_MODEL_INTENT_' + observed]
                        + ([] if settled else ['ORIGINAL_OPERATION_SETTLEMENT_NOT_PROVEN']), **evidence}
    if partial is not None:
        delta_head = 'storage_format' in head
        if delta_head:
            head_proof['head_record_sha256'] = head['head_sha256']
        result.update(schema_version='mas-canonical-model-analysis-operation-observation/' + ('1.2' if delta_head else '1.1'),
                      failed_after_partial_scientific_dispatch=True,
                      partial_failure_reconciliation=partial, reconciliation_sha256=digest(partial))
    return result


def model_operation_observation_proof(command, value):
    """Closed original failure settlement; it never authorizes an old-input replay."""
    try:
        _analyze_identity(command)
        if type(value) is not dict:
            return False
        sha = digest(_intent(command)); ref = command['accepted_model_ref']
        intent_ref = {'preparation_id': 'model-analysis-intent:' + sha,
                      'scope': ref['scope'], 'input_sha256': sha}
        head = value.get('model_head_observation') or {}; origin = value.get('recovery_origin') or {}
        hashed = lambda text: type(text) is str and len(text) == 64 and all(c in '0123456789abcdef' for c in text)
        if not (type(head) is dict and type(origin) is dict
            and value.get('request_id') == command['request_id']
            and value.get('original_command_sha256') == digest(command)
            and value.get('accepted_model_ref') == ref and value.get('scope') == ref['scope']
            and value.get('input_context_sha256') == command['input_context_sha256']
            and value.get('intent_ref') == intent_ref and value.get('state') == 'FAILED'
            and value.get('original_intent_persisted') is True and value.get('operation_outcome') == 'settled'
            and head.get('accepted_model_ref') == ref and head.get('analysis_intent_ref') == intent_ref
            and hashed(head.get('value_sha256')) and hashed(head.get('head_record_sha256',head['value_sha256']))
            and value.get('read_only_reconciliation') is True
            and value.get('old_request_replayed') is False and value.get('original_transport_http_status') == 503
            and hashed(value.get('original_transport_response_sha256'))
            and type(origin.get('owner_pid')) is int and origin['owner_pid'] > 0
            and type(origin.get('transport_instance_id')) is str and bool(origin['transport_instance_id'])
            and value.get('scientific_results_claimed') is False and value.get('analysis_completed') is False):
            return False
        schema = value.get('schema_version')
        delta_head = schema == 'mas-canonical-model-analysis-operation-observation/1.2'
        if ('head_record_sha256' in head) != delta_head:
            return False
        if schema == 'mas-canonical-model-analysis-operation-observation/1.0':
            return (value.get('failed_before_any_scientific_dispatch') is True
                    and value.get('scientific_input_refs') == [] and head.get('component_input_count') == 0)
        if schema not in ('mas-canonical-model-analysis-operation-observation/1.1',
                          'mas-canonical-model-analysis-operation-observation/1.2'):
            return False
        expected = {'schema_version', 'request_id', 'original_command_sha256', 'accepted_model_ref',
                    'input_context_sha256', 'scope', 'intent_ref', 'state', 'original_intent_persisted',
                    'operation_outcome', 'failed_before_any_scientific_dispatch', 'model_head_observation',
                    'scientific_input_refs', 'scientific_results_claimed', 'analysis_completed', 'reason_codes',
                    'recovery_origin', 'read_only_reconciliation', 'original_transport_http_status',
                    'original_transport_response_sha256', 'old_request_replayed',
                    'failed_after_partial_scientific_dispatch', 'partial_failure_reconciliation', 'reconciliation_sha256'}
        if (set(value) != expected or value['failed_before_any_scientific_dispatch'] is not False
                or value['failed_after_partial_scientific_dispatch'] is not True):
            return False
        partial = value['partial_failure_reconciliation']; refs = value['scientific_input_refs']
        if (type(partial) is not dict or set(partial) != {'schema_version', 'model_head_sha256',
                'component_inputs_sha256', 'model_scope_job_states', 'components'} or digest(partial) != value['reconciliation_sha256']
                or partial['schema_version'] != 'mas-model-failed-partial-dispatch-reconciliation/1.0'
                or partial['model_head_sha256'] != head.get('head_record_sha256',head['value_sha256'])
                or type(refs) is not list or not refs
                or type(partial['components']) is not list or len(partial['components']) != len(refs)
                or head['component_input_count'] != len(refs)):
            return False
        def checked_jobs(jobs, scope, excluded_preparation=None):
            if type(jobs) is not list:
                return None
            by_job = {}
            for job in jobs:
                if (type(job) is not dict or set(job) != {'job_id', 'preparation_ref', 'state', 'result_ref'}
                        or job['state'] != 'COMPLETED' or type(job['job_id']) is not str
                        or job['job_id'] in by_job):
                    return None
                prepared = job['preparation_ref']; result = job['result_ref']
                if (type(prepared) is not dict or set(prepared) != {'preparation_id', 'scope', 'input_sha256'}
                        or prepared['scope'] != scope or prepared['preparation_id'] == excluded_preparation
                        or not hashed(prepared['input_sha256']) or type(prepared['preparation_id']) is not str
                        or type(result) is not dict or set(result) != {'result_id', 'result_sha256'}
                        or result['result_id'] != job['job_id'] + '_RESULT' or not hashed(result['result_sha256'])):
                    return None
                by_job[job['job_id']] = job
            return by_job
        if checked_jobs(partial['model_scope_job_states'], ref['scope'], intent_ref['preparation_id']) is None:
            return False
        inputs = {}; completed = 0
        for item in partial['components']:
            if type(item) is not dict or set(item) != {'instance_id', 'scientific_input_ref', 'job_states',
                                                     'domain_states', 'domain_result_refs'}:
                return False
            current = item['scientific_input_ref']; uid = item['instance_id']
            if (type(current) is not dict or set(current) != {'preparation_id', 'scope', 'input_sha256'}
                    or current not in refs or uid in inputs or current['scope'].get('component_instance_id') != uid
                    or not hashed(current['input_sha256']) or not all(current['scope'].get(key) == ref['scope'].get(key)
                        for key in ('project_id', 'assessment_session_id', 'catalogue_ref', 'native_document_unique_id'))):
                return False
            inputs[uid] = current
            jobs = item['job_states']; states = item['domain_states']; results = item['domain_result_refs']
            if type(jobs) is not list or type(states) is not dict or set(states) != {'ENV', 'ECO'} or type(results) is not dict:
                return False
            by_job = checked_jobs(jobs, current['scope'])
            if by_job is None:
                return False
            if set(results) != {domain for domain, state in states.items() if state.get('state') == 'COMPLETED'}:
                return False
            for domain, state in states.items():
                if state.get('state') not in ('NOT_STARTED', 'PREPARED', 'COMPLETED'):
                    return False
                if state['state'] == 'COMPLETED':
                    job = by_job.get(state.get('job_id'))
                    if (job is None or job['preparation_ref'] != {key: state[key] for key in
                            ('preparation_id', 'scope', 'input_sha256')} or job['result_ref'] != results[domain]):
                        return False
                    completed += 1
        return (len(inputs) == len(refs) and partial['component_inputs_sha256'] == digest(inputs) and completed > 0)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def _read_original_facade_capture(service, command, value):
    """Read the owning immutable facade preparations without publishing a current head."""
    from .building_scaffold import BIM
    from .catalogue.canonical_capture_transport import facade_capture_saved
    owner=service.canonical_assessment;entry=owner.entry
    need(facade_capture_saved(command,value), 'EXACT_ORIGINAL_FACADE_PERSISTENCE_RECEIPT_REQUIRED')
    entry._same_original_store()
    ref=value['native_bim_ref'];scope=command['assessment_scope'];observation=command['observation']
    need(scope['project_id']==entry.project['project_id'], 'ORIGINAL_FACADE_PROJECT_STORE_CHANGED')
    body=entry.namespace.preparation(ref['preparation_id'],ref['scope'],ref['input_sha256'])
    expected={'schema_version':BIM,'producer_role':'bim_agent','scope':deepcopy(scope),
        'scope_completeness':observation['scope_completeness'],
        'declared_facade_inventory':observation['declared_facade_inventory'],'facades':deepcopy(observation['facades']),
        'original_native_request_id':command['request_id'],'original_native_command_sha256':digest(command),
        'scope_confirmation':deepcopy(command['scope_confirmation']),
        'original_native_expectation':deepcopy(command['native_expectation_after']),
        'display_objects':deepcopy(observation.get('display_objects',[]))}
    need(digest(body)==ref['input_sha256'] and body==expected,'ORIGINAL_FACADE_EXACT_IMMUTABLE_INPUT_READBACK_REQUIRED')
    quantity_ref=value['building_quantity_ref'];quantity_sha=None
    if quantity_ref is not None:
        quantity=entry.namespace.preparation(quantity_ref['preparation_id'],quantity_ref['scope'],quantity_ref['input_sha256'])
        need(digest(quantity)==quantity_ref['input_sha256']
            and quantity.get('schema_version')=='mas-building-scaffold-quantity-preparation/1.0'
            and quantity.get('scope')==scope and quantity.get('original_native_bim_input_ref')==ref,
            'ORIGINAL_FACADE_EXACT_QUANTITY_READBACK_REQUIRED')
        quantity_sha=digest(quantity)
    return {'native_bim_ref':deepcopy(ref),'native_bim_value_sha256':digest(body),
        'building_quantity_ref':deepcopy(quantity_ref),'building_quantity_value_sha256':quantity_sha,
        'immutable_facade_readback_verified':True}


def read_original_capture_acceptance(service, command, original_response, *, original_identity):
    """Read one already-accepted immutable model; never enter capture or analysis."""
    owner=getattr(service,'canonical_assessment',None)
    if owner is None:return None
    try:
        service._serial()
        need(type(command) is dict and command.get('schema_version') in (NATIVE,NATIVE_BATCHED,'mas-canonical-building-facade-native-capture/1.0')
            and type(original_response) in (tuple,list) and len(original_response)==2
            and original_response[0]==200 and type(original_response[1]) is bytes,
            'ORIGINAL_ACCEPTED_NATIVE_MODEL_RESPONSE_REQUIRED')
        need(type(original_identity) is dict and set(original_identity)=={'owner_pid','transport_instance_id'}
            and type(original_identity['owner_pid']) is int and original_identity['owner_pid']>0
            and type(original_identity['transport_instance_id']) is str and bool(original_identity['transport_instance_id']),
            'EXACT_ORIGINAL_CAPTURE_OWNER_ORIGIN_REQUIRED')
        host=command.get('host_binding') or {}
        need({k:host.get(k) for k in ('owner_pid','transport_instance_id')}==original_identity,
            'ORIGINAL_CAPTURE_PACKET_OWNER_ORIGIN_REQUIRED')
        value=json.loads(original_response[1])
        if command['schema_version']=='mas-canonical-building-facade-native-capture/1.0':
            facts=_read_original_facade_capture(service,command,value)
            return {**deepcopy(value),'capture_recovery':{
                'schema_version':'mas-canonical-building-facade-capture-release-proof/1.0',
                'recovery_origin':deepcopy(original_identity),'original_command_sha256':digest(command),
                'original_response_sha256':digest_raw(original_response[1]),**facts,
                'read_only_reconciliation':True,'old_request_replayed':False,'release_only':True}}
        ref=value['accepted_model_ref'];model=read_model(owner,ref)
        need(ref['scope']['project_id']==owner.entry.project['project_id']
            and model['source_packet']==command and model['original_native_request_id']==command['request_id']
            and model['original_native_command_sha256']==digest(command)
            and value.get('schema_version')=='mas-canonical-model-capture-result/1.0'
            and value.get('status')=='MODEL_ACCEPTED' and value.get('request_id')==command['request_id']
            and value.get('original_command_sha256')==digest(command) and value.get('scope')==ref['scope']
            and value.get('original_store_persisted') is True and value.get('candidate_preparation_called') is False,
            'ORIGINAL_CAPTURE_EXACT_IMMUTABLE_MODEL_READBACK_REQUIRED')
        return {**deepcopy(value),'capture_recovery':{
            'schema_version':'mas-canonical-model-capture-release-proof/1.0','recovery_origin':deepcopy(original_identity),
            'original_command_sha256':digest(command),'original_response_sha256':digest_raw(original_response[1]),
            'accepted_model_ref':deepcopy(ref),'accepted_model_value_sha256':digest(model),
            'immutable_model_readback_verified':True,'read_only_reconciliation':True,'old_request_replayed':False,'release_only':True}}
    except (ValueError,KeyError,TypeError,OSError,RuntimeError):return None


def capture_uncertain_response(command, original_response):
    try:
        status, raw = original_response
        if status != 503 or type(raw) is not bytes:
            return False
        value = json.loads(raw)
        if type(value) is not dict:
            return False
        if value.get('schema_version') == 'mas-current-design-eco-owner-return/0.1-source':
            return value.get('status') == 'unavailable' and value.get('reason') == 'SOURCE_POOL_ADMISSION_WINDOW_INVALIDATED'
        return (type(value.get('reason')) is str and bool(value['reason'])
            and value == {'schema_version':'mas-canonical-model-capture-disposition/1.0', 'status':'OUTCOME_UNKNOWN',
                'request_id':command['request_id'], 'original_command_sha256':digest(command),
                'reason':value['reason'], 'retry_authorized':False})
    except (KeyError, TypeError, ValueError):
        return False


def read_rolled_back_capture(service, command, original_response, *, original_identity):
    """Prove an exact refused publication absent; never retry the native command."""
    owner = getattr(service, 'canonical_assessment', None)
    if owner is None:
        return None
    try:
        status, raw = original_response
        value = json.loads(raw)
        need(status == 422 and type(raw) is bytes
             and command.get('schema_version') in (NATIVE, NATIVE_BATCHED)
             and value.get('schema_version') == 'mas-material-pipeline-status/1.0'
             and value.get('status') == 'unavailable'
             and value.get('reason') == 'MODEL_CURRENT_SNAPSHOT_PRIOR_RETIREMENT_PENDING'
             and set(original_identity) == {'owner_pid', 'transport_instance_id'}
             and {key: command['host_binding'][key] for key in original_identity} == original_identity,
             'ORIGINAL_CAPTURE_ATOMIC_REFUSAL_REQUIRED')
        scope = {**command['assessment_scope'], 'snapshot_id': command['snapshot_identity']['snapshot_id']}
        from .catalogue.capture_selection import retain_floor_functions
        with protected_admission_replay(), owner.entry.mutex:
            owner._permission('read_assessment')
            owner.entry._same_original_store()
            namespace = owner.entry.namespace
            need(all(scope.get(k) == v for k, v in owner._session().items()), 'MODEL_CAPTURE_ORIGINAL_SESSION_REQUIRED')
            previous = namespace.current_model_snapshot_ref(scope)
            need(previous is not None and previous['scope']['snapshot_id'] != scope['snapshot_id'],
                 'MODEL_CAPTURE_REJECTION_CURRENT_SNAPSHOT_CHANGED')
            head = namespace.model_head(owner._session())
            need(head is not None and head['selection_head_sha256'] ==
                 command['acceptance_intent']['predecessor_model_head_sha256'],
                 'MODEL_CAPTURE_REJECTION_PREDECESSOR_CHANGED')
            model = accepted_model_value(command, scope, command['observation']['objects'])
            retain_floor_functions(model, read_model(owner, previous))
            sha = digest(model)
            ref = {'preparation_id': 'accepted-model-snapshot:' + sha, 'scope': scope, 'input_sha256': sha}
            namespace._require_unretired_model_snapshot(ref['preparation_id'], scope, sha)
            need(namespace.known_preparation_state(ref['preparation_id'], scope, sha) ==
                 {'state': 'NOT_STARTED', 'sealed_result': None}, 'MODEL_CAPTURE_REJECTION_NOT_ABSENT')
            owner.entry._same_original_store()
        return {'schema_version': 'mas-canonical-model-capture-rollback-readback/1.0',
                'status': 'NOT_ACCEPTED', 'request_id': command['request_id'], 'scope': scope,
                'original_owner': deepcopy(original_identity), 'original_command_sha256': digest(command),
                'original_response_sha256': digest_raw(raw), 'original_http_status': status,
                'unpublished_model_ref': ref, 'original_store_persisted': False,
                'read_only_reconciliation': True, 'old_request_replayed': False}
    except (ValueError, KeyError, TypeError, OSError, RuntimeError):
        return None


def read_committed_capture_after_error(service, command, original_response, *, original_identity):
    """Read the current, exact accepted model for an authenticated original Owner handoff."""
    owner = getattr(service, 'canonical_assessment', None)
    if owner is None:
        return None
    try:
        status, raw = original_response
        host = command['host_binding']
        need(capture_uncertain_response(command, original_response)
             and command.get('schema_version') in (NATIVE, NATIVE_BATCHED)
             and set(original_identity) == {'owner_pid', 'transport_instance_id'}
             and type(original_identity['owner_pid']) is int and original_identity['owner_pid'] > 0
             and type(original_identity['transport_instance_id']) is str and bool(original_identity['transport_instance_id'])
             and {key: host[key] for key in original_identity} == original_identity,
             'ORIGINAL_CAPTURE_UNCERTAIN_ERROR_HANDOFF_REQUIRED')
        scope = {**command['assessment_scope'], 'snapshot_id': command['snapshot_identity']['snapshot_id']}
        command_sha = digest(command)
        with protected_admission_replay(), owner.entry.mutex:
            owner._permission('read_assessment')
            owner.entry._same_original_store()
            namespace = owner.entry.namespace
            locator = namespace.model_selection_locator(owner._session())
            ref = locator['accepted_model_ref']
            need(ref['scope'] == scope and namespace.current_model_snapshot_ref(scope) == ref,
                 'ORIGINAL_CAPTURE_CURRENT_SELECTION_REQUIRED')
            model = read_model(owner, ref)
            need(model['original_native_request_id'] == command['request_id']
                 and model['original_native_command_sha256'] == command_sha and model['source_packet'] == command
                 and model['scientific_preparation_performed'] is False,
                 'ORIGINAL_CAPTURE_EXACT_IMMUTABLE_MODEL_READBACK_REQUIRED')
            owner.entry._same_original_store()
        return {'schema_version': 'mas-canonical-model-capture-committed-readback/1.0',
                'status': 'MODEL_ACCEPTED', 'request_id': command['request_id'], 'scope': deepcopy(scope),
                'original_owner': deepcopy(original_identity), 'original_command_sha256': command_sha,
                'original_http_status': status, 'original_response_sha256': digest_raw(raw),
                'accepted_model_ref': deepcopy(ref), 'model_head_sha256': locator['model_head_sha256'],
                'immutable_model_readback_verified': True, 'original_store_persisted': True,
                'publication_outcome': 'unverified', 'read_only_reconciliation': True, 'old_request_replayed': False}
    except (ValueError, KeyError, TypeError, OSError, RuntimeError):
        return None


def saved_facade_publication_command(command):
    from re import fullmatch
    refs = {'accepted_model_ref':'accepted-model-snapshot:', 'native_capture_ref':'native-building-facades:',
            'quantity_ref':'building-scaffold-quantity:'}
    need(type(command) is dict and set(command) == {'schema_version','request_id',*refs}
         and command['schema_version'] == SAVED_FACADE_PUBLICATION_COMMAND,
         'EXACT_SAVED_FACADE_PUBLICATION_COMMAND_REQUIRED')
    for key, prefix in refs.items():
        ref = command[key]
        need(type(ref) is dict and set(ref) == {'preparation_id','scope','input_sha256'}
             and type(ref['scope']) is dict and type(ref['input_sha256']) is str
             and fullmatch('[0-9a-f]{64}',ref['input_sha256']) and ref['preparation_id'] == prefix + ref['input_sha256'],
             'EXACT_SAVED_FACADE_PUBLICATION_REF_REQUIRED')
    content = {key:value for key,value in command.items() if key != 'request_id'}
    need(command['request_id'] == 'publish-saved-facade:' + digest(content), 'SAVED_FACADE_PUBLICATION_REQUEST_ID_CHANGED')
    return command


def saved_facade_publication(service, command, *, observe_only=False):
    from .building_scaffold import publish_saved_facade_refresh
    command = saved_facade_publication_command(command)
    owner = service.canonical_assessment
    value = publish_saved_facade_refresh(owner, command['accepted_model_ref'], native_capture_ref=command['native_capture_ref'],
                                        quantity_ref=command['quantity_ref'], observe_only=observe_only)
    return {**value,'request_id':command['request_id'],'original_command_sha256':digest(command)}


def saved_facade_publication_result_matches(command, value, status):
    try:
        saved_facade_publication_command(command)
        if (type(value) is not dict or value.get('schema_version') != SAVED_FACADE_PUBLICATION_RETURN
                or value.get('request_id') != command['request_id'] or value.get('original_command_sha256') != digest(command)
                or value.get('accepted_model_ref') != command['accepted_model_ref']
                or value.get('native_bim_ref') != command['native_capture_ref']
                or value.get('building_quantity_ref') != command['quantity_ref']
                or any(value.get(key) is not False for key in ('capture_replayed','quantity_recalculated','ENV_called','ECO_called'))):
            return False
        if status == 422:
            return value.get('status') == 'NOT_PUBLISHED' and 'context_publication' not in value and bool(value.get('reason'))
        current = value.get('context_publication')
        return (status == 200 and value.get('status') in ('PUBLISHED','ALREADY_PUBLISHED') and type(current) is dict
             and current.get('native_capture_ref') == command['native_capture_ref']
             and current.get('building_quantity_ref') == command['quantity_ref'])
    except (KeyError, TypeError, ValueError):
        return False
