"""Affected semantic checks only; every input is synthetic and non-admissible."""
from __future__ import annotations

import copy
from dataclasses import replace
from decimal import Decimal
import unittest

from lifecycle_rules_r1.borrowed import OwnerCore
from lifecycle_rules_r1.contracts import InputUnavailable, digest, result_number
from lifecycle_rules_r1.costs import build_cost_ledger, main_cost_total, replacement_expenditure, unique_physical_services
from lifecycle_rules_r1.environment import coupled_delta, evaluate_environment, normalize_explicit_denominator
from lifecycle_rules_r1.events import Cohort, RegionAtom, RegionPartition, affected_quantity, build_shared_event_plan, verify_event_plan
from lifecycle_rules_r1.nominal import equivalent_real_rate, paired_nominal_cashflow
from lifecycle_rules_r1.registry import FormulaRequest, evaluate_domain_scopes, execute_formula, formula_dispositions, replay_retained_result
from lifecycle_rules_r1.tests.fixture_inputs import (
    REF, _fixture_action, _fixture_cause, _fixture_cost_core, _fixture_D_absent, _fixture_env_core,
    _fixture_fact, _fixture_factors, _fixture_life, _fixture_nominal_profile, _fixture_plan,
    _fixture_refresh_profile, _fixture_service, _fixture_timing)


class EventAccountingTests(unittest.TestCase):
    def test_exact20_and_terminal50(self):
        plan, _, _, _ = _fixture_plan()
        self.assertEqual([row["year_lexeme"] for row in plan["events"]], ["20", "40"])
        self.assertEqual(plan["terminal"]["year"], 50)
        self.assertFalse(any(row["new_A1A3_required"] for row in plan["terminal"]["cohorts"]))
        self.assertEqual(plan["terminal"]["cohorts"][0]["installation_year_lexeme"], "40")

    def test_lower_bound_not_exact_or_zero(self):
        known, *_ = _fixture_plan(life=_fixture_life("50", "lower_bound_inclusive_years"))
        unknown, *_ = _fixture_plan(life=_fixture_life("30", "lower_bound_inclusive_years"))
        self.assertEqual(known["calendar_status"], "complete")
        self.assertEqual(known["events"], [])
        self.assertEqual(unknown["calendar_status"], "partial")
        self.assertIn("UNDETERMINED", unknown["unavailable"][0]["reason"])
        env = evaluate_environment(plan=unknown, factors=_fixture_factors(unknown), core=_fixture_env_core(), module_D_policy=_fixture_D_absent())
        self.assertEqual(env["stages"]["initial"]["status"], "mechanism_calculated")
        self.assertIsNone(env["stages"]["B4"]["value_lexeme"])
        self.assertIsNone(env["G50"]["value_lexeme"])

    def test_natural_insulation_rule_displaces_finish40(self):
        atoms = (RegionAtom("finish-a", "finish", _fixture_fact()), RegionAtom("insulation-a", "insulation", _fixture_fact()))
        cohorts = (Cohort("finish-original", "finish", "finish-v1", "0", ("finish-a",), _fixture_life(), (REF,),
                    ({"event_id": "finish-40", "year_lexeme": "40", "source_refs": [REF]},)),
                   Cohort("insulation-original", "insulation", "insulation-v1", "0", ("insulation-a",), _fixture_life("30"), (REF,), ()))
        rule = {"rule_id": "synthetic-R06", "version": "synthetic-rule/1", "trigger_slot_instance_id": "insulation",
            "trigger_region_atom_ids": ["insulation-a"], "predicate_state": "matched", "source_refs": [REF],
            "construction_refs": [REF], "access_refs": [REF], "actions": [_fixture_action(["finish-a"])]}
        plan, *_ = _fixture_plan(atoms=atoms, cohorts=cohorts, rules=(rule,))
        finish_years = [event["year_lexeme"] for event in plan["events"] if any(row["slot_instance_id"] == "finish" for row in event["transitions"])]
        self.assertEqual(finish_years, ["20", "30"])
        finish30 = next(row for row in plan["events"][1]["transitions"] if row["slot_instance_id"] == "finish")
        self.assertEqual(finish30["before_cohort"]["installation_year_lexeme"], "20")
        self.assertEqual(finish30["displaced_future_event_refs"][0]["original_future_event"]["year_lexeme"], "40")
        self.assertEqual(finish30["displaced_future_event_refs"][0]["region_atom_id"], "finish-a")

    def test_partial_replacement_keeps_untouched40(self):
        atoms = (RegionAtom("finish-a", "finish", _fixture_fact("0.5")), RegionAtom("finish-b", "finish", _fixture_fact("0.5")))
        cause = _fixture_cause(region=["finish-a"])
        plan, *_ = _fixture_plan(atoms=atoms, causes=(cause,))
        self.assertEqual([event["year_lexeme"] for event in plan["events"]], ["20", "30", "40"])
        self.assertEqual([row["region_atom_id"] for row in plan["events"][2]["transitions"]], ["finish-b"])
        self.assertEqual({row["region_atom_id"]: row["installation_year_lexeme"] for row in plan["terminal"]["cohorts"]},
                         {"finish-a": "30", "finish-b": "40"})

    def test_same_year_overlap_union_once(self):
        atoms = (RegionAtom("finish-a", "finish", _fixture_fact("0.4")), RegionAtom("finish-b", "finish", _fixture_fact("0.6")))
        causes = (_fixture_cause("one", region=["finish-a"]), _fixture_cause("two", region=["finish-a", "finish-b"]))
        plan, partition, *_ = _fixture_plan(atoms=atoms, causes=causes)
        event = next(row for row in plan["events"] if row["year_lexeme"] == "30")
        self.assertEqual(len(event["transitions"]), 2)
        self.assertEqual(event["transitions"][0]["cause_ids"], ["one", "two"])
        self.assertEqual(affected_quantity(partition, ["finish-a", "finish-b"])["value_lexeme"], "1")

    def test_reinstall_preserves_age_and_no_A1A3(self):
        cause = _fixture_cause(actions=[_fixture_action(["finish-a"], disposition="reinstall")])
        plan, *_ = _fixture_plan(causes=(cause,))
        event = next(row for row in plan["events"] if row["year_lexeme"] == "30")
        row = event["transitions"][0]
        self.assertFalse(row["new_A1A3_required"])
        self.assertFalse(row["age_reset"])
        self.assertEqual(row["before_cohort"]["cohort_id"], row["after_cohort"]["cohort_id"])
        self.assertEqual(row["installation_year_lexeme"], "20")
        self.assertIn("40", [event["year_lexeme"] for event in plan["events"]])
        env = evaluate_environment(plan=plan, factors=_fixture_factors(plan), core=_fixture_env_core(), module_D_policy=_fixture_D_absent())
        self.assertFalse(any(row["event_id"] == event["event_id"] for row in env["contributions"]))

    def test_existing_negative_install_year_preserved(self):
        cause = _fixture_cause(year="10", actions=[_fixture_action(["finish-a"], disposition="reinstall")])
        plan, *_ = _fixture_plan(installed="-5", causes=(cause,))
        self.assertEqual([event["year_lexeme"] for event in plan["events"]], ["10", "15", "35"])
        self.assertEqual(plan["events"][0]["transitions"][0]["installation_year_lexeme"], "-5")

    def test_retired_cohort_never_terminal_again(self):
        plan, *_ = _fixture_plan()
        retired = {row["retired_cohort_id"] for event in plan["events"] for row in event["transitions"]}
        self.assertTrue(retired.isdisjoint({row["cohort_id"] for row in plan["terminal"]["cohorts"]}))

    def test_units_per_slot_not_one_global_quantity(self):
        atoms = (RegionAtom("finish-a", "finish", _fixture_fact()), RegionAtom("core-a", "core", _fixture_fact("2", "m3")))
        cohorts = tuple(Cohort("cohort-" + atom.slot_instance_id, atom.slot_instance_id, atom.slot_instance_id + "-v1", "0",
            (atom.atom_id,), _fixture_life("50", "lower_bound_inclusive_years"), (REF,), ()) for atom in atoms)
        plan, partition, *_ = _fixture_plan(atoms=atoms, cohorts=cohorts)
        self.assertEqual(plan["calendar_status"], "complete")
        with self.assertRaisesRegex(InputUnavailable, "UNIT_MISMATCH"):
            affected_quantity(partition, [atom.atom_id for atom in atoms])

    def test_wrong_mode_unknown_rule_and_budget_refused(self):
        plan, partition, cohorts, context = _fixture_plan()
        for changes, message in (({"mode_id": "component_mode"}, "MATERIAL_MODE"), ({"formal_search_runtime_enabled": True}, "OFF")):
            with self.assertRaisesRegex(InputUnavailable, message):
                build_shared_event_plan(context={**context, **changes}, partition=partition, cohorts=cohorts, rules=(), causes=(), max_events=100)
        with self.assertRaisesRegex(InputUnavailable, "BUDGET"):
            _fixture_plan(max_events=1)
        changed = copy.deepcopy(plan); changed["events"][0]["year_lexeme"] = "21"
        with self.assertRaisesRegex(InputUnavailable, "BYTES_CHANGED"):
            verify_event_plan(changed)


class CostPurposeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core = _fixture_cost_core()

    def test_whole_wall_terminal_price_not_interim_layer(self):
        plan, *_ = _fixture_plan()
        whole = _fixture_service(plan, source_grain="whole_wall_indivisible", purpose="terminal_whole_wall_retirement")
        with self.assertRaisesRegex(InputUnavailable, "INDIVISIBLE_WHOLE_WALL"):
            unique_physical_services(plan=plan, services=(whole,))
        terminal = _fixture_service(plan, category="terminal", event="terminal", source_grain="whole_wall_indivisible", purpose="terminal_whole_wall_retirement")
        self.assertEqual(len(unique_physical_services(plan=plan, services=(terminal,))), 1)

    def test_included_disposal_not_added_twice(self):
        plan, *_ = _fixture_plan()
        install = _fixture_service(plan)
        install["source_profile"]["included_scopes"] = ["interim_disposal"]
        _fixture_refresh_profile(install)
        disposal = _fixture_service(plan, service_id="synthetic-disposal", category="disposal", purpose="interim_disposal", price="7", included="synthetic-install")
        ledger = build_cost_ledger(plan=plan, services=(install, disposal), core=self.core, valuation_profile=_fixture_nominal_profile("0", "0"))
        self.assertEqual(main_cost_total(ledger=ledger, required_service_ids=("synthetic-install", "synthetic-disposal"))["value_lexeme"], "100")
        self.assertIsNone(next(row for row in ledger["lines"] if row["physical_service_id"] == "synthetic-disposal")["value_lexeme"])
        with self.assertRaisesRegex(InputUnavailable, "CONTAINING_SERVICE"):
            main_cost_total(ledger=ledger, required_service_ids=("synthetic-disposal",))

    def test_zero_weeks_still_erection_and_dismantling(self):
        plan, *_ = _fixture_plan()
        erect = _fixture_service(plan, category="access", service_id="erect", price="20", operation="erection")
        dismantle = _fixture_service(plan, category="access", service_id="dismantle", price="30", operation="dismantling")
        rental = _fixture_service(plan, category="access", service_id="rental", price="2", operation="rental",
                                  billing={"kind": "native_weeks", "source_refs": [REF]}, weeks="0")
        rental["source_profile"]["native_unit"] = "m2*week"; _fixture_refresh_profile(rental)
        ledger = build_cost_ledger(plan=plan, services=(erect, dismantle, rental), core=self.core, valuation_profile=_fixture_nominal_profile("0", "0"))
        self.assertEqual(main_cost_total(ledger=ledger, required_service_ids=("erect", "dismantle", "rental"))["value_lexeme"], "50")
        self.assertEqual(next(row for row in ledger["lines"] if row["physical_service_id"] == "rental")["value_lexeme"], "0")

    def test_native_weeks_no_free_period_default(self):
        plan, *_ = _fixture_plan()
        rental = _fixture_service(plan, category="access", service_id="rental", price="2", operation="rental",
                                  billing={"kind": "native_weeks", "source_refs": [REF]}, weeks="6")
        rental["source_profile"]["native_unit"] = "m2*week"; _fixture_refresh_profile(rental)
        ledger = build_cost_ledger(plan=plan, services=(rental,), core=self.core, valuation_profile=_fixture_nominal_profile("0", "0"))
        self.assertEqual(ledger["lines"][0]["value_lexeme"], "12")
        self.assertFalse(ledger["lines"][0]["charge_basis"]["free_period_default_used"])
        rental["billing"]["included_weeks_lexeme"] = "4"
        refused = build_cost_ledger(plan=plan, services=(rental,), core=self.core, valuation_profile=_fixture_nominal_profile())
        self.assertIn("CANNOT_DECLARE_FREE", refused["unavailable"][0]["reason"])

    def test_shared_access_once_distinct_zone_not_merged(self):
        atoms = (RegionAtom("finish-a", "finish", _fixture_fact()), RegionAtom("finish-b", "finish", _fixture_fact()))
        plan, *_ = _fixture_plan(atoms=atoms)
        a = _fixture_service(plan, category="access", regions=[("finish", "finish-a")], service_id="access", operation="erection")
        b = _fixture_service(plan, category="access", regions=[("finish", "finish-b")], service_id="access", operation="erection")
        unique = unique_physical_services(plan=plan, services=(a, b))
        self.assertEqual(len(unique), 1); self.assertEqual(unique[0]["quantity"]["value_lexeme"], "1")
        c = _fixture_service(plan, category="access", service_id="other-zone", operation="erection", zone="other-zone")
        self.assertEqual(len(unique_physical_services(plan=plan, services=(a, c))), 2)
        b["source_profile"]["price_lexeme"] = "99"; _fixture_refresh_profile(b)
        with self.assertRaisesRegex(InputUnavailable, "CONFLICTING_SAME_PHYSICAL"):
            unique_physical_services(plan=plan, services=(a, b))

    def test_replacement_expenditure_and_event_access_separate(self):
        plan, *_ = _fixture_plan()
        install = _fixture_service(plan)
        access = _fixture_service(plan, category="access", service_id="access", price="20", operation="erection")
        ledger = build_cost_ledger(plan=plan, services=(install, access), core=self.core, valuation_profile=_fixture_nominal_profile("0", "0"))
        expenditure = replacement_expenditure(ledger=ledger, event_id=plan["events"][0]["event_id"], required_service_ids=("synthetic-install",))
        self.assertEqual(expenditure["replacement_expenditure_lexeme"], "100")
        self.assertEqual(len(expenditure["event_view_access_contribution_refs"]), 1)
        self.assertFalse(expenditure["access_added_to_expenditure"])
        self.assertEqual(main_cost_total(ledger=ledger, required_service_ids=("synthetic-install", "access"))["value_lexeme"], "120")

    def test_maintenance_only_rate_rejected_main(self):
        plan, *_ = _fixture_plan()
        profile = {**_fixture_nominal_profile(), "permitted_use": "maintenance_sensitivity"}
        ledger = build_cost_ledger(plan=plan, services=(_fixture_service(plan),), core=self.core, valuation_profile=profile)
        self.assertEqual(ledger["status"], "partial")
        self.assertIn("MAINTENANCE_ONLY", ledger["unavailable"][0]["reason"])
        self.assertIsNone(main_cost_total(ledger=ledger, required_service_ids=("synthetic-install",))["value_lexeme"])

    def test_missing_price_blocks_only_that_cost_scope(self):
        plan, *_ = _fixture_plan()
        missing = _fixture_service(plan, price=None)
        valid = _fixture_service(plan, service_id="other-install", price="30")
        ledger = build_cost_ledger(plan=plan, services=(missing, valid), core=self.core, valuation_profile=_fixture_nominal_profile("0", "0"))
        self.assertIsNone(main_cost_total(ledger=ledger, required_service_ids=("synthetic-install",))["value_lexeme"])
        self.assertEqual(main_cost_total(ledger=ledger, required_service_ids=("other-install",))["value_lexeme"], "30")
        scopes = evaluate_domain_scopes(env_call=lambda: evaluate_environment(plan=plan, factors=_fixture_factors(plan), core=_fixture_env_core(), module_D_policy=_fixture_D_absent()), eco_call=lambda: ledger)
        self.assertEqual(scopes["domains"]["ENV"]["G50"]["status"], "mechanism_calculated")
        self.assertEqual(scopes["domains"]["ECO"]["status"], "partial")

    def test_source_mittel_unit_and_purpose_not_reconstructed(self):
        plan, *_ = _fixture_plan()
        wrong = _fixture_service(plan)
        wrong["source_profile"]["source_amount_field"] = "EP"; _fixture_refresh_profile(wrong)
        ledger = build_cost_ledger(plan=plan, services=(wrong,), core=self.core, valuation_profile=_fixture_nominal_profile())
        self.assertIn("ORIGINAL_NET_MITTEL", ledger["unavailable"][0]["reason"])
        wrong = _fixture_service(plan); wrong["application"]["permitted_purposes"] = ["terminal_retirement"]
        with self.assertRaisesRegex(InputUnavailable, "SERVICE_USE_NOT_QUALIFIED"):
            unique_physical_services(plan=plan, services=(wrong,))


class NominalAndProvenanceTests(unittest.TestCase):
    def test_paired_equal_and_unequal_tau(self):
        base = _fixture_fact("100", "EUR", "base_net_service_amount")
        a = paired_nominal_cashflow(base_amount=base, timing=_fixture_timing(), profile=_fixture_nominal_profile())
        b = paired_nominal_cashflow(base_amount=base, timing=_fixture_timing(tau="25"), profile=_fixture_nominal_profile())
        self.assertEqual(Decimal(a["present_value_lexeme"]), Decimal(100))
        self.assertEqual(a["derived_equivalent_real_rate_lexeme"], "0")
        self.assertTrue(a["equivalent_real_profile_applies_to_this_cashflow"])
        self.assertFalse(b["equivalent_real_profile_applies_to_this_cashflow"])
        self.assertGreater(Decimal(b["present_value_lexeme"]), Decimal(100))
        self.assertFalse(b["original_real_result_replaced"])
        self.assertFalse(b["maintenance_result_replaced"])

    def test_fractional_time_and_rate_exact_ratio(self):
        result = paired_nominal_cashflow(base_amount=_fixture_fact("100", "EUR", "base_net_service_amount"),
            timing=_fixture_timing("20.5", "20.5"), profile=_fixture_nominal_profile())
        self.assertEqual(Decimal(result["present_value_lexeme"]), Decimal(100))
        rate = equivalent_real_rate(profile=_fixture_nominal_profile("0.03", "0.05"))
        self.assertEqual(rate["exact_ratio"], {"numerator": "2", "denominator": "103"})
        with self.assertRaisesRegex(InputUnavailable, "PAIRED_RATES"):
            equivalent_real_rate(profile=_fixture_nominal_profile("-1", "0.03"))

    def test_original_input_and_freeze_unchanged(self):
        cause = _fixture_cause()
        original = copy.deepcopy(cause)
        a, *_ = _fixture_plan(causes=(cause,))
        b, *_ = _fixture_plan()
        self.assertEqual(cause, original)
        self.assertNotEqual(a["event_set_sha256"], b["event_set_sha256"])
        self.assertEqual(verify_event_plan(b), b)

    def test_register51_and_trace_missing_is_not_zero(self):
        rows = formula_dispositions()
        self.assertEqual(len(rows), 51)
        self.assertEqual(len({row["formula_id"] for row in rows}), 51)
        self.assertEqual(sum(row["implementation_disposition"] == "implement_conditional_versioned_extension" for row in rows), 11)
        self.assertEqual(sum(row["implementation_disposition"] == "retain_or_implement_only_exact_qualified_use" for row in rows), 8)
        self.assertTrue(all(row["callable"] for row in rows))
        plan, partition, *_ = _fixture_plan()
        request = FormulaRequest("Q13", {"partition": partition, "atom_ids": ["finish-a"]}, (REF,), (REF,), "m2",
            {"state": "applicable", "source_refs": [REF]}, None, plan["event_set_sha256"])
        result = execute_formula(request)
        self.assertEqual(result["status"], "mechanism_returned")
        self.assertEqual(result["trace"]["event_sha256"], plan["event_set_sha256"])
        self.assertFalse(result["scientific_ready"])
        self.assertFalse(result["Store_written"])
        missing = execute_formula(replace(request, formula_id="E01", arguments={}))
        self.assertEqual(missing["status"], "unavailable")
        self.assertIsNone(missing["value"])

    def test_original_result_replay_not_new_acceptance(self):
        source = _fixture_fact("123", "kgCO2eq", formula_id="E06", input_sha256=REF["sha256"],
            event_set_sha256=REF["sha256"], original_result_refs=[REF], original_owner_acceptance_refs=[REF])
        before = copy.deepcopy(source)
        result = replay_retained_result(formula_id="E06", original=source, expected_input_sha256=REF["sha256"], expected_event_sha256=REF["sha256"])
        self.assertFalse(result["new_acceptance_issued"])
        self.assertEqual(source, before)
        with self.assertRaisesRegex(InputUnavailable, "INPUT_OR_EVENT"):
            replay_retained_result(formula_id="E06", original=source, expected_input_sha256="0" * 64, expected_event_sha256=REF["sha256"])


class EnvironmentBoundaryTests(unittest.TestCase):
    def test_native_volume_no_density_or_reference_division(self):
        atom = RegionAtom("finish-a", "finish", _fixture_fact("2", "m3", origin_kind="native_revit"))
        plan, *_ = _fixture_plan(atoms=(atom,), life=_fixture_life("50", "lower_bound_inclusive_years"))
        factors = _fixture_factors(plan, value="6.5", quantity_route="native_volume_intensity")
        for factor in factors.values(): factor["reference_flow"]["value_lexeme"] = "100"
        calls = []
        result = evaluate_environment(plan=plan, factors=factors, core=_fixture_env_core(calls), module_D_policy=_fixture_D_absent())
        self.assertEqual(result["G50"]["value_lexeme"], "39")
        self.assertTrue(all(row[0]["value_lexeme"] == "2" for row in calls))
        self.assertFalse(result["quantity_conversion_performed"])
        self.assertFalse(result["new_reference_flow_division_performed"])

    def test_module_D_absent_negative_and_real_zero_separate(self):
        plan, *_ = _fixture_plan(life=_fixture_life("50", "lower_bound_inclusive_years"))
        factors = _fixture_factors(plan)
        absent = evaluate_environment(plan=plan, factors=factors, core=_fixture_env_core(), module_D_policy=None)
        self.assertIsNone(absent["Module_D"]["value_lexeme"])
        original_total = absent["G50"]["value_lexeme"]
        cohort = plan["terminal"]["cohorts"][0]
        D = _fixture_fact("-5", "kgCO2eq/reference_flow", "D_terminal", material_version=cohort["material_version"],
            module="D", method_id=plan["context"]["method_id"], indicator="GWP", source_field_locator="synthetic/D",
            method_refs=[REF], review_refs=[REF], nonrevocation_refs=[REF], owner_release_id="synthetic-not-a-release",
            reference_flow={"value_lexeme": "1", "unit": "m2"}, quantity_route="declared_reference_flow")
        factors[(cohort["material_version"], "D", "D_terminal")] = D
        policy = {"state": "declared", "source_refs": [REF], "use_refs": [REF], "occurrence_policy_id": "synthetic-D-map",
            "occurrences": [{"occurrence_id": "synthetic-D-terminal", "stage": "terminal", "event_id": "terminal",
                "cohort_id": cohort["cohort_id"], "region_atom_id": cohort["region_atom_id"], "factor_purpose": "D_terminal", "source_refs": [REF]}]}
        negative = evaluate_environment(plan=plan, factors=factors, core=_fixture_env_core(), module_D_policy=policy)
        self.assertEqual(negative["Module_D"]["value_lexeme"], "-5")
        self.assertEqual(negative["G50"]["value_lexeme"], original_total)
        D["value_lexeme"] = "0"
        zero = evaluate_environment(plan=plan, factors=factors, core=_fixture_env_core(), module_D_policy=policy)
        self.assertEqual(zero["Module_D"]["value_lexeme"], "0")
        self.assertFalse(zero["Module_D_netted"])

    def test_missing_interim_factor_preserves_initial(self):
        plan, *_ = _fixture_plan()
        factors = _fixture_factors(plan); factors.pop(("finish-v1", "C4", "interim_retirement"))
        env = evaluate_environment(plan=plan, factors=factors, core=_fixture_env_core(), module_D_policy=_fixture_D_absent())
        self.assertEqual(env["stages"]["initial"]["status"], "mechanism_calculated")
        self.assertEqual(env["stages"]["terminal"]["status"], "mechanism_calculated")
        self.assertIsNone(env["G50"]["value_lexeme"])
        self.assertIsNone(env["stages"]["B4"]["value_lexeme"])

    def test_coupled_delta_includes_displaced_ref_and_can_be_negative(self):
        plan, *_ = _fixture_plan(causes=(_fixture_cause(),))
        coupled = _fixture_fact("100", "kgCO2eq", comparison_scope_sha256=REF["sha256"],
            original_result_refs=[REF], event_set_sha256=plan["event_set_sha256"])
        independent = _fixture_fact("120", "kgCO2eq", comparison_scope_sha256=REF["sha256"], original_result_refs=[REF])
        relation = _fixture_fact("1", "comparison", "coupled_vs_independent", comparison_scope_sha256=REF["sha256"])
        delta = coupled_delta(coupled=coupled, independent=independent, comparability=relation, plan=plan)
        self.assertEqual(delta["star_delta_value_lexeme"], "-20")
        self.assertEqual(delta["displaced_future_event_refs"][0]["original_future_event"]["year_lexeme"], "40")
        self.assertIsNone(coupled_delta(coupled=coupled, independent=None, comparability=None, plan=plan)["value_lexeme"])

    def test_explicit_denominator_only_and_positive(self):
        source = _fixture_fact("100", "kgCO2eq", original_result_refs=[REF], result_scope_sha256=REF["sha256"])
        basis = _fixture_fact("3", "m2", "requested_result_denominator", result_scope_sha256=REF["sha256"], definition_id="synthetic-effective-material-area")
        result = normalize_explicit_denominator(original_result=source, denominator=basis)
        self.assertEqual(result["exact_ratio"], {"numerator": "100", "denominator": "3"})
        self.assertFalse(result["default_annualization_used"])
        with self.assertRaises(InputUnavailable):
            normalize_explicit_denominator(original_result=source, denominator={**basis, "value_lexeme": "0"})

    def test_ports_do_not_create_a_real_owner_or_runtime_receipt(self):
        plan, *_ = _fixture_plan()
        env = evaluate_environment(plan=plan, factors=_fixture_factors(plan), core=_fixture_env_core(), module_D_policy=_fixture_D_absent())
        self.assertFalse(env["scientific_ready"])
        self.assertFalse(env["owning_acceptance_created"])
        self.assertFalse(env["Store_written"])
        self.assertTrue(env["G50"]["fixture_boundary_double"])
        with self.assertRaisesRegex(InputUnavailable, "CURRENT_BOUND_OWNER_FUNCTION_NOT_SUPPLIED"):
            OwnerCore({}).port("env.module_impact")


if __name__ == "__main__":
    unittest.main()
