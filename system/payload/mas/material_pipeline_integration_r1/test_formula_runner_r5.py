"""Only the changed startup/drain hook, with no real Owner or Store creation."""
from types import SimpleNamespace
from unittest.mock import patch
import copy
import unittest

from . import runner


class FormulaRunnerHookTests(unittest.TestCase):
    def exercise(self, *, enabled, fail_main=False):
        from eight_agent_runtime_r1 import runner as inherited
        from . import formula_core_r5
        calls = {key: 0 for key in ("original_factory", "compose", "prepare", "drain", "broker_close", "authority_close")}
        original = object()
        policy = {"accepted_formula_preparations": [{"fixture_only": True}]} if enabled else {}
        def close(key):
            calls[key] += 1
        authority = SimpleNamespace(policy=policy, close=lambda: close("authority_close"))
        base = {"schema_version": "mas-material-pipeline-status/1.0", "fixture_only": True,
                "formal_search_runtime_enabled": False, "LLM_calls": 0}
        service = SimpleNamespace(pipeline_authority=authority, public_pipeline_status=copy.deepcopy(base),
            public_diagnostics={}, public_optimization_runs={},
            shared_broker=SimpleNamespace(close=lambda: close("broker_close")))
        prepared = {"schema_version": "TEST_ONLY_formula_preparation", "fixture_only": True,
                    "scientific_ready": False, "numeric_calls": 0}
        def factory(**options):
            calls["original_factory"] += 1
            return original
        def compose(*, original):
            self.assertIs(original, original_resource)
            calls["compose"] += 1
            return service
        original_resource = original
        def prepare(value):
            self.assertIs(value, service)
            calls["prepare"] += 1
            return copy.deepcopy(prepared)
        def drain(*, server, service):
            calls["drain"] += 1
            # The unchanged service may republish status after an operation.
            service.public_pipeline_status = copy.deepcopy(base)
            server.publish_pipeline(service)
            return True
        def main(argv):
            server = inherited.AgentRunHttpServer()
            self.assertIs(inherited.AgentRunOwnerService(TEST_ONLY=True), service)
            if fail_main:
                raise RuntimeError("TEST_ONLY_MAIN_INTERRUPTION")
            for _ in range(3):
                self.assertTrue(inherited.drain_one_on_owner(server=server, service=service))
                published = __import__("json").loads(server._pipeline_status)
                self.assertEqual("formula_preparation_v1" in published, enabled)
            self.assertEqual(calls["prepare"], int(enabled))
            return 0
        with patch.object(inherited, "AgentRunOwnerService", factory), \
             patch.object(inherited, "main", main), \
             patch.object(runner, "compose_after_original_owner", compose), \
             patch.object(runner, "drain_one_on_owner", drain), \
             patch.object(formula_core_r5, "prepare_formula_capabilities", prepare):
            before = inherited.AgentRunOwnerService, inherited.AgentRunHttpServer, inherited.drain_one_on_owner
            if fail_main:
                with self.assertRaisesRegex(RuntimeError, "TEST_ONLY_MAIN_INTERRUPTION"):
                    runner._main_with_source_custody(["TEST_ONLY"])
            else:
                self.assertEqual(runner._main_with_source_custody(["TEST_ONLY"]), 0)
            self.assertEqual(before, (inherited.AgentRunOwnerService, inherited.AgentRunHttpServer, inherited.drain_one_on_owner))
        self.assertEqual(calls["original_factory"], 1)
        self.assertEqual(calls["compose"], 1)
        self.assertEqual(calls["broker_close"], 1)
        self.assertEqual(calls["authority_close"], 1)
        return service, calls

    def test_no_new_Root_row_keeps_original_status_shape_and_prepares_nothing(self):
        service, calls = self.exercise(enabled=False)
        self.assertNotIn("formula_preparation_v1", service.public_pipeline_status)
        self.assertEqual(calls["prepare"], 0)

    def test_explicit_row_prepares_once_then_only_republishes_cached_metadata(self):
        service, calls = self.exercise(enabled=True)
        self.assertEqual(calls["prepare"], 1)
        self.assertEqual(calls["drain"], 3)
        self.assertFalse(service.public_pipeline_status["formula_preparation_v1"]["scientific_ready"])

    def test_interruption_restores_hooks_and_closes_only_borrowed_pipeline_resources(self):
        self.exercise(enabled=True, fail_main=True)
