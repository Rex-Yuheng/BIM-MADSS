"""Canonical flat wiring prevents dataclass/exception/port identity splits."""
from __future__ import annotations

import importlib
import sys
import unittest

from lifecycle_rules_r1 import borrowed, contracts, original_kernel, registry
from lifecycle_rules_r1.tests import test_original_kernel_abi as abi_fixture


class CanonicalNamespaceTests(unittest.TestCase):
    def test_same_port_type_crosses_flat_adapter_boundary(self):
        # Actual AST signature test setup; no original ENV function execution.
        abi_fixture.OriginalKernelABITests.setUpClass()
        case = abi_fixture.OriginalKernelABITests(methodName="test_declared_identity_actual_signature_and_call_order")
        case.setUp()
        self.assertIs(original_kernel.OwnerCore, borrowed.OwnerCore)
        self.assertIs(registry.InputUnavailable, contracts.InputUnavailable)
        case.test_declared_identity_actual_signature_and_call_order()
        self.assertIsInstance(case.core, borrowed.OwnerCore)
        self.assertEqual(type(case.core).__module__, "lifecycle_rules_r1.borrowed")

    def test_one_flat_leaf_module_identity(self):
        for name in ("events", "costs", "environment", "nominal", "borrowed", "contracts", "registry", "original_kernel"):
            module = importlib.import_module("lifecycle_rules_r1." + name)
            self.assertEqual(module.__name__, "lifecycle_rules_r1." + name)
        self.assertFalse(any(name == "mas.lifecycle_rules_r1" or name.startswith("mas.lifecycle_rules_r1.") for name in sys.modules))


if __name__ == "__main__":
    unittest.main()
