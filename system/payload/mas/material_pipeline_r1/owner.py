"""Concrete lazy custody Owner; production authority/validator remain original ports."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import threading

from .contracts import (CompactIndex, FileRef, INDEX_VERSION, PROFILE, PROOF_VERSION, SCOPE,
                        PipelineRefusal, digest, document, encoded, need, pointer)
from .custody import NativeOrigin, NativeReadLease, fingerprint, native_path, no_reparse
from .resources import ResourceUnavailable, SharedResourceBroker


@dataclass(frozen=True)
class AcceptedGenericSelection:
    """Original Root supplies these exact bindings after authenticating them.

    No producer boolean or old finite grant can authenticate this descriptor.
    The original authority port checks it again on each public operation.
    """
    scope_id: str
    profile: str
    binding_ref: FileRef
    index_ref: FileRef
    mode_id: str
    collection_id: str
    collection_prefix: str
    canonical_repository_root: Path
    repository_native_identity: tuple
    qualification_ref: FileRef | None
    current_roles: tuple[FileRef, ...]
    validator_ref: FileRef | None
    code_closure_ref: FileRef | None
    origins: tuple[NativeOrigin, ...]
    permitted_entry_ids: tuple[str, ...]
    allowed_actions: tuple[str, ...]
    operation_request_id: str | None
    maximum_promotions: int
    fixture_only: bool

    def fingerprint(self):
        return digest({'scope': self.scope_id, 'profile': self.profile, 'binding': self.binding_ref.record(),
            'index': self.index_ref.record(), 'mode': self.mode_id, 'collection': self.collection_id,
            'prefix': self.collection_prefix,
            'canonical_root': str(self.canonical_repository_root), 'repository_identity': self.repository_native_identity,
            'qualification': None if self.qualification_ref is None else self.qualification_ref.record(),
            'roles': [ref.record() for ref in self.current_roles],
            'validator': None if self.validator_ref is None else self.validator_ref.record(),
            'code': None if self.code_closure_ref is None else self.code_closure_ref.record(),
            'permitted_entries': list(self.permitted_entry_ids), 'actions': list(self.allowed_actions),
            'operation_request_id': self.operation_request_id, 'maximum_promotions': self.maximum_promotions,
            'fixture_only': self.fixture_only,
            'origins': [{'namespace': x.namespace, 'ref': x.ref.record(), 'path': str(x.source_origin),
                         'identity': x.expected_identity} for x in self.origins]})


@dataclass(frozen=True)
class _NativeContent:
    ref: FileRef
    raw: bytes
    lease: NativeReadLease = field(compare=False)


class MaterialPipelineOwner:
    def __init__(self, repository_root, *, accepted_selection, broker, authority_port=None,
                 validator_port=None, original_operations=None, canonical_repository_root=None):
        need(isinstance(accepted_selection, AcceptedGenericSelection), 'GENERIC_ORIGINAL_OWNER_SELECTION_REQUIRED')
        need(isinstance(broker, SharedResourceBroker), 'ONE_INJECTED_SHARED_RESOURCE_BROKER_REQUIRED')
        self.selection, self.broker = accepted_selection, broker
        self.authority_port, self.validator_port, self.original_operations = authority_port, validator_port, original_operations
        self.repository_root = native_path(repository_root)
        self.scope = accepted_selection.fingerprint()
        self._lock, self._closed = threading.RLock(), False
        self.metrics = {'opens': 0, 'closes': 0, 'bytes': 0, 'verified_reads': 0,
                        'payload_reads': 0, 'metadata_reads': 0, 'proof_verifications': 0,
                        'validator_calls': 0, 'index_pages': 0, 'queries': 0}
        s = self.selection
        need(s.scope_id == SCOPE and s.profile == PROFILE and s.mode_id == 'material_mode'
             and s.collection_prefix == 'authority/construction_release_projections/material_mode/collections/' + s.collection_id,
             'NEW_GENERIC_VERSION_SCOPE_AND_MODE_REQUIRED')
        need(type(s.maximum_promotions) is int and s.maximum_promotions in (0, 1)
             and set(s.allowed_actions).issubset({'read', 'intake', 'recover'})
             and ('intake' not in s.allowed_actions or (s.maximum_promotions == 1 and s.operation_request_id)),
             'EXACT_ORIGINAL_ACTION_AND_PROMOTION_SCOPE_REQUIRED')
        if s.fixture_only:
            need(canonical_repository_root is not None, 'FIXTURE_CANONICAL_ROOT_REQUIRED')
            canonical, target = Path(canonical_repository_root).resolve(strict=True), Path(repository_root).resolve(strict=True)
            need(not target.is_relative_to(canonical) and not canonical.is_relative_to(target)
                 and re.fullmatch('mas_material_pipeline_fixture_[a-f0-9]{32}', target.name),
                 'REPOSITORY_EXTERNAL_UNIQUE_FIXTURE_REQUIRED')
        else:
            need(self.repository_root == native_path(s.canonical_repository_root), 'EXACT_CANONICAL_ORIGINAL_REPOSITORY_REQUIRED')
            need(s.qualification_ref is not None and len(s.current_roles) == 5 and s.validator_ref is not None
                 and s.code_closure_ref is not None and authority_port is not None and validator_port is not None,
                 'GENERIC_OWNER_QUALIFICATION_OR_ORIGINAL_VALIDATOR_UNAVAILABLE')
            need(getattr(authority_port, 'interface_version', None) == PROFILE
                 and getattr(validator_port, 'interface_ref', None) == s.validator_ref,
                 'EXACT_NEW_VERSION_ORIGINAL_AUTHORITY_AND_VALIDATOR_REQUIRED')
            need(all(origin.expected_identity is not None for origin in s.origins),
                 'QUALIFIED_ORIGINAL_NATIVE_ORIGIN_IDENTITIES_REQUIRED')
        self._root_identity = fingerprint(no_reparse(self.repository_root).stat())[:3]
        need(self._root_identity == s.repository_native_identity, 'EXACT_OWNER_BOUND_REPOSITORY_NATIVE_IDENTITY_REQUIRED')
        self._origins = {(x.namespace, x.ref): x for x in s.origins}
        need(len(self._origins) == len(s.origins), 'DUPLICATE_NATIVE_ORIGIN_BINDING_FORBIDDEN')
        try:
            self._load_index()
        except BaseException:
            self.close()
            raise

    def _load_index(self):
        s = self.selection
        self.assert_current()
        with self._borrow('metadata', s.binding_ref) as raw:
            binding = document(raw)
        need(binding == {'schema_version': 'mas-generic-material-binding/2.0', 'scope_id': s.scope_id,
            'profile': s.profile, 'mode_id': s.mode_id, 'collection_id': s.collection_id,
            'collection_prefix': s.collection_prefix, 'compact_index_ref': s.index_ref.record(),
            'permitted_entry_ids': list(s.permitted_entry_ids), 'allowed_actions': list(s.allowed_actions),
            'operation_request_id': s.operation_request_id, 'maximum_promotions': s.maximum_promotions,
            'fixture_only': s.fixture_only}, 'EXACT_INDEPENDENT_GENERIC_OWNER_BINDING_REQUIRED')
        with self._borrow('metadata', s.index_ref) as raw:
            self.index = CompactIndex.from_bytes(raw)
        need(self.index.collection_id == s.collection_id and self.index.mode_id == s.mode_id
             and self.index.fixture_only is s.fixture_only
             and set(s.permitted_entry_ids).issubset({x.entry_id for x in self.index.entries}),
             'OWNER_SELECTED_INDEX_OR_PERMITTED_SUBSET_CHANGED')
        self._entries = {x.entry_id: x for x in self.index.entries}
        with self._borrow('metadata', self.index.collection_manifest_ref) as raw:
            manifest = document(raw)
        need(manifest == {'schema_version': 'mas-material-collection-manifest/2.0',
            'mode_id': self.index.mode_id, 'collection_id': self.index.collection_id,
            'entries': [{'entry_id': x.entry_id, 'payload_refs': [ref.record() for ref in x.payload_refs]} for x in self.index.entries],
            'material_count': self.index.material_count, 'profile_count': self.index.profile_count,
            'use_count': self.index.use_count, 'fixture_only': s.fixture_only}, 'EXACT_CLOSED_COLLECTION_MANIFEST_REQUIRED')
        with self._borrow('metadata', self.index.adopted_selection_ref) as raw:
            adopted = document(raw)
        need(adopted == {'schema_version': 'mas-material-adopted-selection/2.0', 'interface_version': INDEX_VERSION,
            'collection_id': self.index.collection_id, 'mode_id': self.index.mode_id,
            'entry_ids': [x.entry_id for x in self.index.entries], 'fixture_only': s.fixture_only},
            'EXPLICIT_ADOPTED_SELECTION_REQUIRED')
        # The Owner binds this separately pinned record; no contents are guessed
        # from an equal hash, filename revision or source catalogue label.
        with self._borrow('metadata', self.index.common_base_owner_return_ref):
            pass
        if s.fixture_only:
            with self._borrow('metadata', self.index.catalogue_ref) as raw:
                catalogue = document(raw)
            need(catalogue.get('fixture_only') is True
                 and all(entry.canonical_slot_id in catalogue.get('canonical_slot_ids', ()) for entry in self.index.entries),
                 'EXACT_FIXTURE_CATALOGUE_SELECTION_REQUIRED')
        else:
            self.authority_port.verify_catalogue_scope(s, self.index.catalogue_ref,
                self.index.source_catalogue_exception_refs, self.index.entries)

    def assert_current(self):
        need(not self._closed, 'GENERIC_ORIGINAL_OWNER_CLOSED')
        need(fingerprint(no_reparse(self.repository_root).stat())[:3] == self._root_identity
             if hasattr(self, '_root_identity') else True, 'ORIGINAL_ROOT_NATIVE_IDENTITY_CHANGED')
        if not self.selection.fixture_only:
            self.authority_port.assert_current(self.selection)

    def _origin(self, namespace, ref):
        origin = self._origins.get((namespace, ref))
        need(origin is not None, 'REF_OUTSIDE_ORIGINAL_OWNER_EXACT_NAMESPACE_SCOPE')
        return origin

    def _key(self, origin):
        return (self.scope, origin.namespace, origin.ref.path, origin.ref.bytes, origin.ref.sha256,
                str(native_path(origin.source_origin)))

    @contextmanager
    def _borrow(self, namespace, ref):
        self.assert_current()
        if ref.bytes > self.broker.limits.raw_cache_bytes:
            raise ResourceUnavailable('CACHE_ITEM_REQUIRES_STREAMING')
        origin = self._origin(namespace, ref)
        key = self._key(origin)
        # The per-Owner lock prevents duplicate cold fills. Cross-Owner fills
        # still compare exact scope/path/raw bytes in the one shared cache.
        with self._lock:
            with self.broker.cache.borrow('source', key) as content:
                if content is not None:
                    content.lease.replay()
                    yield content.raw
                    return
            reservation, lease = None, None
            try:
                while True:
                    try:
                        reservation = self.broker.raw_bytes(ref.bytes)
                        lease = NativeReadLease(origin, self.broker, self.metrics)
                        break
                    except ResourceUnavailable as error:
                        if reservation is not None:
                            reservation.close(); reservation = None
                        if error.code not in ('RAW_BYTE_LIMIT', 'FILE_LEASE_LIMIT') or not self.broker.cache.evict_one():
                            raise
                raw = lease.read()
                content = _NativeContent(ref, raw, lease)
                self.broker.cache.put('source', key, content, byte_size=ref.bytes, closer=lease.close, reservation=reservation)
                reservation = lease = None
                with self.broker.cache.borrow('source', key) as selected:
                    need(selected is not None, 'SCOPED_NATIVE_CACHE_FILL_UNAVAILABLE')
                    yield selected.raw
            finally:
                if lease is not None:
                    lease.close()
                if reservation is not None:
                    reservation.close()

    def _entry(self, entry_id):
        self.assert_current()
        need(entry_id in self.selection.permitted_entry_ids and entry_id in self._entries,
             'MATERIAL_PROFILE_USE_NOT_PERMITTED_BY_CURRENT_OWNER_SCOPE')
        return self._entries[entry_id]

    def authorize(self, action, request_id=None):
        self.assert_current()
        need(action in self.selection.allowed_actions, 'ACTION_OUTSIDE_ORIGINAL_OWNER_SCOPE')
        if action == 'recover':
            need(request_id == self.selection.operation_request_id, 'EXACT_ORIGINAL_RECOVERY_REQUEST_SCOPE_REQUIRED')
        if action == 'intake':
            need(request_id == self.selection.operation_request_id and self.selection.maximum_promotions == 1,
                 'EXACT_ORIGINAL_INTAKE_REQUEST_AND_PROMOTION_SCOPE_REQUIRED')

    def page(self, *, offset=0, limit=50, component_type=None, slot_id=None, use_id=None):
        self.authorize('read')
        need(type(offset) is int and offset >= 0 and type(limit) is int and 0 < limit <= 200,
             'BOUNDED_INDEX_PAGE_REQUIRED')
        rows = [x for x in self.index.entries if x.entry_id in self.selection.permitted_entry_ids
                and (component_type is None or x.component_type == component_type)
                and (slot_id is None or x.canonical_slot_id == slot_id) and (use_id is None or x.use_id == use_id)]
        self.metrics['index_pages'] += 1
        return {'schema_version': INDEX_VERSION, 'collection_id': self.index.collection_id,
                'counts': {'materials': self.index.material_count, 'profiles': self.index.profile_count, 'uses': self.index.use_count},
                'matched_entries': len(rows), 'offset': offset, 'entries': [x.record() for x in rows[offset:offset + limit]],
                'payload_read_performed': False, 'scientific_ready': False, 'fixture_only': self.selection.fixture_only}

    def _review(self, entry):
        with self._borrow('metadata', entry.review.review_ref) as raw:
            observed = pointer(document(raw), entry.review.review_pointer)
        expected = {'outcome': entry.review.outcome, 'covered_fields': list(entry.review.covered_fields),
            'covered_claims': list(entry.review.covered_claims), 'scope_id': entry.review.scope_id,
            'reason': entry.review.reason, 'identity': list(entry.identity), 'database_version': entry.database_version,
            'profile_id': entry.profile_id, 'use_id': entry.use_id, 'path_id': entry.path_id}
        for name in ('source_conversion_ref', 'official_environment_ref', 'final_decision_ref', 'signature_event_ref'):
            value = getattr(entry.review, name)
            expected[name] = None if value is None else value.record()
        need(observed == expected, 'ACTUAL_REVIEW_OUTCOME_IDENTITY_AND_COVERAGE_MISMATCH')
        need(entry.review.outcome in ('accepted', 'conditional'), 'EXACT_USE_REVIEW_' + entry.review.outcome.upper())

    def read_view(self, entry_id, *, domain, required_fields=()):
        self.authorize('read')
        entry = self._entry(entry_id)
        self._review(entry)
        views = [x for x in entry.domain_views if x.domain == domain]
        need(len(views) == 1, 'EXACT_DOMAIN_VIEW_UNAVAILABLE_OR_AMBIGUOUS')
        view = views[0]
        need(all(field in entry.review.covered_fields for field in required_fields), 'FIELD_OUTSIDE_ACTUAL_REVIEW_COVERAGE')
        need(not any(gap.field in required_fields and gap.state not in ('accepted', 'not_applicable') for gap in (*entry.gaps, *view.gaps)),
             'REQUIRED_DOMAIN_FIELD_TYPED_UNAVAILABLE')
        self.metrics['queries'] += 1
        with self._borrow('payload:' + entry.entry_id, view.content_ref) as raw:
            self.metrics['payload_reads'] += 1
            key = (self.scope, entry.entry_id, domain, tuple(required_fields), entry.review.review_ref.sha256,
                   view.content_ref.sha256, self.index.adopted_selection_ref.sha256)
            # Current authority, actual review and retained original byte replay
            # ran above. Only this exact validated scope can reuse its view.
            with self.broker.cache.borrow('qualification', key) as cached:
                if cached is not None:
                    return document(cached)
            if not self.selection.fixture_only:
                self.validator_port.verify_selected_view(self.selection, entry, view, raw)
                self.metrics['validator_calls'] += 1
            value = pointer(document(raw), view.pointer)
            result = {'schema_version': 'mas-static-domain-evidence-view/2.0', 'domain': domain,
                'entry_id': entry.entry_id, 'identity': list(entry.identity), 'database_version': entry.database_version,
                'release_id': entry.release_id, 'profile_id': entry.profile_id, 'use_id': entry.use_id, 'path_id': entry.path_id,
                'value': value, 'native_unit': view.native_unit, 'source_ref': view.source_ref.record(),
                'source_field': view.source_field, 'content_ref': view.content_ref.record(),
                'review_ref': entry.review.review_ref.record(), 'review_outcome': entry.review.outcome,
                'typed_gaps': [dict(field=x.field, state=x.state, reason=x.reason) for x in (*entry.gaps, *view.gaps)],
                'input_hash': digest({'entry': entry.record(), 'index': self.selection.index_ref.record(), 'domain': domain}),
                'scientific_ready': False, 'result_created': False, 'fixture_only': self.selection.fixture_only}
            packed = encoded(result)
            self.broker.cache.put('qualification', key, packed, byte_size=len(packed))
            return result

    @contextmanager
    def stream_payload(self, entry_id, ref, *, chunk_size=1024 * 1024):
        need('read' in self.selection.allowed_actions or 'intake' in self.selection.allowed_actions,
             'ACTION_OUTSIDE_ORIGINAL_OWNER_SCOPE')
        entry = self._entry(entry_id)
        need(ref in entry.payload_refs, 'PAYLOAD_OUTSIDE_EXACT_SELECTED_MATERIAL')
        origin = self._origin('payload:' + entry.entry_id, ref)
        while True:
            try:
                lease = NativeReadLease(origin, self.broker, self.metrics)
                break
            except ResourceUnavailable as error:
                if error.code != 'FILE_LEASE_LIMIT' or not self.broker.cache.evict_one():
                    raise
        with lease:
            # Streaming uses a shared bounded transient allowance, not a second
            # cache or a >64MiB in-memory member. Exhaustion remains typed.
            allowance = min(chunk_size, self.broker.limits.raw_cache_bytes)
            with self.broker.raw_bytes(allowance):
                yield lease.chunks(allowance)

    def verify_generated_proof(self, target, proof_raw, *, operation_identity):
        self.assert_current()
        need(set(self.selection.permitted_entry_ids) == set(self._entries),
             'WHOLE_COLLECTION_PROOF_OUTSIDE_EXACT_OWNER_PERMITTED_SCOPE')
        need(any(action in self.selection.allowed_actions for action in ('read', 'intake', 'recover')),
             'ACTION_OUTSIDE_ORIGINAL_OWNER_SCOPE')
        need(operation_identity.get('request_id') == self.selection.operation_request_id,
             'EXACT_ORIGINAL_PROOF_OPERATION_ID_REQUIRED')
        target = no_reparse(target)
        expected_target = self.repository_root / self.selection.collection_prefix
        expected_stage = expected_target.parent / ('.stage-' + operation_identity['request_id'] + '-'
                                                   + operation_identity['command_sha256'][:16])
        need(target in (expected_target, expected_stage), 'EXACT_ORIGINAL_OPERATION_COLLECTION_TARGET_REQUIRED')
        proof_ref = FileRef.from_bytes('custody_proof.json', proof_raw)
        with NativeReadLease(NativeOrigin('received-proof', proof_ref, target / proof_ref.path),
                             self.broker, self.metrics) as proof_lease:
            actual_proof_raw = proof_lease.read()
        need(actual_proof_raw == proof_raw, 'ACTUAL_WRITTEN_ADAPTER_PROOF_BYTES_CHANGED')
        proof = document(actual_proof_raw)
        requested = []
        for entry in self.index.entries:
            for ref in entry.payload_refs:
                requested.append(FileRef('members/' + entry.entry_id + '/' + ref.path, ref.bytes, ref.sha256))
        expected = {'schema_version': PROOF_VERSION, 'record_kind': 'owner_verified_generic_static_custody_not_admission',
            'mode_id': self.index.mode_id, 'collection_id': self.index.collection_id,
            'binding_ref': self.selection.binding_ref.record(), 'compact_index_ref': self.selection.index_ref.record(),
            'collection_manifest_ref': self.index.collection_manifest_ref.record(),
            'common_base_owner_return_ref': self.index.common_base_owner_return_ref.record(),
            'operation_identity': operation_identity,
            'counts': {'materials': self.index.material_count, 'profiles': self.index.profile_count, 'uses': self.index.use_count},
            'fixture_only': self.selection.fixture_only, 'scientific_ready': False, 'runtime_admission_created': False,
            'files': [ref.record() for ref in sorted(requested, key=lambda item: item.path)]}
        need(proof == expected, 'ACTUAL_ADAPTER_PROOF_CLOSED_FIELDS_OR_BINDING_CHANGED')
        need(target.parent == (self.repository_root / self.selection.collection_prefix).parent,
             'EXACT_OWNER_COLLECTION_STAGING_PARENT_REQUIRED')
        for ref in requested:
            with NativeReadLease(NativeOrigin('received', ref, target / ref.path), self.broker, self.metrics) as lease:
                allowance = min(1024 * 1024, self.broker.limits.raw_cache_bytes)
                with self.broker.raw_bytes(allowance):
                    for _ in lease.chunks(allowance):
                        pass
        self.metrics['proof_verifications'] += 1
        if not self.selection.fixture_only:
            self.validator_port.verify_collection_proof(self.selection, self.index, target, proof)
            self.metrics['validator_calls'] += 1
        return {'status': 'owner_custody_verified', 'proof_sha256': FileRef.from_bytes('custody_proof.json', proof_raw).sha256,
                'scientific_ready': False, 'fixture_only': self.selection.fixture_only}

    def close(self):
        with self._lock:
            if not self._closed:
                self.broker.cache.invalidate_scope(self.scope)
                self._closed = True


def create_material_owner(repository_root, *, accepted_selection=None, broker=None,
                          authority_port=None, validator_port=None, original_operations=None):
    need(isinstance(accepted_selection, AcceptedGenericSelection) and not accepted_selection.fixture_only,
         'GENERIC_CURRENT_PRODUCTION_OWNER_SELECTION_UNAVAILABLE')
    return MaterialPipelineOwner(repository_root, accepted_selection=accepted_selection, broker=broker,
        authority_port=authority_port, validator_port=validator_port, original_operations=original_operations)


def create_material_owner_fixture(repository_root, *, selection, broker, canonical_repository_root,
                                  original_operations=None):
    need(selection.fixture_only is True, 'EXPLICIT_NONSCIENTIFIC_FIXTURE_SELECTION_REQUIRED')
    return MaterialPipelineOwner(repository_root, accepted_selection=selection, broker=broker,
        original_operations=original_operations, canonical_repository_root=canonical_repository_root)
