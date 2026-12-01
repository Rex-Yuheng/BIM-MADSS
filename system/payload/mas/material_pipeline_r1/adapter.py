"""One original-operation intake path, streaming staging and read-only recovery."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import os
from pathlib import Path
import re
from typing import Protocol

from .contracts import FileRef, PipelineRefusal, PROOF_VERSION, document, encoded, need
from .custody import NativeOrigin, NativeReadLease, fingerprint, native_path, no_reparse


class OriginalOperationPort(Protocol):
    """Bound original Owner persistence, never constructed by this module.

    compare_and_set writes through the already qualified original writer;
    failures are not successes. No database, server or alternate queue exists.
    """
    def read(self, request_id: str) -> dict | None: ...
    def compare_and_set(self, request_id: str, previous_hash: str | None, record: dict) -> None: ...


@dataclass(frozen=True)
class IntakeRequest:
    schema_version: str
    request_id: str
    binding_ref: FileRef
    compact_index_ref: FileRef
    mode_id: str
    collection_id: str

    def __post_init__(self):
        need(self.schema_version == 'mas-generic-material-intake-command/2.0'
             and self.mode_id == 'material_mode' and re.fullmatch('[A-Za-z0-9_-]{1,96}', self.request_id),
             'EXACT_VERSIONED_INTAKE_REQUEST_REQUIRED')

    def record(self):
        return asdict(self)


def _identity(owner, request, command_bytes):
    need(document(command_bytes) == request.record(), 'ORIGINAL_MACHINE_COMMAND_CONTENT_MISMATCH')
    need(request.binding_ref == owner.selection.binding_ref and request.compact_index_ref == owner.selection.index_ref
         and request.collection_id == owner.index.collection_id and request.mode_id == owner.index.mode_id,
         'EXACT_OWNER_COMMAND_INDEX_MODE_COLLECTION_REQUIRED')
    return {'request_id': request.request_id, 'command_bytes': len(command_bytes),
            'command_sha256': hashlib.sha256(command_bytes).hexdigest(), **request.record()}


def _original(owner):
    need(owner.original_operations is not None, 'ORIGINAL_OPERATION_PERSISTENCE_NOT_BOUND')
    return owner.original_operations


def _operation(owner, identity):
    value = _original(owner).read(identity['request_id'])
    need(value is None or value.get('identity') == identity, 'ORIGINAL_OPERATION_ID_CONTENT_CONFLICT')
    return value


def _save(owner, identity, previous, **updates):
    record = {'identity': identity, **({} if previous is None else previous), **updates}
    record['identity'] = identity
    before = None if previous is None else hashlib.sha256(encoded(previous)).hexdigest()
    _original(owner).compare_and_set(identity['request_id'], before, record)
    observed = _original(owner).read(identity['request_id'])
    need(observed == record, 'ORIGINAL_OPERATION_WRITE_NOT_CONFIRMED')
    return record


def _namespace(owner, path):
    root, target = native_path(owner.repository_root), native_path(path)
    need(target.is_relative_to(root) and target != root, 'EXACT_OWNER_NAMESPACE_CONFINEMENT_REQUIRED')
    need(fingerprint(no_reparse(root).stat())[:3] == owner._root_identity, 'ORIGINAL_ROOT_NATIVE_IDENTITY_CHANGED')
    for ancestor in reversed((target, *target.parents)):
        if ancestor == root or ancestor.is_relative_to(root):
            if ancestor.exists():
                no_reparse(ancestor)
    return target


def _proof(owner, identity):
    index = owner.index
    files = [FileRef('members/' + entry.entry_id + '/' + ref.path, ref.bytes, ref.sha256)
             for entry in index.entries for ref in entry.payload_refs]
    # Actual mechanical Adapter output; common_base_owner_return_ref is part of
    # the closed proof, unlike the legacy finite63 handwritten test fixture.
    return encoded({'schema_version': PROOF_VERSION,
        'record_kind': 'owner_verified_generic_static_custody_not_admission',
        'mode_id': index.mode_id, 'collection_id': index.collection_id,
        'binding_ref': owner.selection.binding_ref.record(), 'compact_index_ref': owner.selection.index_ref.record(),
        'collection_manifest_ref': index.collection_manifest_ref.record(),
        'common_base_owner_return_ref': index.common_base_owner_return_ref.record(),
        'operation_identity': identity,
        'counts': {'materials': index.material_count, 'profiles': index.profile_count, 'uses': index.use_count},
        'fixture_only': owner.selection.fixture_only, 'scientific_ready': False, 'runtime_admission_created': False,
        'files': [ref.record() for ref in sorted(files, key=lambda item: item.path)]})


def _read_proof(owner, target, identity):
    path = _namespace(owner, target / 'custody_proof.json')
    actual = _proof(owner, identity)
    ref = FileRef.from_bytes('custody_proof.json', actual)
    with NativeReadLease(NativeOrigin('received-proof', ref, path), owner.broker, owner.metrics) as lease:
        raw = lease.read()
    return owner.verify_generated_proof(target, raw, operation_identity=identity)


def recover_intake(owner, request, *, original_command_bytes):
    """Read original operation and exact target only; never resumes copying."""
    owner.authorize('recover', request.request_id)
    identity = _identity(owner, request, original_command_bytes)
    operation = _operation(owner, identity)
    target = _namespace(owner, owner.repository_root / owner.selection.collection_prefix)
    if target.exists():
        result = _read_proof(owner, target, identity)
        return {'status': 'visible_original_collection_verified', 'operation': operation,
                'custody': result, 'operation_settlement': 'unknown' if operation is None else operation.get('state', 'unknown'),
                'copy_calls': 0, 'promotions': 0, 'retry_permission_created': False, 'scientific_ready': False}
    return {'status': 'unknown' if operation is None else operation.get('state', 'unknown'),
            'operation': operation, 'target_visible': False, 'copy_calls': 0, 'promotions': 0,
            'retry_permission_created': False, 'scientific_ready': False}


def intake_collection(owner, request, *, original_command_bytes):
    owner.authorize('intake', request.request_id)
    identity = _identity(owner, request, original_command_bytes)
    return owner.broker.writer_call(_intake, owner, request, identity)


def _intake(owner, request, identity):
    need(set(owner.selection.permitted_entry_ids) == {entry.entry_id for entry in owner.index.entries},
         'FROZEN_INCREMENT_OUTSIDE_EXACT_ADOPTED_OWNER_SCOPE')
    operation = _operation(owner, identity)
    target = _namespace(owner, owner.repository_root / owner.selection.collection_prefix)
    stage = _namespace(owner, target.parent / ('.stage-' + request.request_id + '-' + identity['command_sha256'][:16]))
    if target.exists():
        custody = _read_proof(owner, target, identity)
        return {'status': 'idempotent_original_collection', 'target': str(target), 'promotions': 0,
                'custody': custody, 'scientific_ready': False, 'fixture_only': owner.selection.fixture_only}
    need(operation is None or operation.get('state') in ('copying', 'validated'),
         'ORIGINAL_OPERATION_NOT_AUTHORIZED_FOR_COPY_CONTINUATION')
    if operation is None:
        need(not stage.exists(), 'UNRECORDED_EXISTING_STAGE_IS_NOT_RETRY_PERMISSION')
        operation = _save(owner, identity, None, state='copying', stage=str(stage), completed_count=0)
    need(operation.get('stage') == str(stage), 'ORIGINAL_OPERATION_STAGE_IDENTITY_CHANGED')
    _namespace(owner, stage.parent)
    stage.mkdir(parents=True, exist_ok=True)
    _namespace(owner, stage)
    completed = operation['completed_count']
    member_count = sum(len(entry.payload_refs) for entry in owner.index.entries)
    need(type(completed) is int and 0 <= completed <= member_count, 'INVALID_ORIGINAL_OPERATION_PROGRESS')
    copied, retained = 0, 0
    ordinal = 0
    for entry in owner.index.entries:
        for ref in entry.payload_refs:
            relative = 'members/' + entry.entry_id + '/' + ref.path
            destination = _namespace(owner, stage / relative)
            if ordinal < completed:
                with NativeReadLease(NativeOrigin('stage', FileRef(relative, ref.bytes, ref.sha256), destination),
                                     owner.broker, owner.metrics) as lease:
                    for _ in lease.chunks():
                        pass
                retained += 1
                ordinal += 1
                continue
            if destination.exists():
                # The exact original operation is recorded and the immutable
                # manifest fixes this ordinal. A completed physical member can
                # be verified after a lost checkpoint, without another copy.
                with NativeReadLease(NativeOrigin('stage', FileRef(relative, ref.bytes, ref.sha256), destination),
                                     owner.broker, owner.metrics) as lease:
                    for _ in lease.chunks():
                        pass
                ordinal += 1
                operation = _save(owner, identity, operation, state='copying', completed_count=ordinal)
                retained += 1
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            _namespace(owner, destination.parent)
            with owner.broker.file_lease(), destination.open('xb') as output, owner.stream_payload(entry.entry_id, ref) as chunks:
                for raw in chunks:
                    output.write(raw)
            ordinal += 1
            operation = _save(owner, identity, operation, state='copying', completed_count=ordinal)
            copied += 1
    proof = _proof(owner, identity)
    proof_path = _namespace(owner, stage / 'custody_proof.json')
    if proof_path.exists():
        proof_ref = FileRef.from_bytes('custody_proof.json', proof)
        with NativeReadLease(NativeOrigin('stage-proof', proof_ref, proof_path), owner.broker, owner.metrics) as lease:
            need(lease.read() == proof, 'IMMUTABLE_STAGE_PROOF_CONFLICT')
    else:
        with owner.broker.file_lease(), proof_path.open('xb') as output:
            output.write(proof)
    custody = owner.verify_generated_proof(stage, proof, operation_identity=identity)
    operation = _save(owner, identity, operation, state='validated')
    _namespace(owner, stage)
    _namespace(owner, target)
    need(not target.exists() and stage.parent == target.parent, 'IMMUTABLE_TARGET_CONFLICT_OR_FILESYSTEM_CHANGED')
    operation = _save(owner, identity, operation, state='promoting')
    # The original writer callback may change the current grant or namespace.
    # Recheck both after it returns, immediately before the one atomic move.
    owner.authorize('intake', request.request_id)
    _namespace(owner, stage)
    _namespace(owner, target)
    need(not target.exists() and stage.parent == target.parent, 'IMMUTABLE_TARGET_CONFLICT_OR_FILESYSTEM_CHANGED')
    os.rename(stage, target)
    try:
        operation = _save(owner, identity, operation, state='promoted', promotions=1, target=str(target))
    except BaseException:
        raise PipelineRefusal('VISIBLE_PROMOTION_OUTCOME_NOT_RECORDED_RECOVER_READ_ONLY') from None
    return {'status': 'promoted', 'target': str(target), 'promotions': 1, 'copied_members': copied,
            'retained_completed_members': retained, 'custody': custody, 'scientific_ready': False,
            'fixture_only': owner.selection.fixture_only, 'operation': operation}
