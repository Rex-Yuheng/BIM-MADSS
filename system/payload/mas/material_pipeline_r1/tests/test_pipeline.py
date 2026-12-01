"""New public behavior at real fixture Owner/Adapter/native IO and shared quota seams."""
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import threading
import time
import unittest

from ..adapter import intake_collection, recover_intake, _identity
from ..contracts import CompactIndex, INDEX_VERSION, PipelineRefusal, encoded
from ..custody import native_path
from ..owner import create_material_owner
from ..resources import ResourceLimits, ResourceUnavailable, SharedResourceBroker
from .fixture_support import build_fixture


class PipelineTests(unittest.TestCase):
    def test_oversize_member_uses_bounded_stream_and_is_not_cached(self):
        with SharedResourceBroker(existing_limits=ResourceLimits(raw_cache_bytes=65536)) as broker:
            f = build_fixture(1, broker, payload_size=131072)
            owner = f['owner']
            try:
                with self.assertRaisesRegex(ResourceUnavailable, 'CACHE_ITEM_REQUIRES_STREAMING'):
                    owner.read_view('E_000000', domain='ENV')
                expected = f['index'].entries[0].payload_refs[0]
                count, checksum = 0, hashlib.sha256()
                with owner.stream_payload('E_000000', expected, chunk_size=4096) as chunks:
                    for raw in chunks:
                        self.assertLessEqual(len(raw), 4096)
                        count += len(raw); checksum.update(raw)
                self.assertEqual((count, checksum.hexdigest()), (expected.bytes, expected.sha256))
                self.assertLessEqual(broker.snapshot()['peaks']['raw_cache_bytes'], 65536)
                self.assertFalse(any(key[1][1].startswith('payload:') for key in broker.cache._entries))
            finally:
                owner.close()

    def test_actual_adapter_proof_common_return_consumed_by_actual_fixture_owner(self):
        with SharedResourceBroker() as broker:
            f = build_fixture(3, broker)
            owner = f['owner']
            try:
                before = owner.metrics['payload_reads']
                page = owner.page(limit=2)
                self.assertEqual(len(page['entries']), 2)
                self.assertEqual(owner.metrics['payload_reads'], before)
                result = intake_collection(owner, f['request'], original_command_bytes=f['command'])
                self.assertEqual(result['promotions'], 1)
                self.assertEqual(owner.metrics['proof_verifications'], 1)
                target = native_path(result['target'])
                proof_raw = (target / 'custody_proof.json').read_bytes()
                proof = json.loads(proof_raw)
                self.assertEqual(proof['common_base_owner_return_ref'], owner.index.common_base_owner_return_ref.record())
                bad = dict(proof); bad.pop('common_base_owner_return_ref')
                (f['root'] / 'preserved_actual_good_proof.json').write_bytes(proof_raw)
                changed = encoded(bad)
                (f['root'] / 'preserved_changed_proof.json').write_bytes(changed)
                (target / 'custody_proof.json').write_bytes(changed)
                with self.assertRaisesRegex(PipelineRefusal, 'ACTUAL_ADAPTER_PROOF_CLOSED_FIELDS_OR_BINDING_CHANGED'):
                    owner.verify_generated_proof(target, changed,
                        operation_identity=_identity(owner, f['request'], f['command']))
                (target / 'custody_proof.json').write_bytes(proof_raw)
                repeated = intake_collection(owner, f['request'], original_command_bytes=f['command'])
                self.assertEqual(repeated['promotions'], 0)
                self.assertFalse(repeated['scientific_ready'])
                recovered = recover_intake(owner, f['request'], original_command_bytes=f['command'])
                self.assertEqual(recovered['operation_settlement'], 'promoted')
                self.assertEqual(recovered['copy_calls'], 0)
            finally:
                owner.close()
            self.assertEqual(broker.snapshot()['used']['file_leases'], 0)

    def test_metadata_only_selected_payload_exact_use_and_independent_gap(self):
        with SharedResourceBroker() as broker:
            f = build_fixture(4, broker)
            owner = f['owner']
            try:
                self.assertEqual(owner.metrics['payload_reads'], 0)
                owner.page(limit=2)
                self.assertEqual(owner.metrics['payload_reads'], 0)
                env = owner.read_view('E_000000', domain='ENV', required_fields=('ENV.factor',))
                self.assertEqual(owner.metrics['payload_reads'], 1)
                source_keys = [key for layer, key in broker.cache._entries if layer == 'source' and key[1].startswith('payload:')]
                self.assertEqual({key[1] for key in source_keys}, {'payload:E_000000'})
                self.assertFalse(env['scientific_ready'])
                with self.assertRaisesRegex(PipelineRefusal, 'REQUIRED_DOMAIN_FIELD_TYPED_UNAVAILABLE'):
                    owner.read_view('E_000000', domain='ECO', required_fields=('ECO.price',))
                self.assertEqual(owner.read_view('E_000000', domain='ENV'), env)
                with self.assertRaisesRegex(PipelineRefusal, 'MATERIAL_PROFILE_USE_NOT_PERMITTED'):
                    owner.read_view('name_or_UUID_is_not_an_exact_use', domain='ENV')
                path = f['paths'][('payload:E_000000', 'static_member.json')]
                stat = path.stat()
                with path.open('r+b') as output:
                    output.seek(0); output.write(b'X')
                os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
                with self.assertRaisesRegex(PipelineRefusal, 'EXACT_ORIGINAL_BYTES_CHANGED'):
                    owner.read_view('E_000000', domain='ENV')
            finally:
                owner.close()

    def test_actual_review_failed_does_not_gain_acceptance_from_index_presence(self):
        with SharedResourceBroker() as broker:
            f = build_fixture(2, broker, review_override='failed')
            try:
                with self.assertRaisesRegex(PipelineRefusal, 'ACTUAL_REVIEW_OUTCOME_IDENTITY_AND_COVERAGE_MISMATCH'):
                    f['owner'].read_view('E_000000', domain='ENV')
                self.assertEqual(f['owner'].metrics['payload_reads'], 0)
                self.assertFalse(f['owner'].read_view('E_000001', domain='ENV')['scientific_ready'])
            finally:
                f['owner'].close()

    def test_original_checkpoint_resume_reuses_written_member_and_same_id_conflict(self):
        with SharedResourceBroker() as broker:
            f = build_fixture(3, broker)
            owner = f['owner']
            try:
                f['operations'].fail_once_at = 3
                with self.assertRaisesRegex(RuntimeError, 'lost original checkpoint'):
                    intake_collection(owner, f['request'], original_command_bytes=f['command'])
                recovered = recover_intake(owner, f['request'], original_command_bytes=f['command'])
                self.assertEqual(recovered['promotions'], 0)
                self.assertFalse(recovered['retry_permission_created'])
                result = intake_collection(owner, f['request'], original_command_bytes=f['command'])
                self.assertEqual(result['promotions'], 1)
                self.assertEqual(result['retained_completed_members'], 2)
                self.assertEqual(result['copied_members'], 1)
                altered = b' ' + f['command']
                with self.assertRaisesRegex(PipelineRefusal, 'ORIGINAL_OPERATION_ID_CONTENT_CONFLICT'):
                    intake_collection(owner, f['request'], original_command_bytes=altered)
            finally:
                owner.close()

    def test_new_version_production_gate_and_cross_mode_schema(self):
        with self.assertRaisesRegex(PipelineRefusal, 'GENERIC_CURRENT_PRODUCTION_OWNER_SELECTION_UNAVAILABLE'):
            create_material_owner(Path.cwd())
        with SharedResourceBroker() as broker:
            f = build_fixture(1, broker)
            try:
                row = f['index'].record(); row['schema_version'] = 'legacy63/1.0'
                with self.assertRaisesRegex(PipelineRefusal, 'EXPLICIT_GENERIC_N_NEW_VERSION_REQUIRED'):
                    CompactIndex.from_bytes(encoded(row))
                row = f['index'].record(); row['mode_id'] = 'component_mode'
                with self.assertRaises(PipelineRefusal):
                    CompactIndex.from_bytes(encoded(row))
                row = f['index'].record(); row['material_count'] = True
                with self.assertRaisesRegex(PipelineRefusal, 'COUNTS_MUST_BE_SEPARATE'):
                    CompactIndex.from_bytes(encoded(row))
            finally:
                f['owner'].close()


class ResourceTests(unittest.TestCase):
    def test_actual_workers_queue_path_a_priority_writer_and_close(self):
        broker = SharedResourceBroker(ResourceLimits(workers=9, queue=9, raw_cache_bytes=128 * 1024 * 1024))
        gate = threading.Event(); started = threading.Barrier(3)
        def blocked():
            started.wait(timeout=5)
            gate.wait(timeout=5)
            return True
        try:
            active = [broker.submit_background(blocked) for _ in range(2)]
            started.wait(timeout=5)
            pending = [broker.submit_background(lambda: True) for _ in range(4)]
            with self.assertRaisesRegex(ResourceUnavailable, 'BACKGROUND_QUEUE_FULL'):
                broker.submit_background(lambda: False)
            broker.set_path_a_active(True)
            with self.assertRaisesRegex(ResourceUnavailable, 'PATH_A_PRIORITY_ACTIVE'):
                broker.submit_background(lambda: False)
            gate.set()
            self.assertTrue(all(f.result(timeout=5) for f in active))
            self.assertTrue(all(not f.done() for f in pending))
            broker.set_path_a_active(False)
            self.assertTrue(all(f.result(timeout=5) for f in pending))
            self.assertEqual(broker.writer_call(threading.get_ident), threading.get_ident())
            self.assertEqual(broker.snapshot()['limits']['workers'], 2)
            self.assertEqual(broker.snapshot()['peaks']['queue'], 4)
            self.assertEqual(broker.snapshot()['peaks']['writers'], 1)
        finally:
            gate.set(); broker.set_path_a_active(False); broker.close()
        self.assertTrue(all(not t.is_alive() for t in broker._threads))

    def test_raw_layers_share_stricter_budget_and_scope_isolation(self):
        with SharedResourceBroker(existing_limits=ResourceLimits(raw_cache_bytes=64, file_leases=2)) as broker:
            broker.cache.put('source', ('scope-A', 'x'), b'a' * 40, byte_size=40)
            broker.cache.put('result', ('scope-A', 'y'), b'b' * 40, byte_size=40)
            self.assertLessEqual(broker.snapshot()['used']['raw_cache_bytes'], 64)
            with broker.cache.borrow('result', ('scope-B', 'y')) as value:
                self.assertIsNone(value)
            with broker.file_lease(), broker.file_lease():
                with self.assertRaisesRegex(ResourceUnavailable, 'FILE_LEASE_LIMIT'):
                    broker.file_lease()


if __name__ == '__main__':
    unittest.main()
