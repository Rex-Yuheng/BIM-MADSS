"""Resume request replay only: synthetic ports, no solver or production Store."""
from __future__ import annotations

import unittest

from discrete_optimization_r1.contracts import (
    INPUT_SCHEMA, OptimizationError, OptimizationInputBundle, canonical, digest,
)
from discrete_optimization_r1.engine import OptimizationDriver, detached
from material_pipeline_r1.resources import ResourceLimits, SharedResourceBroker


def fixture_bundle():
    def ref(name):
        return {"path": "fixture/" + name, "sha256": digest(name)}
    packet = {name: ref(name) for name in (
        "release_ref", "physical_spec_ref", "thickness_choice_ref", "env_profile_ref",
        "eco_profile_ref", "use_relation_ref", "quantity_model_ref",
    )}
    packet["material_identity"] = {"authority_namespace_id": "fixture",
        "permanent_object_id": "fixture-only", "option_version": "fixture-v1"}
    return OptimizationInputBundle({"schema_version": INPUT_SCHEMA, "fixture_only": True,
        "mode_id": "material_mode", "component_instance_id": "fixture-component",
        "frozen_bim_ref": ref("bim"), "assessment_context_ref": ref("context"),
        "dependency_graph_ref": ref("dependencies"), "background_input_ref": ref("background"),
        "complete_required_background": True, "background_affected_by_variable_slots": True,
        "variable_slots": [{"slot_instance_id": "fixture-slot", "legal_options": [
            {"option_id": "fixture-option", "packet": packet, "packet_sha256": digest(packet)}]}],
        "fixed_slots": [], "baseline_genome": {"fixture-slot": "fixture-option"}})


class MemoryJournalFixture:
    """Injected journal protocol only; no connection, file or original Store."""
    fixture_only = True

    def __init__(self):
        self.rows, self.requests, self.events = {}, {}, []
        self.lose_next_append_response = False

    def create_once(self, request_id, input_sha256, checkpoint):
        if request_id not in self.requests:
            run_id = "fixture-run-" + digest(request_id)
            self.requests[request_id] = run_id
            self.rows[run_id] = {"run_id": run_id, "revision": 0,
                                 "checkpoint": detached(checkpoint)}
        return self.read(self.requests[request_id])

    def read(self, run_id):
        return detached(self.rows[run_id])

    def append(self, run_id, expected_revision, checkpoint, event):
        if self.rows[run_id]["revision"] != expected_revision:
            raise OptimizationError("ORIGINAL_JOURNAL_REVISION_CONFLICT")
        self.rows[run_id] = {"run_id": run_id, "revision": expected_revision + 1,
                             "checkpoint": detached(checkpoint)}
        self.events.append(detached(event))
        if self.lose_next_append_response:
            self.lose_next_append_response = False
            raise OSError("EXPLICIT_FIXTURE_COMMIT_RESPONSE_UNKNOWN")
        return self.read(run_id)


class NeverAssessmentOwnerFixture:
    fixture_only = True

    def evaluate_batch(self, **kwargs):
        raise AssertionError("Resume replay must not evaluate a candidate")

    def read_completed(self, **kwargs):
        raise AssertionError("No pending assessment exists in this control fixture")


def never_backend(**kwargs):
    raise AssertionError("Resume replay must not construct an Ask/Tell backend")


class ResumeRequestReplayTests(unittest.TestCase):
    def setUp(self):
        self.broker = SharedResourceBroker(ResourceLimits(workers=1, queue=1))
        self.journal, self.owner = MemoryJournalFixture(), NeverAssessmentOwnerFixture()
        self.driver = self.new_driver()
        self.run_id = self.driver.start_fixture(
            request_id=self.id(), bundle=fixture_bundle())["run_id"]

    def tearDown(self):
        self.broker.close()

    def new_driver(self):
        return OptimizationDriver._fixture(broker=self.broker, assessment_owner=self.owner,
            journal=self.journal, backend_factory=never_backend)

    def accepted_resume(self):
        self.driver.pause_fixture(self.run_id, request_id="pause-initial")
        return self.driver.resume_fixture(self.run_id, request_id="resume-original")

    def assert_read_only_replay(self, expected, driver=None):
        before_events = len(self.journal.events)
        before_bytes = canonical(self.journal.rows)
        actual = (driver or self.driver).resume_fixture(
            self.run_id, request_id="resume-original")
        self.assertEqual(actual, expected)
        self.assertEqual(canonical(self.journal.rows), before_bytes)
        self.assertEqual(len(self.journal.events), before_events)

    def test_committed_resume_replay_in_running_state_and_reconnect_is_noop(self):
        accepted = self.accepted_resume()
        self.assertEqual(accepted["checkpoint"]["status"], "running")
        self.assert_read_only_replay(accepted)
        self.assert_read_only_replay(accepted, self.new_driver())

    def test_old_resume_replay_preserves_a_later_pause_and_cancel(self):
        self.accepted_resume()
        paused = self.driver.pause_fixture(self.run_id, request_id="pause-later")
        self.assert_read_only_replay(paused)
        self.assertEqual(paused["checkpoint"]["status"], "paused_user")
        cancelled = self.driver.cancel_fixture(self.run_id, request_id="cancel-later")
        self.assert_read_only_replay(cancelled, self.new_driver())
        self.assertEqual(cancelled["checkpoint"]["status"], "cancelled")

    def test_conflicting_control_id_keeps_typed_refusal(self):
        paused = self.driver.pause_fixture(self.run_id, request_id="shared-control-id")
        with self.assertRaisesRegex(OptimizationError, "OPTIMIZATION_CONTROL_REQUEST_ID_CONFLICT"):
            self.driver.resume_fixture(self.run_id, request_id="shared-control-id")
        self.assertEqual(self.driver.read(self.run_id), paused)

    def test_fresh_invalid_resume_does_not_persist_a_control(self):
        initial = self.driver.read(self.run_id)
        with self.assertRaisesRegex(OptimizationError, "EXPLICIT_PAUSED_OPTIMIZATION_REQUIRED"):
            self.driver.resume_fixture(self.run_id, request_id="invalid-not-paused")
        self.assertEqual(self.driver.read(self.run_id), initial)
        cancelled = self.driver.cancel_fixture(self.run_id, request_id="cancel-fresh")
        with self.assertRaisesRegex(OptimizationError, "CANCELLED_OPTIMIZATION_CANNOT_RESUME"):
            self.driver.resume_fixture(self.run_id, request_id="invalid-cancelled")
        self.assertEqual(self.driver.read(self.run_id), cancelled)

    def test_resume_commit_response_lost_replays_only_the_saved_acceptance(self):
        self.driver.pause_fixture(self.run_id, request_id="pause-initial")
        self.journal.lose_next_append_response = True
        with self.assertRaisesRegex(OSError, "EXPLICIT_FIXTURE_COMMIT_RESPONSE_UNKNOWN"):
            self.driver.resume_fixture(self.run_id, request_id="resume-original")
        committed = self.driver.read(self.run_id)
        self.assertEqual(committed["checkpoint"]["status"], "running")
        self.assertIn("resume-original", committed["checkpoint"]["control_requests"])
        self.assert_read_only_replay(committed, self.new_driver())
