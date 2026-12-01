"""Explicit source-dose estimate using the accepted same-layer net area."""
from copy import deepcopy
from .canonical_preparation import need, number
from .canonical_env_evaluator import digest

KIND='project_areal_dry_product_dose_estimate'


def normalize_areal_dose_context(*, declaration, binding, source_data, read_value):
    need(declaration.get('schema_version')=='col-caf-areal-dose-declaration-candidate/1.0',
         'AREAL_DOSE_SUPPORTED_DECLARATION_REQUIRED')
    source=declaration['binding']; value=declaration['proposed_quantity_declaration']
    uses=[u for u in source_data['Uses'] if u['use_id']==binding['qualified_Use_ref']['use_id']]
    profile=source_data['profile']; environment=profile.get('ENV_candidate') or profile.get('bounded_ENV')
    need(source['record_ref']==binding['imported_record_ref']
         and source['material_identity']==binding['library_identity']
         and source['canonical_slot_id']==binding['canonical_slot_id']
         and source['profile_id']==binding['source_profile_id']==profile['source_profile_id']
         and len(uses)==1 and source['own_use_id']==uses[0]['use_id']
         and source['own_use_sha256']==digest(uses[0])
         and source['environment_sha256']==digest(environment), 'AREAL_DOSE_EXACT_RECORD_USE_AND_ENV_REQUIRED')
    need(value['kind']==KIND and value['project_adopted'] is False
         and value['actual_measured_mass_claimed'] is False and value['density_substitution_permitted'] is False
         and value['signed_mass_context_claimed'] is False and value['other_material_use_permitted'] is False,
         'AREAL_DOSE_ESTIMATE_BOUNDARY_REQUIRED')
    dose=value['dry_product_areal_dose']; width=value['input_thickness']; area=value['input_net_area']
    need(dose['approximate'] is True and dose['original_unit']=='kg/(m2 cm)'
         and dose['normalized_unit']=='kg/(m2 mm)'
         and number(dose['original_value_lexeme'])/10==number(dose['normalized_value_lexeme'])>0,
         'AREAL_DOSE_DECLARED_UNIT_CONVERSION_REQUIRED')
    need(width['unit']=='mm' and width['allow_unmatched_actual_thickness'] is False
         and number(width['value_lexeme'])>0
         and area['unit']=='m2' and area['kind']=='accepted_net_material_area_of_same_native_screed_slot'
         and area['current_value'] is None and area['current_origin'] is None,
         'AREAL_DOSE_CURRENT_MODEL_INPUT_REQUIRED')
    from .terminal_source_contexts import at
    need(number(at(source_data,width['source_data_pointer']))==number(width['value_lexeme']),
         'AREAL_DOSE_REGISTERED_THICKNESS_CHANGED')
    refs=[]
    for key in ('manufacturer_dose','approved_estimate_readback'):
        evidence=declaration['existing_evidence'][key]
        need(digest(evidence['embedded_value'])==evidence['value_sha256'], 'AREAL_DOSE_EMBEDDED_EVIDENCE_CHANGED')
        refs.append({k:deepcopy(evidence[k]) for k in ('source_document_identity','value_pointer','value_sha256')})
    flow=declaration['native_environment_reference']
    need(all(flow.get(key)==environment.get(key) for key in (
        'dataset_uuid','dataset_version','method_uuid','method_version',
        'reference_flow_UUID','reference_flow_native_version','native_reference_unit','native_reference_amount_literal')),
        'AREAL_DOSE_SOURCE_REFERENCE_CHANGED')
    need(flow['native_reference_unit']=='kg' and number(flow['native_reference_amount_literal'])>0,
         'AREAL_DOSE_DRY_PRODUCT_REFERENCE_REQUIRED')
    return dict(kind=KIND,**{k:deepcopy(binding[k]) for k in ('imported_record_ref','qualified_Use_ref','library_identity')},
        environment_sha256=source['environment_sha256'],source_refs=refs,
        declaration_sha256=digest(declaration),dose_lexeme=dose['normalized_value_lexeme'],dose_unit=dose['normalized_unit'],
        thickness_mm_lexeme=width['value_lexeme'],reference_amount=flow['native_reference_amount_literal'],
        reference_unit='kg',conditions=deepcopy(value['scope_conditions']),project_adopted=False,
        disclosure='Early-design dry-product mass estimate from same-layer net area and approximate source dose; not weighed mass or density.')


def apply_areal_dose(native, declaration, choice, ref, binding, flow, profile, thickness):
    need(choice.get('compatible_net_area') is True and choice.get('approximate_dry_dose_adopted') is True,
         'AREAL_DOSE_EXPLICIT_PROJECT_ADOPTION_REQUIRED')
    need(declaration['environment_sha256']==digest(profile.get('bounded_ENV') or {}), 'AREAL_DOSE_ENV_CHANGED')
    need(native.get('native_layer_indices')==[binding['native_layer_index']]
         and native.get('material')==binding['material'], 'AREAL_DOSE_SINGLE_MATCHING_NATIVE_LAYER_REQUIRED')
    area=native.get('area') or {}; amount=area.get('si',area)
    need(area.get('status')=='available' and amount.get('unit')=='m2', 'AREAL_DOSE_ACTUAL_NET_AREA_REQUIRED')
    area_value=number(amount.get('lexeme',amount.get('value_lexeme')))
    need(area_value>=0 and thickness.get('unit')=='m', 'AREAL_DOSE_NATIVE_UNITS_REQUIRED')
    from thickness_applicability import compare_source_thickness_bounds
    expected=number(declaration['thickness_mm_lexeme'])/1000
    matched,_,_=compare_source_thickness_bounds(float(number(thickness['lexeme'])),float(expected),float(expected))
    need(matched,'AREAL_DOSE_MODEL_THICKNESS_MISMATCH')
    need(flow is not None and flow['unit']=='kg' and number(flow['value'])==number(declaration['reference_amount']),
         'AREAL_DOSE_REFERENCE_FLOW_CHANGED')
    need((native.get('mass') or {}).get('status')!='available','AREAL_DOSE_EXISTING_MASS_MUST_NOT_BE_REPLACED')
    dose=number(declaration['dose_lexeme']);need(dose>0 and declaration['dose_unit']=='kg/(m2 mm)', 'AREAL_DOSE_POSITIVE_INPUT_REQUIRED')
    mass=area_value*number(thickness['lexeme'])*1000*dose
    native['mass']=dict(status='available',si={'lexeme':str(mass),'unit':'kg'},
        quantity_kind='DESIGN_ESTIMATED_DRY_PRODUCT_MASS',physical_state='dry_product',actual_weighed_mass=False,
        approximate=True,use_id=binding['qualified_Use_ref']['use_id'],origin=dict(selection_ref=deepcopy(ref),
            declaration_sha256=digest(declaration),material_record_ref={k:binding['imported_record_ref'][k] for k in ('permanent_id','record_version')},
            native_area=deepcopy(area),native_thickness=deepcopy(thickness),source_refs=deepcopy(declaration['source_refs']),
            areal_dose={'lexeme':str(dose),'unit':declaration['dose_unit']},
            formula='same_native_layer_net_area_times_thickness_times_selected_areal_dose'))
