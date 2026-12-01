"""New Adapter/Owner uses actual original-Store port mechanics on one synthetic connection.

This test constructs no production Store or qualified authority. The supplied
_fixture journal borrows the explicit existing synthetic Owner's two tables.
"""
import hashlib
from unittest import TestCase, main

from material_pipeline_integration_r1.intake_operations import OriginalStoreMaterialIntakeOperations
from material_pipeline_integration_r1.journal import OriginalStoreOptimizationJournal
from material_pipeline_integration_r1.test_journal import FixtureAuthority, FixtureEntry
from ..adapter import _identity, intake_collection, recover_intake
from ..resources import SharedResourceBroker
from .fixture_support import build_fixture


class OriginalStoreCompositionTests(TestCase):
    def test_actual_adapter_owner_and_original_port_share_one_connection_without_nested_writer(self):
        entry = FixtureEntry()
        authority = FixtureAuthority(entry)
        journal = OriginalStoreOptimizationJournal._fixture(existing_original_entry=entry,
            authority=authority, capability=authority.capability)
        port = OriginalStoreMaterialIntakeOperations(journal=journal)
        def operations_factory(request, raw):
            identity = {'request_id': request.request_id, 'command_bytes': len(raw),
                'command_sha256': hashlib.sha256(raw).hexdigest(), **request.record()}
            authority.policy['accepted_material_intakes'] = [{'owner_scope': entry.project['scope'], 'identity': identity}]
            return port
        try:
            with SharedResourceBroker() as broker:
                f = build_fixture(3, broker, operations_factory=operations_factory)
                owner = f['owner']
                try:
                    self.assertIs(owner.original_operations, port)
                    self.assertEqual(authority.policy['accepted_material_intakes'][0]['identity'],
                        _identity(owner, f['request'], f['command']))
                    self.assertIs(port.journal.db, entry.db)
                    self.assertIs(entry.owner.db, entry.db)
                    result = intake_collection(owner, f['request'], original_command_bytes=f['command'])
                    self.assertEqual((result['promotions'], result['copied_members']), (1, 3))
                    self.assertEqual(owner.metrics['proof_verifications'], 1)
                    self.assertEqual(port.read(f['request'].request_id)['state'], 'promoted')
                    tables = entry.db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
                    self.assertEqual(tables, [('operations',), ('records',)])
                    counts = tuple(entry.db.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0]
                        for table in ('records', 'operations'))
                    self.assertEqual(counts, (7, 7))
                    self.assertEqual(broker.snapshot()['counts']['writer_calls'], 1)
                    outcome = recover_intake(owner, f['request'], original_command_bytes=f['command'])
                    self.assertEqual((outcome['copy_calls'], outcome['promotions'], outcome['operation_settlement']),
                        (0, 0, 'promoted'))
                    self.assertEqual(counts, tuple(entry.db.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0]
                        for table in ('records', 'operations')))
                    self.assertEqual(broker.snapshot()['counts']['writer_calls'], 1)
                finally:
                    owner.close()
                self.assertEqual(broker.snapshot()['used'], {'raw_cache_bytes': 0, 'file_leases': 0})
        finally:
            entry.db.close()


if __name__ == '__main__':
    main()
