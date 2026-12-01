"""Shared original descriptor replay is serialized across exact-scope readers."""
import os
from pathlib import Path
import threading
from unittest import TestCase, main
from unittest.mock import patch

from ..custody import native_path
from ..owner import create_material_owner_fixture
from ..resources import SharedResourceBroker
from .fixture_support import build_fixture


class SharedNativeReplayTests(TestCase):
    def test_two_exact_scope_owners_share_one_descriptor_without_seek_overlap(self):
        with SharedResourceBroker() as broker:
            f = build_fixture(1, broker)
            first = f['owner']
            second = create_material_owner_fixture(f['root'], selection=f['selection'], broker=broker,
                canonical_repository_root=Path(os.environ['PIPELINE_CANONICAL_REPOSITORY_ROOT']))
            release = threading.Event()
            try:
                expected = first.read_view('E_000000', domain='ENV')
                selected = [value for (layer, key), value in broker.cache._entries.items()
                    if layer == 'source' and key[1] == 'payload:E_000000']
                self.assertEqual(len(selected), 1)
                fd = selected[0].value.lease.fd
                first_read, overlapping_read = threading.Event(), threading.Event()
                current = os.read
                first_thread = []
                def delayed_read(actual_fd, count):
                    if actual_fd == fd:
                        if not first_thread:
                            first_thread.append(threading.get_ident())
                            first_read.set()
                            if not release.wait(timeout=5):
                                raise RuntimeError('TEST_ONLY first replay release timeout')
                        elif threading.get_ident() != first_thread[0] and not release.is_set():
                            overlapping_read.set()
                    return current(actual_fd, count)
                with patch('material_pipeline_r1.custody.os.read', delayed_read):
                    one = broker.submit_background(first.read_view, 'E_000000', domain='ENV')
                    self.assertTrue(first_read.wait(timeout=5))
                    two = broker.submit_background(second.read_view, 'E_000000', domain='ENV')
                    overlapped = overlapping_read.wait(timeout=0.15)
                    release.set()
                    results, failures = [], []
                    for future in (one, two):
                        try:
                            results.append(future.result(timeout=5))
                        except Exception as error:
                            failures.append(str(error))
                self.assertFalse(overlapped, 'same retained FD was sought/read concurrently: ' + repr(failures))
                self.assertEqual(failures, [])
                self.assertEqual(results, [expected, expected])
                self.assertLessEqual(broker.snapshot()['peaks']['workers'], 2)
            finally:
                release.set()
                second.close()
                first.close()
            self.assertEqual(broker.snapshot()['used']['file_leases'], 0)


if __name__ == '__main__':
    main()
