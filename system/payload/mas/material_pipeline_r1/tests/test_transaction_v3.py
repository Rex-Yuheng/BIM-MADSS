"""Retained external synthetic fixtures: mechanism evidence, never qualification.

Only the new transport transaction is exercised. No original material, Store,
Owner process, HTTP, Host, formula, solver, scientific check or scale rerun.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid

from material_pipeline_r1.contracts import FileRef, PipelineRefusal, digest, document, encoded
from material_pipeline_r1.contracts_v3 import CompactIndex, INDEX_VERSION, ProvenancePin, Selector, ValueOrigin
from material_pipeline_r1.custody import NativeOrigin, fingerprint, native_path
from material_pipeline_r1.intake_contracts_v3 import (AcceptedGrainIntakeSelection, CurrentRoleBinding,
    TransactionBindingV3, IntakeRequestV3, PayloadCopyGrant, PROFILE, SCOPE, BINDING_SCHEMA,
    SELECTION_SCHEMA, COLLECTION_SCHEMA, MANIFEST_SCHEMA, COMMAND_SCHEMA,
    validate_transport_documents, index_value_origins, request_identity)
from material_pipeline_r1.resources import SharedResourceBroker
from material_pipeline_r1.transaction_owner_v3 import (create_material_grain_intake_owner,
    create_material_grain_intake_owner_fixture)
import material_pipeline_r1.adapter_v3 as adapter


FIXTURE_ROOTS = []
OBSERVATIONS = []
CANONICAL = Path(__file__).resolve().parents[10]


class FixtureOperations:
    """Explicit synthetic CAS; production class remains the original port."""
    fixture_only = True

    def __init__(self):
        self.value, self.writes, self.reads = None, [], 0
        self.before, self.after = None, None

    def read(self, request_id):
        self.reads += 1
        return None if self.value is None else document(encoded(self.value))

    def compare_and_set(self, request_id, previous_hash, record):
        if self.before:
            self.before(record)
        if (None if self.value is None else digest(self.value)) != previous_hash:
            raise PipelineRefusal('FIXTURE_CAS_CONFLICT')
        if self.value is not None and self.value['identity'] != record['identity']:
            raise PipelineRefusal('FIXTURE_OPERATION_ID_CONTENT_CONFLICT')
        prior = self.value
        if prior != record:
            transitions = {None: {'copying'}, 'copying': {'copying', 'validated'},
                'validated': {'promoting'}, 'promoting': {'promoted'}, 'promoted': set()}
            if record['state'] not in transitions[None if prior is None else prior['state']]:
                raise PipelineRefusal('FIXTURE_STATE_REGRESSION')
            if prior is not None and record['completed_count'] < prior['completed_count']:
                raise PipelineRefusal('FIXTURE_PROGRESS_REGRESSION')
            self.value = document(encoded(record))
            self.writes.append(document(encoded(record)))
        if self.after:
            self.after(record)


class FixtureAuthority:
    fixture_only = True

    def __init__(self):
        self.current, self.copy_calls, self.value_calls, self.common_calls = True, [], [], 0

    def assert_current(self, selection):
        if not self.current:
            raise PipelineRefusal('FIXTURE_CURRENT_GRANT_REVOKED')

    def authorize(self, selection, action, request_id):
        self.assert_current(selection)

    def verify_value_origin(self, selection, origin):
        if origin not in selection.allowed_value_origins:
            raise PipelineRefusal('FIXTURE_VALUE_GRANT_REQUIRED')
        self.value_calls.append(origin)

    def verify_payload_copy(self, selection, namespace, source_ref, target_ref):
        grant = PayloadCopyGrant(namespace, source_ref, target_ref)
        if grant not in selection.payload_copy_grants:
            raise PipelineRefusal('FIXTURE_COPY_GRANT_REQUIRED')
        self.copy_calls.append(grant)

    def verify_common_owner_return(self, selection, common_ref):
        self.common_calls += 1
        if common_ref != selection.common_base_owner_return_ref:
            raise PipelineRefusal('FIXTURE_COMMON_RETURN_CHANGED')


class FixtureValidator:
    fixture_only = True

    def __init__(self):
        self.collections, self.proofs = [], []

    def verify_collection(self, selection, index, collection, manifest):
        validate_transport_documents(selection.binding, index, collection, manifest)
        self.collections.append(collection)

    def verify_collection_proof(self, selection, index, target, proof):
        # Observe the real Adapter-created file, never supply a handwritten proof.
        actual = document((target / 'custody_proof.json').read_bytes())
        if actual != proof:
            raise PipelineRefusal('FIXTURE_ACTUAL_PROOF_REQUIRED')
        self.proofs.append({'target': str(target), 'proof': actual})


class SyntheticFixture:
    def __init__(self):
        self.root = Path(tempfile.gettempdir()) / ('mas_material_pipeline_fixture_' + uuid.uuid4().hex)
        self.root.mkdir()
        FIXTURE_ROOTS.append(str(self.root))
        self.broker = SharedResourceBroker()
        self.origins = []
        self.closed = False
        self.owner = None
        self.operations, self.authority, self.validator = FixtureOperations(), FixtureAuthority(), FixtureValidator()
        source = {'profile': {'profile_id': 'synthetic-profile', 'native_unit': 'm3'},
            'use': {'use_id': 'synthetic-use', 'path_id': None, 'component_type': None, 'main_component_id': None},
            'physical': {'thickness': None}, 'ENV': {'GWP': None}}
        review = {'scope': {'scope_id': 'synthetic-scope', 'fields_and_claims': ['GWP', 'opaque whole literal; not unioned'],
            'limits': ['TEST_ONLY not a scientific admission']},
            'steps': [{'step_id': 'source_conversion', 'outcome': 'supported'},
                      {'step_id': 'official_environment', 'outcome': 'unavailable'}],
            'final_decision': {'outcome': 'partial', 'reason': 'synthetic gap retained'},
            'signature_event': {'signature_id': 'synthetic-signature', 'signed_at': None}}
        self.source_ref = self.add('source', 'original/source.json', encoded(source))
        self.review_ref = self.add('review', 'original/review.json', encoded(review))
        opaque = ProvenancePin('TEST_ONLY/opaque-evidence-not-a-native-read-grant.json', 1, '0' * 64)
        def origin(namespace, ref, pointer):
            return ValueOrigin(namespace, Selector(ref, pointer), opaque)
        profile = origin('source', self.source_ref, '/profile')
        use = origin('source', self.source_ref, '/use')
        physical = origin('source', self.source_ref, '/physical')
        coverage = {'domain': 'ENV', 'field_id': 'GWP', 'scope_id': 'synthetic-scope',
            'scope_origin': asdict(origin('review', self.review_ref, '/scope')),
            'source_conversion': asdict(origin('review', self.review_ref, '/steps/0')),
            'official_environment': asdict(origin('review', self.review_ref, '/steps/1')),
            'final_decision': asdict(origin('review', self.review_ref, '/final_decision')),
            'signature_event': asdict(origin('review', self.review_ref, '/signature_event')),
            'signature': {'signature_id': 'synthetic-signature', 'signature_ref': self.review_ref.record(),
                'signer_id': 'TEST_ONLY', 'signed_at': None},
            'fields_and_claims': ['GWP', 'opaque whole literal; not unioned'], 'outcome': 'partial',
            'original_scope_status': 'partial', 'reason': 'synthetic gap retained',
            'limits': ['TEST_ONLY not a scientific admission'], 'binding_json': '{"original":null}',
            'source_pins': [self.source_ref.record()]}
        view = {'domain': 'ENV', 'original_domain_label': 'ENV', 'field_id': 'GWP', 'review_scope_id': 'synthetic-scope',
            'value_origin': asdict(origin('source', self.source_ref, '/ENV/GWP')),
            'permitted_use_origins': [asdict(use)], 'applicability_limit_origins': [coverage['scope_origin']],
            'native_unit': 'kgCO2eq/m3', 'original_projection_json': '{"GWP":null}',
            'gaps': [{'field': 'GWP', 'state': 'unavailable', 'reason': 'TEST_ONLY original missing factor'}]}
        entry = {'entry_id': 'use:' + 'a' * 64, 'identity': ['TEST_ONLY', 'synthetic-material', 'v1'],
            'database_version': 'TEST_ONLY-v1', 'profile_id': 'synthetic-profile', 'profile_origin': asdict(profile),
            'use_origin': asdict(use), 'physical_origin': asdict(physical), 'release_id': 'TEST_ONLY-source',
            'path_id': None, 'canonical_slot_id': 'TEST_ONLY-slot', 'original_component_type': None,
            'original_main_component_id': None,
            'navigation': {'state': 'pending', 'component_type': None, 'catalogue_ref': None,
                'catalogue_provenance_ref': None, 'catalogue_pointer': None, 'selection_ref': None,
                'source_state_id': None, 'reason': 'TEST_ONLY no navigation selection'},
            'review_coverages': [coverage], 'domain_views': [view],
            'gaps': [{'field': 'component_type', 'state': 'unavailable', 'reason': 'literal null retained'}]}
        self.index = {'schema_version': INDEX_VERSION, 'mode_id': 'material_mode', 'data_origin': 'synthetic_fixture',
            'source_batch_ref': asdict(opaque), 'source_request_ref': asdict(opaque), 'source_interface_id': 'TEST_ONLY',
            'source_interface_version': '3.0', 'source_adoption_state': 'not_adopted', 'adopted_selection_ref': None,
            'material_count': 1, 'profile_count': 1, 'use_count': 1, 'entries': [entry]}
        self.index_raw = encoded(self.index)
        index_ref = self.add('metadata', 'metadata/index.json', self.index_raw)
        self.grants = (PayloadCopyGrant('source', self.source_ref,
            FileRef('sources/payload.json', self.source_ref.bytes, self.source_ref.sha256)),
            PayloadCopyGrant('review', self.review_ref,
            FileRef('reviews/original.json', self.review_ref.bytes, self.review_ref.sha256)))
        self.manifest = {'schema_version': MANIFEST_SCHEMA, 'collection_id': 'test-grain-collection',
            'mode_id': 'material_mode', 'purpose': 'static_transport_only', 'compact_index_ref': index_ref.record(),
            'entries': [{'entry_id': entry['entry_id'], 'index_pointer': '/entries/0'}],
            'files': [x.record() for x in self.grants],
            'allowed_value_origins': [asdict(x) for x in index_value_origins(self.index)],
            'fixture_only': True, 'scientific_ready': False, 'runtime_admission_created': False}
        manifest_ref = self.add('metadata', 'metadata/manifest.json', encoded(self.manifest))
        common_ref = self.add('metadata', 'metadata/original_owner_return.json', encoded({
            'schema_version': 'TEST_ONLY_ORIGINAL_OWNER_RETURN', 'fixture_only': True,
            'collection_id': 'test-grain-collection', 'compact_index_ref': index_ref.record(),
            'collection_manifest_ref': manifest_ref.record(), 'accepted_purpose': 'static_transport_only'}))
        self.collection = {'schema_version': COLLECTION_SCHEMA, 'collection_id': 'test-grain-collection',
            'mode_id': 'material_mode', 'purpose': 'static_transport_only', 'compact_index_ref': index_ref.record(),
            'collection_manifest_ref': manifest_ref.record(), 'common_base_owner_return_ref': common_ref.record(),
            'entry_ids': [entry['entry_id']], 'material_count': 1, 'profile_count': 1, 'use_count': 1,
            'fixture_only': True, 'scientific_ready': False, 'runtime_admission_created': False}
        collection_ref = self.add('metadata', 'metadata/collection.json', encoded(self.collection))
        self.binding = TransactionBindingV3(BINDING_SCHEMA, PROFILE, SCOPE, 'material_mode', 'test-grain-collection',
            'authority/construction_release_projections/material_mode/grain_collections/test-grain-collection',
            collection_ref, index_ref, manifest_ref, common_ref, (entry['entry_id'],), ('read', 'intake', 'recover'),
            'test-' + uuid.uuid4().hex, 1, True)
        binding_ref = self.add('metadata', 'metadata/binding.json', encoded(self.binding.record()))
        self.selection = AcceptedGrainIntakeSelection(SELECTION_SCHEMA, binding_ref, self.root,
            fingerprint(self.root.stat())[:3], None, (), None, None, None, tuple(self.origins),
            tuple(index_value_origins(self.index)), self.grants, True, self.binding)
        self.request = IntakeRequestV3(COMMAND_SCHEMA, self.binding.operation_request_id, PROFILE, 'material_mode',
            self.binding.collection_id, binding_ref, collection_ref, index_ref, manifest_ref, common_ref)
        self.raw_command = encoded(self.request.record())

    def add(self, namespace, relative, raw):
        ref = FileRef.from_bytes(relative, raw)
        path = native_path(self.root / 'original' / relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw)
        self.origins.append(NativeOrigin(namespace, ref, path, fingerprint(path.stat())))
        return ref

    def open(self, selection=None):
        self.owner = create_material_grain_intake_owner_fixture(selection=selection or self.selection,
            shared_broker=self.broker, canonical_repository_root=CANONICAL, original_operations=self.operations,
            authority_port=self.authority, validator_port=self.validator)
        return self.owner

    def close(self):
        if self.owner is not None:
            self.owner.close()
        before = self.broker.snapshot()
        self.broker.close()
        after = self.broker.snapshot()
        OBSERVATIONS.append({'root': str(self.root), 'fixture_only': True, 'scientific_ready': False,
            'before_broker_close': before, 'after_broker_close': after,
            'owner_metrics': None if self.owner is None else dict(self.owner.metrics), 'cas_writes': len(self.operations.writes)})
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class ActualReceiverManifestPurposeTests(unittest.TestCase):
    """Pinned actual metadata, pure contract only; no fixture or Owner is created.

    The explicit external harness supplies input_packet_ref. Neither a directory
    scan nor a mutable producer workspace is an input to this regression.
    """
    input_packet_ref = None

    @staticmethod
    def _pinned_bytes(reference):
        if not isinstance(reference, dict) or set(reference) != {'path', 'bytes', 'sha256'}:
            raise AssertionError('Exact regression FileRef required')
        raw = native_path(Path(reference['path'])).read_bytes()
        if (len(raw), hashlib.sha256(raw).hexdigest()) != (reference['bytes'], reference['sha256']):
            raise AssertionError('Regression original bytes changed')
        return raw

    @classmethod
    def setUpClass(cls):
        if cls.input_packet_ref is None:
            raise unittest.SkipTest('Explicit actual receiver packet not supplied; no external reads')
        packet = document(cls._pinned_bytes(cls.input_packet_ref))
        if packet['schema_version'] != 'mas-actual-receiver-manifest-purpose-regression-inputs/1.0':
            raise AssertionError('Explicit actual receiver regression inputs required')
        docs = {key: cls._pinned_bytes(reference) for key, reference in packet['documents'].items()}
        cls.binding = TransactionBindingV3.from_bytes(docs['binding'])
        cls.index, cls.collection, cls.manifest = (document(docs[key])
            for key in ('index', 'collection', 'manifest'))

    def test_actual_receiver_manifest_preserves_static_purpose_and_literal_documents(self):
        before = tuple(encoded(value) for value in (self.index, self.collection, self.manifest))
        result = validate_transport_documents(self.binding, self.index, self.collection, self.manifest)
        self.assertEqual(result['counts'], {'material_count': 2, 'profile_count': 4, 'use_count': 5})
        self.assertEqual((len(result['files']), len(result['allowed_value_origins'])), (13, 71))
        self.assertEqual(self.manifest['purpose'], 'static_transport_only')
        self.assertFalse(self.binding.fixture_only)
        self.assertEqual(tuple(encoded(value) for value in (self.index, self.collection, self.manifest)), before)

    def test_actual_receiver_manifest_wrong_purpose_is_typed_refusal(self):
        manifest = {**self.manifest, 'purpose': 'scientific_admission'}
        with self.assertRaisesRegex(PipelineRefusal, '^V3_TRANSPORT_MANIFEST_BINDING_CHANGED$'):
            validate_transport_documents(self.binding, self.index, self.collection, manifest)

    def test_actual_receiver_manifest_missing_purpose_is_typed_refusal(self):
        manifest = {key: value for key, value in self.manifest.items() if key != 'purpose'}
        with self.assertRaisesRegex(PipelineRefusal, '^CLOSED_V3_TRANSPORT_MANIFEST_REQUIRED$'):
            validate_transport_documents(self.binding, self.index, self.collection, manifest)

    def test_actual_receiver_manifest_unknown_key_remains_typed_refusal(self):
        manifest = {**self.manifest, 'unexpected_runtime_permission': True}
        with self.assertRaisesRegex(PipelineRefusal, '^CLOSED_V3_TRANSPORT_MANIFEST_REQUIRED$'):
            validate_transport_documents(self.binding, self.index, self.collection, manifest)


class TransactionV3Tests(unittest.TestCase):
    def test_actual_adapter_proof_owner_consumption_preserves_literal_facts(self):
        with SyntheticFixture() as f:
            owner = f.open()
            self.assertEqual(f.operations.writes, [])  # construction is read-only
            with patch.object(adapter.os, 'rename', wraps=adapter.os.rename) as rename:
                result = owner.intake(f.request, raw_command=f.raw_command)
                again = owner.intake(f.request, raw_command=f.raw_command)
            self.assertEqual((result['promotions'], again['promotions'], rename.call_count), (1, 0, 1))
            self.assertEqual(again['status'], 'idempotent_original_collection')
            target = native_path(Path(result['target']))
            self.assertEqual((target/'sources/payload.json').read_bytes(), f.source_ref and
                next(x.source_origin for x in f.selection.origins if x.ref == f.source_ref).read_bytes())
            self.assertTrue(all('use:' not in str(path.relative_to(target)) for path in (target/'sources', target/'reviews')))
            self.assertIsNone(owner.index['entries'][0]['review_coverages'][0]['signature']['signed_at'])
            self.assertEqual(owner.index['source_adoption_state'], 'not_adopted')
            self.assertTrue(owner.index['entries'][0]['gaps'])
            self.assertIsNone(owner.index['entries'][0]['original_main_component_id'])
            self.assertEqual(encoded(owner.index), f.index_raw)
            self.assertGreaterEqual(len(f.validator.proofs), 2)
            proof = f.validator.proofs[0]['proof']
            self.assertEqual(proof['common_base_owner_return_ref'], f.binding.common_base_owner_return_ref.record())
            self.assertEqual(proof['files'], f.manifest['files'])
            self.assertFalse(result['scientific_ready']); self.assertFalse(result['runtime_admission_created'])
            with self.assertRaises(PipelineRefusal):
                CompactIndex.from_bytes(f.index_raw)  # strict domain reader has not been relaxed

    def test_selector_permission_does_not_supply_copy_or_native_permission(self):
        with SyntheticFixture() as f:
            for changed in (replace(f.selection, payload_copy_grants=()),
                            replace(f.selection, origins=tuple(x for x in f.selection.origins if x.namespace != 'review'))):
                with self.assertRaises(PipelineRefusal):
                    f.open(changed)
            self.assertEqual(f.operations.writes, [])

    def test_wrong_native_identity_hash_namespace_and_hardlink_are_refused(self):
        with SyntheticFixture() as f:
            source = next(x for x in f.selection.origins if x.namespace == 'source')
            wrong = replace(source, expected_identity=(*source.expected_identity[:1], source.expected_identity[1] + 1,
                                                       *source.expected_identity[2:]))
            with self.assertRaisesRegex(PipelineRefusal, 'NATIVE_IDENTITY'):
                f.open(replace(f.selection, origins=tuple(wrong if x is source else x for x in f.selection.origins)))
        with SyntheticFixture() as f:
            source = next(x for x in f.selection.origins if x.namespace == 'source')
            raw = source.source_origin.read_bytes()
            with source.source_origin.open('wb') as out:
                out.write(b'!' + raw[1:])
            with self.assertRaises(PipelineRefusal):
                f.open()
        with SyntheticFixture() as f:
            source = next(x for x in f.selection.origins if x.namespace == 'source')
            import os
            os.link(source.source_origin, native_path(f.root/'retained_second_link.json'))
            with self.assertRaisesRegex(PipelineRefusal, 'SINGLE_LINK'):
                f.open()

    def test_explicit_safe_target_map_and_original_entry_ids(self):
        with SyntheticFixture() as f:
            for path in ('members/use:abc/source.json', '../escape.json', 'custody_proof.json'):
                with self.subTest(path=path), self.assertRaises(PipelineRefusal):
                    PayloadCopyGrant('source', f.source_ref, FileRef(path, f.source_ref.bytes, f.source_ref.sha256))
            self.assertTrue(f.binding.permitted_entry_ids[0].startswith('use:'))
            self.assertTrue(all('use:' not in x.target_ref.path for x in f.grants))

    def test_same_id_different_raw_bytes_conflict_without_repromotion(self):
        with SyntheticFixture() as f:
            owner = f.open()
            owner.intake(f.request, raw_command=f.raw_command)
            writes = len(f.operations.writes)
            same_document_different_bytes = f.raw_command.rstrip() + b'  \n'
            with self.assertRaisesRegex(PipelineRefusal, 'ID_CONTENT_CONFLICT'):
                owner.intake(f.request, raw_command=same_document_different_bytes)
            self.assertEqual(len(f.operations.writes), writes)

    def test_lost_checkpoint_read_only_recovery_then_exact_explicit_continuation(self):
        with SyntheticFixture() as f:
            owner = f.open()
            def fail_checkpoint(record):
                if record['state'] == 'copying' and record['completed_count'] == 1:
                    raise OSError('TEST_ONLY lost checkpoint before CAS commit')
            f.operations.before = fail_checkpoint
            with self.assertRaisesRegex(OSError, 'lost checkpoint'):
                owner.intake(f.request, raw_command=f.raw_command)
            writes = len(f.operations.writes)
            recovered = owner.recover(f.request, raw_command=f.raw_command)
            self.assertEqual((recovered['status'], recovered['copy_calls'], recovered['promotions']), ('copying', 0, 0))
            self.assertFalse(recovered['retry_permission_created'])
            self.assertEqual(len(f.operations.writes), writes)
            f.operations.before = None
            # Explicit original command, not a GET/reload or recovery side effect.
            result = owner.intake(f.request, raw_command=f.raw_command)
            self.assertEqual((result['copied_members'], result['retained_completed_members'], result['promotions']), (1, 1, 1))

    def test_partial_file_failure_is_retained_and_cannot_be_silently_replaced(self):
        with SyntheticFixture() as f:
            owner = f.open()
            original = owner.stream_copy
            @contextmanager
            def broken(grant):
                with original(grant) as chunks:
                    def partial():
                        raw = next(chunks)
                        yield raw[:1]
                        raise OSError('TEST_ONLY partial output')
                    yield partial()
            with patch.object(owner, 'stream_copy', broken), self.assertRaisesRegex(OSError, 'partial output'):
                owner.intake(f.request, raw_command=f.raw_command)
            recovery = owner.recover(f.request, raw_command=f.raw_command)
            self.assertEqual((recovery['copy_calls'], recovery['promotions']), (0, 0))
            with self.assertRaises(PipelineRefusal):
                owner.intake(f.request, raw_command=f.raw_command)
            self.assertEqual(f.operations.value['state'], 'copying')
            self.assertTrue(native_path(f.operations.value['stage']).exists())

    def test_visible_unknown_promotion_is_not_false_success_or_retry_permission(self):
        with SyntheticFixture() as f:
            owner = f.open()
            def fail_final(record):
                if record['state'] == 'promoted':
                    raise OSError('TEST_ONLY final CAS not committed')
            f.operations.before = fail_final
            with patch.object(adapter.os, 'rename', wraps=adapter.os.rename) as rename:
                with self.assertRaisesRegex(PipelineRefusal, 'OUTCOME_NOT_RECORDED'):
                    owner.intake(f.request, raw_command=f.raw_command)
                writes = len(f.operations.writes)
                recovery = owner.recover(f.request, raw_command=f.raw_command)
                repeated = owner.intake(f.request, raw_command=f.raw_command)
            self.assertEqual(rename.call_count, 1)
            self.assertEqual(recovery['operation_settlement'], 'promoting')
            self.assertEqual(repeated['status'], 'visible_outcome_unknown')
            self.assertFalse(recovery['retry_permission_created'])
            self.assertEqual((recovery['promotions'], repeated['promotions'], len(f.operations.writes)), (0, 0, writes))

    def test_post_writer_reauthorization_prevents_move(self):
        with SyntheticFixture() as f:
            owner = f.open()
            def revoke(record):
                if record['state'] == 'promoting':
                    f.authority.current = False
            f.operations.after = revoke
            with patch.object(adapter.os, 'rename', wraps=adapter.os.rename) as rename:
                with self.assertRaisesRegex(PipelineRefusal, 'GRANT_REVOKED'):
                    owner.intake(f.request, raw_command=f.raw_command)
            self.assertEqual(rename.call_count, 0)
            self.assertFalse((f.root/f.binding.collection_prefix).exists())

    def test_repeated_recovery_keeps_fd_bound_and_rejects_changed_received_bytes(self):
        with SyntheticFixture() as f:
            owner = f.open()
            result = owner.intake(f.request, raw_command=f.raw_command)
            before = f.broker.snapshot()['used']['file_leases']
            for _ in range(5):
                self.assertEqual(owner.recover(f.request, raw_command=f.raw_command)['promotions'], 0)
                self.assertEqual(f.broker.snapshot()['used']['file_leases'], before)
            path = native_path(Path(result['target'])/f.grants[0].target_ref.path)
            raw = path.read_bytes()
            with path.open('wb') as stream:
                stream.write(b'!' + raw[1:])
            with self.assertRaisesRegex(PipelineRefusal, 'BYTES_CHANGED'):
                owner.recover(f.request, raw_command=f.raw_command)

    def test_missing_actual_qualification_is_unbound_not_fixture_or_v2_fallback(self):
        with SyntheticFixture() as f:
            real_binding = replace(f.binding, fixture_only=False)
            production = replace(f.selection, fixture_only=False, binding=real_binding)
            with self.assertRaisesRegex(PipelineRefusal, 'QUALIFICATION_OR_CURRENT_FIVE_RESPONSIBILITIES_UNAVAILABLE'):
                create_material_grain_intake_owner(selection=production, shared_broker=f.broker,
                    authority_port=f.authority, validator_port=f.validator, original_operations=f.operations)
            with self.assertRaisesRegex(PipelineRefusal, 'NO_V2_DOWNGRADE'):
                IntakeRequestV3.from_bytes(encoded({**f.request.record(), 'schema_version': 'mas-generic-material-intake-command/2.0'}))
            self.assertEqual(f.operations.writes, [])

    def test_five_responsibilities_do_not_require_five_people_and_roundtrip_is_exact(self):
        with SyntheticFixture() as f:
            refs = [FileRef.from_bytes('TEST_ONLY/actor%d.json' % i, str(i).encode()) for i in range(3)]
            roles = tuple(CurrentRoleBinding('role%d' % i, responsibility, refs[i % 3])
                for i, responsibility in enumerate(('custodian', 'transport_acceptor', 'implementation_validator',
                                                   'store_operator', 'authorizer')))
            selected = replace(f.selection, current_role_bindings=roles)
            result = AcceptedGrainIntakeSelection.from_records(selected.record(), binding=f.binding)
            self.assertEqual(result.fingerprint(), selected.fingerprint())
            self.assertEqual(len({x.ref for x in result.current_role_bindings}), 3)
            self.assertEqual(request_identity(result, f.request, f.raw_command)['command_sha256'], hashlib.sha256(f.raw_command).hexdigest())

    def test_unchanged_v2_strict_v3_and_original_cas_source_pins(self):
        root = Path(__file__).resolve().parents[1]
        expected = {'owner.py': (23917, '4481cf1ef4a2e2f1a99f17aa1827bbd700b9910d3d347810fe045fdc92d56202'),
            'adapter.py': (11532, 'a990499078897b733b9e8aa43a1398d8d41e3049ce0c1b04d5d3baf7b359bc80'),
            'contracts_v3.py': (13151, '82424476793b64430a3c7053148a7f1a30ffcdccade97ada3348240e6cc3dbda'),
            'reader_v3.py': (14039, '7a7e528493880ff747cfa60d20c159ac469bca00f8c5699304be051689c27fa3'),
            '../material_pipeline_integration_r1/intake_operations.py': (6666, 'bb9cbbe2541386b58dfcc498f734cf67fc4bbfa6efa6cc2fa9f87168d5bd563e')}
        for relative, pin in expected.items():
            raw = (root/relative).read_bytes()
            self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), pin)


if __name__ == '__main__':
    unittest.main(verbosity=2)
