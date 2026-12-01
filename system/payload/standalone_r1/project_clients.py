"""Project-use connections held by the existing supervisor, without a Store.

An attached client is a resource-use observation, never scientific or execution
authority. Only the original supervisor loop may take the idle close handoff.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
import uuid

SCHEMA = "mas-project-client-lifecycle/1.0"
SAFETY_SCHEMA = "mas-project-idle-safety/1.0"
GRACE_SECONDS = 30.0
_ID = re.compile(r"[A-Za-z0-9_.:-]{1,200}\Z")
_TOKEN = re.compile(r"[0-9a-f]{32}\Z")
_COUNTERS = ("active_tasks", "queued_tasks", "unresolved_operations", "pending_saves", "unknown_writes")


def display_history(work_root, project_id):
    path = work_root / 'desktop/run-history-visibility.json'
    try:
        policy = json.loads(path.read_bytes())
    except FileNotFoundError:
        return {}
    require(policy.get('schema_version') == 'mas-run-history-visibility/1.0'
            and type(policy.get('projects')) is dict, 'PROJECT_DISPLAY_HISTORY_INVALID')
    rows = policy['projects'].get(project_id, {})
    require(type(rows) is dict and all(k in ('assessment','optimization') and type(v) is list
            and all(type(identity) is str for identity in v) for k,v in rows.items()),
            'PROJECT_DISPLAY_HISTORY_INVALID')
    return rows


def assessment_history_revision(rows):
    hidden = rows.get('assessment', [])
    return hashlib.sha256(canonical(hidden)).hexdigest() if hidden else None


def committed_clear_revision(db):
    from standalone_r1 import runtime_state
    receipt = runtime_state._read(db, 'mas_run_history_clear_v1', 'current')
    if receipt is None:
        return None
    require(receipt.get('status') == 'cleared' and receipt.get('scope') == 'all_projects'
            and receipt.get('original_store_persisted') is True, 'RUN_HISTORY_RECEIPT_INVALID')
    return receipt['command_sha256']


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def _native_action_scope(action, value):
    require(type(value) is dict, 'NATIVE_ACTION_PARAMETERS_REQUIRED')
    if action == 'preview_scope':
        require(set(value) == {'scope_kind','inventory_source'}
                and value['scope_kind'] in ('selected_elements','entire_building')
                and (value['inventory_source'] == 'selection' or
                     value['scope_kind'] == 'selected_elements' and value['inventory_source'] == 'document_exterior_walls' or
                     value['scope_kind'] == 'entire_building' and value['inventory_source'] == 'document_inventory'),
                'NATIVE_ACTION_EXACT_SCOPE_PREVIEW_REQUIRED')
        return value['scope_kind']
    if action == 'preview_facades':
        require(not value or value == {'inventory_source':'document_inventory'},
                'NATIVE_FACADE_EXACT_INVENTORY_CHOICE_REQUIRED')
        return 'building_facades'
    require(action in ('capture_model','capture_facades') and type(value.get('preview_command_id')) is str
            and _TOKEN.fullmatch(value['preview_command_id']), 'NATIVE_ACTION_EXPLICIT_CAPTURE_AND_PREVIEW_REQUIRED')
    if action == 'capture_model':
        require(set(value) == {'preview_command_id','confirmed_building','floor_functions'}
                and type(value['confirmed_building']) is bool and type(value['floor_functions']) is dict
                and len(value['floor_functions']) <= 512
                and all(_ID.fullmatch(key) and type(item) is str and _ID.fullmatch(item)
                        for key,item in value['floor_functions'].items()),
                'NATIVE_ACTION_EXACT_MODEL_SCOPE_CONFIRMATION_REQUIRED')
        return 'selected_elements'
    fields = {'preview_command_id','confirmed_complete','independent_selected_wall'}
    require(set(value) in (fields, fields | {'facade_measurement_method'})
            and value['confirmed_complete'] is True and type(value['independent_selected_wall']) is bool,
            'NATIVE_ACTION_EXACT_FACADE_SCOPE_CONFIRMATION_REQUIRED')
    if 'facade_measurement_method' in value:
        require(value['facade_measurement_method'] in ('gross_native_facade_work_envelope/1.0',
                    'native_level_constrained_facade_work_envelope/1.0')
                and value['independent_selected_wall'] is False, 'NATIVE_ACTION_EXACT_FACADE_MEASUREMENT_METHOD_REQUIRED')
    return 'building_facades'


def checked_observation(command):
    tokens = {"client_id", "connection_id", "supervisor_session_id"}
    cursors = {"after_progress_revision", "after_model_revision"}
    require(type(command) is dict and set(command) in (tokens, tokens | cursors),
            "PROJECT_CLIENT_EXACT_OBSERVATION_QUERY_REQUIRED")
    require(all(type(command[key]) is str and _TOKEN.fullmatch(command[key]) for key in tokens),
            "PROJECT_CLIENT_EXACT_CONNECTION_REQUIRED")
    values = [-1, 0]
    if cursors <= set(command):
        values = []
        for key, minimum in (("after_progress_revision", -1), ("after_model_revision", 0)):
            raw = command[key]
            require(type(raw) is str and re.fullmatch(r"-1|0|[1-9][0-9]{0,15}", raw)
                    and minimum <= int(raw) <= 9007199254740991,
                    "PROJECT_CLIENT_BOUNDED_OBSERVATION_CURSOR_REQUIRED")
            values.append(int(raw))
    return {key: command[key] for key in tokens}, values


def checked_binding(value):
    current = type(value) is dict and set(value) == {"installation_id", "source_origin", "project_id", "assessment_session_id"}
    require(type(value) is dict and (current or set(value) == {"installation_id", "source_origin", "project_id", "mode_id", "mode_session_id"}),
            "PROJECT_CLIENT_EXACT_BINDING_REQUIRED")
    require(type(value["installation_id"]) is str, "PROJECT_CLIENT_INSTALLATION_INSTANCE_REQUIRED")
    try:
        identifier = uuid.UUID(value["installation_id"])
    except (ValueError, AttributeError) as error:
        raise ValueError("PROJECT_CLIENT_INSTALLATION_INSTANCE_REQUIRED") from error
    require(identifier.version == 4 and str(identifier) == value["installation_id"],
            "PROJECT_CLIENT_INSTALLATION_INSTANCE_REQUIRED")
    checked_source_identity(value["source_origin"])
    require(type(value["project_id"]) is str and _ID.fullmatch(value["project_id"]),
            "PROJECT_CLIENT_ORIGINAL_PROJECT_ID_REQUIRED")
    if current:
        require(type(value["assessment_session_id"]) is str and _ID.fullmatch(value["assessment_session_id"]),
                "PROJECT_CLIENT_ASSESSMENT_SESSION_REQUIRED")
    else:
        require(value["mode_id"] in ("material_mode", "component_mode"), "PROJECT_CLIENT_MODE_REQUIRED")
        require(type(value["mode_session_id"]) is str and _ID.fullmatch(value["mode_session_id"]),
                "PROJECT_CLIENT_MODE_SESSION_REQUIRED")
    return {**value, "source_origin": dict(value["source_origin"])}


def checked_source_identity(source_identity):
    require(type(source_identity) is dict and set(source_identity) == {"commit", "tree", "members_sha256"}
            and all(type(source_identity[key]) is str and re.fullmatch(pattern, source_identity[key])
                    for key, pattern in (("commit", r"[0-9a-f]{40}"), ("tree", r"[0-9a-f]{40}"),
                                         ("members_sha256", r"[0-9a-f]{64}"))),
            "PROJECT_CLIENT_EXACT_SELECTED_SOURCE_IDENTITY_REQUIRED")
    return dict(source_identity)


def binding_from_source_identity(*, source_identity, installation_id, project_id, mode_id=None, mode_session_id=None,
                                 assessment_session_id=None):
    """Keep installed instance, selected Source and RunContext identities apart."""
    if assessment_session_id is not None:
        require(mode_id is None and mode_session_id is None, "PROJECT_CLIENT_MIXED_SESSION_BINDING_REFUSED")
        return checked_binding({"installation_id": installation_id, "source_origin": checked_source_identity(source_identity),
                                "project_id": project_id, "assessment_session_id": assessment_session_id})
    return checked_binding({"installation_id": installation_id,
                            "source_origin": checked_source_identity(source_identity),
                            "project_id": project_id, "mode_id": mode_id, "mode_session_id": mode_session_id})


class ProjectClients:
    def __init__(self, *, binding, session_id, fixture_only=False, clock=time.monotonic):
        self.binding = checked_binding(binding)
        require(type(session_id) is str and _TOKEN.fullmatch(session_id), "PROJECT_CLIENT_SUPERVISOR_SESSION_REQUIRED")
        self.session_id, self.fixture_only, self.clock = session_id, fixture_only, clock
        self.condition = threading.Condition(threading.RLock())
        self.clients = {}
        self.native_actions = {}
        self.revision, self.ever_attached = 0, False
        self.idle_since, self.close_state, self.last_reason = None, "waiting_for_first_client", None
        self.owner_identity, self.quiesced, self.quiesce_unknown, self.retry_at = None, False, False, None
        self.safety, self.quiesce, self.resume, self.expected_owner_pid = None, None, None, None
        self.host_binding = None
        self.model_notice = None
        self.model_notice_revision = 0
        self.read_progress = None
        self.read_history_revision = None
        self._progress_lock = threading.Lock()
        self._progress_read_at = -float('inf')
        self._progress_view = None
        self._owner_progress_revision = -1
        self._progress_notice_revision = 0
        self._progress_payload = None

    def native_connection_view(self):
        with self.condition:
            documents = []
            for row in self.clients.values():
                native = row.get('native_document')
                if not native or row['observation_id'] is None or row.get('native_action_ready') is None:
                    continue
                required = bool(row.get('model_change', {}).get('capture_required', row['native_capture_required']))
                action = row.get('current_native_action')
                documents.append({**native, 'connection_id': row['connection_id'],
                    **({'document_title': row['document_title']} if row.get('document_title') else {}),
                  'capture_required': required, 'action_revision': row['native_revision'],
                  'display_history_ack': row.get('display_history_ack'),
                    'action_ready': row['native_action_ready'] and (action is None or action['status'] in ('completed','refused')),
                    'native_action_status': None if action is None else action['status']})
            return {'state': 'disconnected' if not documents else 'connected' if len(documents) == 1 else 'ambiguous',
                    'documents': documents, 'connection_revision': self.revision}

    def native_action(self, command, *, _follow_notice=None):
        with self.condition:
            require(type(command) is dict, 'NATIVE_ACTION_OBJECT_REQUIRED')
            if not command:
                return {**self.native_connection_view(), 'supervisor_session_id': self.session_id}
            identifiers = {'connection_id','command_id'}
            submission = identifiers | {'action_revision','action','parameters'}
            require(set(command) in (identifiers,submission)
                    and all(type(command[name]) is str and _TOKEN.fullmatch(command[name]) for name in identifiers),
                    'NATIVE_ACTION_EXACT_CONNECTION_AND_COMMAND_REQUIRED')
            key = (command['connection_id'],command['command_id'])
            known = self.native_actions.get(key)
            if known is not None:
                require(set(command) == identifiers or known['command'] == command, 'NATIVE_ACTION_COMMAND_ID_CONFLICT')
                return self._native_action_view(known)
            require(set(command) == submission, 'NATIVE_ACTION_ORIGINAL_OUTCOME_UNAVAILABLE')
            if (_follow_notice is not None and command['action']=='preview_scope'
                    and command['parameters']=={'follow_model':_follow_notice['accepted_model_ref_at_change']}):
                scope='selected_elements'
            else:
                scope = _native_action_scope(command['action'], command['parameters'])
            row = next((row for row in self.clients.values() if row['connection_id'] == key[0]), None)
            require(row is not None and row.get('native_action_ready') is True and row['observation_id'] is not None
                    and self.close_state == 'in_use',
                    'NATIVE_ACTION_EXACT_ACTIVE_CONNECTION_REQUIRED')
            previous = row.get('current_native_action')
            require(previous is None or previous['status'] in ('completed','refused'),
                    'NATIVE_ACTION_ORIGINAL_OUTCOME_PENDING')
            require(type(command['action_revision']) is int and command['action_revision'] == row['native_revision'],
                    'NATIVE_ACTION_TARGET_CHANGED_REFRESH_PREVIEW')
            if command['action'] in ('capture_model','capture_facades'):
                preview = self.native_actions.get((key[0],command['parameters']['preview_command_id']))
                expected = 'preview_scope' if command['action'] == 'capture_model' else 'preview_facades'
                require(preview is not None and preview['command']['action'] == expected and preview['status'] == 'completed'
                        and preview['command']['action_revision'] == command['action_revision']
                        and (preview['result'] or {}).get('status') == 'available', 'NATIVE_ACTION_EXACT_CURRENT_PREVIEW_REQUIRED')
                scope = (preview['result']['scope_kind'] if _follow_notice is not None else preview['scope'])
            if len(self.native_actions) >= 16:
                expired = next((identity for identity, value in self.native_actions.items()
                    if value['status'] in ('completed','refused')), None)
                require(expired is not None, 'NATIVE_ACTION_ORIGINAL_OUTCOMES_REQUIRE_SETTLEMENT')
                self.native_actions.pop(expired)
            known = {'command':json.loads(canonical(command)), 'scope':scope,
                'document_unique_id':row['native_document_unique_id'], 'native_revision':row['native_revision'],
                'status':'queued', 'message':None, 'result':None, 'observation_request_id':None}
            self.native_actions[key] = row['current_native_action'] = known
            self._changed()
            return self._native_action_view(known)

    def _native_action_view(self, known):
        return {**{key:known['command'][key] for key in ('connection_id','command_id','action_revision','action')},
            **{key:known[key] for key in ('document_unique_id','status','message','result','observation_request_id')},
            'schema_version':'mas-native-desktop-action/1.0', 'supervisor_session_id':self.session_id}

    def native_action_event(self, command, observation_id):
        key, token = self._tokens(command)
        with self.condition:
            row = self.clients.get(key)
            if row is None or row['connection_id'] != token or row['observation_id'] != observation_id:
                return None
            self._advance_model_sync(row)
            current = row.get('current_native_action')
            if current is None or current['status'] != 'queued':
                return None
            current['status'] = 'dispatched'
            self._changed()
            return {**current['command'], **{name:current[name] for name in ('document_unique_id','scope','native_revision')},
                'schema_version':'mas-native-desktop-action/1.0','supervisor_session_id':self.session_id}

    def _advance_model_sync(self,row):
        """Consume a committed edit on the native stream. UI reads never enqueue work."""
        notice=row.get('model_change') or {}
        if (not row.get('native_action_ready') or self.close_state!='in_use' or not notice.get('capture_required')
                or notice.get('change_kind') not in ('committed','redo','undo') or not notice.get('accepted_model_ref_at_change')):
            return
        current=row.get('current_native_action')
        if current and current['status'] not in ('completed','refused'):
            return
        rev=notice['native_revision']
        sync=row.get('snapshot_sync')
        if sync and sync['revision']==rev and sync['ref']==notice['accepted_model_ref_at_change']:
            if sync['stage']!='preview' or not current or current['command']['command_id']!=sync['command_id']:
                return
            result=current.get('result') or {}
            if (current['status']!='completed' or result.get('status')!='available'
                    or current['native_revision']!=row['native_revision']
                    or any(item.get('floor_function_options') and not item.get('selected_function')
                           for item in result.get('objects',[]))):
                sync['stage']='review_required'
                return
            params={'preview_command_id':sync['command_id'],'confirmed_building':result['scope_kind']=='entire_building',
                    'floor_functions':{}}
            action='capture_model'
        else:
            if row.get('sync_after',0)>self.clock():return
            if (current and current['status']=='completed' and current['command']['action'].startswith('preview_')
                    and current['native_revision'] == row['native_revision']
                    and (not sync or current['command']['command_id']!=sync['command_id'])):
                return
            action='preview_scope'
            params={'follow_model':notice['accepted_model_ref_at_change']}
        command_id=uuid.uuid4().hex
        command={'action':action,'action_revision':row['native_revision'],'connection_id':row['connection_id'],
                 'command_id':command_id,'parameters':params}
        self.native_action(command,_follow_notice=notice)
        row['snapshot_sync']={'revision':rev,'ref':notice['accepted_model_ref_at_change'],
            'command_id':command_id,'stage':'preview' if action=='preview_scope' else 'capture'}

    def native_action_update(self, command):
        tokens = {'client_id','connection_id','supervisor_session_id'}
        require(type(command) is dict and tokens <= set(command), 'NATIVE_ACTION_EXACT_HOST_CONNECTION_REQUIRED')
        key, token = self._tokens({name:command[name] for name in tokens})
        update = {name:value for name,value in command.items() if name not in tokens}
        with self.condition:
            row = self.clients.get(key)
            require(row is not None and row['connection_id'] == token and row['client_kind'] in ('dynamo','revit'),
                    'NATIVE_ACTION_EXACT_HOST_CONNECTION_REQUIRED')
            if update.get('kind') == 'display_history_ack':
                require(set(update) == {'kind','revision'} and type(update['revision']) is str
                        and re.fullmatch(r'[0-9a-f]{64}', update['revision']),
                        'NATIVE_DISPLAY_HISTORY_REVISION_REQUIRED')
                row['display_history_ack'] = update['revision']
            elif update.get('kind') == 'availability':
                fields = {'kind','action_revision','action_ready'}
                title = update.get('document_title')
                require(set(update) in (fields, fields | {'document_title'})
                    and type(update['action_revision']) is int and row.get('native_revision',0) <= update['action_revision'] <= 9007199254740991
                    and type(update['action_ready']) is bool, 'NATIVE_ACTION_HOST_REVISION_ROLLBACK')
                if 'document_title' in update:
                    require(type(title) is str and 0 < len(title) <= 512 and title == ' '.join(title.split())
                            and all(ord(char) >= 32 for char in title), 'NATIVE_ACTION_DISPLAY_TITLE_REQUIRED')
                    row['document_title'] = title
                row.update(native_revision=update['action_revision'],native_action_ready=update['action_ready'])
            else:
                fields = {'kind','command_id','status','message','result','observation_request_id'}
                current = row.get('current_native_action')
                require(set(update) == fields and update['kind'] == 'outcome' and current is not None
                        and current['command']['command_id'] == update['command_id']
                        and current['status'] in ('dispatched','running','unknown')
                        and update['status'] in ('running','unknown','completed','not_started')
                        and type(update['message']) is str and len(update['message']) <= 12000
                        and (update['result'] is None or (update['status']=='completed' and type(update['result']) is dict))
                        and (update['observation_request_id'] is None or type(update['observation_request_id']) is str
                             and 0 < len(update['observation_request_id']) <= 200),
                        'NATIVE_ACTION_OUTCOME_IDENTITY_OR_STATE_REQUIRED')
                if current['status']=='unknown' and update['status']=='running':
                    return {'status':'observed', 'supervisor_session_id':self.session_id}
                current.update({name:update[name] for name in fields-{'kind','command_id','status'}},
                    status='refused' if update['status']=='not_started' else update['status'])
            self._changed()
            return {'status':'observed', 'supervisor_session_id':self.session_id}


    def progress_event(self, command, observation_id, after_revision):
        """One coalesced lightweight Owner observation shared by all UI clients."""
        if not self.current(command, observation_id) or not callable(self.read_progress):
            return None
        with self._progress_lock:
            if self.clock() - self._progress_read_at >= 1:
                value = self.read_progress()
                require(type(value) is dict and value.get('schema_version') == 'mas-owner-progress/1.0'
                        and value.get('starts_calculation') is False, 'PROJECT_CLIENT_OWNER_PROGRESS_REQUIRED')
                self._check_owner({'schema_version': SAFETY_SCHEMA, 'owner_pid': value['owner_pid'],
                                  'transport_instance_id': value['transport_instance_id']})
                require(type(value.get('revision')) is int and 0 <= value['revision'] <= 9007199254740991,
                        'PROJECT_CLIENT_PROGRESS_REVISION_REQUIRED')
                require(value['revision'] >= self._owner_progress_revision,
                        'PROJECT_CLIENT_PROGRESS_REVISION_REGRESSED')
                self._progress_view = {'schema_version': 'mas-project-progress-notification/1.0',
                    'binding': dict(self.binding), 'supervisor_session_id': self.session_id,
                    'notification_revision': value['revision'],
                    'owner_pid': value['owner_pid'], 'owner_session_id': value['transport_instance_id'],
                    **{key: value.get(key) for key in ('analysis', 'publication', 'optimization', 'operations')},
                    'starts_calculation': False}
                self._progress_read_at = self.clock()
                self._owner_progress_revision = value['revision']
            value = self._progress_view
            if value is None: return None
            payload = {**value, 'native_connection': self.native_connection_view()}
            payload.pop('notification_revision', None)
            # Large publications travel by their exact formal reference, not an
            # unbounded instance list inside the small progress transport.
            if len(canonical({**payload, 'notification_revision': 9007199254740991})) > 16384:
                publication = payload.get('publication')
                if type(publication) is dict and publication.get('changed_instances'):
                    payload['publication'] = {**publication, 'changed_instances': [], 'full_refresh': True}
            require(len(canonical({**payload, 'notification_revision': 9007199254740991})) <= 16384,
                    'PROJECT_CLIENT_PROGRESS_NOTIFICATION_TOO_LARGE')
            raw = canonical(payload)
            if raw != self._progress_payload:
                self._progress_payload = raw
                self._progress_notice_revision += 1
            payload['notification_revision'] = self._progress_notice_revision
            return json.loads(canonical(payload)) if self._progress_notice_revision > after_revision else None

    def _changed(self):
        self.revision += 1
        self.condition.notify_all()

    def view(self):
        with self.condition:
            return {"schema_version": SCHEMA, "supervisor_session_id": self.session_id,
                    "binding": dict(self.binding), "fixture_only": self.fixture_only,
                    "client_count": len(self.clients), "revision": self.revision,
                    "clients": [{"client_id": key, "client_kind": row["client_kind"],
                                 "observation_connected": row["observation_id"] is not None}
                                for key, row in sorted(self.clients.items())],
                    "state": self.close_state, "reason": self.last_reason,
                    "idle_grace_seconds": GRACE_SECONDS,
                    "idle_remaining_seconds": None if self.idle_since is None else
                        max(0.0, GRACE_SECONDS - (self.clock() - self.idle_since)),
                    "Store_opened": False, "starts_calculation": False}

    def binding_view(self):
        with self.condition:
            return {"schema_version": SCHEMA, "supervisor_session_id": self.session_id,
                    "binding": dict(self.binding), "fixture_only": self.fixture_only,
                    "status": "closing" if self.close_state in ("closing", "close_unconfirmed", "closed") else "available"}

    def _resume_if_needed(self):
        if not self.quiesced and not self.quiesce_unknown:
            return
        require(callable(self.resume), "PROJECT_CLIENT_ORIGINAL_OWNER_RESUME_UNAVAILABLE")
        if self.quiesce_unknown:
            observed = self._check_owner(self.safety())
            if observed.get("quiesced") is False:
                self.quiesce_unknown = False
                return
        value = self.resume(dict(self.owner_identity))
        self._check_owner(value)
        require(value.get("quiesced") is False, "PROJECT_CLIENT_ORIGINAL_OWNER_RESUME_UNCONFIRMED")
        self.quiesced, self.quiesce_unknown = False, False

    def attach(self, command):
        basic = {"binding", "client_id", "client_kind", "supervisor_session_id"}
        native = type(command) is dict and command.get("client_kind") in ("dynamo", "revit")
        require(type(command) is dict and set(command) == basic | ({"host_expectation"} if native else set()),
                "PROJECT_CLIENT_CLOSED_ATTACH_COMMAND_REQUIRED")
        require(checked_binding(command["binding"]) == self.binding
                and command["supervisor_session_id"] == self.session_id, "PROJECT_CLIENT_BINDING_OR_SESSION_MISMATCH")
        require(type(command["client_id"]) is str and _TOKEN.fullmatch(command["client_id"]),
                "PROJECT_CLIENT_ID_REQUIRED")
        require(command["client_kind"] in ("web", "dynamo", "revit", "mas"), "PROJECT_CLIENT_KIND_REQUIRED")
        with self.condition:
            require(self.close_state not in ("closing", "close_unconfirmed", "closed"),
                    "PROJECT_CLIENT_ORIGINAL_SUPERVISOR_NORMAL_CLOSE_IN_PROGRESS")
            self._resume_if_needed()
            host = None
            if native:
                host = self._host_snapshot(command["host_expectation"])
            key = command["client_id"]
            previous = self.clients.get(key)
            require(previous is None or previous["client_kind"] == command["client_kind"],
                    "PROJECT_CLIENT_IDENTITY_CONFLICT")
            token = uuid.uuid4().hex
            if previous is not None:
                require(previous.get('current_native_action') is None, 'NATIVE_ACTION_ORIGINAL_CONNECTION_CANNOT_BE_SUPERSEDED')
            self.clients[key] = {"client_kind": command["client_kind"], "connection_id": token,
                                 "observation_id": None, "pending_until": self.clock() + GRACE_SECONDS,
                                 "native_document_unique_id": (command["host_expectation"]["native"]["document_unique_id"] if native else None),
                                 "native_document": ({name: command['host_expectation']['native'][name] for name in
                                     ('document_unique_id','document_version_guid','document_is_modified','objects')} if native else None),
                                 "native_capture_required": native and not ((host.get('native_check') or {}).get('document_version') == 'matched'
                                     and (host.get('accepted_model_ref') or {}).get('scope',{}).get('native_document_unique_id')
                                         == command['host_expectation']['native']['document_unique_id']),
                                 "model_change_revision": -1}
            self.ever_attached = True
            self.idle_since, self.retry_at, self.last_reason = None, None, None
            self.close_state = "in_use"
            self._changed()
            return {"schema_version": SCHEMA, "status": "attached", "client_id": key,
                    "connection_id": token, "binding": dict(self.binding),
                    "supervisor_session_id": self.session_id, "fixture_only": self.fixture_only,
                    "host_binding": host}

    def _host_snapshot(self, expectation):
        require(callable(self.host_binding), "PROJECT_CLIENT_ORIGINAL_HOST_MAPPING_NOT_BOUND")
        host = self.host_binding({"binding": checked_binding(self.binding), "host_expectation": expectation})
        expected_schema = "mas-canonical-host-project-binding/1.0" if "assessment_session_id" in self.binding else "mas-host-project-binding/1.0"
        require(type(host) is dict and host.get("schema_version") == expected_schema
                and host.get("status") in ("native_bound", "project_connected_native_unbound")
                and host.get("binding") == self.binding and host.get("host_expectation") == expectation
                and host.get("scientific_input_accepted_by_connection") is False,
                "PROJECT_CLIENT_ORIGINAL_HOST_EXPECTATION_MISMATCH")
        self._check_owner({"schema_version": SAFETY_SCHEMA,
            "owner_pid": host.get("owner_pid"), "transport_instance_id": host.get("transport_instance_id")})
        return host

    def update_host(self, command):
        tokens = {"client_id", "connection_id", "supervisor_session_id"}
        if type(command) is dict and set(command) == tokens | {"model_change"}:
            return self.notify_model_change(command)
        require(type(command) is dict and set(command) == tokens | {"host_expectation"},
                "PROJECT_CLIENT_EXACT_HOST_UPDATE_REQUIRED")
        key, token = self._tokens({name: command[name] for name in tokens})
        with self.condition:
            row = self.clients.get(key)
            require(row is not None and row["connection_id"] == token and row["client_kind"] in ("dynamo", "revit"),
                    "PROJECT_CLIENT_CONNECTION_SUPERSEDED_OR_DETACHED")
            document = {name: command['host_expectation']['native'][name] for name in
                ('document_unique_id','document_version_guid','document_is_modified','objects')}
            require(row['native_document_unique_id'] == document['document_unique_id'],
                    'PROJECT_CLIENT_HOST_DOCUMENT_CANNOT_RETARGET')
            host = self._host_snapshot(command["host_expectation"])
            if row.get('native_document') != document:
                row['native_document'] = document
                row['native_document_unique_id'] = document['document_unique_id']
                self._changed()
            return {"schema_version": SCHEMA, "status": "host_updated", "host_binding": host,
                    **{name: command[name] for name in tokens}}

    def notify_model_change(self, command):
        tokens = {name: command[name] for name in ("client_id", "connection_id", "supervisor_session_id")}
        key, token = self._tokens(tokens)
        value = command['model_change']
        require(type(value) is dict and set(value) == {'native_document_unique_id', 'native_revision',
                'change_kind', 'accepted_model_ref_at_change', 'capture_required'}, 'PROJECT_CLIENT_MODEL_CHANGE_CLOSED_REQUIRED')
        require(type(value['native_document_unique_id']) is str and 0 < len(value['native_document_unique_id']) <= 200
                and type(value['native_revision']) is int and 0 <= value['native_revision'] <= 9007199254740991
                and type(value['capture_required']) is bool
                and ((value['change_kind'] in ('committed','undo','redo','document_switch') and value['capture_required'])
                    or value['change_kind'] == 'capture_covered' and not value['capture_required']),
                'PROJECT_CLIENT_MODEL_CHANGE_IDENTITY_REQUIRED')
        ref = value['accepted_model_ref_at_change']
        require(ref is None or type(ref) is dict and set(ref) == {'preparation_id','scope','input_sha256'}
                and type(ref['preparation_id']) is str and bool(ref['preparation_id'])
                and type(ref['input_sha256']) is str and re.fullmatch(r'[0-9a-f]{64}',ref['input_sha256'])
                and type(ref['scope']) is dict and all(ref['scope'].get(name) == self.binding.get(name)
                    for name in ('project_id','assessment_session_id')),
                'PROJECT_CLIENT_MODEL_CHANGE_ACCEPTED_SCOPE_REQUIRED')
        with self.condition:
            row = self.clients.get(key)
            require(row is not None and row['connection_id'] == token and row['client_kind'] in ('dynamo','revit')
                    and row['native_document_unique_id'] == value['native_document_unique_id'],
                    'PROJECT_CLIENT_MODEL_CHANGE_NATIVE_CONNECTION_REQUIRED')
            require(ref is None or ref['scope'].get('native_document_unique_id') == value['native_document_unique_id'],
                    'PROJECT_CLIENT_MODEL_CHANGE_ACCEPTED_DOCUMENT_REQUIRED')
            require(value['native_revision'] >= row['model_change_revision'],
                    'PROJECT_CLIENT_MODEL_CHANGE_REVISION_REGRESSED')
            if value == row.get('model_change'):
                return {'schema_version':SCHEMA,'status':'model_change_notified',**tokens}
            if ref is None:
                row['model_change_revision'] = value['native_revision']
                row['model_change'] = json.loads(canonical(value))
                self._changed()
                return {'schema_version':SCHEMA,'status':'model_change_notified',**tokens}
            notice = {'schema_version':'mas-native-model-change-notification/1.0',
                'binding':json.loads(canonical(self.binding)), 'supervisor_session_id':self.session_id,
                'source_client_id':key, 'notification_revision':self.model_notice_revision + 1,
                **json.loads(canonical(value)), 'automatic_analysis':False}
            require(len(canonical(notice)) <= 16384, 'PROJECT_CLIENT_MODEL_NOTICE_BOUNDED_REQUIRED')
            row['model_change_revision'] = value['native_revision']
            row['model_change'] = json.loads(canonical(value))
            self.model_notice_revision += 1
            row['sync_after']=self.clock()+0.75
            self.model_notice = notice
            self._changed()
            return {'schema_version':SCHEMA,'status':'model_change_notified',**tokens}

    def model_change_event(self, command, observation_id, after_revision):
        key, token = self._tokens(command)
        with self.condition:
            row = self.clients.get(key)
            if (row is None or row['connection_id'] != token or row['observation_id'] != observation_id
                    or row['client_kind'] not in ('web','mas') or self.model_notice is None
                    or self.model_notice['notification_revision'] <= after_revision):
                return None
            return json.loads(canonical(self.model_notice))

    def _tokens(self, command):
        require(type(command) is dict and set(command) == {"client_id", "connection_id", "supervisor_session_id"}
                and all(type(command[key]) is str and _TOKEN.fullmatch(command[key])
                        for key in command), "PROJECT_CLIENT_EXACT_CONNECTION_REQUIRED")
        require(command["supervisor_session_id"] == self.session_id, "PROJECT_CLIENT_SUPERVISOR_SESSION_MISMATCH")
        return command["client_id"], command["connection_id"]

    def _remove(self, key):
        row = self.clients.pop(key)
        action = row.get('current_native_action')
        if action is not None and action['status'] in ('queued','dispatched','running'):
            queued = action['status'] == 'queued'
            action.update(status='refused' if queued else 'unknown',
                message='The original native connection closed before a terminal outcome was observed.')
        if not self.clients and self.close_state not in ("closing", "close_unconfirmed", "closed"):
            self.idle_since, self.retry_at = self.clock(), None
            self.close_state, self.last_reason = "idle_grace", None
        self._changed()

    def detach(self, command):
        key, token = self._tokens(command)
        with self.condition:
            row = self.clients.get(key)
            removed = row is not None and row["connection_id"] == token
            if removed:
                self._remove(key)
            return {"schema_version": SCHEMA, "status": "detached" if removed else "already_detached_or_superseded",
                    "client_id": key, "connection_id": token, "supervisor_session_id": self.session_id,
                    "fixture_only": self.fixture_only, "other_clients_preserved": True}

    def observe(self, command):
        key, token = self._tokens(command)
        with self.condition:
            row = self.clients.get(key)
            require(row is not None and row["connection_id"] == token, "PROJECT_CLIENT_CONNECTION_SUPERSEDED_OR_DETACHED")
            require(self.close_state not in ('closing', 'close_unconfirmed', 'closed')
                    and (row['pending_until'] is None or row['pending_until'] > self.clock()),
                    'PROJECT_CLIENT_ORIGINAL_OBSERVATION_EXPIRED_OR_CLOSING')
            observation_id = uuid.uuid4().hex
            row.update(observation_id=observation_id, pending_until=None)
            row.pop('disconnected_at', None)
            self.idle_since, self.retry_at, self.close_state = None, None, 'in_use'
            self._changed()
            return observation_id

    def current(self, command, observation_id):
        key, token = self._tokens(command)
        with self.condition:
            row = self.clients.get(key)
            return (row is not None and row["connection_id"] == token and row["observation_id"] == observation_id
                    and self.close_state not in ("closing", "closed"))

    def observation_closed(self, command, observation_id):
        key, token = self._tokens(command)
        with self.condition:
            row = self.clients.get(key)
            if row is not None and row["connection_id"] == token and row["observation_id"] == observation_id:
                action=row.get('current_native_action')
                if action is not None and action['status'] in ('dispatched','running'):
                    action.update(status='unknown',message='The original native observation disconnected before a terminal outcome.')
                # Retain the exact token only through the original idle grace.
                row.update(observation_id=None, pending_until=self.clock() + GRACE_SECONDS,
                           disconnected_at=self.clock())
                self._changed()

    def _check_owner(self, value):
        require(type(value) is dict and value.get("schema_version") == SAFETY_SCHEMA,
                "PROJECT_CLIENT_ORIGINAL_OWNER_SAFETY_UNAVAILABLE")
        identity = {"transport_instance_id": value.get("transport_instance_id"), "owner_pid": value.get("owner_pid")}
        require(type(identity["transport_instance_id"]) is str and _TOKEN.fullmatch(identity["transport_instance_id"])
                and type(identity["owner_pid"]) is int and identity["owner_pid"] > 0,
                "PROJECT_CLIENT_ORIGINAL_OWNER_TRANSPORT_IDENTITY_REQUIRED")
        require(callable(self.expected_owner_pid) and self.expected_owner_pid(identity["owner_pid"]) is True,
                "PROJECT_CLIENT_RETAINED_OWNER_PROCESS_IDENTITY_MISMATCH")
        require(self.owner_identity is None or identity == self.owner_identity,
                "PROJECT_CLIENT_ORIGINAL_OWNER_TRANSPORT_CHANGED_NO_RESTART")
        self.owner_identity = identity
        return value

    def _safe(self, value):
        self._check_owner(value)
        require(value.get("readiness") == "known" and
                all(type(value.get(name)) is int and value[name] == 0 for name in _COUNTERS),
                "PROJECT_CLIENT_OWNER_TASK_SAVE_OR_OPERATION_NOT_QUIESCENT")

    def tick(self):
        """Run by the original supervisor loop; True hands off to its stop()."""
        with self.condition:
            for key, row in list(self.clients.items()):
                if row["pending_until"] is not None and self.clock() >= row["pending_until"]:
                    self._remove(key)
                    if not self.clients and 'disconnected_at' in row:
                        self.idle_since = row['disconnected_at']
            if self.clients and (self.quiesced or self.quiesce_unknown):
                if self.retry_at is None or self.clock() >= self.retry_at:
                    try:
                        self._resume_if_needed()
                        self.close_state, self.last_reason, self.retry_at = "in_use", None, None
                    except (OSError, ValueError, RuntimeError) as error:
                        self.close_state, self.last_reason = "owner_resume_unconfirmed", str(error)
                        self.retry_at = self.clock() + GRACE_SECONDS
                    self._changed()
                return False
            if (self.clients or not self.ever_attached or self.close_state in
                    ("closing", "close_unconfirmed", "closed") or self.idle_since is None
                    or self.clock() - self.idle_since < GRACE_SECONDS
                    or self.retry_at is not None and self.clock() < self.retry_at):
                return False
            if self.quiesced:
                self.close_state = "closing"
                self._changed()
                return True
            revision = self.revision
        try:
            require(callable(self.safety) and callable(self.quiesce), "PROJECT_CLIENT_OWNER_LIFECYCLE_NOT_BOUND")
            observed = self.safety()
            self._safe(observed)
            with self.condition:
                if self.clients or self.revision != revision:
                    return False
            # A lost POST reply is unknown. Query the same original transport
            # before reusing the existing quiesce or allowing a reconnect.
            if observed.get("quiesced") is True:
                value = observed
            else:
                self.quiesce_unknown = True
                value = self.quiesce(dict(self.owner_identity))
            self._safe(value)
            require(value.get("quiesced") is True, "PROJECT_CLIENT_OWNER_QUIESCE_UNCONFIRMED")
            with self.condition:
                self.quiesced, self.quiesce_unknown = True, False
                if self.clients or self.revision != revision:
                    self._resume_if_needed()
                    return False
                # Allow a reconnect to cancel a quiesce until the next original
                # loop iteration takes the normal-stop handoff.
                self.close_state, self.last_reason = "quiesced_waiting_for_normal_stop", None
                self._changed()
            return False
        except (OSError, ValueError, RuntimeError) as error:
            with self.condition:
                self.close_state = "owner_resume_unconfirmed" if self.clients else "idle_close_blocked"
                self.last_reason = str(error)
                # An unchanged busy/unknown owner is observed at most once per
                # grace interval; no repeated startup, recovery or write.
                self.retry_at = self.clock() + GRACE_SECONDS
                self._changed()
            return False

    def begin_normal_close(self):
        with self.condition:
            self.close_state = "closing"
            self._changed()

    def stop_result(self, completed):
        with self.condition:
            self.close_state = "closed" if completed else "close_unconfirmed"
            self.last_reason = None if completed else "PROJECT_CLIENT_ORIGINAL_NORMAL_CLOSE_UNCONFIRMED"
            self._changed()


def configure_project_clients(supervisor, *, project_id, source_identity, installation_id, owner_port,
                              mode_id=None, mode_session_id=None, assessment_session_id=None):
    """Use already admitted project/config/build facts; never open a Store."""
    binding = binding_from_source_identity(source_identity=source_identity, installation_id=installation_id,
        project_id=project_id, mode_id=mode_id, mode_session_id=mode_session_id, assessment_session_id=assessment_session_id)
    existing = getattr(supervisor, "project_clients", None)
    require(existing is None or existing.binding == binding, "PROJECT_CLIENT_SUPERVISOR_BINDING_ALREADY_SET")
    if existing is not None:
        return supervisor
    from standalone_core import loopback_json
    clients = ProjectClients(binding=binding, session_id=supervisor.session, fixture_only=supervisor.fixture_only)
    clients.safety = lambda: loopback_json(owner_port, "/project-lifecycle/idle-safety", timeout=5)
    clients.read_progress = lambda: loopback_json(owner_port, '/project-lifecycle/progress', timeout=5)
    command = lambda identity: {"expected_owner_session_id": identity["transport_instance_id"],
                                "expected_owner_pid": identity["owner_pid"]}
    clients.quiesce = lambda identity: loopback_json(owner_port, "/project-lifecycle/quiesce", method="POST",
                                                   body=command(identity), timeout=5)
    clients.resume = lambda identity: loopback_json(owner_port, "/project-lifecycle/resume", method="POST",
                                                  body=command(identity), timeout=5)
    host_route = "/assessment/host-binding" if assessment_session_id is not None else "/project-lifecycle/host-binding"
    clients.host_binding = lambda command: loopback_json(owner_port, host_route, method="POST",
                                                       body=command, timeout=5)

    def expected(pid):
        child = supervisor.owned.get("owner")
        observed = supervisor.latest_observations.get("owner", {})
        process = observed.get("process", {})
        return (child is not None and child.process.poll() is None and observed.get("state") == "healthy"
                and process.get("pid") == pid and child.owns_listener(process))

    clients.expected_owner_pid = expected
    supervisor.project_clients = clients
    return supervisor
