"""Only F01 scope hashes and F02 fixed rounding; synthetic, nonadmitting inputs."""
from __future__ import annotations

import copy
from decimal import (Decimal, ROUND_05UP, ROUND_CEILING, ROUND_DOWN, ROUND_FLOOR,
                     ROUND_HALF_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP, ROUND_UP,
                     getcontext, localcontext)
from fractions import Fraction
import unittest

from lifecycle_rules_r1.contracts import lexeme
from lifecycle_rules_r1.nominal import _power, equivalent_real_rate, paired_nominal_cashflow
from lifecycle_rules_r1.registry import FormulaRequest, execute_formula
from lifecycle_rules_r1.tests.fixture_inputs import (
    REF, _fixture_fact, _fixture_nominal_profile, _fixture_plan, _fixture_timing)

_MISSING = object()
_INVALID = (_MISSING, None, "", "a" * 63, "A" * 64, "g" * 64, 0, False)
_ROUNDINGS = (ROUND_05UP, ROUND_CEILING, ROUND_DOWN, ROUND_FLOOR,
              ROUND_HALF_DOWN, ROUND_HALF_EVEN, ROUND_HALF_UP, ROUND_UP)


def _put_scope(rows, key, value):
    for row in rows:
        if value is _MISSING:
            row.pop(key, None)
        else:
            row[key] = value


def _request(formula_id, arguments, event_hash=None):
    return FormulaRequest(formula_id=formula_id, arguments=arguments,
        parameter_refs=(REF,), use_refs=(REF,), unit="kgCO2eq" if formula_id == "E11" else "kgCO2eq/m2",
        applicability={"state": "applicable", "source_refs": [REF]},
        method_id="synthetic-method/full", event_set_sha256=event_hash)


class ScopeAndRoundingR4(unittest.TestCase):
    def setUp(self):
        self.plan, *_ = _fixture_plan()

    def _comparison(self):
        return {"coupled": _fixture_fact("80", "kgCO2eq", original_result_refs=[REF],
                    comparison_scope_sha256=REF["sha256"], event_set_sha256=self.plan["event_set_sha256"]),
                "independent": _fixture_fact("100", "kgCO2eq", original_result_refs=[REF],
                    comparison_scope_sha256=REF["sha256"]),
                "comparability": _fixture_fact("1", "comparison", "coupled_vs_independent",
                    comparison_scope_sha256=REF["sha256"]), "plan": self.plan}

    def _denominator(self):
        return {"original_result": _fixture_fact("75", "kgCO2eq", original_result_refs=[REF],
                    result_scope_sha256=REF["sha256"]),
                "denominator": _fixture_fact("3", "m2", "requested_result_denominator",
                    result_scope_sha256=REF["sha256"], definition_id="synthetic-effective-material-area")}

    def _unavailable(self, response):
        self.assertEqual(response["status"], "unavailable")
        self.assertIsNone(response["value"])
        self.assertNotIn("mechanism_result", response)
        self.assertNotIn("star_delta_value_lexeme", response)
        self.assertNotIn("exact_ratio", response)
        self.assertFalse(response["scientific_ready"])

    def test_comparison_each_scope_and_equal_invalid_scopes_are_unavailable(self):
        for value in _INVALID:
            for target in ("all", "coupled", "independent", "comparability"):
                with self.subTest(value=repr(value), target=target):
                    args = self._comparison()
                    rows = [args[k] for k in ("coupled", "independent", "comparability")] if target == "all" else [args[target]]
                    _put_scope(rows, "comparison_scope_sha256", value)
                    result = execute_formula(_request("E11", args, self.plan["event_set_sha256"]))
                    self._unavailable(result)
                    self.assertIn("SHA256_REQUIRED", result["reason"])

    def test_comparison_valid_hash_match_and_mismatch(self):
        args = self._comparison()
        self.assertEqual(execute_formula(_request("E11", args, self.plan["event_set_sha256"]))[
            "mechanism_result"]["star_delta_value_lexeme"], "-20")
        args["comparability"]["comparison_scope_sha256"] = "b" * 64
        self._unavailable(execute_formula(_request("E11", args, self.plan["event_set_sha256"])))

    def test_missing_independent_baseline_stays_not_assessed(self):
        args = self._comparison()
        args.update(independent=None, comparability=None)
        result = execute_formula(_request("E11", args, self.plan["event_set_sha256"]))["mechanism_result"]
        self.assertEqual(result["status"], "not_assessed")
        self.assertIsNone(result["value_lexeme"])
        self.assertNotIn("star_delta_value_lexeme", result)

    def test_denominator_each_scope_and_equal_invalid_scopes_are_unavailable(self):
        for value in _INVALID:
            for target in ("all", "original_result", "denominator"):
                with self.subTest(value=repr(value), target=target):
                    args = self._denominator()
                    rows = [args["original_result"], args["denominator"]] if target == "all" else [args[target]]
                    _put_scope(rows, "result_scope_sha256", value)
                    result = execute_formula(_request("E12", args))
                    self._unavailable(result)
                    self.assertIn("SHA256_REQUIRED", result["reason"])

    def test_denominator_valid_hash_match_and_mismatch(self):
        args = self._denominator()
        self.assertEqual(execute_formula(_request("E12", args))["mechanism_result"]["value_lexeme"], "25")
        args["denominator"]["result_scope_sha256"] = "b" * 64
        self._unavailable(execute_formula(_request("E12", args)))

    def test_power_uses_fixed_half_even_under_each_ambient_rounding(self):
        with localcontext() as context:
            context.prec, context.rounding = 60, ROUND_HALF_EVEN
            expected = (Decimal(1) / Decimal(3)) ** (Decimal(1) / Decimal(2))
        for rounding in _ROUNDINGS:
            with self.subTest(rounding=rounding), localcontext() as context:
                context.prec, context.rounding = 7, rounding
                self.assertEqual(_power(Fraction(1, 3), Fraction(1, 2)), expected)

    def test_paired_nominal_output_is_ambient_rounding_independent(self):
        args = {"base_amount": _fixture_fact("123.456789", "EUR", "base_net_service_amount"),
                "timing": _fixture_timing("3.5", "4.5"),
                "profile": _fixture_nominal_profile("0.037", "0.053")}
        before = copy.deepcopy(args)
        with localcontext() as context:
            context.prec, context.rounding = 60, ROUND_HALF_EVEN
            expected = paired_nominal_cashflow(**args)
        for rounding in _ROUNDINGS:
            with self.subTest(rounding=rounding), localcontext() as context:
                context.prec, context.rounding = 7, rounding
                self.assertEqual(paired_nominal_cashflow(**args), expected)
        self.assertEqual(args, before)
        self.assertFalse(expected["original_real_result_replaced"])
        self.assertFalse(expected["maintenance_result_replaced"])
        self.assertFalse(expected["scientific_ready"])

    def test_lexeme_uses_fixed_half_even_under_each_ambient_rounding(self):
        for rounding in _ROUNDINGS:
            with self.subTest(rounding=rounding), localcontext() as context:
                context.prec, context.rounding = 7, rounding
                self.assertEqual(lexeme(Fraction(1, 7)), "0." + "142857" * 10)

    def test_derived_rate_uses_fixed_lexeme_rounding(self):
        profile = _fixture_nominal_profile("0.03", "0.05")
        with localcontext() as context:
            context.prec, context.rounding = 60, ROUND_HALF_EVEN
            expected = equivalent_real_rate(profile=profile)
        for rounding in _ROUNDINGS:
            with self.subTest(rounding=rounding), localcontext() as context:
                context.prec, context.rounding = 7, rounding
                self.assertEqual(equivalent_real_rate(profile=profile), expected)

    def test_decimal_context_is_not_mutated(self):
        with localcontext() as context:
            context.prec, context.rounding = 7, ROUND_UP
            before = (context.prec, context.rounding)
            _power(Fraction(1, 3), Fraction(1, 2))
            lexeme(Fraction(1, 7))
            paired_nominal_cashflow(base_amount=_fixture_fact("3", "EUR", "base_net_service_amount"),
                timing=_fixture_timing("3.5", "4.5"), profile=_fixture_nominal_profile("0.037", "0.053"))
            self.assertEqual((getcontext().prec, getcontext().rounding), before)
