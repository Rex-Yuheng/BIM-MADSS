"""Read a typed source-observation relation without borrowing a signed branch."""
from .batch_contract import canonical, document, member_path, need, sha
from .standalone_material_codec_r7 import pointer


def prepare_observation(ref, files, manifest):
    from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal
    from unified_assessment_r1.correlated_service_scope import TARGET, target_binding
    from unified_assessment_r1.canonical_service_rules import CORRELATED_SCHEMA, validate_rule

    def read(pin):
        name = member_path(pin.get('path', pin.get('member_path'))); raw = files.get(name)
        need(type(raw) is bytes and len(raw)==pin['bytes'] and sha(raw)==pin['sha256'], 'SERVICE_OBSERVATION_MEMBER_CHANGED')
        return document(raw)

    relation = read(ref); provenance = relation['provenance']; quote_refs = relation['source_observation_refs']
    use_ref = relation['provisional_use_ref']; rule_ref = relation['typed_measurement_ref']; price_ref = provenance['observed_price']
    use = read(use_ref); old = read(rule_ref); price = read(price_ref)
    record = read(provenance['current_material']); selection = read(quote_refs['COL_static_selection'])
    quote = read(quote_refs['quote_scope_local']); application = relation['service_application']
    target = {key:relation['target'][key] for key in TARGET}; scope=relation['physical_scope']; slot=target['canonical_slot']
    need(relation['schema_version']=='fl02-provisional-service-source-relation/1.0-candidate'
        and relation['typed_branch_kind']==old['branch_kind']=='source_observation'
        and relation['evidence_maturity']==old['evidence_maturity']==selection['evidence_maturity']=='source_observation'
        and relation['use_context']==old['use_context']==selection['calculation_scope']=='provisional_early_screening'
        and old['schema_version']==CORRELATED_SCHEMA and use['qualification_state']=='unavailable' and bool(use['missing_inputs'])
        and not any(relation['authority'].values()) and old['accepted_not_revoked'] is old['project_adoption'] is None
        and selection['current_formal_source_use_acceptance'] is selection['project_adoption'] is None
        and all(use[key]==old[key] for key in ('use_id','use_version','service_id','service_version'))
        and use['measurement_rule_ref']==rule_ref and use['allowed_purposes']==['main_lcc']
        and use['allowed_quantity_bases']==['source_native_measured'] and set(use['operations'])=={'demolition','disposal'}
        and use['subject_conditions']==[{'grain':'material_layer','permanent_ids':[{
            'id':target['record_ref']['permanent_id'],'version':target['record_ref']['record_version']}]}]
        and set(use['allowed_event_kinds'])=={'replacement','terminal'}
        and use['allowed_event_kinds']==old['allowed_event_kinds']==application['allowed_event_kinds']==selection['native_work_scope']['allowed_event_kinds']
        and old['exiting_coverage']['included_operations']==application['included_operations']
        and old['scope_exclusions']==application['excluded']==selection['native_work_scope']['excluded']
        and (price['service_id'],price['service_version'])==(use['service_id'],use['service_version'])
        and price['source_observation_or_review_state']=='source_observation'
        and price['source_position']==quote['sirados_position']==application['source_position']
        and price['unit_net_price']==quote['price']['amount']==application['quoted_Mittel']['value']
        and price['price_base_period']==quote['price']['source_period']==application['quoted_Mittel']['period']
        and price['currency']==quote['price']['currency']==application['quoted_Mittel']['currency']=='EUR'
        and price['quantity_unit']==application['native_billing_unit']=='m2' and price['native_unit'] in ('m2','m²')
        and price['billing']['kind']=='once',
        'SERVICE_OBSERVATION_EXACT_SCOPE_REQUIRED')
    for pin in (use_ref,rule_ref,old['price_fact_ref'],*use['source_refs']):
        need(pin['package_id']==manifest['package_id'] and pin['package_version']==manifest['package_version'],
            'SERVICE_OBSERVATION_PACKAGE_IDENTITY_CHANGED')
    need(old['price_fact_ref']['member_path']==price_ref['path'] and old['price_fact_ref']['sha256']==price_ref['sha256']
        and price_ref['exact_observation_record_ref']['sha256']==price_ref['sha256']
        and price_ref['exact_observation_record_ref']['permanent_id']==price['service_id']
        and price_ref['exact_observation_record_ref']['record_version']==price['service_version'],
        'SERVICE_OBSERVATION_ORIGINAL_PRICE_CHANGED')
    local = quote_refs['quote_scope_local']; raw_scope=pointer(quote,local['json_pointer'])
    selection_ref=quote_refs['COL_static_selection']
    need(all(provenance['COL_selection'][key]==selection_ref[key] for key in ('path','bytes','sha256'))
        and sha(canonical(selection))==selection_ref['value_sha256'] and old['source_observation_refs']==quote_refs
        and sha(canonical(raw_scope))==local['value_sha256']==quote_refs['original_quote_scope']['value_sha256']
        and selection['service_origin']['source_work_scope_ref']['value_sha256']==local['value_sha256']
        and scope['material_class'] in raw_scope['original_conditions']['named_materials']
        and raw_scope['demolition_disposal_boundary']=={'demolition':'included_in_declared_scope','disposal':'included_in_declared_scope','split':None}
        and quote['measurement']['joint_charge_once'] is True and application['charge_group']=='joint_removal_disposal_once',
        'SERVICE_OBSERVATION_QUOTE_WORK_SCOPE_CHANGED')
    data=record['data']; source_profile=data['profile']['physical']; lines=source_profile['Source_original_notes_de'].splitlines()
    need(scope==old['physical_scope'] and target==old['target']=={key:selection['target'][key] for key in TARGET}
        and target['record_ref']['sha256']==provenance['current_material']['sha256']
        and target['record_ref']['permanent_id']==record['permanent_id'] and target['record_ref']['record_version']==record['record_version']
        and target['record_ref']['source_schema_version']==record['source_schema_version']
        and target==target_binding(target['record_ref'],data,profile_id=target['profile_id'],own_use_id=target['own_use_id'],slot=slot)
        and scope['kind']=='outgoing_floor_covering' and scope['affected_scope']=='outgoing_covering_only'
        and scope['form']=='homogeneous_roll' and scope['source_form_lexeme']=='Bahnen, homogen'
        and selection['target']['physical_scope']=={key:scope[key] for key in ('material_class','form','thickness_mm')}
        and decimal(str(source_profile['thickness']['exact_mm']))==decimal(scope['thickness_mm'])
        and all(line in lines for line in ('Bodenbelag: '+scope['material_class'],'Ausführung: '+scope['source_form_lexeme'],
            'Dicke Bodenbelag: '+scope['source_thickness_lexeme'])), 'SERVICE_OBSERVATION_CURRENT_TARGET_CHANGED')
    for pin in use['source_refs']:read(pin)
    projected=observation_rule(old, use_ref, price_ref['sha256'], ref)
    validate_rule(projected,allow_correlated=True)
    return {'Use':use_ref,'measurement_rule':rule_ref,'price':{'member_path':price_ref['path']}, 'observation':ref}, use['use_id']


def observation_rule(old, use_ref, price_sha256, relation_ref):
    """The raw typed rule and Use stay held. This is the original matcher DTO."""
    return {key:old[key] for key in ('schema_version','rule_id','allowed_event_kinds','measurement','nonoverlap','scope_classification')} | {
        'match_all':[], 'pending_inputs':[], 'exiting_coverage':{**old['exiting_coverage'],'included_residuals':[]},
        'original_measurement_rule_ref':dict(use_ref), 'source_observation_binding':{
            'price_sha256':price_sha256,'relation_ref':dict(relation_ref),'source_refs':old['source_observation_refs']},
        'target_branches':[{'target':old['target'],'physical_scope':old['physical_scope'],
            'source_observation_refs':old['source_observation_refs']}]}
