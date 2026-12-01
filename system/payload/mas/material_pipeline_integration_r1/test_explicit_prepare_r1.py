"""New prepare→save seam through actual queue/drain, only synthetic inputs."""
from concurrent.futures import Future
from pathlib import Path
import hashlib
import json
import os
import threading
import unittest
import uuid

from lifecycle_rules_r1.borrowed import BorrowedFunction, OwnerCore
from material_pipeline_r1.resources import SharedResourceBroker
from .diagnostic_prepare import PREPARE_SCHEMA, PREPARATION_METHOD, CORE_KEYS, validate_prepare
from .journal import OriginalStoreOptimizationJournal, canonical, digest
from .service import MaterialPipelineOwnerService
from .test_journal import FixtureAuthority, FixtureEntry
from . import test_serial_transport as wire_helpers
from .transport import MaterialPipelineHttpServer


class ExplicitPrepareTests(unittest.TestCase):
    _start_fixture_wire = wire_helpers.SerialTransportTests._start_fixture_wire
    request = wire_helpers.SerialTransportTests.request
    wait_queue_returns = wire_helpers.SerialTransportTests.wait_queue_returns
    serial_drain = wire_helpers.SerialTransportTests.serial_drain
    tearDown = wire_helpers.SerialTransportTests.tearDown

    def setUp(self):
        self.main_thread = threading.get_ident()
        self.artifact = Path(os.environ["SERIAL_TRANSPORT_ARTIFACT_ROOT"]) / ("prepare-" + uuid.uuid4().hex[:10])
        self.artifact.mkdir(parents=True)
        self.entry, self.broker = FixtureEntry(), SharedResourceBroker()
        self.authority = FixtureAuthority(self.entry)
        self.packet = {"schema_version": "mas-representative-frozen-lifecycle-input/1.0", "fixture_only": True,
            "scientific_ready": False, "formal_search_runtime_enabled": False, "LLM_execution_enabled": False,
            "owner_scope": self.entry.project["scope"], "component_instance_id": "TEST_ONLY_WALL",
            "frozen": {"freeze_ref": {"sha256": "f" * 64}}, "scope_semantics": "explicit synthetic retained scope",
            "typed_missingness": [{"scope": "TEST_ONLY_MAIN_LCC", "status": "unavailable", "value": None,
                "reason": "TEST_ONLY_MISSING_DISCOUNT", "blocks": "TEST_ONLY_LCC"}]}
        self.input_hash = digest(self.packet)
        self.binding = {"input_sha256": self.input_hash, "owner_scope": self.entry.project["scope"],
            "component_instance_id": "TEST_ONLY_WALL", "input_ref": {"relative_path": "TEST_ONLY/input.json",
                "bytes": len(canonical(self.packet)), "sha256": self.input_hash},
            "diagnostic_preparation": {"method_id": PREPARATION_METHOD, "request_id": "TEST_ONLY_PREPARE",
                "role_id": "constraint_evidence_quality", "allowed": True}}
        self.authority.policy.update(accepted_optimization_inputs=[], accepted_lifecycle_inputs=[self.binding])
        self.journal = OriginalStoreOptimizationJournal._fixture(existing_original_entry=self.entry,
            authority=self.authority, capability=self.authority.capability)
        def forbidden(*args, **kwargs):
            raise AssertionError("NO_NUMERIC_OR_SCIENTIFIC_INVOCATION_ALLOWED")
        ref = {"relative_path": "TEST_ONLY/core.py", "bytes": 1, "sha256": "c" * 64}
        self.core = OwnerCore({name: BorrowedFunction(forbidden, "TEST_ONLY.core", name, ref, (ref,)) for name in CORE_KEYS})
        self.original = wire_helpers.FakeOriginal()
        self.service = MaterialPipelineOwnerService._fixture(original=self.original, authority=self.authority,
            journals_by_input={self.input_hash: self.journal}, shared_broker=self.broker, fixture_core=self.core)
        self.server = MaterialPipelineHttpServer()
        self.server.fixture_only = True
        self.server.publish_pipeline(self.service)
        self.sql, self.http, self.queue_returns, self.drains, self.client_threads = [], [], [], [], []
        self.client_results, self.observer, self.code_pins = [], threading.Condition(), {}
        self.entry.db.set_trace_callback(lambda statement: self.sql.append({"thread": threading.get_ident(), "statement": statement}))
        self.wire, self.wire_thread = None, None
        self._start_fixture_wire()

    def command(self):
        return {"schema_version": PREPARE_SCHEMA, "request_id": "TEST_ONLY_PREPARE",
            "input_sha256": self.input_hash, "input": self.packet}

    def post_and_drain(self, route, command):
        expected = len(self.queue_returns) + 1
        result = Future()
        self.client_results.append(result)
        def actor():
            try:
                result.set_result(self.request("POST", route, command))
            except BaseException as error:
                result.set_exception(error)
        thread = threading.Thread(target=actor)
        self.client_threads.append(thread)
        thread.start()
        self.wait_queue_returns(expected)
        self.serial_drain()
        return result.result(timeout=6)

    def test_explicit_prepare_save_and_restart_keep_get_and_numerics_zero(self):
        self.assertEqual(self.service.public_diagnostics, {})
        prepare_route = "/material-pipeline/diagnostics/prepare"
        status, prepared, raw = self.post_and_drain(prepare_route, self.command())
        self.assertEqual(status, 200)
        self.assertEqual(prepared["save_status"], "not_saved")
        self.assertEqual(self.entry.db.total_changes, 0)
        self.assertEqual(self.sql, [])
        self.assertEqual(prepared["diagnostic"]["result_status"], "partial_unavailable")
        self.assertEqual(prepared["diagnostic"]["original_core_handshake"]["numeric_calls"], 0)
        save = {"schema_version": "mas-save-lifecycle-diagnostic-command/1.0", "request_id": "TEST_ONLY_SAVE",
            "input_sha256": self.input_hash, "expected_diagnostic_sha256": prepared["diagnostic_sha256"]}
        self.assertEqual(self.post_and_drain("/material-pipeline/diagnostics/save", save)[0], 200)
        self.assertEqual(self.entry.db.execute("SELECT COUNT(*) FROM records").fetchone()[0], 1)
        self.assertEqual(self.entry.db.execute("SELECT COUNT(*) FROM operations").fetchone()[0], 1)
        before = (self.entry.db.total_changes, len(self.sql), self.broker.snapshot()["counts"]["writer_calls"])
        self.assertEqual(self.request("POST", prepare_route, self.command())[2], raw)
        read = "/material-pipeline/diagnostics/" + self.input_hash
        self.assertEqual(self.request("GET", read)[1]["save_status"], "saved")
        self.assertEqual(before, (self.entry.db.total_changes, len(self.sql), self.broker.snapshot()["counts"]["writer_calls"]))
        self.service = MaterialPipelineOwnerService._fixture(original=self.original, authority=self.authority,
            journals_by_input={self.input_hash: self.journal}, shared_broker=self.broker, fixture_core=self.core)
        self.service.restore_saved_publications()
        self.server.publish_pipeline(self.service)
        before = (self.entry.db.total_changes, len(self.sql))
        self.assertEqual(self.request("GET", read)[1]["diagnostic_sha256"], prepared["diagnostic_sha256"])
        self.assertEqual(before, (self.entry.db.total_changes, len(self.sql)))
        self.assertEqual(self.original.business_calls, [])

    def test_unaccepted_prepare_or_changed_input_never_produces_a_result(self):
        for change in ("permission", "bytes", "request", "packet"):
            command = json.loads(canonical(self.command()))
            original = json.loads(canonical(self.binding))
            try:
                if change == "permission":
                    self.binding.pop("diagnostic_preparation")
                elif change == "bytes":
                    self.binding["input_ref"]["bytes"] += 1
                elif change == "request":
                    command["request_id"] = "UNBOUND_REQUEST"
                else:
                    command["input"]["scope_semantics"] = "changed"
                with self.assertRaises(ValueError):
                    self.service.handle("pipeline_prepare_diagnostic", command)
                self.assertEqual(self.service.public_diagnostics, {})
                self.assertEqual(self.entry.db.total_changes, 0)
            finally:
                self.binding.clear()
                self.binding.update(original)

    def test_same_hash_never_supplies_cross_instance_or_untyped_zero(self):
        for change in ("instance", "zero", "fixture"):
            packet = json.loads(canonical(self.packet))
            binding = json.loads(canonical(self.binding))
            if change == "instance":
                packet["component_instance_id"] = "ANOTHER_INSTANCE"
            elif change == "zero":
                packet["typed_missingness"][0]["value"] = 0
            else:
                packet["fixture_only"] = False
            key = digest(packet)
            binding["input_sha256"] = key
            binding["input_ref"].update(bytes=len(canonical(packet)), sha256=key)
            command = dict(self.command(), input_sha256=key, input=packet)
            with self.assertRaises(ValueError):
                validate_prepare(command, binding, owner_scope=self.entry.project["scope"], fixture_only=True)


if __name__ == "__main__":
    unittest.main()
