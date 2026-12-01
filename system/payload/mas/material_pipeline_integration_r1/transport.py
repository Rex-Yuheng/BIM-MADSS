"""Routes on the existing Owner server and serial command queue.

No listener, process, database or background worker is created. GET/HEAD reads
only held publications; formal Run is rejected before queueing.
"""
from urllib.parse import unquote, urlsplit
import queue
import os
import copy
import re
import json
from time import monotonic

from eight_agent_runtime_r1.transport import AgentRunHttpServer, drain_one_on_owner as previous_drain
from .admission import need
from .journal import canonical
from .owner_activity import NATIVE_CAPTURE_MAX_BYTES, OPTIMIZATION_COMMAND, OPTIMIZATION_START_READ, OPTIMIZATION_START_READ_SCHEMA, OptimizationStartNotQueued
from .service import formal_disabled, unavailable


OPTIMIZATION_CONTROL_READ_SCHEMA = 'mas-original-optimization-control-read/1.0'


class MaterialPipelineHttpServer(AgentRunHttpServer):
    def __init__(self):
        super().__init__()
        import threading
        self._canonical_binding_lock = threading.Lock()
        self._canonical_host_binding_read = None
        self._pipeline_status = canonical(unavailable("MATERIAL_PIPELINE_ROOT_OWNER_POLICY_UNBOUND"))
        self._pipeline_diagnostics, self._pipeline_optimization_runs = {}, {}
        self._pipeline_optimization_details = {}
        self._optimization_history_reads = {}
        self._optimization_progress = {}
        self._pipeline_grain_intakes = {}
        self._pipeline_data_package_capabilities = canonical({
            "schema_version": "mas-user-data-package-capabilities/1.1", "status": "unavailable",
            "collection": "canonical_material", "max_package_bytes": 67108864, "accepted_formats": ["zip"],
            "supported_package_kinds": [], "import_available": False, "recover_available": False,
            "recent_operations": [],
            "missing_requirements": ["USER_DATA_PACKAGE_CURRENT_OWNER_CAPABILITY_UNBOUND"],
            "scientific_ready": False, "runtime_admission_created": False})
        self._library_descriptor = {"status":"unavailable","reason":"CURRENT_CANONICAL_ASSESSMENT_SCOPE_NOT_SELECTED"}
        self._pipeline_data_packages = {}
        from .lcc_contracts_r1 import unavailable_read
        self._pipeline_lcc_reads={key:canonical(unavailable_read(key,"LCC_CURRENT_ROOT_OWNER_USE_UNBOUND"))
            for key in ("capabilities","events","results")}
        self._pipeline_lcc_operations={}
        self._pipeline_portable_preparations = {}
        self._pipeline_native_reference_results = {}
        self._pipeline_reason = "MATERIAL_PIPELINE_ROOT_OWNER_POLICY_UNBOUND"
        self._assessment_input_hash = None
        self._assessment_raw = canonical({"schema_version": "mas-assessment-view/1.0", "status": "pending_evidence",
            "reason": "ORIGINAL_ASSESSMENT_NOT_PUBLISHED", "read_starts_calculation": False})
        self._assessment_geometry = {}
        self._assessment_model = None
        self._assessment_display = None

    def publish_optimization_progress(self, run_id, progress, *, run_view=None):
        # One held read projection; no full pipeline or source traversal per point.
        with self._lock:
            if run_view is not None:
                need(run_view.get('run_id')==run_id,'OPTIMIZATION_PROGRESS_VIEW_IDENTITY_CHANGED')
                from unified_assessment_r1.external_wall_example import optimization_run_summary
                self._pipeline_optimization_details[run_id] = run_view
                self._pipeline_optimization_runs[run_id] = optimization_run_summary(run_view)
            self._optimization_progress[run_id] = copy.deepcopy(progress)

    def append_optimization_progress(self, run_id, revision, changes, point):
        with self._lock:
            progress = self._optimization_progress[run_id]
            need(progress['revision']==revision and changes['partial_batch_count']==progress['partial_batch_count']+1,
                 'OPTIMIZATION_PROGRESS_PUBLICATION_CURSOR_CHANGED')
            progress.update(copy.deepcopy(changes))
            if point is not None:
                progress['points'].append(copy.deepcopy(point))

    def observe_optimization_start_admission(self, command):
        # The serial Owner checked the journal before this observation. Take
        # the same transport-then-activity lock order as queue admission.
        with self._lock:
            activity = getattr(self.commands, 'activity', None)
            if activity is None:
                return 'unknown', 'OPTIMIZATION_ORIGINAL_ADMISSION_HISTORY_UNAVAILABLE'
            return activity.observe_optimization_start_admission(command)

    def read_optimization_control_refusal(self, command):
        from unified_assessment_r1.external_wall_example import CONTROL_REFUSAL
        with self._lock:
            record = self._agent_command_records.get((OPTIMIZATION_COMMAND, command['request_id']))
            if record is not None:
                need(record['command']==command, 'EIGHT_AGENT_OPERATION_IDEMPOTENCY_CONFLICT')
                future = record['future']
                if future.done() and not future.cancelled():
                    try:
                        status, raw = future.result()
                        if status==422 and json.loads(raw).get('schema_version')==CONTROL_REFUSAL:
                            return status, raw
                    except Exception:
                        pass
        return 202, canonical({'status':'unknown','request_id':command['request_id'],
                               'read_starts_calculation':False})

    def publish_pipeline(self, service):
        service = getattr(service, "pipeline_publication_service", service)
        self._canonical_assessment_controller = getattr(service, "canonical_assessment", None)
        # The genuine factory callback reads the Owner's held publication only;
        # it does not enter the serial Store/business-command queue.
        self._canonical_host_binding_read = (getattr(service, 'canonical_host_binding', None)
            if self._canonical_assessment_controller is not None else None)
        if self._canonical_assessment_controller is not None and not getattr(service,"fixture_only",False):
            from unified_assessment_r1.optimization_batch import OriginalAssessmentBatchPort
            port = service.__dict__.get("canonical_optimization_batch")
            if port is None:
                service.canonical_optimization_batch = OriginalAssessmentBatchPort(
                    original_owner=self._canonical_assessment_controller,transport=self)
                from unified_assessment_r1.external_wall_example import ExternalWallExample
                service.external_wall_example=ExternalWallExample(service,service.canonical_optimization_batch)
            else:
                need(type(port) is OriginalAssessmentBatchPort and port.owner is self._canonical_assessment_controller
                    and port.transport is self,"ORIGINAL_OPTIMIZATION_BATCH_OWNER_OR_TRANSPORT_CHANGED")
        example=service.__dict__.get("external_wall_example")
        self._example_capabilities=example.capabilities() if example is not None else {"enabled":False,"components":[]}
        from unified_assessment_r1.external_wall_example import optimization_run_summary
        with self._lock:
            self._pipeline_status = canonical(service.public_pipeline_status)
            lcc=service.__dict__.get("lifecycle_cost")
            if lcc is not None:
                self._pipeline_lcc_reads={"capabilities":canonical(lcc.public_capabilities),
                    "events":canonical(lcc.public_events),"results":canonical(lcc.public_results)}
                operations={}
                for scope in getattr(lcc,'scope_caches',{}).values():
                    for key,value in scope.get('operations',{}).items():
                        need(key not in operations or operations[key]==value,'LCC_ORIGINAL_OPERATION_SCOPE_AMBIGUOUS')
                        operations[key]=value
                operations.update(lcc.operations)
                self._pipeline_lcc_operations={key:canonical(value) for key,value in operations.items()}
            current_scope=getattr(getattr(service,'pipeline_authority',None),'policy',{}).get('canonical_assessment_scope',{})
            if type(current_scope) is dict and all(type(current_scope.get(k)) is str and current_scope[k] for k in ('project_id','assessment_session_id')) and type(current_scope.get('catalogue_ref')) is dict:
                self._library_descriptor={'status':'available','assessment_scope':copy.deepcopy({k:current_scope[k] for k in ('project_id','assessment_session_id','catalogue_ref')})}
            else:self._library_descriptor={'status':'unavailable','reason':'CURRENT_CANONICAL_ASSESSMENT_SCOPE_NOT_SELECTED'}
            context_view=getattr(getattr(service,'canonical_assessment',None),'context_view',None)
            if context_view is None:context_view=getattr(service,'project_data_context',None)
            controller=getattr(service,'canonical_assessment',None)
            runtime = getattr(getattr(service, 'pipeline_authority', None), '_installed_runtime', None)
            self._history_root = getattr(getattr(runtime, 'lifecycle', None), 'data_root', None)
            self._library_descriptor['accepted_model']=(controller.model_descriptor() if controller is not None else None)
            self._library_descriptor['saved_snapshot'] = (copy.deepcopy(getattr(controller, 'saved_snapshot_locator', None))
                if controller is not None and getattr(controller, '_assessment_publication_deferred', False)
                and 'accepted_model_ref' in (getattr(controller, 'saved_snapshot_locator', None) or {}) else None)
            from unified_assessment_r1.catalogue.capture_selection import native_capture_capabilities
            self._library_descriptor['native_capture_capabilities']=(native_capture_capabilities(controller.catalogue)
                if controller is not None else None)
            self._library_descriptor['building_quantity_publication']=copy.deepcopy((context_view or {}).get('building_quantity_publication'))
            scenario=((context_view or {}).get('assessment_scenario') or {}).get('scenario', {})
            if not scenario and self._library_descriptor['status']=='available':
                from unified_assessment_r1.project_scenario import method_template
                scenario=method_template(current_scope)
            self._library_descriptor['building_facade_capture_scope_template']=(
                {**{k:current_scope[k] for k in ('project_id','assessment_session_id')},
                 **{k:scenario[k] for k in ('scenario_id','method_id')}}
                if self._library_descriptor['status']=='available' and type(scenario) is dict and
                   all(type(scenario.get(k)) is str and scenario[k] for k in ('scenario_id','method_id')) else None)
            self._publish_data_packages(service.__dict__.get('user_data_packages'))
            self._pipeline_diagnostics = {key: canonical(value)
                for key, value in service.public_diagnostics.items()}
            # The Owner replaces each held run view on publication. Only a named
            # detail read needs to encode the full archive.
            self._pipeline_optimization_details = dict(service.public_optimization_runs)
            self._pipeline_optimization_runs = {key: optimization_run_summary(value)
                for key, value in self._pipeline_optimization_details.items()}
            self._pipeline_grain_intakes = {key: canonical(value)
                for key, value in getattr(service, "public_material_intakes", {}).items()}
            self._pipeline_portable_preparations = {key: canonical(value)
                for key, value in service.__dict__.get("public_portable_preparations", {}).items()}
            self._pipeline_native_reference_results = dict(service.__dict__.get("public_native_reference_results", {}))
            self._pipeline_reason = (None if service.pipeline_authority is not None else
                "MATERIAL_PIPELINE_ROOT_OWNER_POLICY_UNBOUND")
        self.publish_assessment()

    def _publish_data_packages(self, controller, *, capabilities=None):
        """Replace the package read views under the original transport lock."""
        if controller is None:
            return
        from .user_data_packages_r1 import public_view
        capabilities = canonical(controller.normal_capabilities() if capabilities is None else capabilities)
        packages = {}
        for key, value in controller.publications.items():
            if value.get('schema_version') == 'mas-shared-library-operation/1.0':
                status = {'completed': 200, 'rejected': 409, 'pending': 202, 'unknown': 503}.get(value['status'], 503)
            else:
                status = 200 if value['status'] == 'registered' else 503
                value = public_view(value)
            packages[key] = status, canonical(value)
        self._pipeline_data_package_capabilities = capabilities
        self._pipeline_data_packages = packages

    def _display_history(self):
        from unified_assessment_r1.model_publication import display_history_for_project
        project = (self._library_descriptor.get('assessment_scope') or {}).get('project_id')
        return display_history_for_project(getattr(self, '_history_root', None), project)

    def publish_recovered_packages(self, controller):
        with self._lock:
            self._publish_data_packages(controller)

    def publish_package_command(self, service, operation, command, response):
        """Publish a package-only result before its Future is completed."""
        if operation not in ('pipeline_import_data_package', 'pipeline_recover_data_package',
                             'pipeline_library_manage', 'pipeline_library_read_original'):
            return False
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        with protected_admission_replay():
            return self._publish_package_command(service, operation, command, response)

    def _publish_package_command(self, service, operation, command, response):
        from .user_data_packages_r1 import LIBRARY_UPLOAD, LIBRARY_RECOVER, LIBRARY_VIEW
        from .project_library_lifecycle_r1 import VIEW
        schema = command.get('schema_version') if type(command) is dict else None
        pool_import = ((operation, schema) in (('pipeline_import_data_package', LIBRARY_UPLOAD),
                                               ('pipeline_recover_data_package', LIBRARY_RECOVER)))
        management = operation in ('pipeline_library_manage', 'pipeline_library_read_original')
        if not (pool_import or management):
            return False
        pipeline = getattr(service, 'pipeline_publication_service', service)
        controller = pipeline.__dict__.get('user_data_packages')
        if controller is None:
            return False
        status, raw = response
        value = json.loads(raw)
        if (type(value) is not dict or value.get('request_id') != command['request_id']
                or value.get('schema_version') != (LIBRARY_VIEW if pool_import else VIEW)):
            return False
        no_operation = value.get('no_operation') is True and value.get('status') in ('rejected', 'unavailable')
        no_operation = no_operation or (operation == 'pipeline_recover_data_package' and schema == LIBRARY_RECOVER
            and status == 404 and value.get('status') == 'unknown'
            and value.get('reason') == 'USER_DATA_PACKAGE_ORIGINAL_OPERATION_NOT_FOUND')
        if pool_import and not no_operation:
            kind = command.get('package_kind') if schema == LIBRARY_UPLOAD else value.get('package_kind')
            if kind != value.get('package_kind') or value.get('project_binding_status') not in (None, 'not_bound'):
                return False
            if kind not in ('removal_disposal', 'scaffolding'):
                if status != 200 or value.get('status') != 'registered' or kind != 'materials':
                    return False
                receipt = value.get('shared_import') or {}
                refs = receipt.get('record_refs')
                if value.get('project_binding_status') != 'not_bound' or type(refs) is not list or not refs:
                    return False
                # An unselected package can add index rows for identical adopted record bytes.
                project = (pipeline.pipeline_authority.policy.get('canonical_assessment_scope') or {}).get('project_id')
                adopted = {canonical(ref) for _, members in controller.active_project_imports(project) for ref in members}
                if any(canonical(ref) in adopted for ref in refs):
                    return False
        if management and not no_operation:
            from .project_library_lifecycle_r1 import GLOBAL_SCHEMAS, SCHEMA
            if schema not in (*GLOBAL_SCHEMAS, SCHEMA) or any(value.get(key) != command.get(key) for key in
                    ('action', 'release_ref', 'project_id', 'assessment_session_id')):
                return False
            if (status != 200 or value.get('status') != 'completed'
                    or value.get('result', {}).get('project_binding_changed') is not False
                    or command.get('action') == 'clear_cache'):
                return False
            if command.get('action') == 'restore' and command['release_ref'] in controller.project_library_inputs().values():
                return False
        with self._lock:
            self._publish_data_packages(controller, capabilities=pipeline.public_pipeline_status.get('data_packages'))
        return True

    def continue_original_reference_publication(self, command, returned, origin):
        import json
        from concurrent.futures import TimeoutError
        from unified_assessment_r1.reference_publication_recovery import control, OPERATION
        payload=control(command,returned,origin)
        future=self._queue_agent_command(OPERATION,payload,canonical(payload))
        try:
            observed=future.result(timeout=30)
            if observed[0]==200 and json.loads(observed[1]).get('observation') is None:
                self._release_reference_control((OPERATION,payload['request_id']))
            return observed
        except TimeoutError:return 202,canonical({'status':'pending','request_id':command['request_id'],
            'reason':'ORIGINAL_OWNER_OPERATION_CONTINUES_DO_NOT_RESUBMIT','retry_authorized':False})

    def release_original_reference_publication(self, command):
        from unified_assessment_r1.reference_publication_recovery import OPERATION,reference_command
        if command.get('operation')=='unified_assessment_analyze' and reference_command(command.get('command')):
            self._release_reference_control((OPERATION,command['command']['request_id']))

    def _release_reference_control(self, key):
        with self._lock:
            record=self._agent_command_records.get(key)
            if record is not None:
                if record['publication_attempted']:self._agent_command_records.pop(key)
                else:record['release_requested']=True

    def _mark_agent_publication(self, key, *, reason=None):
        super()._mark_agent_publication(key,reason=reason)
        from unified_assessment_r1.reference_publication_recovery import OPERATION
        if key[0]==OPERATION:
            with self._lock:
                record=self._agent_command_records.get(key)
                if record is not None and record.get('release_requested'):self._agent_command_records.pop(key)

    def release_settled_global_library_records(self):
        """The durable pool ledger owns completed global mutations after publication."""
        with self._lock:
            released = []
            for key, record in self._agent_command_records.items():
                command = record['command']
                if (key[0] != 'pipeline_library_manage' or command.get('schema_version') not in ('mas-shared-library-command/1.2','mas-shared-library-command/1.3')
                        or not record['publication_attempted'] or not record['future'].done()):
                    continue
                published = self._pipeline_data_packages.get(key[1])
                if published is None:
                    continue
                value = json.loads(published[1])
                if value.get('operation_outcome') == 'settled' and value.get('original_command_sha256') == record['view']['command_sha256']:
                    released.append(key)
            for key in released:
                self._agent_command_records.pop(key)

    def read_original_library_operation(self, command):
        from concurrent.futures import Future
        future=Future()
        self.commands.put_nowait(('pipeline_library_read_original',copy.deepcopy(command),future))
        return future.result(timeout=30)

    def _read_saved_optimization(self,run_id):
        """Coalesce an existing GET into one read on the original serial Owner."""
        from concurrent.futures import Future
        with self._lock:
            if run_id not in self._pipeline_optimization_runs:
                return 404,canonical(unavailable('MATERIAL_PIPELINE_PUBLICATION_NOT_FOUND'))
            future=self._optimization_history_reads.get(run_id)
            if future is None:
                future=Future()
                self.commands.put_nowait(('pipeline_read_saved_optimization',{'run_id':run_id},future))
                self._optimization_history_reads[run_id]=future
        if future.done():return future.result()
        return 202,canonical({'schema_version':'mas-saved-optimization-read/1.0',
            'run_id':run_id,'status':'loading_saved_search','read_starts_calculation':False})

    def _native_reference_read_packet(self, command_sha256):
        """Under the original transport lock: cache/Future only, never an Owner."""
        rows = [record for (operation, _), record in self._agent_command_records.items()
                if operation == "pipeline_native_reference_once" and
                record["view"]["original_http_request_pin"]["sha256"] == command_sha256]
        need(len(rows) <= 1, "NATIVE_REFERENCE_EXACT_ORIGINAL_FUTURE_REQUIRED")
        if rows:
            future = rows[0]["future"]
            if not future.done():
                return 202, canonical({"status": "pending", "command_sha256": command_sha256,
                    "reason": "ORIGINAL_OWNER_OPERATION_IN_FLIGHT_DO_NOT_RESUBMIT", "retry_authorized": False})
            try:
                # done() makes this a nonblocking read of the original bytes.
                return future.result()
            except Exception:
                return 503, canonical({"status": "unknown", "command_sha256": command_sha256,
                    "reason": "ORIGINAL_REFERENCE_RESPONSE_UNKNOWN_DO_NOT_RESUBMIT", "retry_authorized": False})
        cached = self._pipeline_native_reference_results.get(command_sha256)
        return cached if cached is not None else (404, canonical(unavailable("MATERIAL_PIPELINE_PUBLICATION_NOT_FOUND")))

    def _data_package_read_packet(self, request_id):
        from .user_data_packages_r1 import disposition
        library=[record for (operation,key),record in self._agent_command_records.items()
                 if operation=='pipeline_library_manage' and key==request_id]
        if library:
            from .project_library_lifecycle_r1 import disposition as library_disposition
            record=library[0]
            other=any(key==request_id and operation in ('pipeline_import_data_package','pipeline_recover_data_package')
                for operation,key in self._agent_command_records)
            if len(library)!=1 or other:
                return 503,canonical(library_disposition(record['command'],status='unknown',
                    reason='SHARED_LIBRARY_ORIGINAL_OPERATION_KIND_AMBIGUOUS'))
            if not record['future'].done():
                return 202,canonical(library_disposition(record['command'],status='pending',reason='SHARED_LIBRARY_ORIGINAL_OPERATION_IN_FLIGHT'))
            try:return record['future'].result()
            except Exception:
                return 503,canonical(library_disposition(record['command'],status='unknown',reason='SHARED_LIBRARY_ORIGINAL_RESPONSE_UNKNOWN'))
        records = [record for (operation, key), record in self._agent_command_records.items()
            if key == request_id and operation in ("pipeline_import_data_package", "pipeline_recover_data_package")]
        active = next((record for record in reversed(records) if not record["future"].done()), None)
        if active is not None:
            return 202, canonical(disposition(active["command"], status="pending",
                reason="USER_DATA_PACKAGE_ORIGINAL_OPERATION_IN_FLIGHT", no_operation=False))
        raw = self._pipeline_data_packages.get(request_id)
        if raw is not None:
            return raw
        if records:
            try:
                return records[-1]["future"].result()
            except Exception:
                return 503, canonical(disposition(records[-1]["command"], status="unknown",
                    reason="USER_DATA_PACKAGE_ORIGINAL_RESPONSE_UNKNOWN", recovery_available=True, no_operation=False))
        return 404, canonical(disposition({"request_id": request_id, "mode_id": None}, status="unknown",
            reason="USER_DATA_PACKAGE_NO_PUBLISHED_OPERATION", recovery_available=True, no_operation=True))

    def _lcc_read_packet(self, request_id):
        from .lcc_contracts_r1 import disposition
        records=[record for (operation,key),record in self._agent_command_records.items()
            if key==request_id and operation in ("pipeline_lcc_events","pipeline_lcc_calculate","pipeline_lcc_recover")]
        active=next((row for row in records if not row["future"].done()),None)
        if active is not None:return 202,canonical(disposition(active["command"],status="pending",code="LCC_ORIGINAL_OPERATION_IN_FLIGHT"))
        cached=self._pipeline_lcc_operations.get(request_id)
        recovery=self._agent_command_records.get(("pipeline_lcc_recover",request_id))
        if recovery is not None:
            from production_owner_bridge_r1.core import document
            if cached is not None:
                published=document(cached)
                if (published.get("request_id")==request_id and published.get("original_store_persisted") is True
                        and published.get("operation_outcome")=="settled"
                        and published.get("status") in ("saved","completed","rejected")):
                    return 200,cached
            try:
                status,raw=recovery["future"].result()
                need(type(status) is int and type(raw) is bytes,"LCC_ORIGINAL_RECOVERY_RESPONSE_REQUIRED")
                need(document(raw).get("request_id")==request_id,"LCC_ORIGINAL_RECOVERY_RESPONSE_IDENTITY_CHANGED")
                return status,raw
            except Exception:
                return 503,canonical(disposition(recovery["command"],status="unknown",code="LCC_ORIGINAL_RECOVERY_RESPONSE_UNKNOWN"))
        if cached is not None:return 200,cached
        if len(records)==1:
            try:return records[0]["future"].result()
            except Exception:pass
        elif records:
            return 503,canonical(disposition({"request_id":request_id},status="unknown",code="LCC_ORIGINAL_OPERATION_SCOPE_AMBIGUOUS"))
        return 503,canonical(disposition({"request_id":request_id},status="unknown",code="LCC_ORIGINAL_OPERATION_NOT_PUBLISHED"))

    def publish_assessment(self):
        """One bounded current view; invoked only by original serial publication."""
        import hashlib
        from pathlib import Path
        from production_owner_bridge_r1.core import document
        from unified_assessment_r1.assessment_publication import prepare_publication
        from unified_assessment_r1.catalogue.catalogue_provider import load_catalogue
        controller = getattr(self, "_canonical_assessment_controller", None)
        if controller is not None:
            controller._publish_saved_view = self.publish_assessment
        if controller is not None:
            held = getattr(controller, '_held_model_publication', None)
            raw = None if held is not None else controller.publication
            with self._lock:
                if self._assessment_model is held and self._assessment_raw == raw:return
                geometry = dict(controller.geometries) if held is None else None
                accepted_model = controller.model_descriptor()
                # The capture Future can resolve before the outer pipeline publication.
                self._assessment_model = held
                self._assessment_raw = raw
                self._assessment_geometry = geometry
                self._library_descriptor["accepted_model"] = accepted_model
                self._assessment_display = None
            return
        with self._lock:
            collection_raw = self._collection
            lcc_raw = self._pipeline_lcc_reads["results"]
            token = hashlib.sha256(collection_raw).digest() + hashlib.sha256(lcc_raw).digest()
            if token == self._assessment_input_hash:
                return
        catalogue = load_catalogue(Path(__file__).resolve().parents[1] / "unified_assessment_r1/catalogue")
        raw, geometries = prepare_publication(document(collection_raw), document(lcc_raw), catalogue)
        with self._lock:
            self._assessment_raw, self._assessment_geometry, self._assessment_input_hash = raw, geometries, token
            self._assessment_model = None
            self._assessment_display = None

    def _assessment_published_read(self, handler, parsed):
        expected = "127.0.0.1:" + str(self.port)
        if handler.headers.get("Host") != expected or handler.headers.get("Origin") not in (
                None, "http://" + expected, "http://127.0.0.1:44919", "http://127.0.0.1:43808"):
            return handler.reply(403, canonical(unavailable("ASSESSMENT_LOCAL_ORIGIN_REQUIRED")))
        since = re.fullmatch(r'since=([0-9a-f]{64})(&compact=1)?', parsed.query) if parsed.path == '/assessment/display.json' else None
        report = parsed.path == '/assessment/display.json' and parsed.query == 'report=1'
        if handler.command not in ("GET", "HEAD") or (parsed.query and since is None and not report) or parsed.fragment:
            return handler.reply(422, canonical(unavailable("ASSESSMENT_CLOSED_READ_REQUIRED")))
        detail = re.fullmatch(r'/assessment/details/([0-9a-f]{64})\.json', parsed.path)
        with self._lock:
            held = self._assessment_model
            raw, display, geometry = self._assessment_raw, self._assessment_display, self._assessment_geometry
        if held is not None:
            from unified_assessment_r1.assessment_scheduler import DETAIL_MAX_BYTES, DISPLAY_MAX_BYTES, REPORT_MAX_BYTES
            if parsed.path == '/assessment/display.json':
                if report:
                    from unified_assessment_r1.report_overview import report_input
                    raw = canonical(report_input(held.display_header, held.summaries.values()))
                else:
                    raw = held.display(since[1] if since else None, compact=bool(since and since[2]))
                if len(raw) > (REPORT_MAX_BYTES if report else DISPLAY_MAX_BYTES):
                    return handler.reply(503, canonical({'detail': 'UNIFIED_ASSESSMENT_RESPONSE_LIMIT'}))
            elif detail:
                try:
                    raw = held.detail(detail[1])
                except (ValueError, KeyError, OSError, RuntimeError):
                    return handler.reply(503, canonical(unavailable('EXACT_ASSESSMENT_DETAIL_READ_UNCONFIRMED')))
                if raw is None:
                    return handler.reply(404, canonical(unavailable('EXACT_CURRENT_ASSESSMENT_DETAIL_UNAVAILABLE')))
                if len(raw) > DETAIL_MAX_BYTES:
                    return handler.reply(503, canonical(unavailable('EXACT_ASSESSMENT_DETAIL_RESPONSE_LIMIT')))
            elif parsed.path == '/assessment.json':
                try:
                    raw = held.full()
                except (ValueError, KeyError, OSError, RuntimeError):
                    return handler.reply(503, canonical(unavailable('EXACT_ASSESSMENT_FULL_READ_UNCONFIRMED')))
            else:
                match = re.fullmatch(r"/assessment/geometry/([0-9a-f]{64})\.json", parsed.path)
                try:
                    raw = held.geometry.get(match[1]) if match else None
                except (ValueError, KeyError, OSError, RuntimeError):
                    return handler.reply(503, canonical(unavailable('EXACT_ASSESSMENT_GEOMETRY_READ_UNCONFIRMED')))
                if raw is None:
                    return handler.reply(404, canonical(unavailable("EXACT_CURRENT_SNAPSHOT_GEOMETRY_UNAVAILABLE")))
            with self._lock:
                if self._assessment_model is not held:
                    return handler.reply(503, canonical({'detail': 'CURRENT_ASSESSMENT_DISPLAY_CHANGED'}))
            return handler.reply(200, raw)
        if parsed.path == "/assessment/display.json" or detail:
            from unified_assessment_r1.assessment_scheduler import DETAIL_MAX_BYTES, DISPLAY_MAX_BYTES, REPORT_MAX_BYTES, display_publication
            if display is None:
                display = display_publication(raw)
                with self._lock:
                    if self._assessment_raw is not raw:
                        return handler.reply(503, canonical({'detail': 'CURRENT_ASSESSMENT_DISPLAY_CHANGED'}))
                    self._assessment_display = display
            if detail:
                selected = display[1].get(detail[1])
                if selected is None:
                    return handler.reply(404, canonical(unavailable('EXACT_CURRENT_ASSESSMENT_DETAIL_UNAVAILABLE')))
                if len(selected) > DETAIL_MAX_BYTES:
                    return handler.reply(503, canonical(unavailable('EXACT_ASSESSMENT_DETAIL_RESPONSE_LIMIT')))
                return handler.reply(200, selected)
            body = display[0]
            if report:
                from unified_assessment_r1.report_overview import report_input
                header = json.loads(body)
                body = canonical(report_input(header, header.get('component_instances', ())))
            if len(body) > (REPORT_MAX_BYTES if report else DISPLAY_MAX_BYTES):
                return handler.reply(503, canonical({'detail': 'UNIFIED_ASSESSMENT_RESPONSE_LIMIT'}))
            return handler.reply(200, body)
        if parsed.path.startswith('/assessment/details/'):
            return handler.reply(404, canonical(unavailable('EXACT_CURRENT_ASSESSMENT_DETAIL_UNAVAILABLE')))
        if parsed.path == "/assessment.json":
            return handler.reply(200, raw)
        match = re.fullmatch(r"/assessment/geometry/([0-9a-f]{64})\.json", parsed.path)
        raw = geometry.get(match[1]) if match else None
        return handler.reply(200 if raw is not None else 404,
            raw if raw is not None else canonical(unavailable("EXACT_CURRENT_SNAPSHOT_GEOMETRY_UNAVAILABLE")))

    def _canonical_binding_read(self, handler, parsed):
        """Continue the exact retained read; validate again for each consumption."""
        from concurrent.futures import Future
        from production_owner_bridge_r1.core import document
        try:
            expected_host = "127.0.0.1:" + str(self.port)
            need(handler.headers.get("Host") == expected_host and handler.headers.get("Origin") in (
                None, "http://" + expected_host, "http://127.0.0.1:44919", "http://127.0.0.1:43808"),
                "CANONICAL_BINDING_LOCAL_ORIGIN_REQUIRED")
            need(not parsed.query and not parsed.fragment, "CANONICAL_BINDING_CLOSED_READ_ROUTE_REQUIRED")
            instance = self._transport_instance_id
            if handler.command == "GET":
                with self._lock:
                    descriptor=copy.deepcopy(self._library_descriptor)
                    if parsed.path.endswith('/library'):
                        descriptor['hidden_assessment_history'] = self._display_history().get('assessment', [])
                recovery=getattr(self,'original_analysis_recovery',None)
                if parsed.path.endswith('/library') and callable(recovery):
                    descriptor['original_analysis_recovery']=recovery(descriptor.get('assessment_scope'))
                return handler.reply(200, canonical({"schema_version": "mas-canonical-binding-read-owner/1.0",
                    "transport_instance_id": instance, **({**descriptor, "owner_pid": os.getpid()} if parsed.path.endswith("/library") else {})}))
            need(handler.command == "POST", "CANONICAL_BINDING_CLOSED_READ_ROUTE_REQUIRED")
            length = handler.headers.get("Content-Length", "")
            need(handler.headers.get("Transfer-Encoding") is None and length.isdigit() and 0 < int(length) <= 1048576
                and handler.headers.get("Content-Type", "").split(";")[0].strip() == "application/json",
                "CANONICAL_BINDING_BOUNDED_JSON_REQUIRED")
            raw = handler.rfile.read(int(length))
            need(len(raw) == int(length), "CANONICAL_BINDING_COMPLETE_READ_REQUIRED")
            submitted = document(raw)
            action = submitted.get("action")
            need(action in ("submit", "continue", "release"), "CANONICAL_BINDING_READ_ACTION_REQUIRED")
            library=parsed.path.endswith('/library')
            expected = {"action", "request_id", "transport_instance_id", "assessment_scope", 'library_query' if library else 'source_bindings'}
            if action == "continue":
                expected.add("consumption_id")
                need(type(submitted.get("consumption_id")) is str and re.fullmatch(r"[0-9a-f]{32}", submitted["consumption_id"]),
                    "CANONICAL_BINDING_CONSUMPTION_ID_REQUIRED")
            need(set(submitted) == expected and type(submitted.get("request_id")) is str
                and re.fullmatch(r"canonical-binding-read-[0-9a-f]{64}", submitted["request_id"]),
                "CANONICAL_BINDING_CLOSED_READ_COMMAND_REQUIRED")
            need(submitted["transport_instance_id"] == instance,
                "CANONICAL_BINDING_READ_OWNER_EXPIRED_EXPLICIT_FRESH_OPERATION_REQUIRED")
            need(self._pipeline_reason is None, self._pipeline_reason or "MATERIAL_PIPELINE_ROOT_OWNER_POLICY_UNBOUND")
            command = {key: submitted[key] for key in (
                "request_id", "transport_instance_id", "assessment_scope", *(('library_query',) if library else ('source_bindings',)))}
            key = ("pipeline_material_library_read" if library else "pipeline_canonical_bindings_read"), command["request_id"]
            with self._canonical_binding_lock:
                record = self._agent_command_records.get(key)
                if record is None:
                    need(action == "submit", "CANONICAL_BINDING_READ_NOT_RETAINED_EXPLICIT_FRESH_OPERATION_REQUIRED")
                    # Bound retained proofs; disposed entries retain only ordinary
                    # exact-command metadata and a small unavailable Future.
                    active = sum(role == key[0] and not row.get("read_disposed", False)
                                 for (role, _), row in self._agent_command_records.items())
                    need(active < 32, "CANONICAL_BINDING_RETAINED_READ_CAPACITY_RELEASE_REQUIRED")
                    self._queue_agent_command(key[0], command, canonical(command))
                    record = self._agent_command_records[key]
                    record["publication_attempted"] = True  # Read-only, no domain publication.
                need(canonical(record["command"]) == canonical(command), "CANONICAL_BINDING_READ_IDEMPOTENCY_CONFLICT")
                need(not record.get("read_disposed", False), "CANONICAL_BINDING_READ_DISPOSED_EXPLICIT_FRESH_OPERATION_REQUIRED")
                future = record["future"]
                if action == "release":
                    pending = record.get("read_validation")
                    need(future.done() and (pending is None or pending["future"].done()),
                        "CANONICAL_BINDING_READ_IN_FLIGHT_NOT_DISPOSABLE")
                    disposed = Future()
                    disposed.set_result((410, canonical(unavailable("CANONICAL_BINDING_READ_DISPOSED_EXPLICIT_FRESH_OPERATION_REQUIRED"))))
                    record.update(future=disposed, read_disposed=True, read_validation=None)
                    return handler.reply(200, canonical({"status": "released", "request_id": command["request_id"]}))
                pending = {"schema_version": "mas-canonical-binding-read-continuation/1.0", "status": "pending",
                    "request_id": command["request_id"], "transport_instance_id": instance,
                    "reason": "CANONICAL_BINDING_ORIGINAL_READ_CONTINUES", "retry_authorized": False}
                if action == "submit" or not future.done():
                    return handler.reply(202, canonical(pending))
                status, proof_raw = future.result()
                if status != 200:
                    return handler.reply(status, proof_raw)
                validation = record.get("read_validation")
                if validation is not None and validation["consumption_id"] != submitted["consumption_id"]:
                    if not validation["future"].done():
                        return handler.reply(202, canonical(pending))
                    validation = None
                if validation is None:
                    validation = {"consumption_id": submitted["consumption_id"], "future": Future()}
                    self.commands.put_nowait((key[0], {"read_command": command, "proof": document(proof_raw)}, validation["future"]))
                    record["read_validation"] = validation
                if not validation["future"].done():
                    return handler.reply(202, canonical(pending))
                # A subsequent guard invocation uses a fresh consumption ID and
                # a fresh serial current check, never this delivery's proof.
                response = validation["future"].result()
                try:
                    return handler.reply(*response)
                finally:
                    record["read_validation"] = None
        except (ValueError, KeyError, TypeError, queue.Full) as error:
            reason = str(error)
            status = (409 if "CONFLICT" in reason else 410 if any(word in reason for word in ("EXPIRED", "NOT_RETAINED", "DISPOSED"))
                      else 503 if self._pipeline_reason or "CAPACITY" in reason else 422)
            return handler.reply(status, canonical(unavailable(reason)))

    def _canonical_assessment_command(self, handler, parsed):
        from concurrent.futures import Future
        from production_owner_bridge_r1.core import document
        try:
            expected = "127.0.0.1:" + str(self.port)
            need(handler.headers.get("Host") == expected and handler.headers.get("Origin") in (
                None, "http://" + expected, "http://127.0.0.1:44919", "http://127.0.0.1:43808"),
                "CANONICAL_ASSESSMENT_LOCAL_ORIGIN_REQUIRED")
            need(handler.command == "POST" and not parsed.query and not parsed.fragment,
                "CANONICAL_ASSESSMENT_CLOSED_POST_REQUIRED")
            length = handler.headers.get("Content-Length", "")
            limit = NATIVE_CAPTURE_MAX_BYTES if parsed.path in ("/assessment/capture", "/assessment/building-facades/capture") else 16384
            need(handler.headers.get("Transfer-Encoding") is None and length.isdigit() and
                0 < int(length) <= limit and handler.headers.get("Content-Type", "").split(";")[0].strip() == "application/json",
                "CANONICAL_ASSESSMENT_BOUNDED_JSON_REQUIRED")
            raw = handler.rfile.read(int(length))
            need(len(raw) == int(length), "CANONICAL_ASSESSMENT_COMPLETE_COMMAND_REQUIRED")
            command = document(raw)
            need(type(command) is dict and (parsed.path == "/assessment/host-binding" or type(command.get("request_id")) is str),
                "CANONICAL_ASSESSMENT_STABLE_REQUEST_ID_REQUIRED")
            if parsed.path == "/assessment/host-binding":
                read = self._canonical_host_binding_read
                need(callable(read), 'CANONICAL_HOST_ORIGINAL_OWNER_READ_NOT_PUBLISHED')
                return handler.reply(200, canonical(read(command)))
            if parsed.path == "/assessment/scenario":
                scope = self._library_descriptor.get('assessment_scope') or {}
                need(command.get('schema_version') == 'mas-project-assessment-scenario-selection/1.0' and
                    all(command.get(key) == scope.get(key) and scope.get(key) for key in ('project_id','assessment_session_id')),
                    'PROJECT_SCENARIO_CURRENT_TRANSPORT_SCOPE_REQUIRED')
            operation = "unified_assessment_capture" if parsed.path in ("/assessment/capture", "/assessment/building-facades/capture", "/assessment/scenario") else "unified_assessment_analyze"
            if parsed.path in ('/assessment/report', '/assessment/report/read'):
                from unified_assessment_r1.agents.report_task import parse_command
                command = parse_command(command)
                scope = self._library_descriptor.get('assessment_scope') or {}
                need(all(command['source_input_ref']['scope'].get(key) == scope.get(key) and scope.get(key)
                         for key in ('project_id', 'assessment_session_id')), 'REPORT_CURRENT_TRANSPORT_SCOPE_REQUIRED')
                operation = 'unified_assessment_report_read' if parsed.path.endswith('/read') else 'unified_assessment_report'
            if parsed.path == '/assessment/building-facades/publish-saved':
                from unified_assessment_r1.model_acceptance import saved_facade_publication_command, SAVED_FACADE_PUBLICATION_OPERATION
                saved_facade_publication_command(command)
                operation = SAVED_FACADE_PUBLICATION_OPERATION
            if parsed.path == "/assessment/host-binding":
                operation = "unified_assessment_host_binding"
            future = Future()
            self.commands.put_nowait((operation, command, future))
        except (ValueError, KeyError, TypeError, queue.Full) as error:
            return handler.reply(422, canonical(unavailable(str(error))))
        try:
            checkpoint = getattr(future,'saved_facade_checkpoint',None)
            deadline = monotonic() + 45 if checkpoint is not None else None
            response = future.result(timeout=45)
            if checkpoint is not None:
                if not checkpoint.wait(max(0,deadline-monotonic())):raise TimeoutError
                if getattr(future,'saved_facade_checkpoint_failed',False):
                    response=503,canonical({'status':'unknown','request_id':command['request_id'],
                        'reason':'ORIGINAL_SAVED_FACADE_PUBLICATION_CHECKPOINT_UNCONFIRMED','retry_authorized':False})
        except TimeoutError:
            pending = {"schema_version": "mas-canonical-assessment-operation/1.0", "status": "pending",
                "request_id": command.get("request_id"), "reason": "ORIGINAL_OPERATION_CONTINUES_REUSE_EXACT_COMMAND_NO_RECAPTURE"}
            if parsed.path in ('/assessment/scenario','/assessment/building-facades/publish-saved','/assessment/report'):
                import hashlib
                pending['continuation'] = {'endpoint': '/project-lifecycle/operation-read',
                    'expected_owner_pid': os.getpid(), 'expected_owner_session_id': self._transport_instance_id,
                    'operation': operation, 'request_id': command['request_id'],
                    'original_command_sha256': hashlib.sha256(canonical(command)).hexdigest()}
            response = 202, canonical(pending)
        if parsed.path == '/assessment/report' and response[0] != 202:
            import hashlib
            value = json.loads(response[1])
            value['continuation'] = {'endpoint': '/project-lifecycle/operation-read',
                'expected_owner_pid': os.getpid(), 'expected_owner_session_id': self._transport_instance_id,
                'operation': operation, 'request_id': command['request_id'],
                'original_command_sha256': hashlib.sha256(canonical(command)).hexdigest()}
            response = response[0], canonical(value)
        return handler.reply(*response)

    def respond(self, handler):
        parsed = urlsplit(handler.path)
        if parsed.path in ("/canonical-material-bindings/read", "/material-pipeline/library"):
            return self._canonical_binding_read(handler, parsed)
        if parsed.path in ("/assessment/capture", "/assessment/building-facades/capture", "/assessment/scenario", "/assessment/analyze", "/assessment/host-binding",
                           '/assessment/building-facades/publish-saved', '/assessment/report', '/assessment/report/read'):
            return self._canonical_assessment_command(handler, parsed)
        if parsed.path in ("/assessment.json", "/assessment/display.json") or parsed.path.startswith(
                ("/assessment/geometry/", "/assessment/details/")):
            return self._assessment_published_read(handler, parsed)
        if parsed.path not in ("/material-pipeline", "/optimization-runs") and not parsed.path.startswith(
                ("/material-pipeline/", "/optimization-runs/")):
            return super().respond(handler)
        expected_host = "127.0.0.1:" + str(self.port)
        if handler.headers.get("Host") != expected_host or handler.headers.get("Origin") not in (
                None, "http://" + expected_host, "http://127.0.0.1:44919", "http://127.0.0.1:43808"):
            return handler.reply(403, canonical(unavailable("MATERIAL_PIPELINE_LOCAL_ORIGIN_REQUIRED")))
        try:
            need(not parsed.query and not parsed.fragment, "MATERIAL_PIPELINE_CLOSED_ROUTE_REQUIRED")
            parts = [unquote(part) for part in parsed.path.split("/") if part]
            need(all("/" not in part and "\\" not in part and len(part) <= 512 for part in parts),
                 "MATERIAL_PIPELINE_EXACT_ROUTE_ID_REQUIRED")
            if handler.command in ("GET", "HEAD"):
                report_read = len(parts) == 3 and parts[2] == 'report'
                if parts and parts[0] == "optimization-runs" and (len(parts) == 2 or report_read):
                    need(re.fullmatch(r"mas-optimization-run:sha256:[0-9a-f]{64}", parts[1]),
                        "MATERIAL_PIPELINE_EXACT_RUN_ID_REQUIRED")
                    with self._lock:
                        detail = self._pipeline_optimization_details.get(parts[1])
                    if report_read:
                        from unified_assessment_r1.component_report import component_report_view
                        if detail is None or detail.get('details_loaded') is False:
                            status, raw = self._read_saved_optimization(parts[1])
                            if status != 200:
                                return handler.reply(status, raw)
                            detail = json.loads(raw)
                        return handler.reply(200, canonical(component_report_view(detail)))
                    if detail is not None and detail.get('details_loaded') is not False:
                        return handler.reply(200, canonical(detail))
                    return handler.reply(*self._read_saved_optimization(parts[1]))
                if len(parts)==5 and parts[0]=='optimization-runs' and parts[2]=='progress':
                    need(re.fullmatch(r'mas-optimization-run:sha256:[0-9a-f]{64}',parts[1]) and
                         all(re.fullmatch(r'0|[1-9][0-9]{0,8}',item) for item in parts[3:]),'OPTIMIZATION_PROGRESS_ROUTE_REQUIRED')
                    from unified_assessment_r1.optimization_progress import progress_delta
                    revision,offset=int(parts[3]),int(parts[4])
                    with self._lock:
                        value=self._optimization_progress.get(parts[1])
                        delta=progress_delta(value,offset,revision) if value is not None else None
                    if delta is None:
                        status,raw=self._read_saved_optimization(parts[1])
                        if status!=200:return handler.reply(status,raw)
                        with self._lock:
                            value=self._optimization_progress.get(parts[1])
                            delta=progress_delta(value,offset,revision) if value is not None else None
                        if delta is None:return handler.reply(404,canonical({'run_id':parts[1],
                            'status':'unavailable','reason':'OPTIMIZATION_PROGRESS_NOT_PUBLISHED',
                            'read_starts_calculation':False}))
                    return handler.reply(200,canonical(delta))
                with self._lock:
                    if parts == ["optimization-runs"]:
                        hidden = set(self._display_history().get('optimization', ()))
                        return handler.reply(200,canonical({"schema_version":"mas-external-wall-example-runs/1.0",
                            "capabilities":getattr(self,"_example_capabilities",{"enabled":False,"components":[]}),
                            "runs":[row for key, row in self._pipeline_optimization_runs.items()
                                    if key not in hidden],
                            "read_starts_calculation":False}))
                    if len(parts)==3 and parts[:2]==["material-pipeline","lifecycle-cost"] and parts[2] in self._pipeline_lcc_reads:
                        return handler.reply(200,self._pipeline_lcc_reads[parts[2]])
                    if len(parts)==4 and parts[:3]==["material-pipeline","lifecycle-cost","operations"]:
                        from .lcc_contracts_r1 import request_id
                        request_id(parts[3]);return handler.reply(*self._lcc_read_packet(parts[3]))
                    if parts == ["material-pipeline", "data-packages", "capabilities"]:
                        return handler.reply(200, self._pipeline_data_package_capabilities)
                    if len(parts) == 3 and parts[:2] == ["material-pipeline", "data-packages"]:
                        from .user_data_packages_r1 import request_id
                        request_id(parts[2])
                        return handler.reply(*self._data_package_read_packet(parts[2]))
                    if parts == ["material-pipeline", "status"]:
                        return handler.reply(200, self._pipeline_status)
                    if len(parts) == 3 and parts[:2] == ["material-pipeline", "diagnostics"]:
                        need(re.fullmatch(r"[0-9a-f]{64}", parts[2]), "MATERIAL_PIPELINE_EXACT_INPUT_HASH_REQUIRED")
                        raw = self._pipeline_diagnostics.get(parts[2])
                    elif len(parts) == 3 and parts[:2] == ["material-pipeline", "grain-intakes"]:
                        need(re.fullmatch(r"[0-9a-f]{64}", parts[2]), "MATERIAL_GRAIN_EXACT_COMMAND_HASH_REQUIRED")
                        raw = self._pipeline_grain_intakes.get(parts[2])
                    elif len(parts) == 3 and parts[:2] == ["material-pipeline", "portable-preparations"]:
                        need(re.fullmatch(r"[0-9a-f]{64}", parts[2]), "PORTABLE_EXACT_COMMAND_HASH_REQUIRED")
                        raw = self._pipeline_portable_preparations.get(parts[2])
                    elif len(parts) == 3 and parts[:2] == ["material-pipeline", "native-references"]:
                        need(re.fullmatch(r"[0-9a-f]{64}", parts[2]), "NATIVE_REFERENCE_EXACT_COMMAND_HASH_REQUIRED")
                        return handler.reply(*self._native_reference_read_packet(parts[2]))
                    else:
                        raise ValueError("MATERIAL_PIPELINE_READ_ROUTE_REQUIRED")
                    return handler.reply(200 if raw is not None else 404,
                        raw or canonical(unavailable("MATERIAL_PIPELINE_PUBLICATION_NOT_FOUND")))
            need(handler.command == "POST", "MATERIAL_PIPELINE_POST_REQUIRED")
            length = handler.headers.get("Content-Length", "")
            from .user_data_packages_r1 import MAX_UPLOAD_BODY_BYTES
            limit = MAX_UPLOAD_BODY_BYTES if parts == ["material-pipeline", "data-packages"] else 1048576
            need(handler.headers.get("Transfer-Encoding") is None and length.isdigit()
                 and 0 < int(length) <= limit, "MATERIAL_PIPELINE_BOUNDED_JSON_BODY_REQUIRED")
            need(handler.headers.get("Content-Type", "").split(";")[0].strip() == "application/json",
                 "MATERIAL_PIPELINE_JSON_REQUIRED")
            raw = handler.rfile.read(int(length))
            need(len(raw) == int(length), "MATERIAL_PIPELINE_COMPLETE_COMMAND_REQUIRED")
            from production_owner_bridge_r1.core import document
            command = document(raw)
            if parts == ['material-pipeline','data-packages','library','operation']:
                from .api import library_operation_command
                selected = library_operation_command(raw)
                need(command.get('schema_version') == 'mas-shared-library-operation-read/1.2',
                     'EXACT_ORIGINAL_LIBRARY_OPERATION_READ_REQUIRED')
                try:
                    activity = self.commands.activity
                    retained = {'action':'read', 'command':selected, 'operation':'pipeline_library_manage',
                        'expected_owner_pid':os.getpid(), 'expected_owner_session_id':self._transport_instance_id}
                    response = activity.read_operation(retained, read_original=self.read_original_library_operation)
                    if response[0] == 404:
                        response = self.read_original_library_operation(selected)
                    return handler.reply(*response)
                except TimeoutError:
                    from .project_library_lifecycle_r1 import disposition
                    return handler.reply(202, canonical(disposition(selected,status='pending',reason='LIBRARY_ORIGINAL_READ_PENDING')))
            if parts == ["optimization-runs"]:
                return handler.reply(409, canonical(formal_disabled()))
            need(parts in (["optimization-runs","component"],
                           ["optimization-runs","external-wall-example"],
                           ["material-pipeline", "diagnostics", "prepare"],
                           ["material-pipeline", "diagnostics", "save"],
                           ["material-pipeline", "data-packages"],
                           ["material-pipeline", "data-packages", "recover"],
                           ["material-pipeline", "data-packages", "library"],
                           ["material-pipeline", "lifecycle-cost", "events"],
                           ["material-pipeline", "lifecycle-cost", "calculate"],
                           ["material-pipeline", "lifecycle-cost", "recover"],
                           ["material-pipeline", "grain-intakes"],
                           ["material-pipeline", "grain-intakes", "recover"],
                           ["material-pipeline", "native-references"],
                           ["material-pipeline", "portable-preparations"],
                           ["material-pipeline", "portable-preparations", "verify-origin"],
                           ["material-pipeline", "portable-preparations", "release"]),
                 "MATERIAL_PIPELINE_COMMAND_ROUTE_REQUIRED")
            if parts[:2] == ["material-pipeline", "lifecycle-cost"]:
                from .lcc_contracts_r1 import parse_command
                command=parse_command(raw,parts[-1])
            if parts == ["material-pipeline", "data-packages", "library"]:
                from .project_library_lifecycle_r1 import parse_command
                command=parse_command(raw)
            elif parts[:2] == ["material-pipeline", "data-packages"]:
                from .user_data_packages_r1 import parse_command, disposition, document as package_document
                command = parse_command(raw, recover=parts[-1] == "recover")
                capability = package_document(self._pipeline_data_package_capabilities)
                if self._pipeline_reason is not None or not capability.get("recover_available" if parts[-1]=="recover" else "import_available",False):
                    result = disposition(command, status="rejected", reason="USER_DATA_PACKAGE_CURRENT_OWNER_CAPABILITY_UNBOUND")
                    result["registration_status"] = "unavailable"
                    result["missing_requirements"] = [result["reason"]]
                    return handler.reply(503, canonical(result))
            need(self._pipeline_reason is None,
                 self._pipeline_reason or "MATERIAL_PIPELINE_ROOT_OWNER_POLICY_UNBOUND")
            if parts in (["optimization-runs","component"],["optimization-runs","external-wall-example"]) and command.get('schema_version')==OPTIMIZATION_CONTROL_READ_SCHEMA:
                from unified_assessment_r1.component_optimization import parse_selected_command
                need(set(command)=={'schema_version','command'}, 'OPTIMIZATION_EXACT_CONTROL_READ_REQUIRED')
                selected=parse_selected_command(command['command'])
                need(selected['action'] in ('resume','recover') and selected['execution_scope']==
                    ('component' if parts[-1]=='component' else 'external_wall_example'),
                    'OPTIMIZATION_EXACT_CONTROL_READ_REQUIRED')
                return handler.reply(*self.read_optimization_control_refusal(selected))
            if parts == ["optimization-runs", "component"]:
                from unified_assessment_r1.component_optimization import parse_component_command
                if command.get('schema_version') == OPTIMIZATION_START_READ_SCHEMA:
                    need(set(command) == {'schema_version', 'request_id', 'command'}
                        and type(command['request_id']) is str and re.fullmatch(r'[0-9a-f-]{36}', command['request_id']),
                        'OPTIMIZATION_EXACT_START_READ_REQUIRED')
                    observed = parse_component_command(command['command'])
                    need(observed['action'] == 'start', 'OPTIMIZATION_EXACT_START_READ_REQUIRED')
                    operation, queued = OPTIMIZATION_START_READ, command
                else:
                    operation, queued = OPTIMIZATION_COMMAND, parse_component_command(command)
            elif parts == ["optimization-runs","external-wall-example"]:
                from unified_assessment_r1.external_wall_example import parse_command
                operation,queued="external_wall_example_command",parse_command(command)
            elif parts[:2] == ["material-pipeline", "lifecycle-cost"]:
                operation={"events":"pipeline_lcc_events","calculate":"pipeline_lcc_calculate","recover":"pipeline_lcc_recover"}[parts[-1]]
                queued=command
            elif parts == ["material-pipeline", "data-packages", "library"]:
                operation,queued='pipeline_library_manage',command
            elif parts[:2] == ["material-pipeline", "data-packages"]:
                operation = "pipeline_recover_data_package" if parts[-1] == "recover" else "pipeline_import_data_package"
                queued = command
            elif parts == ["material-pipeline", "native-references"]:
                from .native_reference_dispatch_r1 import parse_command, DISPATCH_SCHEMA, OPERATION
                selected = parse_command(raw)
                operation = OPERATION
                queued = {"schema_version": DISPATCH_SCHEMA, "request_id": selected["request_id"],
                          "command_utf8": raw.decode("utf-8")}
            elif parts[:2] == ["material-pipeline", "portable-preparations"]:
                from .portable_preparation_bridge_r1 import parse_command, DISPATCH_SCHEMA
                selected = parse_command(raw)
                action = ("prepare" if len(parts) == 2 else "verify_origin" if parts[-1] == "verify-origin" else "release")
                need(selected["action"] == action, "PORTABLE_EXACT_ROUTE_ACTION_REQUIRED")
                operation = {"prepare": "pipeline_portable_prepare", "verify_origin": "pipeline_portable_verify_origin",
                             "release": "pipeline_portable_release"}[action]
                queued = {"schema_version": DISPATCH_SCHEMA, "request_id": selected["request_id"],
                          "command_utf8": raw.decode("utf-8")}
            elif parts[:2] == ["material-pipeline", "grain-intakes"]:
                # The raw machine command is itself hash-bound by the original
                # Owner. Preserve its UTF-8 bytes through the existing JSON queue
                # envelope; canonical re-encoding would change that identity.
                from .existing_custody_r1 import parse_material_intake_request
                parsed_request = parse_material_intake_request(raw)
                operation = ("pipeline_recover_grain_intake" if parts[-1] == "recover"
                             else "pipeline_intake_grains")
                queued = {"schema_version": "mas-material-grain-owner-dispatch/3.0",
                    "request_id": parsed_request.request_id, "command_utf8": raw.decode("utf-8")}
            else:
                operation = "pipeline_prepare_diagnostic" if parts[-1] == "prepare" else "pipeline_save_diagnostic"
                queued = command
            future = self._queue_agent_command(operation, queued, raw)
        except OptimizationStartNotQueued as error:
            if error.response is not None:
                return handler.reply(*error.response)
            with self._lock:
                unsettled = bool(getattr(self, '_example_capabilities', {}).get('historical_restore_gaps'))
                known = any((value.get('original_command') or {}).get('request_id') == queued['request_id']
                            for value in self._pipeline_optimization_runs.values())
                known = known or (OPTIMIZATION_COMMAND, queued['request_id']) in self._agent_command_records
                result = unavailable(str(error))
                if not known and not unsettled:
                    try:
                        refused = {**result, 'request_id': queued['request_id'], 'search_operation_created': False}
                        self.commands.activity.record_unqueued_optimization_start(queued, (422, canonical(refused)))
                        result = refused
                    except (AttributeError, ValueError, OSError):
                        pass  # A failed handoff cannot establish terminal absence.
            return handler.reply(422, canonical(result))
        except (ValueError, KeyError, TypeError, queue.Full) as error:
            if parsed.path.startswith("/material-pipeline/lifecycle-cost/"):
                from .lcc_contracts_r1 import disposition,reason
                return handler.reply(409 if "CONFLICT" in str(error) else 422,
                    canonical(disposition(locals().get("command"),status="rejected",code=reason(error),no_operation=True)))
            if parsed.path=="/material-pipeline/data-packages/library":
                from .project_library_lifecycle_r1 import disposition,public_reason
                return handler.reply(409 if 'CONFLICT' in str(error) else 503 if self._pipeline_reason else 422,
                    canonical(disposition(command if type(locals().get('command')) is dict else {},status='rejected',reason=public_reason(error),no_operation=True)))
            if parsed.path.startswith("/material-pipeline/data-packages"):
                from .user_data_packages_r1 import disposition
                selected = locals().get("command")
                return handler.reply(409 if "IDEMPOTENCY_CONFLICT" in str(error) else 422,
                    canonical(disposition(selected, status="rejected",
                        reason="USER_DATA_PACKAGE_REQUEST_IDEMPOTENCY_CONFLICT" if "IDEMPOTENCY_CONFLICT" in str(error)
                               else "USER_DATA_PACKAGE_INVALID_REQUEST", no_operation=True)))
            return handler.reply(503 if self._pipeline_reason else
                409 if str(error) == "EIGHT_AGENT_OPERATION_IDEMPOTENCY_CONFLICT" else 422,
                canonical(unavailable(str(error))))
        queued_stop = operation == OPTIMIZATION_COMMAND and queued.get('action') == 'cancel'
        try:
            response = future.result(timeout=0 if queued_stop else 45)
        except TimeoutError:
            if parts[:2] == ["material-pipeline", "lifecycle-cost"]:
                from .lcc_contracts_r1 import disposition
                return handler.reply(202,canonical(disposition(command,status="pending",code="LCC_ORIGINAL_OPERATION_IN_FLIGHT")))
            if parts==["material-pipeline","data-packages","library"]:
                from .project_library_lifecycle_r1 import disposition
                return handler.reply(202,canonical(disposition(command,status='pending',reason='SHARED_LIBRARY_ORIGINAL_OPERATION_IN_FLIGHT')))
            if parts[:2] == ["material-pipeline", "data-packages"]:
                from .user_data_packages_r1 import disposition
                return handler.reply(202, canonical(disposition(command, status="pending",
                    reason="USER_DATA_PACKAGE_ORIGINAL_OPERATION_IN_FLIGHT", no_operation=False)))
            if parts[:2] == ["material-pipeline", "portable-preparations"]:
                import hashlib
                response = 202, canonical({"schema_version": "mas-portable-command-disposition/1.0",
                    "status": "pending", "request_id": command["request_id"],
                    "preparation_id": command["preparation_id"], "command_sha256": hashlib.sha256(raw).hexdigest(),
                    "retry_authorized": False, "reason": "ORIGINAL_OWNER_OPERATION_IN_FLIGHT_DO_NOT_RESUBMIT"})
            elif queued_stop:
                response = 202, canonical({'schema_version': 'mas-pipeline-save-disposition/1.0',
                    'status': 'pending', 'request_id': queued['request_id'], 'run_id': queued['run_id'],
                    'retry_authorized': False, 'reason': 'ORIGINAL_OWNER_OPERATION_IN_FLIGHT_DO_NOT_RESUBMIT'})
            else:
                response = 202, canonical({"schema_version": "mas-pipeline-save-disposition/1.0",
                    "status": "pending", "request_id": command.get("request_id"),
                    "input_sha256": command.get("input_sha256"), "retry_authorized": False,
                    "reason": "ORIGINAL_OWNER_OPERATION_IN_FLIGHT_DO_NOT_RESUBMIT"})
        except Exception:
            if parts==["material-pipeline","data-packages","library"]:
                from .project_library_lifecycle_r1 import disposition
                return handler.reply(503,canonical(disposition(command,status='unknown',reason='SHARED_LIBRARY_ORIGINAL_RESPONSE_UNKNOWN')))
            if parts[:2] != ["material-pipeline", "lifecycle-cost"]:raise
            from .lcc_contracts_r1 import disposition
            return handler.reply(503,canonical(disposition(command,status="unknown",code="LCC_ORIGINAL_OWNER_RESPONSE_UNKNOWN")))
        return handler.reply(*response)


def drain_one_on_owner(*, server, service):
    processed = previous_drain(server=server, service=service)
    pipeline=getattr(service,"pipeline_publication_service",service)
    assessment=pipeline.__dict__.get("canonical_assessment")
    stop_requested=getattr(assessment,"_normal_stop_requested",None)
    if callable(stop_requested) and stop_requested():
        return processed
    changed = service.settle_portable_preparations()
    activity = getattr(server.commands, 'activity', None)
    if activity is not None:
        changed = activity.continue_recovered_reports(pipeline) or changed
    changed = pipeline.continue_report_tasks() or changed
    example=pipeline.__dict__.get("external_wall_example")
    if example is not None:changed=example.tick() or changed
    if processed or changed:
        server.publish_pipeline(service)
        server.release_settled_global_library_records()
    return processed
