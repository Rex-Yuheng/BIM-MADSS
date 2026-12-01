"""Persistence mechanism fixtures borrow one explicitly synthetic open Store."""
from contextlib import contextmanager
import json
import sqlite3
import threading
import unittest

from .journal import OriginalStoreOptimizationJournal, IntegrationRefusal
from .journal import digest


class FixtureOwner:
    fixture_only = True

    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE records(scope TEXT,kind TEXT,id TEXT,payload BLOB,state TEXT,UNIQUE(scope,kind,id))")
        self.db.execute("CREATE TABLE operations(scope TEXT,op TEXT,key TEXT,request BLOB,response BLOB,UNIQUE(scope,op,key))")
        self.db.commit()
        self.lose_next_response = False

    @contextmanager
    def _transaction(self):
        try:
            yield
            self.db.commit()
            if self.lose_next_response:
                self.lose_next_response = False
                raise OSError("EXPLICIT_FIXTURE_RESPONSE_LOST_AFTER_COMMIT")
        except BaseException:
            self.db.rollback()
            raise


class FixtureEntry:
    fixture_only = True

    def __init__(self):
        self.owner = FixtureOwner()
        self.db, self.mutex = self.owner.db, threading.RLock()
        self.project_scope_raw = b"explicit-synthetic-project-scope"
        self.project = {"scope": {"mode_id": "material_mode", "case_id": "fixture-case"}}

    def _same_original_store(self):
        if self.db is not self.owner.db:
            raise IntegrationRefusal("FIXTURE_STORE_CHANGED")


class FixtureAuthority:
    fixture_only = True

    def __init__(self, entry):
        self.capability = object()
        self.policy = {"accepted_optimization_inputs": [{"input_sha256": "a" * 64,
            "owner_scope": entry.project["scope"], "exact_frozen_ref": "fixture-input-1"}],
            "accepted_lifecycle_inputs": [{"input_sha256": "b" * 64,
            "owner_scope": entry.project["scope"]}]}

    def authorize(self, entry, operation, capability):
        if capability is not self.capability:
            raise IntegrationRefusal("FIXTURE_CAPABILITY_CHANGED")
        return {"fixture_only": True, "owner_scope": entry.project["scope"],
            "policy_ref": "explicit-synthetic-fixture"}


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.entry = FixtureEntry()
        self.authority = FixtureAuthority(self.entry)
        self.journal = self.borrow()
        self.checkpoint = {"schema_version": "fixture-optimization-checkpoint/1.0", "status": "queued"}

    def tearDown(self):
        self.entry.owner.db.close()

    def borrow(self):
        return OriginalStoreOptimizationJournal._fixture(existing_original_entry=self.entry,
            authority=self.authority, capability=self.authority.capability)

    def test_duplicate_recovery_and_persisted_cancel_reuse_one_connection(self):
        created = self.journal.create_once("request-1", "a" * 64, self.checkpoint)
        self.assertEqual(created, self.journal.create_once("request-1", "a" * 64, self.checkpoint))
        checkpoint = dict(self.checkpoint, status="cancelled")
        event = {"event_type": "optimization_cancelled", "reason": "explicit fixture request"}
        saved = self.journal.append(created["run_id"], 0, checkpoint, event)
        self.assertEqual(saved, self.journal.append(created["run_id"], 0, checkpoint, event))
        tables_before = self.entry.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        rows_before = self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone()
        recovered = self.borrow()
        self.assertIs(recovered.db, self.journal.db)
        self.assertEqual(recovered.read(created["run_id"]), saved)
        self.assertEqual(rows_before, self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone())
        self.assertEqual(tables_before, self.entry.db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall())

    def test_same_request_changed_content_and_stale_revision_refuse(self):
        created = self.journal.create_once("request-1", "a" * 64, self.checkpoint)
        with self.assertRaisesRegex(IntegrationRefusal, "CREATE_IDEMPOTENCY_CONFLICT"):
            self.journal.create_once("request-1", "a" * 64, dict(self.checkpoint, changed=True))
        with self.assertRaisesRegex(IntegrationRefusal, "REVISION_CONFLICT"):
            self.journal.append(created["run_id"], 1, self.checkpoint, {"event_type": "checkpoint"})

    def test_changed_frozen_binding_refuses_recovery(self):
        created = self.journal.create_once("request-1", "a" * 64, self.checkpoint)
        self.authority.policy["accepted_optimization_inputs"][0]["exact_frozen_ref"] = "fixture-input-2"
        with self.assertRaisesRegex(IntegrationRefusal, "SAVED_FROZEN_INPUT_BINDING_CHANGED"):
            self.borrow().read(created["run_id"])

    def test_lifecycle_diagnostic_saves_exactly_once_with_original_transaction(self):
        report = {"schema_version": "fixture-lifecycle-report/1.0", "scientific_ready": False,
            "project_runtime_admission_created": False, "missing": ["replacement_price"]}
        result = self.journal.save_lifecycle_diagnostic("b" * 64, report, "diagnostic-op")
        self.assertEqual(result, self.journal.save_lifecycle_diagnostic("b" * 64, report, "diagnostic-op"))
        restored = self.borrow().read_lifecycle_diagnostic(result["record_id"])
        self.assertEqual(restored["diagnostic"], report)
        self.assertEqual(restored["record_sha256"], result["record_sha256"])
        with self.assertRaisesRegex(IntegrationRefusal, "DIAGNOSTIC_IDEMPOTENCY_CONFLICT"):
            self.journal.save_lifecycle_diagnostic("b" * 64, dict(report, missing=[]), "diagnostic-op")

    def test_foreign_thread_and_unqualified_production_constructor_refuse(self):
        errors = []
        thread = threading.Thread(target=lambda: self.foreign_call(errors))
        thread.start()
        thread.join()
        self.assertEqual(errors, ["MATERIAL_PIPELINE_OWNER_MAIN_THREAD_REQUIRED"])
        with self.assertRaisesRegex(IntegrationRefusal, "EXACT_OWNER_ADMISSION_REQUIRED"):
            OriginalStoreOptimizationJournal(existing_original_entry=self.entry,
                authority=self.authority, capability=self.authority.capability)

    def test_committed_save_with_lost_response_reads_original_operation(self):
        report = {"schema_version": "fixture-lifecycle-report/1.0", "scientific_ready": False,
            "project_runtime_admission_created": False, "missing": ["price_index"]}
        self.entry.owner.lose_next_response = True
        with self.assertRaisesRegex(OSError, "RESPONSE_LOST_AFTER_COMMIT"):
            self.journal.save_lifecycle_diagnostic("b" * 64, report, "lost-response-op")
        rows = self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone()
        outcome = self.borrow().read_lifecycle_operation("lost-response-op", "b" * 64, digest(report))
        self.assertEqual(outcome["status"], "recorded")
        self.assertFalse(outcome["retry_authorized"])
        self.assertEqual(rows, self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone())
        self.assertEqual(self.journal.read_lifecycle_operation("unknown-op", "b" * 64, digest(report)),
                         {"status": "unknown", "retry_authorized": False})
        with self.assertRaisesRegex(IntegrationRefusal, "OPERATION_CONTENT_CONFLICT"):
            self.journal.read_lifecycle_operation("lost-response-op", "b" * 64, "c" * 64)

    def test_foreign_checkpoint_and_event_input_hashes_are_refused(self):
        with self.assertRaisesRegex(IntegrationRefusal, "CHECKPOINT_INPUT_BINDING_CHANGED"):
            self.journal.create_once("foreign-input", "a" * 64,
                dict(self.checkpoint, input_sha256="c" * 64))
        row = self.journal.create_once("bound-input", "a" * 64, self.checkpoint)
        with self.assertRaisesRegex(IntegrationRefusal, "EVENT_INPUT_BINDING_CHANGED"):
            self.journal.append(row["run_id"], 0, self.checkpoint,
                {"event_type": "fixture-step", "input_sha256": "c" * 64})

    def foreign_call(self, errors):
        try:
            self.journal.create_once("foreign-request", "a" * 64, self.checkpoint)
        except IntegrationRefusal as error:
            errors.append(error.code)


if __name__ == "__main__":
    unittest.main()
