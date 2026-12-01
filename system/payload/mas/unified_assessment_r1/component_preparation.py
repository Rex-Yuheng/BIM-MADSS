"""Shared native quantity preparation; search retains its separate admission.

Actual quantities retain their observed grain. Candidate design estimates are
created only by the explicit optimization functions below.
"""
from copy import deepcopy
from decimal import Decimal
from math import isfinite
from .canonical_env_evaluator import canonical,digest,seal
from .canonical_preparation import need,number,source_ref

NATIVE_SCHEMA='mas-component-optimization-native-input/1.0'
CAPTURE_SCHEMA='mas-component-optimization-native-capture/1.0'
NATIVE_UNITS=('m3','m2','kg','t')


def accepted_native_inputs(owner,model_ref,obj):
    from .model_acceptance import read_model
    from .component_native_inputs import optimization_native_inputs
    model=read_model(owner,model_ref)
    need(sum(row==obj for row in model['objects'])==1,'EXACT_ACCEPTED_COMPONENT_OBJECT_REQUIRED')
    native=optimization_native_inputs(model,obj,owner.catalogue)
    need(native['accepted_model_ref']==model_ref,'COMPONENT_NATIVE_ACCEPTED_MODEL_REF_CHANGED')
    return model,native


def capture_packet(model,obj,native):
    need(native.get('schema_version')==NATIVE_SCHEMA and native['component_instance_id']==obj['instance_id']
        and native['component_category']==obj['component_id'],'EXACT_COMPONENT_NATIVE_INPUT_REQUIRED')
    observation_key=native['native_observation_ref']['json_pointer'].rsplit('/',1)[1]
    need(observation_key in ('native_observation','optimization_native_observation'),'EXACT_COMPONENT_NATIVE_OBSERVATION_POINTER_REQUIRED')
    observation=deepcopy(obj[observation_key])
    need(digest(observation)==native['native_observation_sha256'],'COMPONENT_ACCEPTED_NATIVE_HASH_CHANGED')
    identity={'accepted_model_ref':native['accepted_model_ref'],'component_instance_id':obj['instance_id'],
        'component_category':obj['component_id'],'native_observation_ref':native['native_observation_ref']}
    return {'schema_version':CAPTURE_SCHEMA,'status':'OBSERVED_NOT_ADMITTED',
        'assessment_scope':{key:deepcopy(model['scope'][key]) for key in
            ('project_id','assessment_session_id','catalogue_ref','native_document_unique_id')},
        'catalogue_ref':deepcopy(model['scope']['catalogue_ref']),'component_category':obj['component_id'],
        'component_instance_id':obj['instance_id'],'accepted_model_ref':deepcopy(native['accepted_model_ref']),
        'snapshot_identity':{'snapshot_id':'component-optimization-native-sha256:'+digest(identity),
            'native_observation_sha256':native['native_observation_sha256'],'full_model_snapshot':False},
        'observation':observation,'optimization_native_inputs':deepcopy(native)}


def capture_scope(packet,selected,catalogue,native):
    from .catalogue.canonical_capture import required_slots
    need(packet.get('schema_version')==CAPTURE_SCHEMA and packet.get('status')=='OBSERVED_NOT_ADMITTED'
        and native.get('schema_version')==NATIVE_SCHEMA and packet['optimization_native_inputs']==native,
        'COMPONENT_OPTIMIZATION_NATIVE_CAPTURE_REQUIRED')
    submitted=packet['assessment_scope'];category=packet['component_category']
    need(packet['catalogue_ref']==catalogue['selected_ref']==submitted['catalogue_ref'],
        'COMPONENT_NATIVE_SELECTED_CATALOGUE_CHANGED')
    need(all(submitted[key]==selected[key] for key in ('project_id','assessment_session_id')),
        'COMPONENT_NATIVE_SELECTED_PROJECT_SESSION_CHANGED')
    need(native['status']=='available','COMPONENT_NATIVE_INPUT_GAPS:'+canonical(native.get('input_gaps',[])).decode())
    need(native['accepted_model_ref']==packet['accepted_model_ref']
        and native['native_observation_sha256']==digest(packet['observation'])
        and native['component_instance_id']==packet['component_instance_id']
        and native['component_category']==category,'COMPONENT_NATIVE_IDENTITY_OR_BYTES_CHANGED')
    slots=native['slots']
    expected=required_slots(catalogue,category,not_applicable=native.get('not_applicable_slot_ids', ()))
    need(len(slots)==len(expected) and {row['canonical_slot_id'] for row in slots}==set(expected),
        'COMPONENT_NATIVE_EXACT_CATALOGUE_SLOT_INVENTORY_REQUIRED')
    return {'schema_version':'mas-canonical-assessment-scope/1.0',
        'project_id':submitted['project_id'],'assessment_session_id':submitted['assessment_session_id'],
        'catalogue_ref':deepcopy(catalogue['selected_ref']),
        'snapshot_id':packet['snapshot_identity']['snapshot_id'],
        'native_document_unique_id':submitted['native_document_unique_id'],
        'component_instance_id':packet['component_instance_id'],'component_category':category}


def native_slot(native,binding):
    rows=[row for row in native['slots'] if row['canonical_slot_id']==binding['canonical_slot_id']
        and row['material']==binding['material'] and row['native_layer_index']==binding['native_layer_index']]
    need(len(rows)==1,'COMPONENT_EXACT_NATIVE_SLOT_OCCURRENCE_REQUIRED')
    return rows[0]


def fixed_native_thickness(parent, slot):
    thickness=native_slot(parent['capture']['optimization_native_inputs'],slot['binding'])['thickness_si']
    need(thickness['status']=='available' and thickness['unit']=='m' and number(thickness['lexeme'])>=0,
         'OPTIMIZATION_FIXED_SLOT_NATIVE_THICKNESS_REQUIRED')
    return {key:thickness[key] for key in ('lexeme','unit')}


def native_quantity(native,binding):
    row=native_slot(native,binding);value=row['native_quantity']
    need(value.get('material')==binding['material']
        and value.get('grain') in ('wall_material_aggregate','element_material_aggregate','window_glazing_single_pane_declared_native_parameter',
            'window_glazing_assembly_declared_native_parameter'),
        'COMPONENT_NATIVE_QUANTITY_GRAIN_OR_MATERIAL_CHANGED')
    quantity=deepcopy(value)
    mass=quantity.get('mass') or {}
    if mass.get('status')=='available':
        origin=mass.get('origin') or {}
        record={k:binding['imported_record_ref'][k] for k in ('permanent_id','record_version')}
        if (not origin.get('declaration_sha256') or origin.get('material_record_ref')!=record
                or mass.get('use_id')!=(binding.get('qualified_Use_ref') or {}).get('use_id')):
            quantity['mass']={**mass,'status':'unavailable',
                'reason':'ACCEPTED_PRODUCT_MASS_INPUT_BINDING_REQUIRED'}
    return quantity


def component_context(context,native):
    value={key:deepcopy(item) for key,item in context.items() if key!='context_sha256'}
    grains={row['native_quantity']['grain'] for row in native['slots']}
    if not grains and native.get('schema_version')=='mas-component-assessment-native-input/1.0':
        grains={'element_material_aggregate'}
    need(len(grains)==1,'COMPONENT_NATIVE_MIXED_QUANTITY_GRAINS_UNSUPPORTED')
    value['assessment_grain']={'wall_material_aggregate':'per_instance_wall_material_aggregate',
        'element_material_aggregate':'per_instance_element_material_aggregate',
        'window_glazing_single_pane_declared_native_parameter':'per_instance_window_glazing_declared_native_parameter',
        'window_glazing_assembly_declared_native_parameter':'per_instance_window_glazing_assembly_declared_native_parameter'}[next(iter(grains))]
    value['quantity_method']='declared_flow_count_times_factor'
    value['component_native_input_sha256']=digest(native)
    return seal(value,'context_sha256')


def native_factors(profile,binding,context,*,projected=None):
    from .canonical_source_env import native_environment_projection
    from .canonical_preparation import _factor
    if projected is None:
        projected=native_environment_projection(profile.get('bounded_ENV') or {},native_reference_units=NATIVE_UNITS)
    rows=projected.get('factors',{})
    for row in rows.values():
        if row.get('source_quantity_scope')=='window_glazing' and binding.get('canonical_slot_id')!='window_glazing':
            row.update(status='unavailable',reason='SOURCE_GLAZING_AREA_REQUIRES_WINDOW_GLAZING_SLOT')
    available=[row for row in rows.values() if row.get('status')=='available']
    if not available and (profile.get('bounded_ENV') or {}).get('reviewed_environment_fields'):
        # Preserve previously qualified native-volume profile representations.
        original={module:_factor(profile,module,binding,context) for module in ('A1-A3','C3','C4','D')}
        if any(row.get('status')=='available' for row in original.values()):
            return {module:({**row,'original_raw_unit':row['raw_unit'],'raw_unit':'kgCO2eq/declared_reference_flow'}
                if row.get('status')=='available' else row) for module,row in original.items()}, {'value':1,'unit':'m3'}
    flows={(tuple(row.get('source_native_units',[])),tuple(row.get('source_reference_amounts',[])))
        for row in available}
    if len(flows)>1:
        return {module:{'status':'unavailable','value':None,'reason':'COMPONENT_ENV_MODULE_NATIVE_REFERENCE_FLOWS_CONFLICT'}
            for module in ('A1-A3','C3','C4','D')},None
    flow=None
    if flows:
        units,amounts=next(iter(flows));need(len(units)==len(amounts)==1,'COMPONENT_ENV_EXACT_NATIVE_REFERENCE_FLOW_REQUIRED')
        flow={'value':float(number(amounts[0])),'unit':units[0]}
    factors={}
    for module in ('A1-A3','C3','C4','D'):
        row=rows.get(module) or {'status':'unavailable','reason':projected.get('reason','SOURCE_NATIVE_MODULE_NOT_AVAILABLE')}
        if row.get('status')!='available':
            factors[module]={'status':row.get('status','unavailable'),'value':None,
                'reason':row.get('reason','SOURCE_NATIVE_MODULE_NOT_AVAILABLE'),
                **({'fixed_recipe':deepcopy(row['fixed_recipe']), 'source_native_projection':deepcopy(row)}
                   if 'fixed_recipe' in row else {})}
            continue
        factors[module]={'status':'available','value':float(number(row['value_lexeme'])),
            'source_ref':source_ref(binding),'source_module':module,'indicator':'GWP-total','unit':'kgCO2eq',
            'raw_unit':'kgCO2eq/declared_reference_flow','declared_reference_flow':deepcopy(flow),
            **({'method_id':context['method_id'],'scenario_id':context['scenario_id']} if context is not None else {}),
            'source_native_reference_units':deepcopy(row['source_native_units']),
            'source_reference_amounts':deepcopy(row['source_reference_amounts']),
            'source_field_pointers':deepcopy(row['source_pointers']),
            'source_method_records':deepcopy(row['source_method_records']),
            **{key:deepcopy(row[key]) for key in ('source_scenario','project_selection_ref') if key in row},
            **({'source_value_lexeme':row['value_lexeme'], 'source_dataset':{key:projected[key] for key in
                ('dataset_uuid','dataset_version')}, 'qualified_Use_ref':deepcopy(binding['qualified_Use_ref'])}
                if module=='D' and projected.get('dataset_uuid') and projected.get('dataset_version') else {}),
            **({'fixed_recipe':deepcopy(row['fixed_recipe']), 'source_field':deepcopy(row),
                'source_datasets':deepcopy(row['fixed_recipe']['source_datasets'])} if 'fixed_recipe' in row else {})}
    return factors,flow


def published_early_estimate_match(source_use, thickness):
    """Use the selected publisher declaration and current native width, not a manual geometry token."""
    adopted = (source_use or {}).get('early_estimate_use')
    if adopted is None:
        return None
    if (adopted.get('schema_version') != 'mas-published-early-estimate-use/1.0'
            or adopted.get('applies_to') != ['environmental_reference_quantity','initial_installation_service']
            or not thickness or thickness.get('unit') != 'm'):
        return False
    from thickness_applicability import compare_source_thickness_bounds
    bounds = adopted['thickness_range']
    try:
        width = number(thickness['lexeme'])
        if not width.is_finite() or width <= 0:
            return False
        return compare_source_thickness_bounds(float(width), float(bounds['minimum_literal']),
                                               float(bounds['maximum_literal']))[0]
    except (KeyError, ValueError, ArithmeticError):
        return False


def package_product_mass(terminal, native, bound_slot, binding, *, reference_geometry=False, source_use=None):
    """Apply one source route to an exact native occurrence. Keep every operand and its origin."""
    rule = terminal['entry']['quantity_rule']
    rec = binding['imported_record_ref']
    record = {k: rec[k] for k in ('permanent_id','record_version')}
    use_id = binding['qualified_Use_ref']['use_id']
    captured = bound_slot['material_record_ref']
    def gap(reason):
        return {'status':'unavailable','reason':reason}
    glazing = (native.get('grain') in ('window_glazing_single_pane_declared_native_parameter',
              'window_glazing_assembly_declared_native_parameter') and
              (native.get('declaration_ref') or {}).get('material_record_ref') == record)
    if ((not reference_geometry and any(captured.get(k) != v for k,v in record.items()))
            or captured.get('canonical_slot_id') != binding['canonical_slot_id']
            or bound_slot['material'] != binding['material']
            or (not glazing and native.get('native_layer_indices') != [binding['native_layer_index']])):
        return gap('REFERENCE_QUANTITY_REQUIRES_EXACT_PRODUCT_LAYER')
    # Reference alternatives use their own published conversion, never the installed product's mass.
    original = {} if reference_geometry else native.get('mass') or {}
    published = published_early_estimate_match(source_use, bound_slot.get('thickness_si'))
    if published is not None and ((source_use or {}).get('use_id') != use_id
            or (source_use or {}).get('source_profile_id') != binding['source_profile_id']):
        return gap('PUBLISHED_USE_BINDING_CHANGED')
    if published is False:
        return gap('ACTUAL_NATIVE_THICKNESS_OUTSIDE_PUBLISHED_USE_RANGE')
    proof = original.get('reference_quantity_evidence') or {}
    # Published applicability replaces only the supplemental declaration. An actual
    # mass still needs its original exact occurrence binding; otherwise use native volume.
    if published:
        proof = {}
    facts = proof.get('facts') or {}
    state = rule['physical_state']
    if proof and (proof.get('record') != record or proof.get('use_id') != use_id
            or proof.get('source_profile_id') != binding['source_profile_id']
            or proof.get('physical_state') != state or facts.get('source') != rule['source']):
        return gap('REFERENCE_QUANTITY_EVIDENCE_SCOPE_CHANGED')
    met = {'exact_product_use_and_quantity_origin'}
    if published:
        met.add('epd_use_applicability_evidence')
    for name, evidence in facts.get('conditions', {}).items():
        if (type(evidence) is dict and isinstance(evidence.get('source_ref'), str)
                and evidence['source_ref'].strip() and evidence.get('confirmed') is True):
            met.add(name)
    # Only the single captured product volume is eligible for the publisher's
    # dry screed estimate. Sheet folds and coating scope require separate evidence.
    if state == 'dry_product' and not glazing and (native.get('volume') or {}).get('status') == 'available':
        met.add('compatible_net_screed_volume_and_dry_product_state')
    if state == 'loose_aggregate' and not glazing and (native.get('volume') or {}).get('status') == 'available':
        met.add('compatible_net_loose_aggregate_volume')
    missing = set(rule['required_conditions']) - met
    # Reference bounds (owner rule 2026-11-24): every option that can be placed in the layer counts
    # when its quantity is computable with the dataset's own conversion; project evidence such as a
    # coating's substrate or coat count is required only for the installed product, not for bounds.
    if missing and not reference_geometry:
        return gap('REFERENCE_QUANTITY_CONDITIONS_REQUIRED:' + ','.join(sorted(missing)))
    units = rule['input_units']
    def operand(name):
        if name == 'accepted_project_product_mass':
            if (original.get('status') != 'available' or original.get('physical_state') != state
                    or original.get('use_id') != use_id or (original.get('origin') or {}).get('material_record_ref') != record
                    or (original.get('origin') or {}).get('kind') not in ('measured_product_mass','project_takeoff_product_mass')):
                return None
            row = original
        elif name in ('revit_net_product_volume','revit_net_treated_area'):
            row = native.get('volume' if name == 'revit_net_product_volume' else 'area') or {}
            if row.get('status') != 'available':
                return None
        else:
            row = facts.get('inputs', {}).get(name)
            if type(row) is not dict or not isinstance(row.get('source_ref'), str) or not row['source_ref'].strip():
                return None
        amount = row.get('si', row)
        if type(amount) is not dict:
            return None
        unit = amount.get('unit')
        lexeme = amount.get('lexeme', amount.get('value_lexeme'))
        if type(lexeme) is not str or len(lexeme) > 96:
            return None
        try:
            value = number(lexeme)
            if not value.is_finite() or value <= 0 or not isfinite(float(value)):
                return None
        except (ValueError, ArithmeticError, OverflowError):
            return None
        if name == 'accepted_project_product_mass' and unit == 't':
            value *= 1000
        elif unit != units[name]:
            return None
        if name == 'source_same_product_coat_count' and value != value.to_integral_value():
            return None
        return value, row
    for route in sorted(rule['routes'], key=lambda r: r['kind'] != 'direct_product_mass'):
        if reference_geometry and (not route['input_names'] or not set(route['input_names']) <= {'revit_net_product_volume', 'revit_net_treated_area'}):
            continue
        # Reference geometry: product volume is the model layer only for bulk states; a sheet's volume
        # was set to layer area x its registered thickness by the caller (owner rule 2026-11-24).
        if (reference_geometry and 'revit_net_product_volume' in route['input_names']
                and state not in ('dry_product', 'loose_aggregate') and 'sheet' not in str(state)):
            continue
        if not reference_geometry and not set(route['conditions']) <= met:
            continue
        inputs = {key: operand(key) for key in route['input_names']}
        if any(row is None for row in inputs.values()):
            continue
        value = Decimal(1)
        for amount, _ in inputs.values():
            value *= amount
        for coefficient in route['coefficients']:
            value *= Decimal(coefficient['value_literal'])
        if not value.is_finite() or not isfinite(float(value)):
            return gap('REFERENCE_QUANTITY_CONVERSION_OUT_OF_RANGE')
        return {'status':'available','si':{'lexeme':str(value),'unit':'kg'},'physical_state':state,'use_id':use_id,
                'quantity_class':route['result_mass_class'],'origin':{
                    'kind':route['kind'],'result_mass_class':route['result_mass_class'],'material_record_ref':record,
                    'source_profile_id':binding['source_profile_id'],'source':rule['source'],'package_ref':terminal['package_ref'],
                    'reviews_ref':terminal['reviews_ref'],'native_layer_index':binding['native_layer_index'],
                    'operands':{k:row for k,(_,row) in inputs.items()},'coefficients':route['coefficients'],
                    'conditions':sorted(set(rule['required_conditions']) | set(route['conditions'])),
                    'project_evidence':proof,
                    **({'published_use':{'declaration':deepcopy(source_use['early_estimate_use']),
                        'actual_thickness':deepcopy(bound_slot['thickness_si']),
                        'use_ref':deepcopy(binding['qualified_Use_ref'])}} if published else {}),
                    **({'reference_geometry':{'material_record_ref':deepcopy(captured),
                        'native_layer_index':binding['native_layer_index'],
                        'basis':'published_candidate_density_at_current_layer_net_volume',
                        'display_only':True}} if reference_geometry else {})}}
    return gap('REFERENCE_QUANTITY_ONE_COMPLETE_MASS_ROUTE_REQUIRED')


def native_reconciliation(native_quantity,flow,binding):
    if flow is None:
        return {'status':'unavailable','reason':'COMPONENT_ENV_NATIVE_REFERENCE_FLOW_UNAVAILABLE'},[
            'COMPONENT_ENV_NATIVE_REFERENCE_FLOW_UNAVAILABLE']
    unit=flow['unit'];need(unit in NATIVE_UNITS,'COMPONENT_ENV_NATIVE_REFERENCE_UNIT_UNSUPPORTED')
    raw=native_quantity.get({'m3':'volume','m2':'area','kg':'mass','t':'mass'}[unit]) or {}
    amount=raw.get('si',raw);lexeme=amount.get('lexeme',amount.get('value_lexeme'))
    evidence='native-quantity-sha256:'+digest(native_quantity)
    source_unit=amount.get('unit')
    compatible=source_unit==unit or (source_unit in ('kg','t') and unit in ('kg','t'))
    if raw.get('status') not in ('available','observed_zero_not_scientifically_usable') or not compatible or lexeme is None:
        reason=raw.get('reason') or 'COMPONENT_NATIVE_ENV_QUANTITY_UNAVAILABLE'
        return {'status':'unavailable','reason':reason,
            'declared_reference_flow':{**deepcopy(flow),'evidence_id':'source-factor-basis:'+binding['imported_record_ref']['sha256']}},[
            reason]
    value=number(lexeme);need(value>=0,'COMPONENT_NATIVE_ENV_QUANTITY_INVALID')
    source={'value':float(value),'unit':source_unit,'evidence_id':evidence}
    if unit in ('kg','t'):
        if not (isinstance(raw.get('origin'),dict) and raw['origin']
                and isinstance(raw.get('physical_state'),str) and raw['physical_state'].strip()):
            return {'status':'unavailable','reason':'COMPONENT_PRODUCT_MASS_ORIGIN_AND_STATE_REQUIRED'},[
                'COMPONENT_PRODUCT_MASS_ORIGIN_AND_STATE_REQUIRED']
        source.update(origin=deepcopy(raw['origin']),physical_state=raw['physical_state'])
    converted=deepcopy(source)
    route='identity'
    if source_unit!=unit:
        value=value*1000 if unit=='kg' else value/1000
        converted.update(value=float(value),unit=unit)
        route='mass_unit_conversion'
    return {'schema_version':'mas-quantity-reconciliation/1.0','source_quantity':source,
        'converted_quantity':converted,'conversion_route':route,'parameters':[],
        'declared_reference_flow':{**deepcopy(flow),'evidence_id':'source-factor-basis:'+binding['imported_record_ref']['sha256']},
        'declared_unit_count':float(value/number(flow['value']))},[]


def validate_parent(owner,current,prepared):
    need(prepared.get('execution_scope')=='component' and current['scope']==prepared['scope']
        and digest(prepared)==current['input_sha256'],'EXACT_COMPONENT_OPTIMIZATION_PARENT_REQUIRED')
    from .model_acceptance import read_model
    from .component_native_inputs import _native_inputs
    model_ref=prepared['accepted_model_ref']
    model=read_model(owner,model_ref)
    rows=[row for row in model['objects'] if row['instance_id']==prepared['scope']['component_instance_id']]
    need(len(rows)==1 and rows[0]['component_id']==prepared['scope']['component_category'],
        'COMPONENT_PARENT_CATEGORY_OR_INSTANCE_CHANGED')
    expected=_native_inputs(model,rows[0],owner.catalogue,verified_model_ref=model_ref)
    need(expected==prepared['capture']['optimization_native_inputs'],'COMPONENT_PARENT_NATIVE_INPUT_CHANGED')
    head=owner.entry.namespace.model_head(owner._session())
    need(head is not None and head['value']['accepted_model_ref']==prepared['accepted_model_ref'],
        'COMPONENT_OPTIMIZATION_ACCEPTED_MODEL_CHANGED')


def formal_component_area(parent,current):
    need(parent['scope']==current['scope'] and digest(parent)==current['input_sha256']
        and parent.get('execution_scope')=='component','COMPONENT_DESIGN_EXACT_PARENT_REQUIRED')
    native=parent['capture']['optimization_native_inputs'];raw=native['reference_area']
    need(raw['status']=='available' and raw['unit']=='m2' and number(raw['lexeme'])>0,
        'COMPONENT_DESIGN_FORMAL_REFERENCE_AREA_REQUIRED')
    return {'value_lexeme':raw['lexeme'],'unit':'m2','basis':'formal_component_reference_area',
        'snapshot_id':parent['scope']['snapshot_id'],'component_instance_id':parent['scope']['component_instance_id'],
        'native_observation_ref':deepcopy(native['native_observation_ref']),
        'native_area':deepcopy(raw),'native_state_sha256':native['native_observation_sha256']}


def freeze_parent(owner,command):
    from contextlib import nullcontext
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    from .model_acceptance import read_model,resolve_bindings
    from .component_native_inputs import optimization_native_inputs
    from .imported_candidate_ranges import bind_imported_candidate_pools
    from .catalogue.canonical_capture import required_slots,validate_selected_membership
    from .canonical_preparation import prepare_capture
    from .catalogue.coverage_carryforward import bind_current_C_coverage
    from .project_scenario import resolve_project_scenario
    from .optimization_thickness import limits
    owner._permission('analyze_assessment');ref=command['accepted_model_ref'];model=read_model(owner,ref)
    head=owner.entry.namespace.model_head(owner._session())
    need(head is not None and head['value']['accepted_model_ref']==ref,'COMPONENT_ACCEPTED_MODEL_CHANGED')
    rows=[row for row in model['objects'] if row['instance_id']==command['component_instance_id']]
    need(len(rows)==1 and rows[0]['component_id']==command['component_category'],'EXACT_ACCEPTED_COMPONENT_CATEGORY_INSTANCE_REQUIRED')
    obj=rows[0];native=optimization_native_inputs(model,obj,owner.catalogue)
    need(native['status']=='available','COMPONENT_NATIVE_INPUT_GAPS:'+canonical(native['input_gaps']).decode())
    packet=capture_packet(model,obj,native);authority=owner.service.pipeline_authority
    installed=getattr(authority,'_installed_runtime',None)
    with protected_admission_replay(),(installed.library_read_scope() if installed is not None else nullcontext()):
        resolved,gaps=resolve_bindings(owner,ref,packet,native_inputs=native)
        need(not gaps,'COMPONENT_EXACT_NATIVE_SLOT_BINDING_REQUIRED:'+canonical(gaps).decode())
        absent=native.get('not_applicable_slot_ids', ())
        required=required_slots(owner.catalogue,command['component_category'],not_applicable=absent)
        validate_selected_membership(resolved,owner.catalogue,command['component_category'])
        need(len(resolved)==len(required) and {row['canonical_slot_id'] for row in resolved}==set(required),
            'COMPONENT_EXACT_RESOLVED_SLOT_INVENTORY_REQUIRED')
        fixed=set(command.get('fixed_slot_ids',[]))
        need(fixed < set(required),'OPTIMIZATION_LEAVE_AN_INSTALLED_SUB_COMPONENT_VARIABLE')
        variable=[row for row in resolved if row['canonical_slot_id'] not in fixed]
        lookup=deepcopy(packet);lookup['observation']['slot_bindings']=deepcopy(variable)
        pools,pool_gaps=bind_imported_candidate_pools(owner,lookup)
        need(not pool_gaps and len(pools)==len(variable),'COMPONENT_EXACT_IMPORTED_POOLS_REQUIRED:'+canonical(pool_gaps).decode())
        _,adapter=owner._helpers();adopted=resolve_project_scenario(owner.service,owner.context_view,allow_unstored=True)
        from .project_source_choices import optimization_selection_context
        choice_reader,choice_projection=optimization_selection_context(
            owner,model,obj,packet,native,authority.policy['canonical_assessment_scope'])
        parent=prepare_capture(packet=packet,selected_scope=authority.policy['canonical_assessment_scope'],
            catalogue=owner.catalogue,provider=owner._provider(),scenario=adopted['scenario'],context_view=owner.context_view,
            schedule_adapter=adapter,use_applicability=deepcopy(authority.policy.get('canonical_use_applicability',{})),
            candidate_pools=pools,coverage_binder=lambda binding,profile:bind_current_C_coverage(authority,binding,profile=profile),
            resolved_bindings=resolved,allow_incomplete=True,native_inputs=native,
            preparation_selection_reader=choice_reader,preparation_choice_projection=choice_projection)
        unresolved={row['slot_id']:row.get('ENV_reasons',[]) for row in parent['slots'] if row.get('source_state')=='unresolved'}
        need(not unresolved,'COMPONENT_SOURCE_PREPARATION_GAPS:'+canonical(unresolved).decode())
        if choice_projection is not None and choice_reader.has_candidate_mass_choices:
            _freeze_candidate_mass_choices(parent,native,choice_reader,choice_projection['original_scope'])
    from .component_optimization import scientific_scope
    from .agents.policy import SIX_POLICY
    parent.update(execution_scope='component',agent_policy=SIX_POLICY,accepted_model_ref=deepcopy(ref),lifecycle_cost_input=None,
        scientific_scope=scientific_scope(owner.catalogue,command['component_category'],not_applicable=absent))
    if fixed:
        parent['fixed_slot_ids']=list(command['fixed_slot_ids'])
    sha=digest(parent);current={'preparation_id':'component-optimization-parent:'+sha,'scope':parent['scope'],'input_sha256':sha}
    width={key:deepcopy(native['actual_total_thickness'][key]) for key in ('lexeme','unit')}
    bounds=limits(width,command['minimum_total_mm'],command['maximum_total_mm'])
    with owner.entry.mutex:
        owner._permission('analyze_assessment')
        validate_parent(owner,current,parent)
        owner._revalidate(parent)
        owner.entry.namespace.prepare(current['preparation_id'],current['scope'],sha,parent)
        need(owner.entry.namespace.preparation(current['preparation_id'],current['scope'],sha)==parent,'COMPONENT_PARENT_READBACK_CHANGED')
        owner.entry._same_original_store()
    return parent,current,width,bounds,formal_component_area(parent,current)


def _design_environment_quantity(flow, area, volume, binding, mass_input=None, *, native_conversion_residual=False):
    if not flow:return None
    if flow['unit']=='m3':return dict(volume)
    if flow['unit']=='m2':
        return {'lexeme':area['value_lexeme'],'value':float(number(area['value_lexeme'])),
            'unit':'m2','quantity_class':'candidate_design_estimate'}
    if flow['unit'] not in ('kg','t') or not mass_input:return None
    mass=mass_input['mass'];origin=mass.get('origin') or {};native=origin.get('native_volume') or {}
    amount=native.get('si',native);density=origin.get('nominal_density') or {};measured=mass.get('si') or {}
    # A project choice binds its quantity as well as its product; no density fallback.
    if (mass.get('status')!='available' or mass.get('quantity_kind')!='DESIGN_ESTIMATED_DRY_PRODUCT_MASS'
            or mass.get('actual_weighed_mass') is not False or mass.get('physical_state')!='dry_product'
            or mass.get('use_id')!=binding['qualified_Use_ref']['use_id']
            or origin.get('material_record_ref')!={k:binding['imported_record_ref'][k] for k in ('permanent_id','record_version')}
            or origin.get('formula')!='compatible_native_volume_times_selected_nominal_density'
            or not origin.get('source_refs') or not origin.get('selection_ref') or not origin.get('declaration_sha256')
            or not any(row.get('kind')=='design_dry_product_mass' and row.get('selection_ref')==origin['selection_ref']
                and row.get('declaration_sha256')==origin['declaration_sha256'] for row in mass_input['project_bindings'])
            or amount.get('unit')!='m3' or density.get('unit')!='kg/m3' or measured.get('unit')!='kg'):
        return None
    native_lexeme = amount.get('lexeme', amount.get('value_lexeme'))
    if native_lexeme is None:
        return None
    native_value, design_value = number(native_lexeme), number(volume['lexeme'])
    if native_value != design_value:
        # A real extent change cannot reuse the adopted mass. Only the
        # captured Revit conversion of the same layer can differ by noise.
        if (not native_conversion_residual or native.get('native_unit') != 'ft3'
                or not isinstance(native.get('native_value_lexeme'), str)
                or number(native['native_value_lexeme']) <= 0 or not isfinite(float(design_value))):
            return None
        from thickness_applicability import compare_binary64_conversion_bounds
        if not compare_binary64_conversion_bounds(float(native_value), float(design_value), float(design_value))[0]:
            return None
    value=number(measured['lexeme']);rho=number(density['lexeme'])
    need(value>=0 and rho>0 and value==native_value*rho,'CANDIDATE_SELECTED_MASS_FORMULA_CHANGED')
    if flow['unit']=='t':value/=Decimal(1000)
    return {'lexeme':str(value),'value':float(value),'unit':flow['unit'],
        'quantity_class':'candidate_design_estimate','physical_state':'dry_product','origin':deepcopy(origin)}


def _freeze_candidate_mass_choices(parent,native,reader,original_scope):
    from .preparation_bindings import candidate_mass_geometry,candidate_mass_target
    chosen={}
    for slot in parent['slots']:
        if slot['slot_id'] not in ('floor_screed','floor_screed_load_distribution'):continue
        for member in [slot,*slot.get('candidate_pool',{}).get('members',[])]:
            binding=member['binding']
            envelopes=reader.candidate_mass_selections(original_scope,binding,native)
            if not envelopes:continue
            geometry=candidate_mass_geometry(native,binding,member['dimension_comparison']['registered_source_thickness'])
            target=candidate_mass_target(original_scope,binding,geometry)
            matches=[row for row in envelopes if row['selection']['target']==target]
            need(len(matches)<=1,'CANDIDATE_MASS_EXACT_SAVED_SELECTION_AMBIGUOUS')
            if matches:
                chosen[digest(binding)]={'scope':deepcopy(original_scope),'geometry':geometry,'envelope':matches[0]}
    if chosen:parent['candidate_mass_choices']=chosen


def prepare_component_design_input(parent,*,parent_current,selections,method_ref,reference_area,provider,thickness_limits_mm):
    from .candidate_quantities import (component_design_method_ref,component_design_method_supported,
        component_design_method_supports_mass,component_design_method_supports_candidate_mass,_specification_width,_design_volume)
    from .canonical_preparation import pool_fields,prepare_candidate_design_slot
    from .preparation_bindings import candidate_design_mass,candidate_mass_geometry
    from .optimization_thickness import check_total
    from .optimization_batch import quantity_composition_sha256
    need(component_design_method_supported(method_ref),'COMPONENT_DESIGN_EXACT_METHOD_REQUIRED')
    area=formal_component_area(parent,parent_current)
    need(reference_area==area,'COMPONENT_DESIGN_FROZEN_FORMAL_AREA_CHANGED')
    need(type(selections) is list and len(selections)==len(parent['slots'])
        and len({row.get('slot_id') for row in selections})==len(selections),'COMPONENT_DESIGN_EXACT_SLOT_CHOICES_REQUIRED')
    selected={row['slot_id']:row for row in selections};slots=[];widths=[]
    for current in parent['slots']:
        choice=selected.get(current['slot_id'])
        need(type(choice) is dict and set(choice) in ({'slot_id','record_ref','source_profile_id','use_id'},
            {'slot_id','record_ref','source_profile_id','use_id','design_thickness'}),
            'COMPONENT_DESIGN_EXACT_FORMAL_SELECTION_REQUIRED')
        if current['slot_id'] in parent.get('fixed_slot_ids',()):
            binding=current['binding']
            need('design_thickness' not in choice and choice=={'slot_id':current['slot_id'],'record_ref':binding['imported_record_ref'],
                'source_profile_id':binding['source_profile_id'],'use_id':binding['qualified_Use_ref']['use_id']},
                'OPTIMIZATION_FIXED_SLOT_MATERIAL_CHANGED')
            widths.append(number(fixed_native_thickness(parent,current)['lexeme']))
            slots.append(deepcopy(current))
            continue
        matches={}
        for option in [current,*current.get('candidate_pool',{}).get('members',[])]:
            binding=option['binding']
            if (binding['imported_record_ref']==choice['record_ref'] and binding['source_profile_id']==choice['source_profile_id']
                    and binding['qualified_Use_ref']['use_id']==choice['use_id']):
                clean={k:v for k,v in option.items() if k not in ('candidate_pool','candidate_lifecycle')};matches[digest(clean)]=clean
        need(len(matches)==1,'COMPONENT_DESIGN_EXACT_ORIGINAL_OPTION_REQUIRED')
        slot=deepcopy(next(iter(matches.values())));binding=slot['binding']
        need(all(binding[k]==current['binding'][k] for k in ('canonical_slot_id','current_slot_instance_id','native_layer_index','material')),
            'COMPONENT_DESIGN_NATIVE_SLOT_OCCURRENCE_CHANGED')
        design=choice.get('design_thickness')
        if design is not None:
            # Optimization thickness rule: a 5 mm step of the source range, or the current
            # material at its Revit-measured thickness.
            from .candidate_quantities import design_thickness_matches
            need(design_thickness_matches(slot['dimension_comparison']['registered_source_thickness'],design,
                fixed_native_thickness(parent,current)['lexeme']),'OPTIMIZATION_DESIGN_THICKNESS_OUTSIDE_SOURCE_RULE')
            thickness=number(design['value'])/Decimal(1000)
        else:
            thickness=_specification_width(slot)
        need(thickness is not None,'SINGLE_DISCRETE_QUALIFIED_SOURCE_THICKNESS_UNAVAILABLE')
        widths.append(thickness);t={'lexeme':str(thickness),'unit':'m'};volume=_design_volume(area,t)
        flow=slot['ENV_input']['quantity_reconciliation'].get('declared_reference_flow')
        # No ENV source flow is a local gap; a candidate estimate does not supply it.
        mass=slot.get('native_quantity',{}).get('mass')
        mass_input=({'mass':deepcopy(mass),'project_bindings':deepcopy(slot.get('project_preparation_bindings',[]))}
            if component_design_method_supports_mass(method_ref) and flow and flow.get('unit') in ('kg','t') and mass else None)
        candidate_mass_enabled=component_design_method_supports_candidate_mass(method_ref)
        env_quantity=_design_environment_quantity(flow,area,volume,binding,mass_input,
            native_conversion_residual=method_ref==component_design_method_ref() or candidate_mass_enabled)
        profile,_,_=pool_fields(provider,binding)
        adopted=(parent.get('candidate_mass_choices') or {}).get(digest(binding)) if candidate_mass_enabled else None
        candidate_mass=None
        if env_quantity is None and adopted:
            try:
                native=parent['capture']['optimization_native_inputs']
                geometry=candidate_mass_geometry(native,binding,slot['dimension_comparison']['registered_source_thickness'])
                need(adopted['scope']==parent['project_choice_projection']['original_scope']
                     and geometry==adopted['geometry'] and geometry['volume']==volume,
                     'CANDIDATE_MASS_FROZEN_NATIVE_DESIGN_ORIGIN_CHANGED')
                need(adopted['envelope']['declaration']['environment_sha256']==digest(profile.get('bounded_ENV') or {}),
                     'CANDIDATE_MASS_ENV_CONTENT_CHANGED')
                env_quantity=candidate_design_mass(binding=binding,flow=flow,**adopted)
                candidate_mass=adopted
            except (ValueError,KeyError,TypeError) as error:
                slot['ENV_reasons'].append('CANDIDATE_MASS_LOCAL_GAP:'+str(error))
        proof={'schema_version':'mas-candidate-design-quantity/1.0','execution_scope':'component',
            'method_ref':method_ref,'quantity_class':'candidate_design_estimate','frozen_capture_sha256':digest(parent['capture']),
            'scope':deepcopy(parent['scope']),'reference_area':deepcopy(area),'selected_binding':deepcopy(binding),
            'registered_source_thickness':deepcopy(slot['dimension_comparison']['registered_source_thickness']),
            'thickness_si':t,'original_native_quantity_sha256':digest(current['native_quantity']),
            'volume':volume,'ENV_quantity':env_quantity,'ENV_context_sha256':parent['ENV_context']['context_sha256'],'Revit_observed':False,
            **({'design_thickness':deepcopy(design)} if design is not None else {}),
            **({'candidate_mass_choice':deepcopy(candidate_mass)} if candidate_mass is not None else
                {'selected_mass_input':mass_input} if env_quantity is not None and mass_input else {})}
        slots.append(prepare_candidate_design_slot(slot,profile=profile,proof=proof))
    width=parent['capture']['optimization_native_inputs']['actual_total_thickness']
    need(thickness_limits_mm is not None and check_total(sum(widths,Decimal(0)),width,
        thickness_limits_mm['minimum'],thickness_limits_mm['maximum'])['within_total_thickness_bounds'],
        'COMPONENT_DESIGN_TOTAL_OUTSIDE_FROZEN_INTERVAL')
    model={'route':'qualified_design_quantity','quantity_class':'candidate_design_estimate','qualification_ref':method_ref,
        'parent_current':deepcopy(parent_current),'reference_area':deepcopy(area),'selections':deepcopy(selections),
        'quantity_composition_sha256':quantity_composition_sha256(slots),'thickness_limits_mm':deepcopy(thickness_limits_mm)}
    for slot in slots:slot['quantity_model_binding']=deepcopy(model)
    return {**deepcopy(parent),'slots':slots,'candidate_quantity_model':model,'lifecycle_cost_input':None}


def validate_component_design_object(context,obj):
    from .candidate_quantities import (component_design_method_ref,component_design_method_supported,
        component_design_method_supports_mass,component_design_method_supports_candidate_mass,_design_volume,_specification_width)
    proof=obj['candidate_design_quantity'];scope=proof['scope'];area=proof['reference_area'];binding=proof['selected_binding']
    need(proof.get('schema_version')=='mas-candidate-design-quantity/1.0' and proof.get('execution_scope')=='component'
        and component_design_method_supported(proof['method_ref']) and proof['quantity_class']=='candidate_design_estimate'
        and proof['Revit_observed'] is False and proof['ENV_context_sha256']==context['context_sha256']
        and context['study_period_years']==50 and scope['component_instance_id']==obj['element_id']
        and scope['native_document_unique_id']==obj['document_id'] and area['snapshot_id']==scope['snapshot_id']
        and area['component_instance_id']==obj['element_id'] and area['basis']=='formal_component_reference_area'
        and binding['current_slot_instance_id']==obj['object_id'] and binding['canonical_slot_id']==obj['slot_id']
        and binding['material']['unique_id']==obj['material_id'],'COMPONENT_DESIGN_QUANTITY_SCOPE_CHANGED')
    if 'design_thickness' in proof:
        from .candidate_quantities import design_thickness_matches
        design=proof['design_thickness']
        rule=(design.get('design_basis')=='baseline_native'
              or design_thickness_matches(proof['registered_source_thickness'],design))
        need(proof['volume']==_design_volume(area,proof['thickness_si']) and rule
            and number(design['value'])/Decimal(1000)==number(proof['thickness_si']['lexeme']),
            'COMPONENT_DESIGN_QUANTITY_FORMULA_OR_SPECIFICATION_CHANGED')
    else:
        need(proof['volume']==_design_volume(area,proof['thickness_si']) and
            _specification_width({'dimension_comparison':{'registered_source_thickness':proof['registered_source_thickness']}})
            ==number(proof['thickness_si']['lexeme']),'COMPONENT_DESIGN_QUANTITY_FORMULA_OR_SPECIFICATION_CHANGED')
    flow=obj['quantity_reconciliation']['declared_reference_flow'];quantity=proof['ENV_quantity']
    need(flow['unit'] in ('m3','m2') or component_design_method_supports_mass(proof['method_ref']),
        'COMPONENT_DESIGN_LEGACY_METHOD_CANNOT_GAIN_MASS_SCOPE')
    candidate_mass_enabled=component_design_method_supports_candidate_mass(proof['method_ref'])
    if 'candidate_mass_choice' in proof:
        from .preparation_bindings import candidate_design_mass
        adoption=proof['candidate_mass_choice'];geometry=adoption['geometry']
        need(candidate_mass_enabled and 'selected_mass_input' not in proof
             and {k:v for k,v in adoption['scope'].items() if k!='snapshot_id'}=={k:v for k,v in scope.items() if k!='snapshot_id'}
             and geometry['reference_area']==area['native_area']
             and geometry['native_observation_ref']==area['native_observation_ref']
             and geometry['registered_source_thickness']==proof['registered_source_thickness']
             and geometry['thickness_si']==proof['thickness_si'] and geometry['volume']==proof['volume'],
             'CANDIDATE_MASS_FROZEN_NATIVE_DESIGN_ORIGIN_CHANGED')
        expected=candidate_design_mass(binding=binding,flow=flow,**adoption)
    else:
        expected=_design_environment_quantity(flow,area,proof['volume'],binding,proof.get('selected_mass_input'),
            native_conversion_residual=proof['method_ref']==component_design_method_ref() or candidate_mass_enabled)
    need(quantity is not None and quantity==expected,'COMPONENT_DESIGN_EXACT_SOURCE_NATIVE_QUANTITY_REQUIRED')
    return proof


def component_applicability(binding,profile,use,selected,context,coverage_binder=None):
    """Exact indexed functional Use for this optional design-estimate method only.

    Source conditions remain declared assumptions/limits, not observed project
    suitability or a main-assessment native-quantity permission.
    """
    from .canonical_preparation import binding_applicability
    need(use.get('use_id')==binding['qualified_Use_ref']['use_id']
        and use.get('source_profile_id')==binding['source_profile_id']
        and use.get('canonical_slot_id')==binding['canonical_slot_id'],
        'COMPONENT_EXACT_VALIDATED_DECLARED_PROFILE_USE_REQUIRED')
    pointers=profile.get('qualified_facet_pointers')
    if selected or (profile.get('source_evidence') or {}).get('evidence_maturity')=='user_provided' or pointers is None:
        return binding_applicability(binding,profile,use,selected,context,coverage_binder)
    result={'qualified_Use_ref':deepcopy(binding['qualified_Use_ref']),
        'imported_record_ref':deepcopy(binding['imported_record_ref']),
        'ENV':bool(pointers.get('environment')),'ECO':bool(pointers.get('initial_cost')),
        'ENV_reason':'COMPONENT_EXACT_DECLARED_USE_ENV_FACET_NOT_COVERED',
        'ECO_reason':'COMPONENT_EXACT_DECLARED_USE_INITIAL_SERVICE_FACET_NOT_COVERED',
        'ECO_scope':'declared_initial_installation_only',
        'source_Use_scope':deepcopy(use.get('original_Use_identity_and_scope')),
        'applicability_basis':'optional_candidate_design_estimate_exact_indexed_functional_slot_Use',
        'source_conditions':'retained_declared_assumptions_and_limits_not_project_compliance',
        'main_assessment_native_permission_created':False}
    declared=(profile.get('bounded_ENV') or {}).get('C_coverage')
    if type(declared) is dict and declared.get('selected_C_modules')==['C3','C4'] and declared.get('process_relationship')=='distinct':
        result['C_coverage']={**deepcopy(declared),'source_selection_ref':source_ref(binding,pointers['environment'][0])}
    return result
