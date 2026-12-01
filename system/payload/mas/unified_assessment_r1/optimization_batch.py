"""Original serial scientific Owner batch port; no worker Store or second writer.

Prepared option documents are immutable task inputs in the existing namespace.
They carry exact source/Use/quantity bindings, never grants supplied by the solver.
Routine search stays disabled; the explicit external-wall example uses these same ports.
"""
import copy
import hashlib
import json
import math
import threading
from decimal import Decimal

from discrete_optimization_r1.contracts import (OriginalBatchFailure, USER_STOP_AT_CANDIDATE_BOUNDARY,
                                                batch_failure, exact_batch_failure, uses_initial_installation)
from .canonical_env_evaluator import canonical, digest
from .canonical_preparation import need
from .domain_execution import (execute_prepared_domain, parent_input, component_objective,
    _result_storage_format, _seal_canonical_result)

OPERATION = 'canonical_optimization_assess_batch'
OPTION_SCHEMA = 'mas-canonical-optimization-prepared-option/1.0'
BATCH_SCHEMA = 'mas-canonical-optimization-batch-result/1.0'
INITIAL_BATCH_SCHEMA = 'mas-canonical-optimization-batch-result/1.1'
BATCH_INPUT_SCHEMA = 'mas-canonical-optimization-batch-input/1.1'
BATCH_TERMINAL_SCHEMA = 'mas-canonical-optimization-batch-terminal/1.0'
COMPONENT_DESIGN_OPTION = 'component_design_option'


def _batch_schema(bundle):
    from discrete_optimization_r1.contracts import uses_initial_installation
    return INITIAL_BATCH_SCHEMA if uses_initial_installation(bundle) else BATCH_SCHEMA


def _ref(saved):
    return {**{key:saved[key] for key in ('result_id','result_sha256')},'sha256':saved['result_sha256']}


def _solver_number(value):
    if value is None:
        return None
    number = float(value)
    exact = Decimal(value)
    if not math.isfinite(number) or exact == exact.to_integral_value() and Decimal.from_float(number) != exact:
        return None
    return number


def _example_coverage_matches(parent, env_facts, *, reference_method=None):
    """Reuse source-declared method coverage; no main assessment is calculated."""
    from .canonical_env_evaluator import resolve_C_coverage, C_coverage_comparison_key
    # The versioned package-total policy compares each composition's own
    # qualified terminal selection. Historical range policies retain their
    # original identical-C-coverage comparison below.
    if reference_method == 'gwp-environment-uuid-at-model-layer-thickness/1.5':
        expected = [slot['slot_id'] for slot in parent['slots']]
        rows = env_facts.get('slots', [])
        ids = [slot['slot_id'] for slot in rows]
        if not expected or len(expected) != len(set(expected)) or len(ids) != len(set(ids)) or set(ids) != set(expected):
            return False
        for slot in rows:
            result = slot.get('ENV') or {}
            try:
                coverage = resolve_C_coverage(result['input_object'])
                if (result.get('input_context') != parent['ENV_context']
                        or result.get('context_sha256') != parent['ENV_context']['context_sha256']
                        or result.get('cumulative_excluding_D', {}).get('status') != 'available'
                        or not coverage['selected_C_modules']
                        or result.get('selected_C_modules') != coverage['selected_C_modules']
                        or result.get('coverage_comparison_key') != C_coverage_comparison_key(parent['ENV_context'], coverage)):
                    return False
            except (KeyError, ValueError, TypeError):
                return False
        return True
    expected={}
    for slot in parent['slots']:
        keys=set()
        for member in [slot,*slot.get('candidate_pool',{}).get('members',[])]:
            try:
                coverage=resolve_C_coverage(member['ENV_input'])
                if not coverage['selected_C_modules']:continue
                keys.add(C_coverage_comparison_key(parent['ENV_context'],coverage))
                # A declared current coverage is an exact scope anchor, even
                # when its independent actual result or other modules are gaps.
                if member is slot:break
            except (KeyError,ValueError,TypeError):
                continue
        if len(keys)!=1:return False
        expected[slot['slot_id']]=next(iter(keys))
    rows=env_facts.get('slots',[])
    return (len(rows)==len(expected) and {s['slot_id'] for s in rows}==set(expected)
        and all((s.get('ENV') or {}).get('coverage_comparison_key')==expected[s['slot_id']] for s in rows))


def _bounded_recipe_limits(facts):
    limits = []
    for slot in facts['slots']:
        result = slot.get('ENV') or {}
        recipe = result.get('input_object', {}).get('factors', {}).get('A1-A3', {}).get('fixed_recipe') or {}
        method = recipe.get('bounded_method_context') or {}
        if method.get('classification') == 'bounded_early_design_recipe':
            terminal = recipe.get('terminal_declaration') or {}
            limits.append({'slot_id':slot['slot_id'],'classification':method['classification'],
                'common_method_proven':method.get('common_method_proven'),
                'source_proven_handover':terminal.get('source_proven_handover'),
                'selected_C_modules':copy.deepcopy(result.get('selected_C_modules')),
                'coverage_limit':terminal.get('coverage_limit')})
    return limits


def quantity_composition_sha256(slots):
    return digest([{'slot_id':row['slot_id'],'library_identity':row['binding']['library_identity'],
        'native_quantity':row['native_quantity'],'dimension_comparison':row['dimension_comparison']}
        for row in slots])


class OriginalAssessmentBatchPort:
    """The injected protocol implementation uses the same queue, Owners and DB."""
    fixture_only = False

    def __init__(self, *, original_owner, transport):
        from .canonical_owner import CanonicalAssessmentOwner
        need(type(original_owner) is CanonicalAssessmentOwner,
             'OPTIMIZATION_GENUINE_ORIGINAL_ASSESSMENT_OWNER_REQUIRED')
        self.owner, self.transport = original_owner, transport
        self.broker = original_owner.service.shared_broker
        self._thread = threading.get_ident()

    def _serial(self, operation='analyze_assessment'):
        need(threading.get_ident() == self._thread, 'OPTIMIZATION_ORIGINAL_SERIAL_OWNER_REQUIRED')
        self.owner._permission(operation)

    def make_driver(self, *, journal):
        """Bind the existing Ask/Tell driver; its public search gate stays closed."""
        from material_pipeline_integration_r1.journal import OriginalStoreOptimizationJournal
        from discrete_optimization_r1.engine import OptimizationDriver
        self._serial('read_assessment')
        need(type(journal) is OriginalStoreOptimizationJournal and journal.fixture_only is False
            and journal.entry is self.owner.entry and journal.owner is self.owner.entry.owner
            and journal.db is self.owner.entry.db,'OPTIMIZATION_SAME_GENUINE_ORIGINAL_JOURNAL_REQUIRED')
        journal._guard()
        return OptimizationDriver(broker=self.broker,assessment_owner=self,journal=journal)

    def make_example_driver(self, *, journal):
        """Explicit example only, still borrowing the same genuine original Store."""
        driver=self.make_driver(journal=journal)
        driver._example_enabled=True
        return driver

    def make_component_driver(self, *, journal):
        driver=self.make_driver(journal=journal)
        driver._component_enabled=True
        return driver

    def validate_component_input(self,bundle):
        from discrete_optimization_r1.contracts import is_component_optimization, uses_fixed_recipe_cost
        from .component_optimization import COMPONENT_POLICY, COMPONENT_FIXED_RECIPE_COST_POLICY
        self._serial()
        need(self.owner.service.pipeline_authority.policy.get('component_optimization_policy')==COMPONENT_POLICY,
            'COMPONENT_OPTIMIZATION_SCOPED_POLICY_NOT_QUALIFIED')
        need(is_component_optimization(bundle) and not bundle.fixture_only,'EXPLICIT_COMPONENT_OPTIMIZATION_REQUIRED')
        value=bundle.record();background=value['background_input_ref'];current=background.get('canonical_preparation')
        if uses_fixed_recipe_cost(value):
            need(self.owner.service.pipeline_authority.policy.get('component_fixed_recipe_cost_policy')==COMPONENT_FIXED_RECIPE_COST_POLICY,
                'COMPONENT_FIXED_RECIPE_COST_SCOPED_POLICY_NOT_QUALIFIED')
        need(type(current) is dict and set(current)=={'preparation_id','input_sha256','scope'}
            and background['sha256']==current['input_sha256'] and background['path']==current['preparation_id'],
            'COMPONENT_EXACT_ORIGINAL_PARENT_PREPARATION_REQUIRED')
        need(all(current['scope'].get(k)==value['frozen_scope'][k] for k in ('project_id','assessment_session_id','snapshot_id'))
            and current['scope']['component_instance_id']==value['component_instance_id']
            and current['scope']['component_category']==value['component_category'],'COMPONENT_EXACT_PARENT_SCOPE_REQUIRED')
        parent=parent_input(self.owner,current)
        need(parent.get('execution_scope')=='component','COMPONENT_EXACT_PARENT_EXECUTION_REQUIRED')
        need(parent.get('fixed_slot_ids',[])==value['component_command'].get('fixed_slot_ids',[]),
             'OPTIMIZATION_FIXED_SLOT_PARENT_SCOPE_CHANGED')
        self.owner._revalidate({**parent,'lifecycle_cost_input':None})

    def validate_example_input(self, bundle):
        from discrete_optimization_r1.contracts import is_external_wall_example
        self._serial()
        need(is_external_wall_example(bundle) and not bundle.fixture_only,'EXTERNAL_WALL_EXAMPLE_ONLY')
        value=bundle.record()
        background=value['background_input_ref'];current=background.get('canonical_preparation')
        need(type(current) is dict and set(current)=={'preparation_id','input_sha256','scope'}
            and background['sha256']==current['input_sha256'] and background['path']==current['preparation_id'],
            'EXAMPLE_EXACT_ORIGINAL_PARENT_PREPARATION_REQUIRED')
        need(all(current['scope'].get(k)==value['frozen_scope'][k] for k in ('project_id','assessment_session_id','snapshot_id'))
            and current['scope']['component_instance_id']==value['component_instance_id'],'EXAMPLE_EXACT_PARENT_SCOPE_REQUIRED')
        parent=parent_input(self.owner,current)
        need(parent['scope']['component_category']=='external_wall','EXTERNAL_WALL_EXAMPLE_ONLY')
        self.owner._revalidate({**parent,'lifecycle_cost_input':None})

    @staticmethod
    def _command(batch_id, input_bundle, candidates):
        from discrete_optimization_r1.contracts import OptimizationInputBundle
        need(type(input_bundle) is OptimizationInputBundle and not input_bundle.fixture_only,
             'OPTIMIZATION_NORMAL_PREPARED_INPUT_REQUIRED')
        need(type(batch_id) is str and batch_id and type(candidates) is list and 0 < len(candidates) <= 64,
             'OPTIMIZATION_BOUNDED_EXACT_BATCH_REQUIRED')
        need(all(canonical(input_bundle.candidate(row['genome'])) == canonical(row) for row in candidates)
            and len({row['candidate_key'] for row in candidates}) == len(candidates),
            'OPTIMIZATION_EXACT_CANDIDATE_MEMBERSHIP_REQUIRED')
        return {'request_id':batch_id,'input_bundle':input_bundle.record(),'candidates':copy.deepcopy(candidates)}

    def evaluate_batch(self, *, batch_id, input_bundle, candidates):
        """A broker worker only submits/waits for the original serial Future."""
        command = self._command(batch_id,input_bundle,candidates)
        future = self.transport._queue_agent_command(OPERATION,command,canonical(command))
        status,raw = future.result()
        value = json.loads(raw)
        if status != 200:
            if exact_batch_failure(command,value):
                raise OriginalBatchFailure(value['reason'],value['phase'])
            raise OriginalBatchFailure('OWNER_BATCH_RESPONSE_UNKNOWN','transport_response_unknown')
        need(type(value) is dict and value.get('schema_version') == _batch_schema(input_bundle)
             and value.get('batch_id') == batch_id and value.get('input_sha256') == input_bundle.sha256
             and value.get('original_command_sha256') == digest(command)
             and value.get('candidate_keys') == [row['candidate_key'] for row in candidates],
             'OPTIMIZATION_EXACT_ORIGINAL_BATCH_RESPONSE_REQUIRED')
        return value['assessments']

    def _binding(self, command):
        from discrete_optimization_r1.contracts import OptimizationInputBundle
        bundle = OptimizationInputBundle(command['input_bundle'])
        self._command(command['request_id'],bundle,command['candidates'])
        source = bundle.record()['background_input_ref'].get('canonical_preparation')
        need(type(source) is dict and set(source) == {'preparation_id','input_sha256','scope'},
             'OPTIMIZATION_EXACT_ORIGINAL_PARENT_PREPARATION_REQUIRED')
        need(bundle.record()['background_input_ref']['sha256'] == source['input_sha256']
            and bundle.record()['background_input_ref'].get('path') == source['preparation_id'],
             'OPTIMIZATION_PARENT_REFERENCE_HASH_OR_LOCATOR_CHANGED')
        frozen = bundle.record()['frozen_scope']
        need(all(source['scope'].get(k) == frozen[k] for k in ('project_id','assessment_session_id','snapshot_id'))
             and source['scope']['component_instance_id'] == bundle.record()['component_instance_id'],
             'OPTIMIZATION_EXACT_PARENT_SCOPE_REQUIRED')
        # Keep the historical logical digest for completed and interrupted exact lookups.
        value = {'schema_version':'mas-canonical-optimization-batch-input/1.0',
            'parent_current':source,**command}
        sha = digest(value)
        batch = {'schema_version':BATCH_INPUT_SCHEMA,'batch_id':command['request_id'],
            'parent_current':source,'input_sha256':bundle.sha256,
            'candidate_keys':[row['candidate_key'] for row in command['candidates']],
            'original_command_sha256':digest(command),'legacy_logical_batch_sha256':sha}
        if uses_initial_installation(bundle):
            batch['objective_definition_ref'] = command['input_bundle']['objective_definition_ref']
        return bundle,source,batch,'canonical-optimization-batch:'+command['request_id'],sha

    def store_prepared_option(self, *, parent_current, prepared_input_ref, slot_id, candidate_record_ref=None, candidate_source_binding=None):
        """Link an original saved scientific preparation, not caller-made facts."""
        self._serial()
        parent=parent_input(self.owner,parent_current)
        source=self.owner.entry.namespace.preparation(prepared_input_ref['preparation_id'],
            prepared_input_ref['scope'],prepared_input_ref['input_sha256'])
        need(digest(source) == prepared_input_ref['input_sha256']
             and source['scope'] == parent_current['scope'], 'OPTIMIZATION_ORIGINAL_PREPARED_OPTION_SCOPE_CHANGED')
        document=self._prepared_option_document(parent_current=parent_current,parent=parent,
            prepared_input_ref=prepared_input_ref,source=source,slot_id=slot_id,
            candidate_record_ref=candidate_record_ref,candidate_source_binding=candidate_source_binding)
        if document['quantity_basis'].get('quantity_class')=='candidate_design_estimate':
            self.owner._revalidate(source)
        else:
            self.owner._revalidate({**parent,'slots':[document['prepared_slot']],'lifecycle_cost_input':None})
        with self.owner.entry.mutex:
            self._serial()
            return self._persist_prepared_option(document)

    def _prepared_option_document(self, *, parent_current, parent, prepared_input_ref, source,
            slot_id, candidate_record_ref=None, candidate_source_binding=None):
        rows = [row for row in source['slots'] if row['slot_id'] == slot_id]
        need(len(rows) == 1,'OPTIMIZATION_UNIQUE_ORIGINAL_PREPARED_SLOT_REQUIRED')
        prepared_slot = rows[0]
        index = source['slots'].index(prepared_slot)
        pointer = '/slots/'+str(index)
        if candidate_record_ref is not None:
            members = prepared_slot.get('candidate_pool',{}).get('members',[])
            matches = [(i,row) for i,row in enumerate(members) if row['binding']['imported_record_ref'] == candidate_record_ref
                and (candidate_source_binding is None or row['binding'] == candidate_source_binding)]
            need(len(matches) == 1,'OPTIMIZATION_EXACT_PREPARED_POOL_OPTION_NOT_UNIQUE')
            member_index,prepared_slot = matches[0]
            pointer += '/candidate_pool/members/'+str(member_index)
        def projection(field, value):
            return {'path':prepared_input_ref['preparation_id']+'#'+pointer+'/'+field,
                'sha256':digest(value),'original_preparation':copy.deepcopy(prepared_input_ref)}
        packet_fields = {'material_identity':copy.deepcopy(prepared_slot['binding']['library_identity']),
            'release_ref':projection('binding/imported_record_ref',prepared_slot['binding']['imported_record_ref']),
            'physical_spec_ref':projection('physical_profile',prepared_slot['physical_profile']),
            'thickness_choice_ref':projection('dimension_comparison',prepared_slot['dimension_comparison']),
            'env_profile_ref':projection('ENV_input',prepared_slot['ENV_input']),
            'eco_profile_ref':projection('ECO',prepared_slot['ECO']),
            'use_relation_ref':projection('source_Use',prepared_slot['source_Use'])}
        quantity_basis = source.get('candidate_quantity_model')
        if prepared_input_ref == parent_current:
            quantity_basis = {'route':'frozen_native_quantity','original_prepared_input':copy.deepcopy(prepared_input_ref)}
            if candidate_record_ref is not None and parent.get('execution_scope') == 'component':
                from .candidate_quantities import component_design_method_ref
                quantity_basis.update(route=COMPONENT_DESIGN_OPTION, qualification_ref=component_design_method_ref(parent=parent))
        else:
            need(type(quantity_basis) is dict and quantity_basis.get('parent_current') == parent_current,
                 'OPTIMIZATION_ORIGINAL_CANDIDATE_QUANTITY_BINDING_REQUIRED')
        from discrete_optimization_r1.contracts import PACKET_FIELDS
        need(set(packet_fields) == PACKET_FIELDS - {'quantity_model_ref'},'OPTIMIZATION_COMPLETE_OPTION_BINDINGS_REQUIRED')
        need(prepared_slot['binding']['library_identity'] == packet_fields['material_identity'],
             'OPTIMIZATION_PREPARED_OPTION_IDENTITY_CHANGED')
        baseline = next((slot for slot in parent['slots'] if slot['slot_id'] == prepared_slot['slot_id']),None)
        need(baseline is not None,'OPTIMIZATION_OPTION_OUTSIDE_FROZEN_SLOT_INVENTORY')
        route = quantity_basis.get('route')
        if route in ('frozen_native_quantity', COMPONENT_DESIGN_OPTION):
            native, original = prepared_slot['native_quantity'], baseline['native_quantity']
            if route == COMPONENT_DESIGN_OPTION:
                # A saved product mass belongs to its own record and Use. The
                # option is resolved to a separate qualified design quantity.
                native = {k:v for k,v in native.items() if k != 'mass'}
                original = {k:v for k,v in original.items() if k != 'mass'}
            need(native == original and
                prepared_slot['dimension_comparison']['actual_native_width'] == baseline['dimension_comparison']['actual_native_width'],
                'OPTIMIZATION_BASELINE_QUANTITY_CANNOT_STAND_FOR_CHANGED_THICKNESS')
        else:
            need(route == 'qualified_design_quantity' and quantity_basis.get('qualification_ref')
                 and prepared_slot.get('quantity_model_binding') == quantity_basis
                 and quantity_basis.get('quantity_composition_sha256') == quantity_composition_sha256(source['slots']),
                 'OPTIMIZATION_QUALIFIED_CANDIDATE_SPECIFIC_QUANTITY_REQUIRED')
        document = {'schema_version':OPTION_SCHEMA,'parent_current':copy.deepcopy(parent_current),
            'packet_fields':copy.deepcopy(packet_fields),'prepared_slot':copy.deepcopy(prepared_slot),
            'quantity_basis':copy.deepcopy(quantity_basis),'original_prepared_input':copy.deepcopy(prepared_input_ref)}
        return document

    def _persist_prepared_option(self, document):
        sha=digest(document);identifier='canonical-optimization-option:'+sha
        scope=document['parent_current']['scope']
        self.owner.entry.namespace.prepare(identifier,scope,sha,document)
        need(self.owner.entry.namespace.preparation(identifier,scope,sha)==document,
            'OPTIMIZATION_PREPARED_OPTION_READBACK_CHANGED')
        return {**document['packet_fields'],'quantity_model_ref':{'path':identifier,'sha256':sha,'bytes':len(canonical(document))}}

    def store_external_wall_example_options(self, *, parent_current, choices):
        """One bounded immutable parent read; retain original source checks and writer."""
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with protected_admission_replay():
            self._serial()
            parent=parent_input(self.owner,parent_current)
            need(parent.get('execution_scope')=='component' or (parent.get('execution_scope')=='external_wall_example'
                and parent['scope']['component_category']=='external_wall'),'EXPLICIT_OPTIONAL_COMPONENT_SEARCH_ONLY')
            need(type(choices) is list and bool(choices),'EXACT_EXAMPLE_OPTION_INVENTORY_REQUIRED')
            # Recheck mutable record/Use validity at the original commit boundary.
            self.owner._revalidate({**parent,'lifecycle_cost_input':None})
            with self.owner.entry.mutex:
                self._serial()
                packets=[]
                for choice in choices:
                    document=self._prepared_option_document(parent_current=parent_current,parent=parent,
                        prepared_input_ref=parent_current,source=parent,**choice)
                    packets.append(self._persist_prepared_option(document))
                self.owner.entry._same_original_store()
            # A changed source cannot produce a usable final example input binding.
            self.owner._revalidate({**parent,'lifecycle_cost_input':None})
            return packets

    def prepare_candidate_quantity_plan(self, *, parent_current, selections):
        """Persist a bounded plan on the original namespace, never a search grant."""
        from .candidate_quantities import prepare_quantity_plan
        self._serial()
        parent=parent_input(self.owner,parent_current)
        plan=prepare_quantity_plan(parent,parent_current=parent_current,selections=selections)
        sha=digest(plan);identifier='canonical-candidate-quantity-plan:'+sha
        with self.owner.entry.mutex:
            self._serial()
            self.owner.entry.namespace.prepare(identifier,parent_current['scope'],sha,plan)
            need(self.owner.entry.namespace.preparation(identifier,parent_current['scope'],sha)==plan,
                 'CANDIDATE_QUANTITY_PLAN_ORIGINAL_READBACK_CHANGED')
            self.owner.entry._same_original_store()
        return dict(plan_ref=dict(path=identifier,sha256=sha,bytes=len(canonical(plan))),plan=plan,
            scientific_admission_created=False,formal_search_runtime_enabled=False)

    def prepare_candidate_design_input(self, *, parent_current, selections, method_ref, reference_area,
            input_bundle, opened_slot_instance_ids):
        """Persist the explicitly adopted estimate in the same original namespace."""
        from discrete_optimization_r1.contracts import OptimizationInputBundle,uses_initial_installation
        self._serial()
        parent=parent_input(self.owner,parent_current)
        need(type(input_bundle) is OptimizationInputBundle and not input_bundle.fixture_only and uses_initial_installation(input_bundle),
            'CANDIDATE_DESIGN_EXISTING_INITIAL_OBJECTIVE_FREEZE_REQUIRED')
        value=input_bundle.record()
        _,bound_parent,_,_,_=self._binding(self._command('candidate-design-preparation:'+digest(value),input_bundle,
            [input_bundle.candidate(value['baseline_genome'])]))
        need(bound_parent==parent_current and value['background_input_ref'].get('canonical_preparation')==parent_current,
            'CANDIDATE_DESIGN_EXACT_EXISTING_FREEZE_REQUIRED')
        self._candidate_input(input_bundle,input_bundle.candidate(value['baseline_genome']),parent_current,parent)
        ids={s['binding']['current_slot_instance_id'] for s in parent['slots']}
        from discrete_optimization_r1.contracts import is_optional_component_search
        if is_optional_component_search(input_bundle):
            opened_slot_instance_ids=[s['binding']['current_slot_instance_id'] for s in parent['slots']]
        need(type(opened_slot_instance_ids) is list and all(type(i) is str for i in opened_slot_instance_ids)
            and len(opened_slot_instance_ids)==len(set(opened_slot_instance_ids))
            and set(opened_slot_instance_ids).issubset(ids),'CANDIDATE_DESIGN_EXPLICIT_OPENED_SLOT_SET_REQUIRED')
        by_slot={s['slot_id']:s for s in parent['slots']}
        for choice in selections:
            original=by_slot[choice['slot_id']]['binding']
            need(original['current_slot_instance_id'] in opened_slot_instance_ids or
                (choice['record_ref']==original['imported_record_ref'] and choice['source_profile_id']==original['source_profile_id']
                    and choice['use_id']==original['qualified_Use_ref']['use_id']), 'CANDIDATE_DESIGN_FIXED_SLOT_CHANGE_REFUSED')
        prepared=self.owner._prepare_design_quantities(parent,parent_current=parent_current,selections=selections,
            method_ref=method_ref,reference_area=reference_area,thickness_limits_mm=value.get('thickness_limits_mm'))
        self.owner._revalidate(prepared)
        current={'preparation_id':'canonical-candidate-design:'+digest(prepared),
            'input_sha256':digest(prepared),'scope':prepared['scope']}
        with self.owner.entry.mutex:
            self.owner.entry.namespace.prepare(current['preparation_id'],current['scope'],current['input_sha256'],prepared)
            need(self.owner.entry.namespace.preparation(current['preparation_id'],current['scope'],current['input_sha256'])==prepared,
                'CANDIDATE_DESIGN_ORIGINAL_INPUT_READBACK_CHANGED')
        options=[]
        for slot in prepared['slots']:
            packet=self.store_prepared_option(parent_current=parent_current,prepared_input_ref=current,slot_id=slot['slot_id'])
            options.append({'slot_instance_id':slot['binding']['current_slot_instance_id'],'canonical_slot_id':slot['slot_id'],
                'option':{'option_id':'candidate-design-option:'+digest(packet),'packet':packet,'packet_sha256':digest(packet),
                    'registered_source_thickness':copy.deepcopy(slot['dimension_comparison']['registered_source_thickness'])}})
        original_rows={r['slot_instance_id']:r for r in value['variable_slots']+value['fixed_slots']}
        original_baseline=copy.deepcopy(value['baseline_genome'])
        selected_options={r['slot_instance_id']:r for r in options}
        value.update(variable_slots=[],fixed_slots=[],opened_slot_instance_ids=list(opened_slot_instance_ids),baseline_genome={},
            candidate_quantity_method_ref=copy.deepcopy(method_ref),candidate_quantity_class='candidate_design_estimate',
            candidate_reference_area=copy.deepcopy(reference_area))
        for instance_id,row in original_rows.items():
            existing=copy.deepcopy(row.get('legal_options') or [row['fixed_option']])
            baseline=next((item for item in existing if item['option_id']==original_baseline.get(instance_id)),existing[0])
            if instance_id in opened_slot_instance_ids:
                new=selected_options[instance_id]['option']
                if not any(item['packet']['material_identity']==new['packet']['material_identity'] and all(
                    item['packet'][key]['sha256']==new['packet'][key]['sha256'] for key in ('release_ref','physical_spec_ref','use_relation_ref')) for item in existing):existing.append(new)
                value['variable_slots'].append({'slot_instance_id':instance_id,'canonical_slot_id':row['canonical_slot_id'],'legal_options':existing})
                value['baseline_genome'][instance_id]=baseline['option_id']
            else:
                value['fixed_slots'].append({'slot_instance_id':instance_id,'canonical_slot_id':row['canonical_slot_id'],
                    'fixed_option':baseline,'option_ref':{'path':'candidate-design-fixed:'+digest(baseline),'sha256':digest(baseline)}})
        value['frozen_scope']={**value['frozen_scope'],'task_id':'candidate-design-task:'+digest(value)}
        frozen=OptimizationInputBundle(value)
        return {'prepared_input_ref':current,'options':options,'input_bundle':frozen.record(),'input_sha256':frozen.sha256,
            'opened_slot_instance_ids':list(opened_slot_instance_ids),'quantity_class':'candidate_design_estimate',
            'formal_search_runtime_enabled':False,'current_actual_input_replaced':False}

    def _candidate_input(self, bundle, candidate, parent_current, parent):
        value = bundle.record()
        if value.get('execution_scope')=='component':
            need(parent.get('execution_scope')=='component' and parent_current['scope']==parent['scope']
                and parent['scope']['component_category']==value['component_category']
                and parent['scope']['component_instance_id']==value['component_instance_id'],
                'COMPONENT_CANDIDATE_EXACT_PARENT_CATEGORY_INSTANCE_REQUIRED')
            from .component_optimization import scientific_scope
            need(value.get('scientific_scope')==scientific_scope(self.owner.catalogue,value['component_category'])
                and value.get('native_quantity_route',{}).get('native_input_sha256')==digest(parent['capture']['optimization_native_inputs']),
                'COMPONENT_CANDIDATE_EXACT_NATIVE_SCIENTIFIC_SCOPE_REQUIRED')
            need(value['actual_native_width']=={key:parent['capture']['optimization_native_inputs']['actual_total_thickness'][key]
                for key in ('lexeme','unit')},'COMPONENT_FROZEN_NATIVE_TOTAL_THICKNESS_CHANGED')
        elif value['component_category'] == 'external_wall':
            from assessment_bounds_r1.assessment_bounds import _sum
            from thickness_applicability import compare_source_thickness_bounds
            widths = [row['width']['si'] for row in
                parent['capture']['observation']['state_before']['compound_structure']['layers']]
            need(all(row['unit'] == 'm' for row in widths), 'OPTIMIZATION_FROZEN_NATIVE_TOTAL_LENGTH_UNIT_REQUIRED')
            frozen_total = _sum([row['lexeme'] for row in widths])
            matched, _, _ = compare_source_thickness_bounds(float(frozen_total),
                float(value['actual_native_width']['lexeme']), float(value['actual_native_width']['lexeme']))
            need(matched, 'OPTIMIZATION_ACTUAL_NATIVE_TOTAL_WIDTH_BINDING_CHANGED')
        choices = dict(candidate['complete_option_packets'])
        fixed={row['slot_instance_id']:row for row in candidate['fixed_slots']}
        choices.update({instance:row['fixed_option'] for instance,row in fixed.items()})
        fixed_ids=set(parent.get('fixed_slot_ids',()))
        need(value.get('execution_scope')!='component' or fixed_ids=={row['canonical_slot_id'] for row in fixed.values()},
             'OPTIMIZATION_FIXED_SLOT_PARENT_SCOPE_CHANGED')
        originals={row['binding']['current_slot_instance_id']:row for row in parent['slots']} if fixed_ids else {}
        slots,documents,design_thickness = [],[],{}
        for instance_id,choice in choices.items():
            packet = choice['packet'];ref = packet['quantity_model_ref']
            document = self.owner.entry.namespace.preparation(ref.get('path'),parent_current['scope'],ref['sha256'])
            need(document.get('schema_version') == OPTION_SCHEMA and document['parent_current'] == parent_current
                and digest(document) == ref['sha256'] and len(canonical(document)) == ref['bytes']
                and document['packet_fields'] == {k:v for k,v in packet.items() if k != 'quantity_model_ref'},
                'OPTIMIZATION_EXACT_PREPARED_OPTION_REFERENCE_REQUIRED')
            basis = document['quantity_basis']
            if instance_id in fixed and fixed_ids:
                from .component_preparation import fixed_native_thickness
                original=originals.get(instance_id)
                need(original is not None and document['prepared_slot']==original
                     and basis.get('route')=='frozen_native_quantity'
                     and document['original_prepared_input']==parent_current
                     and fixed[instance_id]['fixed_native_thickness']==fixed_native_thickness(parent,original),
                     'OPTIMIZATION_FIXED_SLOT_NATIVE_INPUT_CHANGED')
            if basis.get('route') == COMPONENT_DESIGN_OPTION:
                need(value.get('execution_scope') == 'component' and value.get('candidate_quantity_method_ref') is not None
                    and basis.get('qualification_ref') == value['candidate_quantity_method_ref']
                    and basis.get('original_prepared_input') == document['original_prepared_input'] == parent_current,
                    'OPTIMIZATION_COMPONENT_OPTION_REQUIRES_EXACT_DESIGN_METHOD')
            slot = copy.deepcopy(document['prepared_slot'])
            source_spec = slot['dimension_comparison']['registered_source_thickness']
            if type(choice['registered_source_thickness']) is dict and 'design_basis' in choice['registered_source_thickness']:
                from .candidate_quantities import design_thickness_matches
                from .component_preparation import fixed_native_thickness
                native = fixed_native_thickness(parent, next(row for row in parent['slots'] if row['slot_id'] == slot['slot_id']))
                need(design_thickness_matches(source_spec, choice['registered_source_thickness'], native['lexeme']),
                     'OPTIMIZATION_DESIGN_THICKNESS_OUTSIDE_SOURCE_RULE')
                design_thickness[slot['slot_id']] = copy.deepcopy(choice['registered_source_thickness'])
            else:
                need(canonical(choice['registered_source_thickness']) == canonical(source_spec),
                    'OPTIMIZATION_REGISTERED_THICKNESS_BINDING_CHANGED')
            slot.pop('candidate_pool',None)
            need(slot['binding']['current_slot_instance_id'] == instance_id,
                 'OPTIMIZATION_OPTION_SLOT_INSTANCE_CHANGED')
            slots.append(slot)
            documents.append(document)
        need({row['slot_id'] for row in slots} == {row['slot_id'] for row in parent['slots']},
             'OPTIMIZATION_COMPLETE_COMPONENT_SLOT_INVENTORY_REQUIRED')
        by_slot = {row['slot_id']:row for row in slots}
        need(len(by_slot) == len(slots),'OPTIMIZATION_DUPLICATE_PREPARED_SLOT_REFUSED')
        slots = [by_slot[row['slot_id']] for row in parent['slots']]
        if any(d['quantity_basis'].get('quantity_class')=='candidate_design_estimate' for d in documents):
            from .candidate_quantities import supported_design_method
            need(supported_design_method(value.get('candidate_quantity_method_ref'),value['component_category'],self.owner.catalogue),
                'CANDIDATE_DESIGN_EXPLICIT_INPUT_METHOD_REQUIRED')
        if value.get('candidate_quantity_method_ref') is not None:
            from .candidate_quantities import formal_design_area,supported_design_method
            from discrete_optimization_r1.contracts import uses_initial_installation
            if value.get('execution_scope')=='component':
                from .component_preparation import formal_component_area as formal_design_area
            need(uses_initial_installation(bundle) and supported_design_method(value['candidate_quantity_method_ref'],value['component_category'],self.owner.catalogue),
                'CANDIDATE_DESIGN_OPTIONAL_INITIAL_OBJECTIVE_ONLY')
            need(value.get('candidate_reference_area')==formal_design_area(parent,parent_current),
                'CANDIDATE_DESIGN_INPUT_REFERENCE_AREA_BINDING_CHANGED')
            selections=[{'slot_id':slot['slot_id'],'record_ref':slot['binding']['imported_record_ref'],
                'source_profile_id':slot['binding']['source_profile_id'],'use_id':slot['binding']['qualified_Use_ref']['use_id'],
                **({'design_thickness':design_thickness[slot['slot_id']]} if slot['slot_id'] in design_thickness else {})}
                for slot in slots]
            return self.owner._prepare_design_quantities(parent,parent_current=parent_current,selections=selections,
                method_ref=value['candidate_quantity_method_ref'],reference_area=value['candidate_reference_area'],
                thickness_limits_mm=value.get('thickness_limits_mm'))
        for document in documents:
            if document['quantity_basis']['route'] == 'qualified_design_quantity':
                need(document['quantity_basis']['quantity_composition_sha256'] == quantity_composition_sha256(slots),
                    'OPTIMIZATION_QUANTITY_MODEL_CANNOT_MIX_OTHER_COMPOSITIONS')
        result = {**copy.deepcopy(parent),'slots':slots}
        originals = {digest(document['original_prepared_input']):document['original_prepared_input'] for document in documents}
        for source_ref in originals.values():
            if source_ref == parent_current:
                continue
            source = self.owner.entry.namespace.preparation(source_ref['preparation_id'],source_ref['scope'],source_ref['input_sha256'])
            original_slots = [{key:value for key,value in row.items() if key != 'candidate_pool'} for row in source['slots']]
            if digest(original_slots) == digest(slots):
                need(source['scope'] == parent['scope'] and source['capture'] == parent['capture']
                    and source['ENV_context'] == parent['ENV_context'] and source['project_context'] == parent['project_context']
                    and {k:v for k,v in source['scenario'].items() if k != 'lifecycle_pool_task_input_ref'} ==
                        {k:v for k,v in parent['scenario'].items() if k != 'lifecycle_pool_task_input_ref'},
                    'OPTIMIZATION_CANDIDATE_CANNOT_CHANGE_FROZEN_CONTEXT_OR_METHOD')
                result = {**copy.deepcopy(source),'slots':slots}
                break
        from discrete_optimization_r1.contracts import uses_initial_installation
        if uses_initial_installation(bundle):
            # Optional installed-service objective consumes no auxiliary lifecycle services.
            result['lifecycle_cost_input'] = None
            return result
        # LCC services/events/quantities must be prepared for this composition;
        # frozen baseline service amounts are never copied to alternatives.
        from .canonical_lcc_family import prepare_family
        from .canonical_owner import selected_bytes
        authority = self.owner.service.pipeline_authority
        result['lifecycle_cost_input'] = prepare_family(prepared=result,service=self.owner.service,
            selection=authority.policy.get('canonical_lcc_family'),
            read_selected=lambda ref:selected_bytes(authority,ref))
        if authority.policy.get('canonical_lcc_family') is None and not getattr(self.owner.service,'_shared_evidence_pool_selected',False):
            original = [{key:value for key,value in row.items() if key != 'candidate_pool'} for row in parent['slots']]
            if digest(slots) == digest(original):
                result['lifecycle_cost_input'] = copy.deepcopy(parent.get('lifecycle_cost_input'))
        return result

    def _reference_continuation(self, command):
        """Prove the exact interrupted display step from immutable original owner rows."""
        from .agents.policy import SIX_POLICY
        from .domain_execution import domain_input
        from .environment_reference_ranges import reference_input
        from .initial_installation_objective import initial_input
        bundle, current, batch, prep, sha = self._binding(command)
        ns, scope = self.owner.entry.namespace, current['scope']
        state = ns.known_preparation_state(prep, scope, sha)
        need(state['state'] == 'FAILED', 'REFERENCE_CONTINUATION_FAILED_BATCH_REQUIRED')
        terminal = self._saved_terminal(batch, prep, sha, state)
        first = command['candidates'][0]
        need(terminal and terminal['reason_code'] == 'CANDIDATE_DESIGN_INPUT_BINDING_OR_VALUES_CHANGED'
             and terminal['failed_candidate_execution_started'] and not terminal['assessments']
             and terminal['failed_candidate_key'] == first['candidate_key'],
             'REFERENCE_CONTINUATION_EXACT_TERMINAL_REQUIRED')
        parent = parent_input(self.owner, current)
        prepared = self._candidate_input(bundle, first, current, parent)
        self.owner._revalidate(prepared)
        pin = digest(prepared)
        need(prepared.get('agent_policy') == SIX_POLICY and
             prepared.get('candidate_quantity_model', {}).get('quantity_class') == 'candidate_design_estimate'
             and ns.preparation('canonical-optimization-candidate:'+pin, scope, pin) == prepared,
             'REFERENCE_CONTINUATION_EXACT_SCIENTIFIC_INPUT_REQUIRED')
        results = {}
        for domain, prefix, inputs in (
                ('ENV','canonical-domain:ENV:',domain_input(prepared,'ENV')),
                ('INITIAL_INSTALLATION','canonical-initial-installation:',
                 initial_input(self.owner, prepared, first['objective_definition_ref']))):
            key = digest(inputs)
            saved = ns.known_preparation_state(prefix+key, scope, key)
            need(saved['state'] == 'COMPLETED', 'REFERENCE_CONTINUATION_BOTH_SEALED_DOMAINS_REQUIRED')
            results[domain] = _ref(saved['sealed_result'])
        display = reference_input(prepared, results['ENV'], owner=self.owner)
        key = digest(display)
        job = ns.known_preparation_state('gwp-reference:'+key, scope, key)
        need(job['state'] == 'FAILED' and ns.preparation('gwp-reference:'+key, scope, key) == display,
             'REFERENCE_CONTINUATION_EXACT_FAILED_RANGE_REQUIRED')
        return {'schema_version':'mas-optimization-reference-continuation/1.0',
                'original_batch_id':batch['batch_id'], 'original_command_sha256':digest(command),
                'original_terminal_ref':{'path':prep+':terminal','sha256':digest(terminal)},
                'candidate_key':first['candidate_key'], 'scientific_input_sha256':pin,
                'domain_results':results,'failed_range_input_sha256':key,'failed_range_job_id':job['job_id']}

    def prepare_reference_continuation(self, batch_id, bundle, candidates):
        self._serial()
        command = self._command(batch_id, bundle, candidates)
        proof = self._reference_continuation(command)
        key = digest(proof)
        scope = bundle.record()['background_input_ref']['canonical_preparation']['scope']
        self.owner.entry.namespace.prepare('optimization-reference-continuation:'+key, scope, key, proof)
        return key, proof

    def evaluate_serial(self, command):
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with protected_admission_replay():
            self._serial()
            from .legacy_optimization_batch_settlement import refuse_retired_batch
            refuse_retired_batch(command)
            bundle,parent_current,batch,prep,sha = self._binding(command)
            namespace = self.owner.entry.namespace
            state = namespace.known_preparation_state(prep,parent_current['scope'],sha)
            if state['state'] == 'COMPLETED':
                return {**state['sealed_result']['result']['facts'],'original_result_ref':_ref(state['sealed_result'])}
            need(state['state'] in ('NOT_STARTED','PREPARED'),'OPTIMIZATION_ORIGINAL_BATCH_NOT_SETTLED_DO_NOT_REPLAY')
            terminal = self._saved_terminal(batch,prep,sha,state)
            if terminal is not None:
                raise OriginalBatchFailure(terminal['reason_code'],terminal['phase'])
            key = command['request_id']
            proof_id = 'optimization-reference-continuation:'+key
            proof = None
            if namespace.known_preparation_state(proof_id,parent_current['scope'],key)['state'] != 'NOT_STARTED':
                proof = namespace.preparation(proof_id,parent_current['scope'],key)
                need(digest(proof) == key and self._reference_continuation(
                    {**command,'request_id':proof['original_batch_id']}) == proof,
                    'REFERENCE_CONTINUATION_PREDECESSOR_CHANGED')
            return self._evaluate_batch(command,bundle,parent_current,batch,prep,sha,state['state'],continuation=proof)

    def _evaluate_batch(self,command,bundle,parent_current,batch,prep,sha,original_state,*,continuation=None):
        namespace = self.owner.entry.namespace
        scope = parent_current['scope']
        job, claim_started, rows, candidate_key = None, False, [], None
        reference_facts, reference_pools = {}, {}
        candidate_execution_started = False
        stop_requested = getattr(self, 'stop_at_candidate_boundary', None)
        try:
            from discrete_optimization_r1.contracts import uses_fixed_recipe_cost
            from .component_optimization import COMPONENT_FIXED_RECIPE_COST_POLICY
            if uses_fixed_recipe_cost(command['input_bundle']):
                need(self.owner.service.pipeline_authority.policy.get('component_fixed_recipe_cost_policy')==COMPONENT_FIXED_RECIPE_COST_POLICY,
                    'COMPONENT_FIXED_RECIPE_COST_SCOPED_POLICY_NOT_QUALIFIED')
            parent = parent_input(self.owner,parent_current)
            self.owner._revalidate({**parent,'lifecycle_cost_input':None})
            initial = uses_initial_installation(bundle)
            for candidate in command['candidates']:
                candidate_key = candidate['candidate_key']
                candidate_execution_started = False
                need(not self.owner._normal_stop_requested(),'ORIGINAL_OWNER_NORMAL_STOP_AT_SAFE_BOUNDARY')
                need(stop_requested is None or not stop_requested(command, bundle), USER_STOP_AT_CANDIDATE_BOUNDARY)
                prepared = self._candidate_input(bundle,candidate,parent_current,parent)
                raw = canonical(prepared)
                pin = hashlib.sha256(raw).hexdigest()
                payload_bytes = len(raw)
                del raw
                with self.broker.raw_bytes(payload_bytes):
                    self.owner._revalidate(prepared)
                    if job is None:
                        with self.owner.entry.mutex:
                            if original_state == 'NOT_STARTED':
                                namespace.prepare(prep,scope,sha,batch)
                            else:
                                saved = namespace.preparation(prep,scope,sha)
                                need(saved == batch or digest(saved) == sha,
                                    'OPTIMIZATION_EXACT_ORIGINAL_BATCH_INPUT_REQUIRED')
                            claim_started = True
                            original_job,execute = namespace.claim(prep,'canonical-optimization-assess:'+command['request_id'],scope,sha)
                            if not execute:
                                state = namespace.status(original_job,scope,sha)
                                need(state['state'] == 'COMPLETED','OPTIMIZATION_ORIGINAL_BATCH_NOT_SETTLED_DO_NOT_REPLAY')
                                return {**state['sealed_result']['result']['facts'],'original_result_ref':_ref(state['sealed_result'])}
                            job = original_job
                    current = {'preparation_id':'canonical-optimization-candidate:'+pin,
                        'input_sha256':pin,'scope':prepared['scope']}
                    namespace.prepare(current['preparation_id'],current['scope'],pin,prepared)
                    candidate_execution_started = True
                    from .agents.policy import SIX_POLICY
                    agent_responses = []
                    repair = continuation if continuation and continuation['candidate_key'] == candidate_key else None
                    if repair:
                        need(pin == repair['scientific_input_sha256'], 'REFERENCE_CONTINUATION_DESIGN_CHANGED')
                    if initial and parent.get('agent_policy') == SIX_POLICY:
                        from .agents.candidate_evaluation import evaluate
                        domains = {}
                        for domain in ('ENV', 'INITIAL_INSTALLATION'):
                            reuse = {'required_saved_result':repair['domain_results'][domain]} if repair else {}
                            domains[domain], response = evaluate(self.owner, command, candidate, current, prepared, domain, **reuse)
                            agent_responses.append(response)
                            need(domains[domain]['state'] == 'COMPLETED',
                                 'AGENT_CANDIDATE_DOMAIN_NOT_SETTLED:' + domain)
                    else:
                        domains = {'ENV':execute_prepared_domain(self.owner,current,prepared,'ENV')}
                    if initial and not agent_responses:
                        from .initial_installation_objective import execute_initial_installation
                        domains['INITIAL_INSTALLATION'] = execute_initial_installation(self.owner,current,prepared,
                            definition_ref=candidate['objective_definition_ref'])
                    elif not initial:
                        domains['ECO'] = execute_prepared_domain(self.owner,current,prepared,'ECO')
                    rows.append(self._assessment(bundle,candidate,prepared,domains,parent=parent,
                        reference_facts=reference_facts,reference_pools=reference_pools,reference_repair=repair))
                    if agent_responses:
                        rows[-1]['scientific_input_ref'] = {'path': current['preparation_id'],
                            'sha256': current['input_sha256'], 'original_preparation': copy.deepcopy(current)}
                        rows[-1]['agent_collaboration'] = {'policy': SIX_POLICY, 'requester': 'optimisation',
                                                         'responses': agent_responses}
                del prepared, domains
                observer=getattr(self,'candidate_observer',None)
                if observer is not None:
                    try:observer(command,candidate,rows[-1])
                    except Exception as error:
                        # Observation cannot turn already-saved domain results into a failed batch.
                        gaps=getattr(self,'candidate_observation_gaps',{})
                        gaps[candidate['candidate_key']]={'candidate_key':candidate['candidate_key'],
                            'batch_id':command['request_id'],'input_sha256':bundle.sha256,
                            'reason':str(error),'phase':'candidate_observation'}
                        self.candidate_observation_gaps=gaps
            candidate_key = None
            candidate_execution_started = False
            facts = {'schema_version':_batch_schema(bundle),'batch_id':command['request_id'],'input_sha256':bundle.sha256,
                'candidate_keys':batch['candidate_keys'],'assessments':rows,
                'original_command_sha256':batch['original_command_sha256'],'original_store_persisted':True}
            if initial:
                facts['objective_definition_ref'] = batch['objective_definition_ref']
            with self.owner.entry.mutex:
                authority = self.owner._permission('analyze_assessment')
                storage = (_result_storage_format(self.owner,authority,permit_compact=True,optimization=True)
                    if 'reviewed_result_storage' in authority.policy else None)
                state = _seal_canonical_result(self.owner,job,scope,sha,facts,storage_format=storage)
            return {**state['sealed_result']['result']['facts'],'original_result_ref':_ref(state['sealed_result'])}
        except BaseException as primary:
            self.owner.entry.last_failure = primary.with_traceback(None)
            phase = 'owner_claim_or_execution_unknown' if claim_started else 'before_owner_claim'
            packet = batch_failure(command,primary,phase)
            if job is not None or not claim_started:
                try:
                    # The original Store commits the completed prefix and terminal job together.
                    terminal = {'schema_version':BATCH_TERMINAL_SCHEMA,'batch_id':batch['batch_id'],
                        'input_sha256':bundle.sha256,'original_command_sha256':batch['original_command_sha256'],
                        'original_job_id':job,'candidate_keys':batch['candidate_keys'],'phase':phase,
                        'failed_candidate_key':candidate_key,'failed_candidate_execution_started':candidate_execution_started,
                        'reason_code':packet['reason'],'assessments':rows}
                    terminal_id = prep+':terminal'
                    with self.owner.entry.mutex:
                        need(namespace.save_optimization_batch_terminal(terminal_id,scope,sha,terminal)==terminal,
                            'OPTIMIZATION_BATCH_TERMINAL_READBACK_CHANGED')
                except BaseException as secondary:
                    self.owner.entry.secondary_failures.append(secondary.with_traceback(None))
                    phase = 'owner_claim_or_execution_unknown'
            if not isinstance(primary, Exception):
                raise
        # The failed preparation and domain wrappers are task-local, including
        # after an exception has been retained by the original Owner.
        prepared = domains = parent = None
        raise OriginalBatchFailure(packet['reason'],phase)

    def _assessment(self, bundle, candidate, prepared, states, *, parent, reference_facts=None, reference_pools=None, reference_repair=None):
        from discrete_optimization_r1.contracts import uses_initial_installation
        if uses_initial_installation(bundle):
            return self._initial_assessment(bundle,candidate,prepared,states,parent=parent,
                reference_facts=reference_facts,reference_pools=reference_pools,reference_repair=reference_repair)
        from discrete_optimization_r1.contracts import ASSESSMENT_SCHEMA,OBJECTIVES
        values = {domain:state['sealed_result'] if state['state'] == 'COMPLETED' else None for domain,state in states.items()}
        env = values['ENV'];eco = values['ECO']
        objectives = {domain:component_objective(value['result']['facts'],domain,
            [row['slot_id'] for row in prepared['slots']]) if value else None for domain,value in values.items()}
        provisional = any(value and value.get('source_evidence') for value in objectives.values())
        env_complete = bool(objectives['ENV'] and objectives['ENV']['status'] == 'available')
        eco_complete = bool(objectives['ECO'] and objectives['ECO']['status'] == 'available')
        row = {'schema_version':ASSESSMENT_SCHEMA,'candidate_key':candidate['candidate_key'],'input_sha256':bundle.sha256,
            'component_instance_id':candidate['component_instance_id'],'fixture_only':False,
            'ENV_qualification':'qualified' if env_complete and not provisional else 'pending_evidence',
            'ECO_qualification':'qualified' if eco_complete and not provisional else 'pending_evidence',
            'environmental_result_ref':_ref(env) if env else None,'economic_result_ref':_ref(eco) if eco else None,
            'constraint_status':'unknown','admission_status':'pending_evidence','constraint_result_ref':None,'admission_result_ref':None,
            'event_set_ref':None,'whole_component_scope':True,'unrounded_owner_values':True,
            'objective_units':['kgCO2eq','EUR'],'study_period_years':50,'ENV_total_basis':'A1-A3+B4+selected_C_excluding_D',
            'ECO_total_basis':'full_50y_lcc_present_value','full_event_cost_coverage':eco_complete,
            'comparable_ENV_coverage':False,'thickness_dimensions_sha256':digest(candidate['thickness_dimensions']),
            OBJECTIVES[0]:_solver_number(objectives['ENV']['value_lexeme']) if env_complete and not provisional else None,
            OBJECTIVES[1]:_solver_number(objectives['ECO']['value_lexeme']) if eco_complete and not provisional else None,
            'missing_requirements':['ORIGINAL_CONSTRAINT_AND_CANDIDATE_ADMISSION_RESULTS_REQUIRED',
                'ORIGINAL_SAME_SCOPE_ENV_COMPARABILITY_REQUIRED']}
        # Keep exact decimal totals alongside the solver projection. Missing
        # qualification never becomes a penalty or a finite substitute.
        if provisional:
            row['source_evidence'] = list({digest(item):item for value in objectives.values() if value for item in value.get('source_evidence', [])}.values())
            row['missing_requirements'].append('PROVISIONAL_USER_SOURCE_NOT_FORMALLY_ADMITTED')
        row['owner_total_lexemes'] = {domain:value['value_lexeme'] if value else None for domain,value in objectives.items()}
        row['solver_numeric_projection'] = 'binary64_from_unrounded_original_owner_decimal_lexeme'
        event_set = (prepared.get('lifecycle_cost_input') or {}).get('operands',{}).get('event_set')
        if event_set is not None and eco is not None:
            row['event_set_ref'] = {'path':states['ECO']['preparation_id']+'#/lifecycle_cost_input/operands/event_set',
                'sha256':digest(event_set),'original_domain_input_sha256':states['ECO']['input_sha256'],
                'original_owner_result_ref':_ref(eco)}
        return row

    def _initial_assessment(self, bundle, candidate, prepared, states, *, parent, reference_facts=None, reference_pools=None, reference_repair=None):
        from discrete_optimization_r1.contracts import (INITIAL_ASSESSMENT_SCHEMA, INITIAL_OBJECTIVES,
            initial_objective_definition, uses_fixed_recipe_cost)
        from .initial_installation_objective import comparable_search_initial_cost
        value = bundle.record()
        fixed_recipe = uses_fixed_recipe_cost(value)
        env = states['ENV']['sealed_result'] if states['ENV']['state'] == 'COMPLETED' else None
        cost = states['INITIAL_INSTALLATION']['sealed_result'] if states['INITIAL_INSTALLATION']['state'] == 'COMPLETED' else None
        env_value = component_objective(env['result']['facts'],'ENV',[row['slot_id'] for row in prepared['slots']]) if env else None
        initial = cost['result']['facts'] if cost else None
        evidence = list({digest(item):item for value in (env_value,initial) if value
            for item in value.get('source_evidence', [])}.values())
        env_complete = bool(env_value and env_value['status'] == 'available')
        initial_complete = bool(initial and initial['status'] == 'available' and initial['complete_initial_service_coverage'])
        row = {'schema_version':INITIAL_ASSESSMENT_SCHEMA,'objective_definition_ref':value['objective_definition_ref'],
            'candidate_key':candidate['candidate_key'],'input_sha256':bundle.sha256,
            'component_instance_id':candidate['component_instance_id'],'fixture_only':False,
            'ENV_qualification':'qualified' if env_complete and not evidence else 'pending_evidence',
            'initial_installation_qualification':'qualified' if initial_complete and not evidence else 'pending_evidence',
            'environmental_result_ref':_ref(env) if env else None,'initial_installation_result_ref':_ref(cost) if cost else None,
            'constraint_status':'unknown','admission_status':'pending_evidence','constraint_result_ref':None,'admission_result_ref':None,
            'whole_component_scope':True,'unrounded_owner_values':True,'objective_units':['kgCO2eq','EUR'],
            'study_period_years':50,'ENV_total_basis':'A1-A3+B4+selected_C_excluding_D',
            'initial_installation_total_basis':initial_objective_definition(fixed_recipe=fixed_recipe)['cost_basis'],'complete_initial_service_coverage':initial_complete,
            'additional_scaffolding_included':False,'comparable_initial_installation_coverage':False,
            'comparable_ENV_coverage':False,'thickness_dimensions_sha256':digest(candidate['thickness_dimensions']),
            INITIAL_OBJECTIVES[0]:_solver_number(env_value['value_lexeme']) if env_complete and not evidence else None,
            INITIAL_OBJECTIVES[1]:_solver_number(initial['value_lexeme']) if initial_complete and not evidence else None,
            'owner_total_lexemes':{'ENV':env_value['value_lexeme'] if env_value else None,
                'INITIAL_INSTALLATION':initial['value_lexeme'] if initial else None},
            'solver_numeric_projection':'binary64_from_unrounded_original_owner_decimal_lexeme',
            'initial_installation_known_subtotal_lexeme':initial.get('known_subtotal_lexeme') if initial else None,
            'missing_requirements':['ORIGINAL_CONSTRAINT_AND_CANDIDATE_ADMISSION_RESULTS_REQUIRED',
                'ORIGINAL_SAME_SCOPE_ENV_COMPARABILITY_REQUIRED','ORIGINAL_COMPARABLE_INITIAL_SERVICE_SCOPE_REQUIRED'],
            'assessment_lifecycle_cost_replaced':False,'ENV_replacement_schedule_ref':None}
        reference_method = None
        if env:
            from .environment_reference_ranges import ensure_ranges, read_ranges
            from .optimization_sections import section_projection
            # This is an explicit candidate evaluation. Viewing/rotating later only
            # reads this saved projection and never starts a reference calculation.
            range_options = {'failed_reference':reference_repair['failed_range_input_sha256']} if reference_repair else {}
            range_state = ensure_ranges(self.owner, prepared, env, task_facts=reference_facts,
                                        reference_pools=reference_pools, **range_options)
            if reference_repair:
                need(range_state['state'] == 'COMPLETED', 'REFERENCE_CONTINUATION_RANGE_NOT_SETTLED')
            ranges = read_ranges(self.owner, prepared, env)
            reference_method = ranges['result']['facts']['schema_version'] if ranges else None
            row['section_gwp'] = section_projection(prepared, env, ranges)
            schedules = [{'slot_id':slot['slot_id'],'replacement_schedule':slot['ENV_input']['replacement_schedule']}
                for slot in prepared['slots']]
            row['ENV_replacement_schedule_ref'] = {'path':states['ENV']['preparation_id'],
                'sha256':states['ENV']['input_sha256'],'consumed_schedule_projection_sha256':digest(schedules),'original_domain_input_sha256':states['ENV']['input_sha256'],
                'original_owner_result_ref':_ref(env)}
        if bundle.record().get('candidate_quantity_method_ref') is not None:
            row.update(candidate_quantity_method_ref=copy.deepcopy(bundle.record()['candidate_quantity_method_ref']),
                quantity_class='candidate_design_estimate',current_actual_result=False,
                reference_area=copy.deepcopy(bundle.record()['candidate_reference_area']),
                quantity_origins_by_slot={s['slot_id']:('candidate_design_estimate' if s['ENV_input'].get('candidate_design_quantity')
                    else 'original_actual_quantity_reused') for s in prepared['slots']})
        if evidence:
            row['source_evidence'] = evidence
            row['missing_requirements'].append('PROVISIONAL_USER_SOURCE_NOT_FORMALLY_ADMITTED')
        from discrete_optimization_r1.contracts import is_optional_component_search
        if is_optional_component_search(bundle):
            coverage_ok=bool(env_complete and _example_coverage_matches(parent,env['result']['facts'],
                reference_method=reference_method))
            if reference_method == 'gwp-environment-uuid-at-model-layer-thickness/1.5':
                row['ENV_comparison_policy'] = 'complete_package_declared_50y_totals'
            if env:
                limits = _bounded_recipe_limits(env['result']['facts'])
                if limits:
                    row['bounded_recipe_limits'] = limits
            cost_scope_ok=comparable_search_initial_cost(initial,prepared['slots'],fixed_recipe=fixed_recipe)
            if fixed_recipe:
                cost_scope_ok=cost_scope_ok and initial.get('objective_definition_ref')==value['objective_definition_ref']
                row['initial_installation_owner_price_basis']=initial.get('basis') if initial else None
            row.update(execution_scope=bundle.record()['execution_scope'],
                ENV_qualification=('provisional' if evidence else 'qualified') if env_complete else 'pending_evidence',
                initial_installation_qualification=('provisional' if evidence else 'qualified') if initial_complete else 'pending_evidence',
                comparable_ENV_coverage=coverage_ok,comparable_initial_installation_coverage=cost_scope_ok,
                calculation_scope='provisional_early_screening' if evidence else 'source_bound_example',
                missing_requirements=([code for ok,code in ((env_complete,'COMPLETE_ENV_REQUIRED'),
                    (initial_complete,'COMPLETE_INITIAL_SERVICE_REQUIRED'),(coverage_ok,'ENV_COVERAGE_NOT_COMPARABLE'),
                    (cost_scope_ok,'INITIAL_SERVICE_SCOPE_NOT_COMPARABLE')) if not ok]))
            if bundle.record()['execution_scope']=='component':row['component_category']=bundle.record()['component_category']
            row[INITIAL_OBJECTIVES[0]]=_solver_number(env_value['value_lexeme']) if env_complete else None
            row[INITIAL_OBJECTIVES[1]]=_solver_number(initial['value_lexeme']) if initial_complete else None
        return row

    def _saved_terminal(self, batch, prep, sha, state):
        terminal_id = prep+':terminal'
        scope = batch['parent_current']['scope']
        namespace = self.owner.entry.namespace
        if namespace.known_preparation_state(terminal_id,scope,sha)['state'] == 'NOT_STARTED':
            return None
        receipt = namespace.preparation(terminal_id,scope,sha)
        keys = batch['candidate_keys']
        need(receipt.get('schema_version') == BATCH_TERMINAL_SCHEMA
            and all(receipt.get(key) == batch[key] for key in ('batch_id','input_sha256','original_command_sha256','candidate_keys'))
            and receipt.get('original_job_id') == state.get('job_id')
            and receipt.get('phase') == ('owner_claim_or_execution_unknown' if state['state'] == 'FAILED' else 'before_owner_claim'),
            'OPTIMIZATION_EXACT_TERMINAL_BATCH_RECEIPT_REQUIRED')
        rows = receipt['assessments']
        failed = receipt['failed_candidate_key']
        need(type(rows) is list and len(rows) <= len(keys) and
            [row['candidate_key'] for row in rows] == keys[:len(rows)] and
            (failed == next(iter(keys[len(rows):]),None) or
                (failed is None and receipt['phase'] == 'before_owner_claim')) and
            (not rows or receipt['phase'] != 'before_owner_claim') and
            type(receipt.get('failed_candidate_execution_started')) is bool and
            (not receipt['failed_candidate_execution_started'] or
                (failed is not None and receipt['phase'] != 'before_owner_claim')) and
            type(receipt.get('reason_code')) is str and bool(receipt['reason_code']),
            'OPTIMIZATION_TERMINAL_BATCH_COMPLETED_PREFIX_CHANGED')
        return receipt

    def read_completed(self, *, batch_id, input_bundle, candidates):
        """Read the exact original disposition; absence alone leaves it unknown."""
        self._serial('read_assessment')
        command = self._command(batch_id,input_bundle,candidates)
        _,parent,batch,prep,sha = self._binding(command)
        with self.owner.entry.mutex:
            state = self.owner.entry.namespace.known_preparation_state(prep,parent['scope'],sha)
            if state['state'] == 'COMPLETED':
                facts = state['sealed_result']['result']['facts']
                need(all(facts[key] == batch[key] for key in ('batch_id','input_sha256','original_command_sha256','candidate_keys')),
                    'OPTIMIZATION_EXACT_SAVED_BATCH_READ_REQUIRED')
                return {'status':'completed','assessments':copy.deepcopy(facts['assessments']),
                    'original_result_ref':_ref(state['sealed_result'])}
            if state['state'] in ('FAILED','NOT_STARTED','PREPARED'):
                receipt = self._saved_terminal(batch,prep,sha,state)
                if receipt is not None:
                    status = ('refused_before_claim' if receipt['phase'] == 'before_owner_claim' else
                        'terminal_partial' if receipt['assessments'] else 'terminal_no_result')
                    return {'status':status,'reason_code':receipt['reason_code'],'assessments':receipt['assessments'],
                        'failed_candidate_key':receipt['failed_candidate_key'],
                        'failed_candidate_execution_started':receipt['failed_candidate_execution_started'],
                        'original_terminal_ref':{'path':prep+':terminal','sha256':digest(receipt)}}
            if state['state'] == 'FAILED':
                return {'status':'terminal_no_result','reason_code':'ORIGINAL_OWNER_BATCH_FAILED_NO_REPLAY'}
            return {'status':'unknown','reason_code':'ORIGINAL_OWNER_BATCH_NOT_SETTLED_DO_NOT_REPLAY'}
