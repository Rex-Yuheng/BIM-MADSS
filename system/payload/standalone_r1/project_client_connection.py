"""Shared stdlib project connection used by native Host and its stdio helper."""
from __future__ import annotations
import http.client
import json
import re
import socket
import threading
from urllib.error import URLError
from urllib.parse import urlencode
import uuid
if __package__:
    from .project_clients import SCHEMA, canonical, checked_binding, binding_from_source_identity, require as need
    from .standalone_core import document as strict
else:
    from project_clients import SCHEMA, canonical, checked_binding, binding_from_source_identity, require as need
    from standalone_core import document as strict


def read_expected_client_binding(runtime_root, source_identity):
    if __package__:
        from .installation_instance import read_instance_and_profile
    else:
        from installation_instance import read_instance_and_profile
    instance, profile = read_instance_and_profile(runtime_root, expected_source_identity=source_identity)
    return expected_binding_from_instance(instance, profile, source_identity)


def expected_binding_from_instance(instance, profile, source_identity, *, store_continuity=None, runtime_state=None):
    need(instance.get("source_origin") == source_identity, "CLIENT_PROJECT_EXPECTED_RELEASE_SOURCE_MISMATCH")
    if instance.get("schema_version") in ("mas-installation-instance/1.2", "mas-installation-instance/1.3"):
        if __package__:
            from .installation_instance import read_initialized_project_scope
        else:
            from installation_instance import read_initialized_project_scope
        project = read_initialized_project_scope(instance, profile, instance["root_layout"]["app_root"]["path"],
            store_continuity=store_continuity, runtime_state=runtime_state)
        return binding_from_source_identity(source_identity=instance["source_origin"],
            installation_id=instance["installation_id"], project_id=project["project_id"],
            assessment_session_id=project["scope"]["assessment_session_id"])
    project = profile.get("original_store")
    need(type(project) is dict and type(project.get("scope")) is dict,
         "CLIENT_PROJECT_INSTALLED_PROJECT_PROFILE_REQUIRED")
    scope = project["scope"]
    return binding_from_source_identity(source_identity=instance["source_origin"],
        installation_id=instance["installation_id"], project_id=project.get("project_id"),
        mode_id=scope.get("mode_id"), mode_session_id=scope.get("mode_session_id"))


def _original_start_failure(observation):
    if observation is None or observation.get("state") != "completed" or observation.get("returncode") in (None, 0):
        return None
    message = "Original MAS startup command exited with code " + str(observation["returncode"])
    raw = observation.get("stdout")
    if not isinstance(raw, bytes):
        return message
    try:
        text = raw.decode("utf-8")
        decoder, position = json.JSONDecoder(), 0
        while position < len(text):
            if text[position].isspace():
                position += 1
                continue
            packet, position = decoder.raw_decode(text, position)
            if type(packet) is dict:
                reason = packet.get("reason") if packet.get("status") in ("unavailable", "refused") else (
                    packet.get("last_error") if packet.get("operation") in ("start_refused", "normal_close_blocked") else None)
                if type(reason) is str and reason:
                    return message + ": " + reason
    except (UnicodeError, ValueError):
        pass  # The same retained CLI output remains owned; do not invent a decoded cause.
    return message


class ProjectClientConnection:
    def __init__(self, *, source_identity, expected_binding, host_expectation=None, api_port=44919, ensure_runtime=None,
                 original_control=None, client_kind="dynamo", on_progress=None, on_connection=None, on_native_action=None):
        self.expected_binding = checked_binding(expected_binding)
        need(self.expected_binding["source_origin"] == source_identity,
             "CLIENT_PROJECT_EXPECTED_RELEASE_SOURCE_MISMATCH")
        need(client_kind in ("dynamo", "revit", "mas", "web"), "CLIENT_PROJECT_CLIENT_KIND_REQUIRED")
        self.client_kind = client_kind
        self.native_client = client_kind in ("dynamo", "revit")
        need(type(host_expectation) is dict if self.native_client else host_expectation is None,
             "CLIENT_PROJECT_NATIVE_EXPECTATION_REQUIRED" if self.native_client else "CLIENT_PROJECT_NON_NATIVE_EXPECTATION_FORBIDDEN")
        self.host_expectation = strict(canonical(host_expectation)) if self.native_client else None
        self.installation_id = self.expected_binding["installation_id"]
        self.api_port, self.client_id = api_port, uuid.uuid4().hex
        self.lock = threading.RLock()
        self.receipt, self.channel, self.response, self.observation_socket, self.thread = None, None, None, None, None
        self.closed, self.connected, self.reason = False, False, None
        self.ensure_runtime, self.start_intent = ensure_runtime, None
        self.original_control = original_control
        self.original_control_observation, self.normal_session_ended = None, False
        self.ready = threading.Event()
        self.observer_done = threading.Event()
        self.on_progress = on_progress
        self.on_connection = on_connection
        self.on_native_action = on_native_action
        self.progress_revision = -1
        self.latest_progress = None
        self.latest_history_revision = None
        self.on_display_history = None
        self.observer_stop = threading.Event()
        self.progress_owner = None
        self.observation_reconnects = 0
        self.native_event, self.native_thread = threading.Event(), None
        self.native_pending, self.native_revision = None, 0
        self.model_revision, self.model_ref = 0, None
        self.confirmed_capture_ref = None
        self.model_pending = self.last_model_change = None
        self.capture_generation = None
        self.native_action_availability, self.native_action_outcomes = None, []
        self.native_sending_model = self.release_after_model = False

    def _json(self, route, command=None):
        channel = http.client.HTTPConnection("127.0.0.1", self.api_port, timeout=5)
        try:
            raw = None if command is None else canonical(command)
            channel.request("GET" if raw is None else "POST", "/api/project-clients/" + route,
                            body=raw, headers={"Content-Type": "application/json"})
            response = channel.getresponse()
            raw = response.read(16385)
            need(response.status == 200 and len(raw) <= 16384, "CLIENT_PROJECT_CONNECTION_RESPONSE_UNAVAILABLE")
            return strict(raw)
        finally:
            channel.close()

    def tokens(self):
        return {name: self.receipt[name] for name in ("client_id", "connection_id", "supervisor_session_id")}

    def queue_native_action_update(self, raw):
        need(self.native_client, 'CLIENT_PROJECT_NATIVE_CLIENT_REQUIRED')
        value = strict(str(raw).encode('utf-8'))
        with self.lock:
            if self.closed:
                return
            if value['kind'] == 'availability':
                self.native_action_availability = value
            else:
                need(len(self.native_action_outcomes) < 8, 'NATIVE_ACTION_OUTCOME_OBSERVATION_BUDGET_EXCEEDED')
                self.native_action_outcomes.append(value)
            if self.native_thread is None:
                self.native_thread = threading.Thread(target=self._native_updates,
                    name='MAS native project updates', daemon=True)
                self.native_thread.start()
            self.native_event.set()

    def queue_host_expectation(self, expectation):
        """A UI callback copies identity; one existing-client worker sends it."""
        need(self.native_client, "CLIENT_PROJECT_NATIVE_CLIENT_REQUIRED")
        expectation = strict(canonical(expectation))
        with self.lock:
            need(not self.closed, "CLIENT_PROJECT_ORIGINAL_CONNECTION_CLOSED")
            self.native_revision += 1
            self.native_pending = (self.native_revision, expectation)
            if self.native_thread is None:
                self.native_thread = threading.Thread(target=self._native_updates,
                    name="MAS original connection identity updates", daemon=True)
                self.native_thread.start()
            self.native_event.set()

    def queue_model_change(self, value):
        need(self.native_client, "CLIENT_PROJECT_NATIVE_CLIENT_REQUIRED")
        value = strict(canonical(value))
        need(type(value) is dict and set(value) == {'schema_version','native_document_unique_id','native_revision','change_kind'}
             and value['schema_version'] == 'mas-native-document-change/1.0'
             and value['native_document_unique_id'] == self.host_expectation['native']['document_unique_id']
             and type(value['native_revision']) is int and 0 <= value['native_revision'] <= 9007199254740991
             and value['change_kind'] in ('committed','undo','redo','document_switch'),
             'CLIENT_PROJECT_NATIVE_MODEL_CHANGE_REQUIRED')
        with self.lock:
            need(not self.closed and value['native_revision'] > self.model_revision,
                 'CLIENT_PROJECT_NATIVE_MODEL_CHANGE_REVISION_REQUIRED')
            self.model_revision = value.pop('native_revision')
            value.pop('schema_version')
            self.model_pending = self.last_model_change = {**value,'native_revision':self.model_revision,
                'accepted_model_ref_at_change':strict(canonical(self.model_ref)), 'capture_required':True}
            if self.native_thread is None:
                self.native_thread = threading.Thread(target=self._native_updates,
                    name="MAS original connection identity updates", daemon=True)
                self.native_thread.start()
            self.native_event.set()

    def begin_model_capture(self, request_id):
        with self.lock:
            need(type(request_id) is str and bool(request_id), 'CLIENT_PROJECT_CAPTURE_REQUEST_REQUIRED')
            self.capture_generation = (request_id,self.model_revision)

    def record_model_capture(self, accepted_ref, request_id):
        # Called only after the original native capture receipt is verified.
        with self.lock:
            accepted_ref = strict(canonical(accepted_ref))
            generation = (self.capture_generation[1] if self.capture_generation is not None
                and self.capture_generation[0] == request_id else None)
            self.model_ref = accepted_ref
            self.confirmed_capture_ref = accepted_ref
            if generation is not None and self.model_revision == generation:
                self.model_pending = {'native_document_unique_id':self.host_expectation['native']['document_unique_id'],
                    'native_revision':self.model_revision, 'change_kind':'capture_covered',
                    'accepted_model_ref_at_change':strict(canonical(accepted_ref)), 'capture_required':False}
                # A capture without any preceding edit still uses the existing worker.
                if self.native_thread is None:
                    self.native_thread = threading.Thread(target=self._native_updates,
                        name="MAS original connection identity updates", daemon=True)
                    self.native_thread.start()
                self.native_event.set()
            elif self.last_model_change is not None:
                self.model_pending = self.last_model_change = {**self.last_model_change,
                    'accepted_model_ref_at_change':strict(canonical(accepted_ref))}
                self.native_event.set()

    def _native_updates(self):
        while True:
            self.native_event.wait()
            self.native_event.clear()
            with self.lock:
                if self.closed:
                    return
                pending, self.native_pending = self.native_pending, None
                changed, self.model_pending = self.model_pending, None
                availability, self.native_action_availability = self.native_action_availability, None
                outcomes, self.native_action_outcomes = self.native_action_outcomes, []
                self.native_sending_model = changed is not None
            try:
                if changed is not None:
                    self.wait_connected()
                    self._json('host-update', {**self.tokens(),'model_change':changed})
                if pending is not None:
                    self.update_host_expectation(pending[1], revision=pending[0])
            except (OSError, ValueError, RuntimeError, http.client.HTTPException) as error:
                if not self.closed:
                    self.reason = str(error)
            try:
                for value in outcomes + ([] if availability is None else [availability]):
                    self.wait_connected()
                    self._json('native-outcome', {**self.tokens(),**value})
            except (OSError, ValueError, RuntimeError, http.client.HTTPException) as error:
                if not self.closed:
                    self.reason = str(error)
                    # The supervisor observes the exact delivery as unknown via EOF.
                    # Never send another native command because this reply was lost.
                    with self.lock:
                        if self.observation_socket is not None:
                            try:self.observation_socket.shutdown(2)
                            except OSError:pass
            finally:
                with self.lock:
                    self.native_sending_model = False
                    release = self.release_after_model and self.model_pending is None
                if release:
                    self.release()

    def update_host_expectation(self, expectation, *, revision=None):
        """Update only native identity on this connection; never retry a task."""
        need(self.native_client, "CLIENT_PROJECT_NATIVE_CLIENT_REQUIRED")
        self.wait_connected()
        expectation = strict(canonical(expectation))
        with self.lock:
            need(not self.closed, "CLIENT_PROJECT_ORIGINAL_CONNECTION_CLOSED")
            tokens = self.tokens()
        value = self._json("host-update", {**tokens, "host_expectation": expectation})
        host = value.get("host_binding")
        expected_schema = "mas-canonical-host-project-binding/1.0" if "assessment_session_id" in self.expected_binding else "mas-host-project-binding/1.0"
        need(value.get("schema_version") == SCHEMA and value.get("status") == "host_updated"
             and all(value.get(key) == expected for key, expected in tokens.items())
             and type(host) is dict and host.get("schema_version") == expected_schema
             and host.get("binding") == self.expected_binding
             and host.get("host_expectation") == expectation and host.get("status") in
                ("native_bound", "project_connected_native_unbound")
             and host.get("scientific_input_accepted_by_connection") is False,
             "CLIENT_PROJECT_ORIGINAL_OWNER_NATIVE_EXPECTATION_MISMATCH")
        with self.lock:
            if revision is None or revision == self.native_revision:
                self.host_expectation = expectation
                self.receipt["host_binding"] = host
        return value

    def start(self):
        with self.lock:
            need(self.thread is None and not self.closed, "CLIENT_PROJECT_CONNECTION_ALREADY_STARTED_OR_CLOSED")
            self.thread = threading.Thread(target=self._observe, name="MAS existing project connection", daemon=True)
            self.thread.start()
        return self

    def _wait_for_original_start(self, current):
        identity = (current["session_id"], current["supervisor_pid"])
        # A start owned by this client must still attach/detach after window release.
        wait = self.observer_stop if self.start_intent is None else threading.Event()
        while True:
            need((current.get("session_id"), current.get("supervisor_pid")) == identity,
                 "CLIENT_PROJECT_ORIGINAL_START_SESSION_CHANGED")
            need(current.get("project_clients", {}).get("state") not in
                 ("closing", "close_unconfirmed", "closed") and
                 current.get("operation") != "normal_close_blocked",
                 "CLIENT_PROJECT_ORIGINAL_SESSION_CLOSING_NO_AUTOMATIC_START")
            self.original_control_observation = current
            if current.get("operation") != "prepared" and not current.get("operation", "").startswith("starting_"):
                return True
            self._notify_connection("starting")
            if wait.wait(1):
                return False
            # Observe the same supervisor; a CLI wait deadline is not a failed start.
            current = self.original_control()

    def _observe(self):
        start_observation = None
        retained_start_identity = None
        try:
            try:
                binding = self._json("binding")
            except ConnectionRefusedError:
                absent = True
                if callable(self.original_control):
                    try:
                        self.original_control_observation = self.original_control()
                        absent = False
                    except (FileNotFoundError, ConnectionRefusedError):
                        pass  # The original protected entry still owns its lock/protection gate.
                    except URLError as error:
                        if not isinstance(error.reason, ConnectionRefusedError):
                            raise
                    # Timeouts, malformed records and other unknown observations
                    # escape without interpreting API unavailability as absence.
                if not absent:
                    if not self._wait_for_original_start(self.original_control_observation):
                        return
                else:
                    with self.lock:
                        if self.closed:
                            return
                        need(callable(self.ensure_runtime), "CLIENT_PROJECT_ORIGINAL_START_ENTRY_UNAVAILABLE")
                        self.start_intent = self.ensure_runtime(self.client_id)
                    # Retain and observe the same original start even after UI
                    # release. If it completes, attach/detach below arms the
                    # original last-client grace instead of orphaning startup.
                    while True:
                        observation = self.start_intent.observe(timeout=1)
                        if observation["state"] == "completed":
                            need(observation["output_error"] is None and observation["stdout_eof"] is True,
                                 "CLIENT_PROJECT_ORIGINAL_START_OUTCOME_UNKNOWN")
                            start_observation = observation
                            break
                    if self.client_kind == "mas":
                        failure = _original_start_failure(start_observation)
                        need(failure is None, failure)
                        value = strict(start_observation['stdout'])
                        need(start_observation['returncode'] == 0 and type(value) is dict
                             and value.get('operation') == 'running'
                             and type(value.get('session_id')) is str and re.fullmatch(r'[0-9a-f]{32}', value['session_id'])
                             and type(value.get('supervisor_pid')) is int and value['supervisor_pid'] > 0,
                             'CLIENT_PROJECT_EXACT_RETAINED_START_OUTCOME_REQUIRED')
                        retained_start_identity = value['session_id'], value['supervisor_pid']
                # Even a CLI observation timeout/nonzero exit may leave the
                # sole original supervisor running. Query it, never replay start.
                try:
                    if start_observation is not None and callable(self.original_control):
                        original = self.original_control()
                        if retained_start_identity is not None:
                            need((original.get('session_id'), original.get('supervisor_pid')) == retained_start_identity,
                                 'CLIENT_PROJECT_ORIGINAL_START_SESSION_CHANGED')
                        if not self._wait_for_original_start(original):
                            return
                    binding = self._json("binding")
                except (OSError, ValueError, RuntimeError, http.client.HTTPException) as error:
                    original = _original_start_failure(start_observation)
                    if original is not None:
                        raise RuntimeError(original + "; subsequent connection read: " + str(error)) from error
                    raise
            need(binding.get("status") == "available", "CLIENT_PROJECT_ORIGINAL_SESSION_UNAVAILABLE_OR_CLOSING")
            need(binding.get("binding") == self.expected_binding,
                 "CLIENT_PROJECT_EXPECTED_INSTALLATION_PROJECT_MODE_SESSION_MISMATCH")
            if callable(self.original_control):
                current = self.original_control()
                observed = self.original_control_observation
                if self.client_kind == "mas" and observed is not None:
                    need((current.get('session_id'), current.get('supervisor_pid')) ==
                         (observed.get('session_id'), observed.get('supervisor_pid')),
                         'CLIENT_PROJECT_ORIGINAL_START_SESSION_CHANGED')
                need(type(current) is dict and current.get("session_id") == binding.get("supervisor_session_id"),
                     "CLIENT_PROJECT_ORIGINAL_CONTROL_SESSION_MISMATCH")
                self.original_control_observation = current
            attach = {"binding": self.expected_binding, "client_id": self.client_id,
                "client_kind": self.client_kind, "supervisor_session_id": binding["supervisor_session_id"]}
            if self.native_client:
                attach["host_expectation"] = self.host_expectation
            receipt = self._json("attach", attach)
            need(receipt.get("status") == "attached" and receipt.get("client_id") == self.client_id
                 and receipt.get("binding") == self.expected_binding
                 and receipt.get("supervisor_session_id") == binding["supervisor_session_id"],
                 "CLIENT_PROJECT_ATTACH_IDENTITY_MISMATCH")
            host = receipt.get("host_binding")
            expected_schema = "mas-canonical-host-project-binding/1.0" if "assessment_session_id" in self.expected_binding else "mas-host-project-binding/1.0"
            need((type(host) is dict and host.get("schema_version") == expected_schema
                 and host.get("status") in ("native_bound", "project_connected_native_unbound")
                 and host.get("binding") == self.expected_binding and host.get("host_expectation") == self.host_expectation
                 and host.get("scientific_input_accepted_by_connection") is False) if self.native_client else host is None,
                 "CLIENT_PROJECT_ORIGINAL_OWNER_NATIVE_EXPECTATION_MISMATCH")
            with self.lock:
                self.receipt = receipt
                accepted=(host or {}).get('accepted_model_ref')
                if accepted is not None and (not self.native_client or
                        accepted['scope'].get('native_document_unique_id') != self.host_expectation['native']['document_unique_id']):
                    accepted=None
                self.model_ref = strict(canonical(accepted))
                if self.model_pending is not None and self.model_pending['accepted_model_ref_at_change'] is None:
                    self.model_pending = self.last_model_change = {**self.model_pending,
                        'accepted_model_ref_at_change':strict(canonical(self.model_ref)), 'capture_required':True}
                if self.closed:
                    return
            self._observe_original_stream()
        except (OSError, ValueError, RuntimeError, http.client.HTTPException) as error:
            if not self.closed:
                self.reason = str(error)
        finally:
            self.connected = False
            self.observer_done.set()
            self.ready.set()
            self._notify_connection("closed" if self.closed or self.normal_session_ended else "unavailable")
            if self.receipt is not None:
                try:
                    self._json("detach", self.tokens())
                except (OSError, ValueError, http.client.HTTPException):
                    pass  # The API/supervisor still observes the original EOF.

    def _notify_connection(self, state):
        if self.on_connection is not None:
            self.on_connection(state, self.reason)

    def _observe_original_stream(self):
        attempt = 0
        while not self.closed:
            channel = http.client.HTTPConnection("127.0.0.1", self.api_port, timeout=15)
            with self.lock:
                if self.closed:
                    return
                self.channel = channel
                self.ready.clear()
            try:
                query = {**self.tokens(), 'after_progress_revision': str(self.progress_revision),
                         'after_model_revision': '0'}
                channel.request("GET", "/api/project-clients/observe?" + urlencode(query),
                                headers={"Accept": "text/event-stream"})
                with self.lock:
                    self.observation_socket = channel.sock
                    if self.closed:
                        return
                response = channel.getresponse()
                if response.status == 503:
                    raise OSError('CLIENT_PROJECT_OBSERVATION_TRANSPORT_UNAVAILABLE')
                need(response.status == 200 and response.headers.get_content_type() == "text/event-stream",
                     "CLIENT_PROJECT_OBSERVATION_UNAVAILABLE")
                self.response = response
                event, observing = None, False
                while not self.closed:
                    line = response.readline(65601)
                    if not line:
                        break
                    need(len(line) <= (65600 if event == b'native_action' else 16392), "CLIENT_PROJECT_OBSERVATION_TOO_LARGE")
                    if line.startswith(b'event: '):
                        need(event is None, 'CLIENT_PROJECT_SINGLE_NOTIFICATION_EVENT_REQUIRED')
                        event = line[7:].strip()
                    if line.startswith(b"data: "):
                        value = strict(line[6:])
                        if event == b'shutdown':
                            need(value == {'status': 'original_session_ended'}, 'CLIENT_PROJECT_SHUTDOWN_REQUIRED')
                            self.normal_session_ended = True
                            self.reason = 'CLIENT_PROJECT_ORIGINAL_SESSION_ENDED_NO_WORK_REPLAYED'
                            return
                        if event == b'unavailable':
                            break
                        if event == b'refused':
                            raise ValueError('CLIENT_PROJECT_ORIGINAL_OBSERVATION_REFUSED_NO_RESTART')
                        if event == b'native_action':
                            need(observing and self.native_client and
                                 value.get('schema_version') == 'mas-native-desktop-action/1.0'
                                 and value.get('connection_id') == self.receipt['connection_id']
                                 and value.get('supervisor_session_id') == self.receipt['supervisor_session_id']
                                 and value.get('document_unique_id') == self.host_expectation['native']['document_unique_id'],
                                 'CLIENT_PROJECT_EXACT_NATIVE_COMMAND_REQUIRED')
                            accepted = self.on_native_action is not None and self.on_native_action(value)
                            if not accepted:
                                self.queue_native_action_update(json.dumps(dict(kind='outcome',command_id=value['command_id'],
                                    status='not_started',message='Original document bridge unavailable.',
                                    result=None,observation_request_id=None)))
                            continue
                        if event in (b'progress', b'model_changed', b'display_history'):
                            need(observing and value.get('binding') == self.expected_binding
                                 and value.get('supervisor_session_id') == self.receipt['supervisor_session_id'],
                                 'CLIENT_PROJECT_NOTIFICATION_IDENTITY_MISMATCH')
                            if event == b'display_history':
                                revision = value.get('revision')
                                need(type(revision) is str and re.fullmatch(r'[0-9a-f]{64}', revision),
                                     'CLIENT_PROJECT_DISPLAY_REVISION_REQUIRED')
                                with self.lock:
                                    self.latest_history_revision = revision
                                    callback = self.on_display_history
                                if callback is not None:
                                    callback(revision)
                            elif event == b'progress':
                                need(value.get('schema_version') == 'mas-project-progress-notification/1.0'
                                     and value.get('starts_calculation') is False
                                     and type(value.get('notification_revision')) is int
                                     and 0 <= value['notification_revision'] <= 9007199254740991
                                     and type(value.get('owner_pid')) is int and value['owner_pid'] > 0
                                     and type(value.get('owner_session_id')) is str
                                     and re.fullmatch(r'[0-9a-f]{32}', value['owner_session_id']),
                                     'CLIENT_PROJECT_TYPED_PROGRESS_REQUIRED')
                                owner = (value['owner_pid'], value['owner_session_id'])
                                need(self.progress_owner is None or self.progress_owner == owner,
                                     'CLIENT_PROJECT_ORIGINAL_PROGRESS_OWNER_CHANGED')
                                self.progress_owner = owner
                                if value['notification_revision'] > self.progress_revision:
                                    self.progress_revision = value['notification_revision']
                                    self.latest_progress = value
                                    if self.on_progress is not None:
                                        self.on_progress(value)
                        else:
                            need(event is None and value.get('schema_version') == SCHEMA
                                 and value.get("status") == "observing" and all(value.get(key) == expected
                                 for key, expected in self.tokens().items()), "CLIENT_PROJECT_OBSERVATION_IDENTITY_MISMATCH")
                            observing, self.connected = True, True
                            self.reason = None
                            self._notify_connection("connected")
                            attempt = 0
                            self.ready.set()
                    if line in (b'\n', b'\r\n'):
                        event = None
            except (OSError, http.client.HTTPException) as error:
                if not self.closed:
                    self.reason = str(error)
            finally:
                with self.lock:
                    self.connected = False
                    self.ready.clear()
                    if self.response is not None:
                        self.response.close()
                        self.response = None
                    channel.close()
                    self.channel, self.observation_socket = None, None
            if not self.closed:
                self._notify_connection("reconnecting")
                self.observation_reconnects += 1
                if self.observer_stop.wait((1, 2, 5, 10)[min(attempt, 3)]):
                    return
                attempt += 1

    def wait_connected(self):
        """Join this original connection/start intent; never retry a business task."""
        while not self.connected:
            need(not self.observer_done.is_set(), self.reason or "CLIENT_PROJECT_ORIGINAL_CONNECTION_CLOSED")
            need(not self.closed and self.thread is not None and self.thread.is_alive(),
                 self.reason or "CLIENT_PROJECT_ORIGINAL_CONNECTION_UNAVAILABLE")
            self.ready.wait(timeout=1)
        return self

    def release(self):
        """Lightweight native callback: no HTTP request or join on the UI thread."""
        with self.lock:
            if not self.closed and (self.model_pending is not None or self.native_sending_model):
                self.release_after_model = True
                self.native_event.set()
                return
            self.closed, self.connected = True, False
            self.native_event.set()
            self.observer_stop.set()
            if self.observation_socket is not None:
                try:
                    self.observation_socket.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def close(self):
        self.release()
        if self.thread is not None:
            self.thread.join(timeout=6)
        if self.native_thread is not None:
            self.native_thread.join(timeout=6)
        started = None if self.start_intent is None else self.start_intent.observe(timeout=0)
        return {"connection_closed": (self.thread is None or not self.thread.is_alive())
                    and (self.native_thread is None or not self.native_thread.is_alive()),
                "client_id": self.client_id, "reason": self.reason, "work_cancelled": False,
                "automatic_reconnect_or_restart": False,
                "observation_only_reconnect": self.observation_reconnects > 0,
                "observation_reconnects": self.observation_reconnects,
                "normal_session_ended": self.normal_session_ended,
                "original_start_observation": None if started is None else {key: started[key] for key in
                    ("state", "returncode", "stdout_eof", "output_error", "same_retained_Popen", "forced", "process_creation")},
                "Store_calls": 0, "Host_writes": 0}

    def wait_closed(self):
        """Retain Source custody while the same original workers finish."""
        self.release()
        for thread in (self.thread, self.native_thread):
            if thread is not None:
                thread.join()
        return self.close()

