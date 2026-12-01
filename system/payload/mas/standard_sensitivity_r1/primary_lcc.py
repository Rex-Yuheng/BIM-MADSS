"""Explicit main-maintenance successor using the existing nominal core.

No source, Owner or Store is opened here. The original Owner supplies already
qualified frozen cashflows and the new exact method/profile/basis bindings.
Old real-3% sensitivity results are carried separately and never relabelled.
"""
from __future__ import annotations

import calendar
import copy
from datetime import date
from decimal import localcontext, ROUND_HALF_EVEN
from fractions import Fraction

from .contracts import METHOD, FIXED_METHOD, REGIONAL_METHOD, RELATIVE_METHOD, digest, need
from .regional import apply_factor, result_qualification

RESULT_METHOD = "mas-lcc-service-cashflow-primary-maintenance/2.0"
FIXED_RESULT_METHOD = "mas-lcc-service-cashflow-primary-fixed-initial-maintenance/3.0"


def _financial(amount, timing, profile, evidence_refs):
    from lifecycle_rules_r1.nominal import paired_nominal_cashflow
    from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal, lexeme
    # The original pure core uses these texts as identities and the supplied
    # exact t/tau as exponents. A source period remains visibly a period; no
    # exact quotation date is invented when the Owner qualified elapsed years.
    price_origin = timing.get("price_base_date")
    if price_origin is None and timing.get("price_base_period"):
        price_origin = "declared_source_period:" + timing["price_base_period"]
    relative = profile["method_id"] == RELATIVE_METHOD
    need((relative or price_origin is not None) and timing.get("t_years") is not None and timing.get("tau_years") is not None,
         "PRIMARY_LCC_QUALIFIED_PRICE_PAYMENT_TIME_BASES_REQUIRED")
    fact = {"value_state": "known", "profile_id": profile["profile_id"], "use_id": profile["method_id"],
        "value_lexeme": lexeme(decimal(amount)), "unit": "EUR", "purpose": "base_net_service_amount",
        "source_refs": copy.deepcopy(evidence_refs), "use_refs": copy.deepcopy(evidence_refs)}
    nominal = {"convention": "paired_nominal", "profile_id": profile["profile_id"],
        "permitted_use": "main_cost", "source_refs": copy.deepcopy(evidence_refs),
        "use_refs": copy.deepcopy(evidence_refs), "currency": "EUR", "tax_basis": "net",
        "time_unit": "year", "growth_start": "explicit_price_base",
        "numeric_policy": "decimal_power_60_digits_half_even_r1",
        "g_lexeme": profile["annual_growth_rate_lexeme"], "i_lexeme": profile["annual_discount_rate_lexeme"]}
    clock = {"price_base_date": price_origin, "payment_date": timing["payment_date"],
        "valuation_date": timing["valuation_date"], "timing_basis_id": timing["year_fraction_basis"],
        "t_lexeme": timing["t_years"], "tau_lexeme": timing["tau_years"],
        "source_refs": copy.deepcopy(evidence_refs), "use_refs": copy.deepcopy(evidence_refs)}
    if relative:
        from .relative import CLOCK, validate_nominal_clock
        clock.update(CLOCK, price_base_date=timing.get("price_base_date"), price_base_period=timing.get("price_base_period"),
            payment_study_year=timing["payment_study_year"], valuation_study_year="0")
        return paired_nominal_cashflow(base_amount=fact, timing=clock, profile=nominal, clock_validator=validate_nominal_clock)
    return paired_nominal_cashflow(base_amount=fact, timing=clock, profile=nominal)


def _revalue(flow, profile, evidence_refs):
    result = copy.deepcopy(flow)
    if result.get("status") != "calculated" or result.get("base_amount") is None:
        return result
    nominal = _financial(result["base_amount"], result["timing"], profile, evidence_refs)
    result.update(nominal_amount=nominal["nominal_value_lexeme"], present_value=nominal["present_value_lexeme"],
        annual_growth_rate=profile["annual_growth_rate_lexeme"],
        annual_discount_rate=profile["annual_discount_rate_lexeme"], nominal_core=nominal,
        price_adjustment_count=1)
    return result


def _estimated_flows(plan, profile, evidence_refs):
    from lcc_service_cashflow_r1.arithmetic_from_eco_r7 import decimal, lexeme
    relative = profile["method_id"] == RELATIVE_METHOD
    valuation = None if relative else date.fromisoformat(plan["valuation_date"])
    result = []
    for row in plan["estimate_flows"]:
        year = row["year"]
        payment = None if relative else date(valuation.year + year, valuation.month,
            min(valuation.day, calendar.monthrange(valuation.year + year, valuation.month)[1])).isoformat()
        timing = {"price_base_date": plan["valuation_date"], "price_base_period": None,
            "payment_date": payment, "valuation_date": plan["valuation_date"],
            "year_fraction_basis": "owner_explicit_study_year_ends",
            "t_years": str(year), "tau_years": str(year)}
        if relative:
            from .relative import CLOCK
            timing.update(CLOCK, payment_study_year=str(year), valuation_study_year="0",
                year_fraction_basis="relative_study_years", source_price_treatment="fixed_original_year0_B0")
        base = lexeme(decimal(row["year0_net_amount_lexeme"]) * Fraction(1, 1000))
        identity = {"method_id": plan["method_id"], "basis_ref": plan["basis_ref"], "scope_id": row["scope_id"], "year": year}
        flow = {"cashflow_id": "primary-maintenance:sha256:" + digest(identity),
            "status": "calculated", "category": "maintenance", "purpose": "main_lcc",
            "operations": ["maintenance"], "event_id": "primary-maintenance-year:" + str(year),
            "physical_event_id": "primary-maintenance:" + row["scope_id"] + ":" + str(year),
            "event_kind": "maintenance", "event_year": str(year), "line_ids": [],
            "observation_event_ids": [], "base_amount": base, "nominal_amount": None, "present_value": None,
            "timing": timing, "coverage": [{"scope_id": row["scope_id"], "fraction": "1"}],
            "missing_inputs": [], "source_refs": [copy.deepcopy(row["year0_cost_ref"])],
            "qualification_refs": copy.deepcopy(evidence_refs), "qualification_created": False,
            "cost_basis_rule": {"rule": "exact_fixed_initial_net_times_0_001" if plan["method_id"] in (FIXED_METHOD, REGIONAL_METHOD, RELATIVE_METHOD) else "exact_year0_KG300_net_times_0_001", "purpose": "main_lcc",
                "method_id": plan["method_id"], "numeric_policy": profile["numeric_policy"],
                "claim": "simplified_scoped_research_estimate_not_material_specific_measurement"}}
        result.append(_revalue(flow, profile, evidence_refs))
    return result


def _finish_inner(original, flows, profile, plan, *, baseline_ref=None):
    from lcc_service_cashflow_r1.kernel import _amounts, CATEGORIES, JOINT
    result = copy.deepcopy(original)
    # A new scenario sums original unregionalized flows. It never multiplies
    # the baseline's already adjusted total a second time.
    result.pop("regionalization", None)
    main = [row for row in flows if row["purpose"] == "main_lcc"]
    old = result["cost_summary"]
    # Only the precise missing maintenance category is supplied by this new
    # qualified method. Every unrelated service/unit/event gap remains typed.
    maintenance_gap = "LCC_REQUIRED_COST_INPUT_MISSING:maintenance"
    missing = [item for item in old["total"]["missing_inputs"] if item != maintenance_gap]
    joint = [row for row in main if row["category"] == JOINT]
    categories = []
    for name in CATEGORIES:
        previous = next(row for row in old["categories"] if row["category"] == name)
        selected = [row for row in main if row["category"] == name]
        gaps = [item for item in previous.get("missing_inputs", []) if item != maintenance_gap]
        row = _amounts(selected, missing=gaps,
            status="not_required" if previous["status"] == "not_required" and not selected else None,
            explicit_zero=previous["status"] == "not_required" and not selected)
        row.update(category=name, requirement_source_refs=copy.deepcopy(previous.get("requirement_source_refs", [])))
        excluded_ids = [flow["cashflow_id"] for flow in original["cashflows"] if
            flow["category"] == name and flow["cashflow_id"] in plan.get("included_charge_exclusions", [])]
        if excluded_ids and not selected and not gaps:
            row.update(status="included_in_installation", base_amount=None, nominal_amount=None, present_value=None,
                separately_charged=False, included_cashflow_ids=sorted(excluded_ids))
        if joint and name in ("demolition", "disposal") and not gaps:
            row.update(status="inseparable_joint_charge", base_amount=None, nominal_amount=None, present_value=None,
                joint_cashflow_ids=sorted(item["cashflow_id"] for item in joint))
        categories.append(row)
    total = _amounts(main, missing=missing)
    total.update(projection_role="unique_main_cashflows_only", event_totals_added=False, sensitivity_added=False)
    joint_view = _amounts(joint, status="not_applicable" if not joint else None)
    joint_view.update(projection_role="exclusive_indivisible_joint_charge_bucket", independently_separable=False,
        amounts_enter_unique_total_once=True)
    events = copy.deepcopy(old.get("events", []))
    for event in events:
        selected = [row for row in main if event["event_id"] in row.get("observation_event_ids", [])]
        previous = event.get("cost", {})
        event["cost"] = _amounts(selected, missing=previous.get("missing_inputs", []),
            status="not_applicable" if not selected else None)
        # A previously computed allocation has old financial amounts. It must
        # never appear beside revalued totals as though recalculated.
        if event.get("scaffold_allocation", {}).get("status") == "allocated":
            event["scaffold_allocation"] = {"status": "unallocated_after_scenario_revaluation",
                "whole_package_amount_unchanged": True, "reason": "ORIGINAL_ALLOCATION_WEIGHTS_RETAINED_IN_BASELINE"}
    fixed = plan["method_id"] in (FIXED_METHOD, REGIONAL_METHOD, RELATIVE_METHOD)
    result.update(method_id=FIXED_RESULT_METHOD if fixed else RESULT_METHOD, cashflows=flows, economic_profile=copy.deepcopy(profile),
        cost_summary={"status": total["status"], "currency": "EUR", "categories": categories,
            "total": total, "events": events, "combined_demolition_disposal": joint_view},
        primary_maintenance={"method_id": plan["method_id"], "plan": copy.deepcopy(plan),
            "included_in_main_lcc": True, "legacy_real3_sensitivity_relabelled": False},
        original_kernel_result_ref={"result_id": original["result_id"], "sha256": original["result_sha256"]},
        decimal_precision=60, qualification_created=False, scientific_admission_created=False,
        shared_schedule_changed=False, formal_search_runtime_enabled=False, LLM_execution_enabled=False)
    result["method_alignment"] = {"chapter3_formula_groups": ["3.6", "3.7", "3.9"],
        "main_maintenance_method_id": plan["method_id"], "profile_id": profile["profile_id"], "profile_version": profile["profile_version"],
        "function": "standard_sensitivity_r1.primary_lcc.evaluate_primary_lcc",
        "financial_core": "lifecycle_rules_r1.nominal.paired_nominal_cashflow",
        "boundary": "six_category_scoped_net_LCC_research_adaptation_not_building_certification",
        "environmental_B2_added": False, "legacy_real3_sensitivity_method_changed": False}
    if fixed:
        result["primary_maintenance"]["fixed_base"] = copy.deepcopy(plan["fixed_base"])
        result["primary_maintenance"]["included_charge_exclusions"] = copy.deepcopy(plan["included_charge_exclusions"])
        result["method_alignment"].update(Mittel_definition=profile["Mittel_definition"],
            research_adaptation=profile["research_adaptation"], later_events_reset_base=False)
    result["legacy_sensitivity"] = {"purpose": "maintenance_sensitivity_only", "included_in_main_lcc": False,
        "summary": copy.deepcopy(original.get("sensitivity_summary")), "original_values_recomputed": False}
    if baseline_ref is not None:
        result["accepted_baseline_ref"] = copy.deepcopy(baseline_ref)
    for key in ("result_id", "result_sha256", "input_sha256"):
        result.pop(key, None)
    result["input_sha256"] = digest({"original_result_ref": result["original_kernel_result_ref"],
        "standard_profile": profile, "primary_plan_sha256": plan["plan_sha256"], "baseline_ref": baseline_ref})
    result["result_sha256"] = digest(result)
    result["result_id"] = "mas-lcc-primary-maintenance:sha256:" + result["result_sha256"]
    return result


def _finish(original, flows, profile, plan, *, baseline_ref=None):
    with localcontext() as context:
        context.prec = 60
        context.rounding = ROUND_HALF_EVEN
        return _finish_inner(original, flows, profile, plan, baseline_ref=baseline_ref)


def evaluate_primary_lcc(*, original_result, profile, plan, evidence_refs, regional_binding=None, source_price_scope=None):
    """Initial successor evaluation, after original Owner qualification."""
    need(plan.get("status") == "prepared_for_original_owner_qualification" and plan.get("method_id") in (METHOD, FIXED_METHOD, REGIONAL_METHOD, RELATIVE_METHOD) and
         profile.get("method_id") == plan.get("method_id"),
         "PRIMARY_LCC_EXACT_QUALIFIED_MAINTENANCE_PLAN_REQUIRED")
    existing = {row["cashflow_id"]: row for row in original_result["cashflows"]}
    detailed_ids = set()
    for detailed in plan["detailed_plans"]:
        ids = detailed.get("cashflow_ids")
        need(type(ids) is list and bool(ids) and len(set(ids)) == len(ids),
             "PRIMARY_LCC_DETAILED_PLAN_EXACT_ORIGINAL_CASHFLOWS_REQUIRED")
        for key in ids:
            need(key in existing and existing[key]["category"] == "maintenance" and
                 existing[key]["purpose"] == "main_lcc" and existing[key]["status"] == "calculated",
                 "PRIMARY_LCC_DETAILED_PLAN_MUST_USE_ORIGINAL_QUALIFIED_MAIN_SERVICE")
            detailed_ids.add(key)
    actual_details = {key for key, row in existing.items() if row["category"] == "maintenance" and row["purpose"] == "main_lcc"}
    need(actual_details == detailed_ids, "PRIMARY_LCC_DETAIL_AND_ESTIMATE_COVERAGE_MUST_BE_EXPLICITLY_RECONCILED")
    excluded = set(plan.get("included_charge_exclusions", []))
    flows = [_scenario_flow(row, profile, evidence_refs) for row in original_result["cashflows"]
             if row["cashflow_id"] not in excluded]
    flows.extend(_estimated_flows(plan, profile, evidence_refs))
    result = _finish(original_result, flows, profile, plan)
    if source_price_scope is not None:
        from .regional import source_price_report
        need(regional_binding is None, "LCC_SOURCE_PRICE_SCOPE_REFUSES_REGIONAL_FACTOR")
        return source_price_report(result, source_price_scope, profile)
    return apply_factor(result, regional_binding) if profile["method_id"] in (REGIONAL_METHOD, RELATIVE_METHOD) else result


def evaluate_standard_scenario(*, baseline_result, baseline_ref, profile, evidence_refs, regional_binding=None):
    """ECO-only scenario; original project facts, event calendar and ENV stand."""
    from .regional import RESULT_METHOD as REGIONAL_RESULT_METHOD, RELATIVE_RESULT_METHOD
    need(baseline_result.get("method_id") in (RESULT_METHOD, FIXED_RESULT_METHOD, REGIONAL_RESULT_METHOD, RELATIVE_RESULT_METHOD) and
         baseline_result.get("primary_maintenance", {}).get("included_in_main_lcc") is True,
         "STANDARD_SENSITIVITY_PRIMARY_MAIN_LCC_BASELINE_REQUIRED")
    plan = baseline_result["primary_maintenance"]["plan"]
    need(plan.get("method_id") == profile.get("method_id"), "STANDARD_SENSITIVITY_BASELINE_METHOD_VERSION_MISMATCH")
    if profile["method_id"] in (REGIONAL_METHOD, RELATIVE_METHOD):
        need(result_qualification(baseline_result)["eligible_for_budget_and_objective"] and
             baseline_result["regionalization"]["factor"] == regional_binding,
             "STANDARD_SENSITIVITY_SAME_QUALIFIED_REGIONAL_BASELINE_FACTOR_REQUIRED")
    flows = [_scenario_flow(row, profile, evidence_refs) for row in baseline_result["cashflows"]]
    result = _finish(baseline_result, flows, profile, plan, baseline_ref=baseline_ref)
    return apply_factor(result, regional_binding) if profile["method_id"] in (REGIONAL_METHOD, RELATIVE_METHOD) else result


def _scenario_flow(row, profile, evidence_refs):
    # Year-zero costs retain the accepted original quote treatment.
    # A rate scenario keeps those frozen amounts and B0; future event costs
    # and annual maintenance still pass through the original nominal core.
    if row["purpose"] != "main_lcc" or (profile["method_id"] in (FIXED_METHOD, REGIONAL_METHOD, RELATIVE_METHOD) and
            row.get("event_kind") == "initial_installation" and row.get("event_year") == "0"):
        return copy.deepcopy(row)
    return _revalue(row, profile, evidence_refs)
