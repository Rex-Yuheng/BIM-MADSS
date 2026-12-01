"""Actual Source AST signatures; protected ENV module is never imported/run."""
from __future__ import annotations

import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

from lifecycle_rules_r1.borrowed import BorrowedFunction, OwnerCore
from lifecycle_rules_r1.contracts import InputUnavailable
from lifecycle_rules_r1.environment import evaluate_environment
from lifecycle_rules_r1.events import RegionAtom
from lifecycle_rules_r1.original_kernel import (
    KERNEL_BYTES, KERNEL_MODULE, KERNEL_SHA256, bind_original_env_kernel, guarded_cohort_sum)
from lifecycle_rules_r1.registry import replay_native_quantity_conversion
from lifecycle_rules_r1.tests.fixture_inputs import (
    REF, _fixture_D_absent, _fixture_fact, _fixture_factors, _fixture_life, _fixture_plan)


class OriginalKernelABITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = Path(__file__).resolve().parents[3]
        # Scope paths are explicit owning inputs. No sibling or latest search.
        scope_path = runtime.parents[4] / "MAS_ACTUAL_TYPED_ENGINEERING_SCOPE_R1.json"
        scope = json.loads(scope_path.read_bytes())
        locator_path = Path(scope["Root_locator_ref"]["path"]).with_name("ROOT_ORIGINAL_ENV_ECO_KERNEL_SOURCE_LOCATOR_R186_R1.json")
        raw = locator_path.read_bytes()
        assert len(raw) == 7377 and hashlib.sha256(raw).hexdigest() == "0d54a996b6a0f121551066fa9607dbde002d60fc297774bf501cfbb749b13457"
        locator = json.loads(raw)
        kernel = locator["ENV"]["native_source_ref"]
        source = Path(kernel["path"]).read_bytes()
        assert len(source) == KERNEL_BYTES and hashlib.sha256(source).hexdigest() == KERNEL_SHA256
        cls.tree = ast.parse(source)
        cls.quantity_schema = next(ast.literal_eval(node.value) for node in cls.tree.body if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "QUANTITY_RECONCILIATION_SCHEMA" for target in node.targets))
        cls.ref = {"relative_path": ".bounded/mas_env_candidates_owner_source_r2/mas_installed_product/backend/selected_env_calculation.py",
                   "bytes": len(source), "sha256": KERNEL_SHA256}

    def setUp(self):
        self.calls = []
        # Only the actual argument AST is compiled. The protected function body,
        # annotations, imports and module are not compiled or executed.
        def boundary_double(symbol, arguments):
            arguments = copy.deepcopy(arguments)
            self.calls.append((symbol, arguments))
            if symbol == "reconcile_quantity":
                record = arguments["record"]
                return {"conversion_route": record["conversion_route"],
                    "computed_declared_unit_count": record["declared_unit_count"]}
            return 42.0 if symbol == "calculate_indicator_impact" else 13.0
        functions = {}
        for key, symbol in (("env.reconcile_quantity", "reconcile_quantity"), ("env.indicator_impact", "calculate_indicator_impact"),
                            ("env.native_volume_impact", "calculate_native_volume_intensity_impact")):
            original = next(row for row in self.tree.body if isinstance(row, ast.FunctionDef) and row.name == symbol)
            node = copy.deepcopy(original)
            node.decorator_list, node.returns = [], None
            for arg in node.args.posonlyargs + node.args.args + node.args.kwonlyargs:
                arg.annotation = None
            node.body = [ast.Return(ast.Call(ast.Name("_boundary_double", ast.Load()),
                [ast.Constant(symbol), ast.Call(ast.Name("locals", ast.Load()), [], [])], []))]
            module = ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))
            namespace = {"_boundary_double": boundary_double}
            exec(compile(module, "synthetic_signature_only_double", "exec"), namespace)
            functions[key] = BorrowedFunction(namespace[symbol], KERNEL_MODULE, symbol, self.ref, (REF,))
        self.original = OwnerCore(functions)
        self.core = bind_original_env_kernel(original_core=self.original, adapter_source_ref=REF, adapter_selection_refs=(REF,))

    def quantity(self, *, native=False, conversion="identity"):
        unit = "m3" if native or conversion == "volume_to_mass" else "m2"
        flow_unit = "kg" if conversion == "volume_to_mass" else unit
        record = {"schema_version": self.quantity_schema, "conversion_route": conversion,
            "source_quantity": {"value": "2", "unit": unit, "evidence_id": "synthetic-native"},
            "converted_quantity": {"value": "2000" if conversion == "volume_to_mass" else "2", "unit": flow_unit},
            "declared_reference_flow": {"value": "1", "unit": flow_unit, "evidence_id": "synthetic-flow"},
            "parameters": [{"name": "density", "value": "1000", "unit": "kg/m3", "evidence_id": "synthetic-density"}] if conversion == "volume_to_mass" else [],
            "declared_unit_count": 2000.0 if conversion == "volume_to_mass" else 2.0}
        return _fixture_fact("2", unit, origin_kind="native_revit", quantity_reconciliation=record)

    def factor(self, quantity, *, native=False):
        return _fixture_fact("7", "kgCO2eq/m3" if native else "kgCO2eq/reference_flow", "initial_production",
            module="A1-A3", output_unit="kgCO2eq", quantity_route="native_volume_intensity" if native else "declared_reference_flow",
            reference_flow={"value_lexeme": "1", "unit": quantity["quantity_reconciliation"]["declared_reference_flow"]["unit"]},
            assessment_purpose="per_instance_wall_material_aggregate_unnormalized_screening")

    def test_declared_identity_actual_signature_and_call_order(self):
        q = self.quantity(); factor = self.factor(q)
        result = self.core.invoke("env.module_impact", quantity=q, factor=factor, module="A1-A3", purpose="initial_production")
        self.assertEqual([row[0] for row in self.calls], ["reconcile_quantity", "calculate_indicator_impact"])
        self.assertEqual(self.calls[1][1], {"declared_unit_count": 2.0, "factor_value": "7", "indicator_unit": "kgCO2eq"})
        self.assertEqual(result["value_lexeme"], "42.0")
        self.assertFalse(result["scientific_ready"])

    def test_native_volume_ignores_declared_count_after_replay(self):
        q = self.quantity(native=True); q["quantity_reconciliation"]["declared_unit_count"] = 999.0
        factor = self.factor(q, native=True)
        self.core.invoke("env.module_impact", quantity=q, factor=factor, module="A1-A3", purpose="initial_production")
        self.assertEqual(self.calls[1][0], "calculate_native_volume_intensity_impact")
        self.assertEqual(self.calls[1][1]["native_project_volume"], "2")
        self.assertNotIn("declared_unit_count", self.calls[1][1])
        self.assertEqual(self.calls[1][1]["assessment_purpose"], "per_instance_wall_material_aggregate_unnormalized_screening")

    def test_volume_to_mass_only_original_reconcile(self):
        q = self.quantity(conversion="volume_to_mass")
        atom = RegionAtom("finish-a", "finish", q)
        plan, *_ = _fixture_plan(atoms=(atom,), life=_fixture_life("50", "lower_bound_inclusive_years"))
        factors = _fixture_factors(plan)
        for factor in factors.values():
            factor.update(output_unit="kgCO2eq", reference_flow={"value_lexeme": "1", "unit": "kg"})
        result = evaluate_environment(plan=plan, factors=factors, core=self.core, module_D_policy=_fixture_D_absent())
        self.assertEqual(result["G50"]["status"], "mechanism_calculated")
        indicator_calls = [row for row in self.calls if row[0] == "calculate_indicator_impact"]
        self.assertTrue(all(row[1]["declared_unit_count"] == 2000.0 for row in indicator_calls))
        self.assertFalse(result["quantity_conversion_performed"])

    def test_missing_reconciliation_or_changed_quantity_refused(self):
        q = self.quantity(); factor = self.factor(q)
        with self.assertRaisesRegex(InputUnavailable, "RECONCILIATION_REQUIRED"):
            self.core.invoke("env.module_impact", quantity={**q, "quantity_reconciliation": None}, factor=factor, module="A1-A3", purpose="initial_production")
        with self.assertRaisesRegex(InputUnavailable, "QUANTITY_RECONCILIATION_JOIN"):
            self.core.invoke("env.module_impact", quantity={**q, "value_lexeme": "3"}, factor=factor, module="A1-A3", purpose="initial_production")
        self.assertEqual(self.calls, [])

    def test_exact_native_purpose_and_output_unit_required(self):
        q = self.quantity(native=True); factor = self.factor(q, native=True)
        for changed, reason in (({"assessment_purpose": None}, "ASSESSMENT_PURPOSE"), ({"output_unit": None}, "OUTPUT_UNIT")):
            with self.assertRaisesRegex(InputUnavailable, reason):
                self.core.invoke("env.module_impact", quantity=q, factor={**factor, **changed}, module="A1-A3", purpose="initial_production")

    def test_unknown_backend_alias_or_changed_source_not_bound(self):
        functions = dict(self.original._functions)
        selected = functions["env.indicator_impact"]
        for module, ref in (("mas_installed_product.backend.calculations", selected.source_ref),
                            (selected.module, {**selected.source_ref, "sha256": "0" * 64})):
            functions["env.indicator_impact"] = BorrowedFunction(selected.function, module, selected.symbol, ref, selected.selection_refs)
            with self.assertRaisesRegex(InputUnavailable, "EXACT_R186_SELECTED"):
                bind_original_env_kernel(original_core=OwnerCore(functions), adapter_source_ref=REF, adapter_selection_refs=(REF,))

    def test_new_sum_signed_zero_and_numeric_refusals(self):
        rows = tuple({"value_lexeme": value, "unit": "kgCO2eq"} for value in ("1.25", "-1.25"))
        result = guarded_cohort_sum(values=rows)
        self.assertEqual(result["value_lexeme"], "0.0")
        self.assertTrue(result["aggregation_is_new_accounting_extension"])
        self.assertFalse(result["original_aggregation_export_claimed"])
        for value in ("1e-400", "1e400", "1e-14"):
            with self.assertRaises(InputUnavailable):
                guarded_cohort_sum(values=({"value_lexeme": value, "unit": "kgCO2eq"},))

    def test_Q01_original_Host_conversion_replayed_not_recomputed(self):
        observed = _fixture_fact("2", "m3", capture_sha256=REF["sha256"],
            conversion_state="original_Host_API_converted_once", original_conversion_refs=[REF])
        result = replay_native_quantity_conversion(observed=observed, expected_capture_sha256=REF["sha256"])
        self.assertFalse(result["conversion_performed"])
        self.assertFalse(result["Host_called"])
        with self.assertRaisesRegex(InputUnavailable, "CAPTURE_CONVERSION"):
            replay_native_quantity_conversion(observed=observed, expected_capture_sha256="0" * 64)

    def test_actual_ENV_module_never_imported_or_qualified(self):
        self.assertNotIn(KERNEL_MODULE, sys.modules)
        self.assertNotIn("mas_installed_product.backend.shared_env_evaluator_candidate", sys.modules)
        result = self.core.invoke("env.module_impact", quantity=self.quantity(), factor=self.factor(self.quantity()), module="A1-A3", purpose="initial_production")
        self.assertFalse(result["owning_acceptance_created"])


if __name__ == "__main__":
    unittest.main()
