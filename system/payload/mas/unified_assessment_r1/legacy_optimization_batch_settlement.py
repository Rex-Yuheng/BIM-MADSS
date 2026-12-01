"""Serial Owner settlement of the one selected R59D pre-claim resource refusal."""
from contextlib import nullcontext
from copy import deepcopy
from hashlib import sha256
import sqlite3

from material_pipeline_integration_r1.journal import REVISION_KIND, canonical, digest, need
from material_pipeline_integration_r1.owner_activity import OwnerActivity, _decode
from mas_installed_product.backend.reviewed_material_store import _ARCHIVE_REVIEWED_SCOPE
from unified_assessment_r1.optimization_batch import OPERATION


RUN_ID = 'mas-optimization-run:sha256:66302544b2b987bdb7e46920a73a98856a2fdc72a3e3d3b5b56b10226a48c4ab'
BATCH_ID = '727de26765b7179fcc0bd4abb575967631afdc9581a6a7d83c3ec943d8763f7b'
REVISION = 6
CHECKPOINT_SHA = '61c2cdcd6e7548f3ca52f3460282471c7bab1cca25660017406b37ad875fd202'
INPUT_SHA = 'ee77406f83aca0ecd43f817a0ce5a296aebb2eed2dab1d56efc93eb92ab387ae'
COMMAND_SHA = '8dd4ca981ea67891556efc7ff84ca4d8ffd21f540f56bbe17d9642b39f297b6d'
BATCH_INPUT_SHA = '5dd94eee9bc838ffc2c77d5d6461458e6eb87b125fb6ae6202a8242b57ed1c32'
RESPONSE_SHA = '212e39dd3071ff74426632404f0ad19372c4207419369a182bdb6ba251513cc1'
ORIGINAL_ORIGIN = {'owner_pid': 50328, 'transport_instance_id': '29846b61bff84c93b7061fa277d57f4b'}
PROJECT_ID = '697327fd812f4a98857eac4f35ddf1bf'
SESSION_ID = '14b41b3185b149afa471e5ece20e9ccd'
STORE = (60431713875150756, 562949957489216)
SCHEMA = 'mas-optimization-original-preclaim-settlement/1.0'


def _exact_response(status, raw):
    return (status == 503 and type(raw) is bytes and len(raw) == 5353
            and sha256(raw).hexdigest() == RESPONSE_SHA)


def _receipt(command):
    return {'schema_version': SCHEMA, 'status': 'refused_before_claim', 'reason': 'RAW_BYTE_LIMIT',
            'run_id': RUN_ID, 'batch_id': BATCH_ID, 'frozen_input_sha256': INPUT_SHA,
            'original_command_sha256': COMMAND_SHA, 'batch_input_sha256': BATCH_INPUT_SHA,
            'prior_checkpoint_revision': REVISION, 'prior_checkpoint_sha256': CHECKPOINT_SHA,
            'original_origin': deepcopy(ORIGINAL_ORIGIN), 'original_http_status': 503,
            'original_response_sha256': RESPONSE_SHA, 'original_response_bytes': 5353,
            'candidate_keys': [row['candidate_key'] for row in command['candidates']],
            'original_store_preparation': 'NOT_STARTED', 'original_start_recorded': False,
            'scientific_dispatches': 0, 'retry_authorized': False}


def _same_owner(controller):
    port, journal = controller.port, controller.journal
    port._serial('read_assessment')
    entry = port.owner.entry
    entry._same_original_store()
    project = entry.project
    need(journal.entry is entry and journal.owner is entry.owner and journal.db is entry.db
         and journal.mutex is entry.mutex and project['project_id'] == PROJECT_ID
         and project['scope']['assessment_session_id'] == SESSION_ID
         and tuple(project['store'][key] for key in ('device', 'inode')) == STORE,
         'OPTIMIZATION_EXACT_PRECLAIM_ORIGINAL_OWNER_REQUIRED')
    return port, journal, entry


def _original_return(port, entry):
    # The active transport owns this queue and its live or startup-validated handoff.
    activity = port.transport.commands.activity
    need(type(activity) is OwnerActivity, 'OPTIMIZATION_EXACT_PRECLAIM_ORIGINAL_HANDOFF_REQUIRED')
    handoff = activity.business_handoff()
    project = entry.project
    binding = handoff['binding']
    need(binding['project_id'] == PROJECT_ID and binding['scope'] == project['scope']
         and tuple(binding['original_store'][key] for key in ('device', 'inode')) == STORE
         and not handoff['opaque_unknown_groups'], 'OPTIMIZATION_EXACT_PRECLAIM_HANDOFF_BINDING_REQUIRED')
    matches = []
    for row in handoff['operations']:
        if row['operation'] == OPERATION and _decode(row['command']['value']['request_id']) == BATCH_ID:
            matches.append(row)
    need(len(matches) == 1, 'OPTIMIZATION_EXACT_PRECLAIM_ORIGINAL_RETURN_REQUIRED')
    row = matches[0]
    command = _decode(row['command'])
    outcome = row['outcome']
    need(row['origin'] == ORIGINAL_ORIGIN and row['phase'] == row['disposition'] == 'unknown'
         and digest(command) == COMMAND_SHA and outcome['status'] == 'returned'
         and _exact_response(*_decode(outcome['response'])), 'OPTIMIZATION_EXACT_PRECLAIM_ORIGINAL_RETURN_CHANGED')
    return command


def _read_no_claim(entry, prep, scope, batch_sha):
    namespace = entry.namespace
    start = 'canonical-optimization-assess:' + BATCH_ID
    job = 'REVIEWED_JOB_' + digest([prep, scope, batch_sha])
    need(namespace.known_preparation_state(prep, scope, batch_sha) == {'state': 'NOT_STARTED', 'sealed_result': None},
         'OPTIMIZATION_ORIGINAL_PRECLAIM_PREPARATION_EXISTS')
    namespace.require_online_archive_identity('start', start, scope=_ARCHIVE_REVIEWED_SCOPE)
    namespace.require_online_archive_identity('job', job, scope=_ARCHIVE_REVIEWED_SCOPE)
    need(entry.db.execute('SELECT 1 FROM reviewed_material_operations WHERE id=?', (start,)).fetchone() is None
         and entry.db.execute('SELECT 1 FROM reviewed_material_jobs WHERE id=?', (job,)).fetchone() is None,
         'OPTIMIZATION_ORIGINAL_PRECLAIM_START_OR_JOB_EXISTS')


def recover_selected_refusal(controller, row, request_id):
    """Settle via one original CAS. Only the explicit Recover caller uses this."""
    port, journal, entry = _same_owner(controller)
    state = row['checkpoint']
    with entry.mutex:
        need(journal.read(RUN_ID) == row, 'OPTIMIZATION_PRECLAIM_CHECKPOINT_CHANGED')
        if state.get('settled_preclaim_batch') is not None:
            prior = state['control_requests'].get(request_id)
            need(prior is None or prior == {'action': 'recover', 'parameters_sha256': digest(None)},
                 'OPTIMIZATION_CONTROL_REQUEST_ID_CONFLICT')
            return row
        need(row['revision'] == REVISION
             and row['checkpoint_record_sha256'] == CHECKPOINT_SHA
             and state['status'] == 'paused_owner_disposition' and state['input_sha256'] == INPUT_SHA,
             'OPTIMIZATION_PRECLAIM_CHECKPOINT_CHANGED')
        pending = state['pending']
        need(pending['batch_id'] == BATCH_ID and pending['owner_disposition_required'] is True
             and pending['evaluation_counted'] is True and pending['dispatch_state'] == 'submitted'
             and pending['delivery_state'] == 'unknown', 'OPTIMIZATION_PRECLAIM_PENDING_CHANGED')
        command = _original_return(port, entry)
        bundle, parent, _, prep, batch_sha = port._binding(command)
        need(bundle.sha256 == INPUT_SHA and batch_sha == BATCH_INPUT_SHA
             and command['input_bundle'] == state['input_bundle']
             and command['candidates'] == pending['candidates'] and len(command['candidates']) == 24,
             'OPTIMIZATION_PRECLAIM_FROZEN_BATCH_CHANGED')
        _read_no_claim(entry, prep, parent['scope'], batch_sha)
        receipt = _receipt(command)
        updated = dict(state, control_requests=deepcopy(state['control_requests']))
        driver = controller.component_driver
        need(driver._control(updated, request_id, 'recover'), 'OPTIMIZATION_PRECLAIM_RECOVER_ALREADY_RECORDED')
        updated['settled_preclaim_batch'] = {'pending_batch': updated['pending'], 'receipt': receipt}
        updated['last_batch_failure'] = {
            'batch_id': BATCH_ID, 'candidate_count': len(receipt['candidate_keys']),
            'reason_code': 'RAW_BYTE_LIMIT', 'phase': 'before_owner_claim', 'owner_disposition': 'not_claimed',
            'completed_candidate_count': 0, 'failed_candidate_key': None, 'execution_failed_candidate_count': 0,
            'not_executed_candidate_count': len(receipt['candidate_keys']), 'original_terminal_ref': None}
        updated.update(pending=None, status='failed', stop_reason='RAW_BYTE_LIMIT')
        saved = driver._save(row, updated, 'owner_batch_refused_before_claim',
                             request_id=request_id, original_owner_disposition=receipt)
        need(journal.read(RUN_ID) == saved, 'OPTIMIZATION_PRECLAIM_SETTLEMENT_READBACK_CHANGED')
        return saved


def settled_original_response(service, command, response, *, http_status):
    """Read the durable append before the Owner retires that exact handoff row."""
    if command.get('request_id') != BATCH_ID or http_status != 503 or type(response) is not dict:
        return False
    try:
        if not _exact_response(http_status, canonical(response)):
            return False
        pipeline = getattr(service, 'pipeline_publication_service', service)
        controller = vars(pipeline).get('external_wall_example')
        if (controller is None or not _may_have_settled(controller.journal)
                or digest(command) != COMMAND_SHA):
            return False
        return _durably_settled(controller, command)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, sqlite3.Error, ExceptionGroup):
        # A missing or invalid owning observation leaves the handoff unknown.
        return False


def _may_have_settled(journal):
    # Only the exact revision-6 Recover CAS can create the revision-7 receipt.
    # This indexed negative probe never authorizes settlement or reads a checkpoint to the caller.
    with journal.mutex:
        journal._guard()
        return journal.db.execute("SELECT 1 FROM records WHERE scope=? AND kind=? AND id=? "
            "AND state='IMMUTABLE_OPTIMIZATION_CHECKPOINT' AND instr(payload,?)>0",
            (journal._scope, REVISION_KIND + ':' + RUN_ID, str(REVISION + 1), canonical(SCHEMA))).fetchone() is not None


def _durably_settled(controller, command):
    from material_pipeline_integration_r1.installed_runtime_admission import InstalledRuntimeBinding
    from normal_entry_pool_bridge_r1 import protected_admission_replay
    journal = controller.journal
    installed = getattr(journal.authority, '_installed_runtime', None)
    # A positive observation belongs to this read's own fresh exit boundary.
    scope = (installed.library_read_scope() if not journal.fixture_only
             and type(installed) is InstalledRuntimeBinding else nullcontext())
    with protected_admission_replay(), scope:
        _, journal, _ = _same_owner(controller)
        row = journal.read(RUN_ID)
        state = row['checkpoint']
        settlement = state.get('settled_preclaim_batch') or {}
        pending = settlement.get('pending_batch') or {}
        return (row['revision'] >= REVISION + 1 and state['status'] == 'failed' and state['pending'] is None
                and state['stop_reason'] == 'RAW_BYTE_LIMIT' and state['input_sha256'] == INPUT_SHA
                and pending.get('batch_id') == BATCH_ID and pending.get('candidates') == command['candidates']
                and settlement.get('receipt') == _receipt(command))


def refuse_retired_batch(command):
    """Guard the spent ID at the serial execution boundary, including after restart."""
    need(command.get('request_id') != BATCH_ID, 'OPTIMIZATION_SELECTED_LEGACY_BATCH_REPLAY_REFUSED')
