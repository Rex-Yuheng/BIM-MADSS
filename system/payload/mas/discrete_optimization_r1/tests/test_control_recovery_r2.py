"""Affected control/delivery fixtures; no production Owner, Store or solver.

Canonical test namespace: only runtime/mas is added to sys.path. The actual
original-journal _fixture borrows one explicitly synthetic open connection.
"""
from __future__ import annotations

import threading
import time
import unittest

from discrete_optimization_r1.contracts import (
    ASSESSMENT_SCHEMA, INPUT_SCHEMA, Budget, OptimizationInputBundle,
    OptimizationError, canonical, digest,
)
from discrete_optimization_r1.engine import OptimizationDriver
from material_pipeline_r1.resources import ResourceLimits, SharedResourceBroker
from material_pipeline_integration_r1.journal import OriginalStoreOptimizationJournal
from material_pipeline_integration_r1.test_journal import FixtureAuthority, FixtureEntry


def reference(name):
    return {"path": name, "sha256": digest(name)}


def fixture_bundle():
    choices = []
    for identity in ("material-A/thin", "material-B/thick"):
        packet = {key: reference(key + identity) for key in (
            "release_ref", "physical_spec_ref", "thickness_choice_ref",
            "env_profile_ref", "eco_profile_ref", "use_relation_ref", "quantity_model_ref",
        )}
        packet["material_identity"] = {"authority_namespace_id": "fixture",
            "permanent_object_id": identity, "option_version": "fixture-v1"}
        choices.append({"option_id": identity, "packet": packet, "packet_sha256": digest(packet)})
    return OptimizationInputBundle({"schema_version": INPUT_SCHEMA, "fixture_only": True,
        "mode_id": "material_mode", "component_instance_id": "fixture-component",
        "frozen_bim_ref": reference("frozen"), "assessment_context_ref": reference("context"),
        "dependency_graph_ref": reference("dependency"), "background_input_ref": reference("background"),
        "complete_required_background": True, "background_affected_by_variable_slots": True,
        "variable_slots": [{"slot_instance_id": "fixture-slot", "legal_options": choices}],
        "fixed_slots": [], "baseline_genome": {"fixture-slot": choices[0]["option_id"]}})


def fixture_assessment(bundle, candidate):
    row = {"schema_version": ASSESSMENT_SCHEMA, "candidate_key": candidate["candidate_key"],
        "input_sha256": bundle.sha256, "component_instance_id": candidate["component_instance_id"],
        "fixture_only": True, "ENV_qualification": "qualified", "ECO_qualification": "qualified",
        "constraint_status": "passed", "admission_status": "accepted", "whole_component_scope": True,
        "unrounded_owner_values": True, "objective_units": ["kgCO2eq", "EUR"],
        "component_gwp_50y_kgco2e": 1.23456789, "component_scoped_lcc_50y_eur": 2.34567891}
    for key in ("environmental_result_ref", "economic_result_ref", "constraint_result_ref",
                "admission_result_ref", "event_set_ref"):
        row[key] = reference(key + candidate["candidate_key"])
    return row


class BackendFixture:
    def __init__(self, *, bundle, budget):
        self.bundle, self.budget, self.attempts, self.tells = bundle, budget, 0, []

    def ask(self):
        self.attempts += 1
        return [self.bundle.record()["baseline_genome"]]

    def tell(self, rows):
        self.tells.append(rows)

    def replay_cycle(self, cycle):
        if self.ask() != cycle["asked_genomes"] or self.attempts != cycle["attempts_after_ask"]:
            raise OptimizationError("OPTIMIZATION_PROPOSAL_REPLAY_MISMATCH")
        if cycle["told"]:
            self.tell([(row["genome"], row["objectives"]) for row in cycle["told"]])

    def counters(self):
        return {"proposal_attempts": self.attempts, "pymoo_F_assignments": sum(map(len, self.tells)),
            "pymoo_generation": len(self.tells) + 1}


class OwnerFixture:
    fixture_only = True

    def __init__(self):
        self.calls, self.reads, self.completed = [], [], {}
        self.finished = threading.Event()
        self.raise_after_attempt = False
        self.commit_before_error = False
        self.disposition = {"status": "unknown"}

    def evaluate_batch(self, *, batch_id, input_bundle, candidates):
        self.calls.append({"batch_id": batch_id, "input_sha256": input_bundle.sha256,
            "candidates": candidates})
        rows = [fixture_assessment(input_bundle, row) for row in candidates]
        if not self.raise_after_attempt or self.commit_before_error:
            self.completed[batch_id] = rows
        self.finished.set()
        if self.raise_after_attempt:
            raise OSError("EXPLICIT_FIXTURE_OWNER_RESPONSE_UNKNOWN")
        return rows

    def read_completed(self, *, batch_id, input_bundle, candidates):
        self.reads.append({"batch_id": batch_id, "input_sha256": input_bundle.sha256,
            "candidates": candidates})
        if batch_id in self.completed:
            return {"status": "completed", "assessments": self.completed[batch_id]}
        return self.disposition


class ControlRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.entry = FixtureEntry()
        self.authority = FixtureAuthority(self.entry)
        self.bundle = fixture_bundle()
        self.authority.policy["accepted_optimization_inputs"][0]["input_sha256"] = self.bundle.sha256
        self.broker = SharedResourceBroker(ResourceLimits(workers=1, queue=2))
        self.owner = OwnerFixture()
        self.journal = OriginalStoreOptimizationJournal._fixture(existing_original_entry=self.entry,
            authority=self.authority, capability=self.authority.capability)
        self.driver = self.new_driver()
        self.gates = []

    def tearDown(self):
        for gate in self.gates:
            gate.set()
        self.broker.close()
        self.entry.owner.db.close()

    def new_driver(self):
        return OptimizationDriver._fixture(broker=self.broker, assessment_owner=self.owner,
            journal=self.journal, backend_factory=BackendFixture)

    def start(self, request_id):
        return self.driver.start_fixture(request_id=request_id, bundle=self.bundle,
            budget=Budget(population=2, generations=2, distinct_evaluations=4, proposal_attempts=8))["run_id"]

    def queue_behind_retained_gate(self):
        entered, gate = threading.Event(), threading.Event()
        self.gates.append(gate)
        def hold_fixture_worker():
            entered.set()
            if not gate.wait(5):
                raise AssertionError("explicit fixture gate timed out")
        holder = self.broker.submit_background(hold_fixture_worker)
        self.assertTrue(entered.wait(2))
        return gate, holder

    def test_cancel_append_failure_never_cancels_the_queued_owner_future(self):
        gate, holder = self.queue_behind_retained_gate()
        run = self.start("cancel-append-failure")
        before = self.driver.tick_fixture(run)
        append = self.journal.append
        def fail_cancel(*args):
            if args[3]["event_type"] == "optimization_cancel_requested":
                raise OSError("EXPLICIT_FIXTURE_CANCEL_APPEND_FAILED")
            return append(*args)
        self.journal.append = fail_cancel
        with self.assertRaisesRegex(OSError, "EXPLICIT_FIXTURE_CANCEL_APPEND_FAILED"):
            self.driver.cancel_fixture(run, request_id="user-cancel-not-committed")
        self.journal.append = append
        self.assertEqual(self.driver.read(run), before)
        self.assertEqual(self.driver.tick_fixture(run), before)
        self.assertNotIn("user-cancel-not-committed", before["checkpoint"]["control_requests"])
        self.assertEqual(self.owner.calls, [])
        gate.set()
        holder.result(timeout=2)
        self.assertTrue(self.owner.finished.wait(2))
        self.assertEqual(len(self.owner.calls), 1)

    def settle_pending(self, driver, run):
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            row = driver.tick_fixture(run)
            if row["checkpoint"]["pending"] is None:
                return row
            time.sleep(.001)
        self.fail("fixture pending batch did not settle")

    def test_cancel_commit_response_unknown_retains_original_intent_without_future_side_effect(self):
        gate, holder = self.queue_behind_retained_gate()
        run = self.start("cancel-commit-response-unknown")
        self.driver.tick_fixture(run)
        self.entry.owner.lose_next_response = True
        with self.assertRaisesRegex(OSError, "EXPLICIT_FIXTURE_RESPONSE_LOST_AFTER_COMMIT"):
            self.driver.cancel_fixture(run, request_id="user-cancel-committed-response-lost")
        saved = self.driver.read(run)
        self.assertEqual(saved["checkpoint"]["status"], "cancel_requested")
        self.assertIn("user-cancel-committed-response-lost", saved["checkpoint"]["control_requests"])
        self.assertEqual(self.driver.tick_fixture(run), saved)
        gate.set()
        holder.result(timeout=2)
        self.assertTrue(self.owner.finished.wait(2))
        settled = self.settle_pending(self.driver, run)["checkpoint"]
        self.assertEqual(settled["status"], "cancelled")
        self.assertEqual(len(self.owner.calls), 1)  # Unknown append did not cancel the queued Future.
        self.assertIn("user-cancel-committed-response-lost", settled["control_requests"])
        self.assertEqual(settled["generations_completed"], 0)
        self.assertFalse(settled["formal_search_runtime_enabled"])

    def test_committed_cancel_request_cancels_only_after_original_journal_intent(self):
        gate, holder = self.queue_behind_retained_gate()
        run = self.start("cancel-persisted-first")
        self.driver.tick_fixture(run)
        accepted = self.driver.cancel_fixture(run, request_id="user-cancel-recorded")
        self.assertEqual(accepted["checkpoint"]["status"], "cancel_requested")
        self.assertIn("user-cancel-recorded", accepted["checkpoint"]["control_requests"])
        settled = self.driver.tick_fixture(run)["checkpoint"]
        self.assertEqual(settled["status"], "cancelled")
        self.assertIn("user-cancel-recorded", settled["control_requests"])
        gate.set()
        holder.result(timeout=2)
        self.assertEqual(self.owner.calls, [])

    def test_unknown_owner_exception_keeps_exact_pending_until_original_readback_confirms(self):
        self.owner.raise_after_attempt = True
        run = self.start("owner-delivery-unknown")
        submitted = self.driver.tick_fixture(run)
        self.assertTrue(self.owner.finished.wait(2))
        deadline = time.monotonic() + 2
        paused = submitted
        while time.monotonic() < deadline:
            paused = self.driver.tick_fixture(run)
            if paused["checkpoint"]["status"] != "running":
                break
            time.sleep(.001)
        state = paused["checkpoint"]
        self.assertEqual(state["status"], "paused_owner_disposition")
        self.assertEqual(state["pending"]["batch_id"], submitted["checkpoint"]["pending"]["batch_id"])
        self.assertEqual(state["pending"]["candidates"], submitted["checkpoint"]["pending"]["candidates"])
        self.assertEqual(state["pending"]["cycle"], submitted["checkpoint"]["pending"]["cycle"])
        self.assertEqual(state["pending"]["delivery_state"], "unknown")
        self.assertTrue(state["pending"]["owner_disposition_required"])
        self.assertEqual(state["archive"], {})
        self.assertEqual(state["cycles"], [])
        self.assertEqual(state["generations_completed"], 0)
        self.assertEqual(state["distinct_evaluations"], 1)
        self.assertEqual(state["input_sha256"], submitted["checkpoint"]["input_sha256"])
        self.assertEqual(state["start_request_sha256"], submitted["checkpoint"]["start_request_sha256"])
        self.assertEqual(state["control_requests"], submitted["checkpoint"]["control_requests"])
        resumed = self.new_driver()
        before_calls = list(self.owner.calls)
        expected_pending = canonical(state["pending"])
        for driver in (self.driver, resumed):
            waiting = driver.recover_pending_fixture(run)["checkpoint"]
            self.assertEqual(waiting["status"], "paused_owner_disposition")
            self.assertEqual(canonical(waiting["pending"]), expected_pending)
            self.assertEqual(driver.tick_fixture(run)["checkpoint"]["pending"], waiting["pending"])
            self.assertEqual(driver.read(run)["checkpoint"]["pending"], waiting["pending"])
        self.assertEqual(before_calls, self.owner.calls)
        self.assertEqual(len(self.owner.reads), 2)
        self.assertTrue(all(row == before_calls[0] for row in self.owner.reads))

    def wait_for_unknown_delivery(self, run):
        self.assertTrue(self.owner.finished.wait(2))
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            row = self.driver.tick_fixture(run)
            if row["checkpoint"]["status"] == "paused_owner_disposition":
                return row
            time.sleep(.001)
        self.fail("fixture unknown delivery was not preserved")

    def test_committed_owner_result_is_recovered_by_exact_readback_without_evaluation_retry(self):
        self.owner.raise_after_attempt, self.owner.commit_before_error = True, True
        run = self.start("owner-committed-response-lost")
        submitted = self.driver.tick_fixture(run)
        paused = self.wait_for_unknown_delivery(run)
        self.assertEqual(paused["checkpoint"]["pending"]["candidates"],
            submitted["checkpoint"]["pending"]["candidates"])
        self.assertEqual(paused["checkpoint"]["archive"], {})
        self.assertEqual(paused["checkpoint"]["generations_completed"], 0)
        resumed = self.new_driver()
        recovered = resumed.recover_pending_fixture(run)
        state = recovered["checkpoint"]
        self.assertIsNone(state["pending"])
        self.assertEqual(state["generations_completed"], 1)
        self.assertEqual(state["distinct_evaluations"], 1)
        self.assertEqual(state["proposal_attempts"], 1)
        original = self.owner.completed[self.owner.calls[0]["batch_id"]][0]
        self.assertEqual(state["archive"][original["candidate_key"]]["owner_assessment"], original)
        self.assertEqual(state["archive"][original["candidate_key"]]["objectives"],
            [original["component_gwp_50y_kgco2e"], original["component_scoped_lcc_50y_eur"]])
        self.assertEqual(len(self.owner.calls), 1)
        self.assertEqual(self.owner.reads, self.owner.calls)
        self.assertEqual(resumed.read(run), recovered)
        self.assertFalse(state["formal_search_runtime_enabled"])
        self.assertFalse(state["scientific_runtime_qualification_conferred"])

    def test_only_explicit_original_owner_terminal_no_result_can_end_unknown_delivery(self):
        self.owner.raise_after_attempt = True
        run = self.start("owner-terminal-disposition")
        self.driver.tick_fixture(run)
        paused = self.wait_for_unknown_delivery(run)
        expected_pending = canonical(paused["checkpoint"]["pending"])
        self.owner.disposition = {"status": "failed"}  # An unrecognized status is not confirmation.
        still_unknown = self.driver.recover_pending_fixture(run)["checkpoint"]
        self.assertEqual(still_unknown["status"], "paused_owner_disposition")
        self.assertEqual(canonical(still_unknown["pending"]), expected_pending)
        self.owner.disposition = {"status": "terminal_no_result"}
        before = self.driver.read(run)
        with self.assertRaisesRegex(OptimizationError, "EXACT_ORIGINAL_OWNER_TERMINAL_REASON_REQUIRED"):
            self.driver.recover_pending_fixture(run)
        self.assertEqual(self.driver.read(run), before)
        self.owner.disposition = {"status": "terminal_no_result", "reason_code": "OWNER_CONFIRMED_NO_RESULT"}
        terminal = self.driver.recover_pending_fixture(run)["checkpoint"]
        self.assertEqual(terminal["status"], "failed")
        self.assertIsNone(terminal["pending"])
        self.assertEqual(terminal["stop_reason"], "OWNER_CONFIRMED_NO_RESULT")
        self.assertEqual(terminal["distinct_evaluations"], 1)
        self.assertEqual(terminal["generations_completed"], 0)
        self.assertTrue(all(row["objectives"] is None and not row["entered_search"]
            for row in terminal["archive"].values()))
        self.assertEqual(len(self.owner.calls), 1)


if __name__ == "__main__":
    unittest.main()
