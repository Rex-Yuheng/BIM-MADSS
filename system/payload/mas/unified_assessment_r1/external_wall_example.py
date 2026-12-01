"""Explicit external-wall example on the existing serial Owner, broker and Store."""
from copy import deepcopy
from contextlib import nullcontext
from decimal import Decimal
from math import isfinite
import json
import logging
from normal_entry_pool_bridge_r1 import protected_admission_replay
from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import need, number
from .optimization_thickness import POLICY, limits

COMMAND = 'mas-external-wall-example-command/1.1'
LEGACY_COMMAND = 'mas-external-wall-example-command/1.0'
BINDING = 'external-wall-example-input:'
CONTROL_REFUSAL = 'mas-original-optimization-control-refusal/1.0'
CONTROL_REFUSAL_REASONS = {'OPTIMIZATION_FROZEN_MATERIAL_PACKAGE_RETIRED',
                           'OPTIMIZATION_FROZEN_MATERIAL_PACKAGE_NOT_SELECTED'}
OBSERVATION_SCHEMA = 'mas-saved-candidate-observation/1.1'
OBSERVATION_FIELDS = ('objectives','reasons','original_owner_assessment_sha256','original_result_refs',
    'initial_installation_owner_price_basis','calculation_scope','ENV_qualification',
    'initial_installation_qualification','bounded_recipe_limits','agent_collaboration','section_gwp')
EXAMPLE_POLICY = {'schema_version':'mas-external-wall-example-policy/1.1','execution_scope':'external_wall_example',
    'component_category':'external_wall','thickness_policy':POLICY,'minimum_default_mm':'0',
    'maximum_basis':'explicit_user_total_thickness_interval','maximum_default_basis':'current_accepted_model_actual_total_thickness',
    'minimum_editable':True,'maximum_editable':True,'model_thickness_is_cap':False,'all_required_slots_variable':True,
    'objective_definition_id':'component_gwp50_initial_installed_service_net','objective_version':'1.0.0',
    'population':64,'seed':42,'generations':100,'distinct_combinations':5000,'proposal_attempts':20000,
    'ordinary_start_enabled':False,'automatic_selection':False,'BIM_writeback':False}



def parse_command(value):
    need(type(value) is dict and value.get('schema_version') in (COMMAND,LEGACY_COMMAND)
        and value.get('execution_scope') == 'external_wall_example'
        and value.get('component_category') == 'external_wall' and value.get('thickness_policy') == POLICY,
        'EXPLICIT_EXTERNAL_WALL_INTERVAL_EXAMPLE_COMMAND_REQUIRED')
    action = value.get('action')
    base = {'schema_version','execution_scope','component_category','thickness_policy','request_id','action'}
    keys = base | ({'accepted_model_ref','component_instance_id','minimum_total_mm'} if action == 'start' else {'run_id'})
    if action == 'start' and value['schema_version'] == COMMAND:
        keys.add('maximum_total_mm')
    need(action in ('start','pause','cancel','resume','recover') and set(value) == keys
        and type(value['request_id']) is str and 0 < len(value['request_id']) <= 200,
        'EXACT_EXTERNAL_WALL_EXAMPLE_ACTION_REQUIRED')
    if action == 'start':
        need(type(value['component_instance_id']) is str and bool(value['component_instance_id']), 'EXACT_EXAMPLE_COMPONENT_REQUIRED')
        need(number(value['minimum_total_mm']) >= 0, 'OPTIMIZATION_THICKNESS_INTERVAL_INVALID')
        if value['schema_version'] == COMMAND:
            need(all(isfinite(float(number(value[key]))) for key in ('minimum_total_mm','maximum_total_mm')),
                 'FINITE_OPTIMIZATION_THICKNESS_INTERVAL_REQUIRED')
            need(number(value['maximum_total_mm']) >= number(value['minimum_total_mm']),
                 'OPTIMIZATION_THICKNESS_INTERVAL_INVALID')
    else:
        import re
        need(type(value['run_id']) is str and re.fullmatch(r'mas-optimization-run:sha256:[0-9a-f]{64}',value['run_id']), 'EXACT_EXAMPLE_RUN_REQUIRED')
    canonical(value)
    return deepcopy(value)


def validate_parent(owner, current, prepared):
    need(prepared.get('execution_scope') == 'external_wall_example'
        and prepared['scope']['component_category'] == 'external_wall'
        and current['scope'] == prepared['scope'] and digest(prepared) == current['input_sha256'],
        'EXACT_EXAMPLE_ORIGINAL_PARENT_REQUIRED')
    from .model_acceptance import read_model
    ref = prepared['accepted_model_ref']
    read_model(owner,ref)
    head = owner.entry.namespace.model_head(owner._session())
    need(head is not None and head['value']['accepted_model_ref'] == ref, 'EXAMPLE_ACCEPTED_MODEL_CHANGED')


def freeze_parent(owner, command):
    """Prepare exact product options once; never promote the main assessment head."""
    from .model_acceptance import read_model, component_packet, resolve_bindings
    from .imported_candidate_ranges import bind_imported_candidate_pools
    from .canonical_preparation import prepare_capture
    from .catalogue.coverage_carryforward import bind_current_C_coverage
    from .project_scenario import resolve_project_scenario
    from .candidate_quantities import formal_design_area
    owner._permission('analyze_assessment')
    ref = command['accepted_model_ref'];model = read_model(owner,ref)
    head = owner.entry.namespace.model_head(owner._session())
    need(head is not None and head['value']['accepted_model_ref'] == ref, 'EXAMPLE_ACCEPTED_MODEL_CHANGED')
    objects = [row for row in model['objects'] if row['instance_id'] == command['component_instance_id']]
    need(len(objects) == 1 and objects[0]['component_id'] == 'external_wall', 'EXACT_ACCEPTED_EXTERNAL_WALL_REQUIRED')
    packet = component_packet(model,objects[0]);authority = owner.service.pipeline_authority
    installed = getattr(authority,'_installed_runtime',None)
    with protected_admission_replay(), (installed.library_read_scope() if installed is not None else nullcontext()):
        resolved,gaps = resolve_bindings(owner,ref,packet)
        need(not gaps, 'EXAMPLE_EXACT_NATIVE_SLOT_BINDING_REQUIRED:'+canonical(gaps).decode('utf-8'))
        from .catalogue.canonical_capture import required_slots, validate_selected_membership
        validate_selected_membership(resolved,owner.catalogue,'external_wall')
        required=required_slots(owner.catalogue,'external_wall')
        need(len(resolved)==len(required) and {row['canonical_slot_id'] for row in resolved}==set(required),
            'EXAMPLE_EXACT_RESOLVED_SLOT_INVENTORY_REQUIRED')
        lookup_packet=deepcopy(packet)
        lookup_packet['observation']['slot_bindings']=deepcopy(resolved)
        pools,pool_gaps = bind_imported_candidate_pools(owner,lookup_packet)
        need(not pool_gaps and len(pools) == len(resolved), 'EXAMPLE_EXACT_IMPORTED_PRODUCT_POOLS_REQUIRED:'+canonical(pool_gaps).decode('utf-8'))
        _,adapter = owner._helpers()
        adopted = resolve_project_scenario(owner.service,owner.context_view,allow_unstored=True)
        parent = prepare_capture(packet=packet,selected_scope=authority.policy['canonical_assessment_scope'],
            catalogue=owner.catalogue,provider=owner._provider(),scenario=adopted['scenario'],context_view=owner.context_view,
            schedule_adapter=adapter,use_applicability=deepcopy(authority.policy.get('canonical_use_applicability',{})),
            candidate_pools=pools,coverage_binder=lambda binding,profile:bind_current_C_coverage(authority,binding,profile=profile),
            resolved_bindings=resolved,allow_incomplete=True)
        unresolved={slot['slot_id']:slot.get('ENV_reasons',[]) for slot in parent['slots'] if slot.get('source_state')=='unresolved'}
        need(not unresolved,'EXAMPLE_CURRENT_SOURCE_PREPARATION_GAPS:'+canonical(unresolved).decode('utf-8'))
    parent.update(execution_scope='external_wall_example',accepted_model_ref=deepcopy(ref),lifecycle_cost_input=None)
    sha = digest(parent);current = {'preparation_id':'external-wall-example-parent:'+sha,'scope':parent['scope'],'input_sha256':sha}
    layers = packet['observation']['state_before']['compound_structure']['layers']
    widths = [row['width']['si'] for row in layers]
    need(all(w['unit'] == 'm' and number(w['lexeme']) >= 0 for w in widths), 'EXAMPLE_NATIVE_THICKNESS_REQUIRED')
    width = {'lexeme':str(sum((number(w['lexeme']) for w in widths),Decimal(0))),'unit':'m'}
    bounds = limits(width,command['minimum_total_mm'],command.get('maximum_total_mm'))
    # The example needs complete physical layer coverage, never a width guessed from required slots.
    indices = [s['binding']['native_layer_index'] for s in parent['slots']]
    need(len(indices) == len(set(indices)) and set(indices) == {row['native_index'] for row in layers}, 'EXAMPLE_COMPLETE_NATIVE_LAYER_COVERAGE_REQUIRED')
    owner.entry.namespace.prepare(current['preparation_id'],current['scope'],sha,parent)
    need(owner.entry.namespace.preparation(current['preparation_id'],current['scope'],sha) == parent, 'EXAMPLE_PARENT_READBACK_CHANGED')
    return parent,current,width,bounds,formal_design_area(parent,current)


def _accepted_baseline(owner, command, width):
    """Retain actual assessment evidence without comparing its quantities as a candidate."""
    from .unified_assessment import _display
    model_ref = command['accepted_model_ref']
    uid=command['component_instance_id'];held=getattr(owner,'_held_model_publication',None)
    if held is not None:
        summary=held.summaries.get(uid)
        if summary is None or held.manifest['descriptor']['accepted_model_ref']!=model_ref:return {},None
        packet=json.loads(held.detail(summary['detail_ref']['sha256']))
        if packet['accepted_model_ref']!=model_ref or packet['instance_id']!=uid:return {},None
        row=packet['component']
    else:
        raw=getattr(owner,'publication',None)
        if raw is None:return {},None
        view=json.loads(raw)
        if view.get('accepted_model_ref')!=model_ref:return {},None
        rows=[row for row in view.get('component_instances',[]) if row.get('instance_id')==uid]
        if len(rows)!=1:return {},None
        row=rows[0]
    if (row.get('instance_id')!=uid or row.get('component_id')!=command['component_category']
            or row.get('model_binding',{}).get('accepted_model_ref')!=model_ref):return {},None
    historical = row.get('historical_metrics', {})
    refs = {domain:ref for domain,ref in row.get('saved_domain_results', {}).items()
        if domain in ('ENV', 'ECO') and domain not in historical}
    if not historical:
        refs['assessment'] = row.get('saved_result')
    refs={key:deepcopy(ref) for key,ref in refs.items() if type(ref) is dict
        and set(ref) == {'result_id', 'result_sha256'} and type(ref['result_id']) is str and ref['result_id']
        and type(ref['result_sha256']) is str and len(ref['result_sha256']) == 64
        and all(char in '0123456789abcdef' for char in ref['result_sha256'])}
    gwp=row.get('metrics',{}).get('ENV',{}).get('total') or {}
    ledger=row.get('lifecycle_eco') or {};attribution=ledger.get('cost_attribution') or {}
    initial=next((item for item in ledger.get('categories',[]) if item['category']=='initial_installation'),{})
    component_initial=(ledger.get('cost_scope')=='scoped_lcc_without_repair' and ledger.get('study_period_years')==50
        and ledger.get('value_basis')=='present_value' and attribution.get('level')=='component'
        and attribution.get('component_own_lifecycle') is True and attribution.get('project_shared_included') is False
        and initial.get('display_status')=='available' and not initial.get('missing_inputs'))
    baseline={'basis':'saved_accepted_model_quantities', 'component_instance_id':uid,
        'accepted_model_ref':deepcopy(model_ref), 'result_refs':deepcopy(refs),
        'captured_at':'search_input_freeze', 'thickness_mm':str(number(width['lexeme'])*1000),
        'gwp_50y_kgco2eq':gwp['value_lexeme'] if (('ENV' in refs or 'assessment' in refs)
            and gwp.get('status')=='available' and gwp.get('unit')=='kgCO2eq') else None,
        'initial_installed_service_net_eur':initial.get('present_value') if (('ECO' in refs or 'assessment' in refs)
            and component_initial) else None}
    baseline['display_values']={key:_display(baseline[key],domain) for key,domain in (
        ('gwp_50y_kgco2eq','ENV'),('initial_installed_service_net_eur','ECO'),('thickness_mm','ENV'))
        if baseline[key] is not None}
    from .optimization_progress import component_gwp_scale
    scale = component_gwp_scale(row, baseline)
    if scale:
        baseline['gwp_section_scale'] = scale
    baseline['section_gwp'] = {'schema_version':'mas-optimization-section-gwp/1.0',
        'env_result_ref':deepcopy(refs.get('ENV')), 'component':deepcopy(row.get('metrics',{}).get('ENV')),
        'slots':[{'canonical_slot_id':slot['slot_id'], 'ENV':deepcopy(slot.get('metrics',{}).get('ENV'))}
                 for slot in row.get('slots',[])]}
    return refs,baseline


def freeze_bundle(port, command):
    from discrete_optimization_r1.contracts import OptimizationInputBundle, INITIAL_INPUT_SCHEMA, initial_objective_definition_ref
    from .candidate_quantities import _specification_width, design_method_ref
    owner = port.owner
    component=command['execution_scope']=='component'
    if component:
        from .component_preparation import freeze_parent as selected_freeze
        from .candidate_quantities import component_design_method_ref as selected_method
    else:selected_freeze,selected_method=freeze_parent,design_method_ref
    from .component_optimization import COMPONENT_FIXED_RECIPE_COST_POLICY
    from .initial_installation_objective import adopted_recipe_selection
    recipe_policy = component and owner.service.pipeline_authority.policy.get(
        'component_fixed_recipe_cost_policy') == COMPONENT_FIXED_RECIPE_COST_POLICY
    parent,current,width,bounds,area = selected_freeze(owner,command)
    variable=[];fixed=[];baseline={};excluded=[];choices=[];descriptors=[]
    fixed_ids=set(command.get('fixed_slot_ids',()))
    fixed_recipe = False
    from .candidate_quantities import (source_thickness_bounds_mm, range_design_steps_mm,
        derived_design_thickness)
    from .component_preparation import fixed_native_thickness as _native_thickness
    for slot in parent['slots']:
        seen=set()
        locked=slot['slot_id'] in fixed_ids
        members=[slot] if locked else [slot,*slot.get('candidate_pool',{}).get('members',[])]
        for member in members:
            clean={k:v for k,v in member.items() if k!='candidate_pool'};key=digest(clean)
            if key in seen:continue
            seen.add(key)
            source=deepcopy(member['dimension_comparison']['registered_source_thickness'])
            specifications=[source]
            if not locked:
                # Optimization thickness rules: fixed value, 5 mm steps of a range, no option without thickness.
                kind,low,high=source_thickness_bounds_mm(source)
                if kind=='range':
                    specifications=[derived_design_thickness(mm,'range_5mm_step',source) for mm in range_design_steps_mm(low,high)]
                elif kind=='none':
                    specifications=[]
                if member is slot:
                    # The current material stays selectable at its Revit-measured thickness.
                    native=_native_thickness(parent,slot)
                    native_mm=number(native['lexeme'])*1000
                    if not (kind=='fixed' and low==native_mm):
                        specifications=[derived_design_thickness(native_mm,'baseline_native',source)]+[
                            s for s in specifications if s.get('design_basis')=='range_5mm_step' and number(s['value'])!=native_mm]
                if not specifications:
                    excluded.append({'slot_id':slot['slot_id'],'binding':deepcopy(member['binding']),
                        'reason':'RANGE_WITHOUT_5MM_STEP' if kind=='range' else 'SINGLE_DISCRETE_QUALIFIED_SOURCE_THICKNESS_UNAVAILABLE'})
                    continue
            if recipe_policy and not fixed_recipe and adopted_recipe_selection(member):
                fixed_recipe = True
            choices.append({'slot_id':slot['slot_id'],
                'candidate_record_ref':None if member is slot else member['binding']['imported_record_ref'],
                'candidate_source_binding':None if member is slot else member['binding']})
            descriptors.append((slot['binding']['current_slot_instance_id'],member is slot,specifications))
    packets=port.store_external_wall_example_options(parent_current=current,choices=choices)
    by_instance={}
    for (instance,is_current,specifications),packet in zip(descriptors,packets):
        for specification in specifications:
            derived=type(specification) is dict and 'design_basis' in specification
            option={'option_id':'example-option:'+(digest({'packet':packet,'registered_source_thickness':specification})
                    if derived else digest(packet)),'packet':packet,'packet_sha256':digest(packet),
                'registered_source_thickness':specification}
            by_instance.setdefault(instance,[]).append(option)
            if is_current and (not derived or specification['design_basis']=='baseline_native'):
                baseline[instance]=option['option_id']
    for slot in parent['slots']:
        instance=slot['binding']['current_slot_instance_id'];options=by_instance.get(instance,[])
        need(options,'EXAMPLE_SLOT_REGISTERED_SPECIFICATIONS_UNAVAILABLE:'+slot['slot_id'])
        identity={'slot_instance_id':instance,'canonical_slot_id':slot['slot_id']}
        if slot['slot_id'] in fixed_ids:
            from .component_preparation import fixed_native_thickness
            option,=options
            fixed.append({**identity,'fixed_option':option,'option_ref':option['packet']['quantity_model_ref'],
                'fixed_native_thickness':fixed_native_thickness(parent,slot)})
            baseline.pop(instance)
        else:
            variable.append({**identity,'legal_options':options})
    def projection(path,value):return {'path':path,'sha256':digest(value)}
    background={**projection(current['preparation_id'],parent),'canonical_preparation':current}
    value={'schema_version':INITIAL_INPUT_SCHEMA,'fixture_only':False,'component_category':command['component_category'],
        'component_instance_id':parent['scope']['component_instance_id'],'selected_catalogue':deepcopy(owner.catalogue),
        'frozen_scope':{k:deepcopy(parent['scope'][k]) for k in ('project_id','assessment_session_id','snapshot_id','catalogue_ref')},
        'frozen_bim_ref':projection(current['preparation_id']+'#/capture',parent['capture']),
        'assessment_context_ref':projection(current['preparation_id']+'#/ENV_context',parent['ENV_context']),
        'dependency_graph_ref':projection(current['preparation_id']+'#/slots',parent['slots']),
        'background_input_ref':background,'complete_required_background':True,'background_affected_by_variable_slots':True,
        'accepted_pool_commit_ref':projection(current['preparation_id']+'#/candidate_pools',[s['candidate_pool']['pool_ref']
            for s in parent['slots'] if s['slot_id'] not in fixed_ids]),
        'source_qualification_ref':projection(current['preparation_id']+'#/source_validations',[s['source_field_views'] for s in parent['slots']]),
        'reported_dimensions_ref':(projection(current['preparation_id']+'#/capture/optimization_native_inputs',parent['capture']['optimization_native_inputs']) if component else
            projection(current['preparation_id']+'#/capture/observation/state_before/compound_structure',parent['capture']['observation']['state_before']['compound_structure'])),
        'actual_native_width':width,'variable_slots':variable,'fixed_slots':fixed,'baseline_genome':baseline if len(baseline)==len(variable) else None,
        'opened_slot_instance_ids':[r['slot_instance_id'] for r in variable],
        'objective_definition_ref':initial_objective_definition_ref(fixed_recipe=fixed_recipe),'execution_scope':command['execution_scope'],
        'thickness_policy':POLICY,'thickness_limits_mm':bounds,
        'candidate_quantity_method_ref':selected_method(parent=parent) if component else selected_method(),
        'candidate_quantity_class':'candidate_design_estimate','candidate_reference_area':area,'excluded_option_inputs':excluded,('component_command' if component else 'example_command'):deepcopy(command)}
    if component:
        value['scientific_scope']=deepcopy(parent['scientific_scope'])
        value['native_quantity_route']={'schema_version':'mas-component-optimization-native-route/1.0',
            'native_input_sha256':digest(parent['capture']['optimization_native_inputs']),
            'native_observation_ref':deepcopy(parent['capture']['optimization_native_inputs']['native_observation_ref']),
            'quantity_method':parent['ENV_context']['quantity_method'],'quantity_class':'candidate_design_estimate'}
        actual_refs,actual_baseline=_accepted_baseline(owner,command,width)
        if actual_refs:value['accepted_baseline_result_refs']=actual_refs
        if actual_baseline is not None:
            from .component_preparation import native_slot
            layers = []
            for slot in parent['slots']:
                binding = slot['binding']
                measured = native_slot(parent['capture']['optimization_native_inputs'], binding)['thickness_si']
                record = binding['imported_record_ref']
                layers.append({
                    'canonical_slot_id': slot['slot_id'],
                    'native_layer_index': binding['native_layer_index'],
                    'material_identity': {'permanent_object_id': record['permanent_id'],
                                          'database_version': record['record_version']},
                    'registered_thickness_mm': str(number(measured['lexeme']) * 1000)
                    if measured.get('status') == 'available' and measured.get('unit') == 'm' else None,
                })
            actual_baseline['captured_layers'] = layers
            value['accepted_baseline'] = actual_baseline
    value['frozen_scope']['task_id']=('component-optimization-task:' if component else 'external-wall-example-task:')+digest({'request':command,'parent':current,'bounds':bounds})
    bundle=OptimizationInputBundle(value)
    owner.entry.namespace.prepare(BINDING+bundle.sha256,owner.entry.project['scope'],bundle.sha256,bundle.record())
    return bundle


def read_input_binding(journal, input_sha256):
    """Only an immutable example written by the existing original namespace qualifies."""
    from discrete_optimization_r1.contracts import OptimizationInputBundle, is_optional_component_search
    value=journal.entry.namespace.preparation(BINDING+input_sha256,journal.entry.project['scope'],input_sha256)
    bundle=OptimizationInputBundle(value)
    scope=journal.authority.policy['canonical_assessment_scope']
    need(bundle.sha256 == input_sha256 and not bundle.fixture_only and is_optional_component_search(bundle)
        and all(value['frozen_scope'][k] == scope[k] for k in ('project_id','assessment_session_id')),
        'EXAMPLE_EXACT_OWNER_INPUT_BINDING_REQUIRED')
    return {'input_sha256':input_sha256,'owner_scope':deepcopy(journal.entry.project['scope']),
        'schema_version':'mas-original-owner-example-input-binding/1.0','execution_scope':value['execution_scope']}


def candidate_view(bundle, key, archived, *, candidate=None):
    if candidate is None:
        candidate=bundle.candidate(archived['genome'])
    assessment=archived.get('owner_assessment') or {}
    options=dict(candidate['complete_option_packets'])
    fixed={row['slot_instance_id']:row for row in candidate['fixed_slots']}
    options.update({key:row['fixed_option'] for key,row in fixed.items()})
    result={'candidate_key':key,'genome':deepcopy(archived['genome']),'objectives':deepcopy(archived.get('objectives')),
        'reasons':deepcopy(archived.get('reasons',[])),'entered_search':archived.get('entered_search',False),
        'structural_proposal_rejection':archived.get('structural_proposal_rejection',False),
        'original_owner_assessment_sha256':digest(assessment) if assessment else None,
        'original_result_refs':{name:deepcopy(value) for name,value in assessment.items() if name.endswith('_ref')},
        'registered_total_thickness_mm':str(number(candidate['thickness_dimensions']['registered_total']['lexeme'])*1000),
        'composition':{slot:deepcopy(option['packet']['material_identity']) for slot,option in options.items()}}
    if archived.get('thermal_screen') is not None:
        # V2.1 experimental thermal feature: the U value that excluded this candidate (audit trail).
        result['thermal_screen']=deepcopy(archived['thermal_screen'])
    if 'initial_installation_owner_price_basis' in assessment:
        result['initial_installation_owner_price_basis']=assessment['initial_installation_owner_price_basis']
    for key in ('calculation_scope', 'ENV_qualification', 'initial_installation_qualification', 'bounded_recipe_limits', 'agent_collaboration', 'section_gwp'):
        if key in assessment:
            result[key] = deepcopy(assessment[key])
    if bundle.execution_scope=='component':
        from .candidate_quantities import _specification_width
        result['composition_by_functional_slot']=[]
        for instance_id,canonical_id,label in bundle.display_slots:
            option=options[instance_id]
            width=(number(fixed[instance_id]['fixed_native_thickness']['lexeme']) if instance_id in fixed
                   else _specification_width({'dimension_comparison':{'registered_source_thickness':option['registered_source_thickness']}}))
            result['composition_by_functional_slot'].append({'canonical_slot_id':canonical_id,
                'display_name':label,'slot_instance_id':instance_id,'material_identity':deepcopy(option['packet']['material_identity']),
                'registered_thickness_mm':str(width*1000),**({'fixed':True} if instance_id in fixed else {})})
    return result

def optimization_run_summary(view):
    from .component_report import with_component_report
    report = with_component_report(view).get('component_report') or {}
    summary = {key: value for key, value in view.items()
               if key not in ('evaluated_candidates', 'pareto_candidates')}
    summary['comparable_alternative_count'] = len(view['frontier_candidate_keys']) if report.get('status') == 'available' else None
    if report.get('baseline', {}).get('status') == 'available':
        summary['verified_gwp_reduction'] = report['baseline']['gwp_reduction']
    return summary


class ExternalWallExample:
    def __init__(self, service, port):
        from material_pipeline_integration_r1.journal import OriginalStoreOptimizationJournal
        self.service,self.port=service,port
        authority=service.pipeline_authority
        self.journal=OriginalStoreOptimizationJournal(existing_original_entry=port.owner.entry,authority=authority,capability=authority.capability)
        self.driver=port.make_example_driver(journal=self.journal)
        self.component_driver=port.make_component_driver(journal=self.journal)
        self.active={}
        self.progress={}
        self._progress_states={}
        self._progress_bundles={}
        self._progress_batches={}
        port.candidate_observer=self.candidate_completed
        port.stop_at_candidate_boundary = self.stop_at_candidate_boundary
        self.restore_gaps=[]
        self._cap_model=None;self._cap_value=None
        self._capabilities_key=None;self._capabilities_value=None
        self.saved_runs={}
        from material_pipeline_integration_r1.journal import RUN_KIND, _document
        for (raw,) in self.journal.db.execute("SELECT payload FROM records WHERE scope=? AND kind=?",(self.journal._scope,RUN_KIND)).fetchall():
            header=_document(raw)
            binding=header.get('input_binding',{})
            if binding.get('execution_scope') not in ('external_wall_example','component'):continue
            self.saved_runs[header['run_id']]=header
            service.public_optimization_runs[header['run_id']]={
                'schema_version':'mas-saved-optimization-directory-entry/1.0',
                'run_id':header['run_id'],'input_sha256':header['input_sha256'],
                'execution_scope':binding['execution_scope'],'status':'saved_not_loaded',
                'details_loaded':False,'read_starts_calculation':False}

    def read_saved(self,run_id):
        """Restore only the selected saved search; never resume its driver."""
        self.service._serial()
        need(run_id in self.saved_runs or run_id in self.service.public_optimization_runs,
             'MATERIAL_PIPELINE_OPTIMIZATION_RUN_NOT_FOUND')
        row=self.driver.read(run_id)
        self.service._journals[row['checkpoint']['input_sha256']]=self.journal
        return self.publish(row)

    def legacy_capabilities(self,model=None):
        descriptor=self.port.owner.model_descriptor() or {}
        ref=descriptor.get('accepted_model_ref')
        if self._cap_value is not None and self._cap_model==ref:return deepcopy(self._cap_value)
        from .model_acceptance import read_model
        choices=[]
        if ref is not None:
            if model is None:model=read_model(self.port.owner,ref)
            for obj in model['objects']:
                if obj['component_id']!='external_wall':continue
                observation=obj.get('native_observation') or {}
                layers=observation.get('state_before',{}).get('compound_structure',{}).get('layers',[])
                widths=[row.get('width',{}).get('si') for row in layers]
                if not widths or not all(type(w) is dict and w.get('unit')=='m' for w in widths):continue
                width={'lexeme':str(sum((number(w['lexeme']) for w in widths),Decimal(0))),'unit':'m'}
                choices.append({'component_instance_id':obj['instance_id'],'display_name':obj.get('display_name') or obj['instance_id'],
                    'maximum_total_mm':limits(width)['maximum']})
        self._cap_model=deepcopy(ref)
        self._cap_value={'schema_version':'mas-external-wall-example-capabilities/1.0',
            'enabled':self.service.pipeline_authority.policy.get('external_wall_example_policy')==EXAMPLE_POLICY,
            'accepted_model_ref':deepcopy(ref),'components':choices,'policy':deepcopy(EXAMPLE_POLICY),
            'endpoint':'/api/optimization-runs/external-wall-example','historical_restore_gaps':deepcopy(self.restore_gaps),'read_starts_calculation':False}
        return deepcopy(self._cap_value)

    def capabilities(self):
        from .component_optimization import CAPABILITIES,COMPONENT_POLICY,fixed_slots_enabled,selected_categories,scientific_scope
        from .component_native_inputs import _native_inputs
        from .model_acceptance import read_model
        descriptor=self.port.owner.model_descriptor() or {};ref=descriptor.get('accepted_model_ref')
        enabled=self.service.pipeline_authority.policy.get('component_optimization_policy')==COMPONENT_POLICY
        locking=fixed_slots_enabled(self.service.pipeline_authority)
        key=deepcopy((ref,enabled,locking,self.port.owner.catalogue,
            self.service.pipeline_authority.policy.get('external_wall_example_policy')))
        if self._capabilities_value is not None and key==self._capabilities_key:
            return deepcopy(self._capabilities_value)
        model=read_model(self.port.owner,ref) if ref is not None else None
        legacy=self.legacy_capabilities(model);components=[]
        if ref is not None:
            labels={row['slot_id']:row['display_name'] for row in self.port.owner.catalogue['material_slots']} if locking else {}
            for obj in model['objects']:
                category=obj.get('component_id')
                if category not in self.port.owner.catalogue['main_components']:continue
                native=_native_inputs(model,obj,self.port.owner.catalogue,verified_model_ref=ref)
                width=native['actual_total_thickness'];available=native['status']=='available'
                components.append({'component_instance_id':obj['instance_id'],'component_category':category,
                    'display_name':obj.get('display_name') or obj['instance_id'],
                    'maximum_total_mm':str(number(width['lexeme'])*1000) if width['status']=='available' else None,
                    'enabled':bool(enabled and available),'reason_codes':deepcopy(native['reason_codes']),
                    'input_gaps':deepcopy(native['input_gaps']), 'scientific_scope':scientific_scope(
                        self.port.owner.catalogue,category,not_applicable=native.get('not_applicable_slot_ids', ())),
                    **({'sub_components':[{'slot_id':slot['canonical_slot_id'],'display_name':labels[slot['canonical_slot_id']],
                        'thickness_mm':str(number(slot['thickness_si']['lexeme'])*1000)} for slot in native['slots']]}
                        if locking and available else {})})
        result={'schema_version':CAPABILITIES,'enabled':enabled,'accepted_model_ref':deepcopy(ref),
            'categories':selected_categories(self.port.owner.catalogue),'components':components,
            'endpoint':'/api/optimization-runs/component','policy':deepcopy(COMPONENT_POLICY),
            'historical_restore_gaps':deepcopy(self.restore_gaps),'read_starts_calculation':False,
            'legacy_external_wall_example':legacy}
        self._capabilities_key=key;self._capabilities_value=deepcopy(result)
        return result

    def command(self, value):
        from .component_optimization import parse_selected_command,COMPONENT_POLICY,fixed_slots_enabled
        command=parse_selected_command(value,catalogue=self.port.owner.catalogue);self.port._serial()
        component=command['execution_scope']=='component'
        driver=self.component_driver if component else self.driver
        policy_key,policy=('component_optimization_policy',COMPONENT_POLICY) if component else ('external_wall_example_policy',EXAMPLE_POLICY)
        need(self.service.pipeline_authority.policy.get(policy_key)==policy,
            'COMPONENT_OPTIMIZATION_SCOPED_POLICY_NOT_QUALIFIED' if component else 'EXTERNAL_WALL_EXAMPLE_SCOPED_POLICY_NOT_QUALIFIED')
        compact_pause=component and command['action']=='pause'
        prior_projection=None
        if command['action']=='start':
            existing=self.journal.read_created_request(command['request_id'])
            if existing is not None:
                saved=existing['checkpoint']['input_bundle']
                need(saved.get('component_command' if component else 'example_command')==command,'EXAMPLE_START_REQUEST_IDEMPOTENCY_CONFLICT')
                self.service._journals[existing['checkpoint']['input_sha256']]=self.journal
                return self.publish(existing)
            need(not command.get('fixed_slot_ids') or fixed_slots_enabled(self.service.pipeline_authority),
                 'OPTIMIZATION_FIXED_SLOT_READER_NOT_SELECTED')
            bundle=freeze_bundle(self.port,command)
            self.service._journals[bundle.sha256]=self.journal
            limit=command.get('evaluation_limit');seed=command.get('seed');algorithm=command.get('algorithm');generations=command.get('generations')
            if limit is not None or seed is not None or algorithm is not None or generations is not None:
                from discrete_optimization_r1.contracts import Budget
                budget={'budget':Budget(**({'distinct_evaluations':limit} if limit is not None else {}),
                    **({'seed':seed} if seed is not None else {}),**({'algorithm':algorithm} if algorithm is not None else {}),
                    **({'generations':generations} if generations is not None else {}))}
            else:
                budget={}
            row=(driver.start_component_optimization if component else driver.start_external_wall_example)(request_id=command['request_id'],bundle=bundle,**budget)
        else:
            row=driver.read(command['run_id']);state=row['checkpoint']
            need(state.get('execution_scope')==command['execution_scope'] and state['input_bundle']['component_category']==command['component_category'],
                'EXACT_OPTIONAL_COMPONENT_RUN_SCOPE_REQUIRED')
            self.service._journals[state['input_sha256']]=self.journal
            previous=state['control_requests'].get(command['request_id'])
            if previous is not None:
                need(previous=={'action':command['action'],'parameters_sha256':digest(None)},
                     'OPTIMIZATION_CONTROL_REQUEST_ID_CONFLICT')
                return self.publish(row,summary_only=compact_pause)
            if command['action'] in ('resume','recover'):
                from material_pipeline_integration_r1.project_library_lifecycle_r1 import frozen_optimization_packages
                packages=frozen_optimization_packages(self.port.owner.entry,state['input_bundle'])
                pool=self.service.__dict__.get('_shared_evidence_pool')
                need(pool is not None,'LIBRARY_ORIGINAL_OWNERS_REQUIRED')
                availability=[pool.broker.writer_call(pool.writer.material_library_status, package) for package in packages]
                reason=None
                if any(row['status']=='retired' for row in availability):
                    reason='OPTIMIZATION_FROZEN_MATERIAL_PACKAGE_RETIRED'
                else:
                    selected=self.service.user_data_packages.selected_library_release('materials')
                    if [row['release_ref'] for row in availability]!=[selected]:
                        reason='OPTIMIZATION_FROZEN_MATERIAL_PACKAGE_NOT_SELECTED'
                if reason is not None:
                    return {'schema_version':CONTROL_REFUSAL,
                        'status':'refused','reason':reason,
                        'request_id':command['request_id'],'run_id':row['run_id'],
                        'original_command_sha256':digest(command),
                        'checkpoint_revision':row['revision'],
                        'checkpoint_record_sha256':row['checkpoint_record_sha256'],
                        'control_operation_recorded':False}
            if command['action']=='recover':
                from .legacy_optimization_batch_settlement import RUN_ID, recover_selected_refusal
                if row['run_id']==RUN_ID:
                    row=recover_selected_refusal(self,row,command['request_id'])
                    return self.publish(row)
            if compact_pause:
                published=self.service.public_optimization_runs.get(row['run_id'],{})
                if (published.get('checkpoint_record_sha256')==row['checkpoint_record_sha256']
                        and 'evaluated_candidates' in published and 'pareto_candidates' in published):
                    # Pause keeps the exact preceding archive and frontier.
                    prior_projection=published
            if command['action']=='recover':
                if driver._control(row['checkpoint'],command['request_id'],'recover'):
                    row=driver._save(row,row['checkpoint'],'recovery_requested',request_id=command['request_id'])
                    continued = driver.continue_failed_reference(command['run_id']) if component else None
                    row = continued if continued is not None else driver.recover_pending_fixture(command['run_id'])
            else:
                fn={'pause':driver.pause_fixture,'cancel':driver.cancel_fixture,'resume':driver.resume_fixture}[command['action']]
                row=fn(command['run_id'],request_id=command['request_id'])
        self.active[row['run_id']]=row['checkpoint']['input_sha256']
        return self.publish(row,summary_only=compact_pause,prior_projection=prior_projection)

    def publish(self,row,*,summary_only=False,prior_projection=None):
        from discrete_optimization_r1.engine import TERMINAL
        state=row['checkpoint'];run_id=row['run_id']
        view=self.service.publish_optimization_checkpoint(input_sha256=state['input_sha256'],run_id=run_id)
        from discrete_optimization_r1.contracts import OptimizationInputBundle
        bundle=OptimizationInputBundle(state['input_bundle'])
        baseline=state['input_bundle'].get('baseline_genome')
        view.update(execution_scope=state['execution_scope'],component_instance_id=state['input_bundle']['component_instance_id'],
            parent_input_ref=state['input_bundle']['background_input_ref']['canonical_preparation'],
            thickness_limits_mm=state['input_bundle']['thickness_limits_mm'],budget=state['budget'],seed=state['budget']['seed'],
            method='pymoo 0.6.2 categorical NSGA-II Ask/Tell',
            distinct_combinations=len(state['archive'])+len((state.get('pending') or {}).get('candidates',[])),
            original_command=deepcopy(state['input_bundle'].get('component_command' if state['execution_scope']=='component' else 'example_command')),
            control_requests=deepcopy(state['control_requests']),
            input_gaps=deepcopy(state['input_bundle'].get('excluded_option_inputs',[])),
            selected_candidate=None,automatic_writeback=False,
            baseline_candidate_key=bundle.candidate(baseline)['candidate_key'] if baseline is not None else None,
            baseline_basis=('frozen_baseline_composition_in_same_candidate_quantity_method' if baseline is not None
                else 'accepted_baseline_not_in_frozen_candidate_space'),
            accepted_baseline_result_refs=deepcopy(state['input_bundle'].get('accepted_baseline_result_refs', {})),
            accepted_baseline=deepcopy(state['input_bundle'].get('accepted_baseline')),
            continuation_status='terminal' if state['status'] in TERMINAL else
                'active_original_task' if run_id in self.active else 'explicit_original_recovery_required')
        if state['execution_scope']=='component':
            view.update(component_category=state['input_bundle']['component_category'],
                scientific_scope=deepcopy(state['input_bundle']['scientific_scope']),
                native_quantity_route=deepcopy(state['input_bundle']['native_quantity_route']))
            if state['input_bundle']['fixed_slots']:
                labels={instance:label for instance,slot,label in bundle.display_slots}
                view['fixed_sub_components']=[{'display_name':labels[slot['slot_instance_id']],
                    'thickness_mm':str(number(slot['fixed_native_thickness']['lexeme'])*1000)}
                    for slot in state['input_bundle']['fixed_slots']]
        if prior_projection is None:
            view.update(evaluated_candidates=[candidate_view(bundle,key,state['archive'][key]) for key in state['archive']],
                pareto_candidates=[candidate_view(bundle,key,state['archive'][key]) for key in state['frontier_candidate_keys']])
        else:
            view.update(evaluated_candidates=prior_projection['evaluated_candidates'],
                pareto_candidates=prior_projection['pareto_candidates'])
        self.service.public_optimization_runs[run_id]=view
        try:self._update_progress(view,state,bundle)
        except Exception as error:
            view['progress_observation_gaps']=[{'phase':'progress_projection','reason':str(error)}]
            logging.getLogger(__name__).warning('Optimization progress unavailable for %s: %s',run_id,error)
        if state['status'] in TERMINAL or state['status'] in ('paused_user','paused_owner_disposition'):self.active.pop(run_id,None)
        return deepcopy(optimization_run_summary(view) if summary_only else view)

    def _update_progress(self,view,state,bundle):
        run_id=view['run_id']
        self._progress_states[run_id]=state
        self._progress_bundles[run_id]=bundle
        observed=[]
        gaps=[deepcopy(gap) for gap in getattr(self.port,'candidate_observation_gaps',{}).values()
              if gap['input_sha256']==bundle.sha256]
        pending=state.get('pending') or {}
        candidates={item['candidate_key']:item for item in pending.get('candidates',[])}
        if candidates:
            self._progress_batches[run_id]={'candidates':candidates.copy(),'command':None}
        else:
            self._progress_batches.pop(run_id,None)
        for key,item in state['archive'].items():
            if not item.get('owner_assessment') and not item.get('structural_proposal_rejection'):
                candidates[key]=bundle.candidate(item['genome'])
        namespace=self.port.owner.entry.namespace
        scope=state['input_bundle']['background_input_ref']['canonical_preparation']['scope']
        for key,candidate in candidates.items():
            identity=self._observation_identity(run_id,bundle.sha256,key)
            try:
                if namespace.known_preparation_state(identity['id'],scope,identity['sha'])['state']!='NOT_STARTED':
                    receipt=namespace.preparation(identity['id'],scope,identity['sha'])
                    observed.append(self._restore_observation(bundle,candidate,identity,receipt))
            except Exception as error:
                gaps.append({'candidate_key':key,'phase':'observation_restore','reason':str(error)})
        view['progress_observation_gaps']=gaps
        from .optimization_progress import component_gwp_scale, progress_view
        baseline = view.get('accepted_baseline') or {}
        scale = baseline.get('gwp_section_scale')
        held = getattr(self.port.owner, '_held_model_publication', None)
        if held is not None:
            summary = held.summaries.get(baseline.get('component_instance_id'))
            scale = component_gwp_scale(summary, baseline) or scale
        self.progress[run_id]=progress_view(view,state,observed=observed,gwp_scale=scale)
        self.progress[run_id]['_observed']={item['candidate_key'] for item in observed}
        self._publish_progress(run_id)

    @staticmethod
    def _observation_identity(run_id,input_sha,candidate_key):
        binding={'run_id':run_id,'input_sha256':input_sha,'candidate_key':candidate_key}
        sha=digest(binding)
        return {**binding,'id':'canonical-optimization-observation:'+sha,'sha':sha}

    @staticmethod
    def _observed_candidate(bundle,candidate,assessment):
        from discrete_optimization_r1.contracts import eligible_objectives, OptimizationError
        try:values,reasons=eligible_objectives(bundle,candidate,assessment)
        except OptimizationError as error:values,reasons=None,[error.code]
        return candidate_view(bundle,candidate['candidate_key'],{'genome':candidate['genome'],
            'objectives':values,'reasons':reasons,'owner_assessment':assessment,'entered_search':False},candidate=candidate)

    @staticmethod
    def _restore_observation(bundle,candidate,identity,receipt):
        need(receipt.get('identity')==identity and receipt.get('candidate_key')==candidate['candidate_key']
            and receipt.get('observation_only') is True and receipt.get('batch_settled') is False,
            'OPTIMIZATION_SAVED_PROGRESS_IDENTITY_CHANGED')
        if receipt.get('schema_version')=='mas-saved-candidate-observation/1.0':
            return ExternalWallExample._observed_candidate(bundle,candidate,receipt['assessment'])
        from .optimization_progress import finite_pair
        from discrete_optimization_r1.contracts import reference
        view=receipt['projection']
        need(receipt.get('schema_version')==OBSERVATION_SCHEMA and type(view) is dict
            and {'objectives','reasons','original_owner_assessment_sha256','original_result_refs'} <= set(view) <= set(OBSERVATION_FIELDS)
            and (view['objectives'] is None or finite_pair(view['objectives']))
            and type(view['reasons']) is list and all(type(item) is str for item in view['reasons'])
            and type(view['original_result_refs']) is dict
            and type(view['original_owner_assessment_sha256']) is str
            and len(view['original_owner_assessment_sha256'])==64
            and all(c in '0123456789abcdef' for c in view['original_owner_assessment_sha256']),
            'OPTIMIZATION_SAVED_PROGRESS_PROJECTION_CHANGED')
        for ref in view['original_result_refs'].values():
            if ref is not None:
                reference(ref)
        return {**candidate_view(bundle,candidate['candidate_key'],{'genome':candidate['genome']},candidate=candidate),**view}

    def stop_at_candidate_boundary(self, command, bundle):
        """Apply the queued original stop once the preceding candidate is saved."""
        self.port._serial()
        activity = getattr(self.port.transport.commands, 'activity', None)
        if activity is None:
            return False
        for run_id in self._progress_batches:
            state = self._progress_states[run_id]
            if state['pending']['batch_id'] != command['request_id']:
                continue
            need(state['input_sha256'] == bundle.sha256, 'OPTIMIZATION_STOP_EXACT_PENDING_INPUT_REQUIRED')
            request = activity.queued_optimization_stop(run_id, state['execution_scope'],
                                                        state['input_bundle']['component_category'])
            if request is None:
                return False
            # Use the same idempotent command and journal writer as the queue.
            # Its eventual dequeue reads this recorded request without reapplying it.
            result = self.command(request)
            return result['status'] == 'cancel_requested'
        return False

    def candidate_completed(self,command,candidate,assessment):
        # The existing serial Owner calls this only after the domain saves return.
        self.port._serial()
        matches=[run for run in self._progress_batches
            if self._progress_states[run]['pending']['batch_id']==command['request_id']]
        need(len(matches)==1,'OPTIMIZATION_PROGRESS_EXACT_PENDING_BATCH_REQUIRED')
        run=matches[0];state=self._progress_states[run];bundle=self._progress_bundles[run]
        batch=self._progress_batches[run]
        key=candidate['candidate_key']
        if batch['command'] is not command:
            need(digest(command['input_bundle'])==bundle.sha256,'OPTIMIZATION_PROGRESS_EXACT_PENDING_BATCH_REQUIRED')
            batch['command']=command
        need(batch['candidates'].get(key)==candidate and key not in state['archive'],
             'OPTIMIZATION_PROGRESS_EXACT_CANDIDATE_REQUIRED')
        view=self._observed_candidate(bundle,candidate,assessment)
        identity=self._observation_identity(run,bundle.sha256,key)
        scope=state['input_bundle']['background_input_ref']['canonical_preparation']['scope']
        namespace=self.port.owner.entry.namespace
        progress=self.progress[run]
        observed=progress['_observed']
        if key in observed:
            old=namespace.preparation(identity['id'],scope,identity['sha'])
            need(self._restore_observation(bundle,candidate,identity,old)==view,'OPTIMIZATION_PROGRESS_ORIGINAL_READBACK_CHANGED')
            return
        from .optimization_progress import compact_candidate, finite_pair
        point=compact_candidate(view,progress.get('display_reference_area'),progress.get('gwp_section_scale')) if finite_pair(view['objectives']) else None
        counts={**progress['counts']}
        counts['completed']+=1
        counts['usable' if point is not None else 'input_rejected']+=1
        work='unresolved' if progress['batch_outcome']['owner_disposition']=='unknown' else 'in_flight'
        need(counts[work]>0,'OPTIMIZATION_PROGRESS_PENDING_COUNT_CHANGED')
        counts[work]-=1
        reasons=progress['reasons'].copy()
        for reason in set(view['reasons']):
            reasons[reason]=reasons.get(reason,0)+1
        outcome=progress['batch_outcome'].copy()
        if not counts[work] and outcome['phase']=='candidate_execution':
            outcome['phase']='settled'
        changes={'counts':counts,'reasons':reasons,'batch_outcome':outcome,'partial_batch_count':len(observed)+1}
        receipt=self._observation_receipt(namespace,identity,assessment,view)
        namespace.prepare(identity['id'],scope,identity['sha'],receipt)
        need(namespace.preparation(identity['id'],scope,identity['sha'])==receipt,'OPTIMIZATION_PROGRESS_ORIGINAL_READBACK_CHANGED')
        self.port.transport.append_optimization_progress(run,progress['revision'],changes,point)
        observed.add(key)
        if point is not None:
            progress['points'].append(point)
        progress.update(changes)
        self._observe_runtime_progress(progress)

    def _observation_receipt(self,namespace,identity,assessment,view):
        from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding
        authority=self.service.pipeline_authority
        installed=getattr(authority,'_installed_runtime',None)
        fields={'identity':identity,'candidate_key':identity['candidate_key'],'observation_only':True,'batch_settled':False}
        if type(installed) is InstalledRuntimeBinding and installed.optimization_observation_write_format(namespace)==OBSERVATION_SCHEMA:
            return {**fields,'schema_version':OBSERVATION_SCHEMA,
                'projection':{field:view[field] for field in OBSERVATION_FIELDS if field in view}}
        return {**fields,'schema_version':'mas-saved-candidate-observation/1.0','assessment':assessment}

    def _publish_progress(self,run):
        progress={key:value for key,value in self.progress[run].items() if key!='_observed'}
        self.port.transport.publish_optimization_progress(run,progress,
            run_view=self.service.public_optimization_runs[run])
        self._observe_runtime_progress(progress)

    def _observe_runtime_progress(self,progress):
        observe=getattr(self.service,'publish_runtime_progress',None)
        if observe is not None:
            observe('optimization',{key:progress[key] for key in ('run_id','input_sha256','revision',
                'status','checkpoint_record_sha256','partial_batch_count')} |
                {'saved_candidate_count':len(progress['points']), 'completed_count':progress['counts']['completed']})

    def tick(self):
        changed=False
        for run_id in list(self.active):
            before=self.driver.read(run_id)
            driver=self.component_driver if before['checkpoint'].get('execution_scope')=='component' else self.driver
            try:
                after=(driver.tick_component_optimization if driver is self.component_driver else driver.tick_external_wall_example)(run_id)
            except ValueError as error:
                state=before['checkpoint'];state['status']='failed';state['stop_reason']=str(error)
                after=driver._save(before,state,'failed',reason=str(error))
            if before['revision']!=after['revision']:
                self.publish(after);changed=True
        return changed
