"""Explicit source assumptions on the existing project-context save/read route."""
from copy import deepcopy
from .canonical_env_evaluator import digest
from .canonical_preparation import need
from .preparation_bindings import CANDIDATE_MASS, candidate_mass_geometry, candidate_mass_target, selection_target

CANDIDATE_MASS_ENTRY = 'candidate-design:'
FROZEN_CHOICES = 'mas-frozen-component-source-choices/1.0'
_CHOICES_KEY = 'source_preparation_choices'
_CHOICES_REF = 'source_preparation_choices_ref'
_CHOICE_SCOPE = ('project_id', 'assessment_session_id', 'native_document_unique_id', 'component_instance_id')

CONDITIONS = {
    'repeat_initial_installation': {'same_installed_work_confirmed':True,'receiving_conditions_confirmed':True},
    'project_areal_dry_product_dose_estimate': {'compatible_net_area':True,'approximate_dry_dose_adopted':True},
    'design_dry_product_mass': {'compatible_net_extent':True,'dry_product_volume_assumption':True},
    CANDIDATE_MASS: {'compatible_net_extent':True,'dry_product_volume_assumption':True},
    'research_net_price': {'same_service_scope_confirmed':True},
    'glazing_quote_area_research': {'early_design_quote_condition_confirmed':True},
    'bounded_recipe_research': {'fixed_recipe_compatible':True,'handover_approximation_adopted':True,'selected_C_modules':['C3']},
    'terminal_scenario': {'scenario':'S2','selected_C_modules':['C4'],'application_conditions_confirmed':True},
    'source_terminal_reference': {'scenario':'declared_packaging_and_product_scope','selected_C_modules':['C3','C4'],'application_conditions_confirmed':True},
    'energy_recovery_reference': {'scenario':'declared_energy_recovery','selected_C_modules':['C3'],'application_conditions_confirmed':True},
    'declared_terminal_route': {'application_conditions_confirmed':True},
}
LABELS = {
    'repeat_initial_installation':'Repeat this own installation quote at scheduled replacements on the confirmed compatible receiving surface or retained host',
    'project_areal_dry_product_dose_estimate':'Use the approximate dry-product dose with this layer net area and matching thickness',
    'design_dry_product_mass':'Use the declared dry-mass estimate for this compatible layer volume',
    CANDIDATE_MASS:'Use the signed dry-mass assumption for this compatible design candidate only',
    'research_net_price':'Use the unchanged service quote as a research net price',
    'glazing_quote_area_research':'Use the original glazing quote for this exact net pane area in early design',
    'bounded_recipe_research':'Use the fixed recipe and bounded C3 handover estimate',
    'terminal_scenario':'Adopt the compatible S2 terminal scenario (C4 scope)',
    'source_terminal_reference':'Adopt the declared packaging and product-body terminal reference',
    'energy_recovery_reference':'Adopt the declared energy-recovery terminal reference',
    'declared_terminal_route':'Adopt the selected source terminal route',
}


class DeclarationReader:
    """One operation's exact imported packages and selected material records."""
    def __init__(self, provider, imports):
        self.provider=provider
        self.imports={digest(package):(deepcopy(package),{digest(ref) for ref in refs}) for package,refs in imports}
        self.packages={}; self.records={}; self.values={}; self.identity_projections={}
        self.terminal_entries = {}

    def package(self, package):
        from shared_evidence_pool_r1.preparation_contexts import PreparationContexts
        key=digest(package)
        need(key in self.imports,'PROJECT_SOURCE_SELECTED_LIBRARY_REQUIRED')
        if key not in self.packages:
            evidence=self.provider.preparation_contexts(package)
            if 'terminal_environment' in evidence:
                refs = evidence['terminal_record_refs']
                for entry in evidence['terminal_environment']['entries']:
                    ref = refs[entry['record_id']]
                    identity = (key, ref['sha256'], entry['source_profile_id'], entry['use_id'])
                    need(identity not in self.terminal_entries, 'DUPLICATE_TERMINAL_ENVIRONMENT_DECLARATION')
                    self.terminal_entries[identity] = {
                        'package_ref': package, 'reviews_ref': evidence['reviews_ref'], 'entry': entry}
            contexts=None if evidence['metadata'] is None else PreparationContexts(evidence['metadata'])
            projection=evidence.get('identity_projection')
            if projection is not None:
                from shared_evidence_pool_r1.material_identity_projection import MaterialIdentityProjection
                need(contexts is not None,'MATERIAL_IDENTITY_PROJECTION_PREPARATION_CONTEXTS_REQUIRED')
                self.identity_projections[key]=MaterialIdentityProjection(contexts=contexts,**projection)
            self.packages[key]=contexts
        return self.packages[key]

    def read(self, ref):
        need(type(ref) is dict and set(ref)=={'package_ref','entry_id','source_binding'},'PROJECT_SOURCE_DECLARATION_REFERENCE_REQUIRED')
        binding=ref['source_binding'];record=binding['imported_record_ref'];key=digest(ref)
        package_key=digest(ref['package_ref'])
        need(package_key in self.imports and digest(record) in self.imports[package_key][1],
             'PROJECT_SOURCE_RECORD_NOT_IN_SELECTED_PACKAGE')
        if key in self.values:return deepcopy(self.values[key])
        record_key=digest(record)
        if record_key not in self.records:self.records[record_key]=self.provider.get_record(record)['data']
        data=self.records[record_key]
        if ref['entry_id']=='record-terminal-reference' or ref['entry_id'].startswith('record-terminal-route:'):
            from .terminal_source_contexts import normalize_record_terminal_context
            route_id=ref['entry_id'][len('record-terminal-route:'):] if ref['entry_id'].startswith('record-terminal-route:') else None
            value=normalize_record_terminal_context(binding=binding,source_data=data,route_id=route_id)
            self.values[key]=value
            return deepcopy(value)
        if ref['entry_id']=='record-repeated-installation':
            from .canonical_initial_service import repeated_installation_declaration
            value=repeated_installation_declaration(binding,data)
            self.values[key]=value
            return deepcopy(value)
        reader=self.package(ref['package_ref'])
        need(reader is not None,'PROJECT_SOURCE_DECLARATIONS_NOT_SUPPLIED')
        entry_id=ref['entry_id']; candidate_design=entry_id.startswith(CANDIDATE_MASS_ENTRY)
        entry=reader.selected(entry_id.removeprefix(CANDIDATE_MASS_ENTRY),record['sha256'],
            binding['qualified_Use_ref']['use_id'],binding['source_profile_id'])
        need(not candidate_design or entry['kind']=='signed_mass','PROJECT_SOURCE_SIGNED_CANDIDATE_MASS_ENTRY_REQUIRED')
        need(entry['record_id']==record['permanent_id'],'PROJECT_SOURCE_ENTRY_IDENTITY_CHANGED')
        if reader.portable:
            from shared_evidence_pool_r1.normal3_library_r1 import physical_binding
            exact = physical_binding(record, data, entry['source_profile_id'], entry['use_id'], binding['canonical_slot_id'])
            need(all(binding[name] == exact[name] for name in ('imported_record_ref', 'qualified_Use_ref',
                 'library_identity', 'source_profile_id', 'canonical_slot_id')), 'PROJECT_SOURCE_PORTABLE_BINDING_CHANGED')
            value = entry['candidate_declaration' if candidate_design else 'declaration']
            value = {**value, **{name: deepcopy(binding[name]) for name in
                                ('imported_record_ref', 'qualified_Use_ref', 'library_identity')}}
            profile = data['profile']
            if entry['kind'] != 'signed_net' and entry['kind'] != 'glazing_quote_area_research':
                value['environment_sha256'] = digest(profile['ENV_candidate'])
            if entry['kind'] in {'signed_net', 'signed_recipe', 'roof_recipe'}:
                value['cost_sha256'] = digest(profile['complete_installed_service'])
            if entry['kind'] == 'glazing_quote_area_research':
                value['quote_sha256'] = digest(profile['complete_installed_service'])
            if entry['kind'] == 'areal_dose_estimate':
                value['declaration_sha256'] = digest(entry['declaration'])
            self.values[key] = value
            return deepcopy(value)
        args={name:reader.read(value) for name,value in entry['bindings'].items()}
        if entry['kind'] == 'recipe_representation':
            from .research_recipe_contexts import normalize_recipe_representation_context
            terminal = self.terminal_entries.get((package_key, record['sha256'], binding['source_profile_id'],
                                                  binding['qualified_Use_ref']['use_id']))
            need(terminal is not None, 'RECIPE_SUCCESSOR_EXACT_TERMINAL_REQUIRED')
            value = normalize_recipe_representation_context(binding=binding, source_data=data,
                terminal_declaration=terminal['entry'],
                read_value=lambda r: reader.read_original(r) if 'FileRef' in r else reader.read(r), **args)
            self.values[key] = value
            return deepcopy(value)
        projection=self.identity_projections.get(package_key)
        prior_binding=None
        if projection is not None and entry['entry_id'] in projection.entries:
            from shared_evidence_pool_r1.normal3_library_r1 import physical_binding
            current=self.provider.preparation_identity_record(record)
            exact_binding=physical_binding(record,current['data'],binding['source_profile_id'],entry['use_id'],binding['canonical_slot_id'])
            need(all(binding[key]==exact_binding[key] for key in ('imported_record_ref','qualified_Use_ref',
                'library_identity','source_profile_id','canonical_slot_id')),'MATERIAL_IDENTITY_PROJECTION_CURRENT_BINDING_CHANGED')
            prior_ref,data=projection.predecessor(entry['entry_id'],current)
            prior_binding=physical_binding(prior_ref,data,binding['source_profile_id'],entry['use_id'],binding['canonical_slot_id'])
        from .preparation_bindings import normalize_signed_mass_context,normalize_signed_net_context
        from .research_recipe_contexts import normalize_signed_recipe_context,normalize_roof_recipe_context
        from .areal_dose_context import normalize_areal_dose_context
        from .glazing_quote_context import normalize_glazing_quote_context
        from .terminal_source_contexts import (normalize_terminal_context, normalize_source_limited_terminal_context,
            normalize_signed_terminal_relation_context)
        normalizers={'signed_mass':normalize_signed_mass_context,'signed_net':normalize_signed_net_context,
            'signed_recipe':normalize_signed_recipe_context,'roof_recipe':normalize_roof_recipe_context,
            'terminal_scenario':normalize_terminal_context,
            'source_limited_terminal':normalize_source_limited_terminal_context,
            'signed_terminal_relation':normalize_signed_terminal_relation_context,
            'areal_dose_estimate':normalize_areal_dose_context,
            'glazing_quote_area_research':normalize_glazing_quote_context}
        if 'mapping_row' in args:args['map_row']=args.pop('mapping_row')
        if candidate_design:args['candidate_design']=True
        value=normalizers[entry['kind']](binding=prior_binding or binding,source_data=data,read_value=reader.read_original,**args)
        if prior_binding is not None:
            value=projection.rebind(value,binding,prior_binding)
        self.values[key]=value
        return deepcopy(value)

    def terminal_environment(self, binding):
        record = binding['imported_record_ref']
        identity = digest(record)
        matches = []
        for key, (package, members) in self.imports.items():
            if identity in members:
                self.package(package)
                entry = self.terminal_entries.get((key, record['sha256'], binding['source_profile_id'],
                                                   binding['qualified_Use_ref']['use_id']))
                if entry is not None:
                    record_key = digest(record)
                    if record_key not in self.records:
                        self.records[record_key] = self.provider.get_record(record)['data']
                    data = self.records[record_key]
                    uses = [u for u in data.get('Uses', data.get('technical_evidence', {}).get('selected_Uses', []))
                            if u['use_id'] == binding['qualified_Use_ref']['use_id']]
                    need(len(uses) == 1, 'RECIPE_SUCCESSOR_EXACT_OWN_USE_REQUIRED')
                    evidence_id = uses[0].get('source_recipe_evidence_entry_id')
                    reader = self.packages[key]
                    evidence_entries = [] if reader is None else [e for e in reader.entries.values()
                        if e['kind'] == 'recipe_representation' and e['record_sha256'] == record['sha256']
                        and e['source_profile_id'] == binding['source_profile_id']
                        and e['use_id'] == binding['qualified_Use_ref']['use_id']]
                    if evidence_id is not None or evidence_entries:
                        need(len(evidence_entries) == 1 and evidence_entries[0]['entry_id'] == evidence_id,
                             'RECIPE_SUCCESSOR_USE_ENTRY_BINDING_REQUIRED')
                        self.read({'package_ref':package, 'entry_id':evidence_id, 'source_binding':binding})
                    matches.append(entry)
        need(len(matches) <= 1, 'AMBIGUOUS_PROJECT_TERMINAL_ENVIRONMENT')
        return matches[0] if matches else None

    def record_offers(self,binding):
        if self.terminal_environment(binding) is not None:
            return []
        from .typed_source_inputs import documentary_terminal_offer, declared_terminal_routes
        from .terminal_source_contexts import at
        for package,members in self.imports.values():
            if digest(binding['imported_record_ref']) not in members:continue
            key=digest(binding['imported_record_ref'])
            if key not in self.records:self.records[key]=self.provider.get_record(binding['imported_record_ref'])['data']
            data=self.records[key]
            uses=[u for u in data['Uses'] if u['use_id']==binding['qualified_Use_ref']['use_id']]
            need(len(uses)==1,'TERMINAL_EXACT_OWN_USE_REQUIRED')
            profile=at(data,uses[0]['profile_local_pointer'])
            env=profile.get('ENV_candidate') or profile.get('bounded_ENV') or {}
            routes=declared_terminal_routes(env)
            identifiers=['record-terminal-route:'+row['scenario'] for row in routes]
            if not identifiers and documentary_terminal_offer(env) is not None:
                identifiers=['record-terminal-reference']
            source={k:deepcopy(binding[k]) for k in ('imported_record_ref','qualified_Use_ref','library_identity','source_profile_id','canonical_slot_id')}
            result=[]
            for identifier in identifiers:
                ref={'package_ref':deepcopy(package),'entry_id':identifier,'source_binding':source}
                result.append((ref,self.read(ref)))
            return result
        return []

    def record_offer(self,binding):
        """Compatibility for single-route callers; never choose between alternatives."""
        offers=self.record_offers(binding)
        need(len(offers)<=1,'TERMINAL_ROUTE_CHOICE_REQUIRED')
        return offers[0] if offers else None

    def requires_source_limited_terminal(self,binding):
        if self.terminal_environment(binding) is not None:
            return False
        key=digest(binding['imported_record_ref'])
        for package,members in self.imports.values():
            if key not in members:continue
            reader=self.package(package)
            if reader is not None and any(entry['kind']=='source_limited_terminal'
                and entry['record_sha256']==binding['imported_record_ref']['sha256']
                and entry['use_id']==binding['qualified_Use_ref']['use_id']
                and entry['source_profile_id']==binding['source_profile_id'] for entry in reader.entries.values()):return True
        return False

    def repeated_offer(self,binding):
        for package,members in self.imports.values():
            if digest(binding['imported_record_ref']) not in members:continue
            source={k:deepcopy(binding[k]) for k in ('imported_record_ref','qualified_Use_ref','library_identity','source_profile_id','canonical_slot_id')}
            ref={'package_ref':deepcopy(package),'entry_id':'record-repeated-installation','source_binding':source}
            # Eligibility and actual events are checked again in the original ECO preparation.
            return [(ref,self.read(ref))]
        return []

    def options(self,binding,target,*,candidate_design=False,native=None):
        rows=[]
        offers=[] if candidate_design else self.record_offers(binding)
        if not candidate_design:
            try:offers.extend(self.repeated_offer(binding))
            except ValueError as error:
                if str(error) not in ('LCC_REPEAT_OWN_INSTALLED_SOURCE_REQUIRED',
                    'LCC_REPEAT_SOURCE_EXPLICIT_EVENT_EXCLUSION','LCC_REPEAT_SOURCE_PURPOSE_NOT_ESTABLISHED',
                    'LCC_REPEAT_SOURCE_INSTALLATION_NOT_PERMITTED','LCC_REPEAT_SOURCE_STAGE_DECLARATION_UNSUPPORTED'):
                    raise
        for offer in offers:
            ref,declaration=offer;kind=declaration['kind']
            choice={'kind':kind,'choice_id':digest({'target':target,'declaration_ref':ref}),
                'explicit_project_choice':True,'target':deepcopy(target),'declaration_ref':ref,
                'declaration_sha256':digest(declaration),**deepcopy(CONDITIONS[kind])}
            if kind=='declared_terminal_route':
                choice.update(scenario=declaration['scenario'],selected_C_modules=deepcopy(declaration['selected_C_modules']))
            label=LABELS[kind]+': '+declaration['scenario'] if kind=='declared_terminal_route' else LABELS[kind]
            rows.append({'choice':choice,'label':label,'conditions':declaration['application_conditions'],
                'disclosure':declaration.get('disclosure')})
        source={k:deepcopy(binding[k]) for k in ('imported_record_ref','qualified_Use_ref','library_identity','source_profile_id','canonical_slot_id')}
        for package,members in self.imports.values():
            if digest(binding['imported_record_ref']) not in members:continue
            reader=self.package(package)
            if reader is None:continue
            for entry in reader.entries.values():
                if entry['kind'] == 'recipe_representation':
                    continue
                if (entry['record_sha256']!=binding['imported_record_ref']['sha256'] or
                    entry['use_id']!=binding['qualified_Use_ref']['use_id'] or entry['source_profile_id']!=binding['source_profile_id']):continue
                if candidate_design and entry['kind']!='signed_mass':continue
                entry_id=CANDIDATE_MASS_ENTRY+entry['entry_id'] if candidate_design else entry['entry_id']
                ref={'package_ref':deepcopy(package),'entry_id':entry_id,'source_binding':deepcopy(source)}
                declaration=self.read(ref);kind=declaration['kind']
                if native is not None and kind=='glazing_quote_area_research':
                    from .glazing_quote_context import match_area
                    if not match_area(native,declaration['net_glazing_unit_area']):continue
                choice={'kind':kind,'choice_id':digest({'target':target,'declaration_ref':ref}),
                    'explicit_project_choice':True,'target':deepcopy(target),'declaration_ref':ref,
                    'declaration_sha256':digest(declaration),**deepcopy(CONDITIONS[kind])}
                if kind=='declared_terminal_route':
                    choice.update(scenario=declaration['scenario'],selected_C_modules=deepcopy(declaration['selected_C_modules']))
                label=LABELS[kind]+': '+declaration['scenario'] if kind=='declared_terminal_route' else LABELS[kind]
                rows.append({'choice':choice,'label':label,
                    'conditions':deepcopy(declaration.get('application_conditions',declaration.get('conditions')) if candidate_design
                        else declaration.get('conditions',declaration.get('application_conditions'))),
                    'disclosure':declaration.get('disclosure',declaration.get('coverage_basis'))})
        return rows


def validate_choices(value):
    need(type(value) is list,'PROJECT_SOURCE_CHOICES_ARRAY_REQUIRED')
    seen=set()
    for choice in value:
        need(type(choice) is dict and choice.get('kind') in CONDITIONS,'PROJECT_SOURCE_CHOICE_KIND_REQUIRED')
        keys={'kind','choice_id','explicit_project_choice','target','declaration_ref','declaration_sha256'}|set(CONDITIONS[choice['kind']])
        if choice['kind']=='declared_terminal_route':
            keys|={'scenario','selected_C_modules'}
            need(type(choice.get('scenario')) is str and choice['scenario'].strip()
                 and choice.get('selected_C_modules') in (['C3'],['C4'],['C3','C4']),
                 'PROJECT_SOURCE_EXPLICIT_TERMINAL_ROUTE_REQUIRED')
        need(set(choice)==keys and choice['explicit_project_choice'] is True
             and type(choice['choice_id']) is str and choice['choice_id'], 'PROJECT_SOURCE_EXPLICIT_CHOICE_FIELDS_REQUIRED')
        need(all(choice[k]==v for k,v in CONDITIONS[choice['kind']].items()),'PROJECT_SOURCE_EXPLICIT_CONDITIONS_REQUIRED')
        target=choice['target']
        need(type(target) is dict,'PROJECT_SOURCE_EXACT_TARGET_REQUIRED')
        quantity_key='design_quantity_sha256' if choice['kind']==CANDIDATE_MASS else 'native_quantity_sha256'
        extra = {'binding_version','semantic_thickness_sha256'} if target.get('binding_version') == 'mas-project-choice-target-binding/1.2' else set()
        need(type(target) is dict and set(target)=={'scope','imported_record_ref','qualified_Use_ref','library_identity',
             'canonical_slot_id','material','native_layer_index',quantity_key,'thickness_sha256'} | extra,
            'PROJECT_SOURCE_EXACT_TARGET_REQUIRED')
        layer_index=target['native_layer_index']
        need(type(target['scope']) is dict and all(type(target['scope'].get(k)) is str and target['scope'][k]
            for k in ('project_id','assessment_session_id','snapshot_id','native_document_unique_id','component_instance_id','component_category'))
            and type(target['canonical_slot_id']) is str and target['canonical_slot_id']
             and ((type(layer_index) is int and layer_index>=0) or
                  (layer_index is None and target['scope']['component_category']=='window'
                   and target['canonical_slot_id']=='window_glazing')),
            'PROJECT_SOURCE_EXACT_TARGET_REQUIRED')
        for name in ('imported_record_ref','qualified_Use_ref','library_identity','material'):
            need(type(target[name]) is dict and target[name],'PROJECT_SOURCE_EXACT_TARGET_REQUIRED')
        for content_hash in (target[quantity_key],target['thickness_sha256'],choice['declaration_sha256'],
                *([target['semantic_thickness_sha256']] if extra else [])):
            need(type(content_hash) is str and len(content_hash)==64 and all(c in '0123456789abcdef' for c in content_hash),
                'PROJECT_SOURCE_CONTENT_DIGEST_REQUIRED')
        ref=choice['declaration_ref']
        need(type(ref) is dict and set(ref)=={'package_ref','entry_id','source_binding'}
            and type(ref['package_ref']) is dict and set(ref['package_ref'])=={'producer_domain','package_id','package_version'}
            and all(type(v) is str and v for v in ref['package_ref'].values())
            and type(ref['entry_id']) is str and ref['entry_id'] and type(ref['source_binding']) is dict,
            'PROJECT_SOURCE_DECLARATION_REFERENCE_REQUIRED')
        need(all(ref['source_binding'].get(k)==target[k] for k in
            ('imported_record_ref','qualified_Use_ref','library_identity','canonical_slot_id')),
            'PROJECT_SOURCE_DECLARATION_TARGET_MISMATCH')
        need(choice['choice_id']==digest({'target':target,'declaration_ref':ref}),'PROJECT_SOURCE_CHOICE_ID_CHANGED')
        key=(target['scope']['native_document_unique_id'],target['scope']['component_instance_id'],target['canonical_slot_id'],choice['kind'])
        if choice['kind']==CANDIDATE_MASS:
            need(ref['entry_id'].startswith(CANDIDATE_MASS_ENTRY),'PROJECT_SOURCE_SIGNED_CANDIDATE_MASS_ENTRY_REQUIRED')
            key+=(digest(ref),)
        need(key not in seen,'PROJECT_SOURCE_DUPLICATE_CHOICE');seen.add(key)
    return deepcopy(value)


def model_options(owner):
    descriptor=owner.model_descriptor() if owner is not None else None
    ref=(descriptor or {}).get('accepted_model_ref')
    if ref is None:return {'options':[],'gaps':[]}
    from contextlib import nullcontext
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    installed=getattr(owner.service.pipeline_authority,'_installed_runtime',None)
    with protected_admission_replay(), (installed.library_read_scope() if installed is not None
            and getattr(installed,'_library_read_scope',None) is None else nullcontext()):
        return _model_options(owner,ref)


def _model_options(owner,ref):
    from .model_acceptance import (read_model,_option_binding_inputs,_resolve_model_object_bindings,
        _analysis_objects,model_scientific_scope)
    from .component_assessment import _capture_packet,capture_scope
    from .component_preparation import native_quantity,native_slot
    authority=owner._permission('read_assessment')
    try:
        provider=owner._provider();binding_inputs=_option_binding_inputs(owner)
        reader=DeclarationReader(provider,binding_inputs[0]);model=read_model(owner,ref)
    except (ValueError,KeyError,TypeError) as error:
        return {'accepted_model_ref':deepcopy(ref),'options':[],'gaps':[{'reason':str(error)}]}
    options=[];gaps=[];task_facts={}
    for obj in _analysis_objects(model,model_scientific_scope(model,owner.catalogue)):
        try:
            packet=_capture_packet(model,obj,owner.catalogue,verified_model_ref=ref);native=packet.get('assessment_native_inputs')
            need(native is not None,'PROJECT_SOURCE_NATIVE_QUANTITY_ADAPTER_REQUIRED')
            scope=capture_scope(packet,authority.policy['canonical_assessment_scope'],owner.catalogue,native)
            bindings,local_gaps=_resolve_model_object_bindings(owner,ref,model,obj,packet,native_inputs=native,
                option_binding_inputs=binding_inputs)
            gaps.extend({'instance_id':obj['instance_id'],'slot_id':slot,'binding_gap':slot,'reason':reason}
                for slot,reasons in local_gaps.items() for reason in reasons)
        except (ValueError,KeyError,TypeError) as error:
            gaps.append({'instance_id':obj['instance_id'],'reason':str(error)});continue
        for binding in bindings:
            try:
                quantity=native_quantity(native,binding)
                target=selection_target(scope,binding,quantity,native_slot(native,binding)['thickness_si'])
                for row in reader.options(binding,target,native=quantity):
                    options.append({**row,'instance_id':obj['instance_id'],'object_label':obj.get('display_name',obj['instance_id']),
                        'slot_id':binding['canonical_slot_id'],'material_id':binding['imported_record_ref']['permanent_id']})
            except (ValueError,KeyError,TypeError) as error:
                gaps.append({'instance_id':obj['instance_id'],'slot_id':binding['canonical_slot_id'],'reason':str(error)})
            try:
                for row in _candidate_mass_options(owner,reader,packet,native,scope,binding,gaps,
                        imports=binding_inputs[0],task_facts=task_facts):
                    options.append({**row,'instance_id':obj['instance_id'],'object_label':obj.get('display_name',obj['instance_id']),
                        'slot_id':binding['canonical_slot_id'],'material_id':row['choice']['target']['imported_record_ref']['permanent_id']})
            except (ValueError,KeyError,TypeError) as error:
                gaps.append({'instance_id':obj['instance_id'],'slot_id':binding['canonical_slot_id'],'reason':str(error)})
    return {'accepted_model_ref':deepcopy(ref),'options':options,'gaps':gaps}


def _candidate_mass_options(owner, reader, packet, native, scope, binding, gaps, *, imports=None, task_facts=None):
    slot=binding['canonical_slot_id']
    if slot not in ('floor_screed','floor_screed_load_distribution') or native['status']!='available':
        return []
    from .imported_candidate_ranges import bind_imported_candidate_pools
    from .canonical_preparation import pool_fields
    from .canonical_source_fields import source_thickness
    packages=[p for p,refs in reader.imports.values() if digest(binding['imported_record_ref']) in refs]
    if len(packages)!=1:return []
    metadata=reader.package(packages[0])
    if metadata is None:return []
    signed={entry['record_sha256'] for entry in metadata.entries.values() if entry['kind']=='signed_mass'}
    if not signed:return []
    lookup={**packet,'observation':{**packet['observation'],'slot_bindings':[binding]}}
    pools,pool_gaps=bind_imported_candidate_pools(owner,lookup,imports=imports)
    rows=[]
    for reason in pool_gaps.get(slot,[]):
        gaps.append({'instance_id':scope['component_instance_id'],'slot_id':slot,'reason':reason})
    for member in pools.get(slot,{}).get('members',[]):
        candidate={**binding,**member['source_binding']}
        if candidate['imported_record_ref']['sha256'] not in signed:continue
        try:
            profile,_,_=pool_fields(reader.provider,candidate,task_facts=task_facts)
            geometry=candidate_mass_geometry(native,candidate,source_thickness(profile['physical_profile']))
            rows.extend(reader.options(candidate,candidate_mass_target(scope,candidate,geometry),candidate_design=True))
        except (ValueError,KeyError,TypeError) as error:
            gaps.append({'instance_id':scope['component_instance_id'],'slot_id':slot,
                'material_id':candidate['imported_record_ref']['permanent_id'],'reason':str(error)})
    return rows


def validate_current(owner,choices):
    choices=validate_choices(choices)
    need(owner is not None,'PROJECT_SOURCE_CONNECTED_OWNER_REQUIRED')
    saved=((owner.context_view or {}).get('context') or {}).get('source_preparation_choices',[])
    changed=[c for c in choices if c not in saved]
    if not changed:return
    options={digest(row['choice']) for row in model_options(owner)['options']}
    need(all(digest(c) in options for c in changed),'PROJECT_SOURCE_CHOICE_CURRENT_MODEL_OR_DECLARATION_CHANGED')


def _choice_scope(scope):
    return tuple(scope.get(key) for key in _CHOICE_SCOPE)


def _index_choices(view, choices):
    from .normal_pool_lifecycle import lifecycle_preparation_version
    identity = {key: view[key] for key in ('project_id', 'assessment_session_id', 'revision_id')}
    by_scope = {}
    for row in choices:
        by_scope.setdefault(_choice_scope(row['target']['scope']), []).append(row)
    ref = {**identity, 'schema_version': FROZEN_CHOICES, 'source_preparation_choices_sha256': digest(choices),
           'lifecycle_preparation_version': lifecycle_preparation_version(view)}
    return ref, by_scope, view


def calculation_choice_index(owner, view, task_facts=None):
    """Verify the original revision once inside its serial preparation task."""
    choices = (view.get('context') or {}).get(_CHOICES_KEY)
    if not choices:
        return None
    session = owner._session()
    identity = tuple(view.get(key) for key in ('project_id','assessment_session_id','revision_id'))
    need(identity[:2] == tuple(session[key] for key in ('project_id','assessment_session_id'))
         and isinstance(identity[2], str) and identity[2], 'PROJECT_SOURCE_FROZEN_CONTEXT_SCOPE_CHANGED')
    owner._permission('read_assessment')
    entry = owner.project_context_entry
    held = task_facts.get(FROZEN_CHOICES) if task_facts is not None else None
    if (held is not None and held[0] is entry and held[1] is choices and held[2] == identity):
        entry._permission('read_project_context')
        return held[3]
    original = entry.read_revision(identity[2])
    need(original['context'][_CHOICES_KEY] == choices, 'PROJECT_SOURCE_ORIGINAL_REVISION_CHANGED')
    indexed = _index_choices(original, validate_choices(choices))
    if task_facts is not None:
        task_facts[FROZEN_CHOICES] = (entry, choices, identity, indexed)
    return indexed


def component_calculation_context(view, scope, indexed):
    if indexed is None:
        return view
    ref, by_scope, _ = indexed
    need(all(ref[key] == view.get(key) == scope.get(key) for key in ('project_id','assessment_session_id'))
         and ref['revision_id'] == view.get('revision_id'), 'PROJECT_SOURCE_FROZEN_CONTEXT_SCOPE_CHANGED')
    return {**view, _CHOICES_REF: ref, 'context': {**view['context'],
        _CHOICES_KEY: by_scope.get(_choice_scope(scope), [])}}


def verify_component_calculation_context(owner, view, scope):
    """Verify the entire local projection against its original revision."""
    ref = view.get(_CHOICES_REF)
    session = owner._session()
    need(type(ref) is dict and ref.get('schema_version') == FROZEN_CHOICES
         and ref.get('revision_id') == view.get('revision_id')
         and all(view.get(key) == ref.get(key) == scope.get(key) == session.get(key)
                 for key in ('project_id','assessment_session_id')), 'PROJECT_SOURCE_FROZEN_CONTEXT_SCOPE_CHANGED')
    entry = owner.project_context_entry
    current = owner.context_view or {}
    task_facts = (getattr(owner, '_model_analysis_batch', None) or {}).get('task_facts')
    if (task_facts is not None and current.get('revision_id') == ref['revision_id']
            and (current.get('context') or {}).get(_CHOICES_KEY)):
        indexed = calculation_choice_index(owner, current, task_facts)
    else:
        original = entry.read_revision(ref['revision_id'])
        indexed = _index_choices(original, original['context'][_CHOICES_KEY])
    original = indexed[2]
    projected = component_calculation_context(original, scope, indexed)
    need(projected[_CHOICES_REF] == ref and projected['context'] == view['context'],
         'PROJECT_SOURCE_FROZEN_CONTEXT_CONTENT_CHANGED')


def original_model_choice_thickness(owner, ref, model, objects, target):
    """Reproduce the exact legacy target from authenticated original native operands."""
    from .component_assessment import _capture_packet, capture_scope
    from .component_preparation import native_quantity, native_slot
    from .preparation_bindings import selection_target
    obj = objects.get(target['scope']['component_instance_id'])
    if obj is None:
        return False, None
    packet = _capture_packet(model, obj, owner.catalogue, verified_model_ref=ref)
    native = packet.get('assessment_native_inputs')
    if native is None:
        return False, None
    scope = capture_scope(packet, target['scope'], owner.catalogue, native)
    if scope != target['scope']:
        return False, None
    thickness = native_slot(native, target)['thickness_si']
    observed = selection_target(scope, target, native_quantity(native, target), thickness)
    return True, deepcopy(thickness) if all(observed.get(key) == value for key, value in target.items()) else None


def context_selection_reader(owner,context,*,scope=None,choice_index=None):
    """Read a saved original revision; a published design option is never a choice."""
    choices=(context.get('context') or {}).get(_CHOICES_KEY,[])
    from .context.project_context import KIND
    from .imported_candidate_ranges import registered_imports
    imports=registered_imports(owner)
    frozen_ref = context.get(_CHOICES_REF)
    if frozen_ref is not None:
        need(scope is not None, 'PROJECT_SOURCE_FROZEN_CONTEXT_SCOPE_REQUIRED')
        owner._permission('read_assessment')
        verify_component_calculation_context(owner, context, scope)
    if not choices and not imports:return None
    owner._permission('read_assessment')
    revision=context.get('revision_id');session=owner._session()
    if choice_index is not None:
        need(scope is not None, 'PROJECT_SOURCE_FROZEN_CONTEXT_SCOPE_REQUIRED')
        choices = component_calculation_context(context, scope, choice_index)['context'][_CHOICES_KEY]
    elif choices and frozen_ref is None:
        entry=owner.project_context_entry
        entry._permission('read_project_context')
        with entry.original.mutex:
            record=entry._record(entry.original.db.execute('SELECT payload,state FROM records WHERE scope=? AND kind=? AND id=?',
                (entry.original.scope,KIND+':'+session['assessment_session_id'],revision)).fetchone())
        need(record is not None,'PROJECT_SOURCE_ORIGINAL_REVISION_REQUIRED')
        saved=record['revision']
        need(saved['revision_id']==revision and all(saved[k]==session[k] for k in ('project_id','assessment_session_id'))
            and saved['context']['source_preparation_choices']==choices,'PROJECT_SOURCE_ORIGINAL_REVISION_CHANGED')
        validate_choices(choices)
    reader=DeclarationReader(owner._provider(),imports)
    previous_inputs = {}
    historical_models = {}
    historical_refs = None
    def original_thickness(target):
        """One bounded legacy migration along exact original predecessor references."""
        from .component_preparation import native_slot, native_quantity
        from .domain_execution import same_component_scope
        from .preparation_bindings import selection_target
        nonlocal historical_refs
        uid = target['scope']['component_instance_id']
        if uid not in previous_inputs:
            in_analysis = getattr(owner, '_model_analysis_batch', None) is not None
            head = (owner.entry.namespace.model_head(session, analysis_view=True) if in_analysis
                    else owner.entry.namespace.model_head(session))
            current = (head or {}).get('value', {}).get('component_inputs', {}).get(uid)
            rows, seen = [], set()
            while current and len(seen) < 32:
                key = digest(current)
                need(key not in seen, 'PROJECT_CHOICE_PREDECESSOR_CYCLE')
                seen.add(key)
                held = owner.entry.namespace.preparation(current['preparation_id'], current['scope'], current['input_sha256'])
                need(digest(held) == current['input_sha256'] and held['scope'] == current['scope'],
                     'PROJECT_CHOICE_ORIGINAL_PREPARATION_CHANGED')
                if not same_component_scope(held['scope'], target['scope']): break
                rows.append(held)
                current = held.get('previous_scientific_input_ref')
            previous_inputs[uid] = rows
        for held in previous_inputs[uid]:
            native = held['capture'].get('assessment_native_inputs')
            if native is None: continue
            for slot in held['slots']:
                if slot['slot_id'] != target['canonical_slot_id']: continue
                binding = slot['binding']
                if not binding: continue  # Unresolved history is not original target evidence.
                need(binding['canonical_slot_id'] == slot['slot_id'],
                     'PROJECT_CHOICE_ORIGINAL_SLOT_BINDING_CHANGED')
                thickness = native_slot(native, binding)['thickness_si']
                observed = selection_target(held['scope'], binding, native_quantity(native, binding), thickness)
                keys = set(target) - {'scope'}
                if {k:observed.get(k) for k in keys} == {k:target[k] for k in keys}:
                    return deepcopy(thickness)
        reader = getattr(owner.entry.namespace, 'retired_model_choice_thickness', None)
        retired = reader(target) if reader is not None else None
        if retired is not None:
            return retired
        # A project choice may predate the first scientific preparation. In that
        # case prove its exact original snapshot from bounded original history.
        from .model_acceptance import read_model
        from .component_assessment import _capture_packet,capture_scope
        if historical_refs is None:
            historical_refs=owner.entry.namespace.model_history(session)
        for ref in historical_refs:
            if ref['scope']['native_document_unique_id'] != target['scope']['native_document_unique_id']:continue
            key=digest(ref)
            if key not in historical_models:historical_models[key]=read_model(owner,ref)
            model=historical_models[key]
            obj=next((row for row in model['objects'] if row['instance_id']==uid),None)
            if obj is None:continue
            packet=_capture_packet(model,obj,owner.catalogue,verified_model_ref=ref)
            native=packet['assessment_native_inputs']
            scope=capture_scope(packet,target['scope'],owner.catalogue,native)
            if scope != target['scope']:continue
            # Exact material/Use is still checked against the current binding;
            # old native operands must independently reproduce the frozen target.
            thickness=native_slot(native,target)['thickness_si']
            observed=selection_target(scope,target,native_quantity(native,target),thickness)
            if all(observed.get(k)==v for k,v in target.items()):return deepcopy(thickness)
        return None

    def read(scope,binding,native_inputs,*,candidate_design=False):
        need(all(scope.get(k)==owner._session().get(k)==session[k] for k in ('project_id','assessment_session_id')),
             'PROJECT_SOURCE_OWNER_SESSION_CHANGED')
        result=[]
        for choice in choices:
            target=choice['target'];old=target['scope']
            if (choice['kind']==CANDIDATE_MASS)!=candidate_design:continue
            if any(old.get(k)!=scope.get(k) for k in ('project_id','assessment_session_id','native_document_unique_id','component_instance_id')) or target['canonical_slot_id']!=binding['canonical_slot_id']:continue
            envelope={'selection':deepcopy(choice),'selection_ref':{
                'project_context_revision_id':revision,'choice_id':choice['choice_id'],'scope':deepcopy(old),
                'input_sha256':digest(choice)}}
            try:
                envelope['declaration']=reader.read(choice['declaration_ref'])
                if not candidate_design and 'binding_version' not in target:
                    from .component_preparation import native_slot
                    thickness = native_slot(native_inputs,binding)['thickness_si']
                    if digest(thickness) != target['thickness_sha256']:
                        envelope['original_target_thickness'] = original_thickness(target)
            except (ValueError,KeyError,TypeError) as error:
                envelope['declaration_read_error']=str(error)
            result.append(envelope)
        return result
    read.requires_source_limited_terminal=reader.requires_source_limited_terminal
    read.terminal_environment=reader.terminal_environment
    read.candidate_mass_selections=lambda scope,binding,native_inputs:read(scope,binding,native_inputs,candidate_design=True)
    read.has_candidate_mass_choices=any(row['kind']==CANDIDATE_MASS for row in choices)
    return read


def optimization_selection_context(owner,model,obj,packet,native,selected_scope):
    """Reuse choices only across two exact projections of one accepted model.

    The saved choice and its original target are never rewritten. Alternative
    products without their own saved selection remain local input gaps.
    """
    reader=context_selection_reader(owner,owner.context_view)
    if reader is None:return None,None
    if not (owner.context_view.get('context') or {}).get('source_preparation_choices'):return reader,None
    from .component_assessment import capture_packet,capture_scope
    from .component_preparation import capture_scope as optimization_scope
    assessment=capture_packet(model,obj,owner.catalogue)
    source=assessment['assessment_native_inputs']
    need(assessment['accepted_model_ref']==packet['accepted_model_ref']
        and assessment['observation']==packet['observation'] and native['status']=='available'
        and {k:v for k,v in source.items() if k!='schema_version'}==
            {k:v for k,v in native.items() if k!='schema_version'},
        'OPTIMIZATION_PROJECT_CHOICE_NATIVE_PROJECTIONS_DIFFER')
    original=capture_scope(assessment,selected_scope,owner.catalogue,source)
    derived=optimization_scope(packet,selected_scope,owner.catalogue,native)
    need({k:v for k,v in original.items() if k!='snapshot_id'}==
        {k:v for k,v in derived.items() if k!='snapshot_id'},
        'OPTIMIZATION_PROJECT_CHOICE_SCOPES_DIFFER')
    proof={'schema_version':'mas-same-model-project-choice-projection/1.0',
        'accepted_model_ref':deepcopy(packet['accepted_model_ref']),
        'original_scope':original,'derived_scope':derived,
        'original_native_input_sha256':digest(source),'derived_native_input_sha256':digest(native),
        'native_observation_ref':deepcopy(source['native_observation_ref'])}
    def read(scope,binding,native_inputs,*,candidate_design=False):
        need(scope==original and native_inputs==native,'OPTIMIZATION_PROJECT_CHOICE_INPUT_CHANGED')
        selected=reader.candidate_mass_selections if candidate_design else reader
        return [row for row in selected(scope,binding,native_inputs) if all(
            row['selection']['target'].get(key)==binding[key] for key in
            ('imported_record_ref','qualified_Use_ref','library_identity'))]
    read.requires_source_limited_terminal=reader.requires_source_limited_terminal
    read.candidate_mass_selections=lambda scope,binding,native_inputs:read(scope,binding,native_inputs,candidate_design=True)
    read.has_candidate_mass_choices=reader.has_candidate_mass_choices
    read.terminal_environment=reader.terminal_environment
    return read,proof
