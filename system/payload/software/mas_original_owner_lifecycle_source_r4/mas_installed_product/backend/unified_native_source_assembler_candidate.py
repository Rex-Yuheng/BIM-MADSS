"""Native source -> object seam. Replayed by reader; no release or ENV issuance."""
import copy
import hashlib
import json
from decimal import Decimal

from . import env_r3_quantity_adapter as quantity_adapter
from .native_volume_source_adapter_r2 import validate_native_volume_source_candidate
from .shared_env_evaluator_candidate import canonical, seal


class NativeAssemblyRefusal(ValueError):
    pass


def need(ok,code):
    if not ok: raise NativeAssemblyRefusal(code)


def pin(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def profile_guard_expression(profile,profile_pin):
    """Mechanical in-memory expression, never a required new COL delivery.

    Input evidence remains the exact retained profile rows and their source
    record pin. The downstream validator rechecks all native field identities.
    """
    projected={'schema_version':'col-native-volume-env-source-input/0.1-preparation',
        'expression_owner':'MAS_in_memory_guard_not_COL_issuance',
        'identity':copy.deepcopy(profile['identity']),'source_profile':profile_pin,
        'source_record':copy.deepcopy(profile['source_record']),
        'source_selected_C_modules':copy.deepcopy(profile['common_ENV']['selected_C_modules']),
        'new_factor_arithmetic':False,'input_contract':{'raw_factor_unit':'kgCO2eq/m3','actual_quantity_unit':'m3',
            'derived_factor_fallback_permitted':False,'mass_or_area_factor_fallback_permitted':False,
            'factor_conversion_permitted':False,'extra_thickness_multiplier_permitted':False},'factors':{}}
    for module,node in profile['common_ENV']['factors'].items():
        selected=node.get('selected_factor')
        if not isinstance(selected,dict):continue
        index=selected.get('source_index');pointer='/current_environmental_factors/'+str(index)
        matches=[r for r in node.get('source_rows',[]) if r.get('json_pointer')==pointer]
        if len(matches)!=1:continue
        row=matches[0]['row'];source={'file':copy.deepcopy(matches[0]['source_file']),
            'value_pointer':pointer+'/'+str(selected.get('value_field')),
            'unit_pointer':pointer+'/'+str(selected.get('unit_field'))}
        for key,field in {'dataset_uuid':'Dataset UUID','dataset_version':'Dataset version',
            'reference_flow':'Declared reference flow','indicator':'Indicator','scenario':'Scenario',
            'method_marker':'Method or source A2 marker'}.items():source[key]=row.get(field)
        projected['factors'][module]={'eligible':True,'arithmetic_performed':False,
            'source_trace_refs':[{'file':copy.deepcopy(r['source_file']),'json_pointer':r['json_pointer']} for r in node.get('source_rows',[])],
            'factor':{**copy.deepcopy(selected),'quantity_unit':'m3','state':row.get('Value state'),
                'source_module':module,'source':source}}
    return projected


# Explicit owner-delivered metadata locations; this table grants no current use. Pins
# confer no release/current-use grant and never dereference source_record paths.
OWNER_COVERAGE_PROFILE_BINDINGS = {
    (60719, '59c937a0c9619e1eb429ab541ec0242d0eb56cd8783f66ac51f7770c945a4dad'): ('M-EW-EXTF-001', ['C4'], 'single'),
    (56498, 'a61482fb58a52915609abbbdec50b23004c62ae1bd057abdd1fd00b756c59d8f'): ('M-EW-EXTF-001', ['C4'], 'single'),
    (54796, 'aa2f99c3e0ab6f72b643c0bc70a5563dd727bc430495d9b8743ea31c256b9f3a'): ('M-EW-INTF-001', ['C4'], 'single'),
    (63055, 'ddda5e71bc4105c68dc11b1997128d6f8bcbb0583accead6da7680caaff73205'): ('M-EW-INSL-001', ['C3', 'C4'], 'distinct'),
}


def bound_C_coverage_candidate(profile, profile_pin):
    selected = OWNER_COVERAGE_PROFILE_BINDINGS.get((profile_pin['bytes'], profile_pin['sha256']))
    if selected is None:
        need('C_coverage' in profile['common_ENV'], 'EXPLICIT_C_COVERAGE_BINDING_NOT_DELIVERED')
        return copy.deepcopy(profile['common_ENV']['C_coverage']), '/common_ENV/C_coverage'
    material_id, selected_modules, process_relationship = selected
    need(profile['identity']['permanent_id'] == material_id, 'EXACT_C_COVERAGE_PROFILE_IDENTITY')
    mapping = profile['native_volume_consumer_mapping']
    need(mapping['effective_scope_id'] == 'path_a_b_shared_A1A3_B4_selected_C_direct_kernel_source_candidate_v2'
         and mapping['selected_C_modules'] == profile['common_ENV']['selected_C_modules'] == selected_modules,
         'OWNER_C_COVERAGE_SCOPE_JOIN')
    coverage = mapping['C_coverage']
    need(coverage['process_relationship'] == process_relationship and coverage['source_selection_ref'] is None,
         'OWNER_C_COVERAGE_ORIGINAL_SELECTION_REQUIRED')
    if 'C_coverage' in profile['common_ENV']:
        need(profile['common_ENV']['C_coverage'] == coverage, 'CONFLICTING_C_COVERAGE_NODES')
    return copy.deepcopy(coverage), '/native_volume_consumer_mapping/C_coverage'


def validate_native_guard_candidate(*,guard,evidence_items,item_roles):
    rows,roles=quantity_adapter._raw_map(evidence_items,item_roles)
    profile_raw=quantity_adapter._resolve(guard['profile_ref'],rows,roles,'native_source_profile')
    profile=json.loads(profile_raw,parse_float=str)
    expected_profile={k:guard['profile_ref'][k] for k in ('bytes','sha256')}
    if 'projection_ref' in guard:
        projection_raw=quantity_adapter._resolve(guard['projection_ref'],rows,roles,'native_source_projection')
        projection_pin={k:guard['projection_ref'][k] for k in ('bytes','sha256')}
    else:
        projection_raw=canonical(profile_guard_expression(profile,expected_profile));projection_pin=pin(projection_raw)
    result=validate_native_volume_source_candidate(projection_raw=projection_raw,projection_pin=projection_pin,
        source_profile_raw=profile_raw,source_profile_pin=expected_profile,source_record_pin=guard['source_record_pin'],
        expected_material_id=guard['permanent_material_id'],expected_selected_C_modules=guard['selected_C_modules'])
    need(result['status']=='native_source_fields_validated_not_admitted',
         'NATIVE_SOURCE_GUARD_UNAVAILABLE:'+result.get('reason','unknown'))
    coverage,coverage_pointer=bound_C_coverage_candidate(profile,expected_profile)
    result['C_coverage']=coverage
    result['C_coverage_source_binding']={'profile_ref':copy.deepcopy(guard['profile_ref']),
        'json_pointer':coverage_pointer}
    return result


def _factor_fields(validated,guard,module):
    value=validated['D'] if module=='D' else validated['factors'][module]
    need(value.get('status')=='native_source_validated','NATIVE_D_SOURCE_UNAVAILABLE')
    return {'status':'available','value':value['value_original_literal'],'raw_unit':value['raw_unit'],
        'source_module':module,'method_id':value['source_ref']['method_marker'],'origin':value['origin'],
        'factor_arithmetic_performed':False,'factor_conversion_route':'none_native_source',
        'native_source_binding':{'profile_ref':copy.deepcopy(guard['profile_ref']),
            'source_record_pin':copy.deepcopy(guard['source_record_pin']),
            'permanent_material_id':guard['permanent_material_id'],
            'selected_C_modules':copy.deepcopy(guard['selected_C_modules']),
            'validated_native_factor':copy.deepcopy(value)}}


def assemble_native_volume_object_candidate(*,object_template,guard,evidence_items,item_roles):
    """Copy exact native literals, preserving separately owned scenario/release refs.

    Absent release refs stay absent; this does not construct an admitted object.
    """
    validated=validate_native_guard_candidate(guard=guard,evidence_items=evidence_items,item_roles=item_roles)
    obj=copy.deepcopy(object_template);obj.pop('object_sha256',None)
    obj['selected_C_modules']=copy.deepcopy(guard['selected_C_modules'])
    obj['C_coverage']=copy.deepcopy(validated['C_coverage'])
    for module in ('A1-A3',*guard['selected_C_modules']):
        previous=obj['factors'].get(module,{})
        obj['factors'][module]={**previous,**_factor_fields(validated,guard,module)}
    # D source data remains separate; its native presence cannot issue event use.
    obj['native_D_source_trace']=copy.deepcopy(validated['D'])
    if obj['factors'].get('D',{}).get('status')=='available':
        obj['factors']['D'].update(_factor_fields(validated,guard,'D'))
    return seal(obj,'object_sha256')


def verify_native_object_candidate(*,obj,guard,evidence_items,item_roles):
    validated=validate_native_guard_candidate(guard=guard,evidence_items=evidence_items,item_roles=item_roles)
    need(obj.get('selected_C_modules')==guard['selected_C_modules'],'NATIVE_OBJECT_SELECTED_C_JOIN')
    need(obj.get('C_coverage')==validated['C_coverage'],'NATIVE_OBJECT_C_COVERAGE_JOIN')
    modules=['A1-A3',*guard['selected_C_modules']]
    if obj['factors'].get('D',{}).get('status')=='available':modules.append('D')
    for module in modules:
        factor=obj['factors'][module];expected=_factor_fields(validated,guard,module)
        for key,value in expected.items():
            # Numeric equality permits original A1-A3 token preservation while
            # exact native literal and source pointers remain bound in the trace.
            same=Decimal(str(factor.get(key)))==Decimal(value) if key=='value' else factor.get(key)==value
            need(same,'NATIVE_OBJECT_FACTOR_JOIN:'+module+':'+key)
    for module in ('C3','C4'):
        if module not in guard['selected_C_modules']:
            need(obj['factors'][module].get('status')!='available' and obj['factors'][module].get('value') is None,
                 'UNSELECTED_NATIVE_C_CANNOT_BE_INJECTED:'+module)
    need(obj.get('native_D_source_trace')==validated['D'],'NATIVE_D_SOURCE_TRACE_JOIN')
    return {'profile_ref':copy.deepcopy(guard['profile_ref']),'source_record_pin':copy.deepcopy(guard['source_record_pin']),
        'permanent_material_id':guard['permanent_material_id'],'selected_C_modules':copy.deepcopy(guard['selected_C_modules']),
        'status':'native_source_fields_validated_not_admitted','factor_arithmetic_performed':False,
        'C_coverage_source_binding':copy.deepcopy(validated['C_coverage_source_binding'])}
