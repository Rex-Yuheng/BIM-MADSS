"""Use the selected existing listener/queue; GET only copies published bytes."""
from concurrent.futures import Future
import json
import queue
from urllib.parse import urlsplit
from new_model_eco_execution_r1.transport import CurrentDesignECOHttpServer
from .contracts import canonical, command, unavailable


class DemoContextHttpServer(CurrentDesignECOHttpServer):
    def __init__(self):
        super().__init__()
        self._demo_raw = canonical(unavailable("CURRENT_DEMO_CONTEXT_NOT_PUBLISHED"))

    def publish_context(self, value):
        with self._lock:
            self._demo_raw = canonical(value)

    def respond(self, handler):
        parsed = urlsplit(handler.path)
        if parsed.path not in ("/project-context-demo.json", "/project-context-demo/save"):
            return super().respond(handler)
        expected_host = "127.0.0.1:" + str(self.port)
        if handler.headers.get("Host") != expected_host or handler.headers.get("Origin") not in (
                None, "http://" + expected_host, "http://127.0.0.1:44919", "http://127.0.0.1:43808"):
            return handler.reply(403, canonical(unavailable("DEMO_CONTEXT_EXACT_LOCAL_ORIGIN_REQUIRED")))
        if parsed.query or parsed.fragment:
            return handler.reply(422, canonical(unavailable("DEMO_CONTEXT_CLOSED_ROUTE_REQUIRED")))
        if parsed.path == "/project-context-demo.json":
            if handler.command not in ("GET", "HEAD"):
                return handler.reply(405, canonical(unavailable("DEMO_CONTEXT_METHOD_NOT_ALLOWED")))
            with self._lock:
                raw = self._demo_raw
            from .contracts import document
            return handler.reply(200 if document(raw)["status"] in ("saved", "restored", "pending") else 503, raw)
        if handler.command != "POST":
            return handler.reply(405, canonical(unavailable("DEMO_CONTEXT_METHOD_NOT_ALLOWED")))
        try:
            length = handler.headers.get("Content-Length", "")
            from .contracts import need
            need(handler.headers.get("Transfer-Encoding") is None and length.isdigit() and 0 < int(length) <= 16384,
                 "DEMO_CONTEXT_BOUNDED_COMMAND_REQUIRED")
            need(handler.headers.get("Content-Type", "").split(";")[0].strip() == "application/json", "DEMO_CONTEXT_JSON_REQUIRED")
            raw = handler.rfile.read(int(length))
            need(len(raw) == int(length), "DEMO_CONTEXT_COMPLETE_COMMAND_REQUIRED")
            cmd = command(raw)
        except (ValueError, TypeError, KeyError) as error:
            return handler.reply(422, canonical(unavailable(str(error))))
        future = Future()
        try:
            self.commands.put_nowait(("demo_context_save", cmd, future))
        except queue.Full:
            return handler.reply(503, canonical(unavailable("DEMO_CONTEXT_OWNER_QUEUE_BUSY")))
        try:
            response = future.result(timeout=45)
        except TimeoutError:
            response = 202, canonical({**unavailable("DEMO_CONTEXT_IN_FLIGHT_POLL_GET_WITHOUT_NEW_POST"), "status": "pending"})
        return handler.reply(*response)


def drain_one_on_owner(*, server, service):
    try:
        operation, payload, future = server.commands.get_nowait()
    except queue.Empty:
        return False
    command_error = None
    handle_returned = False
    context_published = False
    try:
        response = service.handle(operation, payload)
        handle_returned = True
        publish_packages = getattr(server, 'publish_package_command', None)
        if not callable(publish_packages) or not publish_packages(service, operation, payload, response):
            from normal_entry_pool_bridge_r1 import protected_admission_replay
            # Only publication reads share facts; the command and Store effects end above.
            with protected_admission_replay():
                server.publish_collection(canonical(service.read_collection()))
                legacy_context = getattr(service, "context_value", None)
                if legacy_context is not None:
                    server.publish_context(legacy_context)
                if getattr(service, "project_data_context", None) is not None:
                    from unified_assessment_r1.context.context_transport import publish_context
                    publish_context(server, service)
                    context_published = True
                controller = getattr(service, "canonical_assessment", None)
                if controller is not None:
                    controller.context_view = getattr(service, "project_data_context", None)
                    server.publish_assessment()
    except Exception as error:
        command_error = error
        if operation == 'canonical_optimization_assess_batch':
            from discrete_optimization_r1.contracts import batch_failure, exact_batch_failure
            # Keep the first owning refusal. Publication failure after a save
            # cannot turn the batch into a pre-claim refusal.
            if not (handle_returned and response[0] != 200
                    and exact_batch_failure(payload, json.loads(response[1]))):
                response = 503, canonical(batch_failure(payload,error,'transport_response_unknown'))
        elif operation == "demo_context_save":
            response = 409 if "CHANGED" in str(error) or "CONFLICT" in str(error) else 503, canonical(unavailable(str(error)))
        elif operation == 'unified_assessment_saved_facade_publication':
            from unified_assessment_r1.model_acceptance import saved_facade_publication_result_matches, digest, SAVED_FACADE_PUBLICATION_RETURN
            try:
                status, raw = response if handle_returned else (503,b'null')
                value = json.loads(raw)
            except (TypeError,ValueError):
                status, value = 503,None
            if saved_facade_publication_result_matches(payload,value,status):
                response = status,canonical({**value,'follow_up_pending':{'transport_publication':str(error)}})
            else:
                response = 503,canonical({'schema_version':SAVED_FACADE_PUBLICATION_RETURN,'status':'PUBLICATION_UNKNOWN',
                    'request_id':payload['request_id'],'original_command_sha256':digest(payload),'reason':str(error),
                    'accepted_model_ref':payload['accepted_model_ref'],'native_bim_ref':payload['native_capture_ref'],
                    'building_quantity_ref':payload['quantity_ref'],'retry_authorized':False})
        elif operation == 'unified_assessment_capture' and type(payload) is dict and payload.get('schema_version') in (
                'mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1'):
            from unified_assessment_r1.model_acceptance import REPLY, digest
            value = None
            if handle_returned:
                try:
                    if response[0] == 200:
                        value = json.loads(response[1])
                except (IndexError, KeyError, TypeError, ValueError):
                    pass  # A malformed handler response still resolves the original Future.
            if (type(value) is dict and value.get('schema_version') == REPLY and value.get('status') == 'MODEL_ACCEPTED'
                    and value.get('original_store_persisted') is True and value.get('request_id') == payload.get('request_id')
                    and value.get('original_command_sha256') == digest(payload)):
                value.setdefault('follow_up_pending', {})['transport_publication'] = str(error)
                response = 200, canonical(value)
            else:
                response = 503, canonical({'schema_version': 'mas-canonical-model-capture-disposition/1.0',
                    'status': 'OUTCOME_UNKNOWN', 'request_id': payload.get('request_id'),
                    'original_command_sha256': digest(payload), 'reason': str(error) or type(error).__name__, 'retry_authorized': False})
        else:
            from new_model_eco_execution_r1.transport import unavailable as old_unavailable
            response = 503, old_unavailable(payload.get("wall_unique_id") if type(payload) is dict else None, str(error))
    if operation == "unified_project_context_save" and getattr(service, "project_context_entry", None) is not None:
        from unified_assessment_r1.context.context_transport import complete_save
        response = complete_save(server, service, payload, command_error if handle_returned else None,
                                context_published=context_published)
    if not future.cancelled():
        future.set_result(response)
    return True
