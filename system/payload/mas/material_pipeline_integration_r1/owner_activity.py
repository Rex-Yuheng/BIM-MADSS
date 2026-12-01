"""In-memory activity of the existing serial Owner, including an idle claim.

This is connection lifetime metadata, not a task journal or business database.
All three existing command queues participate in one admission lock. A normal
stop may claim idle only after the serial Owner publishes settled task state.
"""
import json
import sqlite3
import copy
import hashlib
import os
import queue
import re
import threading
import base64
import time
from urllib.parse import urlsplit

NATIVE_CAPTURE_MAX_BYTES = 64 * 1024 * 1024
OPERATION_READ_ENVELOPE_BYTES = 16 * 1024
OTHER_OPERATION_READ_MAX_BYTES = 32 * 1024 * 1024 + OPERATION_READ_ENVELOPE_BYTES

CANONICAL_OPERATIONS = ('unified_assessment_capture', 'unified_assessment_analyze')
RELEASED_CAPTURE = 'released_unified_assessment_capture'
SAVED_FACADE_PUBLICATION = 'unified_assessment_saved_facade_publication'
RETAINED_OPERATIONS = CANONICAL_OPERATIONS + ('pipeline_library_manage', SAVED_FACADE_PUBLICATION, 'unified_assessment_report')
READ_ONLY_OPERATIONS = ('pipeline_canonical_bindings_read', 'pipeline_material_library_read',
                        'unified_assessment_host_binding', 'pipeline_library_read_original',
                        'external_wall_example_start_read', 'pipeline_read_saved_optimization',
                        'unified_assessment_select_saved_snapshot', 'unified_assessment_read_saved_role_history',
                        'unified_assessment_report_read', 'unified_assessment_read_saved_scientific_evidence')
SAVED_SNAPSHOT_READ = 'unified_assessment_select_saved_snapshot'
SAVED_SNAPSHOT_READ_LIMIT = 16
OPTIMIZATION_COMMAND = 'external_wall_example_command'
OPTIMIZATION_START_READ = 'external_wall_example_start_read'
OPTIMIZATION_START_READ_SCHEMA = 'mas-component-optimization-start-read/1.0'
UNKNOWN_REPLAY_REFUSED = 'ORIGINAL_UNKNOWN_OPERATION_REPLAY_OR_RENAMED_RETRY_REFUSED'


class OptimizationStartNotQueued(queue.Full):
    def __init__(self, response=None):
        super().__init__(UNKNOWN_REPLAY_REFUSED)
        self.response = response


def _retained_optimization_refusal(row):
    if row.get('operation') != OPTIMIZATION_COMMAND or row['outcome']['status'] != 'returned':
        return None
    from .operation_settlement import optimization_start_refused
    try:
        status, raw = _decode(row['outcome']['response'])
        if type(raw) is bytes and optimization_start_refused(_decode(row['command']), json.loads(raw), status):
            return status, raw
    except (ValueError, TypeError, KeyError):
        pass
    return None


def _model_capture_release_candidate(row):
    """Recognize the retained original return before verifying its Store record."""
    try:
        if (row.get('operation')!='unified_assessment_capture'
                or row.get('outcome',{}).get('status')!='returned'
                or hashlib.sha256(_canonical(row['command'])).hexdigest()!=row.get('command_sha256')):return False
        command=_decode(row['command']);returned=_decode(row['outcome']['response']);origin=row.get('origin')
        if (type(command) is not dict or command.get('schema_version') not in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1')
                or type(returned) not in (tuple,list) or len(returned)!=2 or returned[0]!=200
                or type(returned[1]) is not bytes or type(origin) is not dict
                or set(origin)!={'owner_pid','transport_instance_id'} or type(origin['owner_pid']) is not int
                or origin['owner_pid']<=0 or type(origin['transport_instance_id']) is not str or not origin['transport_instance_id']):return False
        value=json.loads(returned[1]);ref=value.get('accepted_model_ref') or {}
        scope={**command['assessment_scope'],'snapshot_id':command['snapshot_identity']['snapshot_id']}
        hashed=lambda x:type(x) is str and len(x)==64 and all(c in '0123456789abcdef' for c in x)
        return ({k:command.get('host_binding',{}).get(k) for k in ('owner_pid','transport_instance_id')}==origin
            and value.get('schema_version')=='mas-canonical-model-capture-result/1.0' and value.get('status')=='MODEL_ACCEPTED'
            and value.get('request_id')==command.get('request_id') and value.get('original_store_persisted') is True
            and value.get('candidate_preparation_called') is False
            and value.get('original_command_sha256')==hashlib.sha256(_canonical(command)).hexdigest()
            and value.get('scope')==scope==ref.get('scope') and hashed(ref.get('input_sha256'))
            and ref.get('preparation_id')=='accepted-model-snapshot:'+ref['input_sha256'] and hashed(value.get('model_head_sha256')))
    except (KeyError,TypeError,ValueError):return False


def _settled_facade_capture_release_candidate(row):
    """Retain only an exact returned original facade persistence receipt."""
    try:
        if (row.get('operation')!='unified_assessment_capture' or row.get('disposition')!='settled'
                or row.get('outcome',{}).get('status')!='returned'
                or hashlib.sha256(_canonical(row['command'])).hexdigest()!=row.get('command_sha256')):return False
        command=_decode(row['command']);returned=_decode(row['outcome']['response']);origin=row.get('origin')
        if (type(command) is not dict or command.get('schema_version')!='mas-canonical-building-facade-native-capture/1.0'
                or type(returned) not in (tuple,list) or len(returned)!=2 or returned[0]!=200
                or type(returned[1]) is not bytes or type(origin) is not dict
                or set(origin)!={'owner_pid','transport_instance_id'} or type(origin['owner_pid']) is not int
                or origin['owner_pid']<=0 or type(origin['transport_instance_id']) is not str or not origin['transport_instance_id']):return False
        from unified_assessment_r1.catalogue.canonical_capture_transport import facade_capture_saved
        return ({k:command.get('host_binding',{}).get(k) for k in ('owner_pid','transport_instance_id')}==origin
            and facade_capture_saved(command,json.loads(returned[1])))
    except (KeyError,TypeError,ValueError):return False


def _rolled_back_capture_candidate(row):
    try:
        if row.get('operation') != 'unified_assessment_capture' or row['outcome']['status'] != 'returned':
            return None
        command, returned = _decode(row['command']), _decode(row['outcome']['response'])
        value = json.loads(returned[1])
        if (returned[0] == 422 and type(returned[1]) is bytes
                and command.get('schema_version') in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1')
                and hashlib.sha256(_canonical(row['command'])).hexdigest() == row['command_sha256']
                and {k: command['host_binding'][k] for k in ('owner_pid', 'transport_instance_id')} == row['origin']
                and value.get('schema_version') == 'mas-material-pipeline-status/1.0'
                and value.get('status') == 'unavailable'
                and value.get('reason') == 'MODEL_CURRENT_SNAPSHOT_PRIOR_RETIREMENT_PENDING'):
            return command, returned
    except (KeyError, TypeError, ValueError, IndexError):
        pass
    return None


def _rolled_back_capture_readback(row, proof=None):
    original = _rolled_back_capture_candidate(row)
    value = row.get('readback_outcome') if proof is None else proof
    if original is None or type(value) is not dict:
        return False
    command, returned = original
    scope = {**command['assessment_scope'], 'snapshot_id': command['snapshot_identity']['snapshot_id']}
    return _rollback_capture_proof_matches(value, command['request_id'], scope,
        hashlib.sha256(_canonical(command)).hexdigest(), row['origin'], returned[1])


def _rollback_capture_proof_matches(value, request_id, scope, command_sha, origin, raw):
    if (type(value) is not dict or type(raw) is not bytes or json.loads(raw) != {
            'schema_version':'mas-material-pipeline-status/1.0','status':'unavailable',
            'reason':'MODEL_CURRENT_SNAPSHOT_PRIOR_RETIREMENT_PENDING'}):
        return False
    ref = value.get('unpublished_model_ref') or {}
    sha = ref.get('input_sha256')
    return (type(sha) is str and re.fullmatch('[0-9a-f]{64}', sha) is not None
        and ref == {'preparation_id': 'accepted-model-snapshot:' + sha, 'scope': scope, 'input_sha256': sha}
        and value == {'schema_version': 'mas-canonical-model-capture-rollback-readback/1.0',
            'status': 'NOT_ACCEPTED', 'request_id': request_id, 'scope': scope,
            'original_owner': origin, 'original_command_sha256': command_sha,
            'original_response_sha256': hashlib.sha256(raw).hexdigest(), 'original_http_status': 422,
            'unpublished_model_ref': ref, 'original_store_persisted': False,
            'read_only_reconciliation': True, 'old_request_replayed': False})


def _settled_capture_release_candidate(row):
    return (row.get('disposition')=='settled' and _model_capture_release_candidate(row)
            or _settled_facade_capture_release_candidate(row)
            or (row.get('disposition') == 'settled' and
                (_uncertain_capture_readback_matches(row) or _rolled_back_capture_readback(row))))


def _saved_facade_publication_readback(row):
    if row.get('operation') != SAVED_FACADE_PUBLICATION or row.get('disposition') != 'settled':
        return None
    from unified_assessment_r1.model_acceptance import saved_facade_publication_result_matches
    try:
        command = _decode(row['command'])
        if 'readback_outcome' in row:
            status, value = 200, row['readback_outcome']
        else:
            status, raw = _decode(row['outcome']['response'])
            value = json.loads(raw)
        if saved_facade_publication_result_matches(command,value,status):
            return status, _canonical(value)
    except (KeyError, TypeError, ValueError):
        pass
    return None


def _observe_saved_facade_publication(service, command):
    from unified_assessment_r1.model_acceptance import saved_facade_publication, saved_facade_publication_result_matches
    try:
        proof = saved_facade_publication(service,command,observe_only=True)
        if proof.get('status') == 'ALREADY_PUBLISHED' and saved_facade_publication_result_matches(command,proof,200):
            return proof
    except (ValueError, TypeError, KeyError, AttributeError, OSError, RuntimeError):
        pass
    return None


def _uncertain_capture_candidate(row):
    """Match the retained native model command with its original uncertain return."""
    try:
        if row.get('operation') != 'unified_assessment_capture' or row['outcome']['status'] != 'returned':
            return None
        returned = _decode(row['outcome']['response'])
        if returned[0] != 503 or type(returned[1]) is not bytes:
            return None
        command, origin = _decode(row['command']), row['origin']
        if (command['schema_version'] not in ('mas-canonical-model-native-capture/1.0','mas-canonical-model-native-capture/1.1')
                or hashlib.sha256(_canonical(row['command'])).hexdigest() != row['command_sha256']
                or {key: command['host_binding'][key] for key in ('owner_pid','transport_instance_id')} != origin):
            return None
        from unified_assessment_r1.model_acceptance import capture_uncertain_response
        return (command, returned) if capture_uncertain_response(command, returned) else None
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        return None


def _uncertain_capture_readback_matches(row, proof=None):
    value = row.get('readback_outcome') if proof is None else proof
    if type(value) is not dict or value.get('schema_version') != 'mas-canonical-model-capture-committed-readback/1.0':
        return False
    original = _uncertain_capture_candidate(row)
    if original is None:
        return False
    command, returned = original
    try:
        scope = {**command['assessment_scope'], 'snapshot_id': command['snapshot_identity']['snapshot_id']}
        return _committed_capture_proof_matches(value,command['request_id'],scope,
            hashlib.sha256(_canonical(command)).hexdigest(),row['origin'],returned[1])
    except (KeyError, TypeError, ValueError):
        return False


def _committed_capture_proof_matches(value, request, scope, command_sha, origin, raw):
    try:
        ref = value['accepted_model_ref']
        return (set(ref) == {'preparation_id','scope','input_sha256'} and ref['scope'] == scope
                and re.fullmatch('[a-f0-9]{64}', ref['input_sha256']) is not None
                and ref['preparation_id'] == 'accepted-model-snapshot:' + ref['input_sha256']
                and re.fullmatch('[a-f0-9]{64}', value['model_head_sha256']) is not None
                and value == {'schema_version':'mas-canonical-model-capture-committed-readback/1.0',
                    'status':'MODEL_ACCEPTED', 'request_id':request, 'scope':scope,
                    'original_owner':origin, 'original_command_sha256':command_sha,
                    'original_http_status':503, 'original_response_sha256':hashlib.sha256(raw).hexdigest(),
                    'accepted_model_ref':ref, 'model_head_sha256':value['model_head_sha256'],
                    'immutable_model_readback_verified':True, 'original_store_persisted':True,
                    'publication_outcome':'unverified', 'read_only_reconciliation':True, 'old_request_replayed':False})
    except (KeyError, TypeError, ValueError):
        return False


def _released_capture_evidence(row):
    if row.get('operation') != RELEASED_CAPTURE:
        return None
    try:
        identity = _decode(row['command'])
        proof = row['readback_outcome']
        status, raw = _decode(row['outcome']['response'])
        if (set(identity) == {'request_id','original_command_sha256','original_envelope_sha256'}
                and type(identity['request_id']) is str and identity['request_id']
                and all(re.fullmatch('[a-f0-9]{64}',identity[key]) for key in ('original_command_sha256','original_envelope_sha256'))
                and row['disposition'] == 'settled' and row['phase'] == 'unknown' and row['outcome']['status'] == 'returned'
                and hashlib.sha256(_canonical(row['command'])).hexdigest() == row['command_sha256']
                and type(raw) is bytes and ((status == 503 and _committed_capture_proof_matches(proof,identity['request_id'],
                    row['scope'],identity['original_command_sha256'],row['origin'],raw))
                    or (status == 422 and _rollback_capture_proof_matches(proof,identity['request_id'],
                        row['scope'],identity['original_command_sha256'],row['origin'],raw)))):
            return identity
    except (KeyError, TypeError, ValueError):
        pass
    return None


def _recovered_capture_readback(row, proof=None):
    if _rolled_back_capture_readback(row, proof):return True
    if _uncertain_capture_readback_matches(row, proof):return True
    if not (_model_capture_release_candidate(row) or _settled_facade_capture_release_candidate(row)):return False
    value=row.get('readback_outcome') if proof is None else proof
    if type(value) is not dict:return False
    returned=_decode(row['outcome']['response']);original=json.loads(returned[1]);command=_decode(row['command'])
    if value.get('schema_version') == 'mas-model-capture-release-readback-ref/1.0':
        if set(value) != {'schema_version','capture_recovery'} or _settled_facade_capture_release_candidate(row):
            return False
        value = {**original,'capture_recovery':value['capture_recovery']}
    recovery=value.get('capture_recovery')
    if _settled_facade_capture_release_candidate(row):
        from unified_assessment_r1.catalogue.canonical_capture_transport import capture_recovery_matches
        return ({k:v for k,v in value.items() if k!='capture_recovery'}==original
            and type(recovery) is dict and recovery.get('original_response_sha256')==hashlib.sha256(returned[1]).hexdigest()
            and capture_recovery_matches(command,{'http_status':200,'owner_response':value}))
    return _model_capture_readback_matches(command, returned[1], original, row['origin'], value)


def _model_capture_readback_matches(command, raw, original, origin, proof):
    if type(proof) is not dict:return False
    ref=original['accepted_model_ref']
    return ({k:v for k,v in proof.items() if k!='capture_recovery'}==original and proof.get('capture_recovery')=={
        'schema_version':'mas-canonical-model-capture-release-proof/1.0','recovery_origin':origin,
        'original_command_sha256':hashlib.sha256(_canonical(command)).hexdigest(),
        'original_response_sha256':hashlib.sha256(raw).hexdigest(),'accepted_model_ref':ref,
        'accepted_model_value_sha256':ref['input_sha256'],'immutable_model_readback_verified':True,
        'read_only_reconciliation':True,'old_request_replayed':False,'release_only':True})


def _recovered_reference_operation(row):
    from unified_assessment_r1.reference_publication_recovery import reference_command
    return row['operation']=='unified_assessment_analyze' and reference_command(_decode(row['command']))


def _recovered_model_analyze(row):
    if row['operation'] != 'unified_assessment_analyze':
        return False
    command=_decode(row['command'])
    return (type(command) is dict
            and command.get('schema_version')=='mas-canonical-model-analyze/1.0')


def _recovered_no_start_candidate(row):
    return (_recovered_model_analyze(row) and type(row.get('readback_outcome')) is dict
        and row['readback_outcome'].get('schema_version') in ('mas-canonical-model-analysis-not-started/1.0',
            'mas-canonical-model-analysis-operation-observation/1.0', 'mas-canonical-model-analysis-operation-observation/1.1',
            'mas-canonical-model-analysis-operation-observation/1.2',
            'mas-canonical-model-analysis-result/1.0', _MODEL_RELEASE_READBACK))


_MODEL_RELEASE_READBACK = 'mas-model-analysis-release-readback-ref/1.0'


def _model_release_readback(row, proof=None):
    if not _recovered_model_analyze(row) or row['outcome']['status'] != 'returned':
        return None
    from .operation_settlement import model_release_proof_matches
    value = row.get('readback_outcome') if proof is None else proof
    if type(value) is not dict or 'release_only_reconciliation' not in value:
        return None
    try:
        status, raw = _decode(row['outcome']['response'])
        if status != 200 or type(raw) is not bytes:
            return None
        original = json.loads(raw)
        if value.get('schema_version') == _MODEL_RELEASE_READBACK:
            if set(value) != {'schema_version', 'release_only_reconciliation'} or type(original) is not dict:
                return None
            value = {**original, 'release_only_reconciliation': value['release_only_reconciliation']}
        return value if model_release_proof_matches(_decode(row['command']), raw, original, row['origin'], value) else None
    except (KeyError, TypeError, ValueError):
        return None


def _compact_model_release_readback(proof):
    return {'schema_version': _MODEL_RELEASE_READBACK,
            'release_only_reconciliation': proof['release_only_reconciliation']}


def _recovered_model_no_start(row, proof=None):
    if not _recovered_model_analyze(row):return False
    command=_decode(row['command']);value=row.get('readback_outcome') if proof is None else proof
    returned=_decode(row['outcome']['response']) if row['outcome']['status']=='returned' else None
    if type(returned) not in (tuple,list) or len(returned)!=2 or returned[0]!=422 or type(returned[1]) is not bytes:return False
    return (type(value) is dict and value.get('schema_version')=='mas-canonical-model-analysis-not-started/1.0'
        and value.get('state')=='NOT_STARTED' and value.get('operation_outcome')=='settled'
        and value.get('original_store_persisted') is False and value.get('request_id')==command.get('request_id')
        and value.get('original_command_sha256')==hashlib.sha256(_canonical(command)).hexdigest()
        and value.get('accepted_model_ref')==command.get('accepted_model_ref')
        and value.get('input_context_sha256')==command.get('input_context_sha256')
        and value.get('scope')==(command.get('accepted_model_ref') or {}).get('scope')
        and value.get('recovery_origin')==row['origin']
        and value.get('read_only_reconciliation') is True
        and value.get('original_rejection_response_sha256')==hashlib.sha256(returned[1]).hexdigest()
        and value.get('no_operation')=={'phase':'before_original_prepare','Store_written':False,'original_request_known':False})


class OwnerActivity:
    def __init__(self, session_id):
        self.session_id = session_id
        self._lock = threading.RLock()
        self._operations = {}
        self._commands = {}
        self._operation_readbacks = {}
        self._model_stop_requests = set()
        self._model_stop_closed = set()
        self._model_controls = {}
        self._model_control_changed = threading.Condition(self._lock)
        self._model_release_reads = set()
        self._read_reconciliation_requested = set()
        self._model_summary_reconciliation = None
        self._revision = 0
        self._published_revision = -1
        self._roles = None
        self._quiesced = False
        self._host_binding = None
        self._independent_reservation = None
        self._independent_history = {}
        self._reserved_submission = None
        self._handoff_binding = self._handoff_emit = None
        self._recovered_operations = []
        self._released_capture_history = {}
        self._spent_business_handoff = frozenset()
        self._opaque_unknown_groups = []
        self._operation_scopes = {}
        self._handoff_error = None
        self._installed_handoff = False
        self._sqlite_handoff = None
        self._checkpoint_pending = False
        self._durable_stop_requests = set()
        self._handoff_encodings = {}
        self._serial_releases = {}
        self._progress = {'revision': 0, 'analysis': None, 'publication': None, 'optimization': None}
        self._project_context_save_ready = None
        self._saved_snapshot_reads = {}
        self._saved_snapshot_read_expired_through = 0

    def publish_progress(self, section, value):
        """Compact observation of original work; never a task or write authority."""
        if section not in ('analysis', 'publication', 'optimization') or type(value) is not dict:
            raise ValueError('TYPED_OWNER_PROGRESS_REQUIRED')
        with self._lock:
            previous = self._progress[section]
            if previous is not None and {k:v for k,v in previous.items() if k != 'last_progress_utc'} == value:
                return
            self._progress[section] = {**copy.deepcopy(value), 'last_progress_utc': time.time()}
            self._progress['revision'] += 1

    def progress(self):
        """No Store, source-custody replay, scientific preparation or full results."""
        with self._lock:
            progress = copy.deepcopy(self._progress)
            analysis = progress['analysis']
            if analysis is not None and analysis.get('status') in ('Running', 'Paused'):
                future = self._running_model_analysis(analysis)
                if future is not None:
                    analysis['stop_requested'] = future in self._model_stop_requests
                    analysis['stop_available'] = future not in self._model_stop_closed and not analysis['stop_requested']
                    revision, action = self._model_controls.get(future, (0, None))
                    analysis['control_revision'] = revision
                    analysis['available_controls'] = self._available_model_controls(future, analysis['status'], action)
                    analysis['pause_requested'] = action == 'pause' and analysis['status'] == 'Running' and analysis['stop_available']
            return {'schema_version': 'mas-owner-progress/1.0', 'owner_pid': os.getpid(),
                    'transport_instance_id': self.session_id, **progress,
                    'operations': [{'request_id': command.get('request_id'), 'operation': operation,
                        'response_ready': future.done(), 'state': self._operations.get(future, 'unknown')}
                        for future, (operation, command) in self._commands.items() if operation in CANONICAL_OPERATIONS]
                        + [{'request_id': _decode(row['command']['value']['request_id']), 'operation': row['operation'],
                            'response_ready': row.get('disposition') == 'settled', 'state': row['disposition']}
                           for row in self._recovered_operations if row['operation'] in CANONICAL_OPERATIONS]
                        + ([dict(self._project_context_save_ready)] if self._project_context_save_ready else [])
                        + ([{'operation': SAVED_SNAPSHOT_READ, 'expired_through': self._saved_snapshot_read_expired_through,
                             'starts_calculation': False}] if self._saved_snapshot_read_expired_through else [])
                        + [dict(row[3]) if row[3] is not None else {'operation': SAVED_SNAPSHOT_READ,
                            'read_request_id': request, 'read_sequence': row[2], 'response_ready': False,
                            'starts_calculation': False} for request, row in self._saved_snapshot_reads.items()],
                    'starts_calculation': False}

    def _running_model_analysis(self, binding):
        for future, (operation, command) in self._commands.items():
            if (operation == 'unified_assessment_analyze'
                    and command.get('schema_version') == 'mas-canonical-model-analyze/1.0'
                    and self._operations.get(future) == 'running' and not future.done()
                    and command.get('request_id') == binding.get('request_id')
                    and command.get('accepted_model_ref') == binding.get('accepted_model_ref')):
                return future
        return None

    def _available_model_controls(self, future, state, last_action):
        if future in self._model_stop_requests or future in self._model_stop_closed:
            return []
        if state == 'Paused':
            return ['resume', 'end'] if last_action == 'pause' else ['end']
        return ['end'] if last_action == 'pause' else ['pause', 'end']

    def request_model_stop(self, request):
        """Signal one exact live assessment without starting a new task."""
        action = request.get('action') if type(request) is dict else None
        fields = {'expected_owner_session_id', 'expected_owner_pid', 'operation', 'command', 'action'}
        if action in ('pause', 'resume', 'end'):
            fields.add('control_revision')
        if (action not in ('stop', 'pause', 'resume', 'end') or set(request) != fields
                or request['operation'] != 'unified_assessment_analyze' or type(request['command']) is not dict):
            raise ValueError('EXACT_CURRENT_MODEL_STOP_REQUIRED')
        with self._model_control_changed:
            self._check_identity(request['expected_owner_session_id'], request['expected_owner_pid'])
            command = request['command']
            analysis = self._progress['analysis'] or {}
            state = analysis.get('status')
            future = self._running_model_analysis(analysis) if state in ('Running', 'Paused') else None
            if future is None or _canonical(self._commands[future][1]) != _canonical(command):
                raise ValueError('ORIGINAL_MODEL_ANALYSIS_NOT_RUNNING')
            if action != 'stop':
                revision, last_action = self._model_controls.get(future, (0, None))
                if type(request['control_revision']) is not int or request['control_revision'] != revision:
                    raise ValueError('ORIGINAL_MODEL_CONTROL_REVISION_CHANGED')
                if action not in self._available_model_controls(future, state, last_action):
                    raise ValueError('ORIGINAL_MODEL_CONTROL_NOT_AVAILABLE')
                self._model_controls[future] = (revision + 1, action)
                if action == 'end':
                    self._model_stop_requests.add(future)
                self._progress['revision'] += 1
                self._model_control_changed.notify_all()
                return {'schema_version': 'mas-original-model-control-receipt/1.0', 'status': 'accepted',
                        'request_id': command['request_id'], 'action': action, 'control_revision': revision + 1,
                        'original_command_sha256': hashlib.sha256(_canonical(command)).hexdigest()}
            if future not in self._model_stop_requests:
                if future in self._model_stop_closed:
                    raise ValueError('ORIGINAL_MODEL_ANALYSIS_STOP_BOUNDARY_PASSED')
                self._model_stop_requests.add(future)
                self._progress['revision'] += 1
                self._model_control_changed.notify_all()
            return {'schema_version': 'mas-original-model-stop-receipt/1.0', 'status': 'stop_requested',
                    'request_id': command['request_id'], 'original_command_sha256': hashlib.sha256(_canonical(command)).hexdigest()}

    def model_pause_at_boundary(self, command, normal_stop, *, close=False):
        with self._model_control_changed:
            future = self._running_model_analysis(command)
            if future is None or _canonical(self._commands[future][1]) != _canonical(command):
                return

            def waiting():
                return (self._model_controls.get(future, (0, None))[1] == 'pause'
                        and future not in self._model_stop_requests and not normal_stop())

            if waiting():
                previous = {key: value for key, value in self._progress['analysis'].items() if key != 'last_progress_utc'}
                self.publish_progress('analysis', {**previous, 'status': 'Paused', 'stage': 'Paused', 'instance_id': None})
                while waiting():
                    self._model_control_changed.wait(timeout=0.5)
                self.publish_progress('analysis', previous)
            if close and future not in self._model_stop_closed:
                self._model_stop_closed.add(future)
                self._progress['revision'] += 1

    def model_stop_requested(self, command, *, close=False):
        with self._lock:
            future = self._running_model_analysis(command)
            if future is None or _canonical(self._commands[future][1]) != _canonical(command):
                return False
            if close and future not in self._model_stop_closed:
                self._model_stop_closed.add(future)
                self._progress['revision'] += 1
            requested = future in self._model_stop_requests
            if requested and self._sqlite_handoff is not None and future not in self._durable_stop_requests:
                self._sqlite_handoff.register_model_stop(_encode(command),
                    {'owner_pid': os.getpid(), 'transport_instance_id': self.session_id}, command['request_id'])
                self._durable_stop_requests.add(future)
            if requested and self._model_controls.get(future, (0, None))[1] == 'end':
                return 'end'
            return requested

    def queued_optimization_stop(self, run_id, execution_scope, component_category):
        """Read an already queued stop on the serial Owner's candidate boundary."""
        with self._lock:
            if self._quiesced or self._handoff_error is not None:
                return None
            for future, (operation, command) in self._commands.items():
                if (operation == OPTIMIZATION_COMMAND and self._operations.get(future) == 'queued'
                        and not future.done() and command.get('action') == 'cancel'
                        and command.get('run_id') == run_id
                        and command.get('execution_scope') == execution_scope
                        and command.get('component_category') == component_category):
                    # The tracked queue retains this original command. The
                    # Owner's normal checkpoint write still authorizes its effect.
                    if self._sqlite_handoff is not None and future not in self._durable_stop_requests:
                        self._durable_stop_requests.add(future)
                        self._checkpoint()
                    return copy.deepcopy(command)
            return None

    def bind_business_handoff(self, binding, emit, previous=None, *, operation_scopes=None):
        """Preserve supervision through the original Owner's retained stdout."""
        self._bind_business_handoff(binding, emit, previous, operation_scopes, installed=False)

    def _bind_business_handoff(self, binding, emit, previous, operation_scopes, *, installed):
        with self._lock:
            if self._handoff_binding is not None:
                raise ValueError('BUSINESS_HANDOFF_ALREADY_BOUND')
            if type(binding) is not dict or set(binding) != {'project_id', 'scope', 'original_store'}:
                raise ValueError('BUSINESS_HANDOFF_EXACT_STORE_SCOPE_REQUIRED')
            if previous is not None:
                if installed:
                    # The installed provider transfers its own validated checkpoint document.
                    if previous['binding'] != binding:
                        raise ValueError('BUSINESS_HANDOFF_EXACT_SCHEMA_BINDING_REQUIRED')
                else:
                    validate_business_handoff(previous, binding)
                    previous = copy.deepcopy(previous)
                released = set()
                for row in previous['operations']:
                    if row['operation'] != RELEASED_CAPTURE:
                        continue
                    identity = _released_capture_evidence(row)
                    if identity is None or identity['request_id'] in self._released_capture_history:
                        raise ValueError('ORIGINAL_RELEASED_CAPTURE_HISTORY_CHANGED')
                    self._released_capture_history[identity['request_id']] = row
                    released.add((_canonical(row['origin']), identity['original_envelope_sha256']))
                self._recovered_operations = [row for row in previous['operations']
                    if row['operation'] != RELEASED_CAPTURE and not (row['operation']=='unified_assessment_capture'
                        and (_canonical(row['origin']),row['command_sha256']) in released)]
                self._recovered_operations = [row for row in self._recovered_operations
                    if not (row['operation'] in RETAINED_OPERATIONS and row['disposition'] == 'settled')
                    or _recovered_no_start_candidate(row) or _settled_capture_release_candidate(row)
                    or _saved_facade_publication_readback(row)]
                if sum(bool(_recovered_model_analyze(row) or _settled_capture_release_candidate(row)
                            or _saved_facade_publication_readback(row)) for row in self._recovered_operations)>32:
                    raise ValueError('ORIGINAL_CANONICAL_RESPONSE_CAPACITY_RELEASE_REQUIRED')
                for row in self._recovered_operations:
                    if _recovered_no_start_candidate(row) and row['readback_outcome'].get('schema_version')=='mas-canonical-model-analysis-not-started/1.0':
                        row['disposition']='unknown'  # Absence must be rechecked; terminal owning reads remain historical.
                self._opaque_unknown_groups = previous['opaque_unknown_groups']
            self._handoff_binding, self._handoff_emit = copy.deepcopy(binding), emit
            self._installed_handoff = installed
            self._operation_scopes = copy.deepcopy(operation_scopes or {})
            self._checkpoint()

    def _checkpoint(self):
        if self._handoff_emit is not None:
            try:
                if self._sqlite_handoff is not None:
                    if threading.get_ident() != self._sqlite_handoff.thread:
                        self._checkpoint_pending = True
                        return
                    with self._lock:
                        self._sqlite_handoff.checkpoint(self._business_handoff())
                        self._checkpoint_pending = False
                    return
                if self._installed_handoff:
                    with self._lock:
                        self._handoff_emit({'operation': 'original_owner_business_handoff',
                                            'business_handoff': self._business_handoff()})
                else:
                    value = self.business_handoff()
                    self._handoff_emit({'operation': 'original_owner_business_handoff',
                                        'business_handoff': value,
                                        'business_handoff_sha256': hashlib.sha256(_canonical(value)).hexdigest()})
            except Exception as error:
                if self._handoff_error is None:
                    self._handoff_error = str(error)
                self._quiesced = True
                raise

    def _checkpoint_for(self, command):
        # These existing read roles are already excluded from business recovery.
        # Their queued/running/completed counters still participate in idle safety.
        if command is None or command[0] not in (*READ_ONLY_OPERATIONS,'clear_project_run_history'):
            self._checkpoint()

    def flush_business_state(self):
        if self._sqlite_handoff is None:
            return
        with self._lock:
            if self._checkpoint_pending:
                self._checkpoint()
            for token, (request, future) in tuple(self._serial_releases.items()):
                if not future.done():
                    try:
                        future.set_result(self.read_operation(request))
                    except ValueError as error:
                        if str(error) != 'ORIGINAL_OPERATION_NOT_SETTLED_NOT_RELEASABLE':
                            future.set_exception(error)
                            continue
                        # A release can reach the serial queue just before its
                        # original operation is reconciled. Do not cache that
                        # provisional refusal as the outcome of the release.
                        self._serial_releases.pop(token)
                        future.set_result((202, _canonical({'status': 'pending',
                            'request_id': request['command']['request_id'],
                            'reason': 'ORIGINAL_RELEASE_AWAITING_OWNER_COMMIT', 'retry_authorized': False})))
                    except Exception as error:
                        future.set_exception(error)

    def model_retirement_dependencies(self, session, predecessor_ref, successor):
        """Read only unsettled exact command locators on the existing Owner queue."""
        scope = predecessor_ref['scope']

        def overlaps(operation, command, *, encoded):
            if operation not in (*CANONICAL_OPERATIONS, OPTIMIZATION_COMMAND, 'unified_project_context_save'):
                return False
            if encoded:
                if type(command) is not dict or command.get('type') != 'dict':
                    return True
                fields = command['value']
                small = {name: _decode(fields[name]) for name in ('accepted_model_ref','scope','assessment_scope',
                         'request_id','schema_version','snapshot_identity') if name in fields}
            elif type(command) is dict:
                small = command
            else:
                return True
            model = small.get('accepted_model_ref')
            if type(model) is dict:
                return model == predecessor_ref
            if operation == 'unified_assessment_capture' and small.get('schema_version') in (
                    'mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1'):
                snapshot = (small.get('snapshot_identity') or {}).get('snapshot_id')
                if snapshot is not None and snapshot != scope['snapshot_id'] and not encoded:
                    if small.get('request_id') == successor.get('original_native_request_id'):
                        from unified_assessment_r1.canonical_env_evaluator import digest
                        return digest(command) != successor.get('original_native_command_sha256')
            requested = small.get('scope') or small.get('assessment_scope') or {}
            return all(requested.get(key, item) == item for key, item in scope.items()
                       if key != 'snapshot_id')

        with self._lock:
            if type(self._handoff_binding) is not dict or self._handoff_binding.get('scope') != session:
                raise ValueError('MODEL_RETIREMENT_ORIGINAL_HANDOFF_SCOPE_REQUIRED')
            if self._handoff_error is not None:
                return ['original_business_checkpoint_unavailable']
            unresolved = [row['command_sha256'] for row in self._recovered_operations
                          if overlaps(row['operation'],row['command'],encoded=True)
                          and (row['disposition'] != 'settled' or (_model_capture_release_candidate(row)
                               and not _recovered_capture_readback(row)))]
            for future, phase in self._operations.items():
                command = self._commands.get(future)
                if command is None:
                    raise ValueError('BUSINESS_HANDOFF_ORIGINAL_COMMAND_UNAVAILABLE')
                if overlaps(*command, encoded=False) and (phase != 'settled' or (
                        command[0] == 'unified_assessment_capture'
                        and command[1].get('schema_version') in ('mas-canonical-model-native-capture/1.0', 'mas-canonical-model-native-capture/1.1')
                        and future not in self._operation_readbacks)):
                    unresolved.append(command[1].get('request_id') if type(command[1]) is dict else command[0])
            unresolved.extend(row['source_attempt_id'] for row in self._opaque_unknown_groups
                              if row['disposition'] == 'unknown' and row['binding'].get('scope') == session)
            return unresolved

    def business_handoff(self):
        with self._lock:
            return copy.deepcopy(self._business_handoff())

    def _business_handoff(self):
        origin = {'owner_pid': os.getpid(), 'transport_instance_id': self.session_id}
        operations = [*self._recovered_operations, *self._released_capture_history.values()]
        for future, phase in self._operations.items():
            command = self._commands.get(future)
            if command is None:
                raise ValueError('BUSINESS_HANDOFF_ORIGINAL_COMMAND_UNAVAILABLE')
            # The clear receipt is committed alongside its effects, identified by request ID.
            # Putting the same operation in the analysis recovery journal can strand a lost reply.
            if command[0] in (*READ_ONLY_OPERATIONS,'clear_project_run_history'):
                continue
            if self._sqlite_handoff is not None and phase == 'queued' and future not in self._durable_stop_requests:
                continue
            held = self._handoff_encodings.get(future)
            if held is None:
                encoded = _encode(command[1])
                held = (encoded, hashlib.sha256(_canonical(encoded)).hexdigest(), None)
                if self._sqlite_handoff is not None:
                    self._handoff_encodings[future] = held
            encoded, input_pin, saved_outcome = held
            outcome = {'status': 'pending'}
            if future.done():
                if saved_outcome is None:
                    try:
                        outcome = {'status': 'returned', 'response': _encode(future.result())}
                    except Exception as error:
                        outcome = {'status': 'failed', 'exception_type': type(error).__name__, 'reason': str(error)}
                    if self._sqlite_handoff is not None:
                        self._handoff_encodings[future] = (encoded, input_pin, outcome)
                else:
                    outcome = saved_outcome
            operations.append({'origin': origin, 'operation': command[0],
                'scope': self._operation_scopes.get(command[0], {}), 'command': encoded,
                'command_sha256': input_pin,
                'phase': 'unknown' if phase == 'settled' else phase, 'outcome': outcome,
                'disposition': 'settled' if phase == 'settled' else 'unknown'})
            if future in self._operation_readbacks:
                readback = json.loads(self._operation_readbacks[future][1])
                if type(readback) is dict and 'release_only_reconciliation' in readback:
                    readback = _compact_model_release_readback(readback)
                if type(readback) is dict and readback.get('schema_version') == 'mas-canonical-model-capture-result/1.0' and 'capture_recovery' in readback:
                    readback = {'schema_version':'mas-model-capture-release-readback-ref/1.0',
                                'capture_recovery':readback['capture_recovery']}
                operations[-1]['readback_outcome'] = readback
        for future in self._handoff_encodings.keys() - self._operations.keys():
            self._handoff_encodings.pop(future)
            self._durable_stop_requests.discard(future)
        return {'schema_version': 'mas-original-owner-business-handoff/1.0',
            'binding': self._handoff_binding, 'publisher': origin,
            'operations': operations, 'opaque_unknown_groups': self._opaque_unknown_groups,
            'read_replay_authorized': False, 'business_completion_inferred': False}

    @staticmethod
    def _record_recovered_readback(row, proof):
        if 'readback_outcome' in row and _canonical(row['readback_outcome']) == _canonical(proof):
            return False
        row['readback_outcome'] = copy.deepcopy(proof)
        return True

    def reconcile_handoff(self, service, *, read_original=False, read_original_analyze_rejection=None,
                          read_original_capture_acceptance=None, publish_recovered_packages=None,
                          read_assessment_original=True, assessment_only=False):
        """Use the same original read publications after existing-only recovery."""
        from .operation_settlement import _unknown_model_response, library_upload_response_unconfirmed, read_model_release_proof, settled
        with self._lock:
            changed = False
            recovered_packages = []
            uncertain_capture_settlements = []
            for row in self._recovered_operations:
                command = None
                if row['operation'] in CANONICAL_OPERATIONS:
                    if not read_assessment_original and not (read_original and _uncertain_capture_candidate(row)):
                        continue
                    if not read_original:
                        if not self._model_release_reads or row['operation'] != 'unified_assessment_analyze':
                            continue
                        command = _decode(row['command'])
                        if (type(command) is not dict or command.get('schema_version') != 'mas-canonical-model-analyze/1.0'
                                or _model_read_key(command, row['origin']) not in self._model_release_reads):
                            continue
                elif assessment_only:
                    continue
                if row['disposition'] == 'settled' and not _settled_capture_release_candidate(row):
                    continue
                response,returned = None,None
                if row['outcome']['status'] == 'returned':
                    returned = _decode(row['outcome']['response'])
                    try:
                        response = json.loads(returned[1])
                    except (ValueError, TypeError, IndexError):
                        pass
                if command is None:
                    command = _decode(row['command'])
                if row['operation']=='pipeline_library_manage' and row.get('readback_outcome') is not None:
                    response=copy.deepcopy(row['readback_outcome'])
                if row['operation'] == 'unified_project_context_save':
                    entry = getattr(service, 'project_context_entry', None)
                    view = getattr(service, 'project_data_context', {})
                    same_scope = (entry is not None and row['scope'] == {
                        'project_id': entry.original.project['project_id'], 'assessment_session_id': entry.session_id})
                    if read_original and same_scope:
                        changed |= self._record_recovered_readback(row, entry.reconcile_command(command))
                    proof = row.get('readback_outcome')
                    if proof is not None:
                        verified = (same_scope and proof.get('schema_version') == 'mas-project-context-save-outcome/1.0'
                            and proof.get('project_id') == row['scope']['project_id']
                            and proof.get('assessment_session_id') == row['scope']['assessment_session_id']
                            and proof.get('request_id') == command.get('request_id')
                            and proof.get('command_sha256') == hashlib.sha256(_canonical(command)).hexdigest()
                            and proof.get('read_only_reconciliation') is True and proof.get('status') == 'saved'
                            and proof.get('original_store_persisted') is True and bool(proof.get('revision_id')))
                    else:
                        verified = (same_scope
                        and view.get('project_id') == row['scope']['project_id']
                        and view.get('assessment_session_id') == row['scope']['assessment_session_id']
                        and view.get('status') == 'saved' and view.get('original_store_persisted') is True
                        and view.get('last_request_id') == command.get('request_id')
                        and view.get('last_command_sha256') == hashlib.sha256(_canonical(command)).hexdigest())
                elif row['operation'] == 'unified_assessment_report':
                    from unified_assessment_r1.agents.report_task import read_completed
                    pipeline = getattr(service, 'pipeline_publication_service', service)
                    owner = vars(pipeline).get('canonical_assessment')
                    proof = read_completed(owner, command) if owner is not None else None
                    verified = proof is not None
                    if verified:
                        changed |= self._record_recovered_readback(row, proof)
                elif row['operation'] == SAVED_FACADE_PUBLICATION:
                    verified=False
                    if read_original:
                        proof=_observe_saved_facade_publication(service,command)
                        if proof is not None:
                            uncertain_capture_settlements.append((row,row.get('readback_outcome'),row['disposition']))
                            changed |= self._record_recovered_readback(row,proof)
                            verified=True
                elif row['operation'] in CANONICAL_OPERATIONS:
                    # Only authenticated recovered input + the original serial namespace read can prove no start.
                    verified=False
                    if read_original and _rolled_back_capture_candidate(row):
                        from unified_assessment_r1.model_acceptance import read_rolled_back_capture
                        proof = read_rolled_back_capture(service, command, returned, original_identity=row['origin'])
                        if _rolled_back_capture_readback(row, proof):
                            uncertain_capture_settlements.append((row, row.get('readback_outcome'), row['disposition']))
                            changed |= self._record_recovered_readback(row, proof)
                            verified = True
                    if (read_original and callable(read_original_capture_acceptance)
                            and (_model_capture_release_candidate(row) or _settled_facade_capture_release_candidate(row)
                                 or _uncertain_capture_candidate(row))):
                        if row['disposition'] == 'settled' and _recovered_capture_readback(row):
                            continue
                        proof=read_original_capture_acceptance(copy.deepcopy(command),copy.deepcopy(returned),copy.deepcopy(row['origin']))
                        if type(proof) is dict and _recovered_capture_readback(row,proof):
                            if proof.get('schema_version') == 'mas-canonical-model-capture-result/1.0':
                                proof = {'schema_version':'mas-model-capture-release-readback-ref/1.0',
                                         'capture_recovery':proof['capture_recovery']}
                            if proof.get('schema_version') == 'mas-canonical-model-capture-committed-readback/1.0':
                                uncertain_capture_settlements.append((row,row.get('readback_outcome'),row['disposition']))
                            proof_changed = self._record_recovered_readback(row, proof)
                            if not proof_changed and row['disposition'] == 'settled':
                                continue
                            changed |= proof_changed
                            verified=True
                    model_read = _model_read_key(command, row['origin']) if _recovered_model_analyze(row) else None
                    explicitly_observed = model_read in self._model_release_reads
                    self._model_release_reads.discard(model_read)
                    if ((read_original or explicitly_observed) and type(returned) in (tuple, list)
                            and len(returned) == 2 and returned[0] == 200 and _unknown_model_response(command, response)):
                        proof = read_model_release_proof(service, command, response, returned[1], row['origin'])
                        if proof is not None and _model_release_readback(row, proof) is not None:
                            row['readback_outcome'] = _compact_model_release_readback(proof)
                            verified = changed = True
                    if (not verified and read_original and _recovered_model_analyze(row)
                            and callable(read_original_analyze_rejection)):
                        proof=read_original_analyze_rejection(copy.deepcopy(command),copy.deepcopy(returned),copy.deepcopy(row['origin']))
                        if type(proof) is dict and _recovered_model_observation(row,proof):
                            changed |= self._record_recovered_readback(row,proof)
                            verified=_recovered_model_readback(row,proof) and settled(service,row['operation'],command,proof)
                elif (row['operation'] in ('pipeline_import_data_package', 'pipeline_recover_data_package')
                        and command.get('schema_version') in ('mas-user-data-package-upload/1.2',
                                                             'mas-user-data-package-recovery/1.2')
                        and ((read_original and library_upload_response_unconfirmed(response, returned[0] if returned else None))
                             or (type(response) is dict and response.get('status') == 'registered'))):
                    from .operation_settlement import original_library_upload
                    from .user_data_packages_r1 import public_view, storage_mode
                    proof = original_library_upload(service, row['operation'], command)
                    public_proof = public_view(proof)
                    verified = proof is not None and (library_upload_response_unconfirmed(response,
                        returned[0] if returned else None) or (returned[0] == 200 and response == public_proof))
                    if verified:
                        controller = service.user_data_packages
                        controller.operation_publications[(storage_mode(command), command['request_id'])] = proof
                        controller.publications[command['request_id']] = proof
                        row['readback_outcome'] = public_proof
                        if callable(publish_recovered_packages):
                            recovered_packages.append(row)
                            continue
                else:
                    verified = settled(service, row['operation'], command, response,
                                       http_status=returned[0] if returned else None)
                if verified:
                    row['disposition'] = 'settled'
                    if self._handoff_emit is not None and not any(row is selected[0] for selected in uncertain_capture_settlements):
                        self._handoff_emit({'operation': 'original_owner_business_reconciliation',
                            'binding': copy.deepcopy(self._handoff_binding), 'original_operation': copy.deepcopy(row),
                            'basis': 'original_read_publication', 'old_request_replayed': False})
                    changed = True
            if changed:
                self._recovered_operations = [row for row in self._recovered_operations if row['disposition'] != 'settled'
                    or _recovered_model_readback(row) or _settled_capture_release_candidate(row) or _retained_optimization_refusal(row)
                    or _saved_facade_publication_readback(row)]
                self._revision += 1
                try:
                    self._checkpoint()
                except Exception:
                    for row, previous, disposition in uncertain_capture_settlements:
                        row['disposition'] = disposition
                        if previous is None:row.pop('readback_outcome',None)
                        else:row['readback_outcome'] = previous
                    raise
                if self._handoff_emit is not None:
                    for row, _, _ in uncertain_capture_settlements:
                        self._handoff_emit({'operation':'original_owner_business_reconciliation',
                            'binding':copy.deepcopy(self._handoff_binding),'original_operation':copy.deepcopy(row),
                            'basis':'original_read_publication','old_request_replayed':False})
        if recovered_packages:
            # HTTP admission acquires transport then activity. Publish outside the activity lock.
            try:
                publish_recovered_packages(service.user_data_packages)
            except (ValueError, TypeError, KeyError, OSError, RuntimeError, sqlite3.Error):
                return  # The original rows remain retained until their exact view can be published.
            with self._lock:
                for row in recovered_packages:
                    row['disposition'] = 'settled'
                    if self._handoff_emit is not None:
                        self._handoff_emit({'operation': 'original_owner_business_reconciliation',
                            'binding': copy.deepcopy(self._handoff_binding), 'original_operation': copy.deepcopy(row),
                            'basis': 'original_read_publication', 'old_request_replayed': False})
                self._recovered_operations = [row for row in self._recovered_operations if row not in recovered_packages]
                self._revision += 1
                self._checkpoint()

    def bind_spent_business_handoff(self, selected):
        with self._lock:
            if self._handoff_binding is not None:
                raise ValueError('ORIGINAL_SPENT_BUSINESS_HANDOFF_ALREADY_BOUND')
            keys = frozenset((row['operation'],row['request_id']) for row in selected
                             if row['disposition'] == 'user_abandoned_historical_unknown')
            if len(keys) != len(selected):
                raise ValueError('ORIGINAL_SPENT_BUSINESS_HANDOFF_SELECTION_CHANGED')
            self._spent_business_handoff = keys

    def _check_recovered_overlap(self, operation, command):
        if operation in READ_ONLY_OPERATIONS:
            return
        if type(command) is dict and ((operation,command.get('request_id')) in self._spent_business_handoff
                or operation=='unified_assessment_capture' and command.get('request_id') in self._released_capture_history):
            raise queue.Full(UNKNOWN_REPLAY_REFUSED)
        renamed_optimization_start = False
        for row in self._recovered_operations:
            if row['operation'] != operation:
                continue
            retained = (_recovered_model_readback(row) or _settled_capture_release_candidate(row) or _saved_facade_publication_readback(row))
            if row['scope'] and row['scope'] != self._operation_scopes.get(operation, {}) and not retained:
                continue
            if row['disposition'] == 'settled' and not retained:
                response = _retained_optimization_refusal(row)
                if response is not None:
                    prior = _decode(row['command'])
                    if prior['request_id'] == command.get('request_id'):
                        if prior == command:
                            raise OptimizationStartNotQueued(response)
                        raise queue.Full('EIGHT_AGENT_OPERATION_IDEMPOTENCY_CONFLICT')
                continue
            prior = _decode(row['command'])
            replay = prior == command
            if type(prior) is dict and type(command) is dict:
                replay = replay or (prior.get('request_id') is not None and prior.get('request_id') == command.get('request_id'))
                identity_fields = {'request_id'} | ({'operation_generation_sha256'} if operation == 'unified_assessment_analyze' else set())
                replay = replay or ({key: value for key, value in prior.items() if key not in identity_fields} ==
                                    {key: value for key, value in command.items() if key not in identity_fields})
            if replay:
                if (operation == OPTIMIZATION_COMMAND and command.get('action') == 'start'
                        and prior.get('request_id') != command.get('request_id')):
                    renamed_optimization_start = True
                    continue  # An exact unresolved ID takes precedence over a renamed conflict.
                raise queue.Full(UNKNOWN_REPLAY_REFUSED)
        if renamed_optimization_start:
            raise OptimizationStartNotQueued()
        # Historical opaque groups provide no per-command conflict proof.
        # Fresh commands still pass their original Owner/Store precondition gates.

    def record_unqueued_optimization_start(self, command, response):
        """Persist the exact transport refusal using the existing Owner handoff."""
        with self._lock:
            if self._handoff_binding is None or self._handoff_error is not None:
                raise ValueError('OPTIMIZATION_EXACT_OWNER_HANDOFF_REQUIRED')
            encoded = _encode(command)
            self._recovered_operations.append({
                'origin': {'owner_pid': os.getpid(), 'transport_instance_id': self.session_id},
                'operation': OPTIMIZATION_COMMAND, 'scope': copy.deepcopy(self._operation_scopes.get(OPTIMIZATION_COMMAND, {})),
                'command': encoded, 'command_sha256': hashlib.sha256(_canonical(encoded)).hexdigest(),
                'outcome': {'status': 'returned', 'response': _encode(response)}, 'phase': 'unknown',
                'disposition': 'settled'})
            self._revision += 1
            try:
                self._checkpoint()
            except Exception:
                self._recovered_operations.pop()
                raise

    def observe_optimization_start_admission(self, command):
        """After a serial journal miss, exclude admitted or unresolved commands."""
        from .operation_settlement import optimization_start_refused
        request = command['request_id']
        with self._lock:
            if self._handoff_binding is None or self._handoff_error is not None or self._opaque_unknown_groups:
                return 'unknown', 'OPTIMIZATION_ORIGINAL_ADMISSION_HISTORY_UNAVAILABLE'
            for future, (operation, prior) in self._commands.items():
                if operation != OPTIMIZATION_COMMAND or prior.get('request_id') != request:
                    continue
                if prior == command and self._operations.get(future) == 'settled':
                    status, raw = future.result()
                    value = json.loads(raw)
                    if optimization_start_refused(command, value, status):
                        return 'refused', value['reason']
                return 'unknown', 'OPTIMIZATION_ORIGINAL_REQUEST_ADMISSION_UNSETTLED'
            for row in self._recovered_operations:
                if row['operation'] != OPTIMIZATION_COMMAND:
                    continue
                prior = _decode(row['command'])
                if prior.get('request_id') == request:
                    response = _retained_optimization_refusal(row) if row['disposition'] == 'settled' else None
                    if prior == command and response is not None:
                        return 'refused', json.loads(response[1])['reason']
                    return 'unknown', 'OPTIMIZATION_ORIGINAL_REQUEST_ADMISSION_UNSETTLED'
                if (row['disposition'] != 'settled' and
                        {k:v for k,v in prior.items() if k != 'request_id'} == {k:v for k,v in command.items() if k != 'request_id'}):
                    return 'unknown', UNKNOWN_REPLAY_REFUSED
            return 'not_accepted', 'OPTIMIZATION_ORIGINAL_START_NOT_ACCEPTED'

    def publish_host_binding(self, value):
        with self._lock:
            self._host_binding = copy.deepcopy({**value, 'owner_pid': os.getpid(),
                                               'transport_instance_id': self.session_id})

    def host_binding(self, command):
        from .host_binding import evaluate_host_binding
        with self._lock:
            snapshot = copy.deepcopy(self._host_binding)
        return evaluate_host_binding(command, snapshot)

    def track_queue(self, original, operation=None):
        return TrackedQueue(original, self, operation)

    def publish(self, runs):
        active = unresolved = 0
        # Called only by the serial Owner. Publication does not recover tasks
        # or read Store; the service already owns these published records.
        for state in runs.values():
            status = state.get('task_status')
            if status not in ('pending', 'running', 'waiting', 'completed', 'failed', 'cancelled'):
                with self._lock:
                    self._roles = None
                return
            active += status in ('pending', 'running')
            roles = state.get('roles')
            if type(roles) is not dict:
                with self._lock:
                    self._roles = None
                return
            for role in roles.values():
                dispatch = role.get('dispatch') or {}
                if (dispatch.get('status') in ('intent', 'unknown') or
                    (dispatch.get('status') == 'completed' and
                     (dispatch.get('tool') or {}).get('side_effect') == 'write' and
                     dispatch.get('operation_outcome') != 'settled')):
                    unresolved += 1
        with self._lock:
            self._roles = (active, unresolved)
            self._published_revision = self._revision
            self._release_cancelled_independent()

    def reconcile_agent_starts(self, runs):
        """Use already-published original Store reads on the serial Owner thread.

        A transport Future may have failed after the original run was saved.
        Its exact persisted command resolves that transport uncertainty. Role
        dispatches remain separately checked by publish(); an unresolved tool
        write cannot be cleared merely because its parent run exists.
        """
        with self._lock:
            for future, phase in list(self._operations.items()):
                command = self._commands.get(future)
                if phase != 'unknown' or command is None or command[0] != 'agent_start':
                    continue
                raw = json.dumps(command[1], sort_keys=True, ensure_ascii=False,
                                 separators=(',', ':'), allow_nan=False).encode('utf-8')
                run_id = 'mas-agent-run:sha256:' + hashlib.sha256(raw).hexdigest()
                state = runs.get(run_id)
                if (type(state) is dict and state.get('run_id') == run_id and
                    state.get('command') == command[1]):
                    self._operations.pop(future)
                    self._commands.pop(future)
                    self._revision += 1
                    self._checkpoint()

    def _snapshot(self):
        phases = list(self._operations.values())
        roles = self._roles or (0, 0)
        recovered = sum(row['disposition'] != 'settled' for row in self._recovered_operations)
        opaque = (sum(group['unknown_writes'] for group in self._opaque_unknown_groups)
                  if all(group['unknown_writes'] is not None for group in self._opaque_unknown_groups) else None)
        return {'schema_version': 'mas-project-idle-safety/1.0',
                'owner_session_id': self.session_id, 'owner_pid': os.getpid(),
                'transport_instance_id': self.session_id, 'revision': self._revision,
                'active_tasks': roles[0] + phases.count('running'),
                'queued_tasks': phases.count('queued'),
                'unresolved_operations': roles[1] + phases.count('unknown') + recovered,
                'pending_saves': phases.count('running'),
                'unknown_writes': roles[1] + phases.count('unknown') + recovered,
                'business_recovery': {'exact_unknown_operations': recovered,
                    'opaque_unknown_operations': opaque, 'old_request_replay_authorized': False,
                    'checkpoint_error': self._handoff_error},
                'readiness': ('known' if self._handoff_error is None and self._roles is not None and
                              self._published_revision == self._revision else 'unknown'),
                'quiesced': self._quiesced}

    def snapshot(self):
        with self._lock:
            return self._snapshot()

    def clear_run_history(self, command, namespace, service):
        """Serial, installation-wide retirement; commit before updating any live readers."""
        from .sqlite_business_handoff import RUN_HISTORY_OPERATIONS
        from standalone_r1 import runtime_state
        store = self._sqlite_handoff
        if store is None or store.owner is not namespace.owner:
            raise ValueError('RUN_HISTORY_ORIGINAL_STORE_REQUIRED')
        key = command['request_id']
        with self._lock, store.owner._mutex:
            prior = runtime_state._read(store.db, 'mas_run_history_clear_v1', key)
            if prior is not None:
                if prior['command_sha256'] != hashlib.sha256(_canonical(command)).hexdigest():
                    raise ValueError('RUN_HISTORY_REQUEST_CHANGED')
                return prior, False
            if (self._quiesced or self._independent_reservation is not None or self._handoff_error
                    or self._roles is None or self._roles[0] or self._serial_releases
                    or any(group['disposition'] == 'unknown' for group in self._opaque_unknown_groups)
                    or any(row['disposition'] != 'settled' and row['operation'] not in RUN_HISTORY_OPERATIONS
                           for row in self._recovered_operations)
                    or any(phase == 'unknown' and self._commands[f][0] not in RUN_HISTORY_OPERATIONS
                           for f, phase in self._operations.items())
                    or any(phase in ('running','queued') and self._commands.get(f) != ('clear_project_run_history',command)
                           for f, phase in self._operations.items())):
                raise ValueError('RUN_HISTORY_OWNER_BUSY')
            with store.owner._transaction():
                if store.db.execute("SELECT 1 FROM reviewed_material_jobs WHERE state='RUNNING' LIMIT 1").fetchone():
                    raise ValueError('RUN_HISTORY_OWNER_BUSY')
                head, handoff = store.retire_run_history_in_transaction(key, command['retire_assessment'],
                    command['project_id'], command['assessment_session_id'], service,
                    {'owner_pid': os.getpid(), 'transport_instance_id': self.session_id})
                jobs = namespace._purge_scientific_inputs_in_transaction(key)
                journals = namespace._purge_run_journals_in_transaction(key)
                sessions = namespace._reset_model_results_in_transaction(key)
                receipt = {'schema_version':'mas-run-history-clear-receipt/1.0','status':'cleared',
                    'request_id':key,'command_sha256':hashlib.sha256(_canonical(command)).hexdigest(),
                    'scope':'all_projects','original_store_persisted':True,'model_sessions_preserved':sessions,
                    'removed':{**handoff,**jobs,**journals}}
                runtime_state._write(store.db,'mas_run_history_clear_v1',key,receipt)
                runtime_state._write(store.db,'mas_run_history_clear_v1','current',receipt)
            store._head = head
            store._content.clear()
            store._rows = {k:v for k,v in store._rows.items() if head is not None and k in head['operations']}
            self._spent_business_handoff |= store.retired_run_requests()
            def retired(operation, body):
                return isinstance(body,dict) and (operation,body.get('request_id')) in self._spent_business_handoff
            self._recovered_operations = [r for r in self._recovered_operations if not retired(r['operation'],_decode(r['command']))]
            for future, (operation, body) in list(self._commands.items()):
                if retired(operation,body):
                    self._commands.pop(future)
                    self._operations.pop(future,None)
                    self._operation_readbacks.pop(future,None)
                    self._handoff_encodings.pop(future,None)
                    self._durable_stop_requests.discard(future)
            self._progress.update(analysis=None, publication=None, optimization=None, revision=self._progress['revision']+1)
            self._revision += 1
            return receipt, True

    def _release_with_checkpoint(self, request, *, recovered=None, future=None, capture_proof=None):
        command=request['command'];request_id=command['request_id']
        if recovered is not None:
            index=self._recovered_operations.index(recovered)
            origin=recovered['origin'];response=recovered['outcome'];encoded_sha=recovered['command_sha256']
        else:
            operation=self._commands[future];phase=self._operations[future]
            readback=self._operation_readbacks.get(future)
            origin={'owner_pid':os.getpid(),'transport_instance_id':self.session_id}
            if capture_proof is not None:
                response={'status':'returned','response':_encode(future.result())}
                encoded_sha=hashlib.sha256(_canonical(_encode(command))).hexdigest()
        if capture_proof is not None:
            identity=_encode({'request_id':request_id,'original_command_sha256':capture_proof['original_command_sha256'],
                              'original_envelope_sha256':encoded_sha})
            history={'origin':origin,'operation':RELEASED_CAPTURE,'scope':capture_proof['scope'],'command':identity,
                     'command_sha256':hashlib.sha256(_canonical(identity)).hexdigest(),'phase':'unknown',
                     'disposition':'settled','outcome':response,'readback_outcome':capture_proof}
            if request_id in self._released_capture_history or _released_capture_evidence(history) is None:
                raise ValueError('ORIGINAL_RELEASED_CAPTURE_HISTORY_CHANGED')
            self._released_capture_history[request_id]=history
        if recovered is not None:
            self._recovered_operations.pop(index)
        else:
            self._operations.pop(future);self._commands.pop(future);self._operation_readbacks.pop(future,None)
        self._revision+=1
        try:
            self._checkpoint()
        except Exception:
            if capture_proof is not None:self._released_capture_history.pop(request_id)
            if recovered is not None:
                self._recovered_operations.insert(index,recovered)
            else:
                self._operations[future]=phase;self._commands[future]=operation
                if readback is not None:self._operation_readbacks[future]=readback
            raise
        return 200,_canonical({'status':'released','request_id':request_id})

    def _read_released_capture(self, request):
        command=request['command'];row=self._released_capture_history.get(command['request_id'])
        if row is None or request['operation'] != 'unified_assessment_capture':
            return None
        origin=request.get('original_owner_origin',{'owner_pid':os.getpid(),'transport_instance_id':self.session_id})
        if row['origin'] != origin:
            return 404,_canonical({'status':'unknown','request_id':command['request_id'],'retry_authorized':False})
        identity=_released_capture_evidence(row)
        if (identity is None or hashlib.sha256(_canonical(command)).hexdigest()!=identity['original_command_sha256']
                or hashlib.sha256(_canonical(_encode(command))).hexdigest()!=identity['original_envelope_sha256']):
            raise ValueError('ORIGINAL_OPERATION_READ_CONTENT_CONFLICT')
        if request['action']=='release':
            return 200,_canonical({'status':'released','request_id':command['request_id']})
        return 200,_canonical(row['readback_outcome'])

    def _read_recovered_model_operation(self, command):
        origin=command['original_owner_origin']
        if ((command['operation'],command['command'].get('schema_version')) not in (('unified_assessment_analyze','mas-canonical-model-analyze/1.0'),('unified_assessment_capture','mas-canonical-model-native-capture/1.0'), ('unified_assessment_capture', 'mas-canonical-model-native-capture/1.1'),('unified_assessment_capture','mas-canonical-building-facade-native-capture/1.0'),
                (SAVED_FACADE_PUBLICATION,'mas-canonical-model-facade-publication-command/1.0')) or type(origin) is not dict
            or set(origin)!={'owner_pid','transport_instance_id'} or type(origin['owner_pid']) is not int
            or origin['owner_pid']<=0 or type(origin['transport_instance_id']) is not str or not origin['transport_instance_id']):
            raise ValueError('EXACT_ORIGINAL_RECOVERED_OWNER_ORIGIN_REQUIRED')
        rows=[row for row in self._recovered_operations if (_recovered_model_analyze(row) or _settled_capture_release_candidate(row)
            or _uncertain_capture_candidate(row) or _rolled_back_capture_candidate(row)
            or row['operation']==SAVED_FACADE_PUBLICATION) and row['operation']==command['operation']
            and row['origin']==origin and _decode(row['command']).get('request_id')==command['command']['request_id']]
        if not rows:
            return 404,_canonical({'status':'unknown','request_id':command['command']['request_id'],
                'reason':'ORIGINAL_OPERATION_NOT_RETAINED_DO_NOT_RESUBMIT','retry_authorized':False})
        if len(rows)!=1 or _canonical(_decode(rows[0]['command']))!=_canonical(command['command']):
            raise ValueError('ORIGINAL_OPERATION_READ_CONTENT_CONFLICT')
        row=rows[0]
        if row['operation']==SAVED_FACADE_PUBLICATION:
            published=_saved_facade_publication_readback(row)
            if published is None:
                if command['action']=='release':raise ValueError('ORIGINAL_OPERATION_NOT_SETTLED_NOT_RELEASABLE')
                return 503,_canonical({'status':'unknown','request_id':command['command']['request_id'],
                    'reason':'ORIGINAL_SAVED_FACADE_PUBLICATION_UNCONFIRMED','retry_authorized':False})
            if command['action']=='read':return published
            return self._release_with_checkpoint(command,recovered=row)
        release_readback = _model_release_readback(row) if row['disposition'] == 'settled' else None
        if row['disposition']!='settled' or not (release_readback is not None or _recovered_model_readback(row) or _recovered_capture_readback(row)):
            if command['action']=='release':raise ValueError('ORIGINAL_OPERATION_NOT_SETTLED_NOT_RELEASABLE')
            if _recovered_model_analyze(row) and row['outcome']['status'] == 'returned':
                from .operation_settlement import _unknown_model_response
                returned = _decode(row['outcome']['response'])
                try:
                    unknown_summary = returned[0] == 200 and _unknown_model_response(command['command'], json.loads(returned[1]))
                except (IndexError, TypeError, ValueError):
                    unknown_summary = False
                if unknown_summary:
                    self._model_release_reads.add(_model_read_key(command['command'], origin))
                    return returned
            if _recovered_model_observation(row):return 503,_canonical(row['readback_outcome'])
            return 503,_canonical({'status':'unknown','request_id':command['command']['request_id'],
                'reason':'ORIGINAL_OPERATION_OWNING_NO_START_PROOF_UNAVAILABLE','retry_authorized':False})
        if command['action']=='release':
            if _uncertain_capture_readback_matches(row) or _rolled_back_capture_readback(row):
                return self._release_with_checkpoint(command,recovered=row,capture_proof=row['readback_outcome'])
            self._recovered_operations.remove(row);self._revision+=1;self._checkpoint()
            return 200,_canonical({'status':'released','request_id':command['command']['request_id']})
        outcome = release_readback or row['readback_outcome']
        if outcome.get('schema_version') == 'mas-model-capture-release-readback-ref/1.0':
            returned = _decode(row['outcome']['response'])
            outcome = {**json.loads(returned[1]),'capture_recovery':outcome['capture_recovery']}
        return (422 if _recovered_model_no_start(row) else 200),_canonical(outcome)

    def original_analysis_recovery(self, scope):
        """Exact bounded locators only; no Store reads or automatic continuation."""
        from unified_assessment_r1.reference_publication_recovery import rejection
        result={'schema_version':'mas-original-analysis-recovery-locators/1.0','operations':[]}
        if type(scope) is not dict:return result
        with self._lock:
            rows=[]
            for future,(operation,command) in self._commands.items():
                if operation!='unified_assessment_analyze' or not future.done():continue
                try:returned=future.result()
                except Exception:continue
                rows.append((operation,command,returned,{'owner_pid':os.getpid(),'transport_instance_id':self.session_id}))
            for row in self._recovered_operations:
                if row['operation']!='unified_assessment_analyze' or row.get('outcome',{}).get('status')!='returned':continue
                rows.append((row['operation'],_decode(row['command']),_decode(row['outcome']['response']),row['origin']))
            for operation,command,returned,origin in rows:
                if not rejection(command,returned) or any(command['scope'].get(k)!=scope.get(k) for k in ('project_id','assessment_session_id','catalogue_ref')):continue
                result['operations'].append({'operation':operation,'command':copy.deepcopy(command),
                    'original_command_sha256':hashlib.sha256(_canonical(command)).hexdigest(),
                    'original_owner_origin':copy.deepcopy(origin),'original_response':{'status':returned[0],
                        'bytes':len(returned[1]),'sha256':hashlib.sha256(returned[1]).hexdigest()},
                    'scientific_input_ref':{k:copy.deepcopy(command[k]) for k in ('preparation_id','scope','input_sha256')}})
        if len(result['operations'])>32:raise ValueError('ORIGINAL_CANONICAL_RESPONSE_CAPACITY_RELEASE_REQUIRED')
        return result

    def _read_reference_publication(self, command, callback):
        from unified_assessment_r1.reference_publication_recovery import reference_command,rejection,origin_valid,proof,CONTROL
        if command['operation']!='unified_assessment_analyze' or not reference_command(command['command']):return None
        with self._lock:
            self._check_identity(command['expected_owner_session_id'],command['expected_owner_pid'])
            origin=command.get('original_owner_origin')
            recovered=origin is not None
            if recovered:
                if not origin_valid(origin):raise ValueError('EXACT_ORIGINAL_RECOVERED_OWNER_ORIGIN_REQUIRED')
                rows=[row for row in self._recovered_operations if row['operation']==command['operation']
                    and row['origin']==origin and _decode(row['command']).get('request_id')==command['command']['request_id']]
                if not rows:return 404,_canonical({'status':'unknown','reason':'ORIGINAL_OPERATION_NOT_RETAINED_DO_NOT_RESUBMIT','request_id':command['command']['request_id'],'retry_authorized':False})
                if len(rows)!=1 or _canonical(_decode(rows[0]['command']))!=_canonical(command['command']):raise ValueError('ORIGINAL_OPERATION_READ_CONTENT_CONFLICT')
                row=rows[0]
                if row.get('outcome',{}).get('status')!='returned':return 503,_canonical({'status':'unknown','reason':'ORIGINAL_REFERENCE_REJECTION_NOT_PROVED','retry_authorized':False})
                returned=_decode(row['outcome']['response']);cached=row.get('readback_outcome')
            else:
                rows=[future for future,original in self._commands.items() if original[0]==command['operation'] and original[1].get('request_id')==command['command']['request_id']]
                if not rows:return None
                if len(rows)!=1 or _canonical(self._commands[rows[0]][1])!=_canonical(command['command']):raise ValueError('ORIGINAL_OPERATION_READ_CONTENT_CONFLICT')
                row=rows[0]
                if not row.done():return None
                try:returned=row.result()
                except Exception:return None
                origin={'owner_pid':os.getpid(),'transport_instance_id':self.session_id}
                cached_returned=self._operation_readbacks.get(row)
                cached=json.loads(cached_returned[1]) if cached_returned else None
            if not rejection(command['command'],returned):
                if not recovered:return None
                if command['action']=='release':raise ValueError('ORIGINAL_OPERATION_NOT_SETTLED_NOT_RELEASABLE')
                return returned
            qualified=proof(command['command'],returned,origin,cached)
            if command['action']=='release':
                if not qualified:raise ValueError('ORIGINAL_OPERATION_NOT_SETTLED_NOT_RELEASABLE')
                if recovered:self._recovered_operations.remove(row)
                else:
                    self._operations.pop(row);self._commands.pop(row);self._operation_readbacks.pop(row,None)
                self._revision+=1;self._checkpoint()
                return 200,_canonical({'status':'released','request_id':command['command']['request_id']})
            if qualified:return 200,_canonical(cached)
        # Never hold Activity's admission lock while entering the original queue.
        observed=None
        if callable(callback):
            try:observed=callback(copy.deepcopy(command['command']),returned,copy.deepcopy(origin))
            except Exception:pass  # Original response/uncertainty is retained exactly.
        if type(observed) is tuple and observed[0]==202:return observed
        if type(observed) is tuple and observed[0]==200:
            try:
                wrapper=json.loads(observed[1]);value=wrapper.get('observation')
                if wrapper.get('schema_version')!=CONTROL or not proof(command['command'],returned,origin,value):return returned
                with self._lock:
                    self._check_identity(command['expected_owner_session_id'],command['expected_owner_pid'])
                    if recovered:
                        if row not in self._recovered_operations:return returned
                        changed = self._record_recovered_readback(row,value) or row['disposition'] != 'settled'
                        row['disposition']='settled'
                    else:
                        if row not in self._commands:return returned
                        receipt = (200,_canonical(value))
                        changed = self._operation_readbacks.get(row) != receipt or self._operations[row] != 'settled'
                        self._operation_readbacks[row]=receipt;self._operations[row]='settled'
                    if changed:
                        self._revision+=1;self._checkpoint()
                return 200,_canonical(value)
            except (ValueError,TypeError,KeyError):pass
        return returned

    def read_operation(self, command, *, read_original=None, continue_reference=None):
        """Read the original retained Future; never submit or recover business work."""
        required={'expected_owner_session_id','expected_owner_pid','operation','command','action'}
        if (type(command) is not dict or set(command) not in (required,required|{'original_owner_origin'})
                or command['operation'] not in RETAINED_OPERATIONS
                or command['action'] not in ('read', 'release') or type(command['command']) is not dict
                or type(command['command'].get('request_id')) is not str):
            raise ValueError('EXACT_ORIGINAL_OPERATION_READ_REQUIRED')
        if (self._sqlite_handoff is not None and command['action'] == 'release'
                and threading.get_ident() != self._sqlite_handoff.thread):
            from concurrent.futures import Future, TimeoutError
            token = hashlib.sha256(_canonical(command)).digest()
            with self._lock:
                self._check_identity(command['expected_owner_session_id'], command['expected_owner_pid'])
                if token not in self._serial_releases:
                    if len(self._serial_releases) >= 32:
                        expired = next((key for key, (_, item) in self._serial_releases.items() if item.done()), None)
                        if expired is None:
                            raise ValueError('ORIGINAL_RELEASE_CAPACITY_REACHED')
                        self._serial_releases.pop(expired)
                    self._serial_releases[token] = (copy.deepcopy(command), Future())
                _, release = self._serial_releases[token]
            try:
                return release.result(timeout=2)
            except TimeoutError:
                return 202, _canonical({'status':'pending', 'request_id':command['command']['request_id'],
                    'reason':'ORIGINAL_RELEASE_AWAITING_OWNER_COMMIT', 'retry_authorized':False})
        reference=self._read_reference_publication(command,continue_reference)
        if reference is not None:return reference
        with self._lock:
            self._check_identity(command['expected_owner_session_id'], command['expected_owner_pid'])
            released=self._read_released_capture(command)
            if released is not None:return released
            if 'original_owner_origin' in command:return self._read_recovered_model_operation(command)
            rows = [(future, original) for future, original in self._commands.items()
                    if original[0] == command['operation']
                    and original[1].get('request_id') == command['command']['request_id']]
            if not rows:
                return 404, _canonical({'status': 'unknown', 'request_id': command['command']['request_id'],
                    'reason': 'ORIGINAL_OPERATION_NOT_RETAINED_DO_NOT_RESUBMIT', 'retry_authorized': False})
            if len(rows) != 1 or _canonical(rows[0][1][1]) != _canonical(command['command']):
                raise ValueError('ORIGINAL_OPERATION_READ_CONTENT_CONFLICT')
            future = rows[0][0]
            needs_readback=(command['operation']=='pipeline_library_manage' and future.done()
                and self._operations[future]!='settled' and callable(read_original))
        if needs_readback:
            # Only the existing Owner queue may read its original durable writers.
            try:readback=read_original(copy.deepcopy(rows[0][1][1]))
            except Exception:readback=None
            if type(readback) is tuple and len(readback)==2 and readback[0]==200 and type(readback[1]) is bytes:
                value=json.loads(readback[1]);original=rows[0][1][1]
                if (value.get('status')=='completed' and value.get('operation_outcome')=='settled'
                        and value.get('original_command_sha256')==hashlib.sha256(_canonical(original)).hexdigest()
                        and all(value.get(key)==original.get(key) for key in
                            ('request_id','project_id','assessment_session_id','action','release_ref'))):
                    with self._lock:
                        if future in self._commands:
                            retain = _requires_client_release(rows[0][1])
                            if retain:
                                changed = self._operation_readbacks.get(future) != readback or self._operations[future] != 'settled'
                                self._operation_readbacks[future]=readback
                                self._operations[future]='settled'
                            else:
                                changed = True
                                self._operations.pop(future,None)
                                self._commands.pop(future,None)
                                self._operation_readbacks.pop(future,None)
                            if changed:
                                self._revision+=1;self._checkpoint()
                            if not retain:
                                return readback
        with self._lock:
            self._check_identity(command['expected_owner_session_id'],command['expected_owner_pid'])
            if future not in self._commands:
                return 404,_canonical({'status':'unknown','request_id':command['command']['request_id'],
                    'reason':'ORIGINAL_OPERATION_NOT_RETAINED_DO_NOT_RESUBMIT','retry_authorized':False})
            if command['action'] == 'release':
                if self._operations[future] != 'settled':
                    raise ValueError('ORIGINAL_OPERATION_NOT_SETTLED_NOT_RELEASABLE')
                if command['operation'] == SAVED_FACADE_PUBLICATION:
                    return self._release_with_checkpoint(command,future=future)
                if command['operation'] == 'unified_assessment_capture' and future in self._operation_readbacks:
                    proof=json.loads(self._operation_readbacks[future][1])
                    if proof.get('schema_version') in ('mas-canonical-model-capture-committed-readback/1.0',
                            'mas-canonical-model-capture-rollback-readback/1.0'):
                        return self._release_with_checkpoint(command,future=future,capture_proof=proof)
                self._operations.pop(future)
                self._commands.pop(future)
                self._operation_readbacks.pop(future,None)
                self._revision += 1
                self._checkpoint()
                return 200, _canonical({'status': 'released', 'request_id': command['command']['request_id']})
            if future in self._operation_readbacks:return self._operation_readbacks[future]
            if not future.done() or (command['operation']==SAVED_FACADE_PUBLICATION and self._operations[future] in ('queued','running')):
                return 202, _canonical({'status': 'pending', 'request_id': command['command']['request_id'],
                    'reason': 'ORIGINAL_OWNER_OPERATION_CONTINUES_DO_NOT_RESUBMIT', 'retry_authorized': False})
            try:
                status, raw = future.result()
                if type(status) is not int or type(raw) is not bytes:
                    raise ValueError('ORIGINAL_OPERATION_RESPONSE_REQUIRED')
                if (status == 200 and command['operation'] == 'unified_assessment_analyze'
                        and self._operations[future] == 'unknown'
                        and command['command'].get('schema_version') == 'mas-canonical-model-analyze/1.0'):
                    from .operation_settlement import _unknown_model_response
                    if _unknown_model_response(command['command'], json.loads(raw)):
                        self._model_release_reads.add(_model_read_key(command['command'],
                            {'owner_pid': os.getpid(), 'transport_instance_id': self.session_id}))
                if self._operations[future] == 'unknown':
                    if command['operation']==SAVED_FACADE_PUBLICATION and self._handoff_error is not None:
                        return 503,_canonical({'status':'unknown','request_id':command['command']['request_id'],
                            'reason':'ORIGINAL_SAVED_FACADE_PUBLICATION_CHECKPOINT_UNCONFIRMED','retry_authorized':False})
                    if status==503 and command['operation'] in (SAVED_FACADE_PUBLICATION,'unified_assessment_capture'):
                        self._read_reconciliation_requested.add(future)
                return status, raw
            except Exception as error:
                return 503, _canonical({'status': 'unknown', 'request_id': command['command']['request_id'],
                    'reason': 'ORIGINAL_OPERATION_RESPONSE_UNKNOWN_DO_NOT_RESUBMIT',
                    'first_error': str(error), 'retry_authorized': False})

    def quiesce(self, *, expected_owner_session_id, expected_owner_pid):
        with self._lock:
            self._check_identity(expected_owner_session_id, expected_owner_pid)
            value = self._snapshot()
            safe = value['readiness'] == 'known' and not any(value[key] for key in
                ('active_tasks', 'queued_tasks', 'unresolved_operations', 'pending_saves', 'unknown_writes'))
            if safe:
                self._quiesced = True
            return self._snapshot()

    def resume(self, *, expected_owner_session_id, expected_owner_pid):
        with self._lock:
            self._check_identity(expected_owner_session_id, expected_owner_pid)
            if self._independent_reservation is not None:
                raise ValueError('INDEPENDENT_CAPTURE_RESERVATION_REQUIRES_NORMAL_CLOSE')
            self._quiesced = False
            return self._snapshot()

    def reserve_independent_capture(self, command):
        """Reserve the existing three queues; historical UNKNOWN is unchanged."""
        from .independent_capture import validate_reservation_command, canonical
        command = validate_reservation_command(command)
        encoded = canonical(command)
        with self._lock:
            self._check_identity(command['expected_owner_session_id'], command['expected_owner_pid'])
            prior = self._independent_history.get(command['transition_id'])
            if prior is not None:
                if prior['command_raw'] != encoded:
                    raise ValueError('INDEPENDENT_CAPTURE_TRANSITION_CONTENT_CONFLICT')
                return self._independent_view(prior)
            binding = self.host_binding({'binding': command['binding'], 'host_expectation': command['host_expectation']})
            if binding['binding']['mode_id'] != 'material_mode':
                raise ValueError('INDEPENDENT_CAPTURE_MATERIAL_MODE_REQUIRED')
            value = self._snapshot()
            if self._quiesced or value['readiness'] != 'known' or any(value[key] for key in
                    ('active_tasks', 'queued_tasks', 'unresolved_operations', 'pending_saves', 'unknown_writes')):
                raise ValueError('INDEPENDENT_CAPTURE_CURRENT_OWNER_NOT_IDLE')
            import uuid
            record = {'command': command, 'command_raw': encoded, 'reservation_id': uuid.uuid4().hex,
                      'status': 'held', 'submissions': {}, 'cancel_requested': False, 'close_requested': False,
                      'quiescence': value, 'binding': binding}
            self._independent_history[command['transition_id']] = record
            self._independent_reservation = record
            self._quiesced = True
            return self._independent_view(record)

    def _independent_view(self, record):
        command = record['command']
        return {'schema_version': 'mas-independent-capture-reservation/1.0',
                'status': record['status'], 'reservation_id': record['reservation_id'],
                'transition_id': command['transition_id'], 'old_invocation_ref': copy.deepcopy(command['old_invocation_ref']),
                'old_outcome': 'unknown', 'old_request_replay_authorized': False,
                'new_request_id': command['new_request_id'], 'binding': copy.deepcopy(command['binding']),
                'host_expectation': copy.deepcopy(command['host_expectation']),
                'host_action': copy.deepcopy(command['host_action']),
                'source_refs': copy.deepcopy(command['source_refs']), 'new_nonce': command['new_nonce'],
                'owner_session_id': self.session_id, 'owner_pid': os.getpid(),
                'cancel_requested': record['cancel_requested'], 'quiescence': copy.deepcopy(record['quiescence'])}

    def read_independent_capture(self, command):
        if type(command) is not dict or set(command) != {'transition_id', 'command_sha256'}:
            raise ValueError('INDEPENDENT_CAPTURE_EXACT_STATUS_REQUIRED')
        with self._lock:
            record = self._independent_history.get(command['transition_id'])
            if record is None:
                return {'status': 'unknown', 'old_outcome': 'unknown', 'retry_authorized': False}
            if hashlib.sha256(record['command_raw']).hexdigest() != command['command_sha256']:
                raise ValueError('INDEPENDENT_CAPTURE_TRANSITION_CONTENT_CONFLICT')
            return self._independent_view(record)

    def _held_independent(self, reservation_id):
        record = self._independent_reservation
        if record is None or record['reservation_id'] != reservation_id or record['status'] != 'held':
            raise ValueError('INDEPENDENT_CAPTURE_STALE_RESERVATION')
        self.host_binding({'binding': record['command']['binding'],
                           'host_expectation': record['command']['host_expectation']})
        return record

    def submit_independent_capture(self, command, transport):
        """Queue exact new work once on the original transport and serial Owner."""
        from concurrent.futures import Future
        from .independent_capture import validate_submission, canonical
        with self._lock:
            record = self._held_independent(command.get('reservation_id'))
            operation, payload, raw = validate_submission(command, record['command'])
            prior = record['submissions'].get(operation)
            if prior is not None:
                if prior['raw'] != raw:
                    raise ValueError('INDEPENDENT_CAPTURE_SUBMISSION_CONTENT_CONFLICT')
                return prior['future']
            if record['cancel_requested']:
                raise ValueError('INDEPENDENT_CAPTURE_CANCELLATION_PENDING')
            if operation == 'execute':
                capture = record['submissions'].get('capture')
                if capture is None or not capture['future'].done():
                    raise ValueError('INDEPENDENT_CAPTURE_ORIGINAL_PREPARATION_PENDING')
                status, response = capture['future'].result()
                value = json.loads(response)
                prepared = value.get('preparation')
                if not 200 <= status < 300 or type(prepared) is not dict or prepared.get('preparation_sha256') != payload['expected_preparation_sha256']:
                    raise ValueError('INDEPENDENT_CAPTURE_EXACT_NEW_PREPARATION_REQUIRED')
            self._reserved_submission = (operation, payload)
            try:
                if operation == 'capture':
                    future = Future()
                    transport.commands.put_nowait((operation, payload, future))
                else:
                    future = transport._queue_current_design_command(operation, payload, raw)
                record['submissions'][operation] = {'raw': raw, 'future': future}
                return future
            finally:
                self._reserved_submission = None

    def close_independent_capture(self, command):
        if type(command) is not dict or set(command) != {'reservation_id', 'cancel'} or type(command['cancel']) is not bool:
            raise ValueError('INDEPENDENT_CAPTURE_CLOSE_COMMAND_REQUIRED')
        with self._lock:
            matches = [r for r in self._independent_history.values() if r['reservation_id'] == command['reservation_id']]
            if len(matches) != 1:
                raise ValueError('INDEPENDENT_CAPTURE_STALE_RESERVATION')
            record = matches[0]
            if record['status'] != 'held':
                return self._independent_view(record)
            if self._independent_reservation is not record:
                raise ValueError('INDEPENDENT_CAPTURE_STALE_RESERVATION')
            record['close_requested'] = True
            record['cancel_requested'] = command['cancel'] or record['cancel_requested']
            value = self._snapshot()
            if (record['submissions'] and value['readiness'] != 'known') or any(value[key] for key in ('active_tasks', 'queued_tasks', 'unresolved_operations', 'pending_saves', 'unknown_writes')):
                return {**self._independent_view(record), 'close_pending': True}
            record['status'] = 'cancelled' if record['cancel_requested'] else 'closed'
            self._independent_reservation = None
            self._quiesced = False
            return self._independent_view(record)

    def _release_cancelled_independent(self):
        record = self._independent_reservation
        if record is not None and record['close_requested']:
            self.close_independent_capture({'reservation_id': record['reservation_id'], 'cancel': record['cancel_requested']})

    def _check_identity(self, session, pid):
        if session != self.session_id or type(pid) is not int or pid != os.getpid():
            raise ValueError('PROJECT_IDLE_OWNER_IDENTITY_CHANGED')

    def _completed(self, future):
        outcome = 'unknown'
        value = None
        status = None
        try:
            status, raw = future.result()
            value = json.loads(raw)
            effects = value.get('effects', {})
            # Transport completion says nothing about a committed transaction.
            # Only an explicit no-Store outcome can settle in this callback;
            # writes are reconciled against domain publications on the Owner.
            if (type(effects) is dict and effects.get('Store_written') is False
                    and effects.get('Store_called') is False
                    and value.get('status') not in ('unknown', 'pending', 'running')):
                outcome = 'settled'
        except Exception:
            pass  # Preserve uncertainty; this callback never retries a write.
        readback = None
        capture_settled = False
        if (outcome == 'unknown' and status == 200 and type(value) is dict
                and value.get('schema_version') == 'mas-canonical-model-capture-result/1.0'):
            with self._lock:
                command = self._commands.get(future)
                owner = self._model_summary_reconciliation
            if (owner is not None and owner[0] == threading.get_ident()
                    and command is not None and command[0] == 'unified_assessment_capture'
                    and command[1].get('schema_version') in ('mas-canonical-model-native-capture/1.0',
                                                            'mas-canonical-model-native-capture/1.1')):
                try:
                    from unified_assessment_r1.model_acceptance import read_original_capture_acceptance
                    origin = {'owner_pid': os.getpid(), 'transport_instance_id': self.session_id}
                    proof = read_original_capture_acceptance(owner[1], command[1], (status, raw), original_identity=origin)
                    capture_settled = _model_capture_readback_matches(command[1], raw, value, origin, proof)
                    if capture_settled:
                        readback = (200,_canonical(proof))
                except Exception:
                    pass  # Unproven capture remains retained.
        if (outcome == 'unknown' and status == 503 and type(value) is dict
                and value.get('schema_version') == 'mas-current-design-eco-owner-return/0.1-source'
                and value.get('status') == 'unavailable'):
            with self._lock:
                command = self._commands.get(future)
                owner = self._model_summary_reconciliation
            if (owner is not None and owner[0] == threading.get_ident()
                    and command is not None and command[0] == 'unified_assessment_analyze'
                    and command[1].get('schema_version') == 'mas-canonical-model-analyze/1.0'):
                # Read the exact original Store once, on its serial thread.
                # Keep the Future's original return in the business handoff.
                try:
                    from unified_assessment_r1.model_acceptance import read_original_analyze_rejection
                    from .operation_settlement import settled
                    origin = {'owner_pid': os.getpid(), 'transport_instance_id': self.session_id}
                    proof = read_original_analyze_rejection(owner[1], command[1], (status, raw),
                                                            original_identity=origin)
                    if (type(proof) is dict and proof.get('recovery_origin') == origin
                            and proof.get('original_transport_http_status') == status
                            and proof.get('original_transport_response_sha256') == hashlib.sha256(raw).hexdigest()
                            and settled(owner[1], command[0], command[1], proof)):
                        readback = (200, _canonical(proof))
                except Exception:
                    pass  # Missing original proof retains the unresolved operation.
        with self._lock:
            command = self._commands.get(future)
            self._model_stop_requests.discard(future)
            self._model_stop_closed.discard(future)
            self._model_controls.pop(future, None)
            if command is not None and command[0] in CANONICAL_OPERATIONS:
                self._progress['revision'] += 1
            if command is not None and command[0] == 'unified_project_context_save' and type(value) is dict:
                proof = value.get('last_save_outcome')
                if (type(proof) is dict and proof.get('schema_version') == 'mas-project-context-save-outcome/1.0'
                        and proof.get('status') in ('saved', 'not_saved')
                        and proof.get('original_store_persisted') is (proof['status'] == 'saved')
                        and proof.get('request_id') == command[1].get('request_id')
                        and proof.get('command_sha256') == hashlib.sha256(_canonical(command[1])).hexdigest()
                        and proof.get('transport_instance_id') == self.session_id):
                    # The notification only invites an original context read.
                    self._project_context_save_ready = {'request_id': proof['request_id'], 'operation': command[0],
                                                        'response_ready': True, 'state': 'settled'}
                    self._progress['revision'] += 1
            if command is not None and command[0] == SAVED_SNAPSHOT_READ:
                request = command[1].get('read_request_id')
                known = self._saved_snapshot_reads.get(request)
                if known is not None and known[1] is future:
                    selected = (status == 200 and type(value) is dict
                        and value.get('status') == 'saved_snapshot_selected'
                        and value.get('saved_snapshot') == command[1]['saved_snapshot']
                        and value.get('read_request_id') == request and value.get('read_starts_calculation') is False)
                    reason = value.get('reason') if type(value) is dict else None
                    notice = {'operation': command[0], 'read_request_id': request,
                        'read_sequence': known[2], 'response_ready': True, 'state': 'settled',
                        'read_status': 'selected' if selected else 'failed',
                        'reason': None if selected else reason if type(reason) is str
                            and re.fullmatch('[A-Z0-9_]{1,96}', reason) else 'SAVED_SNAPSHOT_READ_FAILED',
                        'starts_calculation': False}
                    self._saved_snapshot_reads.pop(request)
                    self._saved_snapshot_reads[request] = (known[0], future, known[2], notice)
                    self._progress['revision'] += 1
            # The registered read role cannot write, even when its response fails.
            if command is not None and command[0] in READ_ONLY_OPERATIONS:
                outcome = 'settled'
            if command is not None and command[0] == 'clear_project_run_history':
                receipt = value.get('receipt') if type(value) is dict else None
                if (status == 409 and type(value) is dict and value.get('clear_not_started') is True
                        and value.get('request_id') == command[1].get('request_id')):
                    outcome = 'settled'
                if (status == 200 and type(receipt) is dict and receipt.get('original_store_persisted') is True
                        and receipt.get('request_id') == command[1].get('request_id')
                        and receipt.get('command_sha256') == hashlib.sha256(_canonical(command[1])).hexdigest()):
                    outcome = 'settled'
            retained_summary = capture_settled or readback is not None
            if command is not None and command[0] == SAVED_FACADE_PUBLICATION:
                from unified_assessment_r1.model_acceptance import saved_facade_publication_result_matches
                retained_summary = saved_facade_publication_result_matches(command[1],value,status)
            if readback is not None:
                self._operation_readbacks[future] = readback
            if retained_summary:
                outcome = 'settled'
            owner = self._model_summary_reconciliation
            # The serial completion precedes slower post-response publications.
            # Reuse its pure owning proof before the native client can release.
            if (owner is not None and owner[0] == threading.get_ident() and status == 200
                    and command is not None and command[0] == 'unified_assessment_analyze'
                    and command[1].get('schema_version') == 'mas-canonical-model-analyze/1.0'
                    and type(value) is dict and value.get('state') == 'COMPLETED'):
                try:
                    from .operation_settlement import settled
                    retained_summary = settled(owner[1], command[0], command[1], value)
                except Exception:
                    pass  # An unavailable proof retains the original uncertainty.
                if retained_summary:
                    outcome = 'settled'
            if outcome == 'settled' and not retained_summary:
                self._operations.pop(future, None)
                self._commands.pop(future, None)
            else:
                self._operations[future] = outcome
            self._revision += 1
            facade_checkpoint=getattr(future,'saved_facade_checkpoint',None)
            try:
                self._checkpoint_for(command)
            except Exception:
                if facade_checkpoint is not None:
                    self._operations[future]='unknown'
                    self._operation_readbacks.pop(future,None)
                    future.saved_facade_checkpoint_failed=True
                raise
            finally:
                if facade_checkpoint is not None:facade_checkpoint.set()

    def continue_recovered_reports(self, pipeline):
        """Reattach accepted original tasks on the Owner thread, never enqueue replacements."""
        from unified_assessment_r1.agents.report_task import read_task_status
        owner = vars(pipeline).get('canonical_assessment')
        if owner is None:
            return False
        with self._lock:
            if self._quiesced or self._handoff_error is not None or self._handoff_binding is None:
                return False
            rows = [copy.deepcopy(row) for row in self._recovered_operations
                    if row['operation'] == 'unified_assessment_report' and row['disposition'] != 'settled']
        resumed = self.__dict__.setdefault('_continued_report_commands', set())
        changed = False
        for row in rows:
            key = row['command_sha256']
            if key in resumed:
                continue
            command = _decode(row['command'])
            saved = read_task_status(owner, command)
            if saved is None or saved['status'] != 'retained':
                continue
            # A failure after dispatch remains owned and cannot cause an idle-loop retry.
            resumed.add(key)
            pipeline.handle('unified_assessment_report', command)
            changed = True
        return changed

    def reconcile(self, service):
        """Consume existing owning publications, never query or retry a write."""
        from .operation_settlement import model_release_proof_matches, optimization_start_refused, read_model_release_proof, settled
        with self._lock:
            if self._model_summary_reconciliation is None:
                self._model_summary_reconciliation = (threading.get_ident(), service)
            candidates = [(future, self._commands.get(future))
                          for future, phase in self._operations.items() if phase == 'unknown']
        for future, command in candidates:
            if command is None:
                continue
            try:
                status, raw = future.result()
                response = json.loads(raw)
            except Exception:
                status, response = None, None
            release_proof = None
            if command[0] == 'unified_assessment_report':
                from unified_assessment_r1.agents.report_task import read_completed
                pipeline = getattr(service, 'pipeline_publication_service', service)
                owner = vars(pipeline).get('canonical_assessment')
                if owner is not None:
                    saved = read_completed(owner, command[1])
                    if saved is not None:
                        release_proof = (200, _canonical(saved))
            elif command[0] in (SAVED_FACADE_PUBLICATION,'unified_assessment_capture'):
                if command[0] == 'unified_assessment_capture' and status == 422:
                    from unified_assessment_r1.model_acceptance import read_rolled_back_capture
                    origin = {'owner_pid': os.getpid(), 'transport_instance_id': self.session_id}
                    proof = read_rolled_back_capture(service, command[1], (status, raw), original_identity=origin)
                    if proof is not None:
                        release_proof = (200, _canonical(proof))
                with self._lock:
                    requested = future in self._read_reconciliation_requested
                    self._read_reconciliation_requested.discard(future)
                if requested:
                    if command[0] == SAVED_FACADE_PUBLICATION:
                        proof = _observe_saved_facade_publication(service,command[1])
                    else:
                        from unified_assessment_r1.model_acceptance import read_committed_capture_after_error
                        origin={'owner_pid':os.getpid(),'transport_instance_id':self.session_id}
                        proof=read_committed_capture_after_error(service,command[1],(status,raw),original_identity=origin)
                    if proof is not None:release_proof=(200,_canonical(proof))
            elif status == 200 and command[0] == 'unified_assessment_analyze':
                origin = {'owner_pid': os.getpid(), 'transport_instance_id': self.session_id}
                key = _model_read_key(command[1], origin)
                with self._lock:
                    requested = key in self._model_release_reads
                    self._model_release_reads.discard(key)
                if requested:
                    proof = read_model_release_proof(service, command[1], response, raw, origin)
                    if model_release_proof_matches(command[1], raw, response, origin, proof):
                        release_proof = (200, _canonical(proof))
            if (release_proof is not None or command[0]=='pipeline_library_read_original'
                    or settled(service, command[0], command[1], response, http_status=status)):
                with self._lock:
                    if self._commands.get(future) != command or self._operations.get(future) != 'unknown':
                        continue
                    if (_requires_client_release(command) or command[0] == OPTIMIZATION_COMMAND
                            and optimization_start_refused(command[1], response, status)):
                        # Keep the sole original Future until the caller has
                        # durably received it and explicitly releases it.
                        self._operations[future] = 'settled'
                        if release_proof is not None:
                            self._operation_readbacks[future] = release_proof
                    else:
                        self._operations.pop(future, None)
                        self._commands.pop(future, None)
                    self._revision += 1
                    try:
                        self._checkpoint()
                    except Exception:
                        if command[0] in (SAVED_FACADE_PUBLICATION,'unified_assessment_capture'):
                            self._operations[future]='unknown'
                            self._operation_readbacks.pop(future,None)
                        raise


class TrackedQueue:
    def __init__(self, original, activity, operation=None):
        self.original, self.activity, self.operation = original, activity, operation

    def __getattr__(self, name):
        return getattr(self.original, name)

    def put(self, item, block=True, timeout=None):
        # Existing HTTP handlers already handle queue.Full as a nonaccepted
        # command. Do not register or consume an operation when quiesced.
        activity, future = self.activity, item[-1]
        command = ((item[0], item[1]) if len(item) == 3 and type(item[0]) is str
                   else (self.operation, item[0]) if len(item) == 2 and self.operation is not None else None)
        with activity._lock:
            if command is not None:
                activity._check_recovered_overlap(*command)
                if command[0] in RETAINED_OPERATIONS and any(
                        row[0] == command[0] and (row[1].get('request_id') == command[1].get('request_id')
                            or (command[0] == 'unified_assessment_analyze'
                                and {key:value for key,value in row[1].items() if key not in ('request_id','operation_generation_sha256')}
                                == {key:value for key,value in command[1].items() if key not in ('request_id','operation_generation_sha256')}))
                        for row in activity._commands.values()):
                    raise queue.Full('ORIGINAL_CANONICAL_OPERATION_RETAINED_USE_READ_CONTINUATION')
                if command[0] in RETAINED_OPERATIONS and (sum(
                        row[0] in RETAINED_OPERATIONS for row in activity._commands.values())+
                        sum(_recovered_model_analyze(row) or _recovered_reference_operation(row) or _settled_capture_release_candidate(row)
                            or row['operation']==SAVED_FACADE_PUBLICATION for row in activity._recovered_operations)) >= 32:
                    raise queue.Full('ORIGINAL_CANONICAL_RESPONSE_CAPACITY_RELEASE_REQUIRED')
            elif activity._handoff_binding is not None:
                raise ValueError('BUSINESS_HANDOFF_ORIGINAL_QUEUE_ROLE_REQUIRED')
            if activity._quiesced and not (activity._independent_reservation is not None
                    and activity._reserved_submission == item[:2]):
                raise queue.Full('PROJECT_OWNER_QUIESCED_REATTACH_BEFORE_SUBMIT')
            read_request = command[1].get('read_request_id') if command is not None and command[0] == SAVED_SNAPSHOT_READ else None
            if read_request is not None:
                body_pin = hashlib.sha256(_canonical(command[1])).digest()
                known = activity._saved_snapshot_reads.get(read_request)
                if known is not None:
                    if known[0] != body_pin:
                        raise queue.Full('SAVED_SNAPSHOT_READ_REQUEST_CHANGED')
                    return known[1]
                expired = next((identity for identity, row in activity._saved_snapshot_reads.items()
                                if row[3] is not None), None)
                if len(activity._saved_snapshot_reads) >= SAVED_SNAPSHOT_READ_LIMIT and expired is None:
                    raise queue.Full('SAVED_SNAPSHOT_READ_CAPACITY_REACHED')
            self.original.put(item, block=False)
            if read_request is not None:
                if len(activity._saved_snapshot_reads) >= SAVED_SNAPSHOT_READ_LIMIT:
                    evicted = activity._saved_snapshot_reads.pop(expired)
                    activity._saved_snapshot_read_expired_through = max(activity._saved_snapshot_read_expired_through, evicted[2])
                future.saved_snapshot_read_sequence = activity._revision + 1
                activity._saved_snapshot_reads[read_request] = (body_pin, future, future.saved_snapshot_read_sequence, None)
                activity._progress['revision'] += 1
            activity._operations[future] = 'queued'
            if command is not None:
                activity._commands[future] = copy.deepcopy(command)
                if command[0] == SAVED_FACADE_PUBLICATION:
                    future.saved_facade_checkpoint = threading.Event()
                if command[0] in CANONICAL_OPERATIONS:
                    activity._progress['revision'] += 1
            activity._revision += 1
            future.add_done_callback(activity._completed)
            if activity._sqlite_handoff is None:
                activity._checkpoint_for(command)

    def put_nowait(self, item):
        return self.put(item, block=False)

    def get(self, block=True, timeout=None):
        with self.activity._lock:
            if self.activity._handoff_error is not None:
                raise queue.Empty
        item = self.original.get(block=block, timeout=timeout)
        with self.activity._lock:
            if self.activity._handoff_error is not None:
                raise queue.Empty
            self.activity._operations[item[-1]] = 'running'
            self.activity._checkpoint_for(self.activity._commands.get(item[-1]))
        return item

    def get_nowait(self):
        return self.get(block=False)


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def _model_read_key(command, origin):
    return command['request_id'], origin['owner_pid'], origin['transport_instance_id']


def _encode(value):
    if type(value) is bytes:
        return {'type': 'bytes', 'value': base64.b64encode(value).decode('ascii')}
    if type(value) in (list, tuple):
        return {'type': 'tuple' if type(value) is tuple else 'list', 'value': [_encode(item) for item in value]}
    if type(value) is dict:
        if any(type(key) is not str for key in value):
            raise ValueError('BUSINESS_HANDOFF_STRING_KEYS_REQUIRED')
        return {'type': 'dict', 'value': {key: _encode(item) for key, item in value.items()}}
    if value is None or type(value) in (str, bool, int, float):
        _canonical(value)
        return {'type': 'json', 'value': value}
    raise ValueError('BUSINESS_HANDOFF_UNSUPPORTED_COMMAND_VALUE')


def _decode(value):
    if type(value) is not dict or set(value) != {'type', 'value'}:
        raise ValueError('BUSINESS_HANDOFF_CLOSED_COMMAND_ENCODING_REQUIRED')
    kind, item = value['type'], value['value']
    if kind == 'bytes':
        return base64.b64decode(item, validate=True)
    if kind in ('list', 'tuple') and type(item) is list:
        values = [_decode(part) for part in item]
        return tuple(values) if kind == 'tuple' else values
    if kind == 'dict' and type(item) is dict:
        return {key: _decode(part) for key, part in item.items()}
    if kind == 'json' and (item is None or type(item) in (str, bool, int, float)):
        _canonical(item)
        return item
    raise ValueError('BUSINESS_HANDOFF_CLOSED_COMMAND_ENCODING_REQUIRED')


def validate_business_handoff(value, binding):
    if (type(value) is not dict or set(value) != {'schema_version', 'binding', 'publisher',
            'operations', 'opaque_unknown_groups', 'read_replay_authorized', 'business_completion_inferred'}
            or value['schema_version'] != 'mas-original-owner-business-handoff/1.0'
            or value['binding'] != binding or value['read_replay_authorized'] is not False
            or value['business_completion_inferred'] is not False
            or type(value['operations']) is not list or type(value['opaque_unknown_groups']) is not list):
        raise ValueError('BUSINESS_HANDOFF_EXACT_SCHEMA_BINDING_REQUIRED')
    for origin in [value['publisher'], *(row.get('origin') for row in value['operations'])]:
        if origin == {'owner_pid': None, 'transport_instance_id': None, 'identity_status': 'unavailable'} and not value['operations']:
            continue
        if (type(origin) is not dict or type(origin.get('owner_pid')) is not int or origin['owner_pid'] <= 0
                or type(origin.get('transport_instance_id')) is not str or not origin['transport_instance_id']):
            raise ValueError('BUSINESS_HANDOFF_ORIGINAL_OWNER_IDENTITY_REQUIRED')
    for row in value['operations']:
        if (set(row) - {'readback_outcome'} != {'origin', 'operation', 'scope', 'command', 'command_sha256', 'phase', 'outcome', 'disposition'}
                or type(row['operation']) is not str or row['phase'] not in ('queued', 'running', 'unknown')
                or type(row['scope']) is not dict
                or row['disposition'] not in ('unknown', 'settled')
                or hashlib.sha256(_canonical(row['command'])).hexdigest() != row['command_sha256']):
            raise ValueError('BUSINESS_HANDOFF_OPERATION_CONTENT_CONFLICT')
        _decode(row['command'])
        outcome = row['outcome']
        if type(outcome) is not dict or outcome.get('status') not in ('pending', 'returned', 'failed'):
            raise ValueError('BUSINESS_HANDOFF_OUTCOME_REQUIRED')
        if outcome['status'] == 'returned':
            _decode(outcome['response'])
        if row['operation']==RELEASED_CAPTURE and (_released_capture_evidence(row) is None
                or row['scope'].get('project_id')!=binding['project_id']):
            raise ValueError('ORIGINAL_RELEASED_CAPTURE_HISTORY_CHANGED')
    for group in value['opaque_unknown_groups']:
        if (type(group) is not dict or group.get('binding') != binding
                or not all(group.get(key) is None or type(group.get(key)) is int and group[key] >= 0
                           for key in ('unknown_writes', 'unresolved_operations'))
                or group.get('request_ids') is not None or group.get('disposition') != 'unknown'):
            raise ValueError('BUSINESS_HANDOFF_OPAQUE_SCOPE_REQUIRED')
    return value


def respond(activity, handler, canonical, transport=None):
    path = urlsplit(handler.path)
    if not path.path.startswith('/project-lifecycle/'):
        return False
    port = getattr(transport, 'port', None)
    expected_host = '127.0.0.1:' + str(port) if type(port) is int and 0 < port < 65536 else None
    if expected_host is None or handler.headers.get('Host') != expected_host or handler.headers.get('Origin') is not None:
        handler.reply(403, canonical({'status': 'unavailable', 'reason': 'ORIGINAL_LOCAL_SUPERVISOR_REQUIRED'}))
        return True
    try:
        if path.query or path.fragment:
            raise ValueError('CLOSED_PROJECT_LIFECYCLE_ROUTE_REQUIRED')
        if path.path.startswith('/project-lifecycle/independent-capture/'):
            from .independent_capture import respond_independent
            return respond_independent(activity, handler, canonical, transport)
        if path.path == '/project-lifecycle/idle-safety' and handler.command in ('GET', 'HEAD'):
            handler.reply(200, canonical(activity.snapshot()))
        elif path.path == '/project-lifecycle/progress' and handler.command in ('GET', 'HEAD'):
            handler.reply(200, canonical(activity.progress()))
        elif path.path == '/project-lifecycle/operation-read' and handler.command == 'POST':
            length = handler.headers.get('Content-Length', '')
            if (not length.isdigit() or not 0 < int(length) <= NATIVE_CAPTURE_MAX_BYTES + OPERATION_READ_ENVELOPE_BYTES
                    or handler.headers.get('Transfer-Encoding') is not None
                    or handler.headers.get('Content-Type', '').split(';')[0].strip() != 'application/json'):
                raise ValueError('EXACT_BOUNDED_ORIGINAL_OPERATION_READ_REQUIRED')
            raw = handler.rfile.read(int(length))
            if len(raw) != int(length):
                raise ValueError('COMPLETE_ORIGINAL_OPERATION_READ_REQUIRED')
            request=json.loads(raw)
            if len(raw) > OTHER_OPERATION_READ_MAX_BYTES and not (
                    isinstance(request, dict) and request.get('operation') == 'unified_assessment_capture'
                    and request.get('action') in ('read', 'release')):
                raise ValueError('EXACT_BOUNDED_ORIGINAL_OPERATION_READ_REQUIRED')
            if type(request) is dict and request.get('action') in ('stop', 'pause', 'resume', 'end'):
                from production_owner_bridge_r1.core import document
                request = document(raw)
                response = 202, canonical(activity.request_model_stop(request))
            else:
                response=activity.read_operation(request,read_original=getattr(transport,'read_original_library_operation',None),
                    continue_reference=getattr(transport,'continue_original_reference_publication',None))
            release=getattr(transport,'release_original_reference_publication',None)
            if response[0]==200 and request.get('action')=='release' and callable(release):release(request)
            handler.reply(*response)
        elif path.path == '/project-lifecycle/host-binding' and handler.command == 'POST':
            length = int(handler.headers.get('Content-Length', '0'))
            if not 0 < length <= 32768 or handler.headers.get('Transfer-Encoding') is not None:
                raise ValueError('EXACT_BOUNDED_HOST_BINDING_REQUIRED')
            raw = handler.rfile.read(length)
            if len(raw) != length:
                raise ValueError('COMPLETE_HOST_BINDING_REQUIRED')
            handler.reply(200, canonical(activity.host_binding(json.loads(raw))))
        elif path.path in ('/project-lifecycle/quiesce', '/project-lifecycle/resume') and handler.command == 'POST':
            length = int(handler.headers.get('Content-Length', '0'))
            if not 0 < length <= 1024:
                raise ValueError('EXACT_OWNER_IDENTITY_BODY_REQUIRED')
            body = json.loads(handler.rfile.read(length))
            if type(body) is not dict or set(body) != {'expected_owner_session_id', 'expected_owner_pid'}:
                raise ValueError('EXACT_OWNER_IDENTITY_BODY_REQUIRED')
            action = activity.quiesce if path.path.endswith('/quiesce') else activity.resume
            value = action(**body)
            handler.reply(200 if value['quiesced'] or path.path.endswith('/resume') else 409, canonical(value))
        else:
            handler.reply(405, canonical({'status': 'unavailable', 'reason': 'PROJECT_LIFECYCLE_METHOD_NOT_ALLOWED'}))
    except (ValueError, TypeError, KeyError) as error:
        handler.reply(409, canonical({'status': 'unavailable', 'reason': str(error)}))
    return True


def _recovered_model_observation(row, proof=None):
    if _recovered_model_no_start(row, proof):return True
    if not _recovered_model_analyze(row):return False
    command = _decode(row['command'])
    value = row.get('readback_outcome') if proof is None else proof
    returned = _decode(row['outcome']['response']) if row['outcome']['status'] == 'returned' else None
    if (type(returned) not in (tuple, list) or len(returned) != 2 or returned[0] != 503
            or type(returned[1]) is not bytes or type(value) is not dict):return False
    try:original = json.loads(returned[1])
    except (ValueError, TypeError):return False
    if (type(original) is not dict or original.get('schema_version') != 'mas-current-design-eco-owner-return/0.1-source'
            or original.get('status') != 'unavailable'):return False
    return (value.get('schema_version') in ('mas-canonical-model-analysis-operation-observation/1.0', 'mas-canonical-model-analysis-operation-observation/1.1',
            'mas-canonical-model-analysis-operation-observation/1.2',
            'mas-canonical-model-analysis-result/1.0')
        and value.get('request_id') == command.get('request_id')
        and value.get('original_command_sha256') == hashlib.sha256(_canonical(command)).hexdigest()
        and value.get('accepted_model_ref') == command.get('accepted_model_ref')
        and value.get('input_context_sha256') == command.get('input_context_sha256')
        and value.get('recovery_origin') == row['origin']
        and value.get('read_only_reconciliation') is True and value.get('old_request_replayed') is False
        and value.get('original_transport_http_status') == returned[0]
        and value.get('original_transport_response_sha256') == hashlib.sha256(returned[1]).hexdigest())


def _recovered_model_readback(row, proof=None):
    if _model_release_readback(row, proof) is not None:return True
    if row['operation']=='unified_assessment_analyze' and row.get('outcome',{}).get('status')=='returned':
        from unified_assessment_r1.reference_publication_recovery import proof as reference_proof
        if reference_proof(_decode(row['command']),_decode(row['outcome']['response']),row['origin'],
                row.get('readback_outcome') if proof is None else proof):return True
    if _recovered_model_no_start(row, proof):return True
    if not _recovered_model_observation(row, proof):return False
    value = row.get('readback_outcome') if proof is None else proof
    if value.get('schema_version') == 'mas-canonical-model-analysis-result/1.0':
        return value.get('state') == 'COMPLETED' and value.get('original_store_persisted') is True
    from unified_assessment_r1.model_acceptance import model_operation_observation_proof
    return model_operation_observation_proof(_decode(row['command']), value)


def _requires_client_release(command):
    return (command[0] in RETAINED_OPERATIONS and not (command[0] == 'pipeline_library_manage' and
            command[1].get('schema_version') in ('mas-shared-library-command/1.2','mas-shared-library-command/1.3')))

