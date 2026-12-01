"""Retained synthetic journal and Owner fixtures; never a production Store."""
from __future__ import annotations
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest

from mas.discrete_optimization_r1.contracts import Budget, OptimizationInputBundle, OptimizationError, canonical, digest
from mas.discrete_optimization_r1.engine import OptimizationDriver
from mas.material_pipeline_r1.resources import ResourceLimits, SharedResourceBroker
from .test_contracts import bundle_value, assessment


class JournalFixture:
    fixture_only = True

    def __init__(self):
        root = Path(os.environ['OPTIMIZATION_FIXTURE_ROOT'])
        root.mkdir(parents=True, exist_ok=True)
        self.root = Path(tempfile.mkdtemp(prefix='journal-fixture-', dir=root))
        self.records, self.requests, self.writer_threads = {}, {}, []

    def _write(self, envelope):
        self.writer_threads.append(threading.get_ident())
        path = self.root / (envelope['run_id'] + '-r' + str(envelope['revision']) + '.json')
        with path.open('xb') as stream:
            stream.write(canonical(envelope))
        self.records[envelope['run_id']] = json.loads(path.read_bytes())

    def create_once(self, request_id, input_sha256, checkpoint):
        if request_id in self.requests:
            row = self.read(self.requests[request_id])
            if row['checkpoint']['input_sha256'] != input_sha256:
                raise OptimizationError('OPTIMIZATION_REQUEST_ID_CONFLICT')
            return dict(row, created=False)
        run_id = 'fixture-' + digest(request_id)[:16]
        row = {'run_id': run_id, 'revision': 0, 'checkpoint': checkpoint}
        self._write(row)
        self.requests[request_id] = run_id
        return dict(self.read(run_id), created=True)

    def read(self, run_id):
        return json.loads(canonical(self.records[run_id]))

    def append(self, run_id, expected_revision, checkpoint, event):
        if self.records[run_id]['revision'] != expected_revision:
            raise OptimizationError('ORIGINAL_JOURNAL_REVISION_CONFLICT')
        row = {'run_id': run_id, 'revision': expected_revision + 1, 'checkpoint': checkpoint, 'event': event}
        self._write(row)
        return self.read(run_id)


class AssessmentOwnerFixture:
    fixture_only = True

    def __init__(self, policy=None, gate=None):
        self.policy, self.gate = policy, gate
        self.calls, self.completed = [], {}

    def evaluate_batch(self, *, batch_id, input_bundle, candidates):
        if batch_id in self.completed:
            return self.completed[batch_id]
        self.calls.extend(row['candidate_key'] for row in candidates)
        if self.gate is not None:
            if not self.gate.wait(5):
                raise AssertionError('fixture gate timed out')
        rows = [self.policy(input_bundle, row) if self.policy else assessment(input_bundle, row)
                for row in candidates]
        self.completed[batch_id] = rows
        return rows

    def read_completed(self, *, batch_id, input_bundle, candidates):
        if batch_id not in self.completed:
            return {'status': 'unknown'}
        return {'status': 'completed', 'assessments': self.completed[batch_id]}


class ScriptedBackendFixture:
    def __init__(self, *, bundle, budget):
        self.bundle, self.budget, self.attempts, self.tells = bundle, budget, 0, []
        self.index = 0

    def ask(self):
        choices = list(self.bundle.choices.items())
        options = choices[0][1]
        # Every cycle deliberately proposes a duplicate, counted before driver dedup.
        count = min(3, max(0, self.budget.proposal_attempts - self.attempts))
        rows = [{choices[0][0]: options[(self.index + i // 2) % len(options)]} for i in range(count)]
        self.attempts += count
        self.index += 1
        return rows

    def tell(self, accepted):
        self.tells.append(json.loads(canonical(accepted)))

    def replay_cycle(self, cycle):
        if self.ask() != cycle['asked_genomes'] or self.attempts != cycle['attempts_after_ask']:
            raise OptimizationError('OPTIMIZATION_PROPOSAL_REPLAY_MISMATCH')
        if cycle['told']:
            self.tell([(row['genome'], row['objectives']) for row in cycle['told']])

    def counters(self):
        return {'proposal_attempts': self.attempts, 'pymoo_F_assignments': sum(map(len, self.tells)),
                'pymoo_generation': len(self.tells) + 1}


def drive_until(driver, run_id, predicate, timeout=5):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        result = driver.tick_fixture(run_id)
        if predicate(result['checkpoint']):
            return result
        time.sleep(.005)
    raise AssertionError('fixture did not settle at the expected boundary')


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.broker = SharedResourceBroker(ResourceLimits(workers=1, queue=2))
        self.journal, self.owner = JournalFixture(), AssessmentOwnerFixture()
        self.bundle = OptimizationInputBundle(bundle_value())
        self.driver = OptimizationDriver._fixture(broker=self.broker, assessment_owner=self.owner,
            journal=self.journal, backend_factory=ScriptedBackendFixture)
        self.budget = Budget(population=2, generations=2, distinct_evaluations=10, proposal_attempts=20)

    def tearDown(self):
        self.broker.close()

    def start(self, request='explicit-fixture-post'):
        return self.driver.start_fixture(request_id=request, bundle=self.bundle, budget=self.budget)['run_id']

    def test_formal_disabled_and_read_only_views_do_not_ask_or_call_owner(self):
        disabled = OptimizationDriver(broker=self.broker, assessment_owner=self.owner, journal=self.journal)
        with self.assertRaisesRegex(OptimizationError, 'FORMAL_SEARCH_RUNTIME_DISABLED'):
            disabled.start(request_id='formal-post', bundle=self.bundle, budget=self.budget)
        self.assertEqual(self.journal.records, {})
        run = self.start()
        before = self.journal.read(run)
        for _ in range(3):
            self.assertEqual(self.driver.read(run), before)
        self.assertEqual(self.owner.calls, [])
        self.assertEqual(self.broker.snapshot()['counts']['submitted'], 0)

    def test_request_dedup_unique_evaluation_and_same_F_different_identity_survive(self):
        run = self.start()
        self.assertEqual(run, self.start())
        result = drive_until(self.driver, run, lambda state: state['status'] == 'budget_exhausted')['checkpoint']
        self.assertEqual(len(self.journal.requests), 1)
        self.assertEqual(len(self.owner.calls), 2)
        self.assertEqual(len(set(self.owner.calls)), 2)
        self.assertEqual(result['distinct_evaluations'], 2)
        self.assertEqual(result['proposal_attempts'], 6)
        self.assertEqual(len(result['frontier_candidate_keys']), 2)
        self.assertTrue(all(thread == threading.get_ident() for thread in self.journal.writer_threads))

    def test_missing_LCC_or_constraint_fail_never_tell(self):
        def rejected(bundle, candidate):
            row = assessment(bundle, candidate)
            row['ECO_qualification'], row['component_scoped_lcc_50y_eur'], row['economic_result_ref'] = 'unavailable', None, None
            row['constraint_status'] = 'failed'
            return row
        self.owner.policy = rejected
        run = self.start()
        result = drive_until(self.driver, run, lambda state: state['status'] == 'budget_exhausted')['checkpoint']
        self.assertEqual(result['backend_counters']['pymoo_F_assignments'], 0)
        self.assertEqual(result['frontier_candidate_keys'], [])
        self.assertTrue(all(row['objectives'] is None for row in result['archive'].values()))
        self.assertTrue(all(row['owner_assessment']['environmental_result_ref'] for row in result['archive'].values()))

    def test_path_A_yields_before_ask_then_explicit_tick_continues_original_run(self):
        run = self.start()
        self.broker.set_path_a_active(True)
        paused = self.driver.tick_fixture(run)['checkpoint']
        self.assertEqual(paused['status'], 'paused_path_a')
        self.assertEqual(paused['proposal_attempts'], 0)
        self.assertEqual(self.owner.calls, [])
        self.broker.set_path_a_active(False)
        state = drive_until(self.driver, run, lambda state: state['status'] == 'budget_exhausted')['checkpoint']
        self.assertEqual(state['generations_completed'], 2)

    def test_pause_cancel_request_and_settlement_persist_without_new_tell_or_resume(self):
        gate = threading.Event()
        self.owner.gate = gate
        run = self.start()
        self.driver.tick_fixture(run)
        while not self.owner.calls:
            time.sleep(.005)
        pause = self.driver.pause_fixture(run, request_id='pause')['checkpoint']
        self.assertEqual(pause['status'], 'pause_requested')
        cancel = self.driver.cancel_fixture(run, request_id='cancel')['checkpoint']
        self.assertEqual(cancel['status'], 'cancel_requested')
        gate.set()
        state = drive_until(self.driver, run, lambda state: state['status'] == 'cancelled')['checkpoint']
        self.assertEqual(state['backend_counters']['pymoo_F_assignments'], 0)
        self.assertEqual(state['generations_completed'], 0)
        self.assertEqual(len(state['archive']), 2)
        with self.assertRaisesRegex(OptimizationError, 'CANCELLED_OPTIMIZATION_CANNOT_RESUME'):
            self.driver.resume_fixture(run, request_id='no-restart')

    def test_seed_journal_replay_and_pending_unknown_never_recalculate(self):
        run = self.start()
        drive_until(self.driver, run, lambda state: state['generations_completed'] == 1)
        self.driver.pause_fixture(run, request_id='pause-for-reconnect')
        calls = list(self.owner.calls)
        recovered = OptimizationDriver._fixture(broker=self.broker, assessment_owner=self.owner,
            journal=self.journal, backend_factory=ScriptedBackendFixture)
        recovered.read(run)
        self.assertEqual(self.owner.calls, calls)
        recovered.resume_fixture(run, request_id='explicit-original-run-resume')
        state = drive_until(recovered, run, lambda state: state['status'] == 'budget_exhausted')['checkpoint']
        self.assertEqual(self.owner.calls, calls)
        self.assertEqual(state['proposal_attempts'], 6)
        self.assertEqual(state['distinct_evaluations'], 2)

    def test_cancel_or_pause_before_dispatch_never_submits_a_new_Owner_call(self):
        # A queue refusal leaves a durable proposal but no submitted Future.
        original_submit = self.broker.submit_background
        from mas.material_pipeline_r1.resources import ResourceUnavailable
        def busy(*args, **kwargs):
            raise ResourceUnavailable('BACKGROUND_QUEUE_FULL')
        self.broker.submit_background = busy
        run = self.start('cancel-before-dispatch')
        self.assertEqual(self.driver.tick_fixture(run)['checkpoint']['status'], 'paused_resource')
        self.driver.cancel_fixture(run, request_id='cancel')
        self.broker.submit_background = original_submit
        state = self.driver.tick_fixture(run)['checkpoint']
        self.assertEqual(state['status'], 'cancelled')
        self.assertEqual(self.owner.calls, [])
        self.assertEqual(state['distinct_evaluations'], 0)
        self.broker.submit_background = busy
        run = self.start('pause-before-dispatch')
        self.driver.tick_fixture(run)
        self.driver.pause_fixture(run, request_id='pause')
        self.broker.submit_background = original_submit
        self.assertEqual(self.driver.tick_fixture(run)['checkpoint']['status'], 'paused_user')
        self.assertEqual(self.owner.calls, [])
        self.driver.resume_fixture(run, request_id='explicit-resume')
        state = drive_until(self.driver, run, lambda row: row['status'] == 'budget_exhausted')['checkpoint']
        self.assertEqual(len(self.owner.calls), 2)

    def test_unknown_pending_Future_recovery_uses_original_Owner_readback_only(self):
        gate = threading.Event(); self.owner.gate = gate
        run = self.start('pending-reconnect')
        self.driver.tick_fixture(run)
        while not self.owner.calls:
            time.sleep(.005)
        resumed = OptimizationDriver._fixture(broker=self.broker, assessment_owner=self.owner,
            journal=self.journal, backend_factory=ScriptedBackendFixture)
        before = list(self.owner.calls)
        state = resumed.tick_fixture(run)['checkpoint']
        self.assertEqual(state['status'], 'paused_owner_disposition')
        self.assertEqual(resumed.recover_pending_fixture(run)['checkpoint']['status'], 'paused_owner_disposition')
        self.assertEqual(before, self.owner.calls)
        gate.set()
        self.driver._futures[run].result(timeout=5)
        state = resumed.recover_pending_fixture(run)['checkpoint']
        self.assertEqual(state['generations_completed'], 1)
        self.assertEqual(state['distinct_evaluations'], 2)
        self.assertEqual(before, self.owner.calls)

    def test_dispatch_CAS_failure_counts_completed_original_batch_once_on_recovery(self):
        original_append = self.journal.append
        def fail_dispatched(run_id, revision, checkpoint, event):
            if event['event_type'] == 'optimization_owner_batch_dispatched':
                raise OptimizationError('ORIGINAL_JOURNAL_REVISION_CONFLICT')
            return original_append(run_id, revision, checkpoint, event)
        self.journal.append = fail_dispatched
        run = self.start('CAS-after-submit')
        with self.assertRaisesRegex(OptimizationError, 'ORIGINAL_JOURNAL_REVISION_CONFLICT'):
            self.driver.tick_fixture(run)
        self.driver._futures[run].result(timeout=5)
        self.journal.append = original_append
        state = self.driver.tick_fixture(run)['checkpoint']
        self.assertEqual(state['distinct_evaluations'], 2)
        self.assertEqual(state['generations_completed'], 1)
        self.assertEqual(len(self.owner.calls), 2)

    def test_explicit_budget_extension_preserves_original_cumulative_attempts(self):
        self.budget = Budget(population=2, generations=1, distinct_evaluations=2, proposal_attempts=3)
        run = self.start('extend-original-budget')
        old = drive_until(self.driver, run, lambda row: row['status'] == 'budget_exhausted')['checkpoint']
        extended = self.driver.extend_budget_fixture(run, request_id='extend', generations=3,
            distinct_evaluations=4, proposal_attempts=9)['checkpoint']
        self.assertEqual(extended['proposal_attempts'], old['proposal_attempts'])
        self.assertEqual(extended['distinct_evaluations'], old['distinct_evaluations'])
        self.driver.resume_fixture(run, request_id='resume-extended')
        state = drive_until(self.driver, run, lambda row: row['status'] == 'budget_exhausted')['checkpoint']
        self.assertEqual(state['proposal_attempts'], 9)
        self.assertEqual(state['distinct_evaluations'], 2)
        self.assertEqual(len(self.owner.calls), 2)
        resumed = OptimizationDriver._fixture(broker=self.broker, assessment_owner=self.owner,
            journal=self.journal, backend_factory=ScriptedBackendFixture)
        self.assertEqual(resumed._backend(resumed.read(run)).attempts, 9)

    def test_same_request_conflicting_input_or_budget_is_refused_without_another_task(self):
        self.start('same-request')
        changed = bundle_value(); changed['background_input_ref']['sha256'] = '0'*64
        for bundle, budget in ((OptimizationInputBundle(changed), self.budget),
                (self.bundle, Budget(population=2, generations=4))):
            with self.assertRaises(OptimizationError):
                self.driver.start_fixture(request_id='same-request', bundle=bundle, budget=budget)
        self.assertEqual(len(self.journal.requests), 1)
        self.assertEqual(self.owner.calls, [])

    def test_reconnect_keeps_cancel_intent_while_original_Future_is_unknown(self):
        gate = threading.Event(); self.owner.gate = gate
        run = self.start('cancel-across-reconnect')
        self.driver.tick_fixture(run)
        while not self.owner.calls:
            time.sleep(.005)
        self.driver.cancel_fixture(run, request_id='cancel-original-intent')
        resumed = OptimizationDriver._fixture(broker=self.broker, assessment_owner=self.owner,
            journal=self.journal, backend_factory=ScriptedBackendFixture)
        try:
            self.assertEqual(resumed.tick_fixture(run)['checkpoint']['status'], 'cancel_requested')
            self.assertEqual(resumed.recover_pending_fixture(run)['checkpoint']['status'], 'cancel_requested')
        finally:
            gate.set()
        self.driver._futures[run].result(timeout=5)
        state = resumed.recover_pending_fixture(run)['checkpoint']
        self.assertEqual(state['status'], 'cancelled')
        self.assertEqual(state['generations_completed'], 0)
        self.assertEqual(len(self.owner.calls), 2)

    def test_reconnect_after_submit_CAS_failure_never_assumes_not_submitted_means_safe_retry(self):
        original_append = self.journal.append
        gate = threading.Event(); self.owner.gate = gate
        def fail_dispatched(run_id, revision, checkpoint, event):
            if event['event_type'] == 'optimization_owner_batch_dispatched':
                raise OptimizationError('ORIGINAL_JOURNAL_REVISION_CONFLICT')
            return original_append(run_id, revision, checkpoint, event)
        self.journal.append = fail_dispatched
        run = self.start('ambiguous-submit-boundary')
        with self.assertRaises(OptimizationError):
            self.driver.tick_fixture(run)
        while not self.owner.calls:
            time.sleep(.005)
        self.journal.append = original_append
        resumed = OptimizationDriver._fixture(broker=self.broker, assessment_owner=self.owner,
            journal=self.journal, backend_factory=ScriptedBackendFixture)
        try:
            state = resumed.tick_fixture(run)['checkpoint']
            self.assertEqual(state['status'], 'paused_owner_disposition')
            self.assertEqual(len(self.owner.calls), 2)
            self.assertEqual(self.broker.snapshot()['counts']['submitted'], 1)
        finally:
            gate.set()
        self.driver._futures[run].result(timeout=5)
        state = resumed.recover_pending_fixture(run)['checkpoint']
        self.assertEqual(state['distinct_evaluations'], 2)
        self.assertEqual(state['generations_completed'], 1)
        self.assertEqual(len(self.owner.calls), 2)


if __name__ == '__main__':
    unittest.main()
