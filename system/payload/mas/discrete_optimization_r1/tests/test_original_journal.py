"""Combine actual Source driver with the original-journal _fixture constructor.

The already-open synthetic Entry has the original two table shapes. No real
Store, current Owner, HTTP, release, qualification or scientific calculation is
used. Wrapper reconstruction reuses that same fixture connection.
"""
import threading
import unittest
from mas.discrete_optimization_r1.contracts import Budget, OptimizationInputBundle, OptimizationError
from mas.discrete_optimization_r1.engine import OptimizationDriver
from mas.material_pipeline_r1.resources import SharedResourceBroker, ResourceLimits
from mas.material_pipeline_integration_r1.journal import OriginalStoreOptimizationJournal, IntegrationRefusal
from mas.material_pipeline_integration_r1.test_journal import FixtureEntry, FixtureAuthority
from .test_contracts import bundle_value
from .test_engine import AssessmentOwnerFixture, drive_until


class OriginalJournalCombinationTests(unittest.TestCase):
    def setUp(self):
        self.entry = FixtureEntry()
        self.authority = FixtureAuthority(self.entry)
        self.bundle = OptimizationInputBundle(bundle_value())
        self.authority.policy['accepted_optimization_inputs'][0]['input_sha256'] = self.bundle.sha256
        self.broker = SharedResourceBroker(ResourceLimits(workers=1, queue=2))
        self.owner = AssessmentOwnerFixture()
        self.journal = self.borrow()
        self.driver = OptimizationDriver._fixture(broker=self.broker, assessment_owner=self.owner, journal=self.journal)

    def tearDown(self):
        self.broker.close()
        self.entry.owner.db.close()

    def borrow(self):
        return OriginalStoreOptimizationJournal._fixture(existing_original_entry=self.entry,
            authority=self.authority, capability=self.authority.capability)

    def test_real_journal_ABI_duplicate_current_read_cancel_reconstruction_no_new_tables(self):
        tables = self.entry.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        budget = Budget(population=16, generations=3, distinct_evaluations=5, proposal_attempts=64)
        run = self.driver.start_fixture(request_id='one-explicit-fixture-post', bundle=self.bundle, budget=budget)['run_id']
        first = drive_until(self.driver, run, lambda row: row['generations_completed'] == 1)
        duplicate = self.driver.start_fixture(request_id='one-explicit-fixture-post', bundle=self.bundle, budget=budget)
        self.assertEqual(duplicate, first)  # The journal's creation response is historical; read is current.
        before_rows = self.entry.db.execute('SELECT COUNT(*) FROM records').fetchone()
        for _ in range(3):
            self.assertEqual(self.driver.read(run), first)
        self.assertEqual(before_rows, self.entry.db.execute('SELECT COUNT(*) FROM records').fetchone())
        cancelled = self.driver.cancel_fixture(run, request_id='explicit-cancel-original-run')
        self.assertEqual(cancelled['checkpoint']['status'], 'cancelled')
        borrowed = self.borrow()
        self.assertIs(borrowed.db, self.journal.db)
        recovered = OptimizationDriver._fixture(broker=self.broker, assessment_owner=self.owner, journal=borrowed)
        self.assertEqual(recovered.read(run), cancelled)
        self.assertEqual(recovered.tick_fixture(run), cancelled)
        self.assertEqual(self.entry.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(), tables)
        self.assertEqual(len(self.owner.calls), 2)
        with self.assertRaisesRegex(OptimizationError, 'CANCELLED_OPTIMIZATION_CANNOT_RESUME'):
            recovered.resume_fixture(run, request_id='cancelled-is-not-resumable')

    def test_original_journal_replays_seed_after_explicit_pause_without_reassessment(self):
        budget = Budget(population=16, generations=2, distinct_evaluations=5, proposal_attempts=64)
        run = self.driver.start_fixture(request_id='pause-replay-original-fixture', bundle=self.bundle, budget=budget)['run_id']
        first = drive_until(self.driver, run, lambda row: row['generations_completed'] == 1)
        self.driver.pause_fixture(run, request_id='explicit-pause')
        calls = list(self.owner.calls)
        recovered = OptimizationDriver._fixture(broker=self.broker, assessment_owner=self.owner, journal=self.borrow())
        recovered.resume_fixture(run, request_id='explicit-resume')
        last = drive_until(recovered, run, lambda row: row['status'] in ('budget_exhausted','proposal_space_exhausted'))
        self.assertEqual(calls, self.owner.calls)
        self.assertEqual(last['checkpoint']['distinct_evaluations'], first['checkpoint']['distinct_evaluations'])
        self.assertGreaterEqual(last['checkpoint']['proposal_attempts'], first['checkpoint']['proposal_attempts'])

    def test_unbound_input_and_wrong_writer_thread_refuse_before_new_records(self):
        before = self.entry.db.execute('SELECT COUNT(*) FROM records').fetchone()
        source = bundle_value(); source['background_input_ref']['sha256'] = '0'*64
        with self.assertRaisesRegex(IntegrationRefusal, 'FROZEN_OPTIMIZATION_INPUT_UNBOUND'):
            self.driver.start_fixture(request_id='unbound', bundle=OptimizationInputBundle(source))
        errors = []
        def wrong_thread():
            try:
                self.driver.start_fixture(request_id='wrong-thread', bundle=self.bundle)
            except OptimizationError as error:
                errors.append(error.code)
        thread = threading.Thread(target=wrong_thread); thread.start(); thread.join()
        self.assertEqual(errors, ['ORIGINAL_OPTIMIZATION_CALLER_THREAD_REQUIRED'])
        self.assertEqual(before, self.entry.db.execute('SELECT COUNT(*) FROM records').fetchone())
        self.assertEqual(self.owner.calls, [])


if __name__ == '__main__':
    unittest.main()
