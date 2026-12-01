"""Exact pointer and current qualification at the final atomic-move seam."""
from unittest import TestCase, main

from ..adapter import intake_collection
from ..contracts import PipelineRefusal, pointer
from ..custody import native_path
from ..resources import SharedResourceBroker
from .fixture_support import build_fixture


class OperationBoundaryTests(TestCase):
    def test_owner_closed_by_original_writer_callback_cannot_promote(self):
        with SharedResourceBroker() as broker:
            f = build_fixture(1, broker)
            owner = f['owner']
            original = f['operations']
            class ClosingOriginalPort:
                def read(self, request_id):
                    return original.read(request_id)
                def compare_and_set(self, request_id, previous_hash, record):
                    original.compare_and_set(request_id, previous_hash, record)
                    if record['state'] == 'promoting':
                        owner.close()
            owner.original_operations = ClosingOriginalPort()
            try:
                with self.assertRaisesRegex(PipelineRefusal, 'GENERIC_ORIGINAL_OWNER_CLOSED'):
                    intake_collection(owner, f['request'], original_command_bytes=f['command'])
                self.assertFalse((native_path(f['root']) / owner.selection.collection_prefix).exists())
                self.assertEqual(original.read(f['request'].request_id)['state'], 'promoting')
                stages = list((native_path(f['root']) / owner.selection.collection_prefix).parent.glob('.stage-*'))
                self.assertEqual(len(stages), 1)
                self.assertTrue((stages[0] / 'custody_proof.json').is_file())
            finally:
                owner.close()

    def test_negative_or_noncanonical_array_pointer_never_selects_a_different_field(self):
        value = {'declared': ['first', 'last']}
        self.assertEqual(pointer(value, '/declared/1'), 'last')
        for supplied in ('/declared/-1', '/declared/+1', '/declared/01', '/declared/ 1'):
            with self.subTest(supplied=supplied):
                with self.assertRaisesRegex(PipelineRefusal, 'EXACT_OWNER_FIELD_UNAVAILABLE'):
                    pointer(value, supplied)


if __name__ == '__main__':
    main()
