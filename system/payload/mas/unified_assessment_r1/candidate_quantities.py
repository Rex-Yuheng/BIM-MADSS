"""Frozen quantity planning; missing counterfactual geometry is never native volume."""
from copy import deepcopy
from decimal import Decimal
from thickness_applicability import COMPARISON_PROFILE
from .canonical_env_evaluator import digest
from .canonical_preparation import need,number

SCHEMA='mas-canonical-candidate-quantity-plan/1.0'
DESIGN_GAPS=['QUALIFIED_INVARIANT_LAYER_FOOTPRINT_AREA_UNAVAILABLE',
    'ORIGINAL_SCOPED_COUNTERFACTUAL_QUANTITY_METHOD_AND_OUTPUT_UNAVAILABLE',
    'DERIVED_QUANTITY_ENV_EVALUATOR_ACCEPTANCE_UNAVAILABLE']


def _specification_width(slot):
    source=slot['dimension_comparison'].get('registered_source_thickness')
    if source is None:return None
    if 'minimum_value_mm' in source or 'maximum_value_mm' in source:
        low,high=source.get('minimum_value_mm'),source.get('maximum_value_mm')
        if low is None or high is None or number(low)!=number(high):return None
        need(number(low)>0,'CANDIDATE_POSITIVE_QUALIFIED_SPECIFICATION_THICKNESS_REQUIRED')
        return number(low)/Decimal(1000)
    unit=source.get('unit')
    if unit is None:
        declared=str(source.get('original_display_format',''))
        if 'mm' in declared:unit='mm'
        elif '"m"' in declared:unit='m'
    if source.get('value') is None or unit not in ('m','mm'):return None
    value=number(source['value'])
    need(value>0,'CANDIDATE_POSITIVE_QUALIFIED_SPECIFICATION_THICKNESS_REQUIRED')
    return value if unit=='m' else value/Decimal(1000)


# Optimization thickness rules (owner decision 2026-11-23). Only the optimization uses them:
#  fixed  -> the registered value; range -> every multiple of 5 mm inside [min, max] is one option
#  (a range without a 5 mm multiple stays out); none -> not an optimization option. The current
#  material of a slot always remains selectable at its Revit-measured thickness ('baseline_native'),
#  so the existing design is in the search space and the original-thickness group is defined.
DESIGN_STEP_MM = Decimal(5)


def source_thickness_bounds_mm(spec):
    """(kind, low_mm, high_mm) of a registered source thickness; kind fixed/range/none."""
    if spec is None:
        return 'none', None, None
    if 'minimum_value_mm' in spec or 'maximum_value_mm' in spec:
        low, high = spec.get('minimum_value_mm'), spec.get('maximum_value_mm')
        if low is None or high is None:
            return 'none', None, None
        low, high = number(low), number(high)
        return ('fixed' if low == high else 'range'), low, high
    width = _specification_width({'dimension_comparison': {'registered_source_thickness': spec}})
    if width is None:
        return 'none', None, None
    return 'fixed', width * 1000, width * 1000


def range_design_steps_mm(low, high):
    from math import ceil, floor
    first = Decimal(ceil(low / DESIGN_STEP_MM)) * DESIGN_STEP_MM
    last = Decimal(floor(high / DESIGN_STEP_MM)) * DESIGN_STEP_MM
    steps, value = [], first
    while value <= last:
        if value > 0:
            steps.append(value)
        value += DESIGN_STEP_MM
    return steps


def derived_design_thickness(mm, basis, source):
    text = format(mm.normalize(), 'f') if isinstance(mm, Decimal) else str(mm)
    return {'value': text, 'unit': 'mm', 'original_display_format': text + ' mm', 'design_basis': basis,
            'source_registered_thickness': deepcopy(source)}


def design_thickness_matches(source, design, native_width_m=None):
    """A derived optimization thickness is either a 5 mm step inside the source range or the
    current material at its Revit-measured thickness."""
    if type(design) is not dict or design.get('source_registered_thickness') != source:
        return False
    mm = number(design['value'])
    if design.get('design_basis') == 'range_5mm_step':
        kind, low, high = source_thickness_bounds_mm(source)
        return kind == 'range' and low <= mm <= high and mm % DESIGN_STEP_MM == 0
    if design.get('design_basis') == 'baseline_native':
        return native_width_m is not None and mm == number(native_width_m) * 1000
    return False


def prepare_quantity_plan(parent,*,parent_current,selections,thickness_limits_mm=None):
    """Only exact saved formal choices; no inferred area, density or Source factor."""
    from thickness_applicability import compare_source_thickness_bounds,COMPARISON_PROFILE
    need(parent.get('scope')==parent_current['scope'],'CANDIDATE_QUANTITY_EXACT_PARENT_SCOPE_REQUIRED')
    frozen=parent['slots'];ids=[s['slot_id'] for s in frozen]
    need(type(selections) is list and len(selections)==len(ids) and len(set(ids))==len(ids),
         'CANDIDATE_QUANTITY_COMPLETE_FROZEN_SLOT_INVENTORY_REQUIRED')
    selected={}
    for choice in selections:
        need(type(choice) is dict and set(choice)=={'slot_id','record_ref','source_profile_id','use_id'}
             and choice['slot_id'] in ids and choice['slot_id'] not in selected,
             'CANDIDATE_QUANTITY_EXACT_UNIQUE_FORMAL_SELECTION_REQUIRED')
        selected[choice['slot_id']]=choice
    rows=[];widths=[];frozen_total=Decimal(0)
    for index,current in enumerate(frozen):
        choice=selected[current['slot_id']]
        matches=[]
        for candidate in [current,*current.get('candidate_pool',{}).get('members',[])]:
            binding=candidate['binding']
            if (binding['imported_record_ref']==choice['record_ref'] and binding['source_profile_id']==choice['source_profile_id']
                    and binding['qualified_Use_ref']['use_id']==choice['use_id']):
                if not any(digest(existing)==digest(candidate) for existing in matches):matches.append(candidate)
        # Current may also be the pool's exact member; compare its scientific
        # slot without the enclosing pool, not a second apparent choice.
        if len(matches)==2:
            left={k:v for k,v in matches[0].items() if k!='candidate_pool'}
            if left==matches[1]:matches=matches[:1]
        need(len(matches)==1,'CANDIDATE_QUANTITY_FORMAL_PROFILE_USE_NOT_UNIQUE_OR_MISSING')
        candidate=matches[0];binding=candidate['binding'];baseline_binding=current['binding']
        need(candidate['slot_id']==binding['canonical_slot_id']==current['slot_id'] and
             all(binding[k]==baseline_binding[k] for k in ('current_slot_instance_id','native_layer_index','material')),
             'CANDIDATE_QUANTITY_FROZEN_SLOT_INSTANCE_CHANGED')
        native=current['native_quantity'];width=current['dimension_comparison']['actual_native_width']
        need(width['unit']=='m' and number(width['lexeme'])>0 and native.get('grain')=='wall_material_aggregate'
             and native.get('native_layer_indices')==[baseline_binding['native_layer_index']]
             and native.get('material')==baseline_binding['material'] and native['volume']['si']['unit']=='m3'
             and number(native['volume']['si']['lexeme'])>=0,
             'CANDIDATE_QUANTITY_EXACT_OBSERVED_NATIVE_LAYER_REQUIRED')
        frozen_total+=number(width['lexeme']);spec=_specification_width(candidate);widths.append(spec)
        unchanged=False
        if spec is not None:
            unchanged,_,_=compare_source_thickness_bounds(float(number(width['lexeme'])),float(spec),float(spec))
        gaps=[] if unchanged else list(DESIGN_GAPS)
        if spec is None:gaps.insert(0,'SINGLE_DISCRETE_QUALIFIED_SOURCE_THICKNESS_UNAVAILABLE')
        rows.append(dict(slot_id=current['slot_id'],current_slot_instance_id=binding['current_slot_instance_id'],
            selected_binding=deepcopy(binding),source_specification=deepcopy(candidate['dimension_comparison'].get('registered_source_thickness')),
            design_thickness_si=None if spec is None else dict(lexeme=str(spec),unit='m'),
            frozen_native_width=deepcopy(width),observed_quantity_ref=dict(path=parent_current['preparation_id']+'#/slots/'+str(index)+'/native_quantity',sha256=digest(native)),
            status='frozen_quantity_available' if unchanged else 'pending_evidence',
            quantity_route='frozen_native_quantity' if unchanged else None,
            quantity=deepcopy(native) if unchanged else None,missing=gaps))
    total=None if any(w is None for w in widths) else sum(widths,Decimal(0))
    interval = None
    if thickness_limits_mm is not None:
        from .optimization_thickness import matches_limits, check_total
        actual = {'lexeme':str(frozen_total),'unit':'m'}
        need(matches_limits(thickness_limits_mm,actual),
             'CANDIDATE_EXPLICIT_THICKNESS_INTERVAL_INVALID')
        if total is not None:
            interval = check_total(total,actual,thickness_limits_mm['minimum'],thickness_limits_mm['maximum'])
            need(interval['within_total_thickness_bounds'],'CANDIDATE_QUANTITY_TOTAL_OUTSIDE_BOUNDS')
        lower=upper=None
    elif total is not None:
        agrees,lower,upper=compare_source_thickness_bounds(float(frozen_total),float(total),float(total))
        need(agrees,'CANDIDATE_QUANTITY_FIXED_COMPONENT_TOTAL_THICKNESS_VIOLATION')
    else:lower=upper=None
    composition=[dict(slot_id=r['slot_id'],binding=r['selected_binding'],design_thickness_si=r['design_thickness_si']) for r in rows]
    return dict(schema_version=SCHEMA,parent_current=deepcopy(parent_current),scope=deepcopy(parent['scope']),
        design_composition_sha256=digest(composition),slots=rows,
        status='frozen_quantities_available' if all(r['quantity_route']=='frozen_native_quantity' for r in rows) else 'pending_evidence',
        total_thickness_constraint=interval or dict(policy='fixed_component_total_qualified_slot_choices',status='pass' if total is not None else 'unknown',
            frozen_native_total=dict(lexeme=str(frozen_total),unit='m'),selected_specification_total=None if total is None else dict(lexeme=str(total),unit='m'),
            comparison_profile=COMPARISON_PROFILE,lower_conversion_tolerance_m=lower,upper_conversion_tolerance_m=upper,
            nominal_design_tolerance_added=False),
        scientific_admission_created=False,formal_search_runtime_enabled=False,LLM_calls=0,
        counterfactual_method_note='A*t requires an original qualified invariant layer footprint and distinct method/output/evaluator acceptance. Observed material area, whole wall area, mesh area and V/t are not substituted.')


DESIGN_METHOD = {'schema_version':'mas-candidate-design-quantity-method/1.0',
    'method_id':'fixed_formal_BE_area_times_registered_thickness','version':'1.0.0',
    'quantity_class':'candidate_design_estimate','formula':'V_design_i=A_BE_frozen*t_registered_i',
    'component_category':'external_wall','study_period_years':50,'area_unit':'m2','thickness_unit':'m','volume_unit':'m3',
    'native_Revit_observation_claimed':False,'current_actual_input_replaced':False}


def design_method_ref():
    return {'path':'mas-candidate-design-quantity-method/fixed_formal_BE_area_times_registered_thickness/1.0.0',
        'sha256':digest(DESIGN_METHOD)}


def formal_design_area(parent,parent_current):
    from .owner_snapshot import _area
    need(parent['scope']==parent_current['scope'] and digest(parent)==parent_current['input_sha256'],
        'CANDIDATE_DESIGN_EXACT_PARENT_INPUT_REQUIRED')
    need(parent['scope']['component_category']=='external_wall' and parent['ENV_context']['study_period_years']==50,
        'CANDIDATE_DESIGN_EXTERNAL_WALL_50Y_ONLY')
    pin={'path':parent_current['preparation_id']+'#/capture','sha256':digest(parent['capture'])}
    area=_area(parent['capture'],{'capture_pin':pin,'snapshot_id':parent['scope']['snapshot_id']},
        parent['scope']['component_instance_id'],{'denominator_refs':[]})
    need(area is not None,'CANDIDATE_DESIGN_FORMAL_COMPONENT_REFERENCE_AREA_REQUIRED')
    area['native_state_sha256']=digest(parent['capture']['observation']['state_before'])
    return area


def _design_volume(area,thickness):
    from decimal import localcontext
    a,t=number(area['value_lexeme']),number(thickness['lexeme'])
    need(a>0 and t>0 and area['unit']=='m2' and thickness['unit']=='m','CANDIDATE_DESIGN_POSITIVE_AREA_THICKNESS_REQUIRED')
    with localcontext() as context:
        context.prec=len(a.as_tuple().digits)+len(t.as_tuple().digits)+2
        value=a*t
    return {'lexeme':str(value),'value':float(value),'unit':'m3','quantity_class':'candidate_design_estimate'}


def prepare_design_input(parent,*,parent_current,selections,method_ref,reference_area,provider,thickness_limits_mm=None):
    if parent.get('execution_scope')=='component':
        from .component_preparation import prepare_component_design_input
        return prepare_component_design_input(parent,parent_current=parent_current,selections=selections,method_ref=method_ref,
            reference_area=reference_area,provider=provider,thickness_limits_mm=thickness_limits_mm)
    need(method_ref==design_method_ref(),'CANDIDATE_DESIGN_EXACT_ADOPTED_METHOD_VERSION_REQUIRED')
    area=formal_design_area(parent,parent_current)
    need(reference_area==area,'CANDIDATE_DESIGN_FORMAL_AREA_SNAPSHOT_VERSION_CHANGED')
    plan=prepare_quantity_plan(parent,parent_current=parent_current,selections=selections,thickness_limits_mm=thickness_limits_mm)
    need(plan['total_thickness_constraint']['status']=='pass','CANDIDATE_DESIGN_DISCRETE_TOTAL_THICKNESS_REQUIRED')
    from .canonical_preparation import pool_fields,prepare_candidate_design_slot
    slots=[]
    for current,row in zip(parent['slots'],plan['slots']):
        matches=[s for s in [current,*current.get('candidate_pool',{}).get('members',[])]
            if s['binding']==row['selected_binding']]
        normalized={digest({k:v for k,v in s.items() if k!='candidate_pool'}):s for s in matches}
        need(len(normalized)==1,'CANDIDATE_DESIGN_EXACT_ORIGINAL_OPTION_REQUIRED')
        slot=deepcopy(next(iter(normalized.values())));slot.pop('candidate_pool',None)
        slot.pop('candidate_lifecycle',None)
        if thickness_limits_mm is not None or row['quantity_route']!='frozen_native_quantity':
            proof={'schema_version':'mas-candidate-design-quantity/1.0','method_ref':design_method_ref(),
                'quantity_class':'candidate_design_estimate','frozen_capture_sha256':digest(parent['capture']),
                'scope':deepcopy(parent['scope']),'reference_area':{k:deepcopy(v) for k,v in area.items() if k!='binding_ref'},
                'selected_binding':deepcopy(slot['binding']),'registered_source_thickness':deepcopy(row['source_specification']),
                'thickness_si':deepcopy(row['design_thickness_si']),
                'original_native_quantity_sha256':digest(current['native_quantity']),
                'volume':_design_volume(area,row['design_thickness_si']),
                'ENV_context_sha256':parent['ENV_context']['context_sha256'],'Revit_observed':False}
            profile,_,_=pool_fields(provider,slot['binding'])
            slot=prepare_candidate_design_slot(slot,profile=profile,proof=proof)
        slots.append(slot)
    from .optimization_batch import quantity_composition_sha256
    model={'route':'qualified_design_quantity','quantity_class':'candidate_design_estimate',
        'qualification_ref':design_method_ref(),'parent_current':deepcopy(parent_current),
        'reference_area':deepcopy(area),'selections':deepcopy(selections),
        'quantity_composition_sha256':quantity_composition_sha256(slots)}
    if thickness_limits_mm is not None:model['thickness_limits_mm']=deepcopy(thickness_limits_mm)
    for slot in slots:slot['quantity_model_binding']=deepcopy(model)
    return {**deepcopy(parent),'slots':slots,'candidate_quantity_model':model,'lifecycle_cost_input':None}


def validate_design_object(context,obj):
    proof=obj.get('candidate_design_quantity')
    if type(proof) is dict and component_design_method_supported(proof.get('method_ref')):
        from .component_preparation import validate_component_design_object
        return validate_component_design_object(context,obj)
    need(type(proof) is dict and proof.get('schema_version')=='mas-candidate-design-quantity/1.0'
        and proof.get('method_ref')==design_method_ref() and proof.get('quantity_class')=='candidate_design_estimate'
        and proof.get('Revit_observed') is False,'CANDIDATE_DESIGN_QUANTITY_METHOD_PROOF_REQUIRED')
    area=proof['reference_area'];scope=proof['scope'];binding=proof['selected_binding']
    need(scope['component_category']=='external_wall'
        and scope['component_instance_id']==obj['element_id'] and scope['native_document_unique_id']==obj['document_id']
        and area['snapshot_id']==scope['snapshot_id'] and area['component_instance_id']==obj['element_id']
        and area['basis']=='formal_component_reference_area' and area['unit']=='m2'
        and proof['ENV_context_sha256']==context['context_sha256'] and context['study_period_years']==50
        and binding['current_slot_instance_id']==obj['object_id'] and binding['canonical_slot_id']==obj['slot_id']
        and binding['material']['unique_id']==obj['material_id'],'CANDIDATE_DESIGN_QUANTITY_SCOPE_BINDING_CHANGED')
    need(proof['volume']==_design_volume(area,proof['thickness_si'])
        and _specification_width({'dimension_comparison':{'registered_source_thickness':proof['registered_source_thickness']}})
            ==number(proof['thickness_si']['lexeme']),'CANDIDATE_DESIGN_QUANTITY_FORMULA_OR_SPECIFICATION_CHANGED')
    return proof


LEGACY_COMPONENT_DESIGN_METHOD={'schema_version':'mas-candidate-design-quantity-method/1.0',
    'method_id':'selected_catalogue_component_formal_area_registered_specification','version':'1.0.0',
    'quantity_class':'candidate_design_estimate','volume_formula':'V_design_i=A_BE_frozen*t_registered_i',
    'area_formula':'Q_area_i=A_BE_frozen','reference_area_basis':'formal_selected_component_reference_area',
    'source_native_reference_units':['m3','m2'],'study_period_years':50,
    'native_Revit_observation_claimed':False,'current_actual_input_replaced':False}


EXACT_VOLUME_COMPONENT_DESIGN_METHOD={**LEGACY_COMPONENT_DESIGN_METHOD,'version':'1.1.0',
    'source_native_reference_units':['m3','m2','kg','t'],
    'mass_rule':'reuse_exact_selected_dry_product_mass_only_when_candidate_volume_is_unchanged'}

COMPONENT_DESIGN_METHOD={**EXACT_VOLUME_COMPONENT_DESIGN_METHOD,'version':'1.2.0',
    'native_volume_comparison_profile':COMPARISON_PROFILE,
    'native_volume_comparison_scope':'accepted_single_layer_native_ft3_to_m3_conversion_only'}

SIGNED_MASS_COMPONENT_DESIGN_METHOD={**COMPONENT_DESIGN_METHOD,'version':'1.3.0',
    'candidate_mass_rule':'exact_saved_own_signed_candidate_volume_times_nominal_density'}


def _component_design_ref(method):
    return {'path':'mas-candidate-design-quantity-method/selected_catalogue_component_formal_area_registered_specification/'+method['version'],
        'sha256':digest(method)}


def component_design_method_ref(*, legacy=False, parent=None):
    method=LEGACY_COMPONENT_DESIGN_METHOD if legacy else COMPONENT_DESIGN_METHOD
    if not legacy and (parent or {}).get('candidate_mass_choices'):
        method=SIGNED_MASS_COMPONENT_DESIGN_METHOD
    return _component_design_ref(method)


def component_design_method_supports_candidate_mass(ref):
    return ref==_component_design_ref(SIGNED_MASS_COMPONENT_DESIGN_METHOD)


def component_design_method_supports_mass(ref):
    return (ref in (component_design_method_ref(),_component_design_ref(EXACT_VOLUME_COMPONENT_DESIGN_METHOD))
        or component_design_method_supports_candidate_mass(ref))


def component_design_method_supported(ref):
    return component_design_method_supports_mass(ref) or ref==component_design_method_ref(legacy=True)


def supported_design_method(ref,category,catalogue):
    return ((category=='external_wall' and ref==design_method_ref()) or
        (category in catalogue['main_components'] and component_design_method_supported(ref)))
