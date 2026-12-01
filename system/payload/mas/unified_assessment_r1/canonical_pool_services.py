"""Exact internal removal/disposal service inputs over the original shared pool.

The caller supplies bounded task-relevant references, never a whole-library scan.
Source price/Use schemas and original matching/quantity/coverage remain unchanged.
"""
from copy import deepcopy
from .canonical_env_evaluator import digest
from .canonical_preparation import need
from .canonical_lcc_contracts import PRICE_FACT, SERVICE_USE, validate_record

INTERNAL_SCOPE = 'internal_removal_disposal'
UPLOADED_SCOPE = 'uploaded_removal_disposal'
SOURCE_KEYS = ('record_ref', 'validation_ref', 'validation_rule')


def source_descriptor(row):
    value = {key:deepcopy(row[key]) for key in SOURCE_KEYS}
    if row.get('internal_service_scope') is not None:
        need(row['internal_service_scope'] in (INTERNAL_SCOPE, UPLOADED_SCOPE), 'LCC_INTERNAL_SERVICE_SCOPE_UNSUPPORTED')
        value['internal_service_scope'] = row['internal_service_scope']
    if row.get('release_ref') is not None:
        value['release_ref'] = deepcopy(row['release_ref'])
    return value


def read_source(provider, row):
    """One exact rule/version/content/validity read; no source attachment lookup."""
    if row.get('internal_service_scope') is None:
        return provider.get_issued_record(row['record_ref'], validation_rule=row['validation_rule'])
    source_descriptor(row)
    if row.get('release_ref') is not None:
        return provider.get_selected_service_record(row['release_ref'], package_kind='removal_disposal', record_ref=row['record_ref'], historical=True)
    return provider.get_internal_removal_record(row['record_ref'], validation_rule=row['validation_rule'])


def resolve_internal_services(provider, source_records, *, preloaded=None):
    """Resolve explicit price/Use pairs once, preserving their complete source data."""
    need(type(source_records) is list, 'LCC_EXACT_INTERNAL_SERVICE_SOURCES_REQUIRED')
    grouped, loaded_records, cache, companions, member_cache, member_documents = {}, [], {}, {}, {}, {}
    record_reads = dict(preloaded or {})
    for row in source_records:
        scope = row.get('internal_service_scope')
        need(scope in (INTERNAL_SCOPE, UPLOADED_SCOPE), 'LCC_EXPLICIT_INTERNAL_SERVICE_SCOPE_REQUIRED')
        role, token = row['operand_role'], row['service_token']
        need(role in ('price_fact', 'service_use') and type(token) is str and token,
            'LCC_EXACT_SERVICE_SOURCE_ROLE_REQUIRED')
        expected = PRICE_FACT if role == 'price_fact' else 'mas-lcc-service-use/1.1'
        need(row['record_ref']['source_schema_version'] == (expected if scope == INTERNAL_SCOPE else 'mas-removal-disposal-service/1.0'),
             'LCC_EXACT_SOURCE_ROLE_SCHEMA_REQUIRED')
        group = grouped.setdefault(token,{})
        need(role not in group, 'LCC_UNIQUE_POOL_SERVICE_SOURCE_REQUIRED')
        descriptor = source_descriptor(row)
        ref_key = digest(row['record_ref'])
        key = digest([descriptor, role, row.get('use_identity')]) if scope == UPLOADED_SCOPE else digest(descriptor)
        if key not in cache:
            if ref_key not in record_reads:
                record_reads[ref_key] = read_source(provider,row)
            loaded = record_reads[ref_key]
            need(loaded['record_ref'] == row['record_ref'] and loaded['validation_ref'] == row['validation_ref'],
                'LCC_POOL_TASK_SOURCE_VALIDATION_CHANGED')
            if scope == UPLOADED_SCOPE:
                raw = loaded['data']
                if role == 'price_fact':
                    body = deepcopy(raw['price'])
                else:
                    matches = [use for use in raw['uses'] if [use['use_id'], use['use_version']] == row['use_identity']]
                    need(len(matches) == 1, 'LCC_EXACT_UPLOADED_SERVICE_USE_NOT_FOUND')
                    body = deepcopy(matches[0])
            else:
                body = deepcopy(loaded['data'] if loaded.get('legacy_service_record') else loaded['record'].get('data',loaded['record']))
            if role == 'service_use':
                body.pop('mode_id',None)
                body['schema_version'] = SERVICE_USE
            validate_record(body, PRICE_FACT if role == 'price_fact' else SERVICE_USE)
            cache[key] = body
            if role == 'service_use' and 'member_path' in body['measurement_rule_ref']:
                from shared_evidence_pool_r1.batch_contract import document
                rule_ref=body['measurement_rule_ref']
                members=loaded.get('members',[])
                projected = [item for item in members if item.get('service_member_role') == 'correlated_provisional_rule']
                observed = [item for item in members if item.get('service_member_role') == 'correlated_observation_relation']
                if observed:
                    from shared_evidence_pool_r1.observed_removal_data import observation_rule
                    from .canonical_service_rules import validate_rule
                    need(len(observed)==1 and not projected, 'LCC_EXACT_OBSERVED_SERVICE_RELATION_REQUIRED')
                    relation_member=observed[0]
                    relation=document(provider.get_internal_removal_member(row['record_ref'],relation_member,
                        validation_rule=row['validation_rule'],expected_validation_ref=row['validation_ref']))
                    old=document(provider.get_internal_removal_member(row['record_ref'],rule_ref,
                        validation_rule=row['validation_rule'],expected_validation_ref=row['validation_ref']))
                    need(relation['typed_measurement_ref']==rule_ref and relation['provisional_use_ref']['sha256']==row['record_ref']['sha256']
                        and all(old[k]==body[k] for k in ('service_id','service_version','use_id','use_version')),
                        'LCC_OBSERVED_SERVICE_EXACT_RECORD_JOIN_CHANGED')
                    price_sha=relation['provenance']['observed_price']['sha256']
                    relation_ref={k:relation_member[k] for k in ('path','bytes','sha256')}
                    rule=observation_rule(old,rule_ref,price_sha,relation_ref)
                    validate_rule(rule,allow_correlated=True)
                    target=old['target']
                    table={'source_observation_relation_ref':relation_ref,'rows':[{'frozen_identity':target['library_identity'],
                        'current_material_record_sha256':target['record_ref']['sha256'],'current_material_Data_sha256':target['data_sha256'],
                        'canonical_slot_id':target['canonical_slot'],'rule_candidates':[old['rule_id']],'semantic_attributes':{}}]}
                    companions[key]={'companion_rule':rule,'companion_rule_ref':deepcopy(rule_ref),'correspondence_table':table,
                        'correlated_provisional_source':{'projection_ref':{**relation_ref,'value_sha256':digest(rule)},
                            'correspondence_sha256':digest(table),'original_measurement_ref':deepcopy(rule_ref),
                            'price_record_sha256':price_sha,'use_record_sha256':row['record_ref']['sha256']}}
                elif projected or any(item['path']==rule_ref['member_path'] and item['sha256']==rule_ref['sha256'] for item in members):
                    def read_member(ref):
                        key=ref['sha256']
                        need(any(item['sha256']==key and item['bytes']==ref['bytes'] for item in members),
                            'POOL_EXACT_RECORD_MEMBER_NOT_FOUND')
                        if key not in member_cache:
                            member_cache[key]=provider.get_internal_removal_member(row['record_ref'],ref,
                                validation_rule=row['validation_rule'],expected_validation_ref=row['validation_ref'])
                        return member_cache[key]
                    tables=[item for item in members if item.get('service_member_role')=='material_correspondence']
                    need(len(tables)==1,'SERVICE_CURRENT_CORRESPONDENCE_REQUIRED')
                    if tables[0]['sha256'] not in member_documents:
                        member_documents[tables[0]['sha256']]=document(read_member(tables[0]))
                    table=member_documents[tables[0]['sha256']]
                    from .canonical_service_rules import validate_rule
                    extra = {}
                    if projected:
                        from shared_evidence_pool_r1.standalone_material_codec_r7 import pointer
                        choices = [item for item in table['services'] if all(item[k] == body[k]
                            for k in ('service_id','service_version','use_id','use_version'))]
                        need(len(projected) == len(choices) == 1, 'LCC_EXACT_CORRELATED_POOL_RULE_REQUIRED')
                        source = choices[0]; ref = source['MAS_preview_rule']; original = source['measurement_rule']
                        need(projected[0]['path'] == ref['member_path'] and all(projected[0][k] == ref[k] for k in ('bytes','sha256'))
                            and all(original[k] == rule_ref[k] for k in ('bytes','sha256'))
                            and any(item['path'] == original['member_path'] and all(item[k] == original[k] for k in ('bytes','sha256')) for item in members),
                            'LCC_CORRELATED_POOL_ATTACHMENT_CHANGED')
                        if ref['sha256'] not in member_documents:
                            member_documents[ref['sha256']] = document(read_member(projected[0]))
                        rule = pointer(member_documents[ref['sha256']], ref['json_pointer'])
                        need(digest(rule) == ref['value_sha256'], 'LCC_CORRELATED_POOL_RULE_VALUE_CHANGED')
                        validate_rule(rule, allow_correlated=True)
                        extra['correlated_provisional_source'] = {'projection_ref':deepcopy(ref),
                            'correspondence_sha256':digest(table), 'original_measurement_ref':deepcopy(original),
                            'price_record_sha256':source['price']['sha256'], 'use_record_sha256':source['Use']['sha256']}
                    else:
                        raw=read_member(rule_ref)
                        if rule_ref['sha256'] not in member_documents:member_documents[rule_ref['sha256']]=document(raw)
                        rule=member_documents[rule_ref['sha256']]
                        validate_rule(rule)
                        need(all(rule[k]==body[k] for k in ('service_id','service_version','use_id','use_version')),
                            'SERVICE_RULE_USE_IDENTITY_CONFLICT')
                    companions[key]={'companion_rule':rule,'companion_rule_ref':deepcopy(rule_ref),
                        'correspondence_table':table,**extra}
        group[role] = deepcopy(cache[key])
        if scope == UPLOADED_SCOPE:
            group['uploaded_data'] = record_reads[ref_key]['data']
            for field in ('role_material_rules', 'source_condition_text'):
                if field in record_reads[ref_key]:
                    group[field] = record_reads[ref_key][field]
            group['release_ref'] = row['release_ref']
        if key in companions:group.update(deepcopy(companions[key]))
        group[role+'_ref'] = deepcopy(row['record_ref'])
        loaded_records.append(deepcopy(row))
    services = {}
    for token, group in grouped.items():
        need('price_fact' in group and 'service_use' in group, 'LCC_POOL_TASK_EXACT_PRICE_AND_USE_RECORDS_REQUIRED')
        fact, use = group['price_fact'], group['service_use']
        need(all(fact[key] == use[key] for key in ('service_id','service_version')),
            'LCC_POOL_SERVICE_PRICE_USE_IDENTITY_CHANGED')
        need(bool(use['operations']) and set(use['operations']) <= {'demolition','disposal'},
            'LCC_INTERNAL_REMOVAL_DISPOSAL_OPERATIONS_REQUIRED')
        refs = [group['price_fact_ref'],group['service_use_ref']]
        services[token] = {'price_fact':fact,'service_use':use,
            'qualification_refs':[{'record_id':ref['permanent_id']+'@'+ref['record_version'],'sha256':ref['sha256']} for ref in refs],
            'registered_source_refs':[{'record_id':ref['permanent_id']+'@'+ref['record_version'],'sha256':ref['sha256']} for ref in refs],
            'pool_source_refs':{'price_fact':group['price_fact_ref'],'service_use':group['service_use_ref']},
            'internal_service_scope':INTERNAL_SCOPE}
        if 'uploaded_data' in group:
            data = group['uploaded_data']
            services[token]['internal_service_scope'] = UPLOADED_SCOPE
            glazing_check = 'vf3_two_4mm_panes_and_source_size_verified'
            if any(row['condition_id'] == glazing_check for row in use['required_conditions']):
                statement = group.get('source_condition_text', {}).get(glazing_check)
                if isinstance(statement, str):
                    services[token]['source_condition_text'] = {glazing_check:statement}
            services[token]['uploaded_removal_projection'] = {
                'schema_version': 'mas-uploaded-removal-price-projection/1.0',
                'record_ref': deepcopy(group['service_use_ref']), 'release_ref': deepcopy(group['release_ref']),
                'price_fact_semantic_sha256': digest(fact), 'service_use_semantic_sha256': digest(use),
                'evidence_maturity': 'user_provided', 'formal_review_status': 'not_independently_verified',
                **({'role_material_rules':deepcopy(group['role_material_rules'])} if 'role_material_rules' in group else {}),
                **({'applicability':deepcopy(data['applicability'])} if 'applicability' in data else {}),
                **({'condition_rules':deepcopy(data['condition_rules'])} if 'condition_rules' in data else {}),
                **{key: deepcopy(data[key]) for key in ('source', 'sub_component_types', 'quantity_basis',
                    'included', 'excluded', 'mutually_exclusive_services')}}
        if 'companion_rule' in group:
            services[token].update({key:deepcopy(group[key]) for key in
                ('companion_rule','companion_rule_ref','correspondence_table')})
            from shared_evidence_pool_r1.internal_removal_package_r1 import RULE
            source_rows=[row for row in loaded_records if row['service_token']==token]
            if all(row['validation_rule']==RULE for row in source_rows):
                services[token]['internal_service_data_binding']={'schema_version':'mas-internal-removal-service-data-binding/1.0',
                    'scope':INTERNAL_SCOPE,'scientific_review_claimed':False,
                    'price_fact_semantic_sha256':digest(fact),'service_use_semantic_sha256':digest(use),
                    'companion_rule_semantic_sha256':digest(group['companion_rule']),
                    'source_records':[source_descriptor(row) for row in source_rows]}
                if 'correlated_provisional_source' in group:
                    services[token]['internal_service_data_binding']['correlated_provisional_source'] = deepcopy(group['correlated_provisional_source'])
                services[token]['source_evidence']=[{'record_ref':deepcopy(row['record_ref']),
                    'validation_ref':deepcopy(row['validation_ref']),'validation_rule':RULE,
                    'evidence_maturity':'source_observation','formal_review_status':'not_independently_verified',
                    'calculation_scope':'provisional_early_screening','source_data_scope':INTERNAL_SCOPE,
                    'scientific_review_claimed':False} for row in source_rows]
    return services, loaded_records


def correspondence_covered_roles(rule):
    """Only the source rule's declared primary/required/residual roles join."""
    coverage = rule['exiting_coverage']
    return (set(rule['scope_classification']['primary_roles']) | set(coverage['required_roles'])
        | {row['role'] for row in coverage['included_residuals']})


def check_correspondence_identity(row, *, record_ref, library_identity, data_sha256):
    """Content join only; correspondence never creates scientific/Use qualification."""
    need(type(library_identity) is dict and set(library_identity) == {
        'authority_namespace_id','permanent_object_id','database_version'},
        'LCC_EXACT_CORRESPONDENCE_IDENTITY_REQUIRED')
    need(type(record_ref) is dict and set(record_ref) == {'producer_domain','source_schema_version','permanent_id','record_version','sha256'}
        and all(type(library_identity[key]) is str and library_identity[key] for key in library_identity)
        and type(record_ref['sha256']) is str and len(record_ref['sha256']) == 64
        and all(char in '0123456789abcdef' for char in record_ref['sha256']),
        'LCC_EXACT_CORRESPONDENCE_RECORD_REF_REQUIRED')
    need(row.get('frozen_identity') == library_identity
        and record_ref.get('permanent_id') == library_identity['permanent_object_id']
        and row.get('current_material_record_sha256') == record_ref.get('sha256')
        and row.get('current_material_Data_sha256') == data_sha256
        and type(data_sha256) is str and len(data_sha256) == 64
        and all(char in '0123456789abcdef' for char in data_sha256),
        'LCC_CORRESPONDENCE_FULL_IDENTITY_OR_CONTENT_MISMATCH')
    return deepcopy(row)


def prepare_internal_service_events(provider, *, source_records, task, objects, bound_token, initial_services=None):
    """Existing event matcher; missing/ambiguous/physical conditions stay local."""
    services, records = resolve_internal_services(provider,source_records)
    return prepare_resolved_service_events(provider, services=services, source_records=records,
        task=task, objects=objects, bound_token=bound_token, initial_services=initial_services)


def prepare_resolved_service_events(provider, *, services, source_records, task, objects, bound_token, initial_services=None):
    """Continue the same task's resolved sources; keep matching and quantity checks."""
    from .canonical_lcc_preparation import prepare_events
    services, records = deepcopy(services), deepcopy(source_records)
    for token, service in (initial_services or {}).items():
        use = service['service_use']
        need(token not in services and service.get('initial_installed_facts') is not None
            and use['allowed_event_kinds'] == ['initial_installation']
            and use['operations'] == ['installation'] and use['allowed_purposes'] == ['main_lcc'],
            'LCC_NORMAL_INITIAL_SERVICE_MUST_RETAIN_INITIAL_ONLY_PURPOSE')
        services[token] = deepcopy(service)
    # A package-local companion rule is DATA, not an already implemented kernel
    # predicate. Do not match its broad Use while silently dropping that rule.
    unprojected = {key:value['service_use']['measurement_rule_ref'] for key,value in services.items()
        if 'member_path' in value['service_use']['measurement_rule_ref'] and 'companion_rule' not in value}
    material_reads={}
    for service in services.values():
        if 'companion_rule' not in service:continue
        joined={}
        covered_roles=correspondence_covered_roles(service['companion_rule'])
        for token,obj in objects.items():
            if obj['subject'].get('canonical_slot_id') not in covered_roles:continue
            source=obj.get('material_binding')
            if source is None:continue
            key=digest(source)
            if key not in material_reads:
                loaded=provider.get_record(source['record_ref'])
                need(loaded['record_ref']==source['record_ref'] and loaded['validation_ref']==source['validation_ref']
                    and digest(loaded['data'])==source['data_sha256'],'LCC_RULE_CURRENT_MATERIAL_CONTENT_CHANGED')
                material_reads[key]=loaded
            matches=[row for row in service['correspondence_table']['rows'] if row['frozen_identity']==source['library_identity']]
            if len(matches)!=1:continue
            row=check_correspondence_identity(matches[0],record_ref=source['record_ref'],
                library_identity=source['library_identity'],data_sha256=source['data_sha256'])
            if row['canonical_slot_id']!=obj['subject'].get('canonical_slot_id'):continue
            joined[token]=row
        service['material_correspondences']=joined
    supported = {key:value for key,value in services.items() if key not in unprojected}
    output = prepare_events(task=task,objects=objects,services=supported,bound_token=bound_token)
    from .canonical_lcc_preparation import native_line_binding, uploaded_removal_conditions
    for event in output['event_set']['events']:
        fields=event['project_fields'];kind=fields['kind']
        if not fields['services']:continue
        year='0' if kind=='initial_installation' else '50' if kind=='terminal' else str(next(
            row['event']['year'] for row in task['workpacks'] if row['token']==fields['schedule_event_token']))
        binding={'physical_event_id':event['event_id'],'event_year':year,
            'frozen_input_ref':deepcopy(task['frozen_input_ref']),'source_refs':[deepcopy(task['frozen_input_ref'])],
            'quantity_bindings':{},'coverage_bindings':{},'condition_bindings':{},'companion_rule_bindings':{}}
        if kind=='terminal':binding['terminal_batch_bindings']=deepcopy(task['terminal_batches'])
        if kind=='replacement':binding['shared_schedule_event_id']=fields['schedule_event_token']
        for line in fields['services']:
            proof=line.pop('companion_rule_binding',None)
            service=services[line['service_token']]
            if proof is not None:line['companion_rule_binding']=proof
            native=native_line_binding(task,line=line,service=service,qualification={},event_kind=kind,
                event_ref=task['frozen_input_ref'],scaffolding=None)
            line.pop('companion_rule_binding',None)
            if proof is not None:binding['companion_rule_bindings'][line['line_id']]=proof
            if native is not None:
                binding['quantity_bindings'][line['line_id']]=native['measurement']
                binding['coverage_bindings'][line['line_id']]=native['coverage']
            conditions = proof['binding']['conditions'] if proof is not None else {}
            if service.get('uploaded_removal_projection') and service['service_use']['required_conditions']:
                exiting = task['terminal_batches'] if kind == 'terminal' else next(
                    row['outgoing_batch_ids'] for row in task['workpacks'] if row['token'] == fields['schedule_event_token'])
                conditions, missing = uploaded_removal_conditions(task, objects, line, service,
                    kind=kind, year=int(year), event_id=event['event_id'], exiting=exiting, event_lines=fields['services'])
                need(not missing, 'LCC_UPLOADED_PREPARED_CONDITION_SET_CHANGED')
            binding['condition_bindings'][line['line_id']]={'use_id':service['service_use']['use_id'],
                'use_version':service['service_use']['use_version'],'conditions':deepcopy(conditions)}
            declarations={key:value['actual'] for key,value in conditions.items()
                if value['evidence_basis']=='explicit_project_declaration'}
            if declarations:fields.setdefault('condition_inputs',{})[line['line_id']]=declarations
            scope=line.pop('service_scope_binding',None)
            if scope is not None:
                scope.pop('_prepared_measurement',None)
                binding.setdefault('service_scope_bindings',{})[line['line_id']]=scope
        event['owner_binding']=binding
    output['missing_inputs'].extend('LCC_INTERNAL_MEASUREMENT_RULE_ADAPTER_REQUIRED:'+key for key in unprojected)
    return {'resolved_services':services,'source_records':records,'unprojected_rule_refs':deepcopy(unprojected),**output}
