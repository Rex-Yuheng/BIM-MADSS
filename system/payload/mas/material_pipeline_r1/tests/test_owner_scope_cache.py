"""Equal bytes with different original permissions never share cached custody."""
from dataclasses import replace
import os
from pathlib import Path
from unittest import TestCase, main
import uuid

from ..adapter import intake_collection, recover_intake
from ..contracts import FileRef, PipelineRefusal, encoded
from ..custody import NativeOrigin, fingerprint, native_path
from ..owner import create_material_owner_fixture
from ..resources import SharedResourceBroker
from .fixture_support import build_fixture


class ScopedOwnerCacheTests(TestCase):
    def test_restricted_read_owner_has_separate_cache_and_cannot_verify_whole_unselected_collection(self):
        with SharedResourceBroker() as broker:
            f = build_fixture(2, broker)
            whole = f['owner']
            selected = None
            try:
                whole.read_view('E_000000', domain='ENV')
                s = f['selection']
                binding = {'schema_version': 'mas-generic-material-binding/2.0', 'scope_id': s.scope_id,
                    'profile': s.profile, 'mode_id': s.mode_id, 'collection_id': s.collection_id,
                    'collection_prefix': s.collection_prefix, 'compact_index_ref': s.index_ref.record(),
                    'permitted_entry_ids': ['E_000000'], 'allowed_actions': ['read'],
                    'operation_request_id': s.operation_request_id, 'maximum_promotions': 0, 'fixture_only': True}
                raw = encoded(binding)
                target = f['root'] / 'producer' / 'metadata' / ('restricted_binding_' + uuid.uuid4().hex + '.json')
                with target.open('xb') as output:
                    output.write(raw)
                binding_ref = FileRef.from_bytes(target.name, raw)
                scope = replace(s, binding_ref=binding_ref, permitted_entry_ids=('E_000000',),
                    allowed_actions=('read',), maximum_promotions=0,
                    origins=(*s.origins, NativeOrigin('metadata', binding_ref, target, fingerprint(target.stat()))))
                selected = create_material_owner_fixture(f['root'], selection=scope, broker=broker,
                    canonical_repository_root=Path(os.environ['PIPELINE_CANONICAL_REPOSITORY_ROOT']))
                self.assertNotEqual(selected.scope, whole.scope)
                selected.read_view('E_000000', domain='ENV')
                payload_keys = [key for layer, key in broker.cache._entries if layer == 'source' and key[1] == 'payload:E_000000']
                self.assertEqual({key[0] for key in payload_keys}, {whole.scope, selected.scope})
                with self.assertRaisesRegex(PipelineRefusal, 'MATERIAL_PROFILE_USE_NOT_PERMITTED'):
                    selected.read_view('E_000001', domain='ENV')
                self.assertEqual(selected.metrics['payload_reads'], 1)
                with self.assertRaisesRegex(PipelineRefusal, 'ACTION_OUTSIDE_ORIGINAL_OWNER_SCOPE'):
                    intake_collection(selected, f['request'], original_command_bytes=f['command'])
                self.assertEqual(f['operations'].cas_calls, 0)
                foreign = replace(f['request'], request_id='TEST_ONLY_NOT_THE_ORIGINAL_OPERATION')
                with self.assertRaisesRegex(PipelineRefusal, 'EXACT_ORIGINAL_RECOVERY_REQUEST_SCOPE_REQUIRED'):
                    recover_intake(whole, foreign, original_command_bytes=encoded(foreign.record()))
                # This is a permission refusal before reading supplied bytes or
                # a physical target, never a fabricated positive proof.
                with self.assertRaisesRegex(PipelineRefusal, 'WHOLE_COLLECTION_PROOF_OUTSIDE_EXACT_OWNER_PERMITTED_SCOPE'):
                    selected.verify_generated_proof(native_path(f['root']) / scope.collection_prefix,
                        b'{}', operation_identity={'request_id': s.operation_request_id})
                selected.close()
                self.assertFalse(whole.read_view('E_000000', domain='ENV')['scientific_ready'])
            finally:
                if selected is not None:
                    selected.close()
                whole.close()
            self.assertEqual(broker.snapshot()['used'], {'raw_cache_bytes': 0, 'file_leases': 0})


if __name__ == '__main__':
    main()
