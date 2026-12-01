"""Separate original ENV/ECO tool executions and exact saved-result reuse."""
from contextlib import contextmanager, nullcontext
import copy
from startup_diagnostics_r1 import measured, call as diagnostic_call
from normal_entry_pool_bridge_r1 import protected_admission_replay

from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding, REVIEWED_PARENT_STORAGE_FORMAT

from .canonical_env_evaluator import digest, evaluate_shared_object_candidate
from .canonical_preparation import need
from .canonical_lcc import evaluate_component


@contextmanager
def _domain_read_validation(owner):
    """Share original read admission within one domain check, then close it before writing."""
    runtime = getattr(owner.service.pipeline_authority, '_installed_runtime', None)
    read_scope = (runtime.library_read_scope() if type(runtime) is InstalledRuntimeBinding
                  and getattr(runtime, '_library_read_scope', None) is None else nullcontext())
    with protected_admission_replay(), read_scope:
        yield


def _result_storage_format(owner, authority, *, permit_compact, parent=False, optimization=False):
    namespace = owner.entry.namespace
    installed = getattr(authority, '_installed_runtime', None)
    if permit_compact and 'reviewed_result_storage' in authority.policy:
        need(type(installed) is InstalledRuntimeBinding, 'CANONICAL_RESULT_ORIGINAL_INSTALLED_AUTHORITY_REQUIRED')
        if optimization:
            return installed.reviewed_optimization_result_write_format(namespace)
        storage = installed.reviewed_result_write_format(namespace, parent=parent)
        need(storage is not None, 'CANONICAL_RESULT_STORAGE_FORMAT_NOT_SELECTED')
        return storage


@measured('assessment.domain_store_commit')
def _seal_canonical_result(owner, job, scope, pin, facts, *, storage_format=None, range_collections_format=None):
    storage = {'storage_format':storage_format} if storage_format is not None else {}
    views = storage if storage else {'report_view': facts, 'explanation_view': facts}
    result = {'result_id': job + '_RESULT', 'scope': scope, 'input_sha256': pin, 'sealed': True,
              'formal_consumption_allowed': False, 'facts': facts, 'local_project_binding': copy.deepcopy(owner.entry.project),
              **views}
    options = {**storage, 'range_collections_format':range_collections_format} if range_collections_format else storage
    state = owner.entry.namespace.seal(job, scope, pin, result, **options)
    need(state['sealed_result']['result_sha256'] == digest(result), 'CANONICAL_ORIGINAL_RESULT_SAVE_READBACK')
    return state


def save_lcc_bound_preparation(owner, authority, preparation_id, scope, pin, bundle):
    namespace = owner.entry.namespace
    lifecycle = bundle.get('lifecycle_cost_input') or {}
    installed = getattr(authority, '_installed_runtime', None)
    if (lifecycle.get('source_binding') or {}).get('kind') == 'original_shared_pool_task' and (
            'reviewed_lcc_operands_storage' in authority.policy):
        need(type(installed) is InstalledRuntimeBinding, 'CANONICAL_LCC_ORIGINAL_INSTALLED_AUTHORITY_REQUIRED')
        storage = installed.lcc_operands_write_format(namespace)
        need(storage is not None, 'CANONICAL_LCC_OPERANDS_STORAGE_FORMAT_NOT_SELECTED')
        return namespace.prepare(preparation_id, scope, pin, bundle, storage_format=storage)
    return namespace.prepare(preparation_id, scope, pin, bundle)


def is_reference_parent(saved):
    return bool(saved and saved['result'].get('storage_format') == REVIEWED_PARENT_STORAGE_FORMAT)


def assessment_domain_results(owner, prepared, saved):
    """Only separate child wrappers own numerical facts and their physical locators."""
    if not is_reference_parent(saved):
        return {}
    facts = saved['result']['facts']
    need(saved['result']['input_sha256'] == digest(prepared) and facts['scope'] == prepared['scope'],
         'CANONICAL_DOMAIN_REFERENCE_FROZEN_INPUT_CHANGED')
    children = owner.entry.namespace.assessment_domain_results(saved)
    _domain_slot_pairs(children, prepared)
    return children


def read_saved_scientific_evidence(owner, request):
    """Read one published component through its original Owner; never execute it."""
    import json
    from .canonical_env_evaluator import canonical
    fields = {'schema_version', 'accepted_model_ref', 'instance_id', 'detail_sha256'}
    need(type(request) is dict and set(request) == fields
         and request['schema_version'] == 'mas-read-saved-scientific-evidence/1.0'
         and type(request['instance_id']) is str and type(request['detail_sha256']) is str,
         'EXACT_SAVED_SCIENTIFIC_EVIDENCE_REQUEST_REQUIRED')
    owner._permission('read_assessment')
    with owner.entry.mutex:
        held = getattr(owner, '_held_model_publication', None)
        uid = request['instance_id']
        need(held is not None and held.manifest['descriptor']['accepted_model_ref'] == request['accepted_model_ref']
             and uid in held.summaries, 'SCIENTIFIC_EVIDENCE_MODEL_OR_INSTANCE_CHANGED')
        reference = held.summaries[uid]['detail_ref']
        need(reference['sha256'] == request['detail_sha256'], 'SCIENTIFIC_EVIDENCE_DISPLAY_CHANGED')
        raw = held.detail(reference['sha256'])
        import hashlib
        need(hashlib.sha256(raw).hexdigest() == reference['sha256'], 'SCIENTIFIC_EVIDENCE_DETAIL_HASH_CHANGED')
        packet = json.loads(raw)
        need(packet['accepted_model_ref'] == request['accepted_model_ref'] and packet['instance_id'] == uid,
             'SCIENTIFIC_EVIDENCE_DETAIL_BINDING_CHANGED')
        component = packet['component']
        current, result_ref = component.get('preparation_ref'), component.get('saved_result')
        need(type(current) is dict and type(result_ref) is dict
             and current['scope']['component_instance_id'] == uid,
             'SCIENTIFIC_EVIDENCE_COMPLETE_SAVED_PARENT_REQUIRED')
        prepared = parent_input(owner, current)
        saved = owner.entry.namespace.read_result(result_ref['result_id'], result_ref['result_sha256'], current['scope'])
        need({key: saved[key] for key in ('result_id', 'result_sha256')} == result_ref
             and saved['result']['scope'] == current['scope']
             and saved['result']['input_sha256'] == current['input_sha256']
             and digest(saved['result']) == saved['result_sha256'],
             'SCIENTIFIC_EVIDENCE_ORIGINAL_RESULT_BINDING_CHANGED')
        children = assessment_domain_results(owner, prepared, saved)
        if not children:
            need(type(saved['result'].get('facts', {}).get('lifecycle_eco', {}).get('cashflows')) is list,
                 'SCIENTIFIC_EVIDENCE_HISTORICAL_LEDGER_NOT_AVAILABLE')
        value = {'schema_version': 'mas-saved-scientific-evidence/1.0',
            'accepted_model_ref': request['accepted_model_ref'], 'instance_id': uid,
            'detail_ref': reference, 'preparation_ref': current, 'prepared_input': prepared,
            'saved_parent': saved, 'domain_results': children,
            'read_starts_calculation': False, 'Store_writes': 0}
        need(len(canonical(value)) <= 15 * 1024 * 1024, 'SCIENTIFIC_EVIDENCE_RESPONSE_LIMIT')
        owner._permission('read_assessment')
        return copy.deepcopy(value)


def _domain_slot_pairs(children, prepared=None):
    env = children['ENV']['result']['facts']['slots']
    eco = children['ECO']['result']['facts']['slots']
    pairs = list(zip(env, eco, strict=True))
    if prepared is not None:
        need([row['slot_id'] for row in prepared['slots']] == [row['slot_id'] for row in env],
             'CANONICAL_DOMAIN_FROZEN_SLOT_ORDER_CHANGED')
    for a, b in pairs:
        need(a['slot_id'] == b['slot_id'], 'CANONICAL_DOMAIN_SLOT_JOIN')
        left, right = a.get('candidate_pool'), b.get('candidate_pool')
        if left and right:
            need(left['pool_ref'] == right['pool_ref'], 'CANONICAL_DOMAIN_CANDIDATE_POOL_JOIN')
            need([(row['slot_id'],row.get('candidate_source_key')) for row in left['members']] ==
                 [(row['slot_id'],row.get('candidate_source_key')) for row in right['members']],
                 'CANONICAL_DOMAIN_CANDIDATE_MEMBER_IDENTITY_JOIN')
    return pairs


def recover_reference_parent_head(owner, current, saved):
    if not is_reference_parent(saved):
        return
    namespace = owner.entry.namespace
    with owner.entry.mutex:
        head = namespace.assessment_head(owner._session(),compact=True)
        if head is not None and head['value']['current'] == current and head['value']['result_ref'] is None:
            # The original seal may have committed before its response or head append.
            from .canonical_owner import append_assessment_head
            authority = owner._permission('analyze_assessment')
            owner.head = append_assessment_head(owner,authority,current,
                {key:saved[key] for key in ('result_id','result_sha256')},head)


def _source_evidence(slot):
    value = slot.get('source_evidence')
    return copy.deepcopy(value if type(value) is list else [value] if value else [])


def _evidence_rows(slots):
    return list({digest(value): value for slot in slots for value in _source_evidence(slot)}.values())


def _with_evidence(value, evidence):
    return {**value, 'source_evidence': copy.deepcopy(evidence), 'calculation_scope': 'provisional_early_screening',
        'formal_admission_allowed': False} if evidence else value


def component_objective(facts, domain, expected_slot_ids=None):
    """Scientific Owner projection of full component totals, never admission."""
    from assessment_bounds_r1.assessment_bounds import _sum
    if domain == "ENV":
        slots = facts.get("slots") or []
        ids = [row["slot_id"] for row in slots]
        complete = (bool(slots) and expected_slot_ids is not None and len(ids) == len(set(ids))
            and set(ids) == set(expected_slot_ids) and all(row.get("ENV")
                and row["ENV"]["cumulative_excluding_D"]["status"] == "available" for row in slots))
        amount = _sum([repr(row["ENV"]["cumulative_excluding_D"]["value"]) for row in slots]) if complete else None
        return _with_evidence({"status":"available" if complete else "unknown", "value_lexeme":amount,
            "unit":"kgCO2eq", "study_period_years":50, "basis":"A1-A3+B4+selected_C_excluding_D"}, _evidence_rows(slots))
    need(domain == "ECO", "CANONICAL_EXACT_DOMAIN_REQUIRED")
    lcc = facts.get("lifecycle_eco") or {}
    total = lcc.get("cost_summary", {}).get("total", {})
    complete = (lcc.get("status") == "available" and lcc.get("cost_scope") == "scoped_lcc_without_repair"
        and lcc.get("study_period_years") == 50 and lcc.get("value_basis") == "present_value"
        and total.get("status") == "calculated" and not total.get("missing_inputs") and lcc.get("value_lexeme") is not None)
    return _with_evidence({"status":"available" if complete else "unknown", "value_lexeme":lcc["value_lexeme"] if complete else None,
        "unit":"EUR", "study_period_years":50, "basis":"full_50y_lcc_present_value"}, _evidence_rows(facts.get("slots", [])))


def parent_input(owner, current):
    owner._permission("read_assessment")
    with owner.entry.mutex:
        prepared = owner.entry.namespace.preparation(current["preparation_id"], current["scope"], current["input_sha256"])
        need(digest(prepared) == current["input_sha256"], "CANONICAL_PARENT_INPUT_HASH")
        head = owner.entry.namespace.assessment_head(owner._session(), instance_id=current['scope']['component_instance_id'])
        found = (head or {}).get("value", {}).get("current_instances", {}).get(current["scope"]["component_instance_id"], {})
        if prepared.get("execution_scope") == "external_wall_example":
            from .external_wall_example import validate_parent
            validate_parent(owner, current, prepared)
        elif prepared.get('execution_scope')=='component':
            from .component_preparation import validate_parent
            validate_parent(owner,current,prepared)
        else:
            if found.get("current") != current:
                # The original model writer can adopt an exact saved input without
                # rewinding the historical assessment head or executing it again.
                selected = owner.entry.namespace.model_component_binding(owner._session(),
                    current['scope']['component_instance_id']) or {}
                adopted = selected.get('scientific_input_ref')
                binding = selected.get('component_adoption')
                source=prepared.get('accepted_model_ref')
                joined=(source==selected.get('accepted_model_ref') or type(binding) is dict
                    and binding.get('scientific_input_ref')==current
                    and binding.get('source_accepted_model_ref')==source
                    and binding.get('accepted_model_ref')==selected.get('accepted_model_ref'))
                need(adopted==current and joined and source is not None,
                    "CANONICAL_AGENT_CURRENT_COMPONENT_FREEZE_REQUIRED")
        return prepared


def domain_input(prepared, domain):
    from .canonical_preparation import ECO_DEPENDENCY_SEMANTICS
    scaffold_dependencies = {}
    if domain == "ECO" and "ECO_dependency_semantics" in prepared:
        need(prepared["ECO_dependency_semantics"] == ECO_DEPENDENCY_SEMANTICS,
            "CANONICAL_ECO_DEPENDENCY_SEMANTICS_UNSUPPORTED")
        scaffold_dependencies = {"ECO_dependency_semantics": prepared["ECO_dependency_semantics"],
            **{key: prepared[key] for key in ("building_scaffold_preparation_gaps", "building_scaffold_scope_status")
                if key in prepared}}
    if domain == 'ECO' and 'ECO_attribution_version' in prepared:
        from .canonical_preparation import ECO_ATTRIBUTION_VERSION
        need(prepared['ECO_attribution_version'] == ECO_ATTRIBUTION_VERSION, 'ECO_ATTRIBUTION_VERSION_UNSUPPORTED')
        scaffold_dependencies['ECO_attribution_version'] = prepared['ECO_attribution_version']
    def operands(slot):
        return {"slot_id": slot["slot_id"], **({"candidate_source_key": slot["candidate_source_key"]} if slot.get("candidate_source_key") else {}),
            **({"candidate_lifecycle": slot["candidate_lifecycle"]} if domain == "ECO" and slot.get("candidate_lifecycle") else {}),
            **({"source_evidence": _source_evidence(slot)} if slot.get("source_evidence") else {}), **({"ENV_input": slot["ENV_input"], "ENV_reasons": slot["ENV_reasons"]}
            if domain == "ENV" else {"ECO": slot["ECO"], "native_quantity": slot["native_quantity"],
                "replacement_schedule": slot["ENV_input"]["replacement_schedule"]})}
    from .canonical_initial_service import PROVISIONAL_INITIAL_RULE_VERSION,provisional_initial_rule_applies
    rule = ({'initial_service_eligibility_version':PROVISIONAL_INITIAL_RULE_VERSION}
        if domain=='ECO' and provisional_initial_rule_applies(prepared) else {})
    if (domain == 'ECO' and prepared.get('lifecycle_cost_input')
            and prepared.get('scenario', {}).get('building_scaffold_work_package_task_ref')):
        from .canonical_lcc import SHARED_SCOPE_RULE_VERSION
        rule['lifecycle_scope_rule_version'] = SHARED_SCOPE_RULE_VERSION
    slots = []
    for slot in prepared["slots"]:
        value = operands(slot)
        if slot.get("candidate_pool"):
            value["candidate_pool"] = {"pool_ref": slot["candidate_pool"]["pool_ref"],
                "members": [operands(row) for row in slot["candidate_pool"]["members"]]}
        slots.append(value)
    return {"schema_version": "mas-canonical-domain-input/1.0", "scope": prepared["scope"], "domain": domain,
        **({"model_run_scope_sha256": prepared["model_run_scope_sha256"]} if "model_run_scope_sha256" in prepared else {}),
        "ENV_context": prepared["ENV_context"] if domain == "ENV" else None, "slots": slots, **rule,
        **({"lifecycle_cost_input": prepared.get("lifecycle_cost_input"), "project_context": prepared["project_context"],
            "scenario": prepared["scenario"], "project_economic_profile": prepared.get("project_economic_profile"),
            "project_economic_gap_codes": prepared.get("project_economic_gap_codes", []),
            **scaffold_dependencies} if domain == "ECO" else {})}


def same_component_scope(before, after):
    """Snapshots differ; every component, project and catalogue identity must match."""
    return (type(before) is dict and type(after) is dict
        and before.get('schema_version') == after.get('schema_version') == 'mas-canonical-assessment-scope/1.0'
        and type(before.get('snapshot_id')) is str and type(after.get('snapshot_id')) is str
        and {key:value for key,value in before.items() if key != 'snapshot_id'}
            == {key:value for key,value in after.items() if key != 'snapshot_id'})


def _ENV_dependencies(value, field):
    """Remove only verified snapshot-derived seals, keeping every scientific operand."""
    value = copy.deepcopy(value)
    sealed = value.pop(field)
    need(digest(value) == sealed, 'ENV_REUSE_ORIGINAL_OPERAND_HASH')
    value.pop('context_sha256', None)
    if field == 'context_sha256':
        value.pop('snapshot_id', None)
    if field == 'object_sha256':
        value['replacement_schedule'] = _ENV_dependencies(value['replacement_schedule'], 'schedule_sha256')
    return value


def _ENV_slot_dependencies(slot, context):
    value = slot['ENV_input']
    need(value['context_sha256'] == context['context_sha256']
        and value['replacement_schedule']['context_sha256'] == context['context_sha256'],
        'ENV_REUSE_EXACT_CONTEXT_BINDING')
    return _ENV_dependencies(value, 'object_sha256')


def _previous_ENV_slots(owner, current, prepared):
    """Only the linked original predecessor; no history traversal or new cache."""
    ref=prepared.get('previous_scientific_input_ref')
    if (type(ref) is not dict or set(ref)!={'preparation_id','scope','input_sha256'}
            or not same_component_scope(ref['scope'],current['scope'])):
        return {}
    namespace = owner.entry.namespace
    try:
        prior = namespace.preparation(ref['preparation_id'], ref['scope'], ref['input_sha256'])
    except namespace.archived_restore_error as error:
        if (error.kind, error.identity) != ('preparation', ref['preparation_id']):
            raise
        return {}
    need(digest(prior)==ref['input_sha256'],'ENV_PREDECESSOR_ORIGINAL_INPUT_HASH')
    if (prior['scope'] != ref['scope'] or not same_component_scope(prior['scope'],prepared['scope'])
            or prior.get('model_run_scope_sha256') != prepared.get('model_run_scope_sha256')
            or _ENV_dependencies(prior['ENV_context'],'context_sha256')
                != _ENV_dependencies(prepared['ENV_context'],'context_sha256')):return {}
    bundle=domain_input(prior,'ENV');sha=digest(bundle)
    identity = 'canonical-domain:ENV:' + sha
    try:
        state = namespace.known_preparation_state(identity, ref['scope'], sha)
    except namespace.archived_restore_error as error:
        if (error.kind, error.identity) != ('preparation', identity):
            raise
        return {}
    if state['state']!='COMPLETED':return {}
    saved=state['sealed_result'];result=saved['result'];facts=result['facts']
    need(digest(result)==saved['result_sha256'] and result['scope']==ref['scope']
        and result['input_sha256']==sha and facts.get('schema_version')=='mas-canonical-domain-result/1.0'
        and facts.get('domain')=='ENV' and facts.get('consumed_input_sha256')==sha,
        'ENV_PREDECESSOR_ORIGINAL_RESULT_BINDING')
    rows={row['slot_id']:(index,row) for index,row in enumerate(facts['slots'])}
    previous={slot['slot_id']:slot for slot in prior['slots']}
    output={}
    for slot in prepared['slots']:
        old=previous.get(slot['slot_id']);found=rows.get(slot['slot_id'])
        if old is None or found is None:continue
        index,row=found
        if row.get('ENV') is None or any(old.get(key)!=slot.get(key) for key in
                ('binding','ENV_reasons','source_evidence','candidate_source_key')):continue
        if (_ENV_slot_dependencies(old, prior['ENV_context'])
                != _ENV_slot_dependencies(slot, prepared['ENV_context'])):continue
        if row.get('ENV_reasons')!=slot.get('ENV_reasons') or _source_evidence(row)!=_source_evidence(slot):continue
        key=slot['slot_id'],slot.get('candidate_source_key')
        output[key]=(copy.deepcopy(row['ENV']),{
            'original_result_ref':{key:saved[key] for key in ('result_id','result_sha256')},
            'json_pointer':'/facts/slots/'+str(index)+'/ENV',
            'scientific_input_ref':copy.deepcopy(ref),'ENV_context_sha256':digest(prepared['ENV_context']),
            'ENV_input_sha256':digest(slot['ENV_input']),'ENV_value_sha256':digest(row['ENV']),
            'source_evidence_sha256':digest(_source_evidence(slot)),'reexecuted':False,
            'source_ENV_context_sha256':digest(prior['ENV_context']),
            'source_ENV_input_sha256':digest(old['ENV_input']),
            'binding_rule_version':'mas-env-cross-snapshot-slot-reuse/1.0'})
    return output


def domain_state(owner, current, domain):
    prepared = parent_input(owner, current)
    with owner.entry.mutex:
        whole = owner.entry.namespace.assessment_operation_state(current)
        if whole["state"] == "COMPLETED":
            return whole
        if whole["state"] != "PREPARED":
            return whole
        bundle = domain_input(prepared, domain)
        sha = digest(bundle)
        return owner.entry.namespace.known_preparation_state("canonical-domain:" + domain + ":" + sha, prepared["scope"], sha)


def execute_domain(owner, current, domain):
    need(domain in ("ENV", "ECO"), "CANONICAL_EXACT_DOMAIN_REQUIRED")
    phase='ENV' if domain == 'ENV' else 'LCC'
    observe=getattr(owner, 'publish_analysis_progress', None)
    progress=getattr(owner,'_analysis_progress',{})
    if observe is not None and progress.get('status')=='Running' and progress.get('instance_id')==current['scope']['component_instance_id']:
        observe(stage='Calculating ENV' if domain == 'ENV' else 'Calculating costs', domain=domain,
                phase=phase,phase_state={'status':'Running'})
    prepared = parent_input(owner, current)
    result=execute_prepared_domain(owner, current, prepared, domain)
    record_domain_progress(owner, current, prepared, domain, result)
    return result


def record_saved_domain_progress(owner, current):
    """Observe independent committed domains, including an unfinished parent."""
    ns = owner.entry.namespace
    frozen = ns.preparation(current['preparation_id'], current['scope'], current['input_sha256'])
    need(frozen['scope'] == current['scope'] and digest(frozen) == current['input_sha256'],
         'MODEL_DOMAIN_PROGRESS_ORIGINAL_INPUT_BINDING')
    whole = ns.assessment_operation_state(current)
    for domain in ('ENV', 'ECO'):
        result = whole
        if whole['state'] != 'COMPLETED':
            sha = digest(domain_input(frozen, domain))
            saved = ns.known_preparation_state('canonical-domain:' + domain + ':' + sha, current['scope'], sha)
            # A committed domain survives a failed or interrupted parent. Only
            # absent work inherits the parent failure, never an invented result.
            if saved['state'] != 'NOT_STARTED' or whole['state'] == 'PREPARED':
                result = saved
        record_domain_progress(owner, current, frozen, domain, result, only_if_unseen=True)


def record_domain_progress(owner, current, prepared, domain, result, *, only_if_unseen=False):
    record = getattr(owner, 'record_analysis_phase', None)
    progress=getattr(owner,'_analysis_progress',{})
    scope=progress.get('scope',{})
    if (record is None or progress.get('instance_id') != current['scope']['component_instance_id']
            or any(key in scope and scope[key]!=current['scope'].get(key) for key in
                ('project_id','assessment_session_id','native_document_unique_id','catalogue_ref'))):
        return
    saved = result.get('sealed_result')
    saved = assessment_domain_results(owner, prepared, saved).get(domain, saved)
    facts = (saved or {}).get('result', {}).get('facts', {})
    objective = facts.get('component_objective')
    if objective is not None:
        available = objective.get('status') == 'available'
    elif domain == 'ENV':
        slots = facts.get('slots') or []
        available = (bool(slots) and {row['slot_id'] for row in slots} == {row['slot_id'] for row in prepared.get('slots',slots)}
            and all((row.get('ENV') or {}).get('cumulative_excluding_D', {}).get('status') == 'available' for row in slots))
    else:
        lcc = facts.get('lifecycle_eco') or {}
        total = lcc.get('cost_summary', {}).get('total', {})
        available = lcc.get('status') == 'available' and total.get('status') == 'calculated' and not total.get('missing_inputs')
    failed = result.get('state') == 'FAILED'
    record('ENV' if domain == 'ENV' else 'LCC', current['scope']['component_instance_id'],
        reused=result.get('state') == 'COMPLETED' and result.get('result_saved_this_call') is not True,
        missing=not failed and (result.get('state') != 'COMPLETED' or not available), failed=failed,
        saved=result.get('state') == 'COMPLETED' and isinstance(saved,dict) and bool(saved.get('result_id')),
        only_if_unseen=only_if_unseen)


@measured('assessment.domain_execution')
def execute_prepared_domain(owner, current, prepared, domain):
    """Same Owner kernel/namespace for an explicitly prepared candidate task."""
    need(domain in ("ENV", "ECO"), "CANONICAL_EXACT_DOMAIN_REQUIRED")
    # Share only this read/validation stage. Its complete exit check finishes
    # before preparation/claim writes; the later seal has a fresh stage.
    with _domain_read_validation(owner):
        owner._permission("analyze_assessment")
        need(digest(prepared) == current["input_sha256"] and prepared["scope"] == current["scope"],
             "CANONICAL_PREPARED_CANDIDATE_INPUT_HASH_OR_SCOPE_CHANGED")
        from .imported_candidate_ranges import domain_validation_input
        validation_input = domain_validation_input(prepared, domain)
        owner._revalidate(validation_input)
    with owner.entry.mutex:
        whole = owner.entry.namespace.assessment_operation_state(current)
        if whole["state"] == "COMPLETED":
            return whole
        if whole["state"] != "PREPARED":
            return whole
        bundle = domain_input(prepared, domain)
        sha, scope = digest(bundle), prepared["scope"]
        prep = "canonical-domain:" + domain + ":" + sha
        namespace = owner.entry.namespace
        runtime = getattr(owner.service.pipeline_authority, '_installed_runtime', None)
        storage = (runtime.eco_parent_write_format(namespace)
                   if domain == 'ECO' and current['preparation_id'].startswith('canonical-assessment-preparation:')
                   and type(runtime) is InstalledRuntimeBinding else None)
        if storage is None:
            namespace.prepare(prep, scope, sha, bundle)
        else:
            namespace.prepare(prep, scope, sha, bundle, storage_format=storage, eco_parent_ref=current)
        job, execute = owner.entry.namespace.claim(prep, "canonical-domain-analyze:" + sha, scope, sha)
        if not execute:
            return owner.entry.namespace.status(job, scope, sha)
        try:
            kernel, _ = owner._helpers()
            evaluated = {}
            previous=_previous_ENV_slots(owner,current,prepared) if domain=='ENV' else {}
            reuse={}
            def calculate(slot):
                if domain == "ECO":
                    raise ValueError("ECO_REQUIRES_COMPONENT_LIFECYCLE_LEDGER")
                key = slot["ENV_input"]["object_sha256"]
                slot_key=slot['slot_id'],slot.get('candidate_source_key')
                prior=previous.get(slot_key)
                if not slot['ENV_reasons'] and prior is not None:
                    evaluated[key],reuse[slot_key]=prior
                if not slot["ENV_reasons"] and key not in evaluated:
                    broker = getattr(owner.service, "shared_broker", None)
                    if broker is None:
                        evaluated[key] = diagnostic_call('assessment.science.ENV', evaluate_shared_object_candidate, bundle["ENV_context"], slot["ENV_input"], kernel=kernel)
                    else:
                        cache_key = (digest(bundle["scope"]), "canonical-env-object", digest({
                            "context":bundle["ENV_context"], "input":slot["ENV_input"],
                            "kernel":getattr(kernel,"_software_pin",None)}))
                        with broker.cache.borrow("result",cache_key) as cached:
                            if cached is not None:
                                evaluated[key] = copy.deepcopy(cached)
                        if key not in evaluated:
                            value = diagnostic_call('assessment.science.ENV', evaluate_shared_object_candidate, bundle["ENV_context"], slot["ENV_input"], kernel=kernel)
                            from .canonical_env_evaluator import canonical
                            broker.cache.put("result",cache_key,copy.deepcopy(value),byte_size=len(canonical(value)))
                            evaluated[key] = value
                return {"slot_id": slot["slot_id"], "ENV": None if slot["ENV_reasons"] else evaluated[key], "ENV_reasons": slot["ENV_reasons"],
                    **({'ENV_reuse_provenance':copy.deepcopy(reuse[slot_key])} if slot_key in reuse else {}),
                    **({"candidate_source_key": slot["candidate_source_key"]} if slot.get("candidate_source_key") else {}),
                    **({"source_evidence": _source_evidence(slot)} if slot.get("source_evidence") else {})}
            evaluated_input = prepared
            if domain == 'ECO' and prepared['project_context'].get('context', {}).get('selected_scaffold_kit_ref') is not None:
                from .building_scaffold import shared_for_prepared
                evaluated_input = {**prepared, 'shared_building_work_packages': shared_for_prepared(owner.service, prepared)}
            lifecycle = diagnostic_call('assessment.science.ECO', evaluate_component, evaluated_input) if domain == "ECO" else None
            if lifecycle:
                from .imported_candidate_ranges import evaluate_candidate_lifecycles
                evaluate_candidate_lifecycles(owner, evaluated_input, lifecycle, evaluate_component)
            slots = lifecycle["slots"] if lifecycle else []
            if lifecycle and prepared.get('project_economic_gap_codes'):
                component = lifecycle['component'];total = component.get('cost_summary', {}).get('total')
                component['reason_codes'] = list(dict.fromkeys(component.get('reason_codes', []) + prepared['project_economic_gap_codes']))
                component.update(status='unknown', value_lexeme=None)
                if total is not None:
                    total['missing_inputs'] = list(dict.fromkeys(total.get('missing_inputs', []) + prepared['project_economic_gap_codes']))
                    total.update(status='unavailable', present_value=None)
            if lifecycle and _evidence_rows(prepared['slots']):
                lifecycle['component']['source_evidence'] = _evidence_rows(prepared['slots'])
            if lifecycle:
                frozen = {row['slot_id']: row for row in prepared['slots']}
                for row in slots:
                    if frozen[row['slot_id']].get('source_evidence'):
                        row['source_evidence'] = _source_evidence(frozen[row['slot_id']])
                        row['ECO']['source_evidence'] = copy.deepcopy(row['source_evidence'])
            for slot in ([] if lifecycle else bundle["slots"]):
                row = calculate(slot)
                if slot.get("candidate_pool"):
                    row["candidate_pool"] = {"pool_ref": slot["candidate_pool"]["pool_ref"],
                        "members": [calculate(item) for item in slot["candidate_pool"]["members"]]}
                slots.append(row)
            with _domain_read_validation(owner):
                owner._revalidate(validation_input)
                authority = owner._permission("analyze_assessment")
            facts = {"schema_version": "mas-canonical-domain-result/1.0", "domain": domain, "scope": scope,
                "consumed_input_sha256": sha, "slots": slots,
                **({"lifecycle_eco": lifecycle["component"]} if lifecycle else {}), "semantic_owner":
                "environmental_performance_screening_agent" if domain == "ENV" else "economic_performance_screening_agent",
                "formal_search_runtime_enabled": False, "LLM_calls": 0}
            if _evidence_rows(slots):
                facts['source_evidence'] = _evidence_rows(slots)
                facts['calculation_scope'] = 'provisional_early_screening'
            facts["component_objective"] = component_objective(facts, domain, [row["slot_id"] for row in prepared["slots"]])
            storage = _result_storage_format(owner, authority, permit_compact=current['preparation_id'].startswith(
                ('canonical-assessment-preparation:', 'canonical-optimization-candidate:')))
            state = _seal_canonical_result(owner, job, scope, sha, facts, storage_format=storage)
            return {**state, "result_saved_this_call": True}
        except BaseException as primary:
            owner.entry.last_failure = primary
            try:
                owner.entry.namespace.terminal(job, scope, sha, "FAILED")
            except BaseException as secondary:
                owner.entry.secondary_failures.append(secondary)
            raise


def assemble_domains(owner, current, execution_path="Path_B"):
    from .environment_reference_ranges import ensure_ranges
    with owner.entry.mutex:
        # These are original read operations over one immutable parent. Finish
        # the union's native check before any recovery, assembly or publication.
        with protected_admission_replay():
            prepared = parent_input(owner, current)
            whole = owner.entry.namespace.assessment_operation_state(current)
            states = None if whole["state"] == "COMPLETED" else {
                domain: domain_state(owner, current, domain) for domain in ("ENV", "ECO")}
        if whole["state"] == "COMPLETED":
            assessment_domain_results(owner, prepared, whole['sealed_result'])
            recover_reference_parent_head(owner,current,whole['sealed_result'])
            owner.current = copy.deepcopy(current)
            if prepared.get("reference_preparation") != "separate_original_task_after_actual_publication":
                ensure_ranges(owner, prepared, whole["sealed_result"])
            owner._publish(prepared, whole["sealed_result"])
            return whole
        need(all(state["state"] == "COMPLETED" for state in states.values()), "CANONICAL_DOMAIN_SAVES_NOT_SETTLED")
        children = {kind:state['sealed_result'] for kind,state in states.items()}
        authority = owner._permission("analyze_assessment")
        storage = _result_storage_format(owner, authority, parent=True,
                                         permit_compact=current['preparation_id'].startswith('canonical-assessment-preparation:'))
        references = storage == REVIEWED_PARENT_STORAGE_FORMAT
        pairs = _domain_slot_pairs(children, prepared if references else None)
        slots = []
        for env, eco in (() if references else pairs):
            row = {**env, **eco}
            if env.get("candidate_pool") and eco.get("candidate_pool"):
                row["candidate_pool"] = {"pool_ref": env["candidate_pool"]["pool_ref"], "members":
                    [{**a, **b} for a,b in zip(env["candidate_pool"]["members"], eco["candidate_pool"]["members"], strict=True)]}
            slots.append(row)
        owner._revalidate(prepared)
        job, execute = owner.entry.namespace.claim(current["preparation_id"], "canonical-assessment-assembly:" + current["input_sha256"],
            current["scope"], current["input_sha256"])
        if not execute:
            return owner.entry.namespace.status(job, current["scope"], current["input_sha256"])
        facts = {"schema_version": "mas-canonical-assessment-result/1.0", "scope": current["scope"],
            "execution_path": execution_path, "agent_calls": 0 if execution_path == "Path_A" else None,
            "domain_result_refs": {domain: {key: state["sealed_result"][key]
                for key in ("result_id", "result_sha256")} for domain,state in states.items()}, "LLM_calls": 0,
            "formal_search_runtime_enabled": False}
        if references:
            facts['slot_ids'] = [slot['slot_id'] for slot in prepared['slots']]
            facts['domain_input_sha256'] = {domain:digest(domain_input(prepared,domain)) for domain in ('ENV','ECO')}
            if any(wrapper['result']['facts'].get('source_evidence') for wrapper in children.values()):
                facts['calculation_scope'] = 'provisional_early_screening'
        else:
            facts['slots'] = slots
            facts['lifecycle_eco'] = copy.deepcopy(children['ECO']['result']['facts']['lifecycle_eco'])
            if evidence := _evidence_rows(slots):
                facts['source_evidence'] = evidence
                facts['calculation_scope'] = 'provisional_early_screening'
        state = _seal_canonical_result(owner, job, current['scope'], current['input_sha256'], facts, storage_format=storage)
        saved = state["sealed_result"]
        head = owner.entry.namespace.assessment_head(owner._session(), compact=True)
        from .canonical_owner import append_assessment_head
        owner.head = append_assessment_head(owner, authority, current,
            {key: saved[key] for key in ("result_id", "result_sha256")}, head)
        owner.current = copy.deepcopy(current)
        if prepared.get("reference_preparation") != "separate_original_task_after_actual_publication":
            ensure_ranges(owner, prepared, saved)
        owner._publish(prepared, saved)
        return state
