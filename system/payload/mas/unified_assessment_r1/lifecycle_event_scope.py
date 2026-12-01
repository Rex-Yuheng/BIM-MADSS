"""Explicit saved project extents over one accepted model; no scientific defaults."""
from copy import deepcopy
from .canonical_env_evaluator import digest
from .numeric_comparison import compare_numeric_group

SCHEMA='mas-project-lifecycle-event-scope/1.0'
REVIEWED_SCOPE = 'mas-project-lifecycle-event-scope/1.1'
TERMINAL='whole_component_full_render_last_in_place'
TERMINAL_WDVS='external_insulation_and_render_last_in_place'
REPLACEMENT='full_continuous_exterior_render_retain_insulation'
AREA='native_exterior_surface_project_estimate'
VOLUME='sum_covered_core_interior_native_volumes_project_estimate'
SUBSTRATE='retain_sound_compatible_reinforcement_direct_finish_no_prep'
EXT='external_wall_exterior_finish'
INS='external_wall_insulation'
WALL_FIELDS=('terminal_extent','exterior_replacement_extent','WDVS_billing_area','joint_billing_volume','render_substrate_assumption')
REMOVAL_CHOICES = 'uploaded_removal_choices'

def need(value,reason):
    if not value:raise ValueError(reason)

def validate(value):
    if value is None:return None
    keys={'schema_version','accepted_model_ref','component_bindings',
        'terminal_extent','exterior_replacement_extent','WDVS_billing_area','joint_billing_volume','render_substrate_assumption'}
    need(type(value) is dict and keys <= set(value) <= keys | {'correlated_service_scopes', REMOVAL_CHOICES}
         and value['schema_version'] in (SCHEMA, REVIEWED_SCOPE),
        'LCC_PROJECT_EVENT_SCOPE_CLOSED_FIELDS_REQUIRED')
    choices=value.get('correlated_service_scopes', [])
    if 'correlated_service_scopes' in value:
        need(type(choices) is list and choices and all(type(row) is dict and set(row)=={
            'instance_id','slot_id','event_kind','service_use_ref','correspondence_sha256','target','native_quantity_sha256','physical_scope'}
            and type(row['instance_id']) is str and row['instance_id'] and type(row['slot_id']) is str and row['slot_id']
            and row['event_kind'] in ('replacement','terminal') and type(row['physical_scope']) is dict
            and row['physical_scope'].get('joint_included_work_same_scope') is True for row in choices),
            'LCC_PROJECT_CORRELATED_SERVICE_CHOICES_REQUIRED')
        tokens=[(row['instance_id'],row['slot_id'],row['event_kind']) for row in choices]
        need(len(tokens)==len(set(tokens)), 'LCC_PROJECT_CORRELATED_SERVICE_CHOICE_NOT_UNIQUE')
    removal_choices = value.get(REMOVAL_CHOICES, [])
    if REMOVAL_CHOICES in value:
        validate_removal_choices(removal_choices, allow_reviews=value['schema_version'] == REVIEWED_SCOPE)
    ref=value['accepted_model_ref']
    need(type(ref) is dict and set(ref)=={'preparation_id','scope','input_sha256'} and type(ref['input_sha256']) is str
        and len(ref['input_sha256'])==64 and all(x in '0123456789abcdef' for x in ref['input_sha256'])
        and ref['preparation_id']=='accepted-model-snapshot:'+ref['input_sha256'] and type(ref['scope']) is dict
        and all(type(ref['scope'].get(k)) is str and ref['scope'][k] for k in
            ('project_id','assessment_session_id','native_document_unique_id','snapshot_id')),
        'LCC_PROJECT_EVENT_SCOPE_EXACT_MODEL_REF_REQUIRED')
    need(all(all(row['scope_binding'][key] == ref['scope'][key]
                 for key in ('project_id','assessment_session_id','snapshot_id')) for row in removal_choices),
         'LCC_PROJECT_REMOVAL_CHOICE_SCOPE_CHANGED')
    rows=value['component_bindings']
    need(type(rows) is list and (bool(rows) or (bool(choices or removal_choices) and all(value[k] is None for k in (
        'terminal_extent','exterior_replacement_extent','WDVS_billing_area','joint_billing_volume','render_substrate_assumption'))))
        and all(type(row) is dict and
        set(row)=={'instance_id','version_id'} and all(type(v) is str and v for v in row.values()) for row in rows)
        and [x['instance_id'] for x in rows]==sorted({x['instance_id'] for x in rows}),
        'LCC_PROJECT_EVENT_SCOPE_SORTED_INSTANCE_BINDINGS_REQUIRED')
    need(value['terminal_extent'] in (None,TERMINAL,TERMINAL_WDVS) and value['exterior_replacement_extent'] in (None,REPLACEMENT)
        and value['WDVS_billing_area'] in (None,AREA) and value['joint_billing_volume'] in (None,VOLUME),'LCC_PROJECT_EVENT_EXTENT_NOT_SUPPORTED')
    need(value['render_substrate_assumption'] in (None,SUBSTRATE) and
        (value['render_substrate_assumption'] is None or value['exterior_replacement_extent']==REPLACEMENT),
        'LCC_PROJECT_SUBSTRATE_REQUIRES_RENDER_REPLACEMENT_SCOPE')
    return deepcopy(value)


def validate_removal_choices(choices, *, allow_reviews=False):
    from .canonical_lcc_contracts import CONDITION_VALUE, _check
    need(type(choices) is list and 0 < len(choices) <= 4096, 'LCC_PROJECT_REMOVAL_CHOICES_REQUIRED')
    identities = set()
    for row in choices:
        fields = {'instance_id','slot_ids','event_kind','event_year','service_use_ref','use_identity','scope_binding','conditions'}
        need(type(row) is dict and fields <= row.keys() <= fields | {'project_facts'} | ({'project_review'} if allow_reviews else set()),
            'LCC_PROJECT_REMOVAL_CHOICE_FIELDS_REQUIRED')
        instance, slots, kind, year = (row[key] for key in ('instance_id','slot_ids','event_kind','event_year'))
        need(type(instance) is str and instance and type(slots) is list and slots
             and all(type(slot) is str and slot for slot in slots) and slots == sorted(set(slots))
             and type(year) is int and (kind == 'terminal' and year == 50 or kind == 'replacement' and 0 < year < 50),
             'LCC_PROJECT_EXACT_REMOVAL_EVENT_SCOPE_REQUIRED')
        reference = row['service_use_ref']
        need(type(reference) is dict and all(type(reference.get(key)) is str and reference[key]
             for key in ('permanent_id','record_version','sha256'))
             and len(reference['sha256']) == 64 and all(char in '0123456789abcdef' for char in reference['sha256']),
             'LCC_PROJECT_EXACT_REMOVAL_USE_REF_REQUIRED')
        use = row['use_identity']
        need(type(use) is dict and set(use) == {'use_id','use_version'} and all(type(value) is str and value for value in use.values()),
             'LCC_PROJECT_EXACT_REMOVAL_USE_IDENTITY_REQUIRED')
        bound = row['scope_binding']
        need(type(bound) is dict and set(bound) == {'project_id','assessment_session_id','component_instance_id',
             'snapshot_id','scenario_ref','event_id','workzone_id','outgoing_batch_ids','native_billing_quantity'},
             'LCC_PROJECT_REMOVAL_MEASUREMENT_SCOPE_REQUIRED')
        need(all(type(bound[key]) is str and bound[key] for key in ('project_id','assessment_session_id',
             'component_instance_id','snapshot_id','event_id','workzone_id')) and bound['component_instance_id'] == instance
             and type(bound['scenario_ref']) is dict and bound['scenario_ref']
             and type(bound['outgoing_batch_ids']) is dict and set(bound['outgoing_batch_ids']) == set(slots)
             and all(type(batch) is str and batch for batch in bound['outgoing_batch_ids'].values()),
             'LCC_PROJECT_REMOVAL_EXACT_OUTGOING_SCOPE_REQUIRED')
        _check(bound['native_billing_quantity'], CONDITION_VALUE, '/native_billing_quantity', user_input=True)
        quantity = bound['native_billing_quantity']
        need(type(quantity['value']) is str and type(quantity['unit']) is str and quantity['unit'],
             'LCC_PROJECT_REMOVAL_NATIVE_BILLING_QUANTITY_REQUIRED')
        identity = instance, tuple(slots), kind, year, digest(reference), digest(use)
        need(identity not in identities, 'LCC_PROJECT_REMOVAL_CHOICE_NOT_UNIQUE')
        identities.add(identity)
        conditions = row['conditions']
        need(type(conditions) is dict and all(type(key) is str and key for key in conditions),
             'LCC_PROJECT_REMOVAL_CONDITIONS_REQUIRED')
        for condition in conditions.values():
            _check(condition, CONDITION_VALUE, '/project_removal_condition', user_input=True)
        if 'project_facts' in row:
            from .qualified_facts import validate_project_facts
            validate_project_facts(row['project_facts'], slots)
        if 'project_review' in row:
            review = row['project_review']
            need(type(review) is dict and {'reviewer','observation','materials','findings'} <= set(review)
                 <= {'reviewer','observation','materials','findings','project_facts','application_scope'}
                 and all(type(review[k]) is str and review[k].strip() for k in ('reviewer','observation'))
                 and type(review['materials']) is dict and set(review['materials']) == set(slots)
                 and type(review['findings']) is dict and bool(review['findings'] or review.get('project_facts'))
                 and not review['findings'].keys() & conditions.keys(), 'LCC_PROJECT_REVIEW_INCOMPLETE')
            if 'application_scope' in review:
                need(review['application_scope'] == 'matching_native_glazing_installation'
                     and slots == ['window_glazing']
                     and set(review.get('project_facts', {}).get('members', {}).get('window_glazing', {}))
                     == {'actual_glazing_system'}, 'LCC_GLAZING_INSTALLATION_REVIEW_SCOPE_REQUIRED')
            for material in review['materials'].values():
                need(type(material) is dict and set(material) == {'permanent_id','record_version'}
                     and all(type(v) is str and v.strip() for v in material.values()), 'LCC_PROJECT_REVIEW_MATERIAL_REQUIRED')
            if 'project_facts' in review:
                from .qualified_facts import validate_project_facts
                validate_project_facts(review['project_facts'], slots)
            for key, finding in review['findings'].items():
                need(type(key) is str and key.strip(), 'LCC_PROJECT_REVIEW_CONDITION_REQUIRED')
                _check(finding, CONDITION_VALUE, '/project_removal_review', user_input=True)
                need(type(finding['value']) is bool and finding['unit'] is None,
                     'LCC_PROJECT_METHOD_REVIEW_REQUIRES_BOOLEAN_FINDING')


def bind_removal_choices(prepared):
    """The saved declaration follows only the exact prepared model and component."""
    project = prepared['project_context']
    scope = (project.get('context') or {}).get('lifecycle_event_scope') or {}
    accepted = prepared.get('accepted_model_ref')
    if not accepted or scope.get('accepted_model_ref') != accepted or not scope.get(REMOVAL_CHOICES):
        return []
    revision = project.get('revision_id', '')
    checksum = revision.removeprefix('project-context:sha256:')
    need(revision != checksum and len(checksum) == 64 and all(char in '0123456789abcdef' for char in checksum),
         'LCC_PROJECT_EVENT_SCOPE_SAVED_REVISION_REQUIRED')
    instance = prepared['scope']['component_instance_id']
    return [{**deepcopy(row), 'declaration_ref':{'record_id':revision,'sha256':checksum}}
            for row in scope[REMOVAL_CHOICES] if row['instance_id'] == instance]

def model_options(owner):
    reader=getattr(owner,'model_descriptor',None)
    descriptor=reader() if callable(reader) else None
    ref=(descriptor or {}).get('accepted_model_ref')
    if ref is None:return None
    from .model_acceptance import read_model
    model=read_model(owner,ref)
    rows=[]; labels={}
    for obj in model['objects']:
        if obj.get('component_id')!='external_wall':continue
        identity=obj.get('identity_binding') or {}
        if identity.get('element_unique_id')!=obj['instance_id'] or not identity.get('version_id'):continue
        rows.append({'instance_id':obj['instance_id'],'version_id':identity['version_id']})
        labels[obj['instance_id']]=obj.get('display_name') or obj['instance_id']
    rows.sort(key=lambda x:x['instance_id'])
    result = {'accepted_model_ref':deepcopy(ref),'component_bindings':rows,
        'label':model.get('display_name') or 'Accepted model','component_count':len(rows), 'component_labels':labels}
    choices = correlated_options(owner, model, ref)
    if choices:
        result['correlated_service_options'] = choices
    return result


def correlated_options(owner, model, ref):
    if not getattr(getattr(owner,'service',None), '_shared_evidence_pool_selected', False):
        return []
    objects = [obj for obj in model['objects'] if obj.get('component_id') in ('floor','window')]
    if not objects:return []
    from contextlib import nullcontext
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    from .normal_pool_lifecycle import project_service_sources
    from .canonical_pool_services import resolve_internal_services
    from .canonical_service_rules import correlated_provisional_eligible
    from .model_acceptance import _option_binding_inputs, _resolve_model_object_bindings
    from .component_assessment import _capture_packet
    from .component_preparation import native_quantity, native_slot
    from .correlated_service_scope import project_choice, target_binding
    installed=getattr(owner.service.pipeline_authority,'_installed_runtime',None)
    with protected_admission_replay(), (installed.library_read_scope() if installed is not None
            and getattr(installed,'_library_read_scope',None) is None else nullcontext()):
        try:
            provider = owner._provider()
            source_rows, loaded, _ = project_service_sources(owner)
            services, _ = resolve_internal_services(provider, source_rows, preloaded=loaded)
        except (ValueError, KeyError, TypeError):
            return []
        routes = [(service, branch) for service in services.values() if correlated_provisional_eligible(service)
            for branch in service['companion_rule']['target_branches']]
        if not routes:return []
        options = []; targets = {}; binding_inputs = None
        for obj in objects:
            try:
                packet = _capture_packet(model, obj, owner.catalogue, verified_model_ref=ref)
                native = packet.get('assessment_native_inputs')
                if native is None:continue
                if binding_inputs is None:
                    binding_inputs = _option_binding_inputs(owner)
                bindings, _ = _resolve_model_object_bindings(owner, ref, model, obj, packet, native_inputs=native,
                    option_binding_inputs=binding_inputs)
                for binding in bindings:
                    slot = binding['canonical_slot_id']; record = binding['imported_record_ref']
                    candidates = [(service, branch) for service, branch in routes if branch['target']['record_ref'] == record
                        and branch['target']['canonical_slot'] == slot]
                    if not candidates:continue
                    profile = binding['source_profile_id']; own = binding['qualified_Use_ref']['use_id']
                    key = (digest(record),slot,profile,own)
                    if key not in targets:
                        loaded = provider.get_record(record)
                        targets[key] = target_binding(record, loaded['data'], profile_id=profile,own_use_id=own,slot=slot)
                    target = targets[key]
                    quantity = native_quantity(native,binding)
                    width = native_slot(native,binding)['thickness_si']['lexeme']
                    for service, branch in candidates:
                        if branch['target'] != target:continue
                        for kind in service['companion_rule']['allowed_event_kinds']:
                            choice = project_choice(obj['instance_id'],slot,service,branch,quantity,width,kind)
                            if choice is not None:
                                options.append({'choice':choice,'object_label':obj.get('display_name') or obj['instance_id'],
                                    'source_position':service['price_fact']['source_position']})
            except (ValueError, KeyError, TypeError):
                continue
        return options

def validate_current(owner,value):
    value=validate(value)
    if value is None:return
    saved=((getattr(owner,'context_view',None) or {}).get('context') or {}).get('lifecycle_event_scope')
    # Changing scaffold weeks does not re-adopt an unchanged saved declaration.
    # Each component still passes bind_to_prepared before any event can use it.
    if value==saved:return
    options=model_options(owner)
    same_wall_scope = (type(saved) is dict and bool(value['component_bindings'])
        and all(value[key] == saved[key] for key in ('accepted_model_ref', 'component_bindings', *WALL_FIELDS)))
    current_ref = (options or {}).get('accepted_model_ref')
    if value.get(REMOVAL_CHOICES):
        need(current_ref == value['accepted_model_ref'], 'LCC_PROJECT_EVENT_SCOPE_CURRENT_MODEL_CHANGED')
        from .model_acceptance import read_model
        model = read_model(owner, current_ref)
        instances = {row['instance_id'] for row in model['objects'] if row.get('component_id')}
        need(all(row['instance_id'] in instances for row in value[REMOVAL_CHOICES]),
             'LCC_PROJECT_REMOVAL_CHOICE_OUTSIDE_ACCEPTED_MODEL')
    if same_wall_scope:
        need(current_ref is not None and all(value['accepted_model_ref']['scope'].get(key) == current_ref['scope'].get(key)
            for key in ('project_id','assessment_session_id','native_document_unique_id','catalogue_ref')),
            'LCC_PROJECT_EVENT_SCOPE_CURRENT_MODEL_CHANGED')
    else:
        need(current_ref == value['accepted_model_ref'] and
            (options['component_bindings']==value['component_bindings'] or not value['component_bindings']
                and all(value[key] is None for key in WALL_FIELDS)),'LCC_PROJECT_EVENT_SCOPE_CURRENT_MODEL_CHANGED')
    choices=value.get('correlated_service_scopes',[])
    if (choices and type(saved) is dict and choices == saved.get('correlated_service_scopes')
            and all(saved['accepted_model_ref']['scope'].get(key) == current_ref['scope'].get(key)
                for key in ('project_id','assessment_session_id','native_document_unique_id','catalogue_ref'))):
        # The saved exact targets are still checked at each service's consumption.
        # A wall-only rebind supplies no new correlated service choice.
        return
    candidates = {digest(row['choice']) for row in options.get('correlated_service_options',[])}
    need(all(digest(choice) in candidates for choice in choices),
        'LCC_PROJECT_CORRELATED_SERVICE_CURRENT_SCOPE_CHANGED')


def _event_operands(observation):
    """A document save elsewhere does not alter this component's adopted extents."""
    value=deepcopy(observation)
    value.pop('observed_at_utc',None)
    for phase in ('state_before','state_after'):
        state=value.get(phase,{}).get('state',{})
        state.pop('document_number_of_saves',None)
        state.pop('document_version_guid',None)
    return value


def _unchanged_adopted_component(owner,source_ref,current_ref,instance,observation):
    from .model_acceptance import read_model,native_operands
    from mas_installed_product.backend.reviewed_material_store import AcceptedModelSnapshotRetired,_model_reuse_operands
    if any(source_ref['scope'].get(key)!=current_ref['scope'].get(key) for key in
            ('project_id','assessment_session_id','native_document_unique_id','catalogue_ref')):return False
    current=next((row for row in read_model(owner,current_ref)['objects'] if row['instance_id']==instance),None)
    if current is None or not current.get('native_observation'):return False
    try:
        original=next((row for row in read_model(owner,source_ref)['objects'] if row['instance_id']==instance),None)
    except AcceptedModelSnapshotRetired:
        witness=owner.entry.namespace.retired_model_lifecycle_witness(source_ref,instance)
        return bool(witness and witness['object_operands_sha256']==_model_reuse_operands(current)
            and native_operands(current['native_observation'])==native_operands(observation)
            and witness['event_operands_sha256']==digest(_event_operands(observation)))
    if original is None:return False
    if any(original.get(key)!=current.get(key) for key in
            ('component_id','identity_binding','material_bindings','geometry')):return False
    old_observation=original.get('native_observation');current_observation=current.get('native_observation')
    if not old_observation or not current_observation:return False
    # Current acceptance remains exact. Only historical save metadata is excluded
    # when checking whether the originally adopted physical scope is unchanged.
    return (native_operands(current_observation)==native_operands(observation)
        and _event_operands(old_observation)==_event_operands(observation))


def scoped_wall_observation(owner, prepared):
    capture = prepared['capture']
    generic = capture['observation']
    native = capture.get('assessment_native_inputs') or {}
    extent = ((prepared.get('project_context') or {}).get('context') or {}).get('lifecycle_event_scope') or {}
    scope = prepared['scope']
    if (generic.get('schema_version') != 'mas-native-component-observation/1.0'
            or scope.get('component_category') != 'external_wall'
            or not any(row['instance_id'] == scope['component_instance_id'] for row in extent.get('component_bindings', []))):
        return generic
    from .model_acceptance import read_model
    ref = prepared.get('accepted_model_ref')
    locator = native.get('native_observation_ref') or {}
    if (not ref or capture.get('accepted_model_ref') != ref or native.get('accepted_model_ref') != ref
            or locator.get('accepted_model_ref') != ref or (owner.model_descriptor() or {}).get('accepted_model_ref') != ref
            or any(scope.get(key) != ref['scope'].get(key) for key in
                   ('native_document_unique_id', 'project_id', 'assessment_session_id', 'catalogue_ref'))):
        return generic
    parts = locator.get('json_pointer', '').split('/')
    if (len(parts) != 4 or parts[:2] != ['', 'objects'] or parts[3] != 'optimization_native_observation'
            or not parts[2].isascii() or not parts[2].isdecimal()
            or locator.get('sha256') != native.get('native_observation_sha256') or digest(generic) != locator['sha256']):
        return generic
    objects = read_model(owner, ref)['objects']
    index = int(parts[2])
    if index >= len(objects):
        return generic
    obj = objects[index]
    detailed = obj.get('native_observation') or {}
    identity = obj.get('identity_binding') or {}
    wall = detailed.get('wall') or {}
    element = generic.get('element') or {}
    if (obj.get('component_id') != 'external_wall' or obj.get(parts[3]) != generic
            or not element.get('version_guid') or not scope.get('native_document_unique_id')
            or not (obj.get('instance_id') == element.get('unique_id') == wall.get('unique_id')
                    == identity.get('element_unique_id') == scope['component_instance_id'])
            or not (element['version_guid'] == wall.get('version_guid') == identity.get('version_id'))
            or not (scope['native_document_unique_id'] == identity.get('document_id')
                    == (detailed.get('document') or {}).get('unique_id'))):
        return generic
    return detailed


def bind_to_prepared(owner,prepared):
    if not (prepared.get('project_context', {}).get('context') or {}).get('lifecycle_event_scope'):
        return None
    return _bind_wall_scope(owner, prepared, scoped_wall_observation(owner, prepared))


def _bind_wall_scope(owner,prepared,observation):
    value=validate((prepared.get('project_context',{}).get('context') or {}).get('lifecycle_event_scope'))
    if value is None:return None
    ref=value['accepted_model_ref'];scope=prepared['scope']
    descriptor=owner.model_descriptor() or {}
    current_ref=descriptor.get('accepted_model_ref')
    if current_ref is None or any(scope.get(k)!=ref['scope'].get(k) for k in
        ('project_id','assessment_session_id','native_document_unique_id')):return None
    binding=next((r for r in value['component_bindings'] if r['instance_id']==scope['component_instance_id']),None)
    if binding is None:return None
    state=observation.get('state_after') or observation
    wall=state.get('wall') or observation.get('wall') or {};doc=state.get('document') or observation.get('document') or {}
    if (doc.get('unique_id')!=ref['scope']['native_document_unique_id'] or wall.get('unique_id')!=binding['instance_id']):return None
    rebound=None
    if wall.get('version_guid')!=binding['version_id'] or current_ref!=ref:
        from .model_acceptance import read_model,native_operands
        from mas_installed_product.backend.reviewed_material_store import AcceptedModelSnapshotRetired
        if any(ref['scope'].get(key)!=current_ref['scope'].get(key) for key in
                ('project_id','assessment_session_id','native_document_unique_id','catalogue_ref')):return None
        try:
            original=next((row for row in read_model(owner,ref)['objects'] if row['instance_id']==binding['instance_id']),None)
        except AcceptedModelSnapshotRetired:
            witness=owner.entry.namespace.retired_model_lifecycle_witness(ref,binding['instance_id'])
            if witness is None or witness['component_binding']!=binding:return None
        else:
            if original is None or original.get('component_id')!='external_wall' or original.get('identity_binding',{}).get('version_id')!=binding['version_id']:return None
        rows=[row for row in read_model(owner,current_ref)['objects'] if row['instance_id']==binding['instance_id']]
        if len(rows)!=1:return None
        obj=rows[0];identity=obj.get('identity_binding') or {}
        if (obj.get('component_id')!='external_wall' or identity.get('document_id')!=doc.get('unique_id')
                or identity.get('version_id')!=wall.get('version_guid') or not obj.get('native_observation')
                or native_operands(obj['native_observation'])!=native_operands(observation)):return None
        # Whole-surface project declarations follow the same explicit instance.
        # Current material/Use, quantities and service applicability are checked downstream.
        rebound={'source_accepted_model_ref':deepcopy(ref),'accepted_model_ref':deepcopy(current_ref),
                 'current_component_binding':{'instance_id':binding['instance_id'],'version_id':wall['version_guid']},
                 'binding_basis':'explicit_run_current_instance_extent'}
    revision=prepared['project_context'].get('revision_id')
    need(type(revision) is str and revision.startswith('project-context:sha256:') and len(revision.rsplit(':',1)[1])==64,
        'LCC_PROJECT_EVENT_SCOPE_SAVED_REVISION_REQUIRED')
    result={**value,'declaration_ref':{'record_id':revision,'sha256':revision.rsplit(':',1)[1]}}
    if rebound:
        result['current_snapshot_binding']=rebound
        if result['terminal_extent'] == TERMINAL_WDVS:
            result['terminal_extent'] = None
        result['accepted_model_ref']=deepcopy(current_ref)
        result['component_bindings']=[deepcopy(rebound['current_component_binding'])]
    return result

def _area_witness(primary,other):
    """Original native identities stay exact; project agreement is approximate."""
    from eco_functional_quantities import _validate_native_quantity
    for row in (primary,other):_validate_native_quantity(row,'m2')
    need(primary.get('native_unit_basis')==other.get('native_unit_basis')=='Revit_internal_area'
        and primary['si']['destination_type_id']==other['si']['destination_type_id']
        and primary['si']['one_internal_unit_in_si']==other['si']['one_internal_unit_in_si'],
        'LCC_PROJECT_AREA_NATIVE_CONVERSION_LINEAGE_CHANGED')
    need(primary['native_value']>0 and other['native_value']>0 and primary['si']['value']>0 and other['si']['value']>0,
        'LCC_PROJECT_AREA_POSITIVE_MEASURE_REQUIRED')
    need(compare_numeric_group([primary['native_lexeme'],other['native_lexeme']],relative_limit='0.001')['within_limit']
        and compare_numeric_group([primary['si']['lexeme'],other['si']['lexeme']],relative_limit='0.001')['within_limit'],
        'LCC_PROJECT_AREA_SUBSTANTIVE_DIFFERENCE')

def project_area(task,tokens,service):
    """One explicit research estimate, never a source-declared layer primary."""
    declaration=task.get('project_event_scope')
    if not declaration or declaration.get('WDVS_billing_area')!=AREA:return None
    rule=service.get('companion_rule')
    uploaded=service.get('uploaded_removal_projection')
    supported = (uploaded and uploaded['quantity_basis'] == 'single_shared_native_area' and
                 service['price_fact']['quantity_unit'] == 'm2' or rule and
                 rule['measurement']['native_unit'] == 'm2' and
                 rule['scope_classification']['pricing_grain'] == 'complete_system')
    if (set(tokens)!={EXT,INS} or not supported or
        'explicit_project_approximation' not in service['service_use']['allowed_quantity_bases']):return None
    face=task.get('native_exterior_area')
    if not face or face.get('api_origin')!='current exterior Face.Area':return None
    observations=task.get('native_area_observations',{})
    if any(token not in observations for token in tokens):return None
    # The declared billing primary is the bound exterior-finish material area.
    # Face.Area is an independent applicability witness, never its substitute.
    primary=observations[EXT]
    try:
        _area_witness(primary,face)
        for token in tokens:
            need(observations[token].get('api_origin')=='Element.GetMaterialArea(actual non-paint materialId,false)',
                'LCC_PROJECT_AREA_NATIVE_API_LINEAGE_CHANGED')
            _area_witness(primary,observations[token])
        group=[face,*[observations[token] for token in sorted(tokens)]]
        agreement={'native':compare_numeric_group([row['native_lexeme'] for row in group],relative_limit='0.001'),
            'SI':compare_numeric_group([row['si']['lexeme'] for row in group],relative_limit='0.001')}
        need(all(row['within_limit'] for row in agreement.values()),'LCC_PROJECT_AREA_SUBSTANTIVE_DIFFERENCE')
    except (ValueError,KeyError,TypeError,OverflowError):return None
    refs=[task['frozen_input_ref'],declaration['declaration_ref']]
    return {'value':primary['si']['lexeme'],'unit':'m2','source_refs':deepcopy(refs),
        'quantity_basis':'explicit_project_approximation','project_area_proof':{
            'schema_version':'mas-project-native-area-witness/1.0','accepted_model_ref':deepcopy(declaration['accepted_model_ref']),
            'component_instance_id':task['freeze_ref']['component_instance_id'],'input_snapshot_id':task['input_snapshot_id'],
            'covered_member_ids':sorted(tokens),'primary_basis':AREA,'primary_slot_id':EXT,
            'primary_observation':deepcopy(primary),'exterior_face_witness':deepcopy(face),
            'counterpart_observations':{token:deepcopy(observations[token]) for token in sorted(tokens)},
            'comparison':'project_symmetric_relative_spread_max_denominator',
            'agreement_status':'equivalent_within_tolerance','agreement':agreement,'value_status':'project_estimate',
            'source_opening_deduction_convention':'not_declared','source_native_billing_claimed':False}}

def terminal_scope_covers(extent, tokens, batches):
    return extent == TERMINAL or (extent == TERMINAL_WDVS and set(tokens) == {EXT, INS}
                                  and bool(batches.get(EXT) and batches.get(INS)))


def project_fields(task,tokens,event_kind,batches):
    """A declaration supplies scope; the original schedule supplies every batch."""
    declaration=task.get('project_event_scope')
    if not declaration:return {}
    terminal=event_kind=='terminal' and terminal_scope_covers(declaration.get('terminal_extent'),tokens,batches)
    replacement=(event_kind=='replacement' and declaration.get('exterior_replacement_extent')==REPLACEMENT
        and set(tokens)=={EXT} and batches.get(EXT) and not batches.get(INS))
    if not terminal and not replacement:return {}
    refs=[task['frozen_input_ref'],declaration['declaration_ref']]
    fields={'full_plaster_scope_removed':{'state':'known','value':True,'unit':None,'object_tokens':list(tokens),
        'source_refs':deepcopy(refs),'evidence_basis':'explicit_project_declaration'}}
    area=task.get('native_exterior_area')
    # Full continuous surface is declared explicitly; a large area alone never creates a patch.
    if replacement and area:
        try:_area_witness(area,task['native_area_observations'][EXT])
        except (ValueError,KeyError,TypeError,OverflowError):return fields
        fields['each_affected_patch_area_m2']={'state':'known','unit':'m2','object_tokens':list(tokens),
            'source_refs':deepcopy(refs),'evidence_basis':'explicit_project_declaration','patches':[{
                'patch_id':'declared-continuous-exterior:'+digest({'scope':task['freeze_ref'],'declaration':declaration['declaration_ref']}),
                'value':area['si']['lexeme'],'unit':'m2','source_refs':deepcopy(refs)}]}
    return fields
