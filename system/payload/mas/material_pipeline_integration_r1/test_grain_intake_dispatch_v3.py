"""New v3 queue/publication seam only, without network or production Store.

The explicit fixture facade observes the queue boundary; transaction custody and
original CAS are exercised independently by test_transaction_v3. Actual HTTP
respond, serial drain, service dispatch and cache publication run unpatched.
"""
from io import BytesIO
import hashlib
import json
import threading
import time
import unittest

from material_pipeline_r1.resources import SharedResourceBroker
from .journal import OriginalStoreOptimizationJournal
from .service import MaterialPipelineOwnerService
from .test_journal import FixtureAuthority, FixtureEntry
from .test_serial_transport import FakeOriginal
from .transport import MaterialPipelineHttpServer, drain_one_on_owner


class FixtureGrainFacade:
    fixture_only = True

    def __init__(self):
        self.calls = []
        self.fail_after_intake = False

    def intake(self, request, *, raw_command):
        self.calls.append(("intake", request.request_id, raw_command, threading.get_ident()))
        if self.fail_after_intake:
            raise ValueError("EXPLICIT_FIXTURE_AFTER_OPERATION_RETURN_FAULT")
        return {"schema_version": "explicit-grain-dispatch-fixture/1.0",
                "status": "promoted", "fixture_only": True}

    def recover(self, request, *, raw_command):
        self.calls.append(("recover", request.request_id, raw_command, threading.get_ident()))
        return {"schema_version": "explicit-grain-dispatch-fixture/1.0",
                "status": "promoted", "fixture_only": True, "retry_authorized": False}

    def close(self):
        pass


class Handler:
    def __init__(self, path, method, raw=b""):
        self.path, self.command = path, method
        self.headers = {"Host": "127.0.0.1:54949", "Content-Type": "application/json",
                        "Content-Length": str(len(raw))}
        self.rfile = BytesIO(raw)
        self.response = None

    def reply(self, status, raw):
        self.response = status, json.loads(raw)
        return self.response


class GrainIntakeDispatchTests(unittest.TestCase):
    def setUp(self):
        self.entry = FixtureEntry()
        self.authority = FixtureAuthority(self.entry)
        self.journal = OriginalStoreOptimizationJournal._fixture(existing_original_entry=self.entry,
            authority=self.authority, capability=self.authority.capability)
        self.broker = SharedResourceBroker()
        self.original = FakeOriginal()
        self.service = MaterialPipelineOwnerService._fixture(original=self.original,
            authority=self.authority, journals_by_input={"b" * 64: self.journal},
            shared_broker=self.broker)
        self.server = MaterialPipelineHttpServer()
        self.server.fixture_only = True
        self.facade = FixtureGrainFacade()
        self.request_id = "explicit-v3-dispatch-fixture"
        self.service.material_grain_owners[self.request_id] = self.facade
        self.server.publish_pipeline(self.service)
        ref = {"path": "fixture/transport.json", "bytes": 2,
               "sha256": hashlib.sha256(b"{}").hexdigest()}
        self.command = {"schema_version": "mas-generic-material-intake-command/3.0",
            "request_id": self.request_id, "profile": "mas-generic-material-intake-transaction/3.0",
            "mode_id": "material_mode", "collection_id": "explicit-grain-fixture-r1",
            "binding_ref": ref, "collection_ref": ref, "compact_index_ref": ref,
            "collection_manifest_ref": ref, "common_base_owner_return_ref": ref}
        self.raw = (json.dumps(self.command, indent=2) + "\n").encode()
        self.key = hashlib.sha256(self.raw).hexdigest()
        self.main_thread = threading.get_ident()
        self.workers = []

    def tearDown(self):
        for worker in self.workers:
            worker.join(timeout=3)
            self.assertFalse(worker.is_alive())
        self.service.close_material_grain_resources()
        self.broker.close()
        self.entry.db.close()

    def read(self, method="GET"):
        handler = Handler("/material-pipeline/grain-intakes/" + self.key, method)
        self.server.respond(handler)
        return handler.response

    def submit(self, *, recover=False, raw=None):
        route = "/material-pipeline/grain-intakes" + ("/recover" if recover else "")
        handler = Handler(route, "POST", self.raw if raw is None else raw)
        error = []

        def run():
            try:
                self.server.respond(handler)
            except BaseException as exc:
                error.append(exc)

        worker = threading.Thread(target=run, daemon=True)
        self.workers.append(worker)
        worker.start()
        deadline = time.monotonic() + 3
        while worker.is_alive() and self.server.commands.empty() and time.monotonic() < deadline:
            time.sleep(0.005)
        if not self.server.commands.empty():
            self.assertTrue(drain_one_on_owner(server=self.server, service=self.service))
        worker.join(timeout=3)
        self.assertFalse(worker.is_alive())
        self.assertFalse(error, repr(error))
        self.assertIsNotNone(handler.response)
        return handler.response

    def test_explicit_queue_preserves_original_bytes_and_get_is_cache_only(self):
        self.assertEqual(self.read()[0], 404)
        self.assertEqual(self.facade.calls, [])
        self.assertTrue(self.server.commands.empty())
        status, result = self.submit()
        self.assertEqual(status, 200)
        self.assertEqual(result["command_sha256"], self.key)
        self.assertEqual(self.facade.calls, [("intake", self.request_id, self.raw, self.main_thread)])
        for method in ("GET", "HEAD"):
            self.assertEqual(self.read(method)[1]["owner_response"]["status"], "promoted")
        self.assertEqual(len(self.facade.calls), 1)
        self.assertEqual(self.original.business_calls, [])
        self.assertEqual(self.entry.db.execute("SELECT COUNT(*) FROM operations").fetchone()[0], 0)
        self.assertFalse(result["scientific_ready"])
        self.assertFalse(result["runtime_admission_created"])

    def test_same_id_same_bytes_reuses_future_and_changed_bytes_rejected(self):
        self.assertEqual(self.submit()[0], 200)
        self.assertEqual(self.submit()[0], 200)
        self.assertEqual(len(self.facade.calls), 1)
        changed_wire_only = json.dumps(self.command, separators=(",", ":")).encode()
        self.assertEqual(self.submit(raw=changed_wire_only)[0], 409)
        self.assertEqual(len(self.facade.calls), 1)
        self.assertTrue(self.server.commands.empty())

    def test_recover_is_explicit_read_not_another_intake(self):
        self.assertEqual(self.submit()[0], 200)
        status, result = self.submit(recover=True)
        self.assertEqual(status, 200)
        self.assertEqual(result["action"], "recover")
        self.assertEqual([call[0] for call in self.facade.calls], ["intake", "recover"])
        self.assertTrue(all(call[2] == self.raw for call in self.facade.calls))
        self.assertFalse(result["retry_authorized"])

    def test_failed_future_settles_through_original_recover_without_reintake(self):
        self.facade.fail_after_intake = True
        self.assertEqual(self.submit()[0], 503)
        self.assertEqual([call[0] for call in self.facade.calls], ["intake", "recover"])
        status, published = self.read()
        self.assertEqual(status, 200)
        self.assertEqual(published["action"], "recover")
        self.assertEqual(published["original_operation_disposition"]["response_outcome"], "failed")
        self.assertFalse(published["original_operation_disposition"]["retry_authorized"])
        self.assertEqual(self.submit()[0], 503)  # Reuse the exact original Future.
        self.assertEqual([call[0] for call in self.facade.calls], ["intake", "recover"])

    def test_unbound_entry_refuses_before_facade_or_legacy_owner(self):
        self.service.material_grain_owners.clear()
        self.service.material_grain_unavailable[self.request_id] = "EXPLICIT_MISSING_NATIVE_ORIGIN_FIXTURE"
        status, result = self.submit()
        self.assertEqual(status, 503)  # Existing Owner drain reports unavailable authority.
        self.assertIn("EXPLICIT_MISSING_NATIVE_ORIGIN_FIXTURE", str(result))
        self.assertEqual(self.facade.calls, [])
        self.assertEqual(self.original.business_calls, [])
        self.assertEqual(self.read()[0], 404)

    def test_v2_command_cannot_enable_new_route(self):
        raw = json.dumps({**self.command, "schema_version": "mas-generic-material-intake-command/2.0"}).encode()
        self.assertEqual(self.submit(raw=raw)[0], 422)
        self.assertEqual(self.facade.calls, [])
        self.assertTrue(self.server.commands.empty())


class GrainApiBoundaryTests(unittest.TestCase):
    def test_api_forwards_exact_bytes_and_closed_read_without_a_business_callback(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from .api import install_routes
        calls = []

        def transport(path, raw=None):
            calls.append((path, raw))
            return 200, {"fixture_only": True, "status": "explicit_transport_fixture"}

        raw = b'{\n  "fixture_only":true\n}\n'
        app = install_routes(FastAPI(), transport=transport)
        with TestClient(app) as client:
            for suffix in ("", "/recover"):
                response = client.post("/api/material-pipeline/grain-intakes" + suffix,
                    content=raw, headers={"Content-Type": "application/json"})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(calls[-1], ("/material-pipeline/grain-intakes" + suffix, raw))
            key = "a" * 64
            self.assertEqual(client.get("/api/material-pipeline/grain-intakes/" + key).status_code, 200)
            self.assertEqual(calls[-1], ("/material-pipeline/grain-intakes/" + key, None))
            self.assertEqual(client.get("/api/material-pipeline/grain-intakes/not-a-hash").status_code, 422)
        self.assertEqual(len(calls), 3)

    def test_foreign_origin_and_query_are_rejected_before_transport(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from .api import install_routes
        calls = []

        def transport(*args):
            calls.append(args)
            raise AssertionError("REJECT_BEFORE_ANY_OWNER_TRANSPORT")

        with TestClient(install_routes(FastAPI(), transport=transport)) as client:
            self.assertEqual(client.post("/api/material-pipeline/grain-intakes", content=b"{}",
                headers={"Content-Type": "application/json", "Origin": "https://example.invalid"}).status_code, 422)
            self.assertEqual(client.get("/api/material-pipeline/grain-intakes/" + "a" * 64 + "?run=1").status_code, 422)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
