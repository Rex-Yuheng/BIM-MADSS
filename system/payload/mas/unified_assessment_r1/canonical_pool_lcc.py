"""Original Store task inputs over exact issued shared-pool records.

The normal runtime reads no COL/ZIP/development files or software-member Data.
The owning task preparer supplies the existing scoped event/service DTO; this
adapter verifies its exact sources/dependencies and persists no second ledger.
"""
import copy
from .canonical_env_evaluator import digest,canonical
from .canonical_preparation import need
from .canonical_lcc import dependencies
from .canonical_lcc_contracts import PRICE_FACT,SERVICE_USE,validate_record
from .canonical_pool_services import read_source, source_descriptor, resolve_internal_services

SCHEMA='mas-canonical-lcc-pool-task-input/1.0'
POOL_TASK_BINDING_VERSION='mas-lcc-pool-task-source-binding/1.1'


def checked_pool_input(owner,prepared,value,ref):
    need(value.get('schema_version')==SCHEMA and value['scope']==prepared['scope']
        and value['consumed_dependencies_sha256']==digest(dependencies(prepared)),
        'LCC_POOL_TASK_EXACT_NATIVE_SOURCE_DEPENDENCIES_REQUIRED')
    result=copy.deepcopy(value['lifecycle_cost_input'])
    need(result['assessment_scope']==prepared['scope'],'LCC_POOL_TASK_FROZEN_SCOPE_CHANGED')
    services=result['operands']['resolved_services'];seen=set();provider=owner._provider()
    records=[]
    internal=[row for row in value['source_records'] if row.get('internal_service_scope') is not None]
    release = ((prepared['project_context'].get('project_service_releases') or {}).get('removal_disposal'))
    if 'project_service_releases' in prepared['project_context']:
        need(all(release is not None and row.get('release_ref') == release for row in internal),
             'LCC_POOL_TASK_REMOVAL_PACKAGE_SELECTION_CHANGED')
    resolved_internal=resolve_internal_services(provider,internal)[0] if internal else {}
    from .canonical_service_rules import correlated_provisional_eligible
    for row in value['source_records']:
        source=row['record_ref'];role=row['operand_role'];token=row['service_token']
        need(role in ('price_fact','service_use') and (token,role) not in seen,'LCC_UNIQUE_POOL_SERVICE_SOURCE_REQUIRED')
        if row.get('internal_service_scope') is not None:
            body=resolved_internal[token][role]
            if 'uploaded_removal_projection' in resolved_internal[token]:
                need(services[token].get('uploaded_removal_projection') == resolved_internal[token]['uploaded_removal_projection'],
                     'LCC_POOL_TASK_UPLOADED_SERVICE_SCOPE_CHANGED')
            if 'companion_rule' in resolved_internal[token]:
                for key in ('companion_rule','companion_rule_ref','correspondence_table','internal_service_data_binding'):
                    need(digest(services[token].get(key))==digest(resolved_internal[token].get(key)),
                        'LCC_POOL_TASK_COMPANION_DATA_OR_BINDING_CHANGED')
        else:
            loaded=read_source(provider,row)
            need(loaded['record_ref']==source and loaded['validation_ref']==row['validation_ref'],'LCC_POOL_TASK_SOURCE_VALIDATION_CHANGED')
            body=loaded['record'].get('data',loaded['record'])
        if role=='service_use':
            body=copy.deepcopy(body);body.pop('mode_id',None);body['schema_version']=SERVICE_USE
        need(digest(body)==digest(services[token][role]),'LCC_POOL_TASK_SERVICE_PAYLOAD_CHANGED')
        validate_record(body,PRICE_FACT if role=='price_fact' else SERVICE_USE)
        if role=='service_use':
            need(correlated_provisional_eligible(resolved_internal.get(token,{})) or not any(item['id'].startswith(('M-','C-')) for condition in body['subject_conditions']
                for item in condition.get('permanent_ids',[])), 'LCC_POOL_SERVICE_NEEDS_QUALIFIED_CURRENT_IDENTITY_PROJECTION')
        seen.add((token,role));records.append(source_descriptor(row))
    expected_initial=[slot.get('initial_service_projection',{}).get('resolved_service') for slot in prepared['slots']]
    replacement_choices=None
    for token,service in services.items():
        if service.get('initial_installed_facts'):
            need(any(item is not None and all(digest(service[key])==digest(item[key])
                for key in ('price_fact','service_use','initial_installed_facts')) for item in expected_initial),
                'LCC_POOL_TASK_INITIAL_PROJECTION_MUST_MATCH_QUALIFIED_SLOT')
        elif service.get('project_repeated_work'):
            from .canonical_initial_service import _project_repeated_source_eligible, project_repeated_service_eligible
            from .canonical_lcc_kernel import _event_binding
            from .lifecycle_event_scope import bind_to_prepared
            marker=service['project_repeated_work'];plan=marker['project_binding'];original=marker['original_initial_service']
            need(_project_repeated_source_eligible(service) and any(item is not None
                and all(digest(original[key])==digest(item[key]) for key in ('price_fact','service_use','initial_installed_facts'))
                for item in expected_initial), 'LCC_POOL_TASK_REPEAT_MUST_MATCH_QUALIFIED_SLOT')
            operands=result['operands'];context=operands['owner_context']
            need(plan['scope']==prepared['scope']
                and plan['frozen_input_ref']==context['frozen_input_ref'], 'LCC_POOL_TASK_REPEAT_PROJECT_SCOPE_CHANGED')
            if 'project_adoption' in plan:
                from .project_source_choices import context_selection_reader
                from .preparation_bindings import _choice,selection_target
                from .component_preparation import native_slot, native_quantity
                if replacement_choices is None:
                    replacement_choices=context_selection_reader(owner,prepared['project_context'],scope=prepared['scope'])
                need(replacement_choices is not None,'LCC_REPEAT_SAVED_PROJECT_CHOICES_REQUIRED')
                slots=[slot for slot in prepared['slots'] if slot['slot_id']==plan['object_token']]
                need(len(slots)==1,'LCC_REPEAT_EXACT_SLOT_REQUIRED')
                slot=slots[0];native=prepared['capture']['assessment_native_inputs']
                target=selection_target(prepared['scope'],slot['binding'],native_quantity(native,slot['binding']),
                    native_slot(native,slot['binding'])['thickness_si'])
                choices=[row for row in replacement_choices(prepared['scope'],slot['binding'],native)
                    if row['selection']['kind']=='repeat_initial_installation']
                adoption=plan['project_adoption']
                need(len(choices)==1 and adoption==slot.get('replacement_installation_selection')
                    and adoption.get('status')=='prepared' and adoption['target']==target
                    and adoption['envelope']==choices[0], 'LCC_REPEAT_SAVED_PROJECT_CHOICE_CHANGED')
                _choice(choices[0],target)
            else:
                declaration=bind_to_prepared(owner,prepared)
                need(declaration is not None and plan['project_declaration']==declaration==result['project_event_scope'],
                    'LCC_POOL_TASK_REPEAT_PROJECT_SCOPE_CHANGED')
            lines=[(event,line) for event in operands['event_set']['events']
                for line in event['project_fields']['services'] if line['service_token']==token]
            need(bool(lines) and len(lines)==len(plan['events'])
                and all(project_repeated_service_eligible(service,context,event,
                    _event_binding(event,context,operands['shared_schedule']),line) for event,line in lines),
                'LCC_POOL_TASK_REPEAT_EVENT_OR_NATIVE_BINDING_CHANGED')
        else:
            need({(token,'price_fact'),(token,'service_use')}<=seen,'LCC_POOL_TASK_EXACT_PRICE_AND_USE_RECORDS_REQUIRED')
    scenario_reads={}
    context_revision_checked=False
    for event in result['operands'].get('event_set',{}).get('events',[]):
        for line_id, proof in event.get('owner_binding',{}).get('companion_rule_bindings',{}).items():
            task=proof['evaluation_input']['task'];scenario=task['scenario_ref']
            need(task['freeze_ref']==prepared['scope'],'LCC_POOL_RULE_TASK_FROZEN_SCOPE_CHANGED')
            key=digest(scenario)
            if key not in scenario_reads:
                from .project_scenario import validate_project_scenario_adoption
                scenario_reads[key]=validate_project_scenario_adoption(owner.service,scenario)
            need(scenario_reads[key]['original_store_persisted'] is True,
                'LCC_ORIGINAL_PROJECT_SCENARIO_ADOPTION_REQUIRED')
            if 'correlated_source_scope' in proof:
                from .correlated_service_scope import saved_choice
                line = next(row for row in event['project_fields']['services'] if row['line_id']==line_id)
                service = resolved_internal.get(line['service_token'],{})
                need(correlated_provisional_eligible(service) and len(line['object_tokens'])==1,
                    'LCC_EXACT_CORRELATED_POOL_TASK_SERVICE_REQUIRED')
                token = line['object_tokens'][0]; kind=event['project_fields']['kind']
                slot = next(row for row in prepared['slots'] if row['slot_id']==token)
                if not context_revision_checked:
                    from .project_source_choices import verify_component_calculation_context
                    view = prepared['project_context']
                    if 'source_preparation_choices_ref' in view:
                        verify_component_calculation_context(owner, view, prepared['scope'])
                    else:
                        original = owner.project_context_entry.read_revision(view['revision_id'])
                        need(original['context']==view['context'], 'LCC_CORRELATED_PROJECT_REVISION_CHANGED')
                    context_revision_checked=True
                choice=saved_choice(prepared,slot,service,kind)
                binding=proof['binding']; physical=binding['correlated_physical_scope']
                need(choice is not None and choice[1]==binding['correlated_project_context_ref']
                    and choice[1] in physical['source_refs'] and all(physical.get(k)==v for k,v in choice[0]['physical_scope'].items())
                    and choice[0]['target']==proof['evaluation_input']['objects'][token]['correlated_material_target'],
                    'LCC_CORRELATED_EXACT_SAVED_SERVICE_SCOPE_CHANGED')
    result.update(source_records=records,held_source_refs=[],input_ref={'record_id':ref['preparation_id'],'sha256':ref['input_sha256']},
        qualification_ref={'record_id':ref['preparation_id'],'sha256':ref['input_sha256']},
        source_binding={'kind':'original_shared_pool_task','original_preparation':copy.deepcopy(ref),
            'consumed_dependencies_sha256':value['consumed_dependencies_sha256']})
    return result


def freeze_pool_task_input(owner,*,prepared,lifecycle_cost_input,source_records):
    """Explicit original task preparation; no kernel, current head or result write."""
    from .canonical_owner import CanonicalAssessmentOwner
    need(type(owner) is CanonicalAssessmentOwner,'LCC_GENUINE_ORIGINAL_TASK_OWNER_REQUIRED')
    owner._permission('capture_assessment')
    value={'schema_version':SCHEMA,'scope':copy.deepcopy(prepared['scope']),
        'consumed_dependencies_sha256':digest(dependencies(prepared)),
        'lifecycle_cost_input':copy.deepcopy(lifecycle_cost_input),'source_records':copy.deepcopy(source_records)}
    sha=digest(value);ref={'preparation_id':'canonical-pool-lcc-task:'+sha,'scope':copy.deepcopy(prepared['scope']),'input_sha256':sha}
    checked_pool_input(owner,prepared,value,ref)
    owner.entry.namespace.prepare(ref['preparation_id'],ref['scope'],sha,value)
    need(owner.entry.namespace.preparation(ref['preparation_id'],ref['scope'],sha)==value,'LCC_ORIGINAL_POOL_TASK_PREPARATION_READBACK')
    return ref


def load_pool_task_input(owner,prepared,ref):
    need(all(ref['scope'].get(key)==prepared['scope'].get(key) for key in
        ('project_id','assessment_session_id','native_document_unique_id','component_instance_id','component_category','catalogue_ref')),
         'LCC_POOL_TASK_PREPARATION_SCOPE_CHANGED')
    value=owner.entry.namespace.preparation(ref['preparation_id'],ref['scope'],ref['input_sha256'])
    need(digest(value)==ref['input_sha256'],'LCC_POOL_TASK_PREPARATION_HASH_CHANGED')
    if ref['scope']!=prepared['scope'] or value['consumed_dependencies_sha256']!=digest(dependencies(prepared)):
        prepared.setdefault('lifecycle_cost_preparation_gaps',[]).append('LCC_POOL_TASK_INPUT_FOR_OTHER_FROZEN_COMPOSITION')
        return None
    try:
        return checked_pool_input(owner,prepared,value,ref)
    except ValueError as error:
        if str(error) not in ('POOL_EXACT_RECORD_NOT_FOUND','POOL_EXACT_RECORD_NOT_FOUND_OR_VERSION_CHANGED','CANONICAL_CURRENT_RECORD_REVOKED','LCC_POOL_TASK_SOURCE_VALIDATION_CHANGED'):
            raise
        prepared.setdefault('lifecycle_cost_preparation_gaps',[]).append('LCC_POOL_SOURCE_UNAVAILABLE:'+str(error))
        return None
