"""An optional wrapper on the existing serial Owner, never a new runtime.

The composition root injects already qualified journals and the shared broker.
Construction does not recover a Store, submit work or evaluate a material.
HTTP readers see detached publications, not callbacks into this service.
"""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
import threading
import hashlib

from .admission import MaterialPipelineAdmission, need
from .journal import OriginalStoreOptimizationJournal, canonical, digest, require_hash, _document


def unavailable(reason):
    return {"schema_version": "mas-material-pipeline-status/1.0", "status": "unavailable",
        "reason": reason, "formal_search_runtime_enabled": False, "LLM_execution_enabled": False,
        "formal_solver_runs": 0, "LLM_calls": 0}


def formal_disabled():
    from discrete_optimization_r1.contracts import initial_objective_definition, initial_objective_definition_ref
    return {**unavailable("FORMAL_SEARCH_RUNTIME_DISABLED"), "status": "not_enabled",
        "optional_objective_definitions":[{"definition_ref":initial_objective_definition_ref(),
            "definition":initial_objective_definition()}], "selected_objective_definition_ref":None}


class MaterialPipelineOwnerService:
    def __init__(self, *, original, authority=None, journals_by_input=None, shared_broker=None):
        if authority is not None:
            need(type(authority) is MaterialPipelineAdmission,
                 "MATERIAL_PIPELINE_EXACT_OWNER_ADMISSION_REQUIRED")
            authority.replay()
        self._initialize(original, authority, journals_by_input or {}, shared_broker, fixture=False)

    @classmethod
    def _fixture(cls, *, original, authority, journals_by_input, shared_broker, fixture_core=None):
        need(getattr(authority, "fixture_only", False) is True and
             getattr(original, "fixture_only", False) is True,
             "MATERIAL_PIPELINE_EXPLICIT_SERVICE_FIXTURE_REQUIRED")
        value = object.__new__(cls)
        value._initialize(original, authority, journals_by_input, shared_broker, fixture=True)
        value._fixture_core = fixture_core
        return value

    def _initialize(self, original, authority, journals, broker, *, fixture):
        self.original, self.pipeline_authority = original, authority
        self.shared_broker, self.fixture_only = broker, fixture
        self._shared_evidence_pool_selected = False
        self._shared_evidence_pool = None
        self._shared_evidence_pool_error = None
        self._thread = threading.get_ident()
        self._journals = dict(journals)
        self._prepared, self.public_diagnostics, self.public_optimization_runs = {}, {}, {}
        self._prepare_commands = {}
        self.material_intake_operations = {}
        self.material_grain_owners, self.material_grain_ports = {}, {}
        self.existing_custody_store_ports = {}
        self.material_grain_unavailable, self.public_material_intakes = {}, {}
        self.public_pipeline_status = unavailable("MATERIAL_PIPELINE_ROOT_OWNER_POLICY_UNBOUND")
        for key, journal in self._journals.items():
            require_hash(key)
            need(authority is not None and type(journal) is OriginalStoreOptimizationJournal
                 and journal.authority is authority and journal.fixture_only is fixture,
                 "MATERIAL_PIPELINE_BORROWED_QUALIFIED_JOURNAL_REQUIRED")
        from .user_data_packages_r1 import UserDataPackageController
        self.user_data_packages = UserDataPackageController(self)
        from .lcc_owner_r1 import LifecycleCostOwner
        self.lifecycle_cost = LifecycleCostOwner(self)
        if authority is None:
            need(not self._journals and broker is None, "MATERIAL_PIPELINE_UNBOUND_RESOURCE_REFUSED")
        else:
            need(broker is not None, "MATERIAL_PIPELINE_ONE_SHARED_BROKER_REQUIRED")
            self.publish_status()

    def __getattr__(self, name):
        return getattr(self.original, name)

    def shared_evidence_pool_reader(self, mode_id):
        self._serial()
        if not self._shared_evidence_pool_selected:
            return None  # Explicitly unconfigured historical installation.
        need(self._shared_evidence_pool is not None, "SHARED_POOL_SELECTED_CONFIG_UNAVAILABLE")
        return self._shared_evidence_pool.reader(mode_id)

    def close_shared_evidence_pool(self):
        if self._shared_evidence_pool is not None:
            self._shared_evidence_pool.close()

    def _require_serial_owner(self):
        need(threading.current_thread() is threading.main_thread() and
             threading.get_ident() == self._thread, "MATERIAL_PIPELINE_OWNER_MAIN_THREAD_REQUIRED")
        need(self.pipeline_authority is not None, "MATERIAL_PIPELINE_ROOT_OWNER_POLICY_UNBOUND")

    def _serial(self):
        self._require_serial_owner()
        if not self.fixture_only:
            self.pipeline_authority.replay()

    def publish_status(self):
        self._serial()
        self.public_pipeline_status = {"schema_version": "mas-material-pipeline-status/1.0",
            "status": "interfaces_ready_formal_search_disabled", "fixture_only": self.fixture_only,
            "formal_search_runtime_enabled": False, "LLM_execution_enabled": False,
            "formal_solver_runs": 0, "LLM_calls": 0,
            "diagnostics_prepared": len(self._prepared),
            "diagnostics_saved": sum(v.get("save_status") == "saved" for v in self.public_diagnostics.values()),
            "prepared_diagnostics": [{"input_sha256": key, "diagnostic_sha256": value["diagnostic_sha256"],
                "save_status": value["save_status"]} for key, value in sorted(self.public_diagnostics.items())],
            "optimization_runs_published": len(self.public_optimization_runs),
            "resource_usage": self.shared_broker.snapshot(),
            "conclusion_ceiling": "interfaces_and_scoped_diagnostics_no_scientific_admission"}
        if (self.material_grain_owners or self.existing_custody_store_ports or self.material_grain_unavailable or
                any(row.get("schema_version") in ("mas-original-grain-intake-owner-binding/3.0",
                    "mas-original-existing-custody-store-owner-binding/1.0")
                    for row in self.pipeline_authority.policy.get("accepted_material_intakes", []))):
            self.public_pipeline_status["material_grain_intake"] = {
                "schema_version": "mas-material-grain-capability/3.0",
                "bound_requests": sorted(set(self.material_grain_owners) | set(self.existing_custody_store_ports)),
                "unavailable_requests": dict(self.material_grain_unavailable),
                "publications": len(self.public_material_intakes),
                "startup_executes_intake": False, "reads_execute_intake": False,
                "scientific_admission": False}

        self.user_data_packages.refresh_bindings()
        self.public_pipeline_status["data_packages"] = self.user_data_packages.normal_capabilities()
        self.lifecycle_cost.publish()
        self.public_pipeline_status["lifecycle_cost"] = self.lifecycle_cost.public_capabilities

        portable = self.__dict__.get("portable_controller")
        if portable is not None:
            self.public_pipeline_status["portable_preparations"] = {
                "schema_version": "mas-portable-preparation-capability/1.0",
                "status": "exact_current_Root_selection_required_on_explicit_command",
                "publications": len(portable.publications),
                "startup_executes_preparation": False, "reads_execute_preparation": False,
                "scientific_admission": False}

    def publish_lifecycle_diagnostic(self, *, input_sha256, diagnostic):
        """Owner-side publication after an explicit upstream diagnostic task."""
        self._serial()
        require_hash(input_sha256)
        journal = self._journals.get(input_sha256)
        need(journal is not None, "MATERIAL_PIPELINE_EXACT_INPUT_JOURNAL_UNBOUND")
        need(type(diagnostic) is dict and type(diagnostic.get("schema_version")) is str and
             diagnostic.get("scientific_ready") is False and
             diagnostic.get("project_runtime_admission_created") is False,
             "MATERIAL_PIPELINE_SCOPED_DIAGNOSTIC_REQUIRED")
        report = journal._checkpoint(diagnostic)
        matches = [row for row in self.pipeline_authority.policy.get("accepted_lifecycle_inputs", [])
            if row.get("input_sha256") == input_sha256 and row.get("owner_scope") == journal.entry.project["scope"]]
        need(len(matches) == 1, "MATERIAL_PIPELINE_EXACT_LIFECYCLE_INPUT_UNBOUND")
        old = self._prepared.get(input_sha256)
        need(old is None or old == report, "MATERIAL_PIPELINE_CHANGED_DIAGNOSTIC_REQUIRES_NEW_VERSION")
        self._prepared[input_sha256] = report
        view = self.public_diagnostics.setdefault(input_sha256, {
            "schema_version": "mas-published-lifecycle-diagnostic/1.0", "input_sha256": input_sha256,
            "diagnostic_sha256": digest(report), "diagnostic": report, "save_status": "not_saved",
            "fixture_only": self.fixture_only})
        self.publish_status()
        return _document(canonical(view))

    def publish_optimization_checkpoint(self, *, input_sha256, run_id):
        """Publish a named saved checkpoint; never constructs an Ask/Tell driver."""
        self._serial()
        require_hash(input_sha256)
        journal = self._journals.get(input_sha256)
        need(journal is not None, "MATERIAL_PIPELINE_EXACT_INPUT_JOURNAL_UNBOUND")
        saved = self.shared_broker.writer_call(journal.read, run_id)
        state = saved["checkpoint"]
        need(state.get("schema_version") in ("mas-discrete-optimization-checkpoint/1.0", "mas-discrete-optimization-checkpoint/2.0") and
             state.get("input_sha256") == input_sha256 and state.get("formal_search_runtime_enabled") is False,
             "MATERIAL_PIPELINE_EXACT_SAVED_OPTIMIZATION_CHECKPOINT_REQUIRED")
        view = {"schema_version": "mas-published-optimization-checkpoint/1.0", "run_id": run_id,
            "input_sha256": input_sha256, "revision": saved["revision"], "status": state["status"],
            "checkpoint_record_sha256": saved["checkpoint_record_sha256"],
            "fixture_only": self.fixture_only, "formal_search_runtime_enabled": False,
            "proposal_attempts": state["proposal_attempts"], "distinct_evaluations": state["distinct_evaluations"],
            "generations_completed": state["generations_completed"],
            "frontier_candidate_keys": state["frontier_candidate_keys"],
            "conclusion_ceiling": state["conclusion_ceiling"]}
        if state['schema_version'] == 'mas-discrete-optimization-checkpoint/2.0':
            from discrete_optimization_r1.contracts import OptimizationInputBundle, uses_initial_installation, objective_keys
            bundle = OptimizationInputBundle(state['input_bundle'])
            need(bundle.sha256 == input_sha256 and uses_initial_installation(bundle)
                and state.get('objective_definition_ref') == state['input_bundle']['objective_definition_ref']
                and state.get('objectives') == list(objective_keys(bundle)),
                'MATERIAL_PIPELINE_SAVED_OBJECTIVE_VERSION_MISMATCH')
            view.update(schema_version='mas-published-optimization-checkpoint/2.0',
                objective_definition_ref=state['objective_definition_ref'],objectives=state['objectives'])
        self.public_optimization_runs[run_id] = _document(canonical(view))
        observe = getattr(self, 'publish_runtime_progress', None)
        if observe is not None:
            observe('optimization', {key: view[key] for key in (
                'run_id', 'input_sha256', 'revision', 'status', 'generations_completed',
                'distinct_evaluations', 'proposal_attempts', 'checkpoint_record_sha256')}
                | {'saved_candidate_count': len(view['frontier_candidate_keys'])})
        self.publish_status()
        return _document(canonical(view))

    def publish_saved_diagnostic(self, *, input_sha256, record_id):
        """Explicit startup/readback publication; reads one already-open journal."""
        self._serial()
        journal = self._journals.get(input_sha256)
        need(journal is not None, "MATERIAL_PIPELINE_EXACT_INPUT_JOURNAL_UNBOUND")
        saved = self.shared_broker.writer_call(journal.read_lifecycle_diagnostic, record_id)
        need(saved["input_sha256"] == input_sha256, "MATERIAL_PIPELINE_SAVED_DIAGNOSTIC_INPUT_CHANGED")
        view = self.publish_lifecycle_diagnostic(input_sha256=input_sha256, diagnostic=saved["diagnostic"])
        view.update(save_status="saved", saved_result_ref={"record_id": record_id,
            "record_sha256": saved["record_sha256"], "owning_store": "original"})
        self.public_diagnostics[input_sha256] = view
        self.publish_status()
        return _document(canonical(view))

    def restore_saved_publications(self):
        """Explicit startup step on the original Owner thread, with reads only.

        The composition entry calls this before publishing its HTTP cache. GET,
        constructors and imports never recover, calculate or write a result.
        """
        self._serial()
        self.user_data_packages.restore_publications()
        self.lifecycle_cost.restore()
        policy = self.pipeline_authority.policy
        inputs = {row["input_sha256"] for name in
            ("accepted_lifecycle_inputs", "accepted_optimization_inputs")
            for row in policy.get(name, [])}
        for key in sorted(inputs):
            journal = self._journals.get(key)
            need(journal is not None, "MATERIAL_PIPELINE_EXACT_RESTORE_INPUT_JOURNAL_UNBOUND")
            saved = self.shared_broker.writer_call(journal.saved_publication_ids, key)
            for record_id in saved["lifecycle_record_ids"]:
                self.publish_saved_diagnostic(input_sha256=key, record_id=record_id)
            for run_id in saved["optimization_run_ids"]:
                self.publish_optimization_checkpoint(input_sha256=key, run_id=run_id)
        self.publish_status()
        return _document(canonical(self.public_pipeline_status))

    def _save_command(self, command):
        need(type(command) is dict and set(command) == {
            "schema_version", "request_id", "input_sha256", "expected_diagnostic_sha256"}
            and command["schema_version"] == "mas-save-lifecycle-diagnostic-command/1.0"
            and type(command["request_id"]) is str and bool(command["request_id"].strip()),
            "MATERIAL_PIPELINE_EXACT_SAVE_COMMAND_REQUIRED")
        require_hash(command["input_sha256"])
        require_hash(command["expected_diagnostic_sha256"])
        report = self._prepared.get(command["input_sha256"])
        need(report is not None and digest(report) == command["expected_diagnostic_sha256"],
             "MATERIAL_PIPELINE_PREPARED_DIAGNOSTIC_CHANGED")
        return self._journals[command["input_sha256"]], report

    def prepare_diagnostic(self, command):
        """Explicit pure diagnosis command; never invoked by GET or startup."""
        self._serial()
        from .diagnostic_prepare import validate_prepare, build_diagnostic, CORE_KEYS
        need(type(command) is dict, "MATERIAL_PIPELINE_EXACT_PREPARE_COMMAND_REQUIRED")
        key = command.get("input_sha256")
        require_hash(key)
        journal = self._journals.get(key)
        need(journal is not None, "MATERIAL_PIPELINE_EXACT_INPUT_JOURNAL_UNBOUND")
        self.pipeline_authority.authorize(journal.entry, "read_lifecycle_diagnostic",
            self.pipeline_authority.capability)
        rows = [row for row in self.pipeline_authority.policy.get("accepted_lifecycle_inputs", [])
            if row.get("input_sha256") == key and row.get("owner_scope") == journal.entry.project["scope"]]
        need(len(rows) == 1, "MATERIAL_PIPELINE_EXACT_LIFECYCLE_INPUT_UNBOUND")
        binding = rows[0]
        packet = validate_prepare(command, binding, owner_scope=journal.entry.project["scope"],
            fixture_only=self.fixture_only)
        if not self.fixture_only:
            ref = binding["input_ref"]
            retained = self.pipeline_authority.sources.raw.get(ref["relative_path"])
            need(retained is not None and retained == canonical(packet),
                 "MATERIAL_PIPELINE_PREPARE_PACKET_NOT_RETAINED_BY_ROOT_OWNER")
        request_id, request_hash = command["request_id"], digest(command)
        old = self._prepare_commands.get(request_id)
        need(old is None or old["request_sha256"] == request_hash,
             "MATERIAL_PIPELINE_PREPARE_IDEMPOTENCY_CONFLICT")
        if old is not None:
            return _document(canonical(old["response"]))
        if key in self._prepared:
            report = self._prepared[key]
            need(report.get("method_id") == binding["diagnostic_preparation"]["method_id"] and
                 report.get("input_sha256") == key, "MATERIAL_PIPELINE_DIFFERENT_PREPARED_METHOD")
            view = _document(canonical(self.public_diagnostics[key]))
        else:
            if self.fixture_only:
                from lifecycle_rules_r1.borrowed import OwnerCore
                core = getattr(self, "_fixture_core", None)
                need(type(core) is OwnerCore, "MATERIAL_PIPELINE_EXPLICIT_SYNTHETIC_CORE_REQUIRED")
            else:
                state = self.original._wall_owner._walls.get(binding["component_instance_id"])
                need(state is not None and state._entry is journal.entry,
                     "MATERIAL_PIPELINE_SAME_ORIGINAL_ENTRY_AND_LOADER_REQUIRED")
                from .owner_core import bind_qualified_owner_core
                core = bind_qualified_owner_core(existing_original_entry=state._entry,
                    original_normal_loader=state._loader, authority=self.pipeline_authority,
                    capability=self.pipeline_authority.capability, input_sha256=key)
            provenance = {name: core.provenance(name) for name in CORE_KEYS}
            report = build_diagnostic(packet, binding, core_provenance=provenance,
                fixture_only=self.fixture_only)
            if not self.fixture_only:
                self.pipeline_authority.replay()
            view = self.publish_lifecycle_diagnostic(input_sha256=key, diagnostic=report)
        self._prepare_commands[request_id] = {"request_sha256": request_hash,
            "response": _document(canonical(view))}
        return _document(canonical(view))

    def handle(self, operation, payload):
        if operation in ('pipeline_read_saved_optimization', 'external_wall_example_start_read',
                         'external_wall_example_command'):
            from mas_installed_product.backend.reviewed_material_store import ArchivedOriginalRestoreRequired
            try:
                return self._handle_original(operation, payload)
            except ArchivedOriginalRestoreRequired as error:
                return 410, canonical({**unavailable(str(error)), 'status': 'archived_restore_required',
                    'identity': error.identity, 'identity_kind': error.kind, 'archive_ref': error.archive_ref,
                    'archive_scope': error.scope, 'original_command_sha256': digest(payload),
                    'retry_authorized': False, 'read_starts_calculation': False})
        return self._handle_original(operation, payload)

    def _handle_original(self, operation, payload):
        if operation in ('unified_assessment_report', 'unified_assessment_report_read'):
            from unified_assessment_r1.agents.report_task import run, read_task_status, unstarted_refusal
            owner = None
            try:
                self._serial()
                owner = self.__dict__.get('canonical_assessment')
                need(owner is not None, 'REPORT_ORIGINAL_ASSESSMENT_OWNER_REQUIRED')
                value = read_task_status(owner, payload) if operation.endswith('_read') else run(owner, payload)
                if operation == 'unified_assessment_report' and value is not None:
                    pending = self.__dict__.setdefault('_waiting_report_tasks', {})
                    if value['status'] == 'waiting_for_original_operation':
                        pending[digest(payload)] = value
                    else:
                        pending.pop(digest(payload), None)
                if value is None:
                    value = {'status': 'unknown', 'reason': 'REPORT_COMPLETION_NOT_SAVED',
                             'read_starts_calculation': False, 'retry_authorized': False}
                return 200, canonical(value)
            except ValueError as error:
                if operation == 'unified_assessment_report' and owner is not None:
                    refusal = unstarted_refusal(owner, payload, str(error))
                    if refusal is not None:
                        return 422, canonical(refusal)
                return 422, canonical(unavailable(str(error)))
        if operation == 'pipeline_read_saved_optimization':
            try:
                self._serial()
                controller=self.__dict__.get('external_wall_example')
                need(controller is not None,'EXAMPLE_ORIGINAL_OWNER_NOT_AVAILABLE')
                need(type(payload) is dict and set(payload)=={'run_id'},'EXACT_SAVED_OPTIMIZATION_READ_REQUIRED')
                return 200,canonical(controller.read_saved(payload['run_id']))
            except ValueError as error:
                return 422,canonical(unavailable(str(error)))
        if operation == 'external_wall_example_start_read':
            from unified_assessment_r1.component_optimization import parse_component_command
            try:
                self._serial()
                controller = self.__dict__.get('external_wall_example')
                need(controller is not None, 'EXAMPLE_ORIGINAL_OWNER_NOT_AVAILABLE')
                owner = controller.port.owner
                command = parse_component_command(payload['command'], catalogue=owner.catalogue)
                need(command['action'] == 'start' and all(command['accepted_model_ref']['scope'].get(k) == v
                    for k,v in owner._session().items()), 'OPTIMIZATION_EXACT_START_READ_SCOPE_REQUIRED')
                saved = controller.journal.read_created_request(command['request_id'])
                if saved is None:
                    status, reason = controller.port.transport.observe_optimization_start_admission(command)
                    detail = {'status': status, 'reason': reason}
                    if status in ('refused', 'not_accepted'):
                        detail['search_operation_created'] = False
                else:
                    need(saved['checkpoint']['input_bundle'].get('component_command') == command,
                         'OPTIMIZATION_START_READ_REQUEST_CONFLICT')
                    detail = {'status': 'accepted', 'run_id': saved['run_id'], 'search_operation_created': True}
                return 200, canonical({'schema_version': 'mas-component-optimization-start-disposition/1.0',
                    'request_id': command['request_id'], 'original_command_sha256': digest(command),
                    'read_starts_calculation': False, **detail})
            except ValueError as error:
                return 422, canonical(unavailable(str(error)))
        if operation == "external_wall_example_command":
            from unified_assessment_r1.external_wall_example import CONTROL_REFUSAL
            controller=self.__dict__.get("external_wall_example")
            try:
                self._serial()
                controller=self.__dict__.get("external_wall_example")
                need(controller is not None,"EXAMPLE_ORIGINAL_OWNER_NOT_AVAILABLE")
                result=controller.command(payload)
                return (422 if result.get('schema_version')==CONTROL_REFUSAL else 200),canonical(result)
            except ValueError as error:
                result=unavailable(str(error))
                if controller is not None and type(payload) is dict and payload.get('action')=='start':
                    try:
                        created=controller.journal.read_created_request(payload.get('request_id'))
                        result['search_operation_created']=created is not None
                        if created is not None:result['run_id']=created['run_id']
                    except ValueError as disposition_error:
                        result['original_disposition_error']=str(disposition_error)
                return 409 if "CONFLICT" in str(error) else 422,canonical(result)
        if operation == "canonical_optimization_assess_batch":
            from discrete_optimization_r1.contracts import OriginalBatchFailure, batch_failure
            from unified_assessment_r1.optimization_batch import OriginalAssessmentBatchPort
            try:
                port = self.__dict__.get("canonical_optimization_batch")
                need(type(port) is OriginalAssessmentBatchPort, "ORIGINAL_CANONICAL_OPTIMIZATION_BATCH_PORT_REQUIRED")
                return 200, canonical(port.evaluate_serial(payload))
            except OriginalBatchFailure as error:
                return 503, canonical(batch_failure(payload,error,error.phase))
            except Exception as error:
                return 503, canonical(batch_failure(payload,error,'owner_claim_or_execution_unknown'))
        if operation == "unified_assessment_host_binding":
            from normal_entry_pool_bridge_r1 import protected_admission_replay
            try:
                with protected_admission_replay():
                    controller = self.__dict__.get("canonical_assessment")
                    need(controller is not None, self.__dict__.get("canonical_assessment_unavailable_reason", "CANONICAL_ASSESSMENT_NOT_SELECTED"))
                    controller._permission("read_assessment")
                    result = self.canonical_host_binding(payload)
                return 200, canonical(result)
            except ValueError as error:
                return 422, canonical(unavailable(str(error)))
        if operation in ("unified_assessment_capture", "unified_assessment_analyze"):
            try:
                controller = self.__dict__.get("canonical_assessment")
                need(controller is not None, self.__dict__.get("canonical_assessment_unavailable_reason", "CANONICAL_ASSESSMENT_NOT_SELECTED"))
                if operation == "unified_assessment_capture" and payload.get("schema_version") == "mas-project-assessment-scenario-selection/1.0":
                    from unified_assessment_r1.project_scenario import adopt_project_scenario
                    value = adopt_project_scenario(self, payload)
                    return (422 if value.get('status') == 'not_saved' else 200), canonical(value)
                elif operation == "unified_assessment_capture" and payload.get("schema_version") == "mas-canonical-building-facade-native-capture/1.0":
                    value = controller.capture_building_facades(payload)
                else:
                    value = controller.capture(payload) if operation == "unified_assessment_capture" else controller.analyze(payload)
                return (422 if value.get('schema_version')=='mas-canonical-model-analysis-not-started/1.0' else 200), canonical(value)
            except ValueError as error:
                return 422, canonical(unavailable(str(error)))
        if operation == 'pipeline_material_library_read':
            from pathlib import Path
            from normal_entry_pool_bridge_r1 import protected_admission_replay
            from unified_assessment_r1.catalogue.catalogue_provider import load_catalogue
            from unified_assessment_r1.catalogue.canonical_pool_binding import read_material_library,check_material_library
            try:
                with protected_admission_replay():
                    installed=getattr(self.pipeline_authority,'_installed_runtime',None)
                    with installed.library_read_scope() if installed is not None else nullcontext():
                        catalogue=load_catalogue(Path(__file__).resolve().parents[1]/'unified_assessment_r1/catalogue')
                        if set(payload)=={'read_command','proof'}:
                            value=check_material_library(self,command=payload['read_command'],proof=payload['proof'],catalogue=catalogue)
                        else:
                            need(set(payload)=={'request_id','transport_instance_id','assessment_scope','library_query'},'CLOSED_LIBRARY_READ_COMMAND_REQUIRED')
                            value=read_material_library(self,assessment_scope=payload['assessment_scope'],library_query=payload['library_query'],catalogue=catalogue)
                return 200,canonical(value)
            except ValueError as error:return 422,canonical(unavailable(str(error)))
        if operation == "pipeline_canonical_bindings_read":
            from pathlib import Path
            from normal_entry_pool_bridge_r1 import protected_admission_replay
            from unified_assessment_r1.catalogue.catalogue_provider import load_catalogue
            from unified_assessment_r1.catalogue.canonical_pool_binding import read_canonical_bindings
            try:
                with protected_admission_replay():
                    need(type(payload) is dict, "CANONICAL_BINDING_CLOSED_READ_COMMAND_REQUIRED")
                    catalogue = load_catalogue(Path(__file__).resolve().parents[1] / "unified_assessment_r1/catalogue")
                    if set(payload) == {"read_command", "proof"}:
                        from unified_assessment_r1.catalogue.canonical_pool_binding import check_canonical_bindings
                        result = check_canonical_bindings(self, command=payload["read_command"],
                            proof=payload["proof"], catalogue=catalogue)
                    else:
                        need(set(payload) in ({"assessment_scope", "source_bindings"},
                            {"request_id", "transport_instance_id", "assessment_scope", "source_bindings"}),
                            "CANONICAL_BINDING_CLOSED_READ_COMMAND_REQUIRED")
                        result = read_canonical_bindings(self, assessment_scope=payload["assessment_scope"],
                            source_bindings=payload["source_bindings"], catalogue=catalogue)
                return 200, canonical(result)
            except ValueError as error:
                code = str(error)
                if code == "NO_CURRENT_SELECTED_CANONICAL_POOL_READER":
                    return 503, canonical(unavailable(self._shared_evidence_pool_error or code))
                return (503 if code in {"NO_CURRENT_SELECTED_CANONICAL_POOL_READER",
                    "CURRENT_CANONICAL_ASSESSMENT_SCOPE_NOT_SELECTED"} else 422), canonical(unavailable(code))
        if operation in ("pipeline_lcc_events", "pipeline_lcc_calculate", "pipeline_lcc_recover"):
            self._serial()
            from .lcc_contracts_r1 import disposition, reason
            try:
                action={"pipeline_lcc_events":"save_events", "pipeline_lcc_calculate":"calculate",
                        "pipeline_lcc_recover":"recover"}[operation]
                value=getattr(self.lifecycle_cost,action)(payload)
                status=202 if value["status"] in ("unknown","pending") else 200 if value["original_store_persisted"] else 422
            except (ValueError, KeyError, TypeError, OSError, RuntimeError) as error:
                # The controller marks any attempted original write unknown.
                # Errors reaching this seam therefore precede its write entry.
                prior=self.lifecycle_cost.operations.get(payload.get("request_id")) if type(payload) is dict else None
                uncertain=(operation=="pipeline_lcc_recover" or type(error) is OSError or
                    prior is not None and (prior.get("original_store_persisted") or prior.get("operation_outcome")=="unknown"))
                value=disposition(payload,status="unknown" if uncertain else "rejected",code=reason(error),no_operation=not uncertain)
                status=503 if uncertain else 409 if "CONFLICT" in str(error) else 422
            self.publish_status()
            return status,canonical(value)
        if operation == 'unified_assessment_saved_facade_publication':
            from unified_assessment_r1.model_acceptance import saved_facade_publication
            self._serial()
            value=saved_facade_publication(self,payload)
            status = {'PUBLISHED':200,'ALREADY_PUBLISHED':200,'NOT_PUBLISHED':422,'PUBLICATION_UNKNOWN':503}[value['status']]
            return status,canonical(value)
        if operation == 'unified_assessment_saved_reference_publication':
            from unified_assessment_r1.reference_publication_recovery import continue_saved, CONTROL
            self._serial()
            try:value=continue_saved(self,payload);error=None
            except Exception as failure:
                value=None;error={'type':type(failure).__name__,'reason':str(failure)[:2048]}
            return 200,canonical({'schema_version':CONTROL,'status':'observed',
                'original_operation_retained':True,'observation':value,'continuation_error':error})
        if operation in ('pipeline_library_manage','pipeline_library_read_original'):
            from .project_library_lifecycle_r1 import parse_command, dispatch, read_original_operation
            handler=read_original_operation if operation=='pipeline_library_read_original' else dispatch
            status, view = handler(self.user_data_packages, parse_command(canonical(payload),allow_retired_history=operation=='pipeline_library_manage_read'))
            completed=status==200 and view.get('status')=='completed'
            refresh_errors=[]
            controller=self.__dict__.get('canonical_assessment')
            if completed and view.get('result',{}).get('project_binding_changed') is True and controller is not None:
                try:controller.refresh_project_input_publication()
                except Exception as error:
                    refresh_errors.append({'phase':'project_input_publication','error_type':type(error).__name__,'reason':str(error)})
            try:self.publish_status()
            except Exception as error:
                if not completed:raise
                refresh_errors.append({'phase':'library_status_publication','error_type':type(error).__name__,'reason':str(error)})
            if refresh_errors:
                # Durable success and its original operation proof remain exact.
                view={**view,'publication_refresh':{'status':'unavailable','errors':refresh_errors,'retry_business_action':False}}
                self.user_data_packages.publications[payload['request_id']]=view
                self.public_pipeline_status['library_publication_refresh']=view['publication_refresh']
            return status, canonical(view)
        if operation in ("pipeline_import_data_package", "pipeline_recover_data_package"):
            from .user_data_packages_r1 import LIBRARY_VIEW, parse_command
            recover = operation == "pipeline_recover_data_package"
            command = parse_command(canonical(payload), recover=recover)
            status, view = self.user_data_packages.dispatch(command, recover=recover)
            if view.get("status") == "registered" and view.get('schema_version') != LIBRARY_VIEW:
                self.lifecycle_cost.refresh_registered_services()
            self.publish_status()
            return status, canonical(view)
        if operation == "pipeline_native_reference_once":
            from .native_reference_dispatch_r1 import dispatch_on_existing_owner
            try:
                return dispatch_on_existing_owner(self, payload)
            except ValueError as error:
                return (409 if "IDEMPOTENCY_CONFLICT" in str(error) else 422), canonical(unavailable(str(error)))
        if operation in ("pipeline_portable_prepare", "pipeline_portable_verify_origin", "pipeline_portable_release"):
            self._serial()
            controller = self.__dict__.get("portable_controller")
            need(controller is not None, "PORTABLE_CURRENT_ROOT_ROW_UNBOUND")
            status, view = controller.dispatch(operation, payload)
            self.publish_status()
            return status, canonical(view)
        if operation == "pipeline_optimization_start":
            # Refuse before touching a journal, broker or scientific Owner.
            return 409, canonical(formal_disabled())
        if operation == "pipeline_prepare_diagnostic":
            return 200, canonical(self.prepare_diagnostic(payload))
        if operation in ("pipeline_intake_grains", "pipeline_recover_grain_intake"):
            # A changed command after restart is still an immutable-ID
            # conflict, even when the in-memory queue has no cached Future.
            try:
                view = self.dispatch_grain_intake(payload,
                    recover=operation == "pipeline_recover_grain_intake")
            except ValueError as error:
                from material_pipeline_r1.contracts import document
                from .existing_custody_r1 import COMMAND_SCHEMA
                is_existing = (type(payload) is dict and type(payload.get("command_utf8")) is str
                    and document(payload["command_utf8"].encode("utf-8")).get("schema_version") == COMMAND_SCHEMA)
                if not is_existing:
                    raise
                return (409 if "IDEMPOTENCY_CONFLICT" in str(error) else 422), canonical(unavailable(str(error)))
            return 200, canonical(view)
        if operation != "pipeline_save_diagnostic":
            response = self.original.handle(operation, payload)
            if operation == "capture" and response[0] == 200:
                self._attach_captured_package_session(payload)
            return response
        self._serial()
        journal, report = self._save_command(payload)
        saved = self.shared_broker.writer_call(journal.save_lifecycle_diagnostic,
            payload["input_sha256"], report, payload["request_id"])
        self.publish_saved_diagnostic(input_sha256=payload["input_sha256"], record_id=saved["record_id"])
        return 200, canonical(saved)

    def _attach_captured_package_session(self, capture_raw):
        """Bind the accepted Host selection, never an HTTP-supplied scope."""
        controller = self.__dict__.get("user_data_packages")
        source = self.__dict__.get("package_source_entry")
        if controller is None or source is None or self.pipeline_authority is None:
            return
        self._serial()
        matches = [state._entry for state in self.original._wall_owner._walls.values()
                   if state.capture_raw == capture_raw]
        try:
            need(len(matches) == 1, "USER_DATA_PACKAGE_ACCEPTED_CAPTURE_IDENTITY_AMBIGUOUS")
            controller.attach_verified_session(matches[0], source_original_entry=source)
        except (ValueError, KeyError, TypeError, OSError) as error:
            # The original capture remains valid. Only package import/alias
            # binding becomes unavailable; never retain another wall's port.
            controller.reject_session_binding(source.project["scope"]["mode_id"], str(error))
        self.publish_status()

    def publish_completed_agent_operation(self, operation, command, completion):
        if operation == 'unified_assessment_saved_reference_publication':
            self._serial()
            return None
        if operation in ("canonical_optimization_assess_batch","external_wall_example_command",'external_wall_example_start_read'):
            self._serial()
            return None
        if operation in ("pipeline_lcc_events", "pipeline_lcc_calculate", "pipeline_lcc_recover"):
            # The sole original Future/handler publishes its result. A timeout
            # never starts a second calculation or implicit Store recovery.
            self._serial()
            return None
        if operation in ("pipeline_import_data_package", "pipeline_recover_data_package", "pipeline_library_manage", "pipeline_library_read_original"):
            # Preserve the original Future. Recovery is an explicit user
            # action, never an automatic second transaction or callback.
            self._serial()
            return None
        if operation == "pipeline_native_reference_once":
            # The original Future owns the sole response. No post-completion
            # callback repeats a reference calculation or reads a Store.
            self._serial()
            return None
        if operation in ("pipeline_portable_prepare", "pipeline_portable_verify_origin", "pipeline_portable_release"):
            # The command queued one existing-broker Future; settling it is a
            # separate original drain tick, never another mechanical command.
            self._serial()
            return None
        if operation in ("pipeline_intake_grains", "pipeline_recover_grain_intake"):
            self._serial()
            raw, request, _, key = self._grain_command(command)
            # A successful handler already published its exact owning response.
            # Only an unsettled/failed return needs an original read, never a
            # second intake, promotion or inferred retry permission.
            if completion.get("outcome") == "returned" and key in self.public_material_intakes:
                return None
            view = self.dispatch_grain_intake(command, recover=True)
            view["original_operation_disposition"] = {
                "request_id": request.request_id, "retry_authorized": False,
                "response_outcome": completion.get("outcome", "unknown"),
                "original_http_status": completion.get("original_http_status"),
                "original_response_pin": completion.get("original_response_pin")}
            self.public_material_intakes[key] = view
            self.publish_status()
            return None
        if operation == "pipeline_prepare_diagnostic":
            self._serial()
            return None if command.get("input_sha256") in self.public_diagnostics else \
                "MATERIAL_PIPELINE_PREPARATION_NOT_PUBLISHED"
        if operation != "pipeline_save_diagnostic":
            return self.original.publish_completed_agent_operation(operation, command, completion)
        self._serial()
        journal, report = self._save_command(command)
        outcome = self.shared_broker.writer_call(journal.read_lifecycle_operation,
            command["request_id"], command["input_sha256"], digest(report))
        if outcome["status"] == "recorded":
            view = self.publish_saved_diagnostic(input_sha256=command["input_sha256"],
                record_id=outcome["result"]["record_id"])
            view["original_operation_disposition"] = {"request_id": command["request_id"],
                "recorded_by_original_store": True, "retry_authorized": False,
                "response_outcome": completion.get("outcome", "unknown"),
                "original_http_status": completion.get("original_http_status"),
                "original_response_pin": completion.get("original_response_pin")}
            self.public_diagnostics[command["input_sha256"]] = view
            self.publish_status()
            return None
        self.public_diagnostics[command["input_sha256"]].update(save_status="unknown",
            save_reason="ORIGINAL_SAVE_OPERATION_NOT_CONFIRMED_DO_NOT_RETRY")
        self.publish_status()
        return "MATERIAL_PIPELINE_SAVE_OPERATION_UNKNOWN"

    def _grain_command(self, envelope):
        self._serial()
        need(type(envelope) is dict and set(envelope) == {
             "schema_version", "request_id", "command_utf8"}
             and envelope["schema_version"] == "mas-material-grain-owner-dispatch/3.0"
             and type(envelope["command_utf8"]) is str,
             "MATERIAL_GRAIN_EXACT_OWNER_DISPATCH_REQUIRED")
        raw = envelope["command_utf8"].encode("utf-8")
        need(0 < len(raw) <= 1048576, "MATERIAL_GRAIN_BOUNDED_ORIGINAL_COMMAND_REQUIRED")
        from .existing_custody_r1 import ExistingCustodyRequest, parse_material_intake_request
        request = parse_material_intake_request(raw)
        need(request.request_id == envelope["request_id"], "MATERIAL_GRAIN_DISPATCH_REQUEST_CHANGED")
        existing = type(request) is ExistingCustodyRequest
        owner = (self.existing_custody_store_ports if existing else self.material_grain_owners).get(request.request_id)
        need(owner is not None, self.material_grain_unavailable.get(request.request_id,
             "MATERIAL_GRAIN_EXACT_TRANSACTION_UNBOUND"))
        need(getattr(owner, "fixture_only", None) is self.fixture_only,
             "MATERIAL_GRAIN_OWNER_FIXTURE_BOUNDARY_CHANGED")
        if not self.fixture_only:
            if existing:
                from .grain_intake_ports_v3 import RootExistingCustodyStorePort
                need(type(owner) is RootExistingCustodyStorePort, "EXISTING_CUSTODY_GENUINE_ORIGINAL_PORT_REQUIRED")
            else:
                from material_pipeline_r1.transaction_owner_v3 import MaterialGrainIntakeOwner
                need(type(owner) is MaterialGrainIntakeOwner,
                     "MATERIAL_GRAIN_GENUINE_TRANSACTION_OWNER_REQUIRED")
        return raw, request, owner, hashlib.sha256(raw).hexdigest()

    def dispatch_grain_intake(self, envelope, *, recover=False):
        """An explicit command on the original Owner thread and shared writer.

        Recovery queries the original operation/custody state only. Neither
        HTTP GET nor construction/startup calls this method.
        """
        need(type(recover) is bool, "MATERIAL_GRAIN_EXPLICIT_ACTION_REQUIRED")
        raw, request, owner, key = self._grain_command(envelope)
        from .existing_custody_r1 import ExistingCustodyRequest
        if type(request) is ExistingCustodyRequest:
            result = owner.recover(raw_command=raw) if recover else owner.register(raw_command=raw)
            need(type(result) is dict, "EXISTING_CUSTODY_ORIGINAL_PORT_RESPONSE_REQUIRED")
            view = {"schema_version": "mas-published-material-grain-intake/3.0",
                "request_id": request.request_id, "command_sha256": key,
                "action": "recover" if recover else "register_existing_custody", "owner_response": result,
                "fixture_only": self.fixture_only, "scientific_ready": False,
                "runtime_admission_created": False, "retry_authorized": False}
            self.public_material_intakes[key] = _document(canonical(view))
            self.publish_status()
            return _document(canonical(view))
        continuation = False
        snapshot = None
        ports = self.material_grain_ports.get(request.request_id)
        if not recover:
            if not self.fixture_only:
                from .grain_intake_ports_v3 import RootGrainIntakePorts
                need(type(ports) is RootGrainIntakePorts, "MATERIAL_GRAIN_EXACT_CURRENT_PORTS_REQUIRED")
            if ports is not None:
                continuation = ports.authority._context.row.get("continuation_only") is True
        if recover and ports is not None and "promoted_snapshot_read_ref" in ports.authority._context.row:
            if not self.fixture_only:
                from .grain_intake_ports_v3 import RootGrainIntakePorts
                need(type(ports) is RootGrainIntakePorts, "MATERIAL_GRAIN_EXACT_CURRENT_SNAPSHOT_PORTS_REQUIRED")
            need(ports.selection is owner.selection and ports.original_operations is owner.original_operations,
                 "MATERIAL_GRAIN_SNAPSHOT_SAME_BORROWED_OWNER_PORT_REQUIRED")
            with ports.original_operations.promoted_snapshot_read_scope(request.request_id,
                    authority=ports.authority, selection=ports.selection, raw_command=raw):
                result = owner.recover(request, raw_command=raw)
                snapshot = ports.original_operations.read_saved_snapshot(request.request_id)
                need(type(result) is dict and canonical(result.get("operation")) == canonical(snapshot["actual_saved"]["record"]),
                     "MATERIAL_GRAIN_RECOVER_AND_SAVED_SNAPSHOT_RECORD_CHANGED")
        else:
            result = (owner.recover(request, raw_command=raw) if recover else
                      owner.continue_intake(request, raw_command=raw) if continuation else
                      owner.intake(request, raw_command=raw))
        need(type(result) is dict, "MATERIAL_GRAIN_ORIGINAL_TRANSACTION_RESPONSE_REQUIRED")
        view = {"schema_version": "mas-published-material-grain-intake/3.0",
            "request_id": request.request_id, "command_sha256": key,
            "action": "recover" if recover else "continue_intake" if continuation else "intake", "owner_response": result,
            "fixture_only": self.fixture_only, "scientific_ready": False,
            "runtime_admission_created": False, "retry_authorized": False}
        if snapshot is not None:
            view["saved_operation_snapshot"] = snapshot
        self.public_material_intakes[key] = _document(canonical(view))
        self.publish_status()
        return _document(canonical(view))

    def continue_report_tasks(self):
        need(threading.current_thread() is threading.main_thread() and
             threading.get_ident() == self._thread, "MATERIAL_PIPELINE_OWNER_MAIN_THREAD_REQUIRED")
        pending = self.__dict__.get('_waiting_report_tasks')
        if not pending:
            return False
        self._serial()
        from unified_assessment_r1.agents.report_task import continue_after_domain_settlement
        changed = False
        for key, waiting in list(pending.items()):
            value = continue_after_domain_settlement(self.canonical_assessment, waiting)
            if value is not None:
                if value['status'] == 'waiting_for_original_operation':
                    pending[key] = value
                else:
                    pending.pop(key)
                changed = True
        return changed

    def settle_portable_preparations(self):
        controller = self.__dict__.get("portable_controller")
        if controller is None:
            return False
        changed = controller.settle()
        if changed:
            self.publish_status()
        return changed

    def close_portable_preparations_after_broker(self):
        controller = self.__dict__.get("portable_controller")
        if controller is not None:
            controller.close_after_broker()

    def close_material_grain_resources(self):
        """Release only borrowed transport handles; never close the Entry/Store."""
        from .registered_source_aliases_r1 import unbind_original_owner_controller
        unbind_original_owner_controller(self)
        for owner in self.material_grain_owners.values():
            owner.close()
        for ports in self.material_grain_ports.values():
            ports.close()
        for port in self.existing_custody_store_ports.values():
            port.close()
        self.material_grain_owners.clear()
        self.material_grain_ports.clear()
        self.existing_custody_store_ports.clear()

    @contextmanager
    def path_a_priority(self):
        """The existing Host adapter brackets its own deterministic Path A work."""
        self._serial()
        before = self.shared_broker.path_a_active
        self.shared_broker.set_path_a_active(True)
        try:
            yield
        finally:
            self.shared_broker.set_path_a_active(before)
            self.publish_status()
