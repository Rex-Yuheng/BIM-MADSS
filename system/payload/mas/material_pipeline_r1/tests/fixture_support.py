"""Synthetic external fixtures and a supplied test-only original-operation port."""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import threading
import uuid

from ..adapter import IntakeRequest
from ..contracts import (CompactIndex, DomainViewRef, FileRef, INDEX_VERSION, IndexEntry, PROFILE,
                         ReviewCoverage, SCOPE, TypedGap, encoded)
from ..custody import NativeOrigin, fingerprint, native_path
from ..owner import AcceptedGenericSelection, create_material_owner_fixture


class FixtureOriginalOperations:
    """A synthetic supplied port, not a Store/DB or a production persistence claim."""
    def __init__(self):
        self.records, self.cas_calls = {}, 0
        self.fail_once_at = None
        self._lock = threading.Lock()

    def read(self, request_id):
        with self._lock:
            value = self.records.get(request_id)
            return None if value is None else json.loads(encoded(value))

    def compare_and_set(self, request_id, previous_hash, record):
        with self._lock:
            old = self.records.get(request_id)
            actual = None if old is None else hashlib.sha256(encoded(old)).hexdigest()
            if actual != previous_hash:
                raise RuntimeError('TEST_ONLY original CAS conflict')
            self.cas_calls += 1
            if self.fail_once_at == self.cas_calls:
                self.fail_once_at = None
                raise RuntimeError('TEST_ONLY lost original checkpoint')
            self.records[request_id] = json.loads(encoded(record))


def build_fixture(count, broker, *, payload_size=16384, review_override=None, operations_factory=None):
    parent = native_path(os.environ['PIPELINE_FIXTURE_PARENT'])
    parent.mkdir(parents=True, exist_ok=True)
    root = parent / ('mas_material_pipeline_fixture_' + uuid.uuid4().hex)
    root.mkdir(exist_ok=False)
    origins, entries, reviews = [], [], {}
    paths = {}

    def create(namespace, path, value):
        raw = value if type(value) is bytes else encoded(value)
        target = root / 'producer' / namespace.replace(':', '_') / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as output:
            output.write(raw)
        ref = FileRef.from_bytes(path, raw)
        origins.append(NativeOrigin(namespace, ref, target, fingerprint(target.stat())))
        paths[(namespace, path)] = target
        return ref

    common = create('metadata', 'common_owner_return.json', {'fixture_only': True, 'record_role': 'TEST_ONLY_NOT_A_REAL_OWNER_RETURN'})
    catalogue = create('metadata', 'catalogue.json', {'fixture_only': True, 'canonical_slot_ids': ['TEST_ONLY_SLOT'],
        'source_exceptions_automatically_adopted': False})
    payload_refs = []
    for number in range(count):
        entry_id = 'E_%06d' % number
        payload_refs.append(create('payload:' + entry_id, 'static_member.json', {
            'record_role': 'TEST_ONLY_RELEASED_STATIC_FACT_NOT_SCIENTIFIC',
            'ENV': {'factor': number + 1, 'state': 'accepted', 'fixture_only': True},
            'ECO': {'price': None, 'state': 'unknown', 'reason': 'TEST_ONLY_missing_price'},
            'padding': 'x' * payload_size}))
        reviews[entry_id] = {'outcome': 'accepted', 'covered_fields': ['ENV.factor', 'ECO.price'],
            'covered_claims': ['TEST_ONLY_static_facts'], 'scope_id': 'TEST_ONLY_' + entry_id,
            'reason': 'TEST_ONLY accepted static field coverage', 'identity': ['TEST_ONLY_NAMESPACE', entry_id, '1.0.0'],
            'database_version': 'TEST_ONLY_DB_1', 'profile_id': 'P_' + entry_id, 'use_id': 'U_' + entry_id, 'path_id': None}
    if review_override is not None:
        reviews['E_000000']['outcome'] = review_override
    review_ref = create('metadata', 'review.json', {'rows': reviews, 'signature_role': 'TEST_ONLY_NOT_HUMAN_AUTHENTICATION'})
    # A separate synthetic projected-review file cites the original synthetic
    # contribution/decision carrier. No file contains its own hash.
    for review in reviews.values():
        for name in ('source_conversion_ref', 'official_environment_ref', 'final_decision_ref', 'signature_event_ref'):
            review[name] = review_ref.record()
    projected_review_ref = create('metadata', 'projected_review.json', {'rows': reviews,
        'record_role': 'TEST_ONLY_REPRESENTATION_NOT_REVIEW_OR_SIGNATURE_ISSUANCE'})
    for number, payload in enumerate(payload_refs):
        entry_id = 'E_%06d' % number
        reference = payload
        review = ReviewCoverage(projected_review_ref, '/rows/' + entry_id, review_ref, review_ref, review_ref, review_ref,
            'accepted', ('ENV.factor', 'ECO.price'),
            ('TEST_ONLY_static_facts',), 'TEST_ONLY_' + entry_id, 'TEST_ONLY accepted static field coverage')
        views = (DomainViewRef('ENV', payload, '/ENV', reference, '/ENV/factor', 'REL_' + entry_id,
                    'P_' + entry_id, 'U_' + entry_id, 'TEST_ONLY_NATIVE_UNIT', ()),
                 DomainViewRef('ECO', payload, '/ECO', reference, '/ECO/price', 'REL_' + entry_id,
                    'P_' + entry_id, 'U_' + entry_id, None,
                    (TypedGap('ECO.price', 'unknown', 'TEST_ONLY_missing_price'),)))
        entries.append(IndexEntry(entry_id, 'material_mode', ('TEST_ONLY_NAMESPACE', entry_id, '1.0.0'),
            'TEST_ONLY_DB_1', 'TEST_ONLY_COMPONENT', 'TEST_ONLY_SLOT', reference,
            'P_' + entry_id, reference, 'U_' + entry_id, reference, None, 'REL_' + entry_id,
            review, (payload,), views, ('TEST_ONLY_static_only',), ()))
    adopted = create('metadata', 'adopted.json', {'schema_version': 'mas-material-adopted-selection/2.0',
        'interface_version': INDEX_VERSION, 'collection_id': 'TEST_ONLY_N_%d' % count, 'mode_id': 'material_mode',
        'entry_ids': [x.entry_id for x in entries], 'fixture_only': True})
    manifest = create('metadata', 'manifest.json', {'schema_version': 'mas-material-collection-manifest/2.0',
        'mode_id': 'material_mode', 'collection_id': 'TEST_ONLY_N_%d' % count,
        'entries': [{'entry_id': x.entry_id, 'payload_refs': [ref.record() for ref in x.payload_refs]} for x in entries],
        'material_count': count, 'profile_count': count, 'use_count': count, 'fixture_only': True})
    index = CompactIndex(INDEX_VERSION, 'TEST_ONLY_N_%d' % count, 'material_mode', catalogue, (),
                         adopted, manifest, common, count, count, count, tuple(entries), True)
    index_ref = create('metadata', 'compact_index.json', index.record())
    request_id = 'REQ_' + uuid.uuid4().hex
    collection_prefix = 'authority/construction_release_projections/material_mode/collections/' + index.collection_id
    binding_ref = create('metadata', 'binding.json', {'schema_version': 'mas-generic-material-binding/2.0',
        'scope_id': SCOPE, 'profile': PROFILE, 'mode_id': 'material_mode', 'collection_id': index.collection_id,
        'collection_prefix': collection_prefix, 'compact_index_ref': index_ref.record(),
        'permitted_entry_ids': [x.entry_id for x in entries], 'allowed_actions': ['read', 'intake', 'recover'],
        'operation_request_id': request_id, 'maximum_promotions': 1, 'fixture_only': True})
    selection = AcceptedGenericSelection(SCOPE, PROFILE, binding_ref, index_ref, 'material_mode', index.collection_id,
        collection_prefix, Path(os.environ['PIPELINE_CANONICAL_REPOSITORY_ROOT']), fingerprint(root.stat())[:3],
        None, (), None, None, tuple(origins), tuple(x.entry_id for x in entries),
        ('read', 'intake', 'recover'), request_id, 1, True)
    request = IntakeRequest('mas-generic-material-intake-command/2.0', request_id,
                           binding_ref, index_ref, 'material_mode', index.collection_id)
    command = encoded(request.record())
    operations = FixtureOriginalOperations() if operations_factory is None else operations_factory(request, command)
    owner = create_material_owner_fixture(root, selection=selection, broker=broker,
        canonical_repository_root=Path(os.environ['PIPELINE_CANONICAL_REPOSITORY_ROOT']), original_operations=operations)
    return {'root': root, 'owner': owner, 'index': index, 'selection': selection,
            'request': request, 'command': encoded(request.record()), 'operations': operations, 'paths': paths,
            'source_payload_bytes': sum(ref.bytes for ref in payload_refs), 'fixture_only': True}
