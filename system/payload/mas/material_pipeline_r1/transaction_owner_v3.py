"""Transport-only v3 Owner facade over original authority, custody and CAS ports.

This constructor performs pinned metadata validation only. It never copies,
promotes, recovers an operation, constructs a Store or adopts scientific data.
"""
from __future__ import annotations

from contextlib import contextmanager, nullcontext
from pathlib import Path
import re
import threading

from .contracts import FileRef, document, encoded, need, pointer
from .custody import NativeOrigin, NativeReadLease, fingerprint, native_path, no_reparse
from .intake_contracts_v3 import (AcceptedGrainIntakeSelection, PROFILE, PROOF_PATH,
    expected_custody_proof, validate_transport_documents)
from .owner import MaterialPipelineOwner
from .resources import ResourceUnavailable, SharedResourceBroker


class MaterialGrainIntakeOwner:
    """An explicit new version; no implicit v2 or domain-reader fallback."""

    _origin = MaterialPipelineOwner._origin
    _key = MaterialPipelineOwner._key
    _borrow = MaterialPipelineOwner._borrow
    close = MaterialPipelineOwner.close

    def __init__(self, *, selection, shared_broker, authority_port, validator_port,
                 original_operations, canonical_repository_root=None):
        need(type(selection) is AcceptedGrainIntakeSelection, 'EXACT_GRAIN_INTAKE_SELECTION_REQUIRED')
        need(type(shared_broker) is SharedResourceBroker, 'ONE_INJECTED_SHARED_RESOURCE_BROKER_REQUIRED')
        self.selection, self.broker = selection, shared_broker
        self.fixture_only = selection.fixture_only
        self.authority_port, self.validator_port = authority_port, validator_port
        self.original_operations = original_operations
        self.repository_root = native_path(selection.canonical_repository_root)
        self.scope = selection.fingerprint()
        self._lock, self._closed = threading.RLock(), False
        self.metrics = {'opens': 0, 'closes': 0, 'bytes': 0, 'verified_reads': 0,
            'payload_reads': 0, 'metadata_reads': 0, 'proof_verifications': 0,
            'validator_calls': 0}
        if self.fixture_only:
            need(canonical_repository_root is not None, 'FIXTURE_CANONICAL_ROOT_REQUIRED')
            canonical = Path(canonical_repository_root).resolve(strict=True)
            target = Path(selection.canonical_repository_root).resolve(strict=True)
            need(not target.is_relative_to(canonical) and not canonical.is_relative_to(target)
                 and re.fullmatch('mas_material_pipeline_fixture_[a-f0-9]{32}', target.name),
                 'REPOSITORY_EXTERNAL_UNIQUE_FIXTURE_REQUIRED')
        else:
            need(selection.qualification_ref is not None and len(selection.current_role_bindings) == 5
                 and selection.validator_ref is not None and selection.code_closure_ref is not None
                 and selection.adopted_selection_ref is not None and selection.selection_ref is not None,
                 'GRAIN_INTAKE_QUALIFICATION_OR_CURRENT_FIVE_RESPONSIBILITIES_UNAVAILABLE')
            # Original owning classes, not a producer boolean or duck-typed port.
            from material_pipeline_integration_r1.grain_intake_ports_v3 import (
                RootGrainIntakeAuthority, RootGrainTransportValidator)
            from material_pipeline_integration_r1.intake_operations import OriginalStoreMaterialIntakeOperations
            need(type(authority_port) is RootGrainIntakeAuthority
                 and type(validator_port) is RootGrainTransportValidator
                 and type(original_operations) is OriginalStoreMaterialIntakeOperations
                 and authority_port.original_operations is original_operations
                 and authority_port.shared_broker is shared_broker
                 and authority_port.fixture_only is False and validator_port.fixture_only is False
                 and authority_port.interface_version == PROFILE
                 and validator_port.interface_version == 'mas-material-grain-transport-validation/3.0'
                 and validator_port.interface_ref == selection.validator_ref,
                 'GENUINE_CURRENT_GRAIN_AUTHORITY_VALIDATOR_AND_ORIGINAL_STORE_REQUIRED')
            need(all(x.expected_identity is not None for x in selection.origins),
                 'QUALIFIED_ORIGINAL_NATIVE_ORIGIN_IDENTITIES_REQUIRED')
        need(original_operations is not None, 'ORIGINAL_OPERATION_PERSISTENCE_NOT_BOUND')
        self._root_identity = fingerprint(no_reparse(self.repository_root).stat())[:3]
        need(self._root_identity == selection.repository_native_identity,
             'EXACT_OWNER_BOUND_REPOSITORY_NATIVE_IDENTITY_REQUIRED')
        self._origins = {(x.namespace, x.ref): x for x in selection.origins}
        try:
            self._load_documents()
        except BaseException:
            self.close()
            raise

    def assert_current(self):
        need(not self._closed, 'GRAIN_INTAKE_OWNER_CLOSED')
        need(fingerprint(no_reparse(self.repository_root).stat())[:3] == self._root_identity
             if hasattr(self, '_root_identity') else True, 'ORIGINAL_ROOT_NATIVE_IDENTITY_CHANGED')
        if self.authority_port is not None:
            self.authority_port.assert_current(self.selection)

    def _assert_read_current(self, token):
        need(not self._closed, 'GRAIN_INTAKE_OWNER_CLOSED')
        if token is None:
            self.assert_current()
        else:
            self.authority_port._assert_read_current(self.selection, self, token)

    @contextmanager
    def _borrow_read(self, token, namespace, ref):
        if token is None:
            with self._borrow(namespace, ref) as raw:
                yield raw
        else:
            self._assert_read_current(token)
            with token.borrow(namespace, ref) as raw:
                yield raw

    def _load_documents(self):
        if self.fixture_only:
            # Existing explicit fixtures retain their original strict path;
            # they do not become genuine Root batch credentials.
            return self._read_documents(None)
        need(getattr(self, '_constructor_reading', None) is None,
             'GRAIN_NESTED_OWNER_CONSTRUCTOR_READ_REFUSED')
        self._constructor_reading = object()
        try:
            with self.authority_port._constructor_read_batch(self.selection, self) as token:
                self._read_documents(token)
        finally:
            self._constructor_reading = None

    def _read_documents(self, token):
        s = self.selection
        self._assert_read_current(token)
        with self._borrow_read(token, 'metadata', s.binding_ref) as raw:
            need(document(raw) == s.binding.record(), 'EXACT_INDEPENDENT_V3_TRANSACTION_BINDING_REQUIRED')
        documents = []
        for ref in (s.compact_index_ref, s.collection_ref, s.collection_manifest_ref):
            with self._borrow_read(token, 'metadata', ref) as raw:
                documents.append(document(raw))
            self.metrics['metadata_reads'] += 1
        self.index, self.collection, self.manifest = documents
        validated = validate_transport_documents(s.binding, *documents)
        need(set(validated['allowed_value_origins']) == set(s.allowed_value_origins)
             and validated['files'] == s.payload_copy_grants,
             'ORIGINAL_SELECTION_SELECTOR_OR_WHOLE_FILE_GRANTS_CHANGED')
        # A selector grant is never a whole-file copy grant. Both must be
        # independently native-bound, including same-hash different namespaces.
        for value in s.allowed_value_origins:
            self._origin(value.namespace, value.selector.file)
            if self.authority_port is not None:
                if token is None:
                    self.authority_port.verify_value_origin(s, value)
                else:
                    self.authority_port._verify_value_origin_read(s, value, token)
            with self._borrow_read(token, value.namespace, value.selector.file) as raw:
                pointer(document(raw), value.selector.json_pointer)
        for grant in s.payload_copy_grants:
            self._origin(grant.namespace, grant.source_ref)
            if self.authority_port is not None:
                if token is None:
                    self.authority_port.verify_payload_copy(s, grant.namespace, grant.source_ref, grant.target_ref)
                else:
                    self.authority_port._verify_payload_copy_read(s, grant.namespace, grant.source_ref, grant.target_ref, token)
        with self._borrow_read(token, 'metadata', s.common_base_owner_return_ref):
            pass
        if self.authority_port is not None:
            if token is None:
                self.authority_port.verify_common_owner_return(s, s.common_base_owner_return_ref)
            else:
                self.authority_port._verify_common_owner_return_read(s, s.common_base_owner_return_ref, token)
        if self.validator_port is not None:
            if token is None:
                self.validator_port.verify_collection(s, self.index, self.collection, self.manifest)
            else:
                self.validator_port._verify_collection_read(s, self.index, self.collection, self.manifest, token)
            self.metrics['validator_calls'] += 1

    def authorize(self, action, request_id):
        self.assert_current()
        need(action in self.selection.allowed_actions and request_id == self.selection.operation_request_id,
             'ACTION_OR_REQUEST_OUTSIDE_ORIGINAL_V3_OWNER_SCOPE')
        need(action != 'intake' or self.selection.maximum_promotions == 1,
             'EXACT_ONE_V3_PROMOTION_NOT_AUTHORIZED')
        if self.authority_port is not None:
            self.authority_port.authorize(self.selection, action, request_id)

    @contextmanager
    def stream_copy(self, grant):
        self.assert_current()
        need(grant in self.selection.payload_copy_grants, 'WHOLE_FILE_COPY_GRANT_REQUIRED_NOT_SELECTOR_PERMISSION')
        if self.authority_port is not None:
            self.authority_port.verify_payload_copy(self.selection, grant.namespace, grant.source_ref, grant.target_ref)
        origin = self._origin(grant.namespace, grant.source_ref)
        while True:
            try:
                lease = NativeReadLease(origin, self.broker, self.metrics)
                break
            except ResourceUnavailable as error:
                if error.code != 'FILE_LEASE_LIMIT' or not self.broker.cache.evict_one():
                    raise
        with lease:
            allowance = min(1024 * 1024, self.broker.limits.raw_cache_bytes)
            with self.broker.raw_bytes(allowance):
                yield lease.chunks(allowance)
            self.metrics['payload_reads'] += 1

    def verify_generated_proof(self, target, proof_raw, *, operation_identity):
        self.assert_current()
        from .adapter_v3 import _namespace
        target = _namespace(self, target)
        expected_target = self.repository_root / self.selection.collection_prefix
        expected_stage = expected_target.parent / ('.stage-' + operation_identity['request_id'] + '-'
                                                    + operation_identity['command_sha256'][:16])
        need(target in (expected_target, expected_stage), 'EXACT_ORIGINAL_V3_COLLECTION_TARGET_REQUIRED')
        expected = expected_custody_proof(self.selection, operation_identity, self.manifest)
        need(proof_raw == encoded(expected), 'ACTUAL_V3_ADAPTER_PROOF_CLOSED_BYTES_CHANGED')
        proof_ref = FileRef.from_bytes(PROOF_PATH, proof_raw)
        proof_path = _namespace(self, target / PROOF_PATH)
        with NativeReadLease(NativeOrigin('received-proof', proof_ref, proof_path), self.broker, self.metrics) as lease:
            need(lease.read() == proof_raw, 'ACTUAL_WRITTEN_V3_PROOF_BYTES_CHANGED')
        for grant in self.selection.payload_copy_grants:
            path = _namespace(self, target / grant.target_ref.path)
            with NativeReadLease(NativeOrigin('received', grant.target_ref, path), self.broker, self.metrics) as lease:
                allowance = min(1024 * 1024, self.broker.limits.raw_cache_bytes)
                with self.broker.raw_bytes(allowance):
                    for _ in lease.chunks(allowance):
                        pass
        if self.validator_port is not None:
            self.validator_port.verify_collection_proof(self.selection, self.index, target, expected)
            self.metrics['validator_calls'] += 1
        self.metrics['proof_verifications'] += 1
        return {'status': 'owner_custody_verified', 'proof_sha256': proof_ref.sha256,
            'record_kind': expected['record_kind'], 'fixture_only': self.fixture_only,
            'scientific_ready': False, 'runtime_admission_created': False}

    def io_window(self, identity):
        from material_pipeline_integration_r1 import grain_io_guard_r1 as guard
        if self.fixture_only and not guard.fixture_guard_selected(self):
            return nullcontext()
        return guard.permit_io_window(self, identity)

    def output_permit(self, identity, path, ref):
        """Exact manifest file/proof permission, never a directory exemption."""
        from material_pipeline_integration_r1 import grain_io_guard_r1 as guard
        if self.fixture_only and not guard.fixture_guard_selected(self):
            return nullcontext()  # Unchanged old explicit fixture API only.
        return guard.permit_output(self, identity, path, ref)

    def promotion_permit(self, identity, stage, target):
        from material_pipeline_integration_r1 import grain_io_guard_r1 as guard
        if self.fixture_only and not guard.fixture_guard_selected(self):
            return nullcontext()
        return guard.permit_promotion(self, identity, stage, target)

    def continue_intake(self, request, *, raw_command):
        """Only an explicit Root intent for an existing known operation."""
        from .adapter_v3 import continue_collection_v3
        return continue_collection_v3(self, request, raw_command=raw_command)

    def intake(self, request, *, raw_command):
        from .adapter_v3 import intake_collection_v3
        return intake_collection_v3(self, request, raw_command=raw_command)

    def recover(self, request, *, raw_command):
        from .adapter_v3 import recover_intake_v3
        return recover_intake_v3(self, request, raw_command=raw_command)


def create_material_grain_intake_owner(*, selection, shared_broker, authority_port,
                                     validator_port, original_operations):
    need(type(selection) is AcceptedGrainIntakeSelection and selection.fixture_only is False,
         'CURRENT_PRODUCTION_GRAIN_INTAKE_SELECTION_UNAVAILABLE')
    return MaterialGrainIntakeOwner(selection=selection, shared_broker=shared_broker,
        authority_port=authority_port, validator_port=validator_port, original_operations=original_operations)


def create_material_grain_intake_owner_fixture(*, selection, shared_broker, canonical_repository_root,
                                             original_operations, authority_port=None, validator_port=None):
    need(type(selection) is AcceptedGrainIntakeSelection and selection.fixture_only is True,
         'EXPLICIT_NONSCIENTIFIC_V3_FIXTURE_SELECTION_REQUIRED')
    return MaterialGrainIntakeOwner(selection=selection, shared_broker=shared_broker,
        authority_port=authority_port, validator_port=validator_port, original_operations=original_operations,
        canonical_repository_root=canonical_repository_root)
