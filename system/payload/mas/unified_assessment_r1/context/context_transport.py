"""Project input messages on the original serial queue and HTTP publication."""
from concurrent.futures import Future
import queue
import re
import threading
import copy
import gzip
from urllib.parse import urlsplit

from .project_context import SCHEMA, ProjectContextEntry, canonical, digest, document, need

READ_PATH = "/project-data/context.json"
SAVE_PATH = "/project-data/context/save"
SAVE_OPERATION = "unified_project_context_save"
SELECT_SNAPSHOT = "unified_assessment_select_saved_snapshot"
SELECT_SNAPSHOT_SCHEMA = "mas-select-saved-assessment-snapshot/1.0"
READ_ROLE_HISTORY = 'unified_assessment_read_saved_role_history'
READ_ROLE_HISTORY_SCHEMA = 'mas-read-saved-role-history/1.0'
READ_SCIENTIFIC_EVIDENCE = 'unified_assessment_read_saved_scientific_evidence'
READ_SCIENTIFIC_EVIDENCE_SCHEMA = 'mas-read-saved-scientific-evidence/1.0'
CLEAR_HISTORY = 'clear_project_run_history'
CLEAR_HISTORY_SCHEMA = 'mas-clear-run-history/2.0'
MAX_CONTEXT_COMMAND_BYTES = 8 * 1024 * 1024


def unavailable(reason, **extra):
    return {"schema_version": SCHEMA, "status": "unavailable", "reason": reason,
            "read_starts_calculation": False, **extra}


class ProjectDataOwnerService:
    def __init__(self, *, original, original_entry, admission, assessment_session_id):
        need(threading.current_thread() is threading.main_thread(), "ORIGINAL_OWNER_THREAD_REQUIRED")
        self.original = original
        from ..building_scaffold import validate_selected_kit
        self.project_context_entry = ProjectContextEntry(original_entry=original_entry, admission=admission,
            assessment_session_id=assessment_session_id, validate_scaffold_kit=lambda ref: validate_selected_kit(original, ref),
            validate_event_scope=self._validate_event_scope, validate_source_choices=self._validate_source_choices,
            validate_scaffold_events=self._validate_scaffold_events)
        self.project_data_context = self.project_context_entry.restore()
        self.project_data_context["building_quantity_publication"] = self.project_context_entry.building_quantity_publication()
        original.publish_building_quantity = self.publish_building_quantity
        original.publish_assessment_scenario = self.publish_assessment_scenario
        self._restore_scenario()

    def _validate_event_scope(self, value):
        from ..lifecycle_event_scope import validate_current
        validate_current(getattr(self.original, "canonical_assessment", None), value)

    def _validate_source_choices(self, value):
        from ..project_source_choices import validate_current
        validate_current(getattr(self.original, 'canonical_assessment', None), value)

    def _validate_scaffold_events(self, value):
        from ..building_scaffold import validate_scaffold_event_selection
        validate_scaffold_event_selection(self.original, value)

    def publish_building_quantity(self, quantity_ref, native_capture_ref):
        from ..building_scaffold import validate_building_quantity_publication
        value = validate_building_quantity_publication(self.original, quantity_ref, native_capture_ref)
        saved = self.project_context_entry.publish_building_quantity(value)
        self.project_data_context = {**self.project_data_context,
            "building_quantity_publication": self.project_context_entry.building_quantity_publication()}
        controller = getattr(self.original, "canonical_assessment", None)
        if controller is not None:
            controller.project_context_entry = self.project_context_entry
            controller.context_view = self.project_data_context
        return saved

    def _restore_scenario(self):
        scenario = self.project_context_entry.assessment_scenario()
        self.project_data_context = {**self.project_data_context, "assessment_scenario": scenario,
            "assessment_scenario_adoption_ref": copy.deepcopy(scenario["adoption_ref"]) if scenario else None}
        controller = getattr(self.original, "canonical_assessment", None)
        if controller is not None:
            controller.project_context_entry = self.project_context_entry
            controller.context_view = self.project_data_context
            from ..model_acceptance import refresh_project_inputs
            refresh_project_inputs(controller)
            self.project_data_context = controller.context_view

    def publish_assessment_scenario(self, adoption_ref):
        from ..project_scenario import validate_project_scenario_adoption
        value = validate_project_scenario_adoption(self.original, adoption_ref)
        saved = self.project_context_entry.publish_assessment_scenario(value)
        self._restore_scenario()
        return saved

    def __getattr__(self, name):
        return getattr(self.original, name)

    def handle(self, operation, payload):
        if operation == CLEAR_HISTORY:
            requested = False
            try:
                entry = self.project_context_entry
                need(type(payload) is dict and set(payload) == {'schema_version','scope','request_id',
                    'project_id','assessment_session_id','retire_assessment'} and payload['schema_version'] == CLEAR_HISTORY_SCHEMA
                    and payload['scope'] == 'all_projects' and (payload['retire_assessment'] is None or
                    type(payload['retire_assessment']) is dict and set(payload['retire_assessment']) ==
                    {'request_id','command_sha256','operation_key'})
                    and payload['project_id'] == entry.original.project['project_id']
                    and payload['assessment_session_id'] == entry.session_id
                    and isinstance(payload['request_id'],str) and re.fullmatch('[a-f0-9]{32}',payload['request_id']),
                    'EXACT_RUN_HISTORY_CLEAR_COMMAND_REQUIRED')
                entry._permission(CLEAR_HISTORY)
                entry.original._same_owner()
                controller = self.original.canonical_assessment
                optimizer = getattr(self.original,'external_wall_example',None)
                need(getattr(controller,'_model_analysis_batch',None) is None and
                     (optimizer is None or not (optimizer.active or optimizer.driver._futures
                      or optimizer.component_driver._futures)), 'RUN_HISTORY_OWNER_BUSY')
                requested = True
                receipt, changed = controller.run_history_activity.clear_run_history(payload,controller.entry.namespace,self.original)
                if not changed:
                    return 200, canonical({'schema_version':SCHEMA,'status':'cleared','receipt':receipt})
                controller.reload_after_history_clear(receipt['command_sha256'])
                if optimizer is not None:
                    optimizer.saved_runs.clear()
                    optimizer.progress.clear()
                    optimizer._progress_states.clear()
                    optimizer._progress_bundles.clear()
                    optimizer._progress_batches.clear()
                    optimizer._cap_model=optimizer._cap_value=None
                    optimizer._capabilities_key=optimizer._capabilities_value=None
                    optimizer.restore_gaps.clear()
                for name in ('public_runs','public_optimization_runs'):
                    publication = getattr(self.original,name,None)
                    if isinstance(publication,dict):
                        publication.clear()
                return 200, canonical({'schema_version':SCHEMA,'status':'cleared','receipt':receipt})
            except (ValueError,TypeError,KeyError,OSError) as error:
                reason = str(error)
                if not requested or reason in ('RUN_HISTORY_OWNER_BUSY','RUN_HISTORY_REQUEST_CHANGED','RUN_HISTORY_ORIGINAL_STORE_REQUIRED','RUN_HISTORY_UNCONFIRMED_SELECTION_CHANGED'):
                    return 409,canonical(unavailable(reason,clear_not_started=True,request_id=payload.get('request_id') if isinstance(payload,dict) else None))
                return 409,canonical(unavailable(reason))
        if operation == READ_SCIENTIFIC_EVIDENCE:
            try:
                owner = getattr(self.original, 'canonical_assessment', None)
                need(owner is not None, 'SCIENTIFIC_EVIDENCE_ORIGINAL_OWNER_REQUIRED')
                from ..domain_execution import read_saved_scientific_evidence
                evidence = read_saved_scientific_evidence(owner, payload)
                return 200, canonical({'schema_version': SCHEMA, 'status': 'saved_scientific_evidence',
                    'evidence': evidence, 'read_starts_calculation': False})
            except (ValueError, TypeError, KeyError) as error:
                return 409, canonical(unavailable(str(error)))
        if operation == READ_ROLE_HISTORY:
            try:
                owner = getattr(self.original, 'canonical_assessment', None)
                need(owner is not None and type(payload) is dict
                     and set(payload) == {'schema_version', 'agent_run_ref', 'accepted_model_ref', 'instance_id'}
                     and payload['schema_version'] == READ_ROLE_HISTORY_SCHEMA
                     and type(payload['agent_run_ref']) is dict and type(payload['instance_id']) is str,
                     'EXACT_CURRENT_ROLE_DISPLAY_REQUIRED')
                from ..path_b import read_role_display_history
                events = read_role_display_history(owner, payload['agent_run_ref'], payload['accepted_model_ref'],
                                                   payload['instance_id'])
                return 200, canonical({'schema_version': SCHEMA, 'status': 'saved_role_history', 'events': events,
                                       'agent_run_ref': payload['agent_run_ref'], 'read_starts_calculation': False})
            except (ValueError, TypeError, KeyError) as error:
                return 409, canonical(unavailable(str(error)))
        if operation == SELECT_SNAPSHOT:
            try:
                owner = getattr(self.original, 'canonical_assessment', None)
                fields = {'schema_version', 'saved_snapshot'}
                need(owner is not None and type(payload) is dict
                     and set(payload) in (fields, fields | {'read_request_id'})
                     and payload['schema_version'] == SELECT_SNAPSHOT_SCHEMA
                     and ('read_request_id' not in payload or type(payload['read_request_id']) is str
                          and re.fullmatch('[a-f0-9]{32}', payload['read_request_id']) is not None),
                     'EXACT_SAVED_ASSESSMENT_SELECTION_REQUIRED')
                locator = owner.select_saved_snapshot(payload['saved_snapshot'])
                return 200, canonical({'schema_version': SCHEMA, 'status': 'saved_snapshot_selected',
                                       'saved_snapshot': locator, 'read_starts_calculation': False,
                                       **({'read_request_id': payload['read_request_id']} if 'read_request_id' in payload else {})})
            except ValueError as error:
                return 409, canonical(unavailable(str(error)))
        if operation != SAVE_OPERATION:
            return self.original.handle(operation, payload)
        self.project_data_context = self.project_context_entry.save(payload)
        self._restore_scenario()
        self.project_data_context["building_quantity_publication"] = self.project_context_entry.building_quantity_publication()
        return 200, canonical(self.project_data_context)


def transport_factory(original_transport):
    class ProjectDataHttpServer(original_transport):
        def __init__(self):
            super().__init__()
            self.project_context_publication_id = self._transport_instance_id
            self._project_data_context = canonical(unavailable("PROJECT_CONTEXT_NOT_PUBLISHED"))
            self._project_data_context_gzip = gzip.compress(self._project_data_context, mtime=0)

        def publish_project_context(self, value):
            raw = canonical(value)
            compressed = gzip.compress(raw, compresslevel=1, mtime=0)
            # Compression belongs to publication, never to each client observation.
            with self._lock:
                self._project_data_context, self._project_data_context_gzip = raw, compressed

        def respond(self, handler):
            route = urlsplit(handler.path)
            if route.path not in (READ_PATH, SAVE_PATH):
                return super().respond(handler)
            expected = "127.0.0.1:" + str(self.port)
            if handler.headers.get("Host") != expected or handler.headers.get("Origin") not in (
                    None, "http://" + expected, "http://127.0.0.1:44919", "http://127.0.0.1:43808"):
                return handler.reply(403, canonical(unavailable("PROJECT_CONTEXT_LOCAL_ORIGIN_REQUIRED")))
            if route.query or route.fragment:
                return handler.reply(422, canonical(unavailable("PROJECT_CONTEXT_CLOSED_ROUTE_REQUIRED")))
            if route.path == READ_PATH:
                if handler.command not in ("GET", "HEAD"):
                    return handler.reply(405, canonical(unavailable("PROJECT_CONTEXT_METHOD_REFUSED")))
                compressed = handler.headers.get("Accept-Encoding") == "gzip"
                with self._lock:
                    raw = self._project_data_context_gzip if compressed else self._project_data_context
                if compressed:
                    return handler.reply(200, raw, content_encoding="gzip")
                return handler.reply(200, raw)
            if handler.command != "POST":
                return handler.reply(405, canonical(unavailable("PROJECT_CONTEXT_METHOD_REFUSED")))
            try:
                length = handler.headers.get("Content-Length", "")
                need(handler.headers.get("Transfer-Encoding") is None and length.isdigit() and
                     0 < int(length) <= MAX_CONTEXT_COMMAND_BYTES, "PROJECT_CONTEXT_BOUNDED_COMMAND_REQUIRED")
                need(handler.headers.get("Content-Type", "").split(";")[0].strip() == "application/json",
                     "PROJECT_CONTEXT_JSON_REQUIRED")
                raw = handler.rfile.read(int(length))
                need(len(raw) == int(length), "PROJECT_CONTEXT_COMPLETE_BODY_REQUIRED")
                payload = document(raw)
                need(type(payload) is dict, "PROJECT_CONTEXT_OBJECT_REQUIRED")
            except (ValueError, TypeError) as error:
                return handler.reply(422, canonical(unavailable(str(error))))
            future = Future()
            operation = SAVE_OPERATION
            if payload.get('schema_version') == SELECT_SNAPSHOT_SCHEMA:
                operation = SELECT_SNAPSHOT
                if 'read_request_id' in payload and (type(payload['read_request_id']) is not str
                        or re.fullmatch('[a-f0-9]{32}', payload['read_request_id']) is None):
                    return handler.reply(422, canonical(unavailable('EXACT_SAVED_SNAPSHOT_READ_REQUEST_REQUIRED')))
            elif payload.get('schema_version') == READ_ROLE_HISTORY_SCHEMA:
                operation = READ_ROLE_HISTORY
            elif payload.get('schema_version') == READ_SCIENTIFIC_EVIDENCE_SCHEMA:
                operation = READ_SCIENTIFIC_EVIDENCE
            elif payload.get('schema_version') == CLEAR_HISTORY_SCHEMA:
                operation = CLEAR_HISTORY
            try:
                existing_read = self.commands.put_nowait((operation, payload, future))
                if operation == SELECT_SNAPSHOT and existing_read is not None:
                    future = existing_read
            except queue.Full as error:
                return handler.reply(503, canonical(unavailable(str(error) or "ORIGINAL_OWNER_QUEUE_BUSY")))
            try:
                response = future.result(timeout=45)
            except TimeoutError:
                response = 202, canonical({"schema_version": SCHEMA, "status": "pending",
                    "request_id": payload.get("request_id"), "reason": "ORIGINAL_OPERATION_CONTINUES_READ_BEFORE_RETRY",
                    **({"read_request_id": payload['read_request_id'],
                        "read_sequence": future.saved_snapshot_read_sequence} if operation == SELECT_SNAPSHOT
                       and 'read_request_id' in payload else {})})
            return handler.reply(*response)
    return ProjectDataHttpServer


def publish_context(server, service):
    """Called by the existing serial drain after save and during startup restore."""
    owner = getattr(service.pipeline_publication_service, "canonical_assessment", None)
    pending_selection = getattr(owner, '_publish_selected_project_context', False)
    installed = getattr(getattr(getattr(owner, 'service', None), 'pipeline_authority', None),
                        '_installed_runtime', None)
    if pending_selection and installed is not None:
        need(getattr(installed, '_library_read_scope', None) is None,
             'PROJECT_CONTEXT_SELECTION_REQUIRES_FRESH_PUBLICATION_SCOPE')
        from normal_entry_pool_bridge_r1 import protected_admission_replay
        # Option builders consult the current Owner view while assembling it.
        previous = owner.context_view
        try:
            with protected_admission_replay(), installed.library_read_scope():
                value = _project_context_view(service, owner)
        finally:
            owner.context_view = previous
    else:
        value = _project_context_view(service, owner)
    service.project_data_context = value
    entry = getattr(service, "project_context_entry", None)
    outcome = getattr(entry, "last_save_outcome", None)
    if outcome is not None:
        value = {**value, "last_save_outcome": {**copy.deepcopy(outcome),
            "transport_instance_id": server.project_context_publication_id}}
    if pending_selection and owner is not None:
        # A selected view is ready before its callback can consume the pending flag.
        owner.context_view = service.project_data_context
    server.publish_project_context(value)
    refresh = getattr(owner, "refresh_model_publication", None)
    if callable(refresh):
        refresh()
    if pending_selection:
        owner._publish_selected_project_context = False


def _project_context_view(service, owner):
    if owner is not None:
        from ..model_acceptance import refresh_project_inputs
        owner.context_view = service.project_data_context
        refresh_project_inputs(owner)
        value = owner.context_view
    else:
        value = service.project_data_context
    from ..building_scaffold import building_scaffold_options
    publication = service.project_context_entry.building_quantity_publication()
    options = building_scaffold_options(service.pipeline_publication_service,
        building_quantity_ref=publication["building_quantity_ref"] if publication else None)
    if publication is not None and publication["building_quantity_ref"] is None:
        options = {**options, "building_quantity": {**options["building_quantity"],
            "status": publication["status"], "reason_codes": copy.deepcopy(publication["reason_codes"]),
            "native_capture_ref": copy.deepcopy(publication["native_capture_ref"])}}
    quantity = options["building_quantity"]
    if quantity["status"] == "available":
        from ..unified_assessment import _display
        options = {**options, "building_quantity": {**quantity,
            "display_value": _display(quantity["area_lexeme"], "ENV"), "display_unit": quantity["unit"]}}
    from ..project_scenario import project_scenario_options
    scenario = service.project_context_entry.assessment_scenario()
    from ..lifecycle_event_scope import model_options
    event_options = model_options(getattr(service.pipeline_publication_service, "canonical_assessment", None))
    from ..project_source_choices import model_options as source_options
    source_choices = source_options(getattr(service.pipeline_publication_service, 'canonical_assessment', None))
    return {**value, "lifecycle_event_scope_options": event_options, "building_quantity_publication": publication,
        "building_scaffold_options": options, "assessment_scenario": scenario,
        "assessment_scenario_adoption_ref": copy.deepcopy(scenario["adoption_ref"]) if scenario else None,
        "assessment_scenario_options": project_scenario_options(service.pipeline_publication_service),
        "source_preparation_options": source_choices}


def complete_save(server, service, payload, error, *, context_published=False):
    """Publish the original entry's proof even when other read projections fail."""
    outcome = service.project_context_entry.last_save_outcome
    need(type(outcome) is dict and outcome["request_id"] == payload.get("request_id")
         and outcome["command_sha256"] == digest(payload), "PROJECT_CONTEXT_OUTCOME_BINDING_CHANGED")
    outcome["transport_instance_id"] = server.project_context_publication_id
    outcome["publication_status"] = "failed" if error else "published"
    outcome["publication_error"] = str(error) if error else None
    # Keep the saved revision separate from the last operation's disposition.
    try:
        if context_published and error is None:
            # The same serial drain just published these exact options. Only
            # the completion receipt changed; no Store operation intervenes.
            server.publish_project_context({**service.project_data_context,
                                            "last_save_outcome": copy.deepcopy(outcome)})
        else:
            publish_context(server, service)
    except Exception as publication_error:
        outcome["publication_status"] = "failed"
        if outcome["publication_error"] is None:
            outcome["publication_error"] = str(publication_error)
        else:
            outcome["secondary_publication_error"] = str(publication_error)
        if error is None:
            error = publication_error
    value = {**service.project_data_context, "last_save_outcome": copy.deepcopy(outcome)}
    status = 200 if outcome["status"] == "saved" and error is None else 503
    if outcome["status"] == "not_saved":
        status = 409 if any(word in (outcome["reason"] or "") for word in ("CHANGED", "CONFLICT")) else 422
    return status, canonical(value)
