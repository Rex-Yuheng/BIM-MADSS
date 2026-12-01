"""Explicit signed profile/Use field mapping to the existing initial ledger DTO.

No leaf-name guess, legacy trial-purpose default, price reconstruction or new
COL Use. Missing atoms remain local to this projection and its dependent LCC.
"""
import copy
from .canonical_env_evaluator import digest
from .canonical_preparation import need,number
from .canonical_lcc_contracts import PRICE_FACT,SERVICE_USE,SCHEMAS,validate_record,LccContractError

MAPPING_SCHEMA='mas-canonical-initial-lcc-field-mapping/1.0'
MARKER_SCHEMA='mas-current-initial-facts-lifecycle-projection/1.0'
PROVISIONAL_INITIAL_RULE_VERSION='mas-provisional-initial-installed-service-consumption/1.0'
QUOTE_REPLACEMENT_GAP = 'LCC_REPEAT_EARLY_DESIGN_GLAZING_QUOTE_INITIAL_INSTALLATION_ONLY'


def provisional_initial_source_eligible(resolved):
    """Exact receiver-declared initial projection; no independent-review claim."""
    if type(resolved) is not dict:return False
    try:
        marker=resolved['initial_installed_facts'];fact=resolved['price_fact'];use=resolved['service_use']
        evidence=resolved['source_evidence'];record=marker['record_ref']
        if any(type(value) is not dict for value in (marker,fact,use,evidence,record)):return False
        if (marker.get('schema_version')!=MARKER_SCHEMA
            or marker.get('source_family')!='canonical_qualified_initial_installed_service_fields'
            or marker.get('new_COL_Use_created') is not False
            or evidence.get('evidence_maturity')!='user_provided'
            or evidence.get('formal_review_status')!='not_independently_verified'
            or evidence.get('calculation_scope')!='provisional_early_screening'
            or evidence.get('record_ref')!=record
            or record.get('producer_domain')!='user_provided'
            or record.get('source_schema_version')!='mas-user-material-normalized-record/1.0'
            or fact.get('source_observation_or_review_state')!='source_observation'
            or marker.get('price_fact_semantic_sha256')!=digest(fact)
            or marker.get('service_use_semantic_sha256')!=digest(use)):
            return False
        validations=marker['validation_refs']
        if not validations or any(type(value) is not dict for value in validations):return False
        proofs=[{'record_id':'canonical-pool-validation:'+digest(value),'sha256':digest(value)} for value in validations]
        refs=[{'record_id':record['permanent_id']+'@'+record['record_version'],'sha256':record['sha256']}]
        return (resolved.get('qualification_refs')==fact.get('review_binding_refs')==proofs
            and resolved.get('registered_source_refs')==fact.get('source_refs')==use.get('source_refs')==refs
            and bool(marker.get('source_profile_id')) and bool(marker.get('original_Use_ref',{}).get('use_id'))
            and bool(marker.get('mapping_ref',{}).get('sha256'))
            and use.get('allowed_event_kinds')==['initial_installation'] and use.get('allowed_purposes')==['main_lcc']
            and use.get('operations')==['installation'] and use.get('qualification_state')=='qualified_for_declared_use'
            and not use.get('missing_inputs') and 'source_native_measured' in use.get('allowed_quantity_bases',[])
            and fact.get('currency')=='EUR' and fact.get('net_basis')=='net' and (fact.get('source_amount_field')=='Mittel' or
                fact.get('source_amount_field')=='fixed_reference_recipe_quote' and
                marker.get('research_estimate',{}).get('rule_version')=='mas-selected-fixed-recipe-cost-estimate/1.0'))
    except (KeyError,TypeError):return False


def provisional_initial_service_eligible(resolved, event, line):
    from .canonical_lcc_contracts import initial_literal_reference_eligible
    return provisional_initial_source_eligible(resolved) and initial_literal_reference_eligible(resolved,event,line)


def provisional_initial_rule_applies(prepared):
    return any(provisional_initial_source_eligible((slot.get('initial_service_projection') or {}).get('resolved_service'))
        for slot in prepared.get('slots',[]))


def requires_provisional_initial_preparation_successor(prepared):
    return (prepared.get('ECO_evaluation_rule_version')!=PROVISIONAL_INITIAL_RULE_VERSION
        and provisional_initial_rule_applies(prepared))


def _value(documents,locator):
    need(type(locator) is dict and set(locator)<= {'document','pointer','value_map'}
        and locator.get('document') in documents and type(locator.get('pointer')) is str
        and locator['pointer'].startswith('/'),'INITIAL_LCC_EXPLICIT_SOURCE_FIELD_LOCATOR_REQUIRED')
    value=documents[locator['document']]
    for part in locator['pointer'].split('/')[1:]:
        part=part.replace('~1','/').replace('~0','~')
        value=value[int(part)] if type(value) is list else value[part]
    if 'value_map' in locator:
        need(type(value) is str and value in locator['value_map'],'INITIAL_LCC_DECLARED_LITERAL_MAPPING_MISSING')
        value=locator['value_map'][value]
    return copy.deepcopy(value)


def project_declared_initial_service(*,binding,profile,source_use,views,mapping):
    if mapping is None:
        return {'status':'unknown','missing_fields':['INITIAL_LCC_EXPLICIT_FIELD_MAPPING_NOT_DECLARED']}
    need(mapping.get('schema_version')==MAPPING_SCHEMA and mapping.get('source_profile_id')==binding['source_profile_id']
        and mapping.get('use_id')==binding['qualified_Use_ref']['use_id']==source_use['use_id'],
        'INITIAL_LCC_MAPPING_EXACT_PROFILE_USE_REQUIRED')
    need(type(views) is list and bool(views) and all(type(v.get('validation_ref')) is dict for v in views),
         'INITIAL_LCC_ORIGINAL_POOL_VALIDATION_VIEWS_REQUIRED')
    ref=binding['imported_record_ref']
    need(all(v.get('record_ref',ref)==ref for v in views),'INITIAL_LCC_SOURCE_RECORD_CHANGED')
    documents={'profile':profile,'Use':source_use,'record_ref':ref}
    records=[];missing=[]
    # Only DTO envelope/provenance is derived. Every monetary/permission atom
    # comes from an explicit locator in the original reviewed Data or Use.
    for name,schema in (('price_fact',PRICE_FACT),('service_use',SERVICE_USE)):
        fields=mapping.get(name,{})
        required=set(SCHEMAS[schema]['required'])-{'schema_version','source_refs','review_binding_refs'}
        value={'schema_version':schema}
        for field in required:
            if field not in fields:
                missing.append(name+'.'+field);continue
            try:value[field]=_value(documents,fields[field])
            except (KeyError,IndexError):missing.append(name+'.'+field)
        records.append(value)
    if missing:return {'status':'unknown','missing_fields':sorted(missing)}
    fact,use=records
    if type(fact.get('unit_net_price')) in (int,float):
        fact['unit_net_price']=str(number(fact['unit_net_price']))
    native_ref={'record_id':ref['permanent_id']+'@'+ref['record_version'],'sha256':ref['sha256']}
    mapping_ref={'record_id':native_ref['record_id']+'#initial-lcc-field-mapping','sha256':digest(mapping)}
    proofs=[{'record_id':'canonical-pool-validation:'+digest(v['validation_ref']),'sha256':digest(v['validation_ref'])} for v in views]
    fact.update(source_refs=[native_ref],review_binding_refs=proofs)
    if profile.get('source_evidence'):
        fact['source_observation_or_review_state']='source_observation'
    use['source_refs']=[native_ref]
    try:
        validate_record(fact,PRICE_FACT);validate_record(use,SERVICE_USE)
    except LccContractError as error:
        return {'status':'unknown','missing_fields':['INITIAL_LCC_SOURCE_DTO:'+str(error)]}
    need((fact['service_id'],fact['service_version'])==(use['service_id'],use['service_version']),
         'INITIAL_LCC_PRICE_USE_IDENTITY_CHANGED')
    need(use['use_id']==source_use['use_id'],'INITIAL_LCC_SELECTED_SOURCE_USE_IDENTITY_CHANGED')
    # This projection creates no replacement/terminal/maintenance permission.
    if (use['allowed_event_kinds']!=['initial_installation'] or use['operations']!=['installation']
            or use['allowed_purposes']!=['main_lcc'] or 'source_native_measured' not in use['allowed_quantity_bases']
            or use['qualification_state']!='qualified_for_declared_use' or use['missing_inputs']):
        return {'status':'unknown','missing_fields':['INITIAL_LCC_EXACT_QUALIFIED_INITIAL_PURPOSE_NOT_DECLARED']}
    if fact['currency']!='EUR' or fact['net_basis']!='net' or fact['source_amount_field']!='Mittel':
        return {'status':'unknown','missing_fields':['INITIAL_LCC_ORIGINAL_COMPLETE_NET_MITTEL_REQUIRED']}
    return {'status':'prepared','resolved_service':{'price_fact':fact,'service_use':use,
        'source_evidence':copy.deepcopy(profile.get('source_evidence')), 'qualification_refs':proofs,'registered_source_refs':[native_ref],
        'relative_price_basis':{'time_basis':'relative_study_years','origin':'initial_installation',
            'treatment':'original_quote_as_research_year0_reference','comparability_decision':'accepted_for_declared_same_scope_research_use',
            'source_price_date':fact['price_base_date'],'source_price_period':fact['price_base_period'],
            'source_price_period_literal':fact['price_period_literal'],'source_price_date_state':fact['price_date_state']},
        'initial_installed_facts':{'schema_version':MARKER_SCHEMA,'source_family':'canonical_qualified_initial_installed_service_fields',
            'new_COL_Use_created':False,'mapping_ref':mapping_ref,'record_ref':copy.deepcopy(ref),
            'source_profile_id':binding['source_profile_id'],'original_Use_ref':copy.deepcopy(binding['qualified_Use_ref']),
            'price_fact_semantic_sha256':digest(fact),'service_use_semantic_sha256':digest(use),
            'field_mapping':copy.deepcopy(mapping),'validation_refs':[copy.deepcopy(v['validation_ref']) for v in views]}}}


def project_prepared_initial_service(slot):
    """Governed MAS ledger view of an already qualified initial-cost preparation.

    The existing initial_cost facet/installed-service meaning permits only the
    same initial installation. Maintenance/replacement permission is not added.
    """
    cost=slot['ECO']
    if cost.get('status')!='prepared':
        return {'status':'unknown','missing_fields':list(cost.get('reason_codes') or ['INITIAL_INSTALLED_SERVICE_NOT_PREPARED'])}
    binding=slot['binding'];permission=cost['permitted_service_use'];source=cost['cost_input']['source']
    need(permission.get('ECO') is True and permission['imported_record_ref']==binding['imported_record_ref']
        and permission['qualified_Use_ref']==binding['qualified_Use_ref'] and cost['event_year']==0
        and cost['cost_input']['service']['operation']=='initial_installation',
        'INITIAL_LCC_ORIGINAL_QUALIFIED_COST_SCOPE_CHANGED')
    ref=binding['imported_record_ref'];original=slot['source_Use']
    need(original['use_id']==binding['qualified_Use_ref']['use_id'] and original['source_profile_id']==binding['source_profile_id'],
        'INITIAL_LCC_ORIGINAL_USE_PROFILE_CHANGED')
    raw_refs=[{'record_id':ref['permanent_id']+'@'+ref['record_version'],'sha256':ref['sha256']}]
    proofs=[{'record_id':'canonical-pool-validation:'+digest(v['validation_ref']),'sha256':digest(v['validation_ref'])} for v in slot['source_field_views']]
    context=source.get('price_context')
    if type(context) not in (str,int,float) or context=='':
        return {'status':'unknown','missing_fields':['INITIAL_LCC_SOURCE_PRICE_CONTEXT_NOT_DECLARED'],
            'initial_subtotal_qualification_unchanged':True}
    trace={'prepared_initial_cost':cost,'source_Use':original,'record_ref':ref,'source_profile_id':binding['source_profile_id']}
    mapping_ref={'record_id':'canonical-initial-cost-task-projection:'+digest(trace),'sha256':digest(trace)}
    service_id='mas-initial-service:'+binding['source_profile_id']
    fact={'schema_version':PRICE_FACT,'service_id':service_id,'service_version':ref['record_version'],
        'source_position':source['source_position'],'source_amount_field':source.get('source_amount_field','Mittel'),'net_basis':'net','currency':'EUR',
        'native_unit':source['native_unit'],'quantity_unit':source['quantity_unit'],'unit_net_price':source['price_lexeme'],
        'price_base_date':None,'price_region':None,'price_period_literal':str(context),'price_base_period':None,
        'price_date_state':'source_literal_only','source_scope_notes':['Exact original scopes retained by initial_installed_facts.original_source_cost_scope_ref; no new Source scope inferred.'],
        'source_observation_or_review_state':('source_observation' if slot.get('source_evidence') else 'released_source'),'review_binding_refs':proofs,
        'price_basis':'unknown','price_kind':'unit_service_price','billing':{'kind':'once','source_refs':raw_refs},
        'included_operations':['installation'],'excluded_operations':[],
        'unknown_operations':['scaffold_setup','scaffold_rental','scaffold_dismantling'],'source_refs':raw_refs}
    identity=binding['library_identity']
    release=binding.get('release_binding',{})
    normal3=release.get('schema_version')=='mas-canonical-native-record-binding/1.1'
    if normal3:
        subject_version=release['physical_specification_key']
        need(set(identity)=={'authority_namespace_id','permanent_object_id','database_version'} and
            subject_version.startswith('sha256:'),'INITIAL_LCC_EXACT_NORMAL3_PHYSICAL_SPECIFICATION_REQUIRED')
    else:
        subject_version=identity['option_version']

    use={'schema_version':SERVICE_USE,'service_id':service_id,'service_version':ref['record_version'],
        'use_id':'mas-initial-ledger-projection:'+digest({'record_ref':ref,'original_Use_ref':binding['qualified_Use_ref']}),
        'use_version':'1.0','allowed_event_kinds':['initial_installation'],'allowed_purposes':['main_lcc'],
        'operations':['installation'],'subject_conditions':[{'grain':'material_layer','permanent_ids':[
            {'id':identity['permanent_object_id'],'version':subject_version}]}],
        'required_conditions':[],'measurement_rule_ref':mapping_ref,'allowed_quantity_bases':['source_native_measured'],
        'qualification_state':'qualified_for_declared_use','missing_inputs':[],'source_refs':raw_refs}
    validate_record(fact,PRICE_FACT);validate_record(use,SERVICE_USE)
    return {'status':'prepared','resolved_service':{'price_fact':fact,'service_use':use,'qualification_refs':proofs,
        'source_evidence':copy.deepcopy(slot.get('source_evidence')), 'registered_source_refs':raw_refs,'relative_price_basis':{'time_basis':'relative_study_years','origin':'initial_installation',
            'treatment':'original_quote_as_research_year0_reference','comparability_decision':'accepted_for_declared_same_scope_research_use',
            'source_price_date':None,'source_price_period':None,'source_price_period_literal':str(context),'source_price_date_state':'source_literal_only'},
        'initial_installed_facts':{'schema_version':MARKER_SCHEMA,'source_family':'canonical_qualified_initial_installed_service_fields',
            'new_COL_Use_created':False,'mapping_ref':mapping_ref,'record_ref':copy.deepcopy(ref),
            'source_profile_id':binding['source_profile_id'],'original_Use_ref':copy.deepcopy(binding['qualified_Use_ref']),
            'permission_origin':'existing_qualified_initial_cost_facet_and_original_installed_service_kind',
            **({'research_estimate':copy.deepcopy(source['reference_recipe_estimate'])} if source.get('reference_recipe_estimate') else {}),
            **({'glazing_quote_research_condition':copy.deepcopy(source['glazing_quote_research_condition']),
                'glazing_quote_service_scope':'initial_installation_only'} if source.get('glazing_quote_research_condition') else {}),
            'price_fact_semantic_sha256':digest(fact),'service_use_semantic_sha256':digest(use),
            'validation_refs':[copy.deepcopy(v['validation_ref']) for v in slot['source_field_views']],
            'original_source_cost_scope_ref':{'record_ref':copy.deepcopy(ref),'source_profile_id':binding['source_profile_id'],
                'use_id':original['use_id'],'facet':'initial_cost','value_sha256':digest(source['included_scopes'])},
            'source_scaffold_inclusion_changed':False,
            'registered_identity':copy.deepcopy(identity),'original_release_binding':copy.deepcopy(release),
            'subject_version_semantics':'opaque_physical_specification_content_key' if normal3 else 'legacy_exact_option_version'}}}


PROJECT_REPEATED_WORK_SCHEMA='mas-project-repeated-installed-work/1.0'
PROJECT_REPEATED_WORK_RULE='mas-same-own-installed-work-at-qualified-replacement/1.0'


def source_stage_snapshot(data,binding):
    """Exact own Use metadata already loaded by explicit preparation; no raw reader."""
    from shared_evidence_pool_r1.normal3_library_r1 import physical_binding
    try:
        ref=binding['imported_record_ref'];pid=binding['source_profile_id'];uid=binding['qualified_Use_ref']['use_id']
        normal3=binding.get('release_binding',{}).get('schema_version')=='mas-canonical-native-record-binding/1.1'
        checked=physical_binding(ref,data,pid,uid,binding['canonical_slot_id'],normal3=normal3)
        need(all(checked[k]==binding[k] for k in ('library_identity','release_binding','qualified_Use_ref')),
            'LCC_REPEAT_OWN_SOURCE_BINDING_CHANGED')
        direct='material_identity' in data;uses=data['Uses'] if direct else data['technical_evidence']['selected_Uses']
        pairs=[(i,u) for i,u in enumerate(uses) if u['use_id']==uid];need(len(pairs)==1,'LCC_REPEAT_OWN_USE_NOT_UNIQUE')
        index,use=pairs[0];declarations={}
        for prefix,value in (('',use),('/original_own_Use_exact_copy',use.get('original_own_Use_exact_copy',{}))):
            for key in ('allowed_event_kinds','excluded_event_kinds','allowed_purposes','operations'):
                if key in value:declarations[prefix+'/'+key]=copy.deepcopy(value[key])
        return {'status':'prepared','record_ref':copy.deepcopy(ref),'source_profile_id':pid,'original_Use_ref':copy.deepcopy(binding['qualified_Use_ref']),
            'data_pointer':('/Uses/' if direct else '/technical_evidence/selected_Uses/')+str(index),
            'own_Use_value_sha256':digest(use),'stage_declarations':declarations}
    except (ValueError,KeyError,TypeError) as error:
        return {'status':'unavailable','reason_code':'LCC_REPEAT_OWN_SOURCE_SCOPE_NOT_ESTABLISHED:'+str(error)}


def _repeated_stage_problem(snapshot):
    if snapshot.get('status')!='prepared':return snapshot.get('reason_code','LCC_REPEAT_OWN_USE_STAGE_NOT_ESTABLISHED')
    for path,value in snapshot['stage_declarations'].items():
        if type(value) is not list or any(type(x) is not str for x in value):return 'LCC_REPEAT_SOURCE_STAGE_DECLARATION_UNSUPPORTED'
        key=path.rsplit('/',1)[-1]
        if key=='allowed_event_kinds' and 'replacement' not in value:return 'LCC_REPEAT_SOURCE_EXPLICIT_EVENT_EXCLUSION'
        if key=='excluded_event_kinds' and 'replacement' in value:return 'LCC_REPEAT_SOURCE_EXPLICIT_EVENT_EXCLUSION'
        if key=='allowed_purposes' and 'main_lcc' not in value:return 'LCC_REPEAT_SOURCE_PURPOSE_NOT_ESTABLISHED'
        if key=='operations' and 'installation' not in value:return 'LCC_REPEAT_SOURCE_INSTALLATION_NOT_PERMITTED'
    return None


REPEAT_CHOICE = 'repeat_initial_installation'


def repeated_installation_declaration(binding,data):
    """An option from exact source facts, never an adopted project condition."""
    from .terminal_source_contexts import at
    need(data.get('material_identity')==binding['library_identity'],'LCC_REPEAT_SOURCE_IDENTITY_CHANGED')
    uses=[u for u in data['Uses'] if u['use_id']==binding['qualified_Use_ref']['use_id']]
    need(len(uses)==1,'LCC_REPEAT_OWN_USE_NOT_UNIQUE')
    use=uses[0]
    need(use['source_profile_id']==binding['source_profile_id'] and use['canonical_slot_id']==binding['canonical_slot_id'],
        'LCC_REPEAT_OWN_USE_PROFILE_CHANGED')
    profile=at(data,use['profile_local_pointer']);cost=profile.get('complete_installed_service')
    need(type(cost) is dict and cost,'LCC_REPEAT_OWN_INSTALLED_SOURCE_REQUIRED')
    stages={}
    for prefix,row in (('',use),('/original_own_Use_exact_copy',use.get('original_own_Use_exact_copy',{}))):
        for key in ('allowed_event_kinds','excluded_event_kinds','allowed_purposes','operations'):
            if key in row:stages[prefix+'/'+key]=copy.deepcopy(row[key])
    problem=_repeated_stage_problem({'status':'prepared','stage_declarations':stages})
    need(problem is None,problem)
    return {'kind':REPEAT_CHOICE,**{k:copy.deepcopy(binding[k]) for k in
        ('imported_record_ref','qualified_Use_ref','library_identity')},
        'own_Use_value_sha256':digest(use),'cost_sha256':digest(cost),
        'source_refs':[copy.deepcopy(binding['imported_record_ref'])],
        'application_conditions':copy.deepcopy(use.get('source_use_conditions') or {}),
        'disclosure':'Project research assumption: the same quoted new installation is possible after removal. Source exclusions and separately priced receiving-surface repairs remain outside this quote; not a site verification.',
        'project_adopted':False}


def prepare_repeated_selection(selections,scope,binding,native,thickness,profile):
    from .preparation_bindings import _choice,selection_target
    rows=[r for r in selections if type(r) is dict and (r.get('selection') or {}).get('kind')==REPEAT_CHOICE]
    if not rows:return None
    try:
        need(len(rows)==1,'LCC_REPEAT_PROJECT_CHOICE_NOT_UNIQUE')
        target=selection_target(scope,binding,native,thickness)
        choice,declaration=_choice(rows[0],target)
        need(choice.get('same_installed_work_confirmed') is True and choice.get('receiving_conditions_confirmed') is True,
            'LCC_REPEAT_EXPLICIT_RECEIVING_CONDITIONS_REQUIRED')
        need(declaration['cost_sha256']==digest(profile['complete_installed_service']),
            'LCC_REPEAT_OWN_QUOTE_CHANGED')
        return {'status':'prepared','envelope':copy.deepcopy(rows[0]),'target':target}
    except (KeyError,TypeError,ValueError) as error:
        return {'status':'unavailable','reason_code':'LCC_REPEAT_PROJECT_CHOICE:'+str(error)}


def _project_repeated_shapes(original,plan):
    """A local project-derived Use; original Source/initial bytes remain unchanged."""
    key=digest(plan);fact=copy.deepcopy(original['price_fact']);use=copy.deepcopy(original['service_use'])
    identity='mas-project-repeated-work:'+key
    fact['service_id']=identity;use.update(service_id=identity,use_id=identity,use_version='1.0',
        allowed_event_kinds=['replacement'],measurement_rule_ref={'record_id':identity,'sha256':key})
    return fact,use


def _project_repeated_source_eligible(resolved):
    from .canonical_lcc_contracts import initial_literal_reference_eligible
    from .lifecycle_event_scope import SUBSTRATE,REPLACEMENT
    try:
        marker=resolved['project_repeated_work'];original=marker['original_initial_service'];plan=marker['project_binding']
        if (original.get('initial_installed_facts') or {}).get('glazing_quote_research_condition') is not None:return False
        if (marker['schema_version']!=PROJECT_REPEATED_WORK_SCHEMA or marker['rule_version']!=PROJECT_REPEATED_WORK_RULE
            or marker['new_COL_Use_created'] is not False or marker['derived_use_kind']!='project_repeated_same_own_work'
            or marker['binding_sha256']!=digest(plan) or marker['original_initial_service_sha256']!=digest(original)):
            return False
        initial={'project_fields':{'kind':'initial_installation'},'owner_binding':{'event_year':'0'}}
        initial_line={'purpose':'main_lcc','operations':['installation']}
        if not initial_literal_reference_eligible(original,initial,initial_line):return False
        if original['price_fact']['source_observation_or_review_state']=='source_observation' and not provisional_initial_source_eligible(original):return False
        fact,use=_project_repeated_shapes(original,plan)
        if resolved['price_fact']!=fact or resolved['service_use']!=use:return False
        if any(resolved.get(k)!=original.get(k) for k in ('qualification_refs','registered_source_refs','source_evidence')):return False
        base=original['initial_installed_facts'];stage=plan['own_source_stage']
        if 'project_adoption' in plan:
            from .preparation_bindings import _choice
            adoption=plan['project_adoption'];choice,declaration=_choice(adoption['envelope'],adoption['target'])
            target=adoption['target']
            return (adoption['status']=='prepared' and choice['kind']==REPEAT_CHOICE
                and choice['same_installed_work_confirmed'] is True and choice['receiving_conditions_confirmed'] is True
                and target['scope']==plan['scope'] and target['canonical_slot_id']==plan['object_token']
                and target['imported_record_ref']==stage['record_ref']==base['record_ref']
                and target['qualified_Use_ref']==stage['original_Use_ref']==base['original_Use_ref']
                and stage['source_profile_id']==base['source_profile_id']
                and stage['own_Use_value_sha256']==declaration['own_Use_value_sha256']
                and _repeated_stage_problem(stage) is None and fact['quantity_unit']==plan['quantity']['unit']
                and fact['quantity_unit'] in ('m2','m3') and fact['currency']=='EUR' and fact['net_basis']=='net'
                and fact['source_amount_field']=='Mittel' and fact['billing']['kind']=='once' and fact['price_kind']=='unit_service_price'
                and use['operations']==['installation'] and use['allowed_purposes']==['main_lcc']
                and use['required_conditions']==original['service_use']['required_conditions']==[])
        decl=plan['project_declaration']
        return (stage['record_ref']==base['record_ref'] and stage['source_profile_id']==base['source_profile_id']
            and stage['original_Use_ref']==base['original_Use_ref'] and _repeated_stage_problem(stage) is None
            and decl['render_substrate_assumption']==SUBSTRATE and decl['exterior_replacement_extent']==REPLACEMENT
            and plan['accepted_model_ref']==decl['accepted_model_ref'] and plan['declaration_ref']==decl['declaration_ref']
            and plan['object_token']=='external_wall_exterior_finish' and plan['quantity']['unit']=='m2'
            and fact['quantity_unit'] in ('m2','m²') and fact['currency']=='EUR' and fact['net_basis']=='net'
            and fact['source_amount_field']=='Mittel' and fact['billing']['kind']=='once' and fact['price_kind']=='unit_service_price'
            and use['operations']==['installation'] and use['allowed_purposes']==['main_lcc']
            and use['required_conditions']==original['service_use']['required_conditions']==[])
    except (KeyError,TypeError,ValueError):return False


def project_repeated_service_eligible(resolved,context,event,binding,line):
    """Repeat the exact project/event/quantity proof at the original kernel gate."""
    if not _project_repeated_source_eligible(resolved):return False
    try:
        plan=resolved['project_repeated_work']['project_binding'];token=plan['object_token']
        if (event['project_fields']['kind']!='replacement' or line['purpose']!='main_lcc'
            or line['operations']!=['installation'] or line['object_tokens']!=[token]
            or line['quantity']!=plan['quantity'] or context['frozen_input_ref']!=plan['frozen_input_ref']
            or context['object_bindings'][token]!=plan['subject']):return False
        rows=[x for x in plan['events'] if x['physical_event_id']==event['event_id']
            and x['event_year']==binding['event_year'] and x['shared_schedule_event_id']==binding.get('shared_schedule_event_id')]
        if len(rows)!=1 or not 0<number(rows[0]['event_year'])<50:return False
        shared=binding['_shared_replacement_row'];row=rows[0]
        return (shared['removed_batches'].get(token)==row['outgoing_batch_id']
            and shared['installed_batches'].get(token)==row['installed_batch_id']
            and binding['quantity_bindings'][line['line_id']]['measurement_basis']=='source_native_measured'
            and {k:binding['quantity_bindings'][line['line_id']][k] for k in ('value','unit')}==plan['quantity'])
    except (KeyError,TypeError,ValueError):return False


def _legacy_project_repeated_work(prepared,task,objects,initial):
    """One own qualified installed work, explicitly repeated on its real schedule."""
    from .lifecycle_event_scope import SUBSTRATE,REPLACEMENT,EXT
    from .canonical_lcc_contracts import SUBJECT
    from .canonical_lcc_preparation import native_quantity_candidate
    slot=next((x for x in prepared['slots'] if x['slot_id']==EXT),None)
    if slot is None:return {},{}
    decl=task.get('project_event_scope') or {};problem=None
    if decl.get('exterior_replacement_extent')!=REPLACEMENT:problem='LCC_REPEAT_FULL_RENDER_SCOPE_NOT_ADOPTED'
    elif decl.get('render_substrate_assumption')!=SUBSTRATE:problem='LCC_REPEAT_SUBSTRATE_RESEARCH_ASSUMPTION_NOT_ADOPTED'
    elif slot['dimension_comparison']['status']!='applicable':problem='LCC_REPEAT_CURRENT_SOURCE_DIMENSION_NOT_APPLICABLE'
    stage=objects[EXT].get('project_source_stage') or {}
    problem=problem or _repeated_stage_problem(stage)
    if problem:return {},{EXT:problem}
    originals=[v for v in initial.values() if (v.get('initial_installed_facts') or {}).get('record_ref')==slot['binding']['imported_record_ref']
        and v['initial_installed_facts'].get('source_profile_id')==slot['binding']['source_profile_id']
        and v['initial_installed_facts'].get('original_Use_ref')==slot['binding']['qualified_Use_ref']]
    if len(originals)!=1:return {},{EXT:'LCC_REPEAT_EXACT_OWN_INSTALLED_WORK_NOT_UNIQUE'}
    original=originals[0];unit=original['price_fact']['quantity_unit']
    if unit not in ('m2','m²'):return {},{EXT:'LCC_REPEAT_OWN_NATIVE_BILLING_UNIT_UNSUPPORTED'}
    schedule=slot['ENV_input']['replacement_schedule'];events=[]
    for pack in task['workpacks']:
        if EXT not in pack['objects']:continue
        if set(pack['objects'])!={EXT} or not 0<number(str(pack['event']['year']))<50:
            return {},{EXT:'LCC_REPEAT_RETAINED_INSULATION_EVENT_SCOPE_CHANGED'}
        found=[x for x in schedule.get('events') or [] if x['year']==pack['event']['year']
            and x['retired_cohort_id']==pack['outgoing_batch_ids'][EXT]]
        if len(found)!=1:return {},{EXT:'LCC_REPEAT_EXACT_SHARED_SCHEDULE_BATCH_NOT_BOUND'}
        events.append({'physical_event_id':'lcc-frozen-project-event:'+digest({'freeze':task['freeze_ref'],'kind':'replacement','year':pack['event']['year']}),
            'event_year':str(pack['event']['year']),'shared_schedule_event_id':pack['token'],
            'outgoing_batch_id':found[0]['retired_cohort_id'],'installed_batch_id':found[0]['replacement_cohort_id']})
    if not events:return {},{}
    quantity=native_quantity_candidate(task,[EXT],unit)
    plan={'scope':copy.deepcopy(prepared['scope']),'accepted_model_ref':copy.deepcopy(decl['accepted_model_ref']),
        'project_declaration':copy.deepcopy(decl),'declaration_ref':copy.deepcopy(decl['declaration_ref']),
        'frozen_input_ref':copy.deepcopy(task['frozen_input_ref']),'own_source_stage':copy.deepcopy(stage),
        'object_token':EXT,'subject':{k:copy.deepcopy(v) for k,v in objects[EXT]['subject'].items() if k in SUBJECT['properties']},
        'quantity':quantity,'native_quantity_observation':copy.deepcopy(slot['native_quantity']['area']),
        'events':events,'extra_preparation':'not_assumed_or_priced_under_explicit_project_research_assumption'}
    fact,use=_project_repeated_shapes(original,plan);value=copy.deepcopy(original)
    value.pop('initial_installed_facts',None);value.update(price_fact=fact,service_use=use,project_repeated_work={
        'schema_version':PROJECT_REPEATED_WORK_SCHEMA,'rule_version':PROJECT_REPEATED_WORK_RULE,
        'derived_use_kind':'project_repeated_same_own_work','new_COL_Use_created':False,
        'original_initial_service':copy.deepcopy(original),'original_initial_service_sha256':digest(original),
        'project_binding':plan,'binding_sha256':digest(plan)})
    if not _project_repeated_source_eligible(value):return {},{EXT:'LCC_REPEAT_EXACT_INITIAL_WORK_PROJECTION_NOT_QUALIFIED'}
    return {'project-repeated-work:'+digest(plan):value},{}


def prepare_project_repeated_work(prepared,task,objects,initial):
    from .canonical_lcc_contracts import SUBJECT
    from .canonical_lcc_preparation import native_quantity_candidate
    repeated,gaps=_legacy_project_repeated_work(prepared,task,objects,initial)
    for slot in prepared['slots']:
        token=slot['slot_id'];adoption=slot.get('replacement_installation_selection')
        if adoption is None:continue
        packs=[p for p in task['workpacks'] if token in p['objects']]
        if not packs:continue
        # An explicit replacement choice supersedes only this slot's legacy recipe.
        repeated={k:v for k,v in repeated.items() if v['project_repeated_work']['project_binding']['object_token']!=token}
        try:
            need(adoption.get('status')=='prepared',adoption.get('reason_code','LCC_REPEAT_PROJECT_CONDITIONS_REQUIRED'))
            from .preparation_bindings import _choice
            choice,declaration=_choice(adoption['envelope'],adoption['target'])
            need(choice['same_installed_work_confirmed'] is True and choice['receiving_conditions_confirmed'] is True,
                'LCC_REPEAT_EXPLICIT_RECEIVING_CONDITIONS_REQUIRED')
            need(slot['dimension_comparison']['status']=='applicable','LCC_REPEAT_CURRENT_SOURCE_DIMENSION_NOT_APPLICABLE')
            stage=objects[token].get('project_source_stage') or {}
            problem=_repeated_stage_problem(stage);need(problem is None,problem)
            need(stage['own_Use_value_sha256']==declaration['own_Use_value_sha256'],'LCC_REPEAT_OWN_USE_CHANGED')
            originals=[v for v in initial.values() if (v.get('initial_installed_facts') or {}).get('record_ref')==slot['binding']['imported_record_ref']
                and v['initial_installed_facts'].get('source_profile_id')==slot['binding']['source_profile_id']
                and v['initial_installed_facts'].get('original_Use_ref')==slot['binding']['qualified_Use_ref']]
            need(len(originals)==1,'LCC_REPEAT_EXACT_OWN_INSTALLED_WORK_NOT_UNIQUE')
            original=originals[0];unit=original['price_fact']['quantity_unit']
            need(original['initial_installed_facts'].get('glazing_quote_research_condition') is None,QUOTE_REPLACEMENT_GAP)
            need(unit in ('m2','m3'),'LCC_REPEAT_OWN_NATIVE_BILLING_UNIT_UNSUPPORTED')
            schedule=slot['ENV_input']['replacement_schedule'];events=[]
            for pack in packs:
                need(0<number(str(pack['event']['year']))<50,'LCC_REPEAT_EVENT_OUTSIDE_STUDY')
                found=[e for e in schedule.get('events') or [] if e['year']==pack['event']['year'] and e['retired_cohort_id']==pack['outgoing_batch_ids'][token]]
                need(len(found)==1,'LCC_REPEAT_EXACT_SHARED_SCHEDULE_BATCH_NOT_BOUND')
                events.append({'physical_event_id':'lcc-frozen-project-event:'+digest({'freeze':task['freeze_ref'],'kind':'replacement','year':pack['event']['year']}),
                    'event_year':str(pack['event']['year']),'shared_schedule_event_id':pack['token'],
                    'outgoing_batch_id':found[0]['retired_cohort_id'],'installed_batch_id':found[0]['replacement_cohort_id']})
            plan={'scope':copy.deepcopy(prepared['scope']),'project_adoption':copy.deepcopy(adoption),
                'frozen_input_ref':copy.deepcopy(task['frozen_input_ref']),'own_source_stage':copy.deepcopy(stage),
                'object_token':token,'subject':{k:copy.deepcopy(v) for k,v in objects[token]['subject'].items() if k in SUBJECT['properties']},
                'quantity':native_quantity_candidate(task,[token],unit),'events':events,
                'native_quantity_observation':copy.deepcopy(slot['native_quantity']['area' if unit=='m2' else 'volume']),
                'extra_preparation':'not_assumed_or_priced_under_explicit_project_research_assumption'}
            fact,use=_project_repeated_shapes(original,plan);value=copy.deepcopy(original)
            value.pop('initial_installed_facts',None)
            value.update(price_fact=fact,service_use=use,project_repeated_work={
                'schema_version':PROJECT_REPEATED_WORK_SCHEMA,'rule_version':PROJECT_REPEATED_WORK_RULE,
                'derived_use_kind':'project_repeated_same_own_work','new_COL_Use_created':False,
                'original_initial_service':copy.deepcopy(original),'original_initial_service_sha256':digest(original),
                'project_binding':plan,'binding_sha256':digest(plan)})
            need(_project_repeated_source_eligible(value),'LCC_REPEAT_EXACT_INITIAL_WORK_PROJECTION_NOT_QUALIFIED')
            repeated['project-repeated-work:'+digest(plan)]=value;gaps.pop(token,None)
        except (KeyError,TypeError,ValueError) as error:gaps[token]=str(error)
    return repeated,gaps


def attach_project_repeated_work(output,task,objects,repeated):
    """Use the existing event/quantity preparer; never the removal-record codec."""
    if not repeated:return
    from .canonical_lcc_preparation import prepare_events,native_line_binding
    from .canonical_lcc_family import _token
    proposed=prepare_events(task=task,objects=objects,services=repeated,bound_token=_token)
    for candidate in proposed['event_set']['events']:
        if candidate['project_fields']['kind']!='replacement':continue
        events=[e for e in output['event_set']['events'] if e['event_id']==candidate['event_id']]
        need(len(events)==1,'LCC_REPEAT_ORIGINAL_EVENT_NOT_UNIQUE');event=events[0]
        for line in candidate['project_fields']['services']:
            if line['operations']!=['installation']:continue
            overlaps=[x for x in event['project_fields']['services'] if 'installation' in x['operations'] and set(x['object_tokens'])&set(line['object_tokens'])]
            if overlaps:
                need(len(overlaps)==1 and overlaps[0]==line,'LCC_REPEAT_INSTALLATION_OVERLAPPING_EXISTING_CHARGE')
                continue
            service=repeated[line['service_token']]
            native=native_line_binding(task,line=line,service=service,qualification={},event_kind='replacement',event_ref=task['frozen_input_ref'],scaffolding=None)
            need(native is not None,'LCC_REPEAT_EXACT_NATIVE_BILLING_QUANTITY_NOT_BOUND')
            fields=event['project_fields'];pack=next(p for p in task['workpacks'] if p['token']==fields['schedule_event_token'])
            binding=event.setdefault('owner_binding',{'physical_event_id':event['event_id'],'event_year':str(pack['event']['year']),
                'frozen_input_ref':copy.deepcopy(task['frozen_input_ref']),'source_refs':[copy.deepcopy(task['frozen_input_ref'])],
                'quantity_bindings':{},'coverage_bindings':{},'condition_bindings':{},'companion_rule_bindings':{},
                'shared_schedule_event_id':fields['schedule_event_token']})
            binding['quantity_bindings'][line['line_id']]=native['measurement'];binding['coverage_bindings'][line['line_id']]=native['coverage']
            binding['condition_bindings'][line['line_id']]={'use_id':service['service_use']['use_id'],'use_version':service['service_use']['use_version'],'conditions':{}}
            fields['services'].append(copy.deepcopy(line));output['resolved_services'][line['service_token']]=copy.deepcopy(service)
            for token in line['object_tokens']:
                gap='LCC_QUALIFIED_SERVICE_MISSING:replacement:'+token+':installation'
                output['missing_inputs']=[x for x in output['missing_inputs'] if x!=gap]
