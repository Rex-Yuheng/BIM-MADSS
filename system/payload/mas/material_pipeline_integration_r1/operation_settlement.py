"""Interpret existing owning publications for lifecycle release, not eligibility.

Called on the serial Owner. Exact owning readbacks may settle an operation.
An absent or ambiguous domain proof leaves the operation unknown.
"""
import hashlib
import json
import sqlite3


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')


def _hash(value):
    return type(value) is str and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def library_upload_response_unconfirmed(response, http_status):
    return (response is None or (type(response) is dict and (
        response.get('status') in ('pending', 'unknown') or
        (http_status == 503 and response.get('schema_version') == 'mas-current-design-eco-owner-return/0.1-source'
         and response.get('status') == 'unavailable'))))


def original_library_upload(service, operation, command):
    """Read the existing pool receipt for an exact installation-wide command."""
    from .user_data_packages_r1 import LIBRARY_UPLOAD, LIBRARY_RECOVER, disposition
    schema = command.get('schema_version')
    if (operation, schema) not in (('pipeline_import_data_package', LIBRARY_UPLOAD),
                                  ('pipeline_recover_data_package', LIBRARY_RECOVER)):
        return None
    request = command.get('request_id')
    if not request:
        return None
    pipeline = getattr(service, 'pipeline_publication_service', service)
    pool = vars(pipeline).get('_shared_evidence_pool')
    if pool is None:
        return None
    try:
        pool.replay('recover_shared_evidence_import')
        original = pool.broker.writer_call(pool.writer.recover_library_import_metadata, request)
        if original is None:
            return None
        metadata, receipt = original['command'], original['receipt']
        package = receipt['package_identity']
        command_sha = original['original_request_sha256']
        if (metadata['schema_version'] != LIBRARY_UPLOAD or metadata['request_id'] != request
                or original['owner_scope'] is not None or receipt['pool_id'] != pool.writer.pool_id
                or receipt['status'] != 'imported_source_transport_not_use_admitted'
                or receipt['original_request_sha256'] != command_sha or not _hash(command_sha)
                or not _hash(receipt['archive_sha256']) or type(receipt['record_refs']) is not list
                or not all(type(package.get(key)) is str and package[key]
                    for key in ('producer_domain', 'package_id', 'package_version'))):
            return None
        if schema == LIBRARY_UPLOAD and (command_sha != hashlib.sha256(canonical(command)).hexdigest()
                or metadata != {key: value for key, value in command.items() if key != 'package_base64'}):
            return None
        if schema == LIBRARY_RECOVER and set(command) != {'schema_version', 'request_id'}:
            return None
        expected = disposition(metadata, status='registered', format_status='valid', package=package,
                               recovery_available=True, no_operation=False)
        expected.update(shared_import=receipt, shared_import_status='committed', project_binding_status='not_bound',
                        owning_store='original_shared_pool', original_command_sha256=command_sha)
        return expected
    except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError, sqlite3.Error):
        return None


def _model_reference_context(controller, command):
    """Use the requested instance's owning model projection, never global selection."""
    try:
        publication = json.loads(controller.publication)
        model = publication.get('accepted_model_ref')
        if model is None:return None
        scope = model.get('scope');live = publication.get('current_model') or {}
        current = {key:command[key] for key in ('preparation_id','input_sha256','scope')}
        target = current['scope'];uid = target.get('component_instance_id')
        if (publication.get('schema_version') != 'mas-assessment-view/1.0' or type(scope) is not dict
                or live.get('status') != 'accepted' or live.get('ref') != model or live.get('scope') != scope
                or any(publication.get(key) != scope.get(key) for key in
                    ('project_id','assessment_session_id','snapshot_id','native_document_unique_id'))
                or any(target.get(key) != scope.get(key) for key in
                    ('project_id','assessment_session_id','catalogue_ref','native_document_unique_id'))):return False
        rows = [row for row in publication.get('component_instances',[]) if row.get('instance_id') == uid]
        if len(rows) != 1:return False
        item = rows[0];context = item.get('context_binding') or {};native = item.get('identity_binding') or {}
        binding = item.get('model_binding') or {};action = (item.get('actions') or {}).get('refresh_gwp_reference') or {}
        metric = ((item.get('metrics') or {}).get('ENV') or {}).get('range') or {}
        actual = item.get('saved_result');reference = metric.get('reference_result_ref')
        if (item.get('preparation_ref') != current or item.get('component_id') != target.get('component_category')
                or context.get('snapshot_id') != scope.get('snapshot_id')
                or context.get('assessment_session_id') != scope.get('assessment_session_id')
                or native.get('document_id') != scope.get('native_document_unique_id') or native.get('element_unique_id') != uid
                or binding.get('accepted_model_ref') != model or binding.get('snapshot_id') != scope.get('snapshot_id')
                or action.get('enabled') is not True or action.get('method') != 'POST'
                or action.get('endpoint') != '/api/assessment/analyze' or action.get('body') != command
                or type(actual) is not dict or not _hash(actual.get('result_sha256'))
                or type(reference) is not dict or not _hash(reference.get('result_sha256'))
                or metric.get('reference_method') != command.get('reference_method')):return False
        expected = {'schema_version':'mas-canonical-assessment-analyze/1.0', **current, 'path_id':command['path_id'],
            'reference_method':metric['reference_method'], 'request_id':'canonical-gwp-reference:'+command['path_id']+':'+
                metric['reference_method']+':'+current['input_sha256']}
        return {'current':current, 'actual_result_ref':actual, 'reference_result_ref':reference,
                'reference_method':metric['reference_method'], 'accepted_model_ref':model, 'expected_command':expected}
    except (ValueError,KeyError,TypeError,AttributeError):return False


def _adopted_reference_model(controller, context, source_model):
    """Read the original model-head adoption; never reinterpret a source snapshot."""
    try:
        current = context['current']
        uid = current['scope']['component_instance_id']
        head = controller.entry.namespace.model_head(controller._session())
        value = (head or {}).get('value', {})
        adoption = value.get('component_adoptions', {}).get(uid) or {}
        return (value.get('accepted_model_ref') == context['accepted_model_ref']
            and value.get('component_inputs', {}).get(uid) == current
            and value.get('reference_results', {}).get(uid) == {
                'current': current, 'result_ref': context['reference_result_ref']}
            and adoption.get('schema_version') == 'mas-model-scientific-input-adoption/1.0'
            and adoption.get('instance_id') == uid
            and adoption.get('accepted_model_ref') == context['accepted_model_ref']
            and adoption.get('source_accepted_model_ref') == source_model
            and adoption.get('scientific_input_ref') == current
            and adoption.get('scientific_execution_performed') is False)
    except (KeyError, TypeError, AttributeError, ValueError):
        return False


def optimization_start_refused(command, response, http_status):
    return (type(command) is dict and command.get('action') == 'start'
            and http_status == 422 and type(response) is dict
            and response.get('schema_version') == 'mas-material-pipeline-status/1.0'
            and response.get('status') == 'unavailable'
            and type(response.get('reason')) is str and bool(response['reason'])
            and response.get('search_operation_created') is False
            and type(response.get('formal_solver_runs')) is int and response['formal_solver_runs'] == 0
            and not {'run_id', 'original_disposition_error'}.intersection(response))


MODEL_RELEASE_PROOF = 'mas-canonical-model-analysis-release-proof/1.0'


def _unknown_model_response(command, value):
    return (command.get('schema_version') == 'mas-canonical-model-analyze/1.0' and command.get('path_id') == 'Path_B'
            and type(value) is dict and value.get('schema_version') == 'mas-canonical-model-analysis-result/1.0'
            and value.get('state') == 'COMPLETED' and value.get('analysis_status') == 'OUTCOME_UNKNOWN'
            and value.get('operation_outcome') == 'unknown' and value.get('original_store_persisted') is True
            and type(value.get('unsettled_workflow_refs')) is list and bool(value['unsettled_workflow_refs']))


def read_model_release_proof(service, command, value, raw, origin):
    """Read only the retained current model intent and its exact unresolved child runs."""
    if not _unknown_model_response(command, value):
        return None
    from unified_assessment_r1.model_acceptance import _analysis_response, _analyze_identity, _intent
    from unified_assessment_r1.path_b import read_original_workflow_terminal
    try:
        if (type(raw) is not bytes or canonical(json.loads(raw)) != canonical(value) or type(origin) is not dict
                or set(origin) != {'owner_pid', 'transport_instance_id'}
                or type(origin['owner_pid']) is not int or origin['owner_pid'] <= 0
                or type(origin['transport_instance_id']) is not str or not origin['transport_instance_id']):
            return None
        service._serial()
        _analyze_identity(command)
        owner = service.canonical_assessment
        owner._permission('read_assessment')
        ns = owner.entry.namespace
        model = command['accepted_model_ref']
        scope = model['scope']
        intent = _intent(command)
        sha = hashlib.sha256(canonical(intent)).hexdigest()
        ref = {'preparation_id': 'model-analysis-intent:' + sha, 'scope': scope, 'input_sha256': sha}
        with owner.entry.mutex:
            head = (ns.model_head(owner._session()) or {}).get('value') or {}
            if head.get('accepted_model_ref') != model or head.get('analysis_intent_ref') != ref:
                return None
            state = ns.resolve_start(ref['preparation_id'], command['request_id'], scope, sha)
            saved = state['sealed_result']['result']
            if (saved.get('accepted_model_ref') != model or saved.get('input_context_sha256') != command['input_context_sha256']
                    or saved.get('input_sha256') != sha or saved.get('scope') != scope or saved.get('sealed') is not True):
                return None
            if canonical(_analysis_response(owner, command, state)) != raw:
                return None
            outcomes = [row for row in saved['workflow_outcomes'] if row.get('operation_outcome') == 'unknown']
            if len(outcomes) != len(value['unsettled_workflow_refs']):
                return None
            observed = []
            from unified_assessment_r1.assessment_command import component_request_identity, generation_fields
            for retained in value['unsettled_workflow_refs']:
                uid = retained['instance_id']
                current = retained['scientific_input_ref']
                if (head.get('component_inputs', {}).get(uid) != current or current['scope']['component_instance_id'] != uid
                        or retained['request_id'] != component_request_identity({'path_id':'Path_B','input_sha256':current['input_sha256'],**generation_fields(command)})
                        or any(row['instance_id'] == uid for row in observed)):
                    return None
                matched = [row for row in outcomes if row.get('instance_id') == uid]
                if len(matched) != 1:
                    return None
                terminal = read_original_workflow_terminal(owner, retained, matched[0])
                if terminal is None:
                    return None
                observed.append(terminal)
        return {**value, 'release_only_reconciliation': {'schema_version': MODEL_RELEASE_PROOF,
            'recovery_origin': origin, 'original_command_sha256': hashlib.sha256(canonical(command)).hexdigest(),
            'original_response_sha256': hashlib.sha256(raw).hexdigest(), 'read_only_reconciliation': True,
            'old_request_replayed': False, 'release_only': True, 'settled_workflows': observed}}
    except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError, sqlite3.Error):
        return None


def model_release_proof_matches(command, raw, original, origin, proof):
    if (not _unknown_model_response(command, original) or type(proof) is not dict
            or type(raw) is not bytes or type(origin) is not dict
            or set(origin) != {'owner_pid', 'transport_instance_id'}
            or type(origin['owner_pid']) is not int or origin['owner_pid'] <= 0
            or type(origin['transport_instance_id']) is not str or not origin['transport_instance_id']):
        return False
    release = proof.get('release_only_reconciliation')
    if type(release) is not dict:
        return False
    observed, retained = release.get('settled_workflows'), original['unsettled_workflow_refs']
    try:
        body = {key: item for key, item in proof.items() if key != 'release_only_reconciliation'}
        expected = {'schema_version': MODEL_RELEASE_PROOF, 'recovery_origin': origin,
            'original_command_sha256': hashlib.sha256(canonical(command)).hexdigest(),
            'original_response_sha256': hashlib.sha256(raw).hexdigest(), 'read_only_reconciliation': True,
            'old_request_replayed': False, 'release_only': True, 'settled_workflows': observed}
        return (canonical(body) == canonical(original) == canonical(json.loads(raw))
                and canonical(release) == canonical(expected)
                and type(observed) is list and len(observed) == len(retained)
                and all(_workflow_disposition_matches(row, ref) for row, ref in zip(observed, retained))
                and len({row['instance_id'] for row in observed}) == len(observed)
                and len({row['run_id'] for row in observed}) == len(observed))
    except (KeyError, TypeError, ValueError):
        return False


def _workflow_disposition_matches(row, retained):
    terminal = ('COMPLETED', 'FAILED', 'INTERRUPTED')
    known = (*terminal, 'NOT_STARTED', 'PREPARED')
    if (type(row) is not dict or set(row) != {'instance_id', 'run_id', 'revision', 'operations', 'domain_states', 'assessment_state'}
            or type(retained) is not dict or type(row['instance_id']) is not str or not row['instance_id']
            or row['instance_id'] != retained.get('instance_id') or row['run_id'] != retained.get('run_id')
            or type(row['run_id']) is not str or not row['run_id'].startswith('mas-agent-run:sha256:')
            or not _hash(row['run_id'].removeprefix('mas-agent-run:sha256:'))
            or type(row['revision']) is not int or row['revision'] < 0
            or row['assessment_state'] not in known or type(row['domain_states']) is not dict
            or set(row['domain_states']) != {'ENV', 'ECO'} or any(state not in known for state in row['domain_states'].values())
            or type(row['operations']) is not list):
        return False
    domain_by_role = {'environmental_assessment': 'ENV', 'economic_assessment': 'ECO'}
    roles, operations, jobs = set(), set(), set()
    for op in row['operations']:
        if type(op) is not dict or set(op) != {'role_id', 'operation_id', 'job_id', 'state'}:
            return False
        role, operation, job = op['role_id'], op['operation_id'], op['job_id']
        if (type(role) is not str or role not in domain_by_role or role in roles
                or type(operation) is not str or not operation.startswith('mas-agent-tool:sha256:')
                or not _hash(operation.removeprefix('mas-agent-tool:sha256:')) or operation in operations
                or type(job) is not str or not job.startswith('REVIEWED_JOB_')
                or not _hash(job.removeprefix('REVIEWED_JOB_')) or job in jobs
                or op['state'] not in terminal or op['state'] != row['domain_states'][domain_by_role[role]]):
            return False
        roles.add(role)
        operations.add(operation)
        jobs.add(job)
    return True


def settled(service, operation, command, response, *, http_status=None):
    if operation == 'unified_assessment_report_read':
        return True
    if operation == 'unified_assessment_report':
        from unified_assessment_r1.agents.report_task import read_completed, unstarted_refusal
        try:
            owner = getattr(service, 'canonical_assessment', None)
            if owner is not None and type(response) is dict and response.get('schema_version') == 'mas-agent-report-not-started/1.0':
                return http_status == 422 and response == unstarted_refusal(owner, command, response.get('reason'))
            saved = read_completed(owner, command) if owner is not None else None
            return saved is not None and (response is None or response == saved)
        except (ValueError, KeyError, TypeError, OSError, RuntimeError, sqlite3.Error):
            return False
    if operation == 'unified_assessment_saved_reference_publication':
        from unified_assessment_r1.reference_publication_recovery import CONTROL, control_parts
        try:control_parts(command)
        except (ValueError,TypeError,KeyError):return False
        # This subordinate observation returned; the original business operation
        # remains retained unless its exact separate publication proof settles it.
        return (type(response) is dict and response.get('schema_version')==CONTROL
            and response.get('status')=='observed' and response.get('original_operation_retained') is True)
    # These exact handlers only inspect authority/pool/held Host publications.
    # Their completed failures cannot leave an original Store write in flight.
    if operation in ('pipeline_canonical_bindings_read', 'unified_assessment_host_binding'):
        return True
    if operation == 'demo_context_save' and type(command) in (bytes, str):
        command = json.loads(command)
    if type(command) is not dict:
        if operation != 'capture':
            return False
        owner = getattr(service, '_wall_owner', None)
        return any(state.capture_raw == command for state in getattr(owner, '_walls', {}).values())
    value = response if type(response) is dict else {}
    request = command.get('request_id')
    if operation == 'external_wall_example_command':
        # A command's committed acceptance is distinct from completion of its
        # search. Read the original journal; never infer either from HTTP alone.
        from unified_assessment_r1.external_wall_example import ExternalWallExample, CONTROL_REFUSAL, CONTROL_REFUSAL_REASONS
        from unified_assessment_r1.component_optimization import parse_selected_command
        from .journal import OriginalStoreOptimizationJournal, digest
        from mas_installed_product.backend.reviewed_material_store import ArchivedOriginalRestoreRequired
        journal = None
        try:
            parse_selected_command(command)
            pipeline = getattr(service, 'pipeline_publication_service', service)
            controller = vars(pipeline).get('external_wall_example')
            if type(controller) is not ExternalWallExample:
                return False
            journal = controller.journal
            if (type(journal) is not OriginalStoreOptimizationJournal
                    or journal.entry is not controller.port.owner.entry
                    or journal.authority is not pipeline.pipeline_authority):
                return False
            saved = (journal.read_created_request(request) if command['action'] == 'start'
                     else journal.read(command['run_id']))
            if optimization_start_refused(command, value, http_status):
                return saved is None
            if saved is None:
                return False
            state = saved['checkpoint']
            if (state.get('execution_scope')!=command['execution_scope'] or
                    state['input_bundle'].get('component_category')!=command['component_category']):
                return False
            if command['action'] == 'start':
                return state['input_bundle'].get('component_command' if command['execution_scope']=='component' else 'example_command') == command
            if command['action'] in ('resume','recover') and value.get('schema_version')==CONTROL_REFUSAL:
                reason=value.get('reason')
                revision=value.get('checkpoint_revision')
                checkpoint_sha=value.get('checkpoint_record_sha256')
                if not (http_status==422 and reason in CONTROL_REFUSAL_REASONS
                        and type(revision) is int and 0<=revision<=saved['revision'] and _hash(checkpoint_sha)
                        and value=={'schema_version':CONTROL_REFUSAL,
                    'status':'refused','reason':reason,'request_id':request,
                    'run_id':command['run_id'],'original_command_sha256':digest(command),
                    'checkpoint_revision':revision,'checkpoint_record_sha256':checkpoint_sha,'control_operation_recorded':False}
                        and request not in state.get('control_requests', {})):
                    return False
                if revision==saved['revision']:
                    return checkpoint_sha==saved['checkpoint_record_sha256']
                return journal.read_checkpoint_identity(command['run_id'],revision)==checkpoint_sha
            return state.get('control_requests', {}).get(request) == {
                'action': command['action'], 'parameters_sha256': digest(None)}
        except ArchivedOriginalRestoreRequired as error:
            action = command['action']
            return (journal is not None and http_status == 410
                    and (error.kind,error.identity,error.scope) ==
                        (('optimization_create',request,journal._scope) if action == 'start'
                         else ('optimization_run',command['run_id'],journal._scope))
                    and value.get('status') == 'archived_restore_required'
                    and value.get('reason') == str(error) and value.get('archive_ref') == error.archive_ref
                    and value.get('identity') == error.identity and value.get('identity_kind') == error.kind
                    and value.get('archive_scope') == error.scope and value.get('original_command_sha256') == digest(command)
                    and value.get('retry_authorized') is False and value.get('read_starts_calculation') is False)
        except (ValueError, KeyError, TypeError, AttributeError):
            return False
    if operation == 'pipeline_library_manage':
        if command.get('schema_version')=='mas-shared-library-command/1.1' and command.get('action')!='adopt_record_versions':return False
        controller = getattr(service,'user_data_packages',None)
        row = getattr(controller,'publications',{}).get(request)
        if (type(row) is not dict or value != row or value.get('schema_version') != 'mas-shared-library-operation/1.0'
                or command.get('schema_version') not in ('mas-shared-library-command/1.0','mas-shared-library-command/1.1',
                    'mas-shared-library-command/1.2','mas-shared-library-command/1.3')
                or any(value.get(k) != command.get(k) for k in ('request_id','project_id','assessment_session_id','action','release_ref'))
                or value.get('original_command_sha256') != hashlib.sha256(canonical(command)).hexdigest()
                or value.get('operation_outcome') != 'settled'):
            return False
        if value.get('status') == 'rejected':
            return value.get('no_operation') is True
        if value.get('status') != 'completed':
            return False
        binding = value.get('project_library_binding_ref') or {}
        ref = value.get('original_operation_ref') or {}
        if command['schema_version'] in ('mas-shared-library-command/1.2','mas-shared-library-command/1.3'):
            if command['action'] == 'inspect':
                return value.get('no_operation') is True and type(value.get('result', {}).get('record_refs')) is list
            exact = value.get('result', {}).get('pool_operation_ref') or {}
            return (command['action'] in ('retire', 'restore', 'set_display_name')
                and ref.get('owning_store') == 'original_shared_pool' and bool(ref.get('pool_id'))
                and ref.get('request_id') == 'library-'+request and ref.get('command_sha256') == value['original_command_sha256']
                and {key:item for key,item in ref.items() if key != 'owning_store'} == exact)
        if (binding.get('schema_version') != 'mas-project-library-binding-ref/1.0'
                or binding.get('project_id') != command.get('project_id') or not _hash(binding.get('selection_sha256'))
                or type(binding.get('source_record_refs')) is not list
                or ref.get('command_sha256') != value['original_command_sha256']):
            return False
        if command['action'] in ('use_existing','remove_from_project','adopt_record_versions'):
            if command['action']=='adopt_record_versions':
                adoption=value.get('result',{}).get('record_version_adoption') or {}
                record=value.get('result',{}).get('adoption_record_ref') or {}
                if (command.get('schema_version')!='mas-shared-library-command/1.1'
                        or adoption.get('schema_version')!='mas-material-record-version-adoption/1.0'
                        or adoption.get('native_document_unique_id')!=command.get('native_document_unique_id')
                        or adoption.get('native_preimage_sha256')!=command.get('native_preimage_sha256')
                        or record.get('record_id')!='material-record-adoption:'+value['original_command_sha256']
                        or record.get('sha256')!=hashlib.sha256(canonical(adoption)).hexdigest()):return False
            entry = getattr(service,'package_source_entry',None)
            from material_pipeline_integration_r1.project_library_lifecycle_r1 import public_view
            scope=ref.get('scope') or {}
            current_scope=entry.project['scope'] if entry is not None else {}
            current_session=command.get('assessment_session_id')==current_scope.get('assessment_session_id')
            return (entry is not None and ref.get('owning_store') == 'original_project_store'
                and command.get('project_id')==entry.project['project_id']==scope.get('project_id')
                and scope.get('assessment_session_id')==command.get('assessment_session_id')
                and scope==public_view(scope) and _hash(ref.get('scope_sha256'))
                and (not current_session or (scope==public_view(current_scope)
                    and ref['scope_sha256']==hashlib.sha256(canonical(current_scope)).hexdigest()))
                and ref.get('operation') == 'material_pipeline_project_library_operation' and ref.get('key') == request)
        if command['action'] in ('clear_cache','retire','restore'):
            exact = value.get('result',{}).get('pool_operation_ref') or {}
            return (ref.get('owning_store') == 'original_shared_pool' and bool(ref.get('pool_id'))
                and ref.get('request_id') == 'library-'+request
                and {key:item for key,item in ref.items() if key != 'owning_store'} == exact
                and binding == command.get('expected_project_library_binding_ref'))
        return False
    if operation == 'canonical_optimization_assess_batch':
        if http_status == 503:
            from unified_assessment_r1.legacy_optimization_batch_settlement import settled_original_response
            if settled_original_response(service, command, value, http_status=http_status):
                return True
        ref = value.get('original_result_ref') or {}
        from discrete_optimization_r1.contracts import (INITIAL_INPUT_SCHEMA, exact_batch_failure,
            initial_objective_definition_ref, uses_fixed_recipe_cost)
        if http_status == 503 and exact_batch_failure(command,value):
            pipeline = getattr(service,'pipeline_publication_service',service)
            port = vars(pipeline).get('canonical_optimization_batch')
            if port is None:
                return False
            from discrete_optimization_r1.contracts import OptimizationInputBundle
            try:
                outcome = port.read_completed(batch_id=request,input_bundle=OptimizationInputBundle(command['input_bundle']),
                    candidates=command['candidates'])
            except (ValueError, TypeError, KeyError, RuntimeError, OSError, sqlite3.Error):
                return False
            return ((outcome.get('status') == 'completed' and value['owner_disposition'] == 'unknown') or
                (outcome.get('reason_code') == value['reason'] and outcome.get('original_terminal_ref') is not None and
                    ((outcome.get('status') == 'refused_before_claim' and value['owner_disposition'] == 'not_claimed') or
                     (outcome.get('status') in ('terminal_no_result','terminal_partial') and value['owner_disposition'] == 'unknown'))))
        bundle = command.get('input_bundle') or {}
        initial = bundle.get('schema_version') == INITIAL_INPUT_SCHEMA
        schema = 'mas-canonical-optimization-batch-result/1.1' if initial else 'mas-canonical-optimization-batch-result/1.0'
        if initial:
            definition_ref = bundle.get('objective_definition_ref')
            if (value.get('objective_definition_ref') != definition_ref or
                    (definition_ref != initial_objective_definition_ref() and not uses_fixed_recipe_cost(bundle))):
                return False
        return (value.get('schema_version') == schema
                and value.get('batch_id') == request and request is not None
                and value.get('original_store_persisted') is True
                and value.get('original_command_sha256') == hashlib.sha256(canonical(command)).hexdigest()
                and value.get('input_sha256') == hashlib.sha256(canonical(command.get('input_bundle'))).hexdigest()
                and value.get('candidate_keys') == [row['candidate_key'] for row in command.get('candidates', [])]
                and bool(ref.get('result_id')) and _hash(ref.get('result_sha256')))
    if operation in ('unified_assessment_capture', 'unified_assessment_analyze'):
        if operation == 'unified_assessment_capture' and command.get('schema_version') == 'mas-project-assessment-scenario-selection/1.0':
            if (value == getattr(service, 'project_scenario_publication', None)
                    and value.get('schema_version') == 'mas-project-assessment-scenario-adoption-result/1.0'
                    and value.get('request_id') == request and value.get('original_command_sha256') == hashlib.sha256(canonical(command)).hexdigest()
                    and value.get('scope') == {key:command.get(key) for key in ('project_id','assessment_session_id')}
                    and value.get('status') == 'not_saved' and value.get('operation_outcome') == 'settled'
                    and value.get('original_store_persisted') is False
                    and value.get('no_operation') == {'phase':'before_original_prepare','Store_written':False,'original_request_known':False}):
                return True
            ref = value.get('adoption_ref') or {}
            return (value == getattr(service, 'project_scenario_publication', None)
                and value.get('schema_version') == 'mas-project-assessment-scenario-adoption-result/1.0'
                and value.get('request_id') == request and value.get('operation_outcome') == 'settled'
                and value.get('original_store_persisted') is True
                and value.get('original_command_sha256') == hashlib.sha256(canonical(command)).hexdigest()
                and value.get('scope') == ref.get('scope') == {key:command.get(key) for key in ('project_id','assessment_session_id')}
                and bool(ref.get('preparation_id')) and _hash(ref.get('input_sha256')))
        controller = getattr(service, 'canonical_assessment', None)
        if operation == 'unified_assessment_capture' and command.get('schema_version') == 'mas-canonical-building-facade-native-capture/1.0':
            ref = value.get('native_bim_ref') or {}
            quantity = value.get('building_quantity_ref')
            intent = {key: command.get(key) for key in ('assessment_scope', 'observation', 'scope_confirmation')}
            return (value == getattr(controller, 'building_facade_publication', None)
                    and value.get('schema_version') == 'mas-canonical-building-facade-capture-result/1.0'
                    and request == 'canonical-building-facade-capture-' + hashlib.sha256(canonical(intent)).hexdigest()
                    and value.get('request_id') == request and value.get('original_store_persisted') is True
                    and value.get('original_command_sha256') == hashlib.sha256(canonical(command)).hexdigest()
                    and ref.get('scope') == command.get('assessment_scope') == value.get('scope')
                    and bool(ref.get('preparation_id')) and _hash(ref.get('input_sha256'))
                    and ((value.get('status') == 'WAITING' and quantity is None)
                         or (value.get('status') == 'PREPARED' and type(quantity) is dict
                             and quantity.get('scope') == ref['scope'] and bool(quantity.get('preparation_id'))
                             and _hash(quantity.get('input_sha256')))))
        if value.get('schema_version') == 'mas-canonical-model-capture-result/1.0' and operation == 'unified_assessment_capture':
            from unified_assessment_r1.model_acceptance import accepted_model_value, _component_object
            from unified_assessment_r1.canonical_preparation import capture_scope
            if controller is None:
                return False
            ref = value.get('accepted_model_ref') or {}
            if command.get('schema_version') in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1'):
                scope = {**command['assessment_scope'], 'snapshot_id':command['snapshot_identity']['snapshot_id']}
                objects = command['observation']['objects']
            elif command.get('schema_version') == 'mas-canonical-component-native-capture/1.0':
                scope = capture_scope(command,service.pipeline_authority.policy['canonical_assessment_scope'],controller.catalogue,require_bindings=False)
                objects = [_component_object(command)]
            else:
                return False
            model = accepted_model_value(command,scope,objects)
            sha = hashlib.sha256(canonical(model)).hexdigest()
            return (value.get('status') == 'MODEL_ACCEPTED' and value.get('request_id') == request
                and value.get('original_store_persisted') is True and value.get('candidate_preparation_called') is False
                and value.get('original_command_sha256') == model['original_native_command_sha256']
                and value.get('scope') == scope == ref.get('scope') and ref.get('input_sha256') == sha
                and ref.get('preparation_id') == 'accepted-model-snapshot:'+sha and _hash(value.get('model_head_sha256'))
                and all(scope.get(k) == v for k,v in controller._session().items()))
        if command.get('schema_version') == 'mas-canonical-model-analyze/1.0' and operation == 'unified_assessment_analyze':
            from unified_assessment_r1.model_acceptance import (_analysis_response, _analyze_identity, _intent,
                model_operation_observation_proof, no_start_proof, original_model_analysis_state)
            if value.get('operation_outcome') == 'unknown' or value.get('unsettled_workflow_refs'):
                return False
            if no_start_proof(command,value) or model_operation_observation_proof(command,value):
                return controller is not None and command['accepted_model_ref']['scope']['project_id']==controller.entry.project['project_id']
            if value.get('original_result_payload_included') is False:
                if controller is None or 'original_result' in value:
                    return False
                try:
                    _analyze_identity(command)
                    model_scope = command['accepted_model_ref']['scope']
                    if (value.get('state') != 'COMPLETED' or value.get('original_store_persisted') is not True
                            or not all(model_scope.get(key) == item for key,item in controller._session().items())):
                        return False
                    state = original_model_analysis_state(controller, command)
                    expected = _analysis_response(controller, command, state)
                    # A retained 503 response can carry separate readback provenance.
                    evidence = {'recovery_origin','read_only_reconciliation','original_transport_http_status',
                                'original_transport_response_sha256','old_request_replayed'}
                    supplied = evidence.intersection(value)
                    if supplied:
                        origin = value.get('recovery_origin')
                        if (supplied != evidence or value['read_only_reconciliation'] is not True
                                or value['old_request_replayed'] is not False or value['original_transport_http_status'] != 503
                                or not _hash(value['original_transport_response_sha256']) or type(origin) is not dict
                                or set(origin) != {'owner_pid','transport_instance_id'} or type(origin['owner_pid']) is not int
                                or origin['owner_pid'] <= 0 or not isinstance(origin['transport_instance_id'], str)
                                or not origin['transport_instance_id']):
                            return False
                    body = {key:item for key,item in value.items() if key not in supplied}
                    return (state['state'] == 'COMPLETED' and expected.get('original_result_payload_included') is False
                            and not expected.get('unsettled_workflow_refs') and canonical(body) == canonical(expected))
                except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError, sqlite3.Error):
                    return False
            ref = value.get('original_result_ref') or {}
            result = value.get('original_result') or {}
            model = command.get('accepted_model_ref') or {}
            return (controller is not None and value.get('schema_version') == 'mas-canonical-model-analysis-result/1.0'
                and value.get('state') == 'COMPLETED' and value.get('original_store_persisted') is True
                and value.get('request_id') == request and value.get('accepted_model_ref') == model
                and value.get('original_command_sha256') == hashlib.sha256(canonical(command)).hexdigest()
                and value.get('input_context_sha256') == command.get('input_context_sha256')
                and result.get('sealed') is True and result.get('accepted_model_ref') == model
                and not result.get('unsettled_workflow_refs')
                and result.get('scope') == model.get('scope') and result.get('input_sha256') == hashlib.sha256(canonical(_intent(command))).hexdigest()
                and result.get('result_id') == ref.get('result_id') and _hash(ref.get('result_sha256'))
                and hashlib.sha256(canonical(result)).hexdigest() == ref['result_sha256']
                and all(model.get('scope',{}).get(k) == v for k,v in controller._session().items()))
        model_reference = (_model_reference_context(controller, command) if operation == 'unified_assessment_analyze'
            and 'reference_method' in command and 'reference_dependency_sha256' in command else None)
        if model_reference is False:return False
        if model_reference is not None:
            current = model_reference['current'];actual_result_ref = model_reference['actual_result_ref']
        else:
            current = getattr(controller, 'current', None)
            head = getattr(controller, 'head', None)
            if (type(current) is not dict or type(current.get('scope')) is not dict
                    or type(head) is not dict or type(head.get('value')) is not dict
                    or head.get('value', {}).get('current') != current):
                return False
            actual_result_ref = head['value'].get('result_ref')
        if operation == 'unified_assessment_capture':
            identity = command.get('snapshot_identity')
            observation = identity.get('semantic_observation_sha256') if type(identity) is dict else None
            return (command.get('schema_version') == 'mas-canonical-component-native-capture/1.0'
                    and _hash(observation) and request == 'canonical-capture-' + observation
                    and value.get('schema_version') == 'mas-canonical-assessment-capture-result/1.0'
                    and value.get('status') == 'PREPARED' and value.get('original_store_persisted') is True
                    and {key: value.get(key) for key in ('preparation_id', 'input_sha256', 'scope')} == current
                    and current['scope'].get('snapshot_id') == 'canonical-component-observation-sha256:' + observation)
        reference = 'reference_method' in command
        reference_settled = True
        from unified_assessment_r1.assessment_command import component_request_identity
        expected_request = component_request_identity(command) if not reference else None
        if reference:
            expected = (model_reference['expected_command'] if model_reference is not None else
                controller.command(command.get('path_id'), reference_only=True))
            legacy = command.get('reference_method') == 'gwp-environment-uuid-at-model-layer-thickness/1.0'
            historical = command.get('reference_method') in ('gwp-environment-uuid-at-model-layer-thickness/1.0','gwp-environment-uuid-at-model-layer-thickness/1.1','gwp-environment-uuid-at-model-layer-thickness/1.2','gwp-environment-uuid-at-model-layer-thickness/1.3','gwp-environment-uuid-at-model-layer-thickness/1.4')
            if historical:
                expected.update(reference_method=command['reference_method'], request_id='canonical-gwp-reference:' +
                    str(command.get('path_id')) + ':' + command['reference_method'] + ':' + current['input_sha256'])
            bound = 'reference_dependency_sha256' in command
            if bound:
                if not _hash(command['reference_dependency_sha256']):return False
                expected.update(reference_dependency_sha256=command['reference_dependency_sha256'],
                    request_id=expected['request_id']+':'+command['reference_dependency_sha256'])
            elif not historical or command.get('reference_method') == 'gwp-environment-uuid-at-model-layer-thickness/1.4':return False
            if command != expected:
                return False
            expected_request = command['request_id']
            publication = ({'gwp_reference_result':model_reference['reference_result_ref'],
                'gwp_reference_method':model_reference['reference_method']} if model_reference is not None else
                json.loads(controller.publication))
            reference_state = value.get('gwp_reference_state') or {}
            reference_saved = reference_state.get('sealed_result') or {}
            reference_result = reference_saved.get('result') or {}
            reference_settled = (reference_state.get('state') == 'COMPLETED'
                and reference_result.get('sealed') is True and reference_result.get('scope') == current['scope']
                and _hash(reference_saved.get('result_sha256'))
                and hashlib.sha256(canonical(reference_result)).hexdigest() == reference_saved['result_sha256']
                and reference_result.get('facts',{}).get('schema_version') == command['reference_method']
                and ((legacy and publication.get('saved_result') == actual_result_ref) or
                     (publication.get('gwp_reference_result') == {key: reference_saved.get(key) for key in ('result_id','result_sha256')}
                      and publication.get('gwp_reference_method') == command['reference_method']))
                and reference_result.get('facts',{}).get('actual_result_ref') == actual_result_ref)
            if bound:
                inputs = reference_result.get('facts',{}).get('resolved_reference_inputs') or {}
                dependencies = {'schema_version':'mas-gwp-reference-command-dependencies/1.0',
                    'reference_method':command['reference_method'], 'reference_uuid_view_version':inputs.get('reference_uuid_view_version'),
                    'scientific_input_ref':current, 'actual_result_ref':actual_result_ref,
                    'accepted_model_ref':inputs.get('accepted_model_ref'), 'slot_reference_indexes':inputs.get('reference_dependencies')}
                for key in ('source_precision_policy', 'reference_quantity_route_policy'):
                    if key in inputs:dependencies[key]=inputs[key]
                model_matches = model_reference is None or inputs.get('accepted_model_ref') == model_reference['accepted_model_ref']
                if reference_settled and not model_matches:
                    model_matches = _adopted_reference_model(controller, model_reference, inputs.get('accepted_model_ref'))
                    if model_matches:
                        dependencies['accepted_model_ref'] = model_reference['accepted_model_ref']
                reference_settled = (reference_settled
                    and model_matches
                    and inputs.get('schema_version')==command['reference_method']
                    and hashlib.sha256(canonical(dependencies)).hexdigest()==command['reference_dependency_sha256'])
        if (command.get('schema_version') != 'mas-canonical-assessment-analyze/1.0'
                or command.get('path_id') not in ('Path_A', 'Path_B')
                or {key: command.get(key) for key in ('preparation_id', 'input_sha256', 'scope')} != current
                or request != expected_request):
            return False
        if command['path_id'] == 'Path_B' and not reference:
            from unified_assessment_r1.path_b import original_path_b_settled
            return original_path_b_settled(controller, current, command, value)
        saved = value.get('sealed_result')
        if type(saved) is not dict or type(saved.get('result')) is not dict:
            return False
        result = saved['result']
        from unified_assessment_r1.domain_execution import assessment_domain_results, is_reference_parent
        if is_reference_parent(saved):
            try:
                namespace = controller.entry.namespace
                prepared = namespace.preparation(current['preparation_id'],current['scope'],current['input_sha256'])
                assessment_domain_results(controller, prepared, saved)
            except (AttributeError, KeyError, TypeError, ValueError):
                return False
        return (reference_settled and value.get('state') == 'COMPLETED' and result.get('sealed') is True
                and result.get('scope') == current['scope'] and result.get('input_sha256') == current['input_sha256']
                and _hash(saved.get('result_sha256'))
                and hashlib.sha256(canonical(result)).hexdigest() == saved['result_sha256']
                and actual_result_ref == {key: saved.get(key) for key in ('result_id', 'result_sha256')})
    if operation in ('pipeline_lcc_events', 'pipeline_lcc_calculate', 'pipeline_lcc_recover'):
        controller = getattr(service, 'lifecycle_cost', None)
        # Old scopes are retained; a newly selected wall never resolves an old
        # request merely because it happens to use the same request identifier.
        rows = [scope.get('operations', {}).get(request)
                for scope in getattr(controller, 'scope_caches', {}).values()]
        rows = [row for row in rows if type(row) is dict and row.get('request_id') == request
                and (operation == 'pipeline_lcc_recover' or row.get('freeze_token') == command.get('freeze_token'))]
        if len(rows) != 1:
            return _no_operation(value, request)
        row = rows[0]
        return (row.get('operation_outcome') == 'settled'
                and row.get('original_store_persisted') is True
                and bool(row.get('record_id')) and _hash(row.get('record_sha256'))
                and (operation == 'pipeline_lcc_recover' or
                     row.get('original_command_sha256') == hashlib.sha256(canonical(command)).hexdigest()))
    if operation in ('pipeline_import_data_package', 'pipeline_recover_data_package'):
        from .user_data_packages_r1 import LIBRARY_UPLOAD, LIBRARY_RECOVER, LIBRARY_VIEW, public_view, storage_mode
        controller = getattr(service, 'user_data_packages', None)
        row = getattr(controller, 'operation_publications', {}).get((storage_mode(command), request))
        if command.get('schema_version') in (LIBRARY_UPLOAD, LIBRARY_RECOVER):
            if value.get('schema_version') == LIBRARY_VIEW and _no_operation(value, request):
                return True
            if library_upload_response_unconfirmed(response, http_status):
                # Only an explicit original read can add this owning publication.
                if type(row) is not dict or row.get('status') != 'registered':
                    return False
                response = public_view(row)
            original = original_library_upload(service, operation, command)
            return original is not None and response == public_view(original)
        if type(row) is not dict:
            return _no_operation(value, request)
        current = command.get('schema_version') in ('mas-user-data-package-upload/1.1', 'mas-user-data-package-recovery/1.1')
        if current:
            # Current public scopes omit the historic pool key; the saved
            # publication still proves this exact original request and project.
            if (row.get('schema_version') != 'mas-user-data-package-status/1.1'
                    or any(not command.get(key) or row.get(key) != command[key]
                           for key in ('project_id', 'assessment_session_id'))):
                return False
            original_hash = (row.get('shared_import') or {}).get('original_request_sha256')
            if not _hash(original_hash) or (operation == 'pipeline_import_data_package'
                    and original_hash != hashlib.sha256(canonical(command)).hexdigest()):
                return False
        elif row.get('mode_id') != command.get('mode_id'):
            return False
        return (row.get('request_id') == request
                and row.get('status') == 'registered' and row.get('owning_store') == 'original'
                and bool(row.get('record_id')) and _hash(row.get('record_sha256')))
    if operation in ('agent_start', 'agent_resume', 'agent_cancel'):
        run_id = ('mas-agent-run:sha256:' + hashlib.sha256(canonical(command)).hexdigest()
                  if operation == 'agent_start' else command.get('run_id'))
        row = getattr(service, 'public_runs', {}).get(run_id)
        if type(row) is not dict or row.get('run_id') != run_id:
            return False
        if operation == 'agent_start':
            return row.get('command') == command
        return (value.get('run_id') == run_id and type(value.get('revision')) is int
                and row.get('revision') == value['revision'])
    if operation == 'agent_freeze':
        return (value.get('schema_version') == 'mas-agent-freeze-response/1.0'
                and value.get('status') in ('saved', 'reused')
                and value.get('input_sha256') == command.get('expected_input_sha256')
                and value.get('preparation_sha256') == command.get('expected_preparation_sha256')
                and type(value.get('freeze_ref')) is dict
                and _hash(value['freeze_ref'].get('record_sha256')))
    if operation in ('pipeline_save_diagnostic', 'pipeline_prepare_diagnostic'):
        row = getattr(service, 'public_diagnostics', {}).get(command.get('input_sha256'))
        if type(row) is not dict:
            return False
        if operation == 'pipeline_prepare_diagnostic':
            return row.get('input_sha256') == command.get('input_sha256')
        ref = row.get('saved_result_ref') or {}
        original = row.get('original_operation_disposition') or {}
        return (row.get('save_status') == 'saved'
                and row.get('diagnostic_sha256') == command.get('expected_diagnostic_sha256')
                and ref.get('owning_store') == 'original' and _hash(ref.get('record_sha256'))
                and (value.get('record_id') == ref.get('record_id') or
                     original.get('request_id') == request and original.get('recorded_by_original_store') is True))
    if operation == 'unified_project_context_save':
        entry = getattr(service, 'project_context_entry', None)
        row = value.get('last_save_outcome')
        if type(row) is not dict or row.get('status') == 'unknown':
            row = getattr(entry, 'last_save_outcome', None)
        if entry is None or type(row) is not dict:
            return False
        return (row.get('schema_version') == 'mas-project-context-save-outcome/1.0'
                and row.get('project_id') == entry.original.project['project_id']
                and row.get('assessment_session_id') == entry.session_id
                and row.get('request_id') == request and request is not None
                and row.get('command_sha256') == hashlib.sha256(canonical(command)).hexdigest()
                and (row.get('status') == 'not_saved' and row.get('original_store_persisted') is False
                     or row.get('status') == 'saved' and row.get('original_store_persisted') is True
                     and bool(row.get('revision_id'))))
    if operation == 'demo_context_save':
        row = getattr(service, 'context_value', {})
        return (row == value and row.get('accepted_saved_by_original_owner') is True
                and row.get('status') == 'saved')
    if operation == 'execute':
        owner = getattr(service, '_wall_owner', None)
        state = getattr(owner, '_walls', {}).get(command.get('wall_unique_id'))
        original = getattr(state, '_operations', {}).get((operation, request))
        if original is None or original[0] != canonical(command):
            return False
        packet = json.loads(original[1][1])
        raw = packet.get('owner_raw_utf8')
        if type(raw) is not str:
            return False
        report = json.loads(raw)
        if report.get('request_id') != request or report.get('preparation_sha256') != command.get('expected_preparation_sha256'):
            return False
        accepted = {row.get('member_record_id') for row in report.get('results', [])
                    if row.get('owner_issued') is True and
                    (row.get('read_admission') or {}).get('status') == 'current_accepted'
                    and _hash((row.get('original_result_pin') or {}).get('sha256'))}
        states = report.get('member_states')
        return (type(states) is list and bool(states) and all(
            row.get('member_record_id') in accepted or
            row.get('owning_start_invoked') is False or row.get('candidate_excluded') is True
            for row in states))
    if operation == 'freeze':
        frozen = value.get('freeze') or {}
        return (value.get('status') == 'explicit_B_frozen'
                and frozen.get('accepted_saved_by_original_owner') is True
                and _hash(frozen.get('saved_record_sha256')))
    if operation == 'eco_execute':
        if value.get('submitted_request_id') != request or value.get('wall_unique_id') != command.get('wall_unique_id'):
            return False
        from eight_agent_runtime_r1.outcomes import eco_acceptance
        acceptance = eco_acceptance(value)
        return acceptance['operation_outcome'] == 'settled' and acceptance['persistence_confirmed'] is True
    if operation in ('pipeline_intake_grains', 'pipeline_recover_grain_intake'):
        raw = command.get('command_utf8')
        if type(raw) is not str:
            return False
        key = hashlib.sha256(raw.encode('utf-8')).hexdigest()
        row = getattr(service, 'public_material_intakes', {}).get(key) or {}
        owned = row.get('owner_response') or {}
        if row.get('command_sha256') != key or row.get('request_id') != request:
            return False
        if owned.get('schema_version') == 'mas-existing-custody-store-response/1.0':
            return (
                owned.get('status') == 'recorded_existing_custody'
                and owned.get('request_id') == request and owned.get('owning_store') == 'original'
                and bool(owned.get('record_id')) and _hash(owned.get('record_sha256')))
        original = owned.get('operation') or {}
        identity = original.get('identity') or {}
        custody = owned.get('custody') or {}
        return (row.get('schema_version') == 'mas-published-material-grain-intake/3.0'
                and original.get('state') == 'promoted' and original.get('promotions') == 1
                and identity.get('request_id') == request and identity.get('command_sha256') == key
                and custody.get('status') == 'owner_custody_verified'
                and _hash(custody.get('proof_sha256')))
    if operation == 'pipeline_native_reference_once':
        raw = command.get('command_utf8')
        if type(raw) is not str:
            return False
        key = hashlib.sha256(raw.encode('utf-8')).hexdigest()
        original = getattr(service, '_native_reference_commands', {}).get(request) or {}
        publication = getattr(service, 'public_native_reference_results', {}).get(key)
        if original.get('state') != 'returned' or original.get('command_sha256') != key or publication is None:
            return False
        owned = json.loads(publication[1])
        return (publication[1] == original.get('response')
                and owned.get('schema_version') == 'mas-original-native-reference-publication/1.0'
                and owned.get('status') == 'source_native_reference_interface_test_returned'
                and owned.get('command_sha256') == key and owned.get('request_id') == request
                and owned.get('Store_written') is False)
    if operation in ('pipeline_portable_prepare', 'pipeline_portable_verify_origin', 'pipeline_portable_release'):
        raw = command.get('command_utf8')
        if type(raw) is not str:
            return False
        key = hashlib.sha256(raw.encode('utf-8')).hexdigest()
        row = getattr(service, 'public_portable_preparations', {}).get(key) or {}
        return (row.get('request_id') == request and row.get('command_sha256') == key
                and row.get('Store_write_requested') is False
                and (row.get('status') in ('prepared', 'origin_verified', 'released') or
                     row.get('status') == 'failed' and row.get('settlement') == 'worker_failed'))
    return _no_operation(value, request)


def _no_operation(value, request):
    return (value.get('request_id') == request and request is not None
            and value.get('no_operation') is True
            and value.get('status') in ('rejected', 'unavailable', 'not_enabled'))
