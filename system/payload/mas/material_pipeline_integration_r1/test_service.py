"""Changed service/HTTP seams: publications, no computation, original save."""
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
import json
import threading
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from . import api
from .journal import OriginalStoreOptimizationJournal, canonical, digest
from .service import MaterialPipelineOwnerService
from .transport import MaterialPipelineHttpServer
from .test_journal import FixtureAuthority, FixtureEntry


class FixtureBroker:
    path_a_active = False
    writer_calls = 0
    def writer_call(self, fn, *args):
        self.writer_calls += 1
        return fn(*args)
    def snapshot(self):
        return {"fixture_only": True, "writer_calls": self.writer_calls}
    def set_path_a_active(self, value):
        self.path_a_active = value


class FixtureOriginal:
    fixture_only = True
    calls = 0
    def handle(self, operation, payload):
        self.calls += 1
        return 200, canonical({"legacy_operation": operation})


class Handler:
    def __init__(self, path, method="GET", raw=None, **headers):
        self.path, self.command = path, method
        self.headers = {"Host": "127.0.0.1:54949", **headers}
        self.rfile = BytesIO(raw or b"")
        if raw is not None:
            self.headers.update({"Content-Length": str(len(raw)), "Content-Type": "application/json"})
    def reply(self, status, raw):
        self.response = status, json.loads(raw)
        return self.response


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.entry, self.original, self.broker = FixtureEntry(), FixtureOriginal(), FixtureBroker()
        self.authority = FixtureAuthority(self.entry)
        self.journal = OriginalStoreOptimizationJournal._fixture(existing_original_entry=self.entry,
            authority=self.authority, capability=self.authority.capability)
        self.service = MaterialPipelineOwnerService._fixture(original=self.original, authority=self.authority,
            journals_by_input={"b" * 64: self.journal}, shared_broker=self.broker)
        self.server = MaterialPipelineHttpServer()
        self.report = {"schema_version": "fixture-lifecycle-report/1.0", "scientific_ready": False,
            "project_runtime_admission_created": False, "missing": ["replacement_price"]}
        self.view = self.service.publish_lifecycle_diagnostic(input_sha256="b" * 64, diagnostic=self.report)
        self.server.publish_pipeline(self.service)

    def tearDown(self):
        self.entry.db.close()

    def command(self):
        return {"schema_version": "mas-save-lifecycle-diagnostic-command/1.0", "request_id": "fixture-save",
            "input_sha256": "b" * 64, "expected_diagnostic_sha256": digest(self.report)}

    def test_get_on_foreign_http_thread_only_copies_publications(self):
        before = self.broker.writer_calls
        def reads():
            for _ in range(5):
                self.assertEqual(self.server.respond(Handler("/material-pipeline/status"))[0], 200)
                self.assertEqual(self.server.respond(Handler("/material-pipeline/diagnostics/" + "b" * 64))[1], self.view)
        with ThreadPoolExecutor(max_workers=1) as pool:
            pool.submit(reads).result(timeout=5)
        self.assertEqual(self.broker.writer_calls, before)
        self.assertEqual(self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone()[0], 0)
        self.assertEqual(self.original.calls, 0)
        self.assertTrue(self.server.commands.empty())

    def test_formal_start_is_disabled_before_queue_store_or_original(self):
        response = self.server.respond(Handler("/optimization-runs", "POST", b'{"request_id":"fixture-start"}'))
        self.assertEqual(response[0], 409)
        self.assertEqual(response[1]["status"], "not_enabled")
        self.assertEqual(response[1]["formal_solver_runs"], 0)
        self.assertEqual(self.service.handle("pipeline_optimization_start", {})[0], 409)
        self.assertEqual(self.broker.writer_calls, 0)
        self.assertTrue(self.server.commands.empty())
        self.assertEqual(self.original.calls, 0)

    def test_save_and_recover_use_one_existing_connection_and_same_hash(self):
        status, raw = self.service.handle("pipeline_save_diagnostic", self.command())
        self.assertEqual(status, 200)
        saved = json.loads(raw)
        before = self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone()
        self.assertEqual(self.service.handle("pipeline_save_diagnostic", self.command())[1], raw)
        restored = MaterialPipelineOwnerService._fixture(original=self.original, authority=self.authority,
            journals_by_input={"b" * 64: self.journal}, shared_broker=self.broker)
        view = restored.publish_saved_diagnostic(input_sha256="b" * 64, record_id=saved["record_id"])
        self.assertEqual(view["save_status"], "saved")
        self.assertEqual(view["diagnostic_sha256"], digest(self.report))
        self.assertEqual(before, self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone())
        self.assertIs(self.journal.db, self.entry.db)

    def test_lost_response_publishes_committed_owner_read_without_second_write(self):
        self.entry.owner.lose_next_response = True
        with self.assertRaises(OSError):
            self.service.handle("pipeline_save_diagnostic", self.command())
        before = self.entry.db.execute("SELECT COUNT(*) FROM operations").fetchone()
        self.assertIsNone(self.service.publish_completed_agent_operation("pipeline_save_diagnostic", self.command(),
            {"outcome": "unknown"}))
        self.assertEqual(self.service.public_diagnostics["b" * 64]["save_status"], "saved")
        self.assertEqual(before, self.entry.db.execute("SELECT COUNT(*) FROM operations").fetchone())

    def test_fastapi_routes_preserve_reads_and_reject_external_origin(self):
        calls = []
        def transport(path, raw=None):
            calls.append((path, raw))
            return self.server.respond(Handler(path, "POST" if raw is not None else "GET", raw))
        app = api.install_routes(FastAPI(), transport=transport)
        with TestClient(app) as client:
            response = client.get("/api/material-pipeline/status")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(client.get("/api/material-pipeline/diagnostics/" + "b" * 64).json(), self.view)
            self.assertEqual(client.post("/api/optimization-runs", json={},
                headers={"origin": "https://external.invalid"}).status_code, 422)
            self.assertEqual(len(calls), 2)
            self.assertEqual(client.post("/api/optimization-runs", json={}).status_code, 409)
        self.assertTrue(self.server.commands.empty())
        self.assertEqual(self.broker.writer_calls, 0)

    def test_legacy_calls_and_path_a_priority_remain_separate(self):
        self.assertEqual(self.service.handle("legacy-read", {})[0], 200)
        self.assertEqual(self.original.calls, 1)
        with self.service.path_a_priority():
            self.assertTrue(self.broker.path_a_active)
        self.assertFalse(self.broker.path_a_active)
        unbound = MaterialPipelineOwnerService(original=self.original)
        self.assertEqual(unbound.public_pipeline_status["status"], "unavailable")
        self.assertEqual(self.broker.writer_calls, 0)

    def test_saved_optimization_view_is_published_without_driver_or_get_writes(self):
        checkpoint = {"schema_version": "mas-discrete-optimization-checkpoint/1.0",
            "input_sha256": "a" * 64, "formal_search_runtime_enabled": False,
            "status": "queued", "proposal_attempts": 0, "distinct_evaluations": 0,
            "generations_completed": 0, "frontier_candidate_keys": [],
            "conclusion_ceiling": "explicit_fixture_checkpoint_only"}
        saved = self.journal.create_once("fixture-optimization-publication", "a" * 64, checkpoint)
        service = MaterialPipelineOwnerService._fixture(original=self.original, authority=self.authority,
            journals_by_input={"a" * 64: self.journal}, shared_broker=self.broker)
        view = service.publish_optimization_checkpoint(input_sha256="a" * 64, run_id=saved["run_id"])
        self.server.publish_pipeline(service)
        calls = self.broker.writer_calls
        before = self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone()
        for _ in range(3):
            response = self.server.respond(Handler("/optimization-runs/" + saved["run_id"]))
            self.assertEqual(response, (200, view))
        self.assertEqual(self.broker.writer_calls, calls)
        self.assertEqual(before, self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone())
        self.assertEqual(self.original.calls, 0)

    def test_streamed_oversize_and_nonfinite_or_duplicate_json_stop_before_transport(self):
        calls = []
        app = api.install_routes(FastAPI(), transport=lambda *args: calls.append(args))
        with TestClient(app) as client:
            for raw in (b'{"x":"' + b'x' * 1048576 + b'"}',
                        b'{"request_id":"a","request_id":"b"}', b'{"x":NaN}'):
                response = client.post("/api/optimization-runs", content=raw,
                    headers={"content-type": "application/json"})
                self.assertEqual(response.status_code, 422)
        self.assertEqual(calls, [])

    def test_qualified_core_factory_refuses_fixture_before_loading_production(self):
        from .owner_core import bind_qualified_owner_core
        class MustNotLoad:
            def load_public_export(self, *args):
                raise AssertionError("PRODUCTION_LOADER_MUST_NOT_BE_USED_BY_FIXTURE")
        with self.assertRaisesRegex(ValueError, "EXACT_OWNER_ADMISSION_REQUIRED"):
            bind_qualified_owner_core(existing_original_entry=self.entry,
                original_normal_loader=MustNotLoad(), authority=self.authority,
                capability=self.authority.capability, input_sha256="b" * 64)


if __name__ == "__main__":
    unittest.main()
