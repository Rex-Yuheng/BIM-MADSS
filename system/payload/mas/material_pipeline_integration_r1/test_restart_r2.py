"""OI-01 regression: startup publications read the existing Store, GET does not."""
from concurrent.futures import ThreadPoolExecutor
import json
import unittest

from .admission import IntegrationRefusal
from .journal import OriginalStoreOptimizationJournal, canonical, digest
from .service import MaterialPipelineOwnerService
from .test_journal import FixtureAuthority, FixtureEntry
from .test_service import FixtureBroker, FixtureOriginal, Handler
from .transport import MaterialPipelineHttpServer


class StartupPublicationTests(unittest.TestCase):
    def setUp(self):
        self.entry = FixtureEntry()
        self.authority = FixtureAuthority(self.entry)
        self.journal = OriginalStoreOptimizationJournal._fixture(existing_original_entry=self.entry,
            authority=self.authority, capability=self.authority.capability)
        self.broker, self.original = FixtureBroker(), FixtureOriginal()
        self.report = {"schema_version": "fixture-lifecycle-report/1.0", "scientific_ready": False,
            "project_runtime_admission_created": False, "missing": ["replacement_price"]}
        self.command = {"schema_version": "mas-save-lifecycle-diagnostic-command/1.0",
            "request_id": "fixture-startup-save", "input_sha256": "b" * 64,
            "expected_diagnostic_sha256": digest(self.report)}

    def tearDown(self):
        self.entry.db.close()

    def service(self):
        return MaterialPipelineOwnerService._fixture(original=self.original, authority=self.authority,
            journals_by_input={"a" * 64: self.journal, "b" * 64: self.journal}, shared_broker=self.broker)

    def save(self):
        service = self.service()
        service.publish_lifecycle_diagnostic(input_sha256="b" * 64, diagnostic=self.report)
        status, raw = service.handle("pipeline_save_diagnostic", self.command)
        self.assertEqual(status, 200)
        return json.loads(raw)

    def test_startup_restores_exact_saved_report_and_checkpoint_without_writes_or_driver(self):
        saved = self.save()
        checkpoint = {"schema_version": "mas-discrete-optimization-checkpoint/1.0",
            "input_sha256": "a" * 64, "formal_search_runtime_enabled": False, "status": "queued",
            "proposal_attempts": 0, "distinct_evaluations": 0, "generations_completed": 0,
            "frontier_candidate_keys": [], "conclusion_ceiling": "explicit_fixture_checkpoint_only"}
        run = self.journal.create_once("fixture-startup-run", "a" * 64, checkpoint)
        restored = self.service()
        self.assertEqual(restored.public_diagnostics, {})
        self.assertEqual(restored.public_optimization_runs, {})
        changes, statements = self.entry.db.total_changes, []
        self.entry.db.set_trace_callback(statements.append)
        restored.restore_saved_publications()
        self.assertEqual(self.entry.db.total_changes, changes)
        self.assertTrue(statements)
        self.assertTrue(all(sql.lstrip().upper().startswith("SELECT") for sql in statements))
        self.assertEqual(restored.public_diagnostics["b" * 64]["save_status"], "saved")
        self.assertEqual(restored.public_diagnostics["b" * 64]["saved_result_ref"]["record_id"], saved["record_id"])
        self.assertEqual(restored.public_diagnostics["b" * 64]["diagnostic_sha256"], digest(self.report))
        self.assertIn(run["run_id"], restored.public_optimization_runs)
        self.assertEqual(restored.public_pipeline_status["formal_solver_runs"], 0)
        server = MaterialPipelineHttpServer()
        server.publish_pipeline(restored)
        statements.clear()
        writer_calls = self.broker.writer_calls
        def reads():
            self.assertEqual(server.respond(Handler("/material-pipeline/diagnostics/" + "b" * 64))[0], 200)
            self.assertEqual(server.respond(Handler("/optimization-runs/" + run["run_id"]))[0], 200)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(reads).result(timeout=5)
        self.assertEqual(statements, [])
        self.assertEqual(self.broker.writer_calls, writer_calls)
        self.assertEqual(self.original.calls, 0)
        # A repeated save after restart resolves the original response rather
        # than failing because the prepared cache was empty.
        self.assertEqual(json.loads(restored.handle("pipeline_save_diagnostic", self.command)[1]), saved)
        self.assertEqual(self.entry.db.total_changes, changes)
        self.assertIs(restored._journals["b" * 64].db, self.entry.db)

    def test_startup_refuses_changed_binding_and_does_not_write(self):
        self.save()
        self.authority.policy["accepted_lifecycle_inputs"][0]["exact_input_ref"] = "changed-ref"
        changes = self.entry.db.total_changes
        with self.assertRaisesRegex(IntegrationRefusal, "DIAGNOSTIC_INPUT_BINDING_CHANGED"):
            self.service().restore_saved_publications()
        self.assertEqual(self.entry.db.total_changes, changes)

    def test_startup_never_selects_a_different_scope_or_an_ambiguous_report(self):
        saved = self.save()
        row = self.entry.db.execute("SELECT kind,id,payload,state FROM records WHERE id=?",
            (saved["record_id"],)).fetchone()
        foreign_scope = canonical({"mode_id": "component_mode", "case_id": "foreign-fixture"}).decode()
        self.entry.db.execute("INSERT INTO records(scope,kind,id,payload,state) VALUES(?,?,?,?,?)",
            (foreign_scope, row[0], "foreign-id", b"not-readable-json", row[3]))
        self.entry.db.commit()
        self.service().restore_saved_publications()
        self.journal.save_lifecycle_diagnostic("b" * 64,
            dict(self.report, missing=["different-input-needs-new-version"]), "fixture-second-report")
        changes = self.entry.db.total_changes
        with self.assertRaisesRegex(IntegrationRefusal, "MULTIPLE_SAVED_DIAGNOSTICS_REQUIRE_NEW_INPUT_VERSION"):
            self.service().restore_saved_publications()
        self.assertEqual(self.entry.db.total_changes, changes)


if __name__ == "__main__":
    unittest.main()
