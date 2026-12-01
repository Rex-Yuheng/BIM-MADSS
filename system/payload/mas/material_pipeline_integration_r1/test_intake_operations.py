"""Actual Original Store port mechanics; no material evidence is admitted."""
import unittest

from .admission import IntegrationRefusal
from .intake_operations import OriginalStoreMaterialIntakeOperations
from .journal import OriginalStoreOptimizationJournal
from material_pipeline_r1.contracts import digest
from .test_journal import FixtureAuthority, FixtureEntry


class IntakeOperationTests(unittest.TestCase):
    def setUp(self):
        self.entry = FixtureEntry()
        self.authority = FixtureAuthority(self.entry)
        self.identity = {"request_id": "fixture-intake", "mode_id": "material_mode",
            "schema_version": "mas-generic-material-intake-command/2.0", "command_sha256": "c" * 64}
        self.authority.policy["accepted_material_intakes"] = [{"owner_scope": self.entry.project["scope"],
            "identity": self.identity}]
        self.journal = OriginalStoreOptimizationJournal._fixture(existing_original_entry=self.entry,
            authority=self.authority, capability=self.authority.capability)
        self.port = OriginalStoreMaterialIntakeOperations(journal=self.journal)

    def tearDown(self):
        self.entry.db.close()

    def record(self, state="copying", completed=0):
        return {"identity": self.identity, "state": state, "completed_count": completed,
            "promotions": 1 if state == "promoted" else 0}

    def test_actual_cas_idempotency_and_readback_reuse_original_two_tables(self):
        value = self.record()
        self.assertIsNone(self.port.read("fixture-intake"))
        self.port.compare_and_set("fixture-intake", None, value)
        self.port.compare_and_set("fixture-intake", None, value)
        self.assertEqual(self.port.read("fixture-intake"), value)
        self.assertEqual(self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone()[0], 1)
        self.assertEqual(self.entry.db.execute("SELECT COUNT(*) FROM operations").fetchone()[0], 1)
        self.assertEqual(len(self.entry.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()), 2)
        self.assertIs(self.port.journal.db, self.entry.db)

    def test_stale_cas_conflict_and_terminal_regression_are_refused(self):
        current = self.record()
        self.port.compare_and_set("fixture-intake", None, current)
        with self.assertRaisesRegex(IntegrationRefusal, "REVISION_CONFLICT"):
            self.port.compare_and_set("fixture-intake", None, self.record("validated", 1))
        for state in ("validated", "promoting", "promoted"):
            value = self.record(state, 1)
            self.port.compare_and_set("fixture-intake", digest(current), value)
            current = value
        with self.assertRaisesRegex(IntegrationRefusal, "STATE_REGRESSION"):
            self.port.compare_and_set("fixture-intake", digest(current), self.record("copying", 1))

    def test_commit_before_lost_response_is_recovered_by_read_not_rewrite(self):
        self.entry.owner.lose_next_response = True
        with self.assertRaises(OSError):
            self.port.compare_and_set("fixture-intake", None, self.record())
        rebuilt = OriginalStoreMaterialIntakeOperations(journal=self.journal)
        before = self.entry.db.execute("SELECT COUNT(*) FROM operations").fetchone()
        self.assertEqual(rebuilt.read("fixture-intake"), self.record())
        self.assertEqual(before, self.entry.db.execute("SELECT COUNT(*) FROM operations").fetchone())

    def test_changed_identity_or_root_binding_cannot_reuse_saved_progress(self):
        self.port.compare_and_set("fixture-intake", None, self.record())
        with self.assertRaisesRegex(IntegrationRefusal, "IDENTITY_CONFLICT"):
            self.port.compare_and_set("fixture-intake", digest(self.record()),
                dict(self.record(), identity=dict(self.identity, command_sha256="d" * 64)))
        self.authority.policy["accepted_material_intakes"][0]["identity"] = dict(self.identity, command_sha256="d" * 64)
        with self.assertRaisesRegex(IntegrationRefusal, "SAVED_MATERIAL_INTAKE_BINDING_CHANGED"):
            self.port.read("fixture-intake")

    def test_unknown_request_and_false_promotion_refuse_without_write(self):
        with self.assertRaisesRegex(IntegrationRefusal, "INTAKE_UNBOUND"):
            self.port.read("other-request")
        with self.assertRaisesRegex(IntegrationRefusal, "PROMOTION_COUNT_CHANGED"):
            self.port.compare_and_set("fixture-intake", None, dict(self.record(), promotions=1))
        self.assertEqual(self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
