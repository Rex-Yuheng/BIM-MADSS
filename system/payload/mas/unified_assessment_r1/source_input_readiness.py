"""Import-time source-input projection; no quantities, kernels or admission."""
from copy import deepcopy
import json

from .canonical_env_evaluator import canonical,digest,pending_terminal_scenarios
from .canonical_preparation import _normalize_service_life
from .component_preparation import native_factors
from .canonical_initial_source import normalize_initial_cost_source
from .canonical_source_fields import read_selected_facets
from .canonical_source_env import _SELECTIONS,_nodes
from shared_evidence_pool_r1.normal3_library_r1 import physical_binding

SCHEMA='mas-source-input-readiness/1.0'
VERSION='mas-import-source-input-projection/1.11'
USER_RULE='mas-user-material-normalized-record/1.0'


class _PreparedFacts:
    """Reuse the original field reader over this import's validated records/index."""
    def __init__(self,package):
        self.records={};self.fields={};self.uses=[]
        package_identity=json.loads(package.identity)
        for prepared in package.records:
            row=json.loads(prepared.raw);identity=json.loads(prepared.identity)
            ref={key:identity[key] for key in ('producer_domain','source_schema_version','permanent_id','record_version')}
            ref['sha256']=digest(row)
            self.records[digest(ref)]={'record_ref':ref,'row':row,'raw':prepared.raw,'validation':json.loads(prepared.validation_raw),
                'validation_ref':{'bytes':len(prepared.validation_raw),'sha256':digest(json.loads(prepared.validation_raw))}}
        for raw in package.index_rows:
            row=json.loads(raw)
            if row['kind']=='field':self.fields.setdefault(digest(row['record_ref']),[]).append(row)
            elif row['kind']=='Use':self.uses.append(row)
        self.package_ref={key:package_identity[key] for key in ('producer_domain','package_id','package_version')}
        reviews = json.loads(package.reviews_raw)
        self.preparation_metadata=reviews.get('preparation_contexts')
        self.terminal_metadata = {}
        if 'terminal_environment' in reviews:
            self.terminal_metadata = {'terminal_environment': reviews['terminal_environment'],
                'reviews_ref': {'sha256': digest(reviews), 'bytes': len(package.reviews_raw)},
                'terminal_record_refs': {v['row']['record_id']: v['record_ref'] for v in self.records.values()}}
        from shared_evidence_pool_r1.material_identity_projection import member
        manifest=json.loads(package.manifest_raw);attachment=member(manifest)
        self.preparation_projection=None
        if attachment is not None:
            raw=next(raw for item,raw in package.members if json.loads(item)==attachment)
            self.preparation_projection={'manifest':manifest,'attachment':attachment,'raw':raw}
        from .project_source_choices import DeclarationReader
        self.declarations=DeclarationReader(self,[(self.package_ref,[v['record_ref'] for v in self.records.values()])])
    def preparation_contexts(self,package_ref):
        if package_ref!=self.package_ref:raise ValueError('SOURCE_INPUT_PACKAGE_CHANGED')
        return {'metadata':self.preparation_metadata,'identity_projection':self.preparation_projection, **self.terminal_metadata}
    def preparation_identity_record(self,ref):
        return deepcopy(self.records[digest(ref)]['row'])
    def get_record(self,ref):
        item=self.records[digest(ref)]
        if ref['source_schema_version']!=USER_RULE:raise ValueError('SOURCE_INPUT_READINESS_RECORD_FAMILY_NOT_SUPPORTED')
        return {'record_ref':deepcopy(ref),'data':deepcopy(item['row']['data']),'validation_ref':deepcopy(item['validation_ref']),
            'evidence_maturity':'user_provided','formal_review_status':'not_independently_verified'}
    def lookup_fields(self,ref,*,source_profile_id,use_id,facet):
        return [deepcopy(row) for row in self.fields.get(digest(ref),[]) if row['source_profile_id']==source_profile_id
            and row['use_id']==use_id and row['facet']==facet]
    def read_fields(self,ref,requests):
        from shared_evidence_pool_r1.user_material_package_r1 import read_user_fields
        item=self.records[digest(ref)];wrapper={'mode_id':'material_mode',**ref}
        loaded={'record_ref':wrapper,'raw':item['raw'],'record':item['row'],'validation':item['validation'],
            'validation_ref':item['validation_ref'],'field_index':self.fields.get(digest(ref),[])}
        return [dict(view,record_ref=deepcopy(ref)) for view in
            read_user_fields(wrapper,load_record=lambda selected:loaded,requests=requests)]


def _state(reasons,**extra):
    return {'status':'source_gaps' if reasons else 'source_inputs_normalizable',
        'reason_codes':list(dict.fromkeys(reasons)),**extra}


def _source_declarations(provider,binding):
    """Report readable offers without creating a project choice or quantity."""
    reader=provider.declarations;package=reader.package(provider.package_ref)
    rows=[];gaps=[]
    try:
        for offer in reader.record_offers(binding):
            ref,declaration=offer
            rows.append({'kind':declaration['kind'],'status':'prepared_not_adopted','declaration_ref':deepcopy(ref),
                'declaration_sha256':digest(declaration),'project_adopted':False,'actual_quantity_created':False})
    except (ValueError,KeyError,TypeError) as error:
        gaps.append({'entry_id':'record-terminal-reference','domain':'ENV','reason':str(error),'responsibility':'MAS_or_source_binding_requires_diagnosis'})
    for entry in package.entries.values() if package is not None else []:
        if (entry['record_sha256']!=binding['imported_record_ref']['sha256'] or
            entry['source_profile_id']!=binding['source_profile_id'] or
            entry['use_id']!=binding['qualified_Use_ref']['use_id']):continue
        ref={'package_ref':provider.package_ref,'entry_id':entry['entry_id'],'source_binding':binding}
        try:
            declaration=reader.read(ref)
            rows.append({'kind':declaration['kind'],'status':'prepared_not_adopted','declaration_ref':deepcopy(ref),
                'declaration_sha256':digest(declaration),'project_adopted':False,'actual_quantity_created':False})
        except (ValueError,KeyError,TypeError) as error:
            gaps.append({'entry_id':entry['entry_id'],'domain':'initial_installation' if entry['kind'] in ('signed_net','glazing_quote_area_research') else 'ENV',
                'reason':str(error),'responsibility':'MAS_or_source_binding_requires_diagnosis'})
    return rows,gaps


def _conditional_readiness(domain):
    # A readable source offer resolves only its declared input, not unrelated gaps.
    supported={
        'research_net_price':{'QUALIFIED_EFFECTIVE_NET_BASIS_NOT_DECLARED'},
        'glazing_quote_area_research':{'SOURCE_GLAZING_QUOTE_AREA_BAND_NOT_DECLARED'},
        'bounded_recipe_research':{'MULTI_SOURCE_QUANTITIES_AND_COMMON_METHOD_REQUIRED',
            'AT_LEAST_ONE_APPLICABLE_C_MODULE_REQUIRED'},
        'terminal_scenario':{'SOURCE_MODULE_SCENARIO_SELECTION_REQUIRED:C3',
            'SOURCE_MODULE_SCENARIO_SELECTION_REQUIRED:C4','AT_LEAST_ONE_APPLICABLE_C_MODULE_REQUIRED'},
        'design_dry_product_mass':set(),
        'source_terminal_reference':{'EXACT_C3_C4_PROCESS_RELATION_AND_SCENARIO_SELECTION_UNAVAILABLE'},
        'energy_recovery_reference':{'EXACT_C3_C4_PROCESS_RELATION_AND_SCENARIO_SELECTION_UNAVAILABLE'},
        'declared_terminal_route':{'EXACT_C3_C4_PROCESS_RELATION_AND_SCENARIO_SELECTION_UNAVAILABLE',
            'SOURCE_MODULE_SCENARIO_SELECTION_REQUIRED:C3','SOURCE_MODULE_SCENARIO_SELECTION_REQUIRED:C4',
            'AT_LEAST_ONE_APPLICABLE_C_MODULE_REQUIRED'},
    }
    covered=set().union(*(supported[row['kind']] for row in domain['source_declarations']))
    domain['conditional_reason_codes']=[code for code in domain['reason_codes'] if code in covered]
    remaining=[code for code in domain['reason_codes'] if code not in covered]
    domain['remaining_source_reason_codes']=remaining
    domain['readiness']='source_or_reader_gap' if remaining or domain['source_declaration_gaps'] else (
        'project_selection_required' if domain['project_selection_required'] else 'model_inputs_required')
    if domain['readiness']=='project_selection_required':domain['status']='project_selection_required'


def _summarize_use(provider,index):
    ref=index['record_ref']
    data=provider.records[digest(ref)]['row']['data']
    native=physical_binding(ref,data,index['source_profile_id'],index['use_id'],index['canonical_slot_id'])
    binding={key:native[key] for key in ('imported_record_ref','source_profile_id',
        'canonical_slot_id','qualified_Use_ref','library_identity')}
    try:
        terminal = provider.declarations.terminal_environment(binding)
        profile,use,views=read_selected_facets(provider,binding,terminal=terminal)
        factor_rows={};reasons=[]
        flow=None
        try:
            from .canonical_preparation import package_environment_projection
            projected = package_environment_projection(terminal) if terminal is not None else None
            factor_inputs,flow=native_factors(profile,binding,None,projected=projected)
        except (ValueError,KeyError,TypeError,IndexError) as error:
            factor_inputs={module:{'status':'unavailable','reason':str(error)} for module in ('A1-A3','C3','C4','D')}
        for module in ('A1-A3','C3','C4','D'):
            factor=factor_inputs[module]
            factor_rows[module]={'status':factor['status'],'reason':factor.get('reason')}
            native=factor.get('source_native_projection') or factor.get('source_field') or {}
            factor_rows[module]['source_impact_unit_conflicts']=deepcopy(native.get('source_impact_unit_conflicts',[]))
        if factor_rows['A1-A3']['status']!='available':reasons.append(factor_rows['A1-A3']['reason'] or 'SOURCE_A1_A3_INPUT_NOT_NORMALIZABLE')
        selected_C=(terminal['entry']['selected_C_modules'] if terminal is not None else
                    [m for m in ('C3','C4') if factor_rows[m]['status']=='available'])
        if not selected_C:
            reasons.extend(factor_rows[m]['reason'] for m in ('C3','C4') if factor_rows[m]['reason'])
            reasons.append('AT_LEAST_ONE_APPLICABLE_C_MODULE_REQUIRED')
        elif terminal is None and len(selected_C)==1:
            reasons.extend(pending_terminal_scenarios(factor_rows,selected_C,{}))
        elif terminal is None and len(selected_C)==2 and not any('fixed_recipe' in row for row in factor_inputs.values()):
            from .typed_source_inputs import declared_terminal_coverage
            declared=declared_terminal_coverage(profile.get('bounded_ENV',{}))
            if not (declared.get('selected_C_modules')==selected_C and declared.get('process_relationship')=='distinct'):
                reasons.append('EXACT_C3_C4_PROCESS_RELATION_AND_SCENARIO_SELECTION_UNAVAILABLE')
        life=_normalize_service_life(use.get('service_life') or {})
        if (life['value_kind']=='unknown' or life['value_kind']=='lower_bound_inclusive_years' and life['minimum_years']<50):
            reasons.append('SOURCE_LIFETIME_DOES_NOT_DETERMINE_REPLACEMENT_WINDOW')
        env=_state(reasons,module_source_inputs=factor_rows,
            external_requirements=['Frozen native quantity and qualified conversion','Exact native specification/application and Use conditions',
                'Saved50-year method/scenario; original shared MAS schedule'],
            B4_owner='MAS_shared_schedule_and_kernel_not_imported_total')
        entry = terminal['entry'] if terminal is not None else {}
        from .canonical_preparation import package_initial_net_context
        net = package_initial_net_context(profile, binding, terminal) if terminal is not None else None
        try:cost=normalize_initial_cost_source(profile, effective_net_context=net)
        except (ValueError,KeyError,TypeError,IndexError) as error:
            cost={'status':'unknown','reason_codes':[str(error)]}
        recipe = cost.get('source_input_status') == 'reference_recipe_quote_available'
        cost_reasons=list(cost.get('reason_codes',[])) if cost['status']!='prepared' and not recipe else []
        from .canonical_preparation import GLAZING_QUOTE_AREA_BAND
        quote = profile.get('complete_installed_service') or {}
        if (binding['canonical_slot_id']=='window_glazing' and not entry.get('initial_glazing_net_area')
                and GLAZING_QUOTE_AREA_BAND in quote
                and quote[GLAZING_QUOTE_AREA_BAND] in (None, {'minimum':None, 'maximum':None})):
            cost_reasons.append('SOURCE_GLAZING_QUOTE_AREA_BAND_NOT_DECLARED')
        if cost['status']=='prepared' and cost['source'].get('price_context') in (None,''):
            cost_reasons.append('INITIAL_LCC_SOURCE_PRICE_CONTEXT_NOT_DECLARED')
        initial=_state(cost_reasons,
            scope='initial_installation_source_quote_only',external_requirements=['Actual native billing quantity and installation event',
                'Saved economic scenario and qualified service applicability'],
            full_lifecycle_cost_status='not_assessed_requires_original_event_service_coverage',
            lifecycle_external_requirements=['Replacement/maintenance/removal/disposal Uses and actual event coverage',
                'Shared facade quantity, scaffold kit/weeks and deduplication where applicable'])
        if recipe:
            initial.update(source_quote_kind='fixed_reference_recipe_not_single_Mittel',
                source_reference_quote=deepcopy(cost['reference_recipe_quote']),
                project_binding_status='required', actual_project_qualified=False,
                external_requirements=deepcopy(cost['project_requirements']))
        declarations,declaration_gaps=_source_declarations(provider,binding)
        for domain,kinds in ((env,{'design_dry_product_mass','bounded_recipe_research','terminal_scenario','source_terminal_reference','energy_recovery_reference','declared_terminal_route'}),
                             (initial,{'research_net_price','glazing_quote_area_research'})):
            offered=[r for r in declarations if r['kind'] in kinds]
            domain['source_declarations']=offered
            domain['project_selection_required']=bool(offered) or (domain is initial and recipe
                and not entry.get('initial_fixed_recipe_quote'))
            domain['project_adopted']=False
            name='ENV' if domain is env else 'initial_installation'
            domain['source_declaration_gaps']=[deepcopy(gap) for gap in declaration_gaps if gap['domain']==name]
            _conditional_readiness(domain)
        env['native_quantity_required']=deepcopy(flow)
        env['quantity_status']='model_mass_required' if flow and flow['unit'] in ('kg','t') else 'model_quantity_required'
        rule = entry.get('quantity_rule')
        if rule is not None:
            env['quantity_status'] = 'requires_matching_quantity_or_evidence'
            env['quantity_requirements'] = {
                'physical_state':rule['physical_state'], 'conditions':deepcopy(rule['required_conditions']),
                'routes':deepcopy(rule['routes']), 'input_units':deepcopy(rule['input_units']), 'source':deepcopy(rule['source'])}
        social=profile.get('source_SOC')
        social_views=[v for v in views if v.get('availability')=='present' and v.get('binding',{}).get('field_pointer','').endswith('/source_SOC') and v.get('value')]
        soc={'status':'declared_source_field_present' if social and social_views else 'source_gaps',
            'reason_codes':[] if social and social_views else ['SOURCE_SOC_FACTS_NOT_DECLARED_IN_QUALIFIED_FIELD_SCOPE'],
            'external_requirements':['Actual component/assembly/project applicability; no SOC score or compliance conclusion']}
        for name,domain in (('environment',env),('initial_cost',initial),('social',soc)):
            domain['findings']=[{'code':code,'record_ref':deepcopy(ref),'source_profile_id':index['source_profile_id'],
                'use_id':index['use_id'],'json_pointers':deepcopy(profile.get('qualified_facet_pointers',{}).get(name,[]))}
                for code in domain['reason_codes']]
        evidence=profile.get('bounded_ENV') or {}
        selected_aliases=[{'selection_field':key,'relative_pointer':path,
            'exact_selected_official_UUID':node['exact_selected_official_UUID'],'native_version':node.get('native_version')}
            for key in _SELECTIONS if type(evidence.get(key)) is dict for path,node in _nodes(evidence[key])
            if type(node.get('exact_selected_official_UUID')) is str]
        return {'source_profile_id':index['source_profile_id'],'use_id':index['use_id'],'canonical_slot_id':index['canonical_slot_id'],
            'domains':{'ENV':env,'initial_installation':initial,'SOC':soc},
            'normalization_hints':{'selected_field_names':[key for key in _SELECTIONS if key in evidence],
                'explicit_selected_alias_declarations':selected_aliases,
                'SOC_inside_physical_facet':bool(profile.get('physical_profile',{}).get('source_SOC')) and not bool(social)},
            'field_refs':[{'record_ref':v['record_ref'],'binding':v['binding'],'validation_ref':v['validation_ref']} for v in views]}
    except (ValueError,KeyError,TypeError,IndexError) as error:
        reason=str(error)
        return {'source_profile_id':index['source_profile_id'],'use_id':index['use_id'],'canonical_slot_id':index['canonical_slot_id'],
            'domains':{name:{'status':'source_gaps','reason_codes':[reason],'external_requirements':['Original explicit Analyze still checks native/project applicability']}
                for name in ('ENV','initial_installation','SOC')},'field_refs':[]}


def summarize_prepared_source_inputs(package):
    """Project each exact Use once from normalized import facts; never reopen ZIP."""
    provider=_PreparedFacts(package);rows=[];counts={domain:{} for domain in ('ENV','initial_installation','SOC')}
    uses_by_record={}
    for row in provider.uses:uses_by_record.setdefault(digest(row['record_ref']),[]).append(row)
    for key,item in provider.records.items():
        seen=set();uses=[]
        for index in uses_by_record.get(key,[]):
            signature=(index['source_profile_id'],index['use_id'],index['canonical_slot_id'])
            if signature in seen:continue
            seen.add(signature);uses.append(_summarize_use(provider,index))
        domains={}
        for domain in counts:
            states={use['domains'][domain]['status'] for use in uses}
            state=next(iter(states)) if len(states)==1 else 'mixed_per_Use' if states else 'not_checked'
            counts[domain][state]=counts[domain].get(state,0)+1;domains[domain]=state
        rows.append({'record_ref':item['record_ref'],'status_by_domain':domains,'Use_count':len(uses),'Uses':uses,
            'reason_codes':[] if uses else ['SOURCE_PROFILE_USE_NOT_PRESENT_IN_IMPORTED_INDEX'],
            'selection_required':len(uses)>1})
    return {'schema_version':SCHEMA,'projection_version':VERSION,'status':'import_time_source_projection',
        'package_ref':provider.package_ref,'record_count':len(rows),'counts':counts,'records':rows,
        'scope':'Import-time source inputs only. Not scientific eligibility, current BIM/project readiness, performance or compliance.',
        'full_lifecycle_cost_assessed':False,'calculation_started':False,'raw_ZIP_reopened':False,
        'per_Use_ambiguity_preserved':True,'fresh_source_native_project_checks_remain_at_Analyze':True}
