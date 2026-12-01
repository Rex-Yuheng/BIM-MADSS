"""Explicit v3 original-CAS transaction; unknown recovery is read-only.

Literal source use IDs are retained in metadata. Only the qualified manifest's
safe target refs become paths. The Adapter produces the proof consumed by the
real Owner; no fixture handwritten proof substitutes for that handoff.
"""
from __future__ import annotations

import os

from .contracts import FileRef, PipelineRefusal, digest, encoded, need
from .custody import NativeOrigin, NativeReadLease
from .intake_contracts_v3 import PROOF_PATH, expected_custody_proof, request_identity
from .adapter import _namespace


def _operation(owner, identity):
    value = owner.original_operations.read(identity['request_id'])
    need(value is None or (type(value) is dict and value.get('identity') == identity),
         'ORIGINAL_OPERATION_ID_CONTENT_CONFLICT')
    if value is not None:
        need(value.get('state') in ('copying', 'validated', 'promoting', 'promoted'),
             'ORIGINAL_V3_OPERATION_STATE_UNAVAILABLE')
        count, promotions = value.get('completed_count'), value.get('promotions', 0)
        need(type(count) is int and 0 <= count <= len(owner.selection.payload_copy_grants)
             and type(promotions) is int and promotions == (1 if value['state'] == 'promoted' else 0),
             'ORIGINAL_V3_OPERATION_PROGRESS_CHANGED')
    return value


def _save(owner, identity, previous, **updates):
    owner.assert_current()
    record = {'identity': identity, **({} if previous is None else previous), **updates}
    record['identity'] = identity
    before = None if previous is None else digest(previous)
    owner.original_operations.compare_and_set(identity['request_id'], before, record)
    observed = _operation(owner, identity)
    need(observed == record, 'ORIGINAL_OPERATION_WRITE_NOT_CONFIRMED')
    return record


def _proof(owner, identity):
    return encoded(expected_custody_proof(owner.selection, identity, owner.manifest))


def _verify_member(owner, destination, ref, namespace='stage'):
    path = _namespace(owner, destination)
    with NativeReadLease(NativeOrigin(namespace, ref, path), owner.broker, owner.metrics) as lease:
        allowance = min(1024 * 1024, owner.broker.limits.raw_cache_bytes)
        with owner.broker.raw_bytes(allowance):
            for _ in lease.chunks(allowance):
                pass


def _read_proof(owner, target, identity):
    return owner.verify_generated_proof(target, _proof(owner, identity), operation_identity=identity)


def _locations(owner, identity):
    target = _namespace(owner, owner.repository_root / owner.selection.collection_prefix)
    stage = _namespace(owner, target.parent / ('.stage-' + identity['request_id'] + '-'
                                             + identity['command_sha256'][:16]))
    return target, stage


def _result(owner, **values):
    return {**values, 'fixture_only': owner.fixture_only, 'scientific_ready': False,
            'runtime_admission_created': False}


def recover_intake_v3(owner, request, *, raw_command):
    """Query exactly one original operation; never copy, CAS, rename or retry."""
    owner.authorize('recover', request.request_id)
    identity = request_identity(owner.selection, request, raw_command)
    operation = _operation(owner, identity)
    target, stage = _locations(owner, identity)
    if operation is not None:
        need(operation.get('stage') == str(stage), 'ORIGINAL_OPERATION_STAGE_IDENTITY_CHANGED')
    if target.exists():
        custody = _read_proof(owner, target, identity)
        return _result(owner, status='visible_original_collection_verified', target=str(target),
            operation=operation, custody=custody,
            operation_settlement='unknown' if operation is None else operation['state'],
            copy_calls=0, promotions=0, retry_permission_created=False)
    need(operation is None or operation['state'] != 'promoted', 'RECORDED_PROMOTION_TARGET_UNAVAILABLE')
    return _result(owner, status='unknown' if operation is None else operation['state'],
        operation=operation, target_visible=False, stage_visible=stage.exists(),
        copy_calls=0, promotions=0, retry_permission_created=False)


def intake_collection_v3(owner, request, *, raw_command):
    owner.authorize('intake', request.request_id)
    identity = request_identity(owner.selection, request, raw_command)
    return owner.broker.writer_call(_intake, owner, request, identity)


def continue_collection_v3(owner, request, *, raw_command):
    """No grant or missing operation can fall through to initial intake."""
    owner.assert_current()
    authorize = getattr(owner.authority_port, 'authorize_continuation', None)
    need(callable(authorize), 'EXACT_ROOT_CONTINUATION_INTENT_UNAVAILABLE')
    identity = request_identity(owner.selection, request, raw_command)
    cached_identity = getattr(owner, '_continuation_completed_identity', None)
    cache_key = (owner.scope, 'controlled-continuation-response', identity['command_sha256'])
    if cached_identity is not None:
        need(cached_identity == identity, 'CONTINUATION_COMPLETED_COMMAND_CHANGED')
        with owner.broker.cache.borrow('result', cache_key) as cached:
            need(cached is not None, 'CONTINUATION_RESPONSE_EVICTED_READ_OR_RECOVER_ONLY')
            from .contracts import document
            return document(cached)
    grant = authorize(owner.selection, request.request_id, raw_command)
    need(type(grant) is dict and set(grant) == {'intent_id', 'expected_operation',
         'expected_operation_sha256', 'relative_stage', 'relative_target'}
         and type(grant['intent_id']) is str and bool(grant['intent_id']),
         'EXACT_ROOT_CONTINUATION_GRANT_REQUIRED')
    # Detach the owning snapshot before entering the sole original writer.
    from .contracts import document
    grant = document(encoded(grant))
    expected = grant['expected_operation']
    target, stage = _locations(owner, identity)
    need(type(expected) is dict and expected.get('identity') == identity
         and expected.get('state') == 'copying' and expected.get('completed_count') == 0
         and type(expected.get('completed_count')) is int
         and expected.get('promotions') == 0 and type(expected.get('promotions')) is int
         and expected.get('stage') == str(stage)
         and grant['expected_operation_sha256'] == digest(expected)
         and grant['relative_stage'] == stage.relative_to(owner.repository_root).as_posix()
         and grant['relative_target'] == target.relative_to(owner.repository_root).as_posix(),
         'EXACT_KNOWN_COPYING0_CONTINUATION_REQUIRED')
    result = owner.broker.writer_call(_continue_writer, owner, request, identity, raw_command, grant)
    if result.get('status') == 'promoted':
        owner._continuation_completed_identity = document(encoded(identity))
        raw_result = encoded(result)
        from .resources import ResourceUnavailable
        try:
            owner.broker.cache.put('result', cache_key, raw_result, byte_size=len(raw_result))
        except ResourceUnavailable:
            pass  # Completed operation stays completed; a cache miss permits only read/recover.
    return result


def _require_existing(owner, identity, grant):
    operation = _operation(owner, identity)
    target, stage = _locations(owner, identity)
    need(operation is not None and operation == grant['expected_operation']
         and digest(operation) == grant['expected_operation_sha256'],
         'CONTINUATION_REQUIRES_EXACT_EXISTING_OPERATION')
    need(operation['state'] == 'copying' and operation['completed_count'] == 0
         and operation['promotions'] == 0 and stage.is_dir() and not target.exists(),
         'CONTINUATION_REQUIRES_KNOWN_STAGE_AND_ABSENT_TARGET')
    return operation, target, stage


def _continue_writer(owner, request, identity, raw_command, grant):
    from .custody import fingerprint, no_reparse
    owner.assert_current()
    _, target, stage = _require_existing(owner, identity, grant)
    need(not getattr(owner, '_continuation_attempted', False),
         'CONTINUATION_OUTCOME_MUST_BE_READ_NOT_RETRIED')
    consume = getattr(owner.authority_port, 'consume_continuation', None)
    finish = getattr(owner.authority_port, 'finish_continuation', None)
    need(callable(consume) and callable(finish), 'DURABLE_ROOT_CONTINUATION_PORT_REQUIRED')
    stage_identity = fingerprint(no_reparse(stage).stat())[:3]
    parent_identity = fingerprint(no_reparse(stage.parent).stat())[:3]
    owner._continuation_attempted = True
    try:
        # The owning port appends the same generic record under current exact
        # bindings in the original CAS. It durably consumes the old revision
        # before any payload create. No new operation or second begin occurs.
        consume(owner.selection, request.request_id, raw_command, grant)
        _require_existing(owner, identity, grant)
        need(fingerprint(no_reparse(stage).stat())[:3] == stage_identity
             and fingerprint(no_reparse(stage.parent).stat())[:3] == parent_identity,
             'CONTINUATION_NATIVE_STAGE_CHANGED_DURING_CONSUME')
        owner._continuation_window = {'intent_id': grant['intent_id'], 'identity': identity,
            'selection_fingerprint': owner.selection.fingerprint(),
            'stage_native_identity': stage_identity, 'parent_native_identity': parent_identity}
        with owner.io_window(identity):
            return _intake(owner, request, identity, require_existing=grant)
    finally:
        owner._continuation_window = None
        finish(owner.selection, request.request_id, grant)


def _intake(owner, request, identity, *, require_existing=None):
    operation = _operation(owner, identity)
    target, stage = _locations(owner, identity)
    if require_existing is not None:
        operation, target, stage = _require_existing(owner, identity, require_existing)

    if operation is not None:
        need(operation.get('stage') == str(stage), 'ORIGINAL_OPERATION_STAGE_IDENTITY_CHANGED')
    if target.exists():
        custody = _read_proof(owner, target, identity)
        settled = operation is not None and operation['state'] == 'promoted'
        return _result(owner, status='idempotent_original_collection' if settled else 'visible_outcome_unknown',
            target=str(target), operation=operation, custody=custody, promotions=0,
            retry_permission_created=False, operation_settlement='promoted' if settled else 'unknown')
    need(operation is None or operation['state'] in ('copying', 'validated'),
         'ORIGINAL_OPERATION_NOT_AUTHORIZED_FOR_COPY_CONTINUATION')
    if operation is None:
        need(not stage.exists(), 'UNRECORDED_EXISTING_STAGE_IS_NOT_RETRY_PERMISSION')
        operation = _save(owner, identity, None, state='copying', stage=str(stage), completed_count=0, promotions=0)
    _namespace(owner, stage.parent)
    if not stage.exists():
        stage.mkdir(parents=True, exist_ok=True)
    _namespace(owner, stage)
    completed = operation['completed_count']
    need(operation['state'] != 'validated' or completed == len(owner.selection.payload_copy_grants),
         'VALIDATED_OPERATION_HAS_INCOMPLETE_COPY_COUNT')
    copied, retained = 0, 0
    for ordinal, grant in enumerate(owner.selection.payload_copy_grants):
        owner.authorize('intake', request.request_id)
        ref = grant.target_ref
        destination = _namespace(owner, stage / ref.path)
        if ordinal < completed or destination.exists():
            _verify_member(owner, destination, ref)
            retained += 1
            if ordinal >= completed:
                operation = _save(owner, identity, operation, state='copying', completed_count=ordinal + 1)
            continue
        with owner.output_permit(identity, destination, ref):
            destination.parent.mkdir(parents=True, exist_ok=True)
            _namespace(owner, destination.parent)
            with owner.broker.file_lease(), destination.open('xb') as output, owner.stream_copy(grant) as chunks:
                for raw in chunks:
                    output.write(raw)
        _verify_member(owner, destination, ref)
        operation = _save(owner, identity, operation, state='copying', completed_count=ordinal + 1)
        copied += 1
    proof = _proof(owner, identity)
    proof_path = _namespace(owner, stage / PROOF_PATH)
    if proof_path.exists():
        _verify_member(owner, proof_path, FileRef.from_bytes(PROOF_PATH, proof), 'stage-proof')
    else:
        with owner.output_permit(identity, proof_path, FileRef.from_bytes(PROOF_PATH, proof)):
            with owner.broker.file_lease(), proof_path.open('xb') as output:
                output.write(proof)
    custody = owner.verify_generated_proof(stage, proof, operation_identity=identity)
    operation = _save(owner, identity, operation, state='validated')
    _namespace(owner, stage)
    _namespace(owner, target)
    need(not target.exists() and stage.parent == target.parent, 'IMMUTABLE_TARGET_CONFLICT_OR_FILESYSTEM_CHANGED')
    operation = _save(owner, identity, operation, state='promoting')
    # The original CAS callback may change the current scope or filesystem.
    owner.authorize('intake', request.request_id)
    _namespace(owner, stage)
    _namespace(owner, target)
    need(not target.exists() and stage.parent == target.parent, 'IMMUTABLE_TARGET_CONFLICT_OR_FILESYSTEM_CHANGED')
    with owner.promotion_permit(identity, stage, target):
        os.rename(stage, target)
    try:
        operation = _save(owner, identity, operation, state='promoted', promotions=1, target=str(target))
    except BaseException:
        raise PipelineRefusal('VISIBLE_PROMOTION_OUTCOME_NOT_RECORDED_RECOVER_READ_ONLY') from None
    return _result(owner, status='promoted', target=str(target), promotions=1,
        copied_members=copied, retained_completed_members=retained, operation=operation, custody=custody)
